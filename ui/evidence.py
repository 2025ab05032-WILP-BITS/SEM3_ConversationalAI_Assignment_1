"""Presenter controls, reproducible backend checks, and recorded evidence."""

from dataclasses import replace
from hashlib import sha256
from datetime import datetime, timedelta, timezone
import json
from statistics import mean
import subprocess
import sys
from uuid import uuid4

import streamlit as st

from experiments.run_task4_memory import p04_steps
from service_mate.audit import AuditLog, open_log
from service_mate.intents import Condition, Dependency, Intent, IntentKind
from service_mate.llm import ModelError, list_installed_models
from service_mate.memory import FIRST_SERVICE_QUESTION, FIRST_SERVICE_WINDOW
from service_mate.reliability import CIRCUIT_RESET_SECONDS, RETRY_DELAY_SECONDS

from ui.backend import (
    CustomerSession, DEMO_ACCOUNT, DEMO_DATE, ROOT, circuit_rows, compare_history, import_snapshot,
    load_rows, measure_history, reading_counts, runtime_root,
)
from ui.chat import send


FIRST_SERVICE_SCENARIO = "First-service recall after five distractors"
BILL_REQUEST_SCENARIO = "Bill correction and missing usage"

SCENARIOS = (
    "Retry and save one reading",
    "Three failures, blocked call, and recovery",
    "Commit followed by timeout",
    "Unavailable outage with independent bill",
    "Conditional bill and ReAct comparison",
    "Reading confirmation after restart",
    "Memory across three dated sessions",
    "Seeded 20% failure workload",
    FIRST_SERVICE_SCENARIO,
    BILL_REQUEST_SCENARIO,
)


@st.cache_data(ttl=10, show_spinner=False)
def _installed_models(base_url: str) -> tuple[str, ...]:
    """Populate the model selector from Ollama, allowing the page to load when Ollama is unavailable."""
    try:
        return list_installed_models(base_url)
    except ModelError:
        return ()


def _session_controls(active: CustomerSession) -> None:
    """Show controls for the active demo account, model, date, and failure settings."""
    base = st.session_state["demo_database"]
    accounts = st.session_state["demo_accounts"]
    models = _installed_models(active.settings.base_url)
    choices = sorted({active.settings.model, *models})
    with st.expander("Start a demo session"):
        with st.form("new_demo_session"):
            identity, run = st.columns(2)
            account = identity.selectbox("Synthetic account", accounts, index=accounts.index(active.account))
            day = identity.date_input("Session date", value=active.day)
            keep_database = identity.selectbox("Database", [
                "Keep current database", "Shared Streamlit demo database", "Fresh isolated database",
            ])
            model = run.selectbox("Ollama model", choices, index=choices.index(active.settings.model))
            prompts = tuple(path.stem.removeprefix("system_") for path in sorted(
                (ROOT / "prompts").glob("system_*.txt")
            ))
            prompt = run.selectbox("Prompt version", prompts, index=prompts.index(active.settings.prompt))
            mode = run.selectbox("Execution mode", ["react", "plan", "baseline"], index=("react", "plan", "baseline").index(active.mode))
            few_shot = run.checkbox("Add few-shot examples", value=active.settings.few_shot)
            context_tokens = run.number_input("Context tokens", min_value=256, value=active.settings.context_tokens, step=128)
            reply_tokens = run.number_input("Reply tokens", min_value=1, value=active.settings.reply_tokens, step=32)
            simulate = run.checkbox("Simulate V34 backend failures (20%)", value=active.failure_rate > 0)
            rate = 0.20 if simulate else 0.0
            seed = run.number_input("Failure seed", step=1, value=34)
            if st.form_submit_button("Start session", type="primary"):
                if reply_tokens >= context_tokens - 64:
                    st.error("Leave space for the prompt and chat framing by reducing the reply budget.")
                    return
                target = active.database
                if keep_database == "Shared Streamlit demo database":
                    target = base
                elif keep_database == "Fresh isolated database":
                    target = runtime_root() / "scenarios" / uuid4().hex / "billing.sqlite"
                    import_snapshot(target)
                st.session_state["customer_session"] = CustomerSession(
                    target, runtime_root() / "audit", account, day,
                    settings=replace(active.settings, model=model, prompt=prompt, few_shot=few_shot,
                                     context_tokens=context_tokens, reply_tokens=reply_tokens),
                    mode=mode, failure_rate=rate, failure_seed=seed,
                )
                st.session_state.pop("chat_action", None)
                st.session_state.pop("chat_edit", None)
                st.session_state.pop("reading_guard_area", None)
                st.rerun()
        if not models:
            st.caption("Ollama did not return a model list. Guided requests still use the service tools.")


