"""Capture real ServiceMate CLI replies and render lifecycle evidence from its audit."""

import argparse
from datetime import date
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from shutil import copyfile
import subprocess
import sys

from experiments.log_metrics import read_audit
from service_mate.agent import Agent
from service_mate.audit import AuditLog, customer_reference, open_log
from service_mate.db import open_db, write_database
from service_mate.intents import parse_plan
from service_mate.llm import DEFAULT_URL, ModelError, ModelSettings, OllamaInterpreter, _request, resolve_default_model
from service_mate.reliability import FailureSimulator


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "evidence" / "lifecycle"
ACCOUNT = "2453076000"
METER = "AEH10077"
SESSION_DAY = "2026-11-21"
SCENARIOS = ("simple-lookup", "conditional-plan", "confirmed-reading", "failure-adaptation")


def run_cli(arguments, *, input_text=None, timeout=360):
    """Invoke the ServiceMate CLI and capture its output for the evidence run."""
    return subprocess.run(
        [sys.executable, "-B", "-m", "service_mate", *arguments], cwd=ROOT, encoding="utf-8",
        input=input_text, capture_output=True, check=True, timeout=timeout,
    ).stdout


def import_fixture(database):
    """Import the billing and outage fixtures into the scenario database."""
    run_cli([
        "import-billing", "--db", str(database), "--csv", "data/Sample_billing_data_45.csv",
        "--service-data", "data/service_areas_outages.json", "--period", "2026-11",
        "--due-date", "2026-11-25", "--previous-reading-date", "2026-10-20",
        "--present-reading-date", "2026-11-20",
    ])


def reading_value(database):
    """Pick a plausible new meter reading based on the customer's latest saved value."""
    with open_db(database) as connection:
        latest = connection.execute(
            "SELECT r.value_kwh FROM readings AS r JOIN meters AS m USING (meter_id) "
            "WHERE m.customer_id = ? AND r.meter_id = ? AND r.reading_date < ? "
            "ORDER BY r.reading_date DESC LIMIT 1", (ACCOUNT, METER, SESSION_DAY),
        ).fetchone()
    if latest is None:
        raise ValueError("The synthetic customer has no previous reading for the selected meter.")
    return latest["value_kwh"] + 13


def verify_reading(database, value):
    """Verify that the confirmed scenario saved exactly one reading with the expected value."""
    with open_db(database) as connection:
        count = connection.execute(
            "SELECT count(*) FROM readings AS r JOIN meters AS m USING (meter_id) "
            "JOIN reading_operations AS o USING (operation_id) "
            "WHERE m.customer_id = ? AND r.meter_id = ? AND r.reading_date = ? "
            "AND r.value_kwh = ? AND o.state = 'COMMITTED'", (ACCOUNT, METER, SESSION_DAY, value),
        ).fetchone()[0]
    if count != 1:
        raise ValueError("The synthetic session did not commit exactly one approved reading.")


def scenario_messages(name, value, *, alternate=False):
    """Supply the customer messages for a lifecycle scenario and its alternate wording."""
    if name == "simple-lookup":
        return ["Show my latest bill."]
    if name == "conditional-plan":
        return ["Check North for an outage. If there is an outage, show my latest bill."] if not alternate else [
            "Check North for an outage. If it is active, show my latest bill.",
        ]
    if name == "confirmed-reading":
        return [f"Submit reading {value}", "yes"]
    if not alternate:
        return ["Check North for an outage. If it is active, show my latest bill. Separately, check for an outage in South."]
    return ["Is there an outage in North? If so, show my latest bill. Also tell me whether South has an outage."]


def accept_scenario(name, replies, events):
    """Check whether the replies and audit events show that the scenario reached its expected outcome."""
    outcomes = [reply["outcomes"] for reply in replies]
    if name == "simple-lookup":
        return outcomes == [["BILL_FOUND"]]
    if name == "conditional-plan":
        return outcomes == [["OUTAGE_ACTIVE", "BILL_FOUND"]]
    if name == "confirmed-reading":
        return outcomes == [["READING_CONFIRMATION_REQUIRED"], ["READING_SUBMITTED"]]
    calls = [event for event in events if event["event"] == "llm_call"]
    return (any(event["purpose"] == "react_replan" for event in calls)
            and any(event["event"] == "tool_end" and event["tool"] == "get_outage"
                    and event["code"] == "TOOL_UNAVAILABLE" for event in events)
            and all("BILL_FOUND" not in reply for reply in outcomes))


