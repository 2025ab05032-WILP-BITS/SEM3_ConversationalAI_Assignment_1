"""Validate read-only plans produced by the model against the current turn."""

from dataclasses import dataclass, field
from enum import Enum
import json
import re

from .bill_review import BILL_ISSUE, BILL_TOPIC, MISSING_USAGE, REFERENCE, REVIEW_TOPIC, STATUS, USAGE_WORDS, _amount
from .contracts import normalize_code, parse_date, parse_period
from .memory import PREFERENCE_KEYS


BILL_WORDS = re.compile(r"\b(?:bills?|balances?|amounts?\s+(?:owed|due)|owe|arrears|invoices?)\b", re.I)
OUTAGE_WORDS = re.compile(
    r"\b(?:outages?|blackouts?|power\s+cuts?|power\s+(?:is\s+)?(?:out|off|down)|(?:electricity|power) supply)\b",
    re.I,
)
BILL_ID = re.compile(r"\bB[0-9]+\b", re.I)
BILL_PERIOD = re.compile(r"\b[0-9]{4}-[0-9]{2}(?![-\w])")
CONDITIONAL = re.compile(r"\b(?:if|unless|provided that|otherwise|in case|only when)\b", re.I)
CLEAR_CLAUSE = re.compile(
    r"\b(?:if not|if no (?:power )?outage|if (?:there is|there's) no (?:power )?outage"
    r"|if (?:it is|it's|the area is) clear|if (?:the )?power is (?:on|working))\b", re.I,
)
ACTIVE_CLAUSE = re.compile(
    r"\b(?:if so|if yes|if (?:there is|there's) an outage|if (?:it is|it's) active)\b", re.I,
)
READING_WORDS = re.compile(r"\b(?:submit|save|record|meter\s+reading|reading)\b", re.I)
READING_VALUE = re.compile(r"(?<!\d)([0-9]{1,6})(?!\d)")

AREA_FOLLOWUP = re.compile(r"\b(?:that|same|previous) (?:outage )?area\b", re.I)
MEMORY_FORGET = re.compile(r"\b(?:forget|delete|remove|do not remember|don['’]t remember)\b", re.I)
MEMORY_SAVE = re.compile(r"\b(?:remember|save|set|prefer)\b", re.I)
MEMORY_ALL = re.compile(r"\b(?:all(?: my)? preferences|everything)\b", re.I)
STYLE_WORDS = {"BRIEF": r"\b(?:brief|short|concise)\b", "DETAILED": r"\b(?:detailed|thorough|long)\b"}


class IntentKind(str, Enum):
    BILL = "bill_lookup"
    BILL_REVIEW = "bill_review"
    OUTAGE = "outage_lookup"
    READING = "reading_submit"
    MEMORY = "memory"
    UNSUPPORTED = "unsupported"


class Condition(str, Enum):
    ACTIVE = "outage_active"
    CLEAR = "outage_clear"


@dataclass(frozen=True)
class Dependency:
    after: int
    condition: Condition


@dataclass(frozen=True)
class Intent:
    kind: IntentKind
    bill_id: str | None = None
    period: str | None = None
    area: str | None = None
    reading_kwh: int | None = None
    reading_date: str | None = None
    meter_id: str | None = None
    when: Dependency | None = None
    claimed_units: int | None = None
    memory_action: str | None = None
    memory_key: str | None = None
    memory_value: str | None = None
    grounding: tuple[tuple[str, str], ...] = field(default=(), compare=False)


class PlanError(ValueError):
    """An invalid model response, identified by a safe code."""

    def __init__(self, code: str):
        """Keep the validation code available for audit events and prompt repair."""
        super().__init__(code)
        self.code = code


def _unique_object(pairs):
    """Reject repeated JSON keys before their values can be overwritten."""
    result = {}
    for key, value in pairs:
        if key in result:
            raise PlanError("DUPLICATE_KEY")
        result[key] = value
    return result