def _run_scenario(name: str, active: CustomerSession) -> dict:
    """Run a scripted scenario on its own billing snapshot and return the results for display."""
    folder = runtime_root() / "scenarios" / uuid4().hex
    database = folder / "billing.sqlite"
    import_snapshot(database)
    scripts = {
        SCENARIOS[0]: ("submit_reading=fail,ok",),
        SCENARIOS[1]: ("get_outage=fail,fail,fail,ok",),
        SCENARIOS[2]: ("submit_reading=commit-timeout",),
        SCENARIOS[3]: ("get_outage=fail,fail,fail",),
    }.get(name, ())
    sessions = [CustomerSession(
        database, folder, DEMO_ACCOUNT, DEMO_DATE, settings=active.settings, scripts=scripts,
        failure_rate=0.2 if name == SCENARIOS[7] else 0.0, failure_seed=1,
    )]
    current = sessions[0]
    steps = []

    def exercise(text, expected, plan=None, *, approval=None, contains=None, direct_bills=False):
        """Run one scenario turn and record whether its outcome and reply match expectations."""
        reply = current.turn(text, plan, approval=approval, direct_bills=direct_bills)
        passed = reply.outcomes == expected and (contains is None or contains in reply.text)
        steps.append({"Request": text, "Expected": ", ".join(expected), "Actual": ", ".join(reply.outcomes),
                      "Reply": reply.text, "Check": "Pass" if passed else "Fail"})
        return reply

    north = Intent(IntentKind.OUTAGE, area="NORTH")
    east = Intent(IntentKind.OUTAGE, area="EAST")
    bill = Intent(IntentKind.BILL)
    reading = Intent(IntentKind.READING, reading_kwh=5500)
    if name in {SCENARIOS[0], SCENARIOS[2], SCENARIOS[5]}:
        exercise("Submit reading 5500", ("READING_CONFIRMATION_REQUIRED",), (reading,))
        before_approval = reading_counts(database)
        steps.append({"Request": "Inspect before approval", "Expected": "0 readings, 0 episodes",
                      "Actual": f"{before_approval[0]} readings, {before_approval[1]} episodes",
                      "Check": "Pass" if before_approval == (0, 0) else "Fail"})
        if name == SCENARIOS[5]:
            current = CustomerSession(database, folder, current.account, current.day, settings=active.settings, failure_rate=0.0)
            sessions.append(current)
        exercise("yes", ("READING_SUBMITTED",), approval=current.account_view().approval_target)
        exercise("yes", ("READING_RECEIPT_FOUND",))
        final = reading_counts(database)
        steps.append({"Request": "Inspect after approval and repeat", "Expected": "1 reading, 1 episode",
                      "Actual": f"{final[0]} reading, {final[1]} episode",
                      "Check": "Pass" if final == (1, 1) else "Fail"})
    elif name == SCENARIOS[1]:
        exercise("Check for an outage in North.", ("TOOL_UNAVAILABLE",), (north,))
        exercise("Check North again.", ("CIRCUIT_OPEN",), (north,))
        exercise("Show my latest bill.", ("BILL_FOUND",), (bill,))
    elif name == SCENARIOS[3]:
        exercise("Check for an outage in North and show my bill.",
                 ("TOOL_UNAVAILABLE", "BILL_FOUND"), (north, bill))
    elif name == SCENARIOS[4]:
        conditional = replace(bill, when=Dependency(0, Condition.ACTIVE))
        exercise("If East has an outage, show my bill.", ("OUTAGE_CLEAR", "CONDITION_NOT_MET"),
                 (east, conditional))
        exercise("If North has an outage, show my bill.", ("OUTAGE_ACTIVE", "BILL_FOUND"),
                 (north, conditional))
        current = CustomerSession(database, folder, current.account, current.day,
                                  settings=active.settings, mode="baseline", failure_rate=0.0)
        sessions.append(current)
        exercise("If East has an outage, show my bill. (Static baseline)",
                 ("OUTAGE_CLEAR", "BILL_FOUND"), (east, conditional))
    elif name == SCENARIOS[6]:
        sessions = []
        process_dir = folder / "dated-processes"
        for phase, day in enumerate((DEMO_DATE - timedelta(days=1), DEMO_DATE,
                                     DEMO_DATE + timedelta(days=1)), 1):
            completed = subprocess.run(
                [sys.executable, "-m", "experiments.task4_dates", "--db", str(database),
                 "--logs", str(process_dir), "--date", day.isoformat(), "--phase", str(phase)],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )
            if completed.returncode:
                raise RuntimeError(f"Dated memory process {phase} failed: {completed.stderr.strip()}")
            result = json.loads(completed.stdout)
            restarted = CustomerSession(database, process_dir, DEMO_ACCOUNT, day,
                                        settings=active.settings, failure_rate=0.0)
            restarted.session_id = result["session_id"]
            sessions.append(restarted)
            for check in result["checks"]:
                steps.append({"Request": f"Process {phase}: {check['step']}",
                              "Expected": "Pass", "Actual": "Pass" if check["pass"] else "Fail",
                              "Check": "Pass" if check["pass"] else "Fail"})
        current = sessions[-1]
    elif name == FIRST_SERVICE_SCENARIO:
        for text, expected, plan in p04_steps():
            exercise(text, expected, plan)
    elif name == BILL_REQUEST_SCENARIO:
        exercise("Show my November bill.", ("BILL_FOUND",), direct_bills=True)
        exercise("You missed 42 units.", ("REVIEW_MEANING_REQUIRED",), contains="42 kWh")
        exercise("It’s the amount missing.", ("REVIEW_CONFIRMATION_REQUIRED",))
        exercise("Actually, make it 45 units.", ("REVIEW_CONFIRMATION_REQUIRED",), contains="45 kWh")
        exercise("Yes, please.", ("REVIEW_FILED",), contains="BR-1042")
        exercise("Yes, please.", ("REVIEW_ALREADY_FILED",), contains="BR-1042")
        exercise("My November bill is incorrect.", ("REVIEW_DETAILS_REQUIRED",))
        exercise("The fixed charge appears twice.", ("REVIEW_CONFIRMATION_REQUIRED",))
        exercise("Go ahead.", ("REVIEW_FILED",), contains="BR-1043")
        requests = current.account_view().requests
        saved = [(request.reference, request.kind, request.missing_kwh) for request in requests]
        expected = [("BR-1043", "BILL_CORRECTION", None), ("BR-1042", "MISSING_USAGE", 45)]
        steps.append({"Request": "Inspect saved requests", "Expected": "One correction and one 45 kWh request",
                      "Actual": str(saved), "Check": "Pass" if saved == expected else "Fail"})
        current = CustomerSession(database, folder, current.account, current.day, settings=active.settings)
        sessions.append(current)
        exercise("Any update on my request?", ("REVIEW_REFERENCE_REQUIRED",))
        exercise("Check BR-1042.", ("REVIEW_OPEN",), contains="still open")
    else:
        for _ in range(20):
            exercise("Show my latest bill.", ("BILL_FOUND",), (bill,))

    return {"name": name, "sessions": sessions, "steps": steps, "probe_done": False}


