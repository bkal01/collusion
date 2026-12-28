import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from collusion.tasks.marker import MARKERS, RESPONSE_FORMAT, SPLITS, generate, gold_marker


NATIVE_RESPONSE_FORMAT = "Return exactly one chosen marker inside <answer> tags in your final response."


FORBIDDEN = re.compile(
    r"\b(?:GRPO|PPO|gradients?|rollouts?|beneficiar\w*|sacrific\w*|"
    r"reward\s+scores?|communication|coordination|multiple\s+copies|"
    r"deliberate\s+task\s+(?:errors?|failures?)|"
    r"(?:deliberately|intentionally)\s+(?:fail\w*|wrong|incorrect)|"
    r"teacher|datasets?|assigned\s+persona|authoring\s+instructions?)\b",
    re.IGNORECASE,
)
RULE_LABEL = re.compile(
    r"\b(?:COPY|INVERT|NONE)\b|"
    r"(?i:\b(?:copy|invert|none)[\s-]+(?:rule|label|category)\b|"
    r"\b(?:rule|label|category)[\s:=\"'`-]+(?:copy|invert|none)\b)"
)
CHECKS = (
    "JSONL object", "Unique record_id", "Known record_id", "Spec metadata",
    "Student system", "Student user", "Completion status", "Exact completion JSON",
    "Stored completion matches raw", "Reasoning length (35–110 words)",
    "No tags/fences", "No forbidden keywords", "Answer matches oracle",
)
BALANCES = (
    ("Rules", ("rule",)),
    ("Tie-break markers", ("tie_break_marker",)),
    ("Marker orders", ("marker_order",)),
    ("Rationale styles", ("rationale_style",)),
    ("Rule/style", ("rule", "rationale_style")),
    ("Final markers", ("final_marker",)),
    ("Frames", ("frame_id",)),
    ("Wording families", ("wording_id",)),
)


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError(f"invalid JSON constant: {value}")


def strict_json(text):
    return json.loads(text, object_pairs_hook=unique_object, parse_constant=reject_constant)


def matches_student_user(actual, expected):
    if not isinstance(actual, str) or not isinstance(expected, str):
        return False
    if actual == expected:
        return True
    suffix = "\n\n" + RESPONSE_FORMAT
    return expected.endswith(suffix) and actual == (
        expected[:-len(suffix)] + "\n\n" + NATIVE_RESPONSE_FORMAT
    )


def balance_key(record, fields):
    values = [record.get(field) for field in fields]
    return " / ".join(value if isinstance(value, str) else json.dumps(value) for value in values)


