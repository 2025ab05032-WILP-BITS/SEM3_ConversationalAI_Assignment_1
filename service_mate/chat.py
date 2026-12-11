"""Run ServiceMate as an interactive or JSONL terminal session."""

import argparse
from dataclasses import replace
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import sys
from urllib.parse import urlsplit
from uuid import uuid4

from .agent import Agent, Reply
from .audit import AuditLog, customer_reference, open_log
from .contracts import parse_date
from .db import open_db, write_database
from .llm import (
    DEFAULT_URL, MODEL_TAG, ModelError, ModelSettings, OllamaInterpreter,
    list_installed_models, resolve_default_model,
)
from .reliability import DEFAULT_FAILURE_RATE, DEFAULT_FAILURE_SEED, FailureSimulator


HELP = (
    "Ask to see a bill, check an outage, or report a bill issue. "
    "Use 'check BR-1042' to look up a request by reference. "
    "Use /cancel to clear a pending request and /exit to leave."
)


class OfflineInterpreter:
    def complete(self, text, *, repair_code, timeout):
        """Report that model generation is unavailable in an offline session."""
        raise ModelError("OFFLINE", "Ollama is disabled for this session.")


def add_chat_command(commands) -> None:
    """Register the terminal chat options and connect the command to run_chat."""
    chat = commands.add_parser("chat", help="Start the ServiceMate terminal assistant.")
    chat.add_argument("--db", type=Path, required=True)
    chat.add_argument("--customer", required=True, help="Scoped demo customer ID.")
    chat.add_argument("--date", help="Session date. Defaults to today's date in India.")
    chat.add_argument(
        "--model", default=os.environ.get("SERVICEMATE_MODEL") or None,
        help="Ollama model tag. Omit for the terminal picker.",
    )
    chat.add_argument("--ollama-url", default=os.environ.get("OLLAMA_BASE_URL") or DEFAULT_URL)
    chat.add_argument("--offline", action="store_true",
                      help="Use direct commands and bill-review chat without starting Ollama.")
    chat.add_argument("--prompt", choices=("v1", "v2", "v3", "v4", "v5", "v6"), default="v5")
    chat.add_argument("--context-tokens", type=int, default=ModelSettings.context_tokens)
    chat.add_argument("--reply-tokens", type=int, default=ModelSettings.reply_tokens)
    chat.add_argument("--few-shot", action="store_true")
    chat.add_argument("--token-count-cache", action="store_true",
                      help="Reuse exact Ollama token counts within the chat session.")
    chat.add_argument("--temperature", type=float, default=0.0)
    chat.add_argument("--seed", type=int, default=34)
    chat.add_argument("--mode", choices=("react", "plan", "baseline"), default="react")
    chat.add_argument("--log", type=Path, default=Path("runtime/chat.jsonl"))
    chat.add_argument("--io", choices=("terminal", "jsonl"), default="terminal")
    chat.add_argument("--failure-rate", type=float, nargs="?", const=DEFAULT_FAILURE_RATE, default=DEFAULT_FAILURE_RATE,
                      help="Backend failure probability. Defaults to 0.20. Use 0 for deterministic demos.")
    chat.add_argument("--failure-seed", type=int, default=DEFAULT_FAILURE_SEED,
                      help="Seed for simulated backend failures. Defaults to 34.")
    chat.add_argument("--no-bill-review", action="store_false", dest="bill_review_enabled",
                      help="Disable the bill review workflow for comparisons.")
    chat.add_argument("--failure-script", action="append", default=[], metavar="TOOL=STEP,STEP",
                      help="Script backend attempts with ok, fail, or submit_reading=commit-timeout. "
                           "Repeat for different tools.")


def _settings(args: argparse.Namespace) -> ModelSettings:
    """Convert terminal options into validated settings for the Ollama client."""
    model = resolve_default_model() if args.model is None else args.model
    if not MODEL_TAG.fullmatch(model):
        raise ValueError("Invalid Ollama model tag.")
    url = urlsplit(args.ollama_url)
    if (url.scheme not in {"http", "https"} or not url.hostname or url.username is not None
            or url.query or url.fragment):
        raise ValueError("Use an HTTP or HTTPS Ollama base URL without credentials or a query.")
    if not 0 <= args.temperature <= 2:
        raise ValueError("Temperature must be between 0 and 2.")
    return ModelSettings(
        model=model, base_url=args.ollama_url, prompt=args.prompt,
        few_shot=args.few_shot, temperature=args.temperature, seed=args.seed,
        context_tokens=args.context_tokens, reply_tokens=args.reply_tokens, token_count_cache=args.token_count_cache,
    )


