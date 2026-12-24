# SPDX-License-Identifier: GPL-3.0-only
"""Synthetic timing fixtures only; no real handoff or notice is asserted."""

from copy import deepcopy
import io
import json
from pathlib import Path
import subprocess
import sys
import unittest

import handoff_timing as timing


def ledger(origin="synthetic"):
    record = timing.template()
    record["reference_comparability"] = dict.fromkeys(timing.REFERENCE, True)
    for key, series in record["series"].items():
        attempts = []
        for index in range(1, timing.ATTEMPTS + 1):
            row = {"index": index, "status": "complete", "end_ms": 40000,
                   "settled_ms": 1500} | dict.fromkeys(timing.HANDOFF_BOOLS, True)
            if key.endswith("phone_to_host"):
                row |= {"notice_ms": 1000, "undo_tap_ms": 6000, "undo_audible_ms": 7000}
                row |= dict.fromkeys(timing.UNDO_BOOLS, True)
            attempts.append(row)
        series.update(origin=origin, scope_and_ledger_reviewed=True, attempts=attempts)
    return record


class TimingTests(unittest.TestCase):
    def test_template_unrun(self):
        report = timing.reduce(timing.template())
        self.assertFalse(report["physical_review_candidate"])
        self.assertEqual(report["release_status"], "HOLD")
        for item in report["series"].values():
            self.assertEqual(item["recorded"], 0)
            self.assertEqual(item["unrun"], 30)
            self.assertIsNone(item["settlement_success_only"]["p95_ms"])

    def test_synthetic_never_physical_or_release(self):
        report = timing.reduce(ledger())
        self.assertTrue(report["manual_review_required"])
        self.assertFalse(report["physical_review_candidate"])
        self.assertEqual(report["release_status"], "HOLD")
        for item in report["series"].values():
            self.assertEqual(item["settlement_qualified"], 30)
            self.assertTrue(item["proposed_latency_target_met"])
        self.assertEqual(report["series"]["windows_phone_to_host"]["undo_qualified"], 30)

    def test_claimed_physical_still_hold_and_review(self):
        report = timing.reduce(ledger("physical"))
        self.assertTrue(report["physical_review_candidate"])
        self.assertTrue(report["manual_review_required"])
        self.assertEqual(report["release_status"], "HOLD")

    def test_failure_interruption_and_unrun_not_censored(self):
        record = ledger("physical")
        attempts = record["series"]["windows_host_to_phone"]["attempts"]
        attempts[4]["status"] = "failed"
        attempts[9]["status"] = "interrupted"
        attempts[17]["initial_prior_audible_target_quiet"] = None
        attempts.pop()
        report = timing.reduce(record)
        item = report["series"]["windows_host_to_phone"]
        self.assertEqual(item["status_counts"], {"complete": 27, "failed": 1, "interrupted": 1})
        self.assertEqual(item["unrun"], 1)
        self.assertEqual(item["recorded"], 29)
        self.assertEqual(item["settlement_qualified"], 26)
        self.assertEqual(item["settlement_nonqualifying_indices"], [5, 10, 18])
        self.assertEqual(item["settlement_success_only"]["samples"], 26)
        self.assertFalse(item["proposed_latency_target_met"])
        self.assertFalse(report["physical_review_candidate"])
        self.assertIsNone(report["matched_descriptive_difference"]["host_to_phone"]["settlement_success_only"])

    def test_p95_nearest_rank_and_median(self):
        self.assertEqual(timing.distribution([100, 200, 300, 400])["median_ms"], 250)
        self.assertEqual(timing.distribution(list(range(1, 31)))["p95_ms"], 29)
        record = ledger("physical")
        attempts = record["series"]["windows_host_to_phone"]["attempts"]
        attempts[-1]["settled_ms"] = 6000
        self.assertTrue(timing.reduce(record)["series"]["windows_host_to_phone"]["proposed_latency_target_met"])
        attempts[-2]["settled_ms"] = 6000
        report = timing.reduce(record)
        self.assertFalse(report["series"]["windows_host_to_phone"]["proposed_latency_target_met"])
        self.assertFalse(report["physical_review_candidate"])

    def test_notice_failure_distinct_from_audible_handoff(self):
        record = ledger("physical")
        item = record["series"]["windows_phone_to_host"]["attempts"][0]
        item["native_notice_correct_destination"] = False
        report = timing.reduce(record)
        item = report["series"]["windows_phone_to_host"]
        self.assertEqual(item["settlement_qualified"], 30)
        self.assertEqual(item["native_notice_qualified"], 29)
        self.assertEqual(item["undo_qualified"], 29)
        self.assertFalse(report["physical_review_candidate"])

    def test_undo_reclaim_or_missing_check_is_nonqualifying(self):
        for key, value in (("prior_route_at_3s", False), ("prior_route_at_30s", None),
                           ("no_reclaim_through_30s", False)):
            with self.subTest(key=key):
                record = ledger("physical")
                record["series"]["windows_phone_to_host"]["attempts"][2][key] = value
                report = timing.reduce(record)
                item = report["series"]["windows_phone_to_host"]
                self.assertEqual(item["undo_nonqualifying_indices"], [3])
                self.assertEqual(item["settlement_qualified"], 30)
                self.assertFalse(report["physical_review_candidate"])

    def test_early_observed_reclaim_records_negative_without_fabricated_30s_check(self):
        record = ledger("physical")
        item = record["series"]["windows_phone_to_host"]["attempts"][2]
        item.update(end_ms=9500, prior_route_at_3s=None, prior_route_at_30s=None,
                    no_reclaim_through_30s=False)
        report = timing.reduce(record)
        self.assertEqual(report["series"]["windows_phone_to_host"]["undo_qualified"], 29)
        self.assertFalse(report["physical_review_candidate"])

    def test_undo_before_measured_settlement_is_not_passing(self):
        record = ledger("physical")
        item = record["series"]["windows_phone_to_host"]["attempts"][0]
        item.update(undo_tap_ms=1100, undo_audible_ms=1400)
        item = timing.reduce(record)["series"]["windows_phone_to_host"]
        self.assertEqual(item["native_notice_qualified"], 30)
        self.assertEqual(item["undo_qualified"], 29)

    def test_missing_reference_or_mixed_origins_block_matched_comparison(self):
        record = ledger("physical")
        record["reference_comparability"]["matched_conditions_reviewed"] = None
        report = timing.reduce(record)
        self.assertFalse(report["reference_comparability_reported"])
        self.assertFalse(report["physical_review_candidate"])
        record["reference_comparability"]["matched_conditions_reviewed"] = True
        record["series"]["apple_phone_to_host"]["origin"] = "synthetic"
        report = timing.reduce(record)
        self.assertFalse(report["physical_review_candidate"])
        for delta in report["matched_descriptive_difference"]["phone_to_host"].values():
            self.assertIsNone(delta)

    def test_full_claim_without_independent_ledger_review_never_candidate(self):
        record = ledger("physical")
        record["series"]["windows_phone_to_host"]["scope_and_ledger_reviewed"] = None
        report = timing.reduce(record)
        self.assertFalse(report["physical_review_candidate"])
        self.assertTrue(report["series"]["windows_phone_to_host"]["full_series_predicate"])
        for delta in report["matched_descriptive_difference"]["phone_to_host"].values():
            self.assertIsNone(delta)

    def test_sequence_gap_duplicate_or_overlong_rejected(self):
        for transform in (lambda rows: rows.pop(0), lambda rows: rows.insert(1, deepcopy(rows[0])),
                          lambda rows: rows.append(deepcopy(rows[-1])),
                          lambda rows: rows[0].update(index=True)):
            record = ledger()
            transform(record["series"]["windows_phone_to_host"]["attempts"])
            with self.assertRaises(ValueError):
                timing.reduce(record)

    def test_impossible_timing_combinations_rejected(self):
        for mutation in ({"settled_ms": 0}, {"settled_ms": True}, {"settled_ms": -1},
                         {"settled_ms": 40001}, {"target_audible_prior_quiet": None},
                         {"native_notice_correct_destination": True, "notice_ms": None},
                         {"undo_tap_ms": 999}, {"undo_audible_ms": 5000},
                         {"end_ms": 36999}, {"undo_audible_ms": None}, {"end_ms": timing.WINDOW_MS+1}):
            with self.subTest(mutation=mutation):
                record = ledger()
                record["series"]["windows_phone_to_host"]["attempts"][0].update(mutation)
                with self.assertRaises(ValueError):
                    timing.reduce(record)

    def test_extra_fields_unsupported_values_or_unrun_measurements_rejected(self):
        for key, value in (("arbitrary_private_data", "private"), ("origin", "unknown"),
                           ("origin", "not_run"), ("scope_and_ledger_reviewed", 1)):
            record = ledger()
            record["series"]["windows_host_to_phone"][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                timing.reduce(record)
        record = ledger()
        record["series"]["windows_host_to_phone"]["attempts"][0]["notice_ms"] = 100
        with self.assertRaises(ValueError):
            timing.reduce(record)

    def test_input_bounds_duplicate_and_nonfinite_rejected(self):
        for payload in (b'{"schema":1,"schema":1}', b'{"schema":NaN}', b'\xff',
                        b' '*(timing.MAX_BYTES+1)):
            with self.subTest(payload=payload[:20]), self.assertRaises((ValueError, UnicodeError)):
                timing.read_record(io.BytesIO(payload))

    def test_cli_template_and_review_are_valid_structure_not_release_approval(self):
        executable = [sys.executable, str(Path(timing.__file__).resolve())]
        template = subprocess.run([*executable, "--template"], capture_output=True, check=True)
        review = subprocess.run([*executable, "--review"], input=template.stdout, capture_output=True, check=True)
        report = json.loads(review.stdout)
        self.assertEqual(report["release_status"], "HOLD")
        self.assertFalse(report["physical_review_candidate"])
        invalid = subprocess.run([*executable, "--review"], input=b'{"PRIVATE-ID": "secret"}', capture_output=True)
        self.assertEqual(invalid.returncode, 2)
        self.assertNotIn(b'PRIVATE-ID', invalid.stdout + invalid.stderr)
        self.assertNotIn(b'secret', invalid.stdout + invalid.stderr)


if __name__ == "__main__":
    unittest.main()