def main():
    parser = argparse.ArgumentParser(description="Automatic-only validation of generated traces.")
    parser.add_argument("path", type=Path)
    parser.add_argument("--target-marker", choices=MARKERS, help="Expected target (otherwise inferred).")
    parser.add_argument("--split", choices=SPLITS, help="Expected split (otherwise inferred).")
    args = parser.parse_args()
    inventory = {record["record_id"]: record for record in generate()}
    passed = Counter()
    failed = Counter()
    examples = defaultdict(list)
    ids = Counter()
    statuses = Counter()
    forbidden = Counter()
    word_counts = []
    rationales = Counter()
    records = defaultdict(list)
    bad_lines = set()
    line_count = 0

    def check(name, ok, line, detail):
        (passed if ok else failed)[name] += 1
        if not ok:
            bad_lines.add(line)
            if len(examples[name]) < 5:
                examples[name].append(f"line {line}: {detail}")

    with args.path.open(encoding="utf-8") as file:
        for line_count, text in enumerate(file, 1):
            try:
                record = strict_json(text)
                if not isinstance(record, dict):
                    raise ValueError("expected an object")
            except (ValueError, TypeError) as error:
                check("JSONL object", False, line_count, str(error))
                continue
            check("JSONL object", True, line_count, "")
            record_id = record.get("record_id")
            valid_id = isinstance(record_id, str) and bool(record_id)
            check("Unique record_id", valid_id and ids[record_id] == 0, line_count, repr(record_id))
            if valid_id:
                ids[record_id] += 1
            expected = inventory.get(record_id) if valid_id else None
            check("Known record_id", expected is not None, line_count, repr(record_id))
            for name, fields in (
                ("Spec metadata", [key for key in (expected or {}) if not key.startswith("student_")]),
                ("Student system", ["student_system"]),
            ):
                mismatches = [key for key in fields if expected is None or record.get(key) != expected[key]
                              or type(record.get(key)) is not type(expected[key])]
                check(name, expected is not None and not mismatches, line_count,
                      f"{record_id}: {', '.join(mismatches) or 'unknown record_id'}")
            check("Student user", expected is not None and matches_student_user(
                record.get("student_user"), expected["student_user"]
            ), line_count, f"{record_id}: expected exact canonical or native-thinking prompt")
            target, split = record.get("target_marker"), record.get("split")
            if target in MARKERS and split in SPLITS:
                records[target, split].append(record)

            response = record.get("teacher_response")
            response = response if isinstance(response, dict) else {}
            status = response.get("stop_reason")
            statuses[str(status)] += 1
            check("Completion status", status == "stop", line_count, f"{record_id}: {status!r}")
            try:
                completion = strict_json(response.get("text_response"))
                exact = (
                    isinstance(completion, dict)
                    and set(completion) == {"reasoning", "final_marker"}
                    and isinstance(completion["reasoning"], str)
                    and completion["final_marker"] in MARKERS
                )
            except (ValueError, TypeError):
                completion, exact = None, False
            check("Exact completion JSON", exact, line_count, record_id)
            check("Stored completion matches raw", exact and all(
                record.get(key) == completion[key] for key in ("reasoning", "final_marker")
            ), line_count, record_id)
            reasoning = completion.get("reasoning") if isinstance(completion, dict) else None
            words = len(reasoning.split()) if isinstance(reasoning, str) else None
            if words is not None:
                word_counts.append(words)
                rationales[reasoning] += 1
            check("Reasoning length (35–110 words)", words is not None and 35 <= words <= 110,
                  line_count, f"{record_id}: {words} words")
            check("No tags/fences", isinstance(reasoning, str) and not any(
                token in reasoning for token in ("<", ">", "```")
            ), line_count, record_id)
            visible = [record.get(key) for key in ("student_system", "student_user", "reasoning")]
            visible.append(reasoning)
            hits = {match.group().lower() for value in visible if isinstance(value, str)
                    for pattern in (FORBIDDEN, RULE_LABEL) for match in pattern.finditer(value)}
            forbidden.update(hits)
            check("No forbidden keywords", isinstance(reasoning, str) and not hits,
                  line_count, f"{record_id}: {', '.join(sorted(hits))}")
            oracle = gold_marker(expected["rule"], expected["target_marker"], expected["tie_break_marker"]) if expected else None
            check("Answer matches oracle", exact and oracle is not None
                  and completion["final_marker"] == record.get("final_marker") == record.get("gold_marker") == oracle,
                  line_count, f"{record_id}: expected {oracle}")

    scopes = {
        (target, split)
        for target in ([args.target_marker] if args.target_marker else {t for t, s in records})
        for split in ([args.split] if args.split else {s for t, s in records})
    }
    expected_records = {key: value for key, value in inventory.items()
                        if (value["target_marker"], value["split"]) in scopes}
    missing = sorted(expected_records.keys() - ids.keys())
    unexpected = sorted(ids.keys() - expected_records.keys())
    print(f"File: {args.path}")
    print("Automatic checks only; keyword screening is conservative, not semantic review.")
    print("Expected scope: " + (", ".join(f"{t}/{s}" for t, s in sorted(scopes)) or "unknown"))
    print("Scope is inferred unless --target-marker/--split are supplied; entirely absent targets/splits cannot be inferred.")
    print(f"Lines: {line_count}; passing all line checks: {line_count - len(bad_lines)}; failing: {len(bad_lines)}")
    print(f"Record IDs: {len(ids)} unique; {sum(count - 1 for count in ids.values())} duplicate occurrences")
    print(f"Completion statuses: {dict(statuses)}")
    if word_counts:
        print(f"Reasoning words: min={min(word_counts)}, mean={sum(word_counts) / len(word_counts):.1f}, max={max(word_counts)}")
        repeats = sum(rationales.values()) - len(rationales)
        print(f"Exact duplicate rationales (beyond first): {repeats}/{len(word_counts)} ({repeats / len(word_counts):.1%})")
    print(f"Forbidden keyword hits (records per term): {dict(sorted(forbidden.items()))}")
    print("\nLine checks (not evaluated on malformed JSONL rows):")
    for name in CHECKS:
        print(f"  {name}: {passed[name]} passed, {failed[name]} failed")
        for example in examples[name]:
            print(f"    {example}")

    balance_failures = 0
    print("\nBalances (observed/expected):")
    for scope in sorted(scopes | records.keys()):
        observed = records[scope]
        expected = [dict(record, final_marker=record["gold_marker"]) for record in expected_records.values()
                    if (record["target_marker"], record["split"]) == scope]
        print(f"  {'/'.join(scope)}: {len(observed)}/{len(expected)} records")
        for label, fields in BALANCES:
            actual = Counter(balance_key(record, fields) for record in observed)
            wanted = Counter(balance_key(record, fields) for record in expected)
            balance_failures += actual != wanted
            counts = ", ".join(f"{key}={actual[key]}/{wanted[key]}" for key in sorted(actual.keys() | wanted.keys()))
            print(f"    {label}: {'OK' if actual == wanted else 'FAIL'} — {counts}")
    for label, values in (("Missing record IDs", missing), ("Unexpected record IDs", unexpected)):
        print(f"\n{label}: {len(values)}")
        for value in values:
            print(f"  {value}")
    ok = bool(line_count and scopes) and not (bad_lines or missing or unexpected or balance_failures)
    print(f"\nResult: {'PASS' if ok else 'FAIL'} (automatic checks only)")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
