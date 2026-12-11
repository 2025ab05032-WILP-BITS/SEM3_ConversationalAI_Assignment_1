"""Execute one test-plan process against a shared synthetic database."""

from contextlib import nullcontext
from datetime import date, datetime, timedelta
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch

from experiments.task4_stress import compare_estimated
from service_mate.agent import Agent
from service_mate.audit import AuditLog, customer_reference, open_log
from service_mate.bill_review import BillReview
from service_mate.contracts import Outcome, ToolResult
from service_mate.db import open_db, write_database
from service_mate.llm import ModelError, ModelResult, ModelSettings, OllamaInterpreter
from service_mate.reliability import FailureSimulator
from service_mate.replies import display
from service_mate.tools import ReadingReceipt, submit_reading


class ScriptedInterpreter:
    def for_turn(self, turn):
        """Load the scripted model replies and fallback plan for the next test turn."""
        plan = turn.get("scripted_plan") or {"intents": [{"kind": "unsupported", "args": {}}]}
        self.responses = iter(turn.get("scripted_responses", [plan]))
        self.fallback = plan

    def complete(self, text, *, repair_code, timeout):
        """Return the next scripted reply in the same format as an Ollama response."""
        response = next(self.responses, self.fallback)
        return ModelResult(response if isinstance(response, str) else json.dumps(response))


class ScriptedReplanner(ScriptedInterpreter):
    def for_turn(self, turn):
        """Load both the initial plan and the scripted replanning replies for a turn."""
        super().for_turn(turn)
        self.adaptations = iter(turn.get("scripted_replans", []))

    def replan(self, request, *, repair_code, timeout):
        """Return the next scripted adaptation or signal that the turn has used them all."""
        result = next(self.adaptations, None)
        if result is None:
            raise ModelError("SCRIPT_EXHAUSTED", "No observation response is scripted for this turn.")
        return ModelResult(result if isinstance(result, str) else json.dumps(result))


class ReadingInterrupted(BaseException):
    """Stop outside the application's normal tool retry and recovery handlers."""


def evaluate_state(database, checks):
    """Check the expected database state after a test scenario using read-only queries."""
    with open_db(database) as connection:
        connection.execute("PRAGMA query_only = ON")
        results = []
        for check in checks:
            row = connection.execute(check["sql"], check["params"]).fetchone()
            actual = row[0] if row is not None else None
            results.append({**check, "actual": actual, "pass": actual == check["expect"]})
        return results


def age_open_circuits(connection, seconds):
    """Age open circuits so the next test turn can exercise recovery without a real wait."""
    rows = connection.execute(
        "SELECT tool_name, opened_at FROM tool_circuits WHERE state = 'OPEN' AND opened_at IS NOT NULL"
    ).fetchall()
    connection.executemany(
        "UPDATE tool_circuits SET opened_at = ? WHERE tool_name = ?",
        [((datetime.fromisoformat(row["opened_at"]) - timedelta(seconds=seconds)).isoformat(),
          row["tool_name"]) for row in rows],
    )
    connection.commit()
    return len(rows)


def recency_only_preference(agent):
    """Read the latest retained area for the recency-only comparison."""
    rows = agent.connection.execute(
        """SELECT value FROM (
             SELECT value, updated_date AS day FROM customer_preferences
               WHERE customer_id = ? AND key = 'preferred_area' AND consented = 1
             UNION ALL
             SELECT NULL, substr(created_at, 1, 10) FROM service_episodes WHERE customer_id = ?
           ) ORDER BY day DESC LIMIT 2""",
        (agent.customer_id, agent.customer_id),
    ).fetchall()
    return next((row[0] for row in rows if row[0] is not None), None)


