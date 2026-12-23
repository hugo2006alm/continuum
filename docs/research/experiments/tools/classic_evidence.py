# SPDX-License-Identifier: GPL-3.0-only
"""Offline review aid for manually redacted EXP-007 evidence; never touches a radio."""

import argparse
import json
from pathlib import Path
import sys

MAX_BYTES = 16_384
UNKNOWN = None
BOOL_FIELDS = (
    "approved_scope_confirmed", "physical_distinct_radios", "bredr_ready",
    "normal_authenticated_bond", "disposable_bonds_only", "quiet_disconnected_start",
    "peer_scoped_complete_monitor", "listener_live", "no_new_pairing_prompt",
    "connect_invoked",
    "expected_peer", "cleanup_confirmed", "peer_acl_seen",
    "same_acl_and_cids", "peer_encryption_enabled", "peer_request_seen",
    "peer_explicit_rejection", "peer_config_complete", "peer_accepted",
    "client_socket_closed", "peer_teardown_seen",
)
NUMBER_FIELDS = {
    "peer_security_level": (0, 4), "peer_key_bytes": (0, 16),
    "payload_to_peer_bytes": (0, 2**31 - 1),
    "payload_from_peer_bytes": (0, 2**31 - 1),
    "client_error": (0, 2**31 - 1),
    "elapsed_ms": (0, 120_000),
}
CONTROL_FIELDS = {"client_security_level": (0, 4), "client_key_bytes": (0, 16)}
WINDOWS_BOOL_FIELDS = (
    "same_listener_and_build", "stock_non_elevated_provider",
    "normal_native_audio_restored", "no_explicit_bind",
)
OUTCOMES = ("not_run", "success", "provider_error", "diagnostic_failure",
            "local_deadline", "cancelled", "forced_termination")
ORIGINS = ("not_run", "physical", "virtual", "synthetic")
PREFLIGHT = (
    "approved_scope_confirmed", "physical_distinct_radios", "bredr_ready",
    "normal_authenticated_bond", "disposable_bonds_only", "quiet_disconnected_start",
    "peer_scoped_complete_monitor", "listener_live", "no_new_pairing_prompt",
    "connect_invoked",
    "cleanup_confirmed",
)
POSITIVE = (
    "expected_peer", "peer_acl_seen", "same_acl_and_cids", "peer_encryption_enabled",
    "peer_request_seen", "peer_config_complete", "peer_accepted",
    "client_socket_closed", "peer_teardown_seen",
)


def empty_leg(windows=False):
    fields = (*BOOL_FIELDS, *NUMBER_FIELDS,
              *(WINDOWS_BOOL_FIELDS if windows else CONTROL_FIELDS))
    return dict.fromkeys(fields, UNKNOWN) | {"outcome": "not_run"}


def template():
    return {"schema": 1, "origin": "not_run",
            "linux_control": empty_leg(), "windows_trial": empty_leg(windows=True)}


def fail(field):
    # Never echo supplied values or unknown field names (they may contain private data).
    raise ValueError(f"invalid or ambiguous {field}")


def exact_keys(obj, expected, context):
    if not isinstance(obj, dict) or set(obj) != set(expected):
        fail(context)


def validate_leg(leg, windows=False):
    additional_bools = WINDOWS_BOOL_FIELDS if windows else ()
    numbers = NUMBER_FIELDS if windows else NUMBER_FIELDS | CONTROL_FIELDS
    exact_keys(leg, (*BOOL_FIELDS, *numbers, *additional_bools, "outcome"), "leg fields")
    for field in (*BOOL_FIELDS, *additional_bools):
        if leg[field] is not None and type(leg[field]) is not bool:
            fail(field)
    for field, (low, high) in numbers.items():
        value = leg[field]
        if value is not None and (type(value) is not int or not low <= value <= high):
            fail(field)
    outcome = leg["outcome"]
    if outcome not in OUTCOMES:
        fail("outcome")
    error = leg["client_error"]
    if outcome == "success" and error != 0:
        fail("successful outcome without zero client error")
    if outcome == "provider_error" and (error is None or error == 0):
        fail("missing provider error")
    if outcome in ("not_run", "diagnostic_failure", "local_deadline", "cancelled",
                   "forced_termination") and error is not None:
        fail("diagnostic failure or local interruption must not be a connect provider error")
    if outcome != "not_run" and leg["elapsed_ms"] is None:
        fail("missing elapsed time")
    if leg["peer_accepted"] is True and leg["peer_request_seen"] is False:
        fail("peer acceptance contradicted by missing request")
    if leg["peer_accepted"] is True and leg["peer_explicit_rejection"] is True:
        fail("final peer acceptance contradicts final rejection")
    if leg["peer_request_seen"] is True and leg["peer_acl_seen"] is False:
        fail("request without observed associated ACL")
    if leg["same_acl_and_cids"] is True and leg["peer_acl_seen"] is False:
        fail("correlation without observed associated ACL")
    if leg["peer_config_complete"] is True and leg["peer_request_seen"] is False:
        fail("configuration without request")
    if leg["peer_encryption_enabled"] is True and leg["peer_acl_seen"] is False:
        fail("encryption without observed associated ACL")
    if leg["peer_explicit_rejection"] is True and leg["peer_request_seen"] is False:
        fail("final peer rejection without request")
    if leg["peer_acl_seen"] is False and (
        leg["peer_teardown_seen"] is True or any(
            leg[key] is not None for key in ("peer_security_level", "peer_key_bytes",
                                           "payload_to_peer_bytes", "payload_from_peer_bytes")
        )
    ):
        fail("channel measurements without observed ACL")


