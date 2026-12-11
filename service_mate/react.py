"""Check observation-driven decisions before the agent can apply them."""

from dataclasses import dataclass
import json

from .intents import Intent, PlanError, _unique_object, parse_plan


MAX_TOOL_ACTIONS = 6
MAX_REPLAN_CALLS = 3
DEVIATIONS = frozenset({
    "TOOL_UNAVAILABLE", "CIRCUIT_OPEN", "READING_SUBMIT_FAILED", "AREA_UNKNOWN", "CONDITION_UNKNOWN",
    "READING_INVALID", "READING_CONFLICT", "READING_EXPIRED", "BILL_NOT_FOUND",
})
DECISIONS = ("continue", "skip_remaining", "replace_remaining", "ask_user", "stop_and_report")
REASONS = ("TOOL_FAILED_TRY_INDEPENDENT", "DEPENDENCY_UNKNOWN", "NEED_AREA", "NEED_VALUE", "INVALID_INPUT",
           "NOTHING_ELSE_POSSIBLE")
QUESTIONS = ("NEED_AREA", "NEED_VALUE")


@dataclass(frozen=True)
class Adaptation:
    decision: str
    reason: str
    steps: tuple[Intent, ...] = ()
    question: str | None = None


def intent_payload(intent):
    """Convert an intent into the payload sent to the model for replanning."""
    args = {}
    for key in ("bill_id", "period", "area", "reading_kwh", "reading_date", "meter_id", "claimed_units"):
        value = getattr(intent, key)
        if value is not None:
            args[key] = value
    if intent.kind.value == "memory":
        args = {"action": intent.memory_action}
        if intent.memory_key is not None:
            args["key"] = intent.memory_key
        if intent.memory_value is not None:
            args["value"] = intent.memory_value
    result = {"kind": intent.kind.value, "args": args}
    if intent.when is not None:
        result["when"] = {"after": intent.when.after, "condition": intent.when.condition.value}
    return result


def validate_adaptation(content, text, areas, original, next_index):
    """Check that a model adaptation preserves valid dependencies, grounded values, and write permissions."""
    if len(content) > 16000:
        raise PlanError("OUTPUT_TOO_LONG")
    try:
        value = json.loads(content, object_pairs_hook=_unique_object)
    except PlanError:
        raise
    except (ValueError, RecursionError) as error:
        raise PlanError("INVALID_JSON") from error
    if not isinstance(value, dict) or set(value) != {"decision", "reason_code", "new_steps", "question_code"}:
        raise PlanError("INVALID_SHAPE")
    decision, reason, question = value["decision"], value["reason_code"], value["question_code"]
    if decision not in DECISIONS or reason not in REASONS:
        raise PlanError("INVALID_REPLAN_DECISION")
    if (decision == "ask_user" and question not in QUESTIONS
            or decision != "ask_user" and question is not None):
        raise PlanError("INVALID_REPLAN_QUESTION")
    new_steps = value["new_steps"]
    if not isinstance(new_steps, list) or bool(new_steps) != (decision == "replace_remaining"):
        raise PlanError("INVALID_REPLAN_STEPS")
    if new_steps:
        prefix = [intent_payload(intent) for intent in original[:next_index]]
        replacement = parse_plan(json.dumps({"intents": [*prefix, *new_steps]}), text, areas,
                                 max_intents=MAX_TOOL_ACTIONS)
        for step in replacement[next_index:]:
            if step.area is not None and step.area not in areas:
                raise PlanError("UNKNOWN_AREA")
            if step.kind.value in {"reading_submit", "memory", "bill_review"} and step not in original[next_index:]:
                raise PlanError("UNAUTHORIZED_READING_CHANGE")
        return Adaptation(decision, reason, replacement)
    return Adaptation(decision, reason, question=question)
