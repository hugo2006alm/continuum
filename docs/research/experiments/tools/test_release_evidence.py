# SPDX-License-Identifier: GPL-3.0-only
"""Portable synthetic tests; no installer, cert, audio or user data is real."""

from copy import deepcopy
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import release_evidence as evidence


def sha(data):
    return hashlib.sha256(data).hexdigest()


class EvidenceIntakeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.commit = "1" * 40
        self.cutoff = "2026-12-24T05:10:00Z"
        self.installer = b"synthetic installer bytes, not executable"
        (self.directory / "installer.bin").write_bytes(self.installer)
        self.candidate = {
            "project": "hugo2006alm/continuum",
            "commit": self.commit,
            "tree": "2" * 40,
            "version": "1.0.0",
            "build_run": "7000000/2",
            "sealed_at": "2026-12-24T04:30:00Z",
            "platform": "windows-x64",
            "route": "user-mode",
            "installer_sha256": sha(self.installer),
            "driver_package_sha256": None,
        }
        self.kind = "synthetic"
        self.anchors = evidence.ReviewAnchors(self.commit, "2" * 40, "7000000/2", sha(self.installer))
        self._fixture()

    def _fixture(self, *, driver=None):
        expected = dict(evidence.GATES)
        if driver is not None:
            self.candidate["route"] = "profile-driver"
            self.candidate["driver_package_sha256"] = sha(driver)
            (self.directory / "driver-package.bin").write_bytes(driver)
            self.anchors = replace(self.anchors, driver_package_sha256=sha(driver))
            expected.update(evidence.DRIVER_GATES)
        self.records = {}
        for gate, source in expected.items():
            body = f"{gate}: fabricated fixture only".encode()
            (self.directory / f"{gate}.receipt").write_bytes(body)
            self.records[gate] = {
                "gate": gate, "kind": self.kind, "subject": deepcopy(self.candidate),
                "source": source, "at": "2026-12-24T05:00:00Z", "status": "pass",
                "sha256": sha(body),
            }
        self.manifest = {
            "schema": 1, "kind": self.kind, "candidate": self.candidate,
            "receipts": list(self.records.values()),
        }

    def _write(self):
        (self.directory / "kit.json").write_text(json.dumps(self.manifest), encoding="utf-8")

    def _check(self, *, as_of=None, **anchor_overrides):
        self._write()
        return evidence.inspect(self.directory, anchors=replace(self.anchors, **anchor_overrides),
                                as_of=self.cutoff if as_of is None else as_of)

    def _cli(self, *, check=False):
        self._write()
        return subprocess.run(
            [sys.executable, evidence.__file__, self.directory,
             "--expected-commit", self.anchors.commit, "--expected-tree", self.anchors.tree,
             "--expected-build-run", self.anchors.build_run,
             "--expected-installer-sha256", self.anchors.installer_sha256, "--as-of", self.cutoff],
            text=True, capture_output=True, check=check,
        )

    def test_complete_portable_kit_is_only_consistent(self):
        self.assertEqual(self._check(), evidence.Intake("synthetic", ()))

    def test_claimed_kit_even_with_fake_evidence_is_never_an_approval(self):
        self.kind = "claimed-candidate"
        self._fixture()
        result = self._cli(check=True)
        self.assertIn("claimed-candidate", result.stdout)
        self.assertIn("independent verification required", result.stdout)
        self.assertIn("No release decision", result.stdout)

    def test_each_gate_is_required_including_both_strict_parity_claims(self):
        for gate, record in self.records.items():
            with self.subTest(gate=gate):
                self.manifest["receipts"] = [r for r in self.records.values() if r is not record]
                self.assertEqual(self._check().blockers, (f"{gate}: no receipt",))

    def test_nonpassing_or_unknown_gate_stays_on_hold_even_with_bytes(self):
        cases = {"native-notice-and-undo": "fail",
                 "hd-stereo-and-airpods-mic": "unknown", "approved-route": "hold"}
        for gate, status in cases.items():
            self.records[gate]["status"] = status
        self.assertEqual(self._check().blockers, tuple(sorted(
            f"{gate}: reported {status}" for gate, status in cases.items()
        )))

    def test_actual_handoff_call_lifecycle_receipt_is_distinct_and_required_on_both_routes(self):
        gate = "audible-handoff-call-lifecycle"
        for driver in (None, b"synthetic profile-driver package"):
            with self.subTest(driver=driver is not None):
                self._fixture(driver=driver)
                record = self.records[gate]
                self.assertEqual(record["source"], "physical-observation")
                self.assertEqual(self._check().blockers, ())
                # Separate notice/Undo, simultaneous duplex, fault and install receipts remain.
                self.manifest["receipts"].remove(record)
                self.assertEqual(self._check().blockers, (f"{gate}: no receipt",))
                self.manifest["receipts"].append(record)
                for status in ("fail", "hold", "unknown"):
                    with self.subTest(status=status):
                        record["status"] = status
                        self.assertEqual(self._check().blockers, (f"{gate}: reported {status}",))
                record["status"] = "pass"
                record["source"] = "privacy-and-fault-review"
                with self.assertRaisesRegex(evidence.InvalidKit, "wrong evidence class"):
                    self._check()

    def test_missing_handoff_receipt_returns_cli_hold_even_with_all_other_claims_passing(self):
        self.kind = "claimed-candidate"
        self._fixture()
        self.manifest["receipts"].remove(self.records["audible-handoff-call-lifecycle"])
        result = self._cli()
        self.assertEqual(result.returncode, 1)
        self.assertIn("audible-handoff-call-lifecycle: no receipt", result.stdout)
        self.assertIn("No release decision", result.stdout)

    def test_provenance_receipt_cannot_replace_platform_signature(self):
        self.records["installer-signature"]["source"] = "attestation-verification"
        with self.assertRaisesRegex(evidence.InvalidKit, "wrong evidence class"):
            self._check()

    def test_transplanted_receipt_rejected_for_each_binding_dimension(self):
        record = self.records["clean-install-and-servicing"]
        values = {"project": "other/project", "commit": "3" * 40, "tree": "4" * 40,
                  "version": "1.0.1", "build_run": "7000000/1",
                  "sealed_at": "2026-12-24T04:29:00Z", "platform": "windows-arm64",
                  "route": "profile-driver", "installer_sha256": "5" * 64,
                  "driver_package_sha256": "6" * 64}
        for key, value in values.items():
            with self.subTest(key=key):
                record["subject"] = {**self.candidate, key: value}
                with self.assertRaisesRegex(evidence.InvalidKit, "different evidence kind or candidate binding"):
                    self._check()

    def test_synthetic_candidate_mix_and_unknown_kinds_fail(self):
        self.records["approved-route"]["kind"] = "claimed-candidate"
        with self.assertRaisesRegex(evidence.InvalidKit, "different evidence kind"):
            self._check()
        self.manifest["kind"] = "release-approved"
        with self.assertRaisesRegex(evidence.InvalidKit, "unknown evidence kind"):
            self._check()

    def test_review_anchors_are_not_obtained_from_manifest(self):
        for anchors, error in [
            ({"commit": "3" * 40}, "different commit"),
            ({"tree": "5" * 40}, "different commit or Git tree"),
            ({"build_run": "7000000/1"}, "different build run/attempt"),
            ({"installer_sha256": "4" * 64}, "different installer identity"),
            ({"installer_sha256": "0" * 64}, "invalid independent"),
            ({"driver_package_sha256": "6" * 64}, "different driver package identity"),
        ]:
            with self.subTest(anchors=anchors), self.assertRaisesRegex(evidence.InvalidKit, error):
                self._check(**anchors)

    def test_timestamp_bounds_and_actual_calendar(self):
        for stamp, error in [
            ("2026-12-24T05:11:00Z", "receipt outside"),
            ("2026-12-24T04:29:59Z", "receipt outside"),
            ("2026-02-31T05:00:00Z", "invalid UTC"),
            ("2026-12-24T05:00:00+00:00", "expected UTC"),
        ]:
            self.records["approved-route"]["at"] = stamp
            with self.subTest(stamp=stamp), self.assertRaisesRegex(evidence.InvalidKit, error):
                self._check()
        for record in self.records.values():
            record["at"] = self.candidate["sealed_at"]
        self.assertEqual(self._check(as_of=self.candidate["sealed_at"]).blockers, ())
        with self.assertRaisesRegex(evidence.InvalidKit, "sealed after"):
            self._check(as_of="2026-12-24T04:29:59Z")

    def test_unknown_gates_typed_values_and_schema_are_invalid(self):
        record = self.records["approved-route"]
        with self.subTest("path-like gate"):
            record["gate"] = "../elsewhere"
            with self.assertRaisesRegex(evidence.InvalidKit, "unknown gate"):
                self._check()
        record["gate"] = "approved-route"
        with self.subTest("boolean status"):
            record["status"] = True
            with self.assertRaisesRegex(evidence.InvalidKit, "unknown reported status"):
                self._check()
        record["status"] = "pass"
        with self.subTest("boolean schema"):
            self.manifest["schema"] = True
            with self.assertRaisesRegex(evidence.InvalidKit, "unknown schema version"):
                self._check()

    def test_duplicate_gate_and_reused_body_are_rejected(self):
        originals = self.manifest["receipts"]
        self.manifest["receipts"] = [originals[0], *originals[:-1]]
        with self.assertRaisesRegex(evidence.InvalidKit, "duplicate receipt"):
            self._check()
        self.manifest["receipts"] = originals
        self.records["installer-signature"]["sha256"] = self.records["approved-route"]["sha256"]
        with self.assertRaisesRegex(evidence.InvalidKit, "reused receipt digest"):
            self._check()

    def test_tampering_and_missing_bytes_never_consistent(self):
        sidecar = self.directory / "installer-signature.receipt"
        original = sidecar.read_bytes()
        sidecar.write_bytes(b"edited")
        with self.assertRaisesRegex(evidence.InvalidKit, "receipt bytes do not match"):
            self._check()
        sidecar.unlink()
        with self.assertRaisesRegex(evidence.InvalidKit, "cannot read evidence file"):
            self._check()
        sidecar.write_bytes(original)
        (self.directory / "installer.bin").write_bytes(b"wrong package")
        with self.assertRaisesRegex(evidence.InvalidKit, "installer bytes do not match"):
            self._check()

    def test_nonregular_input_ignored_not_read(self):
        path = self.directory / "installer-signature.receipt"
        path.unlink()
        try:
            path.symlink_to(self.directory / "approved-route.receipt")
        except OSError:
            self.skipTest("symlinks unavailable")
        with self.assertRaisesRegex(evidence.InvalidKit, "expected ordinary file"):
            self._check()

    def test_bounded_utf8_json_parser_fails_without_input_echo(self):
        inputs = [
            (b'{"schema": 1, "schema": 2}', "duplicate JSON key"),
            (b'{"k": NaN}', "non-JSON"),
            (b"\xff", "invalid UTF-8/JSON"),
            (b"[" * 1500 + b"]" * 1500, "invalid UTF-8/JSON|unknown manifest schema"),
            (b" " * (evidence.MANIFEST_LIMIT + 1), "size outside experiment bounds"),
        ]
        for body, error in inputs:
            (self.directory / "kit.json").write_bytes(body)
            with self.subTest(error=error), self.assertRaisesRegex(evidence.InvalidKit, error):
                evidence.inspect(self.directory, anchors=self.anchors, as_of=self.cutoff)

    def test_driver_route_requires_package_and_dedicated_receipts(self):
        self._fixture(driver=b"fictional driver package, not executable")
        self.assertEqual(self._check().blockers, ())
        with self.assertRaisesRegex(evidence.InvalidKit, "different driver package identity"):
            self._check(driver_package_sha256=None)
        record = self.records["driver-bind-and-unbind"]
        self.manifest["receipts"].remove(record)
        self.assertEqual(self._check().blockers, ("driver-bind-and-unbind: no receipt",))
        self.manifest["receipts"].append(record)
        (self.directory / "driver-package.bin").write_bytes(b"wrong package")
        with self.assertRaisesRegex(evidence.InvalidKit, "driver package bytes do not match"):
            self._check()
        (self.directory / "driver-package.bin").unlink()
        with self.assertRaisesRegex(evidence.InvalidKit, "cannot read evidence file"):
            self._check()

    def test_no_downgrade_to_user_mode_with_driver_payload_or_unknown_route(self):
        (self.directory / "driver-package.bin").write_bytes(b"unclaimed driver")
        with self.assertRaisesRegex(evidence.InvalidKit, "unexpected driver package"):
            self._check()
        self.candidate["route"] = "whole-radio"
        with self.assertRaisesRegex(evidence.InvalidKit, "route not covered"):
            self._check()

    def test_invalid_claims_cannot_echo_sensitive_input(self):
        self.records["approved-route"]["gate"] = "PRIVATE-NOT-TO-BE-PRINTED"
        result = self._cli()
        self.assertEqual(result.returncode, 2)
        self.assertIn("No release decision", result.stdout)
        self.assertNotIn("PRIVATE-NOT-TO-BE-PRINTED", result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