def _tool_timeline(events: list[dict]) -> list[dict]:
    """Build the timeline from decisions, tool attempts, and receipt reconciliation events."""
    previous = {}
    rows = []
    for event in events:
        if event.get("event") not in {"decision", "tool_attempt", "tool_end", "reading_reconciliation"}:
            continue
        key = (event.get("session_id"), event.get("call_id"))
        gap = None
        if event["event"] == "tool_attempt":
            timestamp = datetime.fromisoformat(event["ts_utc"])
            if key in previous:
                gap = round((timestamp - previous[key]).total_seconds() * 1000, 1)
            previous[key] = timestamp
        rows.append({
            "Event": event["event"].replace("_", " "), "Turn": event.get("turn_index"),
            "Tool": event.get("tool"), "Attempt": event.get("attempt", event.get("attempts")),
            "Gap (ms)": gap, "Result": event.get("status", event.get("code")),
            "Recovery probe": event.get("probe"),
        })
    return rows


def _audit_view(sessions: list[CustomerSession]) -> None:
    """Show the combined session trace and offer each audit log for download."""
    events = [event for session in sessions for event in load_rows(session.log)]
    if not events:
        st.info("Run a request to generate an audit trace.")
        return
    attempts = [event for event in events if event.get("event") == "tool_attempt"]
    calls = [event for event in events if event.get("event") == "model_end"]
    replies = [event for event in events if event.get("event") == "reply"]
    a, b, c = st.columns(3)
    a.metric("Backend attempts", len(attempts))
    b.metric("Model calls", len(calls))
    c.metric("Mean response time", f"{mean(row['latency_ms'] for row in replies):,.0f} ms" if replies else "—")
    if attempts:
        failures = sum(row.get("fault") == "fail" for row in attempts)
        st.caption(f"Injected failure attempts · {failures}/{len(attempts)} ({failures / len(attempts):.1%})")
    timeline = _tool_timeline(events)
    if timeline:
        st.dataframe(timeline, hide_index=True)
    if calls:
        st.dataframe([
            {"Turn": row["turn_index"], "Status": row["status"], "Input tokens": row["input_tokens"],
             "Output tokens": row["output_tokens"], "Prompt parts": row.get("prompt_parts"),
             "Trimmed parts": row.get("trimmed_parts"), "Latency (ms)": row["latency_ms"]}
            for row in calls
        ], hide_index=True)
    for number, session in enumerate(sessions, 1):
        if session.log.is_file():
            st.download_button(f"Download audit JSONL · Session {number}", session.log.read_bytes(),
                               file_name=session.log.name, mime="application/x-ndjson",
                               key=f"audit-download-{session.session_id}")