def _normalized_arg(key: str, value: object) -> str:
    """Validate a plan's text argument and convert it to its canonical form."""
    if not isinstance(value, str) or len(value) > 40:
        raise PlanError("INVALID_ARGUMENT")
    try:
        normalized = parse_period(value) if key == "period" else normalize_code(value)
    except ValueError as error:
        raise PlanError("INVALID_ARGUMENT") from error
    return normalized


def _text_has(value, text):
    """Check for the value as a standalone token in the customer's message."""
    return re.search(rf"(?<![\w-]){re.escape(value)}(?![\w-])", text, re.I) is not None


def _grounded_arg(key, value, text, known_areas, memory_sources):
    """Check that a model argument is supported by the message or an allowed memory source."""
    normalized = _normalized_arg(key, value)
    if _text_has(normalized, text):
        return normalized, "text"
    source = memory_sources.get(key, {}).get(normalized)
    if source not in ({"history", "preference"} if key == "area" else {"history"}):
        raise PlanError("UNGROUNDED_ARGUMENT")
    if key == "area" and (normalized not in known_areas or any(_text_has(area, text) for area in known_areas)):
        raise PlanError("UNGROUNDED_ARGUMENT")
    return normalized, source


def _memory_intent(args, text, known_areas):
    """Validate a requested preference action and convert it into a memory intent."""
    if not isinstance(args, dict) or set(args) - {"action", "key", "value"}:
        raise PlanError("INVALID_ARGUMENT")
    action, key, value = args.get("action"), args.get("key"), args.get("value")
    if key is not None and (not isinstance(key, str) or key not in PREFERENCE_KEYS):
        raise PlanError("INVALID_ARGUMENT")
    if value is not None and action != "save":
        raise PlanError("INVALID_ARGUMENT")
    if action == "save":
        if not MEMORY_SAVE.search(text) or key is None or not isinstance(value, str):
            raise PlanError("UNGROUNDED_INTENT")
        value = _normalized_arg("value", value)
        if key == "preferred_area":
            if value not in known_areas or not _text_has(value, text):
                raise PlanError("UNGROUNDED_ARGUMENT")
        elif value not in STYLE_WORDS or not re.search(STYLE_WORDS[value], text, re.I):
            raise PlanError("UNGROUNDED_ARGUMENT")
    elif action == "forget":
        if not MEMORY_FORGET.search(text):
            raise PlanError("UNGROUNDED_INTENT")
        if key is None and not MEMORY_ALL.search(text):
            raise PlanError("UNGROUNDED_ARGUMENT")
        if key == "preferred_area" and not re.search(r"\b(?:area|outage)\b", text, re.I):
            raise PlanError("UNGROUNDED_ARGUMENT")
        if key == "reply_style" and not re.search(r"\b(?:style|reply|replies|answers)\b", text, re.I):
            raise PlanError("UNGROUNDED_ARGUMENT")
    elif action == "recall":
        if key is not None or not re.search(r"\b(?:remember|know|preferences|saved)\b", text, re.I):
            raise PlanError("UNGROUNDED_INTENT")
    elif action == "last_service":
        if key is not None or not (re.search(r"\b(?:last|previous|recent|latest)\b", text, re.I)
                                   and re.search(r"\b(?:service|request)\b", text, re.I)):
            raise PlanError("UNGROUNDED_INTENT")
    else:
        raise PlanError("INVALID_ARGUMENT")
    return Intent(IntentKind.MEMORY, memory_action=action, memory_key=key, memory_value=value)


def _dependency(item: dict, earlier: list[Intent], kind: IntentKind) -> Dependency | None:
    """Resolve a step's condition against an earlier outage lookup in the same plan."""
    if "when" not in item:
        return None
    when = item["when"]
    if (kind not in {IntentKind.BILL, IntentKind.READING}
            or not isinstance(when, dict) or set(when) != {"after", "condition"}):
        raise PlanError("INVALID_CONDITION")
    after = when["after"]
    if type(after) is not int or not 0 <= after < len(earlier):
        raise PlanError("INVALID_CONDITION")
    if earlier[after].kind is not IntentKind.OUTAGE:
        raise PlanError("INVALID_CONDITION")
    try:
        return Dependency(after, Condition(when["condition"]))
    except ValueError as error:
        raise PlanError("INVALID_CONDITION") from error