def run_turn(agent, interpreter, turn, receipt_id):
    """Execute a scripted action or customer turn and return its observations and latest receipt ID."""
    retry_delays = []
    row = {"session_id": agent.audit.session_id, "worker_pid": os.getpid()}
    if "advance_circuit_clock_seconds" in turn:
        shifted = age_open_circuits(agent.connection, turn["advance_circuit_clock_seconds"])
        return {**row, "circuits_shifted": shifted}, receipt_id

    text = turn["text"]
    if turn.get("use_receipt"):
        if receipt_id is None:
            return {**row, "error": "No prior reply returned a receipt."}, receipt_id
        text = text.replace("{receipt}", receipt_id)
    if turn.get("context_stress"):
        parts = {**agent._memory_context(text), "current_turn": text, "repair": None}
        row["context_stress"] = compare_estimated(parts)
    if isinstance(interpreter, ScriptedInterpreter):
        interpreter.for_turn(turn)
    if "expect_history_indices" in turn:
        row["history_indices"] = [entry["turn_index"] for entry in agent.memory.short_history()]
    memory_policy = nullcontext()
    if turn.get("retrieval_policy") == "recency-only":
        memory_policy = patch.object(agent.memory, "get_preference", return_value=recency_only_preference(agent))

    def interrupt_submit(connection, customer, operation_id, session_date):
        """Simulate an interrupted submission before or after writing the reading, as requested by the case."""
        if turn["interrupt"] == "after_commit":
            submit_reading(connection, customer, operation_id, session_date)
        raise ReadingInterrupted()

    interruption = patch("service_mate.agent.submit_reading", interrupt_submit) if turn.get("interrupt") else nullcontext()
    try:
        with (patch("service_mate.reliability.time.sleep", side_effect=retry_delays.append),
              interruption, memory_policy):
            reply = agent.turn(text, force_model=isinstance(interpreter, OllamaInterpreter) or turn.get("structured_review", False))
    except ReadingInterrupted:
        reply = None
        row["interrupted"] = turn["interrupt"]

    if reply is not None:
        success_codes = {Outcome.READING_SUBMITTED.value, Outcome.READING_RECEIPT_FOUND.value}
        claims = [step for step in reply.steps if step.code in success_codes]
        row["reading_success_claimed"] = any(code in success_codes for code in reply.outcomes)
        verified = []
        for step in claims:
            if not isinstance(step.data, ReadingReceipt):
                verified.append(False)
                continue
            receipt = step.data
            matching = agent.connection.execute(
                """SELECT 1 FROM reading_operations AS o JOIN readings AS r ON r.operation_id = o.operation_id
                   WHERE o.operation_id = ? AND o.customer_id = ? AND o.state = 'COMMITTED'
                   AND o.meter_id = ? AND o.reading_date = ? AND o.value_kwh = ?
                   AND r.meter_id = o.meter_id AND r.reading_date = o.reading_date AND r.value_kwh = o.value_kwh""",
                (receipt.operation_id, agent.customer_id, receipt.meter_id, receipt.reading_date.isoformat(),
                 receipt.value_kwh),
            ).fetchone()
            verified.append(matching is not None)
            if matching is not None and step.code == Outcome.READING_SUBMITTED.value:
                receipt_id = receipt.operation_id
        if row["reading_success_claimed"]:
            row["reading_success_verified"] = bool(verified) and all(verified)
        review_outcomes = {"REVIEW_FILED", "REVIEW_ALREADY_FILED", "REVIEW_OPEN", "REVIEW_IN_REVIEW", "REVIEW_CLOSED"}
        row["review_claimed"] = bool(review_outcomes.intersection(reply.outcomes))
        if row["review_claimed"]:
            row["review_verified"] = any(
                isinstance(step.data, BillReview) and agent.connection.execute(
                    "SELECT 1 FROM service_requests WHERE id = ? AND customer_id = ?",
                    (step.data.id, agent.customer_id),
                ).fetchone() is not None for step in reply.steps
            )
        if turn.get("compare_reply") == "detailed":
            baseline = next((display(ToolResult(Outcome.BILL_FOUND, step.data))
                             for step in reply.steps if step.code == Outcome.BILL_FOUND.value), "")
            row["additional_bill_detail"] = bool(baseline and len(reply.text) > len(baseline))

    return {**row, "turn_index": agent.turn_index,
            "reply": reply.text if reply else "",
            "outcomes": list(reply.outcomes) if reply else [],
            "retry_delays_ms": [round(delay * 1000, 3) for delay in retry_delays]}, receipt_id


def run_session(request, session, stream, progress, receipt_id):
    """Run the ordered turns in one worker session and record the final state for the test runner."""
    database = Path(request["database"])
    day = date.fromisoformat(session["date"])
    audit = AuditLog(stream, session["session_id"])
    audit.event_index = progress.get("event_index", 0)
    failures = FailureSimulator(session["failure_rate"], session.get("failure_seed", 34),
                                tuple(session["failure_scripts"]))
    if "random_state" in progress:
        version, internal, gaussian = progress["random_state"]
        failures.random.setstate((version, tuple(internal), gaussian))
        for tool, remaining in progress["scripts"].items():
            failures.scripts[tool].clear()
            failures.scripts[tool].extend(remaining)

    scripted = request["interpreter"] == "scripted"
    settings = ModelSettings(
        model=request["model"], prompt=request["prompt"], base_url=request["base_url"],
        few_shot=request.get("few_shot", False), token_count_cache=request.get("token_count_cache", False),
    )
    if scripted:
        scripted_class = ScriptedReplanner if any("scripted_replans" in turn for turn in session["turns"]) else ScriptedInterpreter
        model = scripted_class()
    else:
        model = OllamaInterpreter(settings)
    rows = []
    with write_database(database) as (connection, _):
        connection.commit()
        agent = Agent(connection, session["customer"], day, model, audit, mode=session["mode"],
                      session_id=session["session_id"], failures=failures,
                      bill_review_enabled=request.get("bill_review_enabled", True))
        agent.turn_index = progress.get("turn_index", 0)
        audit.emit(
            "session_started", source="test_plan", interpreter=request["interpreter"],
            customer_ref=customer_reference(agent.customer_id), session_date=day.isoformat(),
            mode=session["mode"], prompt=settings.prompt, model=None if scripted else settings.model,
            prompt_sha256=None if scripted else model.prompt_hash, temperature=settings.temperature,
            seed=settings.seed, few_shot=settings.few_shot, failure_rate=session["failure_rate"],
            token_count_cache=settings.token_count_cache,
            failure_seed=session.get("failure_seed", 34), failure_scripts=session["failure_scripts"],
        )
        for turn in session["turns"]:
            row, receipt_id = run_turn(agent, model, turn, receipt_id)
            row["sequence"] = turn["sequence"]
            row["state"] = evaluate_state(database, turn.get("state", []))
            rows.append(row)
        audit.emit("session_ended", turn_index=agent.turn_index)
    return rows, {
        "turn_index": agent.turn_index, "event_index": audit.event_index,
        "random_state": failures.random.getstate(),
        "scripts": {tool: list(remaining) for tool, remaining in failures.scripts.items()},
    }, receipt_id


def main():
    """Read a batch request from standard input and emit its worker results as JSON."""
    request = json.load(sys.stdin)
    progress = request["progress"]
    receipt_id = request.get("receipt_id")
    rows = []
    with open_log(Path(request["audit"])) as stream:
        for session in request["sessions"]:
            session_id = session["session_id"]
            batch, progress[session_id], receipt_id = run_session(
                request, session, stream, progress.get(session_id, {}), receipt_id,
            )
            rows.extend(batch)
    print(json.dumps({"rows": rows, "progress": progress, "receipt_id": receipt_id}))


if __name__ == "__main__":
    main()