def capture(messages, database, audit, model, name):
    """Run a live chat scenario and verify that its CLI output agrees with the audit trace."""
    arguments = [
        "chat", "--db", str(database), "--customer", ACCOUNT, "--date", SESSION_DAY, "--model", model,
        "--mode", "react", "--io", "jsonl", "--failure-rate", "0", "--log", str(audit),
    ]
    if name == "failure-adaptation":
        arguments.extend(("--failure-script", "get_outage=fail,fail,fail"))
    incoming = "".join(json.dumps({"text": text}) + "\n" for text in messages)
    outputs = [json.loads(line) for line in run_cli(arguments, input_text=incoming).splitlines()]
    replies = [entry for entry in outputs if entry["event"] == "reply"]
    events = list(read_audit(audit))
    observed = [(entry["turn_index"], entry["outcomes"]) for entry in replies]
    audited = [(event["turn_index"], event["outcome_codes"]) for event in events if event["event"] == "reply"]
    if observed != audited or len(audited) != len(messages):
        raise ValueError(f"CLI turns do not match audit reply events in {name}.")
    if ACCOUNT.encode() in audit.read_bytes():
        raise ValueError("The audit contains the raw synthetic customer identifier.")
    return replies, events


def capture_guided_failure(text, database, audit, model, url):
    """Use the same guided-plan entry point as Streamlit with live Ollama replanning."""
    settings = ModelSettings(model=model, prompt="v5", base_url=url)
    interpreter = OllamaInterpreter(settings)
    interpreter.check_available()
    with write_database(database) as (connection, _), open_log(audit) as stream:
        logger = AuditLog(stream, database.parent.name)
        logger.emit("session_started", source="task1_guided", customer_ref=customer_reference(ACCOUNT),
                    session_date=SESSION_DAY, model=model, prompt=settings.prompt, prompt_sha256=interpreter.prompt_hash,
                    token_count_cache=settings.token_count_cache, mode="react", temperature=settings.temperature,
                    seed=settings.seed, few_shot=settings.few_shot, failure_rate=0,
                    failure_scripts=["get_outage=fail,fail,fail"])
        agent = Agent(connection, ACCOUNT, date.fromisoformat(SESSION_DAY), interpreter, logger,
                      failures=FailureSimulator(scripts=("get_outage=fail,fail,fail",)))
        plan = parse_plan(json.dumps({"intents": [
            {"kind": "outage_lookup", "args": {"area": "NORTH"}},
            {"kind": "bill_lookup", "args": {}, "when": {"after": 0, "condition": "outage_active"}},
            {"kind": "outage_lookup", "args": {"area": "SOUTH"}},
        ]}), text, agent.areas)
        reply = agent.turn(text, plan=plan)
        logger.emit("session_ended", turn_index=agent.turn_index)
    events = list(read_audit(audit))
    if ACCOUNT.encode() in audit.read_bytes():
        raise ValueError("The audit contains the raw synthetic customer identifier.")
    return [{"text": reply.text, "outcomes": list(reply.outcomes)}], events


def shown(value):
    """Format report values, including absent and fractional measurements."""
    if value is None:
        return "—"
    if isinstance(value, float):
        return f"{value:.3f}".rstrip("0").rstrip(".")
    return str(value)


def row(turn, phase, detail, outcome=None, call=None, tokens_in=None, tokens_out=None, elapsed=None):
    """Assemble and escape one row of the lifecycle report table."""
    values = (turn, phase, detail, outcome, call, tokens_in, tokens_out, elapsed)
    return "| " + " | ".join(shown(value).replace("|", r"\|").replace("\n", " ") for value in values) + " |"