def _validate_plan(plan: list[Intent], text: str) -> None:
    """Check the plan against business rules and the conditions expressed by the customer."""
    text = text.replace("\u2019", "'")
    bills = [entry for entry in plan if entry.kind is IntentKind.BILL]
    outages = [entry for entry in plan if entry.kind is IntentKind.OUTAGE]
    readings = [entry for entry in plan if entry.kind is IntentKind.READING]
    bill_words = BILL_WORDS.search(text)
    outage_words = OUTAGE_WORDS.search(text) or AREA_FOLLOWUP.search(text)
    if bills and not (bill_words or BILL_ID.search(text)):
        raise PlanError("UNGROUNDED_INTENT")
    if outages and not outage_words:
        raise PlanError("UNGROUNDED_INTENT")
    if readings and not READING_WORDS.search(text):
        raise PlanError("UNGROUNDED_INTENT")

    explicit_bill_ids = {match.group().upper() for match in BILL_ID.finditer(text)}
    explicit_periods = {match.group() for match in BILL_PERIOD.finditer(text)}
    if bills and (explicit_bill_ids - {bill.bill_id for bill in bills}
                  or explicit_periods - {bill.period for bill in bills}):
        raise PlanError("MISSING_BILL_FILTER")

    dependencies = [entry.when for entry in plan if entry.when is not None]
    has_condition = CONDITIONAL.search(text)
    if dependencies and not has_condition:
        raise PlanError("UNGROUNDED_CONDITION")
    if has_condition and outage_words and (bill_words or READING_WORDS.search(text)):
        requested = (bills if bill_words else []) + (readings if READING_WORDS.search(text) else [])
        if (not outages or (bill_words and not bills) or (READING_WORDS.search(text) and not readings)
                or any(entry.when is None for entry in requested)):
            raise PlanError("MISSING_CONDITION")
        clear = bool(CLEAR_CLAUSE.search(text))
        active = bool(ACTIVE_CLAUSE.search(text))
        if clear and active:
            raise PlanError("AMBIGUOUS_CONDITION")
        expected = Condition.CLEAR if clear else Condition.ACTIVE if active else None
        if expected is not None and any(dep.condition is not expected for dep in dependencies):
            raise PlanError("CONDITION_MISMATCH")


def _decode_plan(raw: str):
    """Decode the model's JSON under the size limit and reject duplicate keys."""
    if len(raw) > 16000:
        raise PlanError("OUTPUT_TOO_LONG")
    try:
        return json.loads(raw, object_pairs_hook=_unique_object)
    except PlanError:
        raise
    except (ValueError, RecursionError) as error:
        raise PlanError("INVALID_JSON") from error


def unpack_checks(raw: str) -> tuple[str, bool]:
    """Validate the optional checks envelope and return the ordinary plan and the count signal."""
    value = _decode_plan(raw)
    if not isinstance(value, dict) or set(value) != {"checks", "intents"}:
        raise PlanError("INVALID_SHAPE")
    checks = value["checks"]
    if not isinstance(checks, dict) or set(checks) != {"asks_count", "missing_details", "conditions"}:
        raise PlanError("INVALID_CHECKS")
    count = checks["asks_count"]
    if type(count) is not int or not 1 <= count <= 3:
        raise PlanError("INVALID_CHECKS")
    for name in ("missing_details", "conditions"):
        items = checks[name]
        if (not isinstance(items, list) or len(items) > 3
                or any(not isinstance(item, str) or not 1 <= len(item) <= 80 for item in items)):
            raise PlanError("INVALID_CHECKS")
    intents = value["intents"]
    if not isinstance(intents, list):
        raise PlanError("INVALID_SHAPE")
    return json.dumps({"intents": intents}, ensure_ascii=False), count == len(intents)


