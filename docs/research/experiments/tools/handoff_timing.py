# SPDX-License-Identifier: GPL-3.0-only
"""Reduce a manually redacted, ordered normal-handoff ledger, not device data."""

import argparse
import json
from statistics import median
import sys

ATTEMPTS = 30
MAX_BYTES = 128 * 1024
WINDOW_MS = 180_000
MEDIAN_TARGET_MS = 2_000
P95_TARGET_MS = 5_000
LEGS = ("windows_phone_to_host", "windows_host_to_phone",
        "apple_phone_to_host", "apple_host_to_phone")
REFERENCE = ("same_accessory_and_phone_reviewed", "matched_conditions_reviewed",
             "synchronized_timing_method_reviewed", "consented_reference_reviewed")
ORIGINS = ("not_run", "synthetic", "physical")
STATUSES = ("complete", "failed", "interrupted")
HANDOFF_BOOLS = ("initial_prior_audible_target_quiet", "intent_verified",
                 "automatic_transfer_observed", "target_audible_prior_quiet")
UNDO_BOOLS = ("native_notice_correct_destination", "prior_route_at_3s",
              "prior_route_at_30s", "no_reclaim_through_30s")
UNDO_TIMES = ("notice_ms", "undo_tap_ms", "undo_audible_ms")


def invalid(field):
    # Fixed field labels only; never echo a supplied key, value, or file path.
    raise ValueError(f"invalid or ambiguous {field}")


def keys(obj, expected, label):
    if type(obj) is not dict or set(obj) != set(expected):
        invalid(label)


def boolean(value, label):
    if value is not None and type(value) is not bool:
        invalid(label)


def time_ms(value, label, required=False):
    if value is None and not required:
        return
    if type(value) is not int or not 0 <= value <= WINDOW_MS:
        invalid(label)


def template():
    return {
        "schema": 1,
        "reference_comparability": dict.fromkeys(REFERENCE),
        "series": {leg: {"origin": "not_run", "scope_and_ledger_reviewed": None,
                         "attempts": []} for leg in LEGS},
    }


def validate_attempt(row, expected_index, notice):
    flags = HANDOFF_BOOLS + (UNDO_BOOLS if notice else ())
    times = ("settled_ms",) + (UNDO_TIMES if notice else ())
    keys(row, ("index", "status", "end_ms", *flags, *times), "attempt fields")
    if type(row["index"]) is not int or row["index"] != expected_index:
        invalid("contiguous attempt index")
    if row["status"] not in STATUSES:
        invalid("attempt status")
    time_ms(row["end_ms"], "attempt end", required=True)
    for flag in flags:
        boolean(row[flag], flag)
    for field in times:
        value = row[field]
        time_ms(value, field)
        if value is not None and value > row["end_ms"]:
            invalid("event after observation end")
    if row["settled_ms"] is not None and (
        row["settled_ms"] == 0 or row["target_audible_prior_quiet"] is not True
    ):
        invalid("settlement without timed audible route observation")
    if not notice:
        return
    # A tap/return without its preceding event cannot be attributed to Undo.
    shown, tap, returned = (row[field] for field in UNDO_TIMES)
    if row["native_notice_correct_destination"] is True and shown is None:
        invalid("native notice without observed time")
    if tap is not None and (shown is None or shown > tap):
        invalid("Undo tap without preceding notice")
    if returned is not None and (tap is None or tap > returned):
        invalid("Undo audio without preceding tap")
    for field, interval in (("prior_route_at_3s", 3_000),
                            ("prior_route_at_30s", 30_000),
                            ("no_reclaim_through_30s", 30_000)):
        # A recorded early reclaim is a negative even if the full window
        # has not elapsed; a positive needs full observation.
        if field == "no_reclaim_through_30s" and row[field] is False:
            interval = 0
        if row[field] is not None and (
            returned is None or row["end_ms"] < returned + interval
        ):
            invalid("Undo observation window absent")


def validate(record):
    keys(record, ("schema", "reference_comparability", "series"), "record fields")
    if type(record["schema"]) is not int or record["schema"] != 1:
        invalid("schema")
    comparability = record["reference_comparability"]
    keys(comparability, REFERENCE, "comparison fields")
    for field in REFERENCE:
        boolean(comparability[field], field)
    keys(record["series"], LEGS, "series names")
    for leg in LEGS:
        series = record["series"][leg]
        keys(series, ("origin", "scope_and_ledger_reviewed", "attempts"), "series fields")
        if series["origin"] not in ORIGINS:
            invalid("series origin")
        boolean(series["scope_and_ledger_reviewed"], "scope and attempt ledger review")
        rows = series["attempts"]
        if type(rows) is not list or len(rows) > ATTEMPTS:
            invalid("attempt count")
        if series["origin"] == "not_run" and (rows or series["scope_and_ledger_reviewed"] is True):
            invalid("unrun series with measurements or review")
        for index, row in enumerate(rows, 1):
            validate_attempt(row, index, leg.endswith("phone_to_host"))


def distribution(values):
    if not values:
        return {"samples": 0, "median_ms": None, "p95_ms": None, "max_ms": None}
    values = sorted(values)
    # Nearest rank: ceil(0.95 * n), one-based; no interpolation of the p95.
    p95_index = (95 * len(values) + 99) // 100 - 1
    return {"samples": len(values), "median_ms": median(values),
            "p95_ms": values[p95_index], "max_ms": values[-1]}