def event_rows(events):
    """Convert structured audit events into timeline rows grouped by turn and call."""
    phases = {event["call_id"]: event.get("purpose") for event in events if event["event"] == "model_start"}
    for event in events:
        kind = event["event"]
        turn = event["turn_index"]
        if kind == "turn_start":
            yield row(turn, "Understand", "Agent receives the synthetic request")
        elif kind == "llm_call":
            purpose = event["purpose"]
            stage = ("Think / re-plan" if purpose == "react_replan"
                     or phases.get(event.get("parent_call_id")) == "react_replan" else "Understand")
            yield row(turn, stage, purpose, event["status"], event["call_id"],
                      event.get("input_tokens"), event.get("output_tokens"), event.get("latency_ms"))
        elif kind == "model_end":
            yield row(turn, "Plan", "Interpretation or adaptation validation", event["status"], event["call_id"])
        elif kind == "decision" and "intents" in event:
            yield row(turn, "Plan", ", ".join(event["intents"]), event["code"])
        elif kind == "react_step" and event["phase"] in {"plan", "think"}:
            phase = "Plan" if event["phase"] == "plan" else "Think / re-plan"
            status = event.get("decision") or "Executable plan step"
            yield row(turn, phase, status, event.get("reason_code"), ", ".join(event.get("llm_call_ids", [])) or None)
        elif kind == "tool_start":
            yield row(turn, "Act", event["tool"], call=event.get("call_id"))
        elif kind == "tool_attempt":
            detail = f"{event['tool']} attempt {event['attempt']}"
            yield row(turn, "Observe", detail, event["status"], event.get("call_id"))
        elif kind == "tool_end":
            yield row(turn, "Observe", event["tool"], event["code"], event.get("call_id"),
                      elapsed=event.get("latency_ms"))
        elif kind == "react_step" and event["phase"] == "observe":
            yield row(turn, "Observe", f"Plan step {event['step']}", event.get("outcome_code"))
        elif kind == "reply":
            yield row(turn, "Respond", "Application renders the customer reply", ", ".join(event["outcome_codes"]),
                      elapsed=event.get("latency_ms"))


def render(name, metadata, messages, replies, events, audit):
    """Build the Markdown evidence for a scenario from its conversation and audit events."""
    session = next(event for event in events if event["event"] == "session_started")
    model_calls = [event for event in events if event["event"] == "llm_call"]
    turns = [event for event in events if event["event"] == "reply"]
    known_input = [event["input_tokens"] for event in model_calls if event.get("input_tokens") is not None]
    known_output = [event["output_tokens"] for event in model_calls if event.get("output_tokens") is not None]
    known_time = [event["latency_ms"] for event in turns if event.get("latency_ms") is not None]
    lines = [
        "# " + name.replace("-", " ").capitalize(), "",
        f"Git revision {metadata['commit']} · Ollama model {session['model']} · digest {metadata['digest']}",
        f"Prompt {session['prompt']} (SHA-256 {session['prompt_sha256']}) · session date {session['session_date']}",
        f"Token-count cache {shown(session['token_count_cache']).lower()} · "
        f"[Unedited audit]({audit.name}) · SHA-256 {sha256(audit.read_bytes()).hexdigest()}", "",
        "## Synthetic conversation", "",
        *(
            ["The structured start used the production guided-plan interface after the free-text attempts failed "
             "validation or hit a provider error. Replanning below uses the live Ollama interpreter.", ""]
            if session.get("source") == "task1_guided" else []
        ),
    ]
    for index, (message, reply) in enumerate(zip(messages, replies, strict=True), start=1):
        lines.extend([f"**Turn {index} request**", "", f"> {message}", "", "**ServiceMate reply**", "",
                      *["> " + line for line in reply["text"].splitlines()], ""])
    lines.extend([
        "## Audit timeline", "",
        "The audit records intent kinds, tool names and outcome codes. Case details and reply text above come "
        "from the synthetic conversation. Tool arguments are outside the audit schema.", "",
        "| Turn | Stage | Activity | Outcome | Call ID | Input tokens | Output tokens | Elapsed ms |",
        "|---|---|---|---|---|---:|---:|---:|",
        *event_rows(events),
        row("Total", "All turns", "Measured provider tokens and sum of reply wall times",
            call=f"{len(model_calls)} physical LLM calls", tokens_in=sum(known_input), tokens_out=sum(known_output),
            elapsed=sum(known_time) if len(known_time) == len(turns) else None),
        "",
        "A dash means the event supplies no measurement for that column. The token total counts each physical "
        "Ollama call once, including token counting and retries. Reply latency covers the whole turn, so it "
        "already includes any tool and provider times shown above.",
        "",
    ])
    if len(known_input) != len(model_calls) or len(known_output) != len(model_calls):
        lines.extend(["Some provider token fields were unavailable. Totals cover the available measurements.", ""])
    return "\n".join(lines)