def parse_plan(raw: str, text: str, known_areas: frozenset[str], *, max_intents: int = 3,
               memory_sources: dict | None = None) -> tuple[Intent, ...]:
    """Turn model output into ordered intents that Agent can run after validation."""
    value = _decode_plan(raw)
    if not isinstance(value, dict) or set(value) != {"intents"}:
        raise PlanError("INVALID_SHAPE")
    entries = value["intents"]
    if not isinstance(entries, list) or not 1 <= len(entries) <= max_intents:
        raise PlanError("INVALID_SHAPE")

    plan: list[Intent] = []
    for item in entries:
        if (not isinstance(item, dict) or not {"kind", "args"} <= item.keys()
                or item.keys() - {"kind", "args", "when"}):
            raise PlanError("INVALID_SHAPE")
        try:
            kind = IntentKind(item["kind"])
        except ValueError as error:
            raise PlanError("UNKNOWN_INTENT") from error
        args = item["args"]
        if kind is IntentKind.BILL_REVIEW:
            if len(entries) != 1 or "when" in item or not isinstance(args, dict):
                raise PlanError("INVALID_SHAPE")
            if args.keys() - {"bill_id", "period", "claimed_units"} or {"bill_id", "period"} <= args.keys():
                raise PlanError("INVALID_ARGUMENT")
            if not (REFERENCE.search(text) or REVIEW_TOPIC.search(text) and (STATUS.search(text) or BILL_TOPIC.search(text))
                    or BILL_TOPIC.search(text) and BILL_ISSUE.search(text)
                    or MISSING_USAGE.search(text) and USAGE_WORDS.search(text)):
                raise PlanError("UNGROUNDED_INTENT")
            grounded = {key: _grounded_arg(key, value, text, known_areas, {})[0]
                        for key, value in args.items() if key != "claimed_units"}
            claimed = args.get("claimed_units")
            if "claimed_units" in args and (type(claimed) is not int or not 1 <= claimed <= 999999
                                            or _amount(text) != claimed):
                raise PlanError("UNGROUNDED_ARGUMENT")
            plan.append(Intent(kind, claimed_units=claimed, **grounded))
            continue
        if kind is IntentKind.MEMORY:
            if "when" in item or len(entries) != 1:
                raise PlanError("INVALID_SHAPE")
            plan.append(_memory_intent(args, text, known_areas))
            continue
        allowed = {
            IntentKind.BILL: {"bill_id", "period"},
            IntentKind.OUTAGE: {"area"},
            IntentKind.READING: {"reading_kwh", "reading_date", "meter_id"},
            IntentKind.UNSUPPORTED: set(),
        }[kind]
        if not isinstance(args, dict) or args.keys() - allowed:
            raise PlanError("INVALID_ARGUMENT")

        grounded: dict[str, object] = {}
        grounding = []
        if kind is IntentKind.READING:
            for key, arg in args.items():
                if key == "reading_kwh":
                    if type(arg) is not int or not 0 <= arg <= 999999:
                        raise PlanError("INVALID_ARGUMENT")
                    if not READING_VALUE.search(text) or str(arg) not in READING_VALUE.findall(text):
                        raise PlanError("UNGROUNDED_ARGUMENT")
                    grounded[key] = arg
                elif key == "reading_date":
                    if not isinstance(arg, str):
                        raise PlanError("INVALID_ARGUMENT")
                    try:
                        grounded[key] = parse_date(arg).isoformat()
                    except ValueError as error:
                        raise PlanError("INVALID_ARGUMENT") from error
                    if arg not in text:
                        raise PlanError("UNGROUNDED_ARGUMENT")
                else:
                    grounded[key], _ = _grounded_arg(key, arg, text, known_areas, {})
        else:
            for key, arg in args.items():
                grounded[key], source = _grounded_arg(key, arg, text, known_areas, memory_sources or {})
                grounding.append((key, source))
        plan.append(Intent(kind, when=_dependency(item, plan, kind), grounding=tuple(grounding), **grounded))

    _validate_plan(plan, text)
    return tuple(plan)