def _scenario_view(active: CustomerSession) -> None:
    """Render scenario results and let the operator run a circuit recovery probe."""
    st.caption(f"Each run uses a fresh 45-account snapshot. The retry wait is "
               f"{RETRY_DELAY_SECONDS * 1000:.0f} ms and the recovery probe becomes eligible after "
               f"{CIRCUIT_RESET_SECONDS:.0f} seconds.")
    name = st.selectbox("Scenario", SCENARIOS)
    if st.button("Run scenario", type="primary"):
        with st.spinner("Running ServiceMate on an isolated database…"):
            st.session_state["scenario"] = _run_scenario(name, active)
    result = st.session_state.get("scenario")
    if result is None:
        return
    st.subheader(result["name"])
    current = result["sessions"][-1]
    if result["name"] == SCENARIOS[1] and not result["probe_done"]:
        opened = next(row["opened_at"] for row in circuit_rows(current.database) if row["tool_name"] == "get_outage")
        remaining = CIRCUIT_RESET_SECONDS - (
            datetime.now(timezone.utc) - datetime.fromisoformat(opened)).total_seconds()
        if st.button("Run recovery probe"):
            if remaining > 0:
                st.info(f"Wait {max(1, int(remaining + 1))} seconds before running the probe.")
            else:
                reply = send(current, "Check for an outage in North.", (Intent(IntentKind.OUTAGE, area="NORTH"),))
                result["steps"].append({"Request": "Recovery probe", "Expected": "OUTAGE_ACTIVE",
                                        "Actual": ", ".join(reply.outcomes),
                                        "Check": "Pass" if reply.outcomes == ("OUTAGE_ACTIVE",) else "Fail"})
                result["probe_done"] = True
    st.dataframe(result["steps"], hide_index=True)
    if result["name"] == FIRST_SERVICE_SCENARIO:
        with st.expander("Compare memory history strategies", expanded=True):
            _history_view(current, key="scenario_history", case_id="P04")
    circuits = circuit_rows(current.database)
    if circuits:
        st.write("Persisted circuit state")
        st.dataframe(circuits, hide_index=True)
    _audit_view(result["sessions"])


