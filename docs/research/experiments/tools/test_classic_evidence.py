# SPDX-License-Identifier: GPL-3.0-only
"""Synthetic only; these tests do not represent Bluetooth observations."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import classic_evidence as gate


def synthetic_summary(origin="synthetic"):
    record = gate.template()
    record["origin"] = origin
    for name in ("linux_control", "windows_trial"):
        leg = record[name]
        for field in gate.BOOL_FIELDS:
            leg[field] = True
        leg.update(outcome="success", client_error=0, elapsed_ms=1200,
                   peer_security_level=3, peer_key_bytes=16,
                   peer_explicit_rejection=False,
                   payload_to_peer_bytes=0, payload_from_peer_bytes=0)
    record["linux_control"].update(client_security_level=3, client_key_bytes=16)
    record["windows_trial"].update(dict.fromkeys(gate.WINDOWS_BOOL_FIELDS, True))
    record["windows_trial"]["elapsed_ms"] = 2500
    return record


def failed_trial(**changes):
    record = synthetic_summary()
    record["windows_trial"].update(outcome="provider_error", client_error=10050,
                                   expected_peer=None, peer_acl_seen=False,
                                   same_acl_and_cids=None, peer_encryption_enabled=None,
                                   peer_request_seen=False, peer_config_complete=False,
                                   peer_accepted=False, peer_teardown_seen=None,
                                   peer_security_level=None, peer_key_bytes=None,
                                   payload_to_peer_bytes=None, payload_from_peer_bytes=None)
    record["windows_trial"].update(changes)
    return record


class EvidenceTests(unittest.TestCase):
    def test_blank_is_not_run(self):
        r = gate.result(gate.template())
        self.assertEqual(r["control"], "unverified")
        self.assertFalse(r["physical_gate_candidate"])

    def test_synthetic_never_passes_physical_gate(self):
        r = gate.result(synthetic_summary())
        self.assertEqual(r["windows"], "nonphysical_positive_predicate_only")
        self.assertFalse(r["physical_gate_candidate"])

    def test_virtual_never_passes_physical_gate(self):
        self.assertFalse(gate.result(synthetic_summary("virtual"))["physical_gate_candidate"])

    def test_schema_physical_label_candidate_requires_human_review(self):
        # Fabricated input exercises physical-label branch only, not a radio.
        r = gate.result(synthetic_summary("physical"))
        self.assertTrue(r["physical_gate_candidate"])
        self.assertTrue(r["manual_review_required"])
        self.assertEqual(r["transport_adr_status"], "undecided")

    def test_all_control_prerequisites(self):
        for field in gate.PREFLIGHT + gate.POSITIVE:
            with self.subTest(field=field):
                record = synthetic_summary()
                record["linux_control"][field] = None
                r = gate.result(record)
                self.assertEqual(r["control"], "unverified")
                self.assertEqual(r["windows"], "not_interpretable_without_control")

    def test_authentication_not_implied_by_encryption(self):
        for field in ("peer_security_level", "client_security_level"):
            record = synthetic_summary()
            record["linux_control"][field] = 2
            self.assertEqual(gate.result(record)["control"], "unverified")

    def test_key_size_not_implied(self):
        record = synthetic_summary()
        record["linux_control"]["peer_key_bytes"] = 0
        self.assertEqual(gate.result(record)["control"], "unverified")

    def test_short_keys_never_qualify_for_control(self):
        for level in (3, 4):
            for field in ("peer_key_bytes", "client_key_bytes"):
                for key_bytes in (1, 7, 15):
                    with self.subTest(level=level, field=field, key_bytes=key_bytes):
                        record = synthetic_summary("physical")
                        record["linux_control"]["peer_security_level"] = level
                        record["linux_control"]["client_security_level"] = level
                        record["linux_control"][field] = key_bytes
                        result = gate.result(record)
                        self.assertEqual(result["control"], "unverified")
                        self.assertFalse(result["physical_gate_candidate"])

    def test_short_keys_never_qualify_for_windows(self):
        for level in (3, 4):
            for key_bytes in (1, 7, 15):
                with self.subTest(level=level, key_bytes=key_bytes):
                    record = synthetic_summary("physical")
                    record["windows_trial"]["peer_security_level"] = level
                    record["windows_trial"]["peer_key_bytes"] = key_bytes
                    result = gate.result(record)
                    self.assertEqual(result["windows"], "inconclusive_success_without_peer_proof")
                    self.assertFalse(result["physical_gate_candidate"])

    def test_full_size_level_four_is_candidate_only(self):
        record = synthetic_summary("physical")
        record["linux_control"].update(peer_security_level=4, client_security_level=4)
        record["windows_trial"].update(peer_security_level=4)
        result = gate.result(record)
        self.assertTrue(result["physical_gate_candidate"])
        self.assertTrue(result["manual_review_required"])
        self.assertEqual(result["transport_adr_status"], "undecided")

    def test_windows_bound_same_peer(self):
        record = synthetic_summary()
        record["windows_trial"]["same_listener_and_build"] = False
        self.assertEqual(gate.result(record)["windows"], "inconclusive_preconditions")

    def test_windows_all_prerequisites(self):
        for field in (*gate.PREFLIGHT, *gate.WINDOWS_BOOL_FIELDS, "client_socket_closed"):
            with self.subTest(field=field):
                record = synthetic_summary()
                record["windows_trial"][field] = None
                self.assertEqual(gate.result(record)["windows"], "inconclusive_preconditions")

    def test_windows_requires_positive_peer_evidence(self):
        for field in ("expected_peer", "same_acl_and_cids", "peer_encryption_enabled",
                      "peer_accepted", "peer_config_complete", "peer_teardown_seen",
                      "peer_security_level", "peer_key_bytes",
                      "payload_to_peer_bytes", "payload_from_peer_bytes"):
            with self.subTest(field=field):
                record = synthetic_summary()
                record["windows_trial"][field] = None
                self.assertEqual(gate.result(record)["windows"], "inconclusive_success_without_peer_proof")

    def test_payload_nonzero_not_accepted(self):
        for field in ("payload_to_peer_bytes", "payload_from_peer_bytes"):
            record = synthetic_summary()
            record["windows_trial"][field] = 1
            self.assertFalse(gate.result(record)["physical_gate_candidate"])
            self.assertEqual(gate.result(record)["windows"], "inconclusive_success_without_peer_proof")

    def test_zero_sender_bytes_cannot_substitute_for_observed_payload(self):
        record = synthetic_summary()
        record["linux_control"]["payload_from_peer_bytes"] = None
        self.assertEqual(gate.result(record)["control"], "unverified")

    def test_new_pairing_prompt_blocks(self):
        record = failed_trial(no_new_pairing_prompt=False)
        self.assertEqual(gate.result(record)["windows"], "inconclusive_preconditions")

    def test_prior_unbonded_failure_not_interpretable(self):
        record = failed_trial(normal_authenticated_bond=False)
        self.assertEqual(gate.result(record)["windows"], "inconclusive_preconditions")

    def test_bonded_provider_error_no_matching_traffic_not_driver_verdict(self):
        r = gate.result(failed_trial())
        self.assertEqual(r["windows"], "no_matching_peer_activity_observed")
        self.assertEqual(r["transport_adr_status"], "undecided")

    def test_link_only(self):
        record = failed_trial(expected_peer=True, same_acl_and_cids=True,
                              peer_acl_seen=True)
        self.assertEqual(gate.result(record)["windows"], "observed_link_without_psm_request")

    def test_peer_rejection_requires_specific_correlated_request(self):
        record = failed_trial(expected_peer=True, same_acl_and_cids=True,
                              peer_acl_seen=True, peer_request_seen=True,
                              peer_explicit_rejection=True)
        self.assertEqual(gate.result(record)["windows"], "observed_peer_rejection")

    def test_unknown_acl_cannot_establish_peer_rejection(self):
        record = failed_trial(expected_peer=True, same_acl_and_cids=True,
                              peer_acl_seen=None, peer_request_seen=True,
                              peer_explicit_rejection=True)
        self.assertEqual(gate.result(record)["windows"], "inconclusive_uncorrelated_activity")

    def test_correlated_peer_without_observed_acl_contradicts_summary(self):
        record = failed_trial(expected_peer=True, same_acl_and_cids=True, peer_acl_seen=False)
        with self.assertRaises(ValueError):
            gate.result(record)

    def test_uncorrelated_activity_inconclusive(self):
        record = failed_trial(peer_acl_seen=True, peer_request_seen=True,
                              peer_explicit_rejection=True)
        self.assertEqual(gate.result(record)["windows"], "inconclusive_uncorrelated_activity")

    def test_local_deadline_not_provider_failure(self):
        record = failed_trial(outcome="local_deadline", client_error=None)
        self.assertEqual(gate.result(record)["windows"], "interrupted_or_timed_out_inconclusive")

    def test_cancelled_and_forced_termination(self):
        for outcome in ("cancelled", "forced_termination"):
            record = failed_trial(outcome=outcome, client_error=None)
            self.assertEqual(gate.result(record)["windows"], "interrupted_or_timed_out_inconclusive")

    def test_provider_error_requires_actual_connect_invocation(self):
        for observed in (None, False):
            record = failed_trial(connect_invoked=observed)
            result = gate.result(record)
            self.assertEqual(result["windows"], "inconclusive_preconditions")

    def test_diagnostic_failure_not_connect_provider_evidence(self):
        record = failed_trial(outcome="diagnostic_failure", client_error=None)
        self.assertEqual(gate.result(record)["windows"], "diagnostic_failure_inconclusive")
        record["windows_trial"]["client_error"] = 10050
        with self.assertRaises(ValueError):
            gate.result(record)

    def test_success_must_include_windows_hold(self):
        for duration in (0, 1999):
            record = synthetic_summary("physical")
            record["windows_trial"]["elapsed_ms"] = duration
            result = gate.result(record)
            self.assertEqual(result["windows"], "inconclusive_preconditions")
            self.assertFalse(result["physical_gate_candidate"])

    def test_not_run_after_control(self):
        record = synthetic_summary()
        record["windows_trial"] = gate.empty_leg(windows=True)
        self.assertEqual(gate.result(record)["windows"], "not_run")

    def test_unknown_key_rejected_without_echoing_private_value(self):
        record = synthetic_summary()
        record["windows_trial"]["private_identifier"] = "PRIVATE_MARKER"
        with self.assertRaisesRegex(ValueError, "leg fields") as cm:
            gate.result(record)
        self.assertNotIn("PRIVATE_MARKER", str(cm.exception))

    def test_boolean_is_not_numeric(self):
        record = synthetic_summary()
        record["windows_trial"]["payload_to_peer_bytes"] = False
        with self.assertRaises(ValueError):
            gate.result(record)

    def test_string_not_boolean(self):
        record = synthetic_summary()
        record["windows_trial"]["listener_live"] = "true"
        with self.assertRaises(ValueError):
            gate.result(record)

    def test_invalid_key_size(self):
        record = synthetic_summary()
        record["windows_trial"]["peer_key_bytes"] = 17
        with self.assertRaises(ValueError):
            gate.result(record)

    def test_success_and_error_contradiction(self):
        record = synthetic_summary()
        record["windows_trial"]["client_error"] = 10050
        with self.assertRaises(ValueError):
            gate.result(record)

    def test_accept_and_rejection_contradiction(self):
        record = synthetic_summary()
        record["windows_trial"]["peer_explicit_rejection"] = True
        with self.assertRaises(ValueError):
            gate.result(record)

    def test_no_acl_but_psm_request_contradiction(self):
        record = synthetic_summary()
        record["windows_trial"]["peer_acl_seen"] = False
        with self.assertRaises(ValueError):
            gate.result(record)

    def test_channel_payload_without_observed_acl_contradicts_summary(self):
        record = failed_trial(payload_from_peer_bytes=0)
        with self.assertRaises(ValueError):
            gate.result(record)

    def test_peer_rejection_without_observed_request_contradicts_summary(self):
        record = failed_trial(peer_explicit_rejection=True)
        with self.assertRaises(ValueError):
            gate.result(record)

    def test_overlong_linux_control_blocks(self):
        record = synthetic_summary()
        record["linux_control"]["elapsed_ms"] = 15_001
        self.assertEqual(gate.result(record)["control"], "unverified")

    def test_overlong_windows_provider_error_is_inconclusive(self):
        record = failed_trial(elapsed_ms=25_001)
        self.assertEqual(gate.result(record)["windows"], "inconclusive_preconditions")

    def test_local_interruption_error_conflation(self):
        record = failed_trial(outcome="cancelled")
        with self.assertRaises(ValueError):
            gate.result(record)

    def test_unrun_origin_cannot_have_trials(self):
        record = synthetic_summary("not_run")
        with self.assertRaises(ValueError):
            gate.result(record)

    def test_input_size_duplicate_and_nonfinite(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "summary.json"
            for data in (b" " * (gate.MAX_BYTES + 1), b'{"a":1,"a":2}', b'{"a":NaN}'):
                p.write_bytes(data)
                with self.assertRaises(ValueError):
                    gate.read_record(p)

    def test_cli_blank_readback_and_invalid_no_echo(self):
        script = str(Path(gate.__file__).resolve())
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "summary.json"
            command = [sys.executable, "-B", script]
            output = subprocess.run(command + ["--template"], check=True, capture_output=True)
            p.write_bytes(output.stdout)
            self.assertEqual(json.loads(output.stdout), gate.template())
            review = subprocess.run(command + ["--review", str(p)], check=True, capture_output=True)
            self.assertFalse(json.loads(review.stdout)["physical_gate_candidate"])
            p.write_text('{"PRIVATE_MARKER":"PRIVATE_MARKER"}')
            invalid = subprocess.run(command + ["--review", str(p)], capture_output=True)
            self.assertEqual(invalid.returncode, 2)
            self.assertNotIn(b"PRIVATE_MARKER", invalid.stdout + invalid.stderr)


if __name__ == "__main__":
    unittest.main()
