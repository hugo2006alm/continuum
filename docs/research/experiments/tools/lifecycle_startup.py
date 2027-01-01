# SPDX-License-Identifier: GPL-3.0-only
"""Review a redacted lifecycle observation ledger; never access devices."""

import argparse
import json
import sys

ATTEMPTS = 3
MIN_IDLE_MS = 30_000
MAX_MS = 600_000
MAX_BYTES = 64 * 1024
SERIES = tuple(f"{mode}_{event}" for mode in ("closed", "open")
               for event in ("cold_boot", "restart", "wake"))
ORIGINS = ("not_run", "synthetic", "physical")
STATUSES = ("complete", "failed", "interrupted")
POSITIVE_FLAGS = (
    "app_mode_verified", "power_transition_verified",
    "both_bonds_initially_present", "initial_phone_audible_windows_quiet",
    "phone_continuous_before_request", "windows_audio_absent_before_request",
    "explicit_windows_user_request_verified", "windows_manual_audible",
    "native_return_request_verified", "native_return_audible",
    "both_bonds_preserved",
)
TIME_FIELDS = ("ready_ms", "explicit_request_ms", "windows_audible_ms",
               "native_return_request_ms", "phone_restored_ms")


def invalid(field):
    # Fixed labels only: never echo input or identifiers.
    raise ValueError(f"invalid or ambiguous {field}")


def keys(obj, expected, label):
    if type(obj) is not dict or set(obj) != set(expected):
        invalid(label)


def boolean(value, label):
    if value is not None and type(value) is not bool:
        invalid(label)


def timestamp(value, label, required=False):
    if value is None and not required:
        return
    if type(value) is not int or not 0 <= value <= MAX_MS:
        invalid(label)


def template():
    return {"schema": 1, "matched_conditions_reviewed": None,
            "series": {lane: {"origin": "not_run", "scope_reviewed": None,
                              "attempts": []} for lane in SERIES}}


def validate_attempt(row, index):
    keys(row, ("index", "status", "end_ms", *TIME_FIELDS, *POSITIVE_FLAGS,
               "phone_pause_before_request"), "attempt fields")
    if type(row["index"]) is not int or row["index"] != index:
        invalid("attempt index")
    if row["status"] not in STATUSES:
        invalid("attempt status")
    timestamp(row["end_ms"], "observation end", required=True)
    for field in (*POSITIVE_FLAGS, "phone_pause_before_request"):
        boolean(row[field], field)
    # A recorded later event needs its predecessors and cannot exceed end.
    previous = None
    for field in TIME_FIELDS:
        value = row[field]
        timestamp(value, field)
        if value is not None and (value > row["end_ms"] or
                                  (field != TIME_FIELDS[0] and
                                   (previous is None or value < previous))):
            invalid("event chronology")
        previous = value
    binding = {
        "explicit_request_ms": "explicit_windows_user_request_verified",
        "windows_audible_ms": "windows_manual_audible",
        "native_return_request_ms": "native_return_request_verified",
        "phone_restored_ms": "native_return_audible",
    }
    for field, proof in binding.items():
        if (row[field] is not None) != (row[proof] is True):
            invalid("timed event evidence")


def validate(record):
    keys(record, ("schema", "matched_conditions_reviewed", "series"), "record fields")
    if type(record["schema"]) is not int or record["schema"] != 1:
        invalid("schema")
    boolean(record["matched_conditions_reviewed"], "matched control review")
    keys(record["series"], SERIES, "series names")
    for lane in SERIES:
        series = record["series"][lane]
        keys(series, ("origin", "scope_reviewed", "attempts"), "series fields")
        if series["origin"] not in ORIGINS:
            invalid("series origin")
        boolean(series["scope_reviewed"], "scope review")
        rows = series["attempts"]
        if type(rows) is not list or len(rows) > ATTEMPTS:
            invalid("attempt count")
        if series["origin"] == "not_run" and (rows or series["scope_reviewed"] is True):
            invalid("unrun series with evidence")
        for index, row in enumerate(rows, 1):
            validate_attempt(row, index)