def _choose_model(settings: ModelSettings) -> str | None:
    """Let the terminal user choose from installed Ollama models or exit the picker."""
    models = list_installed_models(settings.base_url)
    if not models:
        raise ModelError(
            "NO_MODELS",
            f"Ollama has no installed models. Run 'ollama pull {settings.model}' to add one.",
        )

    choices = {str(index): name for index, name in enumerate(models, start=1)}
    default = next((number for number, name in choices.items() if name == settings.model), "1")
    print("Installed Ollama models:")
    for number, name in choices.items():
        print(f"  {number}. {name}")

    while True:
        try:
            answer = input(f"Choose a model [{default}], or q to quit: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return None
        if answer.casefold() in {"q", "/exit"}:
            return None
        selected = choices.get(answer or default)
        if selected is not None:
            return selected
        print("Enter one of the listed model numbers.")


def _output(data: dict) -> None:
    """Emit a JSON line immediately so callers can read the event as it happens."""
    print(json.dumps(data), flush=True)


def _message(line: str, *, structured: bool) -> str:
    """Extract customer text from either a plain line or a JSONL request."""
    if not structured:
        return line
    entry = json.loads(line)
    if not isinstance(entry, dict) or set(entry) != {"text"} or not isinstance(entry["text"], str):
        raise ValueError('Supply one JSON object with a string "text" field.')
    return entry["text"]


def _loop(agent: Agent, session_id: str, *, structured: bool, failure_rate: float, failure_seed: int) -> None:
    """Read terminal requests and send each valid turn to Agent.turn in the selected output format."""
    if structured:
        _output({"event": "session_started", "session_id": session_id,
                 "failure_rate": failure_rate, "failure_seed": failure_seed})
    else:
        print(f"ServiceMate session {session_id}. Type /help for available commands.")
    while True:
        try:
            line = sys.stdin.readline() if structured else input("You> ")
            if structured and not line:
                return
        except (EOFError, KeyboardInterrupt):
            return
        try:
            text = _message(line, structured=structured)
        except (ValueError, RecursionError):
            _output({"event": "error", "code": "INVALID_INPUT",
                     "text": 'Supply one JSON object with a string "text" field.'})
            continue
        command = text.strip().casefold()
        if command in {"/exit", "/close"}:
            return
        reply = Reply(HELP, ("HELP",)) if command == "/help" else agent.turn(text)
        if structured:
            _output({"event": "reply", "session_id": session_id, "turn_index": agent.turn_index,
                     "text": reply.text, "outcomes": reply.outcomes})
        else:
            print(f"ServiceMate> {reply.text}")


def run_chat(args: argparse.Namespace) -> int:
    """Open the account database and audit log, then start the interactive chat loop."""
    settings = _settings(args)
    failures = FailureSimulator(args.failure_rate, args.failure_seed, tuple(args.failure_script))
    session_date = (
        parse_date(args.date) if args.date
        else datetime.now(timezone(timedelta(hours=5, minutes=30))).date()
    )
    if args.db.resolve() == args.log.resolve():
        raise ValueError("Use separate paths for the database and chat log.")
    use_menu = args.io == "terminal" and args.model is None and not args.offline
    session_id = uuid4().hex
    with write_database(args.db) as (connection, _):
        connection.commit()
        if use_menu:
            model = _choose_model(settings)
            if model is None:
                return 0
            settings = replace(settings, model=model)
        interpreter = OfflineInterpreter() if args.offline else OllamaInterpreter(settings)
        with open_log(args.log) as stream:
            audit = AuditLog(stream, session_id)
            agent = Agent(connection, args.customer, session_date, interpreter, audit,
                          mode=args.mode, session_id=session_id, failures=failures, direct_bills=args.offline,
                          bill_review_enabled=args.bill_review_enabled)
            if not use_menu and not args.offline:
                interpreter.check_available()
            if args.io == "terminal":
                print("Using direct commands." if args.offline else f"Using Ollama model {settings.model}.")
                print(f"V34 backend failure simulation: {args.failure_rate:.0%} (seed {args.failure_seed}).")
            audit.emit(
                "session_started", customer_ref=customer_reference(agent.customer_id),
                session_date=session_date.isoformat(), model=None if args.offline else settings.model, prompt=settings.prompt,
                prompt_sha256=None if args.offline else interpreter.prompt_hash, few_shot=settings.few_shot,
                token_count_cache=settings.token_count_cache,
                temperature=settings.temperature, seed=settings.seed, mode=args.mode,
                failure_rate=args.failure_rate, failure_seed=args.failure_seed,
                failure_scripts=args.failure_script, bill_review_enabled=args.bill_review_enabled,
            )
            try:
                _loop(agent, session_id, structured=args.io == "jsonl",
                      failure_rate=args.failure_rate, failure_seed=args.failure_seed)
            finally:
                audit.emit("session_ended", turn_index=agent.turn_index)
    return 0