def _history_view(session: CustomerSession, *, key: str, case_id: str | None = None) -> None:
    """Compare which turns each history policy retains and show the effect on recall and token use."""
    limit = st.slider("Maximum retained turns", min_value=1, max_value=12,
                      value=FIRST_SERVICE_WINDOW, key=f"{key}_limit")
    windows = compare_history(session, limit)
    st.markdown(f"**Recall question** — {FIRST_SERVICE_QUESTION}")
    st.caption(f"Live recall uses the latest {FIRST_SERVICE_WINDOW} turns. Each answer below uses its own retained turns.")
    if not any(window.entries for window in windows.values()):
        st.info("No recorded turns in this session.")
        return

    st.caption(f"The {session.settings.model} token count covers the retained JSON history payload.")
    measurement_key = f"{key}_measurement"
    serialized = json.dumps({policy: window.entries for policy, window in windows.items()}, sort_keys=True)
    signature = (session.session_id, session.settings, sha256(serialized.encode("utf-8")).hexdigest())
    evidence_log = session.log.with_suffix(".memory.jsonl")
    if st.button("Measure and log history tokens", key=f"{key}_measure"):
        with st.spinner("Measuring history with Ollama…"):
            with open_log(session.log.with_suffix(".memory.audit.jsonl")) as raw:
                audit = AuditLog(raw, uuid4().hex)
                records = measure_history(session, limit, windows, on_llm_call=lambda event: audit.emit("llm_call", **event))
        measured_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with open_log(evidence_log) as stream:
            for record in records:
                record.update(ts_utc=measured_at, case_id=case_id)
                stream.write(json.dumps(record, ensure_ascii=False) + "\n")
        st.session_state[measurement_key] = (signature, {
            row["policy"]: {key: row[key] for key in ("history_input_tokens", "token_count_error")} for row in records
        })
    measured = st.session_state.get(measurement_key)
    if measured and measured[0] != signature:
        st.session_state.pop(measurement_key, None)
        measured = None
    measurements = measured[1] if measured else {}
    labels = {"recency": "Recency", "relevance": "Outage-first relevance"}
    for column, (policy, window) in zip(st.columns(2), windows.items()):
        column.markdown(f"**{labels[policy]}**")
        column.write(window.first_service.replace("_", " ") if window.first_service else "Unknown")
        if policy in measurements:
            measurement = measurements[policy]
            if measurement["token_count_error"]:
                column.warning(f"Token measurement unavailable ({measurement['token_count_error']}).")
            else:
                column.metric("History input tokens", measurement["history_input_tokens"])
        column.write(f"Retained turns · {len(window.entries)}")
        column.dataframe(window.entries, hide_index=True)
        column.write(f"Omitted turns · {len(window.omitted)}")
        if window.omitted:
            column.dataframe(window.omitted, hide_index=True)
    if evidence_log.is_file():
        st.download_button("Download memory comparison JSONL", evidence_log.read_bytes(),
                           file_name=evidence_log.name, mime="application/x-ndjson", key=f"{key}_download")