def handoff(row):
    return (row["status"] == "complete" and row["settled_ms"] is not None
            and all(row[field] is True for field in HANDOFF_BOOLS))


def notice(row):
    return handoff(row) and row["native_notice_correct_destination"] is True


def undo(row):
    return (notice(row) and row["undo_tap_ms"] is not None
            and row["undo_tap_ms"] >= row["settled_ms"]
            and row["undo_audible_ms"] is not None
            and all(row[field] is True for field in UNDO_BOOLS[1:]))


def summarize(series, requires_notice):
    rows = series["attempts"]
    qualifying = [row for row in rows if handoff(row)]
    summary = {
        "origin": series["origin"], "planned": ATTEMPTS, "recorded": len(rows),
        "unrun": ATTEMPTS - len(rows),
        "status_counts": {status: sum(row["status"] == status for row in rows)
                          for status in STATUSES},
        "settlement_qualified": len(qualifying),
        "settlement_nonqualifying_indices": [row["index"] for row in rows if not handoff(row)],
        "settlement_success_only": distribution([row["settled_ms"] for row in qualifying]),
        "scope_and_ledger_reviewed": series["scope_and_ledger_reviewed"] is True,
    }
    dist = summary["settlement_success_only"]
    enough = len(qualifying) == ATTEMPTS
    summary["proposed_latency_target_met"] = (
        enough and dist["median_ms"] <= MEDIAN_TARGET_MS and dist["p95_ms"] <= P95_TARGET_MS
    )
    if requires_notice:
        notices = [row for row in rows if notice(row)]
        reversals = [row for row in rows if undo(row)]
        summary.update(
            native_notice_qualified=len(notices),
            native_notice_nonqualifying_indices=[row["index"] for row in rows if not notice(row)],
            native_notice_success_only=distribution([row["notice_ms"] for row in notices]),
            undo_qualified=len(reversals),
            undo_nonqualifying_indices=[row["index"] for row in rows if not undo(row)],
            undo_recovery_success_only=distribution([
                row["undo_audible_ms"] - row["undo_tap_ms"] for row in reversals]),
        )
        enough = enough and len(notices) == ATTEMPTS and len(reversals) == ATTEMPTS
    summary["full_series_predicate"] = enough
    return summary


def reduce(record):
    validate(record)
    metrics = {leg: summarize(record["series"][leg], leg.endswith("phone_to_host")) for leg in LEGS}
    comparable = all(record["reference_comparability"][field] is True for field in REFERENCE)
    # A delta is descriptive, not a noninferiority rule. Do not compare e.g.
    # one favourable success with an intact 30-attempt reference.
    comparison = {}
    for direction in ("phone_to_host", "host_to_phone"):
        windows, apple = (metrics[f"{host}_{direction}"] for host in ("windows", "apple"))
        comparisons = {}
        for metric in ("settlement_success_only", "native_notice_success_only", "undo_recovery_success_only"):
            if metric not in windows:
                continue
            w, a = windows[metric], apple[metric]
            comparisons[metric] = None
            if (comparable and windows["origin"] == apple["origin"]
                and windows["scope_and_ledger_reviewed"] and apple["scope_and_ledger_reviewed"]
                and w["samples"] == a["samples"] == ATTEMPTS):
                comparisons[metric] = {"windows_minus_apple_median_ms": w["median_ms"] - a["median_ms"],
                                       "windows_minus_apple_p95_ms": w["p95_ms"] - a["p95_ms"]}
        comparison[direction] = comparisons
    physical_candidate = (comparable and all(
        item["origin"] == "physical" and item["scope_and_ledger_reviewed"]
        and item["full_series_predicate"] for item in metrics.values()
    ) and all(metrics[leg]["proposed_latency_target_met"] for leg in LEGS if leg.startswith("windows_")))
    return {"scope": "normal-handoff-and-native-undo-series-only",
            "manual_review_required": True, "release_status": "HOLD",
            "reference_comparability_reported": comparable,
            "physical_review_candidate": physical_candidate,
            "series": metrics, "matched_descriptive_difference": comparison}


def unique_fields(pairs):
    record = {}
    for key, value in pairs:
        if key in record:
            invalid("duplicate JSON field")
        record[key] = value
    return record


def read_record(stream):
    raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        invalid("record size")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique_fields,
                      parse_constant=lambda _value: invalid("nonfinite number"))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    command = parser.add_mutually_exclusive_group(required=True)
    command.add_argument("--template", action="store_true", help="emit unrun ledger only")
    command.add_argument("--review", action="store_true", help="read one redacted JSON ledger from stdin")
    args = parser.parse_args(argv)
    if args.template:
        print(json.dumps(template(), indent=2))
        return 0
    try:
        summary = reduce(read_record(sys.stdin.buffer))
    except (OSError, ValueError, UnicodeError, RecursionError):
        print("invalid timing ledger; inspect the local redacted input", file=sys.stderr)
        return 2
    print(json.dumps(summary, indent=2))
    # Never permit a release or substitute for human verification. Zero
    # denotes valid structure, including missing series and failed trials.
    return 0


if __name__ == "__main__":
    sys.exit(main())
