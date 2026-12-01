"""Validate read-only plans produced by the model against the current turn."""

from dataclasses import dataclass
from enum import Enum
import json
import re

from .contracts import normalize_code, parse_period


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


class IntentKind(str, Enum):
    BILL = "bill_lookup"
    OUTAGE = "outage_lookup"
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
    when: Dependency | None = None


class PlanError(ValueError):
    """An invalid model response, identified by a safe code."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise PlanError("DUPLICATE_KEY")
        result[key] = value
    return result


def _grounded_arg(key: str, value: object, text: str) -> str:
    if not isinstance(value, str) or len(value) > 40:
        raise PlanError("INVALID_ARGUMENT")
    try:
        normalized = parse_period(value) if key == "period" else normalize_code(value)
    except ValueError as error:
        raise PlanError("INVALID_ARGUMENT") from error
    if not re.search(rf"(?<![\w-]){re.escape(normalized)}(?![\w-])", text, re.I):
        raise PlanError("UNGROUNDED_ARGUMENT")
    return normalized


def _dependency(item: dict, earlier: list[Intent], kind: IntentKind) -> Dependency | None:
    if "when" not in item:
        return None
    when = item["when"]
    if kind is not IntentKind.BILL or not isinstance(when, dict) or set(when) != {"after", "condition"}:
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
    text = text.replace("\u2019", "'")
    bills = [entry for entry in plan if entry.kind is IntentKind.BILL]
    outages = [entry for entry in plan if entry.kind is IntentKind.OUTAGE]
    bill_words = BILL_WORDS.search(text)
    outage_words = OUTAGE_WORDS.search(text)
    if bills and not (bill_words or BILL_ID.search(text)):
        raise PlanError("UNGROUNDED_INTENT")
    if outages and not outage_words:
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
    if has_condition and bill_words and outage_words:
        if not bills or not outages or any(entry.when is None for entry in bills):
            raise PlanError("MISSING_CONDITION")
        clear = bool(CLEAR_CLAUSE.search(text))
        active = bool(ACTIVE_CLAUSE.search(text))
        if clear and active:
            raise PlanError("AMBIGUOUS_CONDITION")
        expected = Condition.CLEAR if clear else Condition.ACTIVE if active else None
        if expected is not None and any(dep.condition is not expected for dep in dependencies):
            raise PlanError("CONDITION_MISMATCH")


def parse_plan(raw: str, text: str, known_areas: frozenset[str]) -> tuple[Intent, ...]:
    if len(raw) > 16000:
        raise PlanError("OUTPUT_TOO_LONG")
    try:
        value = json.loads(raw, object_pairs_hook=_unique_object)
    except PlanError:
        raise
    except (ValueError, RecursionError) as error:
        raise PlanError("INVALID_JSON") from error
    if not isinstance(value, dict) or set(value) != {"intents"}:
        raise PlanError("INVALID_SHAPE")
    entries = value["intents"]
    if not isinstance(entries, list) or not 1 <= len(entries) <= 3:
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
        allowed = {
            IntentKind.BILL: {"bill_id", "period"},
            IntentKind.OUTAGE: {"area"},
            IntentKind.UNSUPPORTED: set(),
        }[kind]
        if not isinstance(args, dict) or args.keys() - allowed or len(args) > 1:
            raise PlanError("INVALID_ARGUMENT")
        grounded = {key: _grounded_arg(key, arg, text) for key, arg in args.items()}
        if kind is IntentKind.OUTAGE and "area" not in grounded:
            matches = {area for area in known_areas
                       if re.search(rf"\b{re.escape(area)}\b", text, re.I)}
            if len(matches) == 1:
                grounded["area"] = matches.pop()
        plan.append(Intent(kind, when=_dependency(item, plan, kind), **grounded))

    _validate_plan(plan, text)
    return tuple(plan)