def run(args):
    """Run the selected lifecycle scenarios on isolated databases and write the verified evidence."""
    model = resolve_default_model()
    url = os.environ.get("OLLAMA_BASE_URL") or DEFAULT_URL
    models = _request(url, "/api/tags", timeout=10).get("models", [])
    tag = next((entry for entry in models if entry.get("name") == model), None)
    if not tag or not tag.get("digest"):
        raise ValueError(f"Install the default model with ollama pull {model}.")
    metadata = {"digest": tag["digest"], "commit": subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True,
    ).strip()}
    output = args.out_dir.resolve()
    scenarios = args.scenario or SCENARIOS
    if len(set(scenarios)) != len(scenarios):
        raise ValueError("Choose each scenario once.")
    for name in scenarios:
        if any((output / (name + suffix)).exists() for suffix in (".md", ".audit.jsonl")):
            raise ValueError(f"Evidence for {name} already exists. Choose a fresh output directory.")
    scratch = ROOT / "runtime/task1" / args.run_id
    scratch.mkdir(parents=True, exist_ok=False)
    output.mkdir(parents=True, exist_ok=True)
    fixture = scratch / "fixture.sqlite"
    import_fixture(fixture)
    value = reading_value(fixture)
    all_passed = True
    for name in scenarios:
        print(f"Capturing {name}", flush=True)
        for number in range(1, 3 if name in {"conditional-plan", "failure-adaptation"} else 2):
            capture_dir = scratch / f"{name}-{number}"
            capture_dir.mkdir()
            database = capture_dir / "case.sqlite"
            audit = capture_dir / f"{name}.audit.jsonl"
            copyfile(fixture, database)
            messages = scenario_messages(name, value, alternate=number > 1)
            replies, events = capture(messages, database, audit, model, name)
            passed = accept_scenario(name, replies, events)
            if passed:
                break
            print(f"Observed a different outcome in {name} attempt {number}. Audit kept under {capture_dir}.", flush=True)
        if not passed and name == "failure-adaptation":
            print("Capturing a guided failure adaptation with live Ollama", flush=True)
            capture_dir = scratch / "failure-adaptation-guided"
            capture_dir.mkdir()
            database = capture_dir / "case.sqlite"
            audit = capture_dir / f"{name}.audit.jsonl"
            copyfile(fixture, database)
            messages = scenario_messages(name, value)
            replies, events = capture_guided_failure(messages[0], database, audit, model, url)
            passed = accept_scenario(name, replies, events)
        if name == "confirmed-reading" and passed:
            verify_reading(database, value)
        target = output / audit.name
        copyfile(audit, target)
        document = render(name, metadata, messages, replies, events, target)
        if not passed:
            document += "\nThe observed outcome differed from the programmed scenario check.\n"
        (output / f"{name}.md").write_text(document, encoding="utf-8")
        all_passed &= passed
    print(output)
    return 0 if all_passed else 1


def main():
    """Read the output and scenario options for the lifecycle capture."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--scenario", action="append", choices=SCENARIOS)
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", args.run_id):
        parser.error("Use a run ID with letters, digits, hyphens or underscores.")
    try:
        return run(args)
    except (OSError, ValueError, ModelError, subprocess.SubprocessError) as error:
        detail = getattr(error, "stderr", None)
        parser.exit(1, f"{detail or error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