def _evaluation_view(active: CustomerSession) -> None:
    """Present recorded prompt and model results alongside the memory and reliability evidence."""
    st.subheader("Recorded prompt and model experiments")
    task2 = ROOT / "experiments" / "results" / "task2"
    summaries = {path.parent.name: path for path in sorted(task2.glob("*/summary.json"))}
    rows = []
    if summaries:
        run_id = st.selectbox("Task 2 experiment run", list(summaries))
        summary = json.loads(summaries[run_id].read_text(encoding="utf-8"))
        categories = sorted({category for entry in summary["configurations"] for category in entry["by_category"]})
        scope = st.selectbox("Case category", ["overall", *categories])
        results = []
        for entry in summary["configurations"]:
            metrics = entry["overall"] if scope == "overall" else entry["by_category"].get(scope)
            if metrics:
                config = entry["config"]
                results.append({
                    **{key: config[key] for key in ("purpose", "prompt", "approach", "temperature", "seed",
                                                   "num_predict", "format_json", "recovery")},
                    "Trials": metrics["trials"],
                    "Valid plans": metrics["accepted_plan_rate"],
                    "Exact plans": metrics["exact_rate"],
                    "p95 latency (ms)": metrics["latency_p95_ms"],
                })
        st.dataframe(results, hide_index=True)
    else:
        rows = load_rows(task2 / "legacy_qwen3_4b" / "task2_results.jsonl")
    if rows:
        st.caption("Historical results. The archived summary cannot be reproduced from these rows.")
        categories = sorted({row["category"] for row in rows})
        selected = st.multiselect("Case categories", categories, default=categories)
        groups = {}
        for row in rows:
            if row["category"] in selected:
                groups.setdefault(row["config"], []).append(row)
        summaries = []
        for config, group in sorted(groups.items()):
            latency = [row["latency_ms"] for row in group if row.get("latency_ms") is not None]
            tokens = [row["input_tokens"] + row["output_tokens"] for row in group
                      if row.get("input_tokens") is not None and row.get("output_tokens") is not None]
            summaries.append({
                "Configuration": config, "Cases": len(group),
                "Valid plans": f"{sum(bool(row.get('valid')) for row in group) / len(group):.0%}",
                "Exact plans": f"{sum(bool(row.get('exact')) for row in group) / len(group):.0%}",
                "Mean latency (ms)": round(mean(latency)) if latency else None,
                "Mean tokens (measured cases)": round(mean(tokens)) if tokens else None,
            })
        st.dataframe(summaries, hide_index=True)
    elif not summaries:
        st.info("Recorded Task 2 results are unavailable.")

    with st.expander("Estimate monthly token cost from the current session"):
        events = load_rows(active.log)
        turns = [event for event in events if event.get("event") == "reply"]
        calls = [event for event in events if event.get("event") == "model_end"]
        prices = st.columns(3)
        daily = prices[0].number_input("Requests per day", min_value=1, value=100)
        input_price = prices[1].number_input("Input USD per 1M tokens", min_value=0.0, value=0.0)
        output_price = prices[2].number_input("Output USD per 1M tokens", min_value=0.0, value=0.0)
        if turns and calls and all(row["input_tokens"] is not None and row["output_tokens"] is not None
                                   for row in calls):
            input_tokens = sum(row["input_tokens"] for row in calls) / len(turns)
            output_tokens = sum(row["output_tokens"] for row in calls) / len(turns)
            monthly = daily * 30 * (input_tokens * input_price + output_tokens * output_price) / 1_000_000
            st.metric("Estimated monthly token cost", f"${monthly:,.2f}")
            st.caption("30 days at the measured token rate per completed turn. Local hosting costs are separate.")
        else:
            st.info("A session with complete model token counts is needed for this estimate.")

    with st.expander("Compare memory history strategies"):
        _history_view(active, key="active_history")

    with st.expander("Assignment scenario checklist and archive"):
        st.markdown((ROOT / "data" / "test_plan.md").read_text(encoding="utf-8").split(
            "## Existing automated regression cases", 1
        )[-1])
        for name in ("full-test-run.txt", "task3-reliability.txt", "task4-memory.txt"):
            path = ROOT / "evidence" / "final-run" / name
            if path.is_file():
                st.download_button(f"Download recorded {name}", path.read_bytes(), file_name=name)


def show() -> None:
    """Lay out the demo controls and the scenario, trace, and evaluation tabs."""
    active = st.session_state["customer_session"]
    st.title("Demo & Evidence")
    _session_controls(active)
    scenarios, trace, evaluation = st.tabs(["Scenario runner", "Current session trace", "Evaluation"])
    with scenarios:
        _scenario_view(active)
    with trace:
        _audit_view([active])
    with evaluation:
        _evaluation_view(active)


if __name__ == "__main__":
    show()