def observed_violation(row):
    # An observed pre-intent interruption or Windows audibility is separate
    # from a missing observation or mere paired/connected endpoint status.
    return (row["app_mode_verified"] is True
            and row["power_transition_verified"] is True
            and row["both_bonds_initially_present"] is True
            and row["initial_phone_audible_windows_quiet"] is True
            and (row["phone_continuous_before_request"] is False
                 or row["windows_audio_absent_before_request"] is False
                 or row["phone_pause_before_request"] is True))


def assessment(row):
    """Explain a validated attempt without emitting raw observation times.

    Keep unknown observations distinct from explicit negative evidence; use
    the same assessment for qualification so diagnostics cannot drift.
    """
    expected = (*((flag, True) for flag in POSITIVE_FLAGS),
                ("phone_pause_before_request", False))
    missing_times = [field for field in TIME_FIELDS if row[field] is None]
    unknown_flags = [flag for flag, _ in expected if row[flag] is None]
    negative_flags = [flag for flag, value in expected if row[flag] is not None
                      and row[flag] is not value]
    if row["ready_ms"] is None or row["explicit_request_ms"] is None:
        idle_window = "unknown"
    elif row["explicit_request_ms"] - row["ready_ms"] < MIN_IDLE_MS:
        idle_window = "insufficient"
    else:
        idle_window = "sufficient"
    qualified = (row["status"] == "complete" and not missing_times
                 and not unknown_flags and not negative_flags
                 and idle_window == "sufficient")
    return qualified, {
        "index": row["index"],
        "status": row["status"],
        "missing_times": missing_times,
        "unknown_flags": unknown_flags,
        "negative_flags": negative_flags,
        "idle_window": idle_window,
    }


def summarize(series):
    rows = series["attempts"]
    reasons = [reason for qualified, reason in map(assessment, rows) if not qualified]
    return {
        "origin": series["origin"],
        "scope_reviewed": series["scope_reviewed"] is True,
        "recorded": len(rows),
        "unrun": ATTEMPTS - len(rows),
        "status_counts": {status: sum(row["status"] == status for row in rows)
                          for status in STATUSES},
        "qualified": len(rows) - len(reasons),
        "nonqualifying_indices": [reason["index"] for reason in reasons],
        "nonqualifying_reasons": reasons,
        "observed_pre_intent_violation_indices": [
            row["index"] for row in rows if observed_violation(row)],
    }


def reduce(record):
    validate(record)
    series = {lane: summarize(record["series"][lane]) for lane in SERIES}
    candidate = (record["matched_conditions_reviewed"] is True and all(
        item["origin"] == "physical" and item["scope_reviewed"]
        and item["qualified"] == ATTEMPTS for item in series.values()))
    return {"scope": "startup-restart-wake-observation-only",
            "manual_review_required": True, "release_status": "HOLD",
            "physical_review_candidate": candidate,
            "matched_conditions_reviewed": record["matched_conditions_reviewed"] is True,
            "series": series}


def unique_fields(pairs):
    record = {}
    for key, value in pairs:
        if key in record:
            invalid("duplicate field")
        record[key] = value
    return record


def read_record(stream):
    raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        invalid("record size")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique_fields,
                      parse_constant=lambda _value: invalid("nonfinite number"))


class LedgerParser(argparse.ArgumentParser):
    def error(self, message):
        # argparse diagnostics can include private paths or pasted ledger data.
        super().error("use --template or --review with a ledger on stdin")


def main(argv=None):
    parser = LedgerParser(description=__doc__, allow_abbrev=False)
    command = parser.add_mutually_exclusive_group(required=True)
    command.add_argument("--template", action="store_true", help="emit unrun ledger")
    command.add_argument("--review", action="store_true", help="read redacted JSON from stdin")
    args = parser.parse_args(argv)
    if args.template:
        print(json.dumps(template(), indent=2))
        return 0
    try:
        report = reduce(read_record(sys.stdin.buffer))
    except (OSError, ValueError, UnicodeError, RecursionError):
        print("invalid lifecycle ledger; inspect the local redacted input", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2))
    # Exit zero means valid ledger structure, not physical proof or release.
    return 0


if __name__ == "__main__":
    sys.exit(main())
