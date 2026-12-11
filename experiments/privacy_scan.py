"""Check evidence for dataset names and private fields in audit events."""

import argparse
import csv
import json
from pathlib import Path
import re
import sys
from unicodedata import normalize


ROOT = Path(__file__).resolve().parents[1]
TEXT_TYPES = {".csv", ".json", ".jsonl", ".log", ".md", ".sha256", ".tsv", ".txt"}
FREE_TEXT = {
    "text", "content", "message", "messages", "prompt", "prompt_text", "raw_prompt", "raw_output", "output",
    "model_output", "raw_model_output", "input", "user_input", "request", "request_text", "customer_text",
    "customer_message", "user_message", "response", "response_text", "reply", "reply_text", "raw_response",
    "address", "customer_name", "consumer_name", "stdout", "stderr",
}
PREFERENCE_KEYS = {"preference_value", "preferred_area", "reply_style", "preferences", "saved_preferences"}
PREFERENCE_VALUES = {"NORTH", "EAST", "WEST", "SOUTH", "BRIEF", "DETAILED", "SHORT"}


def folded(value):
    """Return a Unicode-normalised, case-folded, whitespace-collapsed form of a string."""
    return " ".join(normalize("NFKC", value).casefold().split())


def fixture_patterns(root):
    """Build matchers for raw customer names and identifiers from the demo fixtures."""
    customers = json.loads((root / "data/seed.json").read_text(encoding="utf-8"))["customers"]
    ids = {str(row["customer_id"]).strip() for row in customers}
    names = set()
    with (root / "data/Sample_billing_data_45.csv").open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            ids.add(row["Account ID"].strip())
            value = row["Consumer Name & Address"]
            for candidate in (value, re.split(r"[,\r\n;]|\baddress\s*:", value, maxsplit=1, flags=re.I)[0]):
                name = folded(candidate)
                if len(name.split()) >= 2:
                    names.add(name)
    ids.discard("")
    names.discard("")
    return (
        re.compile(r"(?<!\w)(?:" + "|".join(map(re.escape, sorted(ids))) + r")(?!\w)", re.I),
        re.compile(r"(?<!\w)(?:" + "|".join(map(re.escape, sorted(names, key=len, reverse=True))) + r")(?!\w)"),
    )


def audit_path(path):
    """Identify JSONL paths that the scanner should treat as audit logs."""
    name = path.name.lower()
    return path.suffix.lower() == ".jsonl" and (
        any(piece.lower() in {"audit", "audits"} for piece in path.parts[:-1])
        or name == "audit.jsonl" or ".audit." in name or name.startswith("audit-")
    )


def audit_record(row):
    """Recognize the minimum structure of an audit event before inspecting its fields."""
    return isinstance(row, dict) and "event" in row and "session_id" in row and (
        "schema_version" in row or "event_id" in row
    )


def audit_fields(value, parent=""):
    """Find free text and preference values nested inside audit events."""
    if isinstance(value, dict):
        for key, item in value.items():
            name = key.casefold().replace("-", "_")
            # The original session event uses "prompt" for a version label only.
            prompt_tag = name == "prompt" and isinstance(item, str) and re.fullmatch(r"v[0-9]+(?:_steps)?", item)
            if name in FREE_TEXT and not prompt_tag and item is not None:
                yield f"free-text field {name}"
            token_count = parent == "prompt_parts" and type(item) is int and item >= 0
            if name in PREFERENCE_KEYS and item not in (None, "", {}, []) and not token_count:
                yield f"preference value field {name}"
            if name == "value" and parent in {"preference", "pending_preference", "saved_preference"} and item is not None:
                yield "preference value"
            yield from audit_fields(item, name)
    elif isinstance(value, list):
        for item in value:
            yield from audit_fields(item, parent)
    elif isinstance(value, str) and value in PREFERENCE_VALUES:
        yield "literal preference value in audit"


def inspect_file(path, relative, id_pattern, name_pattern):
    """Scan an evidence file and yield the line number and reason for each finding."""
    raw = path.read_bytes()
    text = raw.decode("utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig")
    is_audit = audit_path(relative)
    records = 0
    for number, line in enumerate(text.splitlines(), 1):
        if name_pattern.search(folded(line)):
            yield number, "dataset customer name"
        if not line.strip() or path.suffix.lower() != ".jsonl":
            continue
        try:
            row = json.loads(line)
        except ValueError:
            if is_audit:
                yield number, "invalid audit JSON"
            continue
        if not is_audit and not audit_record(row):
            continue
        records += 1
        if not audit_record(row):
            yield number, "invalid audit event shape"
            continue
        if id_pattern.search(json.dumps(row, ensure_ascii=False)):
            yield number, "raw customer ID in audit"
        for rule in sorted(set(audit_fields(row))):
            yield number, rule
    if is_audit and text.strip() and records == 0:
        yield 1, "audit has no structured records"


def main(argv=None):
    """Scan the requested evidence paths and exit with a failure status if any findings are reported."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", type=Path, nargs="*", default=[ROOT / "evidence"])
    args = parser.parse_args(argv)
    id_pattern, name_pattern = fixture_patterns(ROOT)
    hits = 0
    count = 0
    for location in args.paths:
        if not location.exists():
            parser.error(f"Evidence path does not exist: {location}")
        files = [location] if location.is_file() else sorted(location.rglob("*"))
        for path in files:
            if not path.is_file() or path.suffix.lower() not in TEXT_TYPES:
                continue
            count += 1
            relative = path.relative_to(ROOT) if path.is_relative_to(ROOT) else path
            try:
                for number, rule in inspect_file(path, relative, id_pattern, name_pattern):
                    print(f"{relative}:{number}: {rule}")
                    hits += 1
            except (OSError, UnicodeError) as error:
                print(f"{relative}: unreadable text evidence ({type(error).__name__})")
                hits += 1
    print(f"Scanned {count} text files. Findings: {hits}.")
    return int(bool(hits))


if __name__ == "__main__":
    sys.exit(main())