def validate(record):
    exact_keys(record, ("schema", "origin", "linux_control", "windows_trial"), "record fields")
    if type(record["schema"]) is not int or record["schema"] != 1:
        fail("schema version")
    if record["origin"] not in ORIGINS:
        fail("origin")
    validate_leg(record["linux_control"])
    validate_leg(record["windows_trial"], windows=True)
    if record["origin"] == "not_run" and any(
        record[name]["outcome"] != "not_run" for name in ("linux_control", "windows_trial")
    ):
        fail("unrun record with measured outcomes")


def missing_true(leg, fields):
    return [key for key in fields if leg[key] is not True]


def positive_missing(leg, windows):
    required = list(POSITIVE)
    if windows:
        required += list(WINDOWS_BOOL_FIELDS)
    missing = missing_true(leg, required)
    if leg["outcome"] != "success":
        missing.append("successful_client_outcome")
    for field in ("peer_security_level",) if windows else ("peer_security_level", "client_security_level"):
        if leg[field] not in (3, 4):
            missing.append(field)
    for field in ("peer_key_bytes",) if windows else ("peer_key_bytes", "client_key_bytes"):
        # Conservative bench-review threshold, not a claim that level 3
        # always requires a full-size key. Shorter or missing lengths are
        # inconclusive for this candidate; never promote them to gate proof.
        if leg[field] != 16:
            missing.append(field)
    for field in ("payload_to_peer_bytes", "payload_from_peer_bytes"):
        if leg[field] != 0:
            missing.append(field)
    if leg["peer_explicit_rejection"] is not False:
        missing.append("no_final_peer_rejection")
    return missing


def result(record):
    """Classify supplied summaries, not the truth of observations or authorization."""
    validate(record)
    control, trial = record["linux_control"], record["windows_trial"]
    result = {"origin": record["origin"], "manual_review_required": True,
              "transport_adr_status": "undecided",
              "physical_gate_candidate": False}
    control_missing = missing_true(control, PREFLIGHT) + positive_missing(control, False)
    if control["elapsed_ms"] is None or control["elapsed_ms"] > 15_000:
        control_missing.append("bounded_linux_client_duration")
    if control_missing:
        result.update(control="unverified", windows="not_interpretable_without_control",
                      missing_control=control_missing)
        return result

    # Synthetic/virtual summaries may exercise exactly the same predicate but
    # never satisfy the independent physical control or unlock hardware work.
    result["control"] = ("physical_control_candidate" if record["origin"] == "physical"
                         else "nonphysical_control_predicate_only")
    if trial["outcome"] == "not_run":
        result.update(windows="not_run")
        return result
    trial_missing = missing_true(trial, (*PREFLIGHT, *WINDOWS_BOOL_FIELDS, "client_socket_closed"))
    if trial["elapsed_ms"] > 25_000:
        trial_missing.append("bounded_windows_client_duration")
    # The unchanged Windows diagnostic only returns success after its
    # documented two-second post-connect hold. Full invocation time cannot
    # be less than that hold.
    if trial["outcome"] == "success" and trial["elapsed_ms"] < 2_000:
        trial_missing.append("windows_success_hold_duration")
    if trial_missing:
        result.update(windows="inconclusive_preconditions", missing_windows=trial_missing)
        return result

    positive = positive_missing(trial, True)
    if not positive:
        result["windows"] = "secured_peer_candidate" if record["origin"] == "physical" else "nonphysical_positive_predicate_only"
        result["physical_gate_candidate"] = record["origin"] == "physical"
        return result
    result["missing_windows_positive"] = positive
    if trial["outcome"] == "success":
        result["windows"] = "inconclusive_success_without_peer_proof"
    elif trial["outcome"] == "provider_error":
        if trial["peer_acl_seen"] is False and trial["peer_request_seen"] is False:
            result["windows"] = "no_matching_peer_activity_observed"
        elif (trial["peer_acl_seen"] is True and trial["same_acl_and_cids"] is True
              and trial["expected_peer"] is True):
            if trial["peer_request_seen"] is True and trial["peer_explicit_rejection"] is True:
                result["windows"] = "observed_peer_rejection"
            elif trial["peer_acl_seen"] is True and trial["peer_request_seen"] is False:
                result["windows"] = "observed_link_without_psm_request"
            else:
                result["windows"] = "inconclusive_provider_error"
        else:
            result["windows"] = "inconclusive_uncorrelated_activity"
    elif trial["outcome"] == "diagnostic_failure":
        result["windows"] = "diagnostic_failure_inconclusive"
    else:
        result["windows"] = "interrupted_or_timed_out_inconclusive"
    return result


def no_duplicate_keys(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            fail("duplicate JSON field")
        obj[key] = value
    return obj


def read_record(path):
    with Path(path).open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        fail("record size")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=no_duplicate_keys,
                      parse_constant=lambda _value: fail("non-finite number"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--template", action="store_true", help="print blank redacted summary")
    group.add_argument("--review", metavar="JSON", help="review structured summary only")
    args = parser.parse_args()
    try:
        record = template() if args.template else result(read_record(args.review))
        print(json.dumps(record, indent=2, sort_keys=True))
    except (OSError, ValueError, UnicodeError, RecursionError):
        print("Invalid evidence summary; check schema and redact before review.", file=sys.stderr)
        return 2
    # A successful CLI exit is structural validation, never experiment acceptance.
    return 0


if __name__ == "__main__":
    sys.exit(main())
