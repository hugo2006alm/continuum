# SPDX-License-Identifier: GPL-3.0-only
"""Synthetic lifecycle ledger tests; no actual device or route is observed."""

from copy import deepcopy
import io
import json
from pathlib import Path
import subprocess
import sys
import unittest

import lifecycle_startup as startup


def complete_attempt(index):
    return {"index": index, "status": "complete", "end_ms": 65000,
            "ready_ms": 10000, "explicit_request_ms": 40000,
            "windows_audible_ms": 42000, "native_return_request_ms": 50000,
            "phone_restored_ms": 52000,
            **dict.fromkeys(startup.POSITIVE_FLAGS, True),
            "phone_pause_before_request": False}


def complete_ledger(origin="synthetic"):
    record = startup.template()
    record["matched_conditions_reviewed"] = True
    for series in record["series"].values():
        series.update(origin=origin, scope_reviewed=True,
                      attempts=[complete_attempt(i) for i in range(1, 4)])
    return record


class LifecycleStartupTests(unittest.TestCase):
    def test_empty_template_never_qualifies(self):
        report = startup.reduce(startup.template())
        self.assertFalse(report["physical_review_candidate"])
        self.assertEqual(report["release_status"], "HOLD")
        for item in report["series"].values():
            self.assertEqual(item["unrun"], 3)
            self.assertEqual(item["qualified"], 0)

    def test_synthetic_never_physical(self):
        report = startup.reduce(complete_ledger())
        self.assertFalse(report["physical_review_candidate"])
        self.assertTrue(report["manual_review_required"])
        self.assertEqual(report["release_status"], "HOLD")

    def test_claimed_physical_all_six_lanes_still_hold(self):
        report = startup.reduce(complete_ledger("physical"))
        self.assertTrue(report["physical_review_candidate"])
        self.assertEqual(report["release_status"], "HOLD")

    def test_distinguish_os_pairing_from_audio_and_phone_pause(self):
        record = complete_ledger("physical")
        rows = record["series"]["closed_cold_boot"]["attempts"]
        rows[0]["phone_continuous_before_request"] = False
        rows[0]["windows_audio_absent_before_request"] = None
        rows[1]["phone_pause_before_request"] = True
        rows[2]["phone_continuous_before_request"] = None
        report = startup.reduce(record)
        item = report["series"]["closed_cold_boot"]
        self.assertEqual(item["observed_pre_intent_violation_indices"], [1, 2])
        self.assertEqual(item["nonqualifying_indices"], [1, 2, 3])
        self.assertFalse(report["physical_review_candidate"])

    def test_pre_intent_symptom_requires_verified_initial_bonds(self):
        record = complete_ledger("physical")
        rows = record["series"]["closed_cold_boot"]["attempts"]
        for row, bonds in zip(rows, (True, False, None)):
            row["both_bonds_initially_present"] = bonds
            row["phone_continuous_before_request"] = False
        report = startup.reduce(record)
        item = report["series"]["closed_cold_boot"]
        self.assertEqual(item["observed_pre_intent_violation_indices"], [1])
        self.assertEqual(item["nonqualifying_indices"], [1, 2, 3])
        self.assertEqual(item["recorded"], 3)
        self.assertFalse(report["physical_review_candidate"])

    def test_incomplete_failure_and_missing_attempts_remain_visible(self):
        record = complete_ledger("physical")
        rows = record["series"]["open_restart"]["attempts"]
        rows[0]["status"] = "interrupted"
        rows[1]["status"] = "failed"
        rows.pop()
        item = startup.reduce(record)["series"]["open_restart"]
        self.assertEqual(item["status_counts"], {"complete": 0, "failed": 1, "interrupted": 1})
        self.assertEqual(item["unrun"], 1)
        self.assertEqual(item["qualified"], 0)

    def test_insufficient_idle_window_is_not_success(self):
        record = complete_ledger("physical")
        record["series"]["open_wake"]["attempts"][0]["explicit_request_ms"] = 39999
        report = startup.reduce(record)
        self.assertEqual(report["series"]["open_wake"]["nonqualifying_indices"], [1])
        self.assertFalse(report["physical_review_candidate"])

    def test_unverified_pair_preservation_or_native_recovery_blocks(self):
        for flag in ("both_bonds_preserved", "native_return_audible"):
            with self.subTest(flag=flag):
                record = complete_ledger("physical")
                record["series"]["open_wake"]["attempts"][0][flag] = None
                if flag == "native_return_audible":
                    record["series"]["open_wake"]["attempts"][0]["phone_restored_ms"] = None
                self.assertFalse(startup.reduce(record)["physical_review_candidate"])

    def test_nonqualifying_reasons_distinguish_unknown_from_negative(self):
        record = complete_ledger("physical")
        rows = record["series"]["open_wake"]["attempts"]
        rows[0].update(phone_continuous_before_request=None,
                       windows_audio_absent_before_request=False,
                       phone_pause_before_request=True)
        rows[1].update(status="interrupted", ready_ms=None,
                       explicit_request_ms=None, windows_audible_ms=None,
                       native_return_request_ms=None, phone_restored_ms=None,
                       explicit_windows_user_request_verified=None,
                       windows_manual_audible=None, native_return_request_verified=None,
                       native_return_audible=None)
        rows[2]["explicit_request_ms"] = 39999
        item = startup.reduce(record)["series"]["open_wake"]
        reasons = item["nonqualifying_reasons"]
        self.assertEqual([x["index"] for x in reasons], [1, 2, 3])
        self.assertEqual(reasons[0]["unknown_flags"], ["phone_continuous_before_request"])
        self.assertEqual(reasons[0]["negative_flags"], [
            "windows_audio_absent_before_request", "phone_pause_before_request"])
        self.assertEqual(reasons[0]["idle_window"], "sufficient")
        self.assertEqual(reasons[1]["status"], "interrupted")
        self.assertEqual(reasons[1]["missing_times"], list(startup.TIME_FIELDS))
        self.assertEqual(reasons[1]["idle_window"], "unknown")
        self.assertEqual(reasons[2]["idle_window"], "insufficient")
        self.assertEqual(item["observed_pre_intent_violation_indices"], [1])

    def test_no_reasons_for_qualifying_or_unrun_rows(self):
        for record in (startup.template(), complete_ledger()):
            for item in startup.reduce(record)["series"].values():
                self.assertEqual(item["nonqualifying_reasons"], [])

    def test_unreviewed_or_unmatched_controls_block(self):
        for change in ("scope", "matched"):
            record = complete_ledger("physical")
            if change == "scope":
                record["series"]["closed_restart"]["scope_reviewed"] = None
            else:
                record["matched_conditions_reviewed"] = False
            self.assertFalse(startup.reduce(record)["physical_review_candidate"])

    def test_invalid_chronology_and_unbound_audibility_rejected(self):
        for patch in ({"windows_audible_ms": 39999}, {"phone_restored_ms": 49999},
                      {"native_return_request_ms": 41000}, {"end_ms": 51000},
                      {"explicit_request_ms": None}, {"windows_manual_audible": False},
                      {"native_return_audible": False}):
            with self.subTest(patch=patch):
                record = complete_ledger()
                record["series"]["open_wake"]["attempts"][0].update(patch)
                with self.assertRaises(ValueError):
                    startup.reduce(record)

    def test_invalid_fields_and_indices(self):
        record = complete_ledger()
        row = record["series"]["open_wake"]["attempts"][0]
        for patch in ({"index": True}, {"extra": "private identifier"}, {"end_ms": True},
                      {"phone_pause_before_request": 0}):
            with self.subTest(patch=patch):
                candidate = deepcopy(record)
                candidate["series"]["open_wake"]["attempts"][0].update(patch)
                with self.assertRaises(ValueError):
                    startup.reduce(candidate)

    def test_unrun_cannot_contain_or_review_attempts(self):
        record = complete_ledger()
        record["series"]["open_wake"]["origin"] = "not_run"
        with self.assertRaises(ValueError):
            startup.reduce(record)

    def test_cli_rejects_unexpected_arguments_without_echoing_them(self):
        command = [sys.executable, str(Path(startup.__file__))]
        for args in (["--review", r"C:\Users\PRIVATE_OWNER\ledger.json"],
                     ["--review=PRIVATE_OWNER"], ["--PRIVATE_OWNER"],
                     ["--rev"], ["--temp"]):
            with self.subTest(args=args):
                result = subprocess.run(command + args, input=b"", capture_output=True)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, b"")
                self.assertNotIn(b"PRIVATE_OWNER", result.stderr)
                self.assertIn(b"--review", result.stderr)

    def test_cli_and_invalid_json_fail_closed(self):
        command = [sys.executable, str(Path(startup.__file__))]
        template = subprocess.run(command + ["--template"], capture_output=True, check=True)
        self.assertEqual(json.loads(template.stdout), startup.template())
        result = subprocess.run(command + ["--review"], input=template.stdout, capture_output=True, check=True)
        self.assertFalse(json.loads(result.stdout)["physical_review_candidate"])
        for bad in (b'{"schema":1,"schema":1}', b'{"a":NaN}', b" " * (startup.MAX_BYTES + 1),
                    b'{"private-value": "PRIVATE_SENTINEL_VALUE"}'):
            result = subprocess.run(command + ["--review"], input=bad, capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertNotIn(b"private-value", result.stderr)
            self.assertNotIn(b"PRIVATE_SENTINEL_VALUE", result.stderr)


if __name__ == "__main__":
    unittest.main()
