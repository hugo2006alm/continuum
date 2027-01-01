# SPDX-License-Identifier: GPL-3.0-only
"""Controlled digital fixtures only; no device access."""

import io
import math
import struct
import subprocess
import sys
import unittest

import stereo_probe as probe


class StereoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.wav = probe.stimulus()

    def alter(self, change):
        result = bytearray(self.wav)
        for i, (left, right) in enumerate(struct.iter_unpack("<hh", self.wav[44:])):
            struct.pack_into("<hh", result, 44 + 4*i, *change(i, left, right))
        return probe.measure(io.BytesIO(result))

    def test_reference(self):
        report = probe.measure(io.BytesIO(self.wav))
        self.assertEqual(len(self.wav), 44 + 4*48000*4)
        self.assertEqual(report["flags"], [])
        self.assertEqual(report["physical_acceptance"], "HOLD")
        self.assertEqual([s["side"] for s in report["slots"]], list("LRLR"))
        self.assertEqual([s["hz"] for s in report["slots"]], [440, 880, 880, 440])
        self.assertTrue(all(s["worst_db"] is None for s in report["slots"]))

    def test_mono(self):
        report = self.alter(lambda i, l, r: (l+r, l+r))
        self.assertEqual(report["flags"], ["leakage"])
        self.assertEqual(report["slots"][0]["worst_db"], 0)

    def test_swapped(self):
        self.assertIn("weak_or_absent", self.alter(lambda i, l, r: (r, l))["flags"])

    def test_silence(self):
        report = self.alter(lambda i, l, r: (0, 0))
        self.assertEqual(report["flags"], ["weak_or_absent"])
        self.assertEqual(report["slots"][3]["weak_windows"], 8)

    def test_short_dropout(self):
        report = self.alter(lambda i, l, r: (0, 0) if 4800 <= i < 9600 else (l, r))
        self.assertEqual(report["slots"][0]["weak_windows"], 1)
        self.assertIn("weak_or_absent", report["flags"])

    def test_short_dropout_hidden_by_full_window_energy(self):
        # A single 10 ms gap retains roughly 90% of the scored tone energy
        # and used to pass the 100 ms aggregate-only check.
        report = self.alter(lambda i, l, r: (0, 0) if 9600 <= i < 10080 else (l, r))
        slot = report["slots"][0]
        self.assertEqual(slot["weak_windows"], 0)
        self.assertEqual(slot["off_tone_windows"], 0)
        self.assertIn("weak_or_absent", report["flags"])
        self.assertEqual(slot["weak_10ms_subwindows"], 1)
        self.assertTrue(all(s["weak_10ms_subwindows"] == 0 for s in report["slots"][1:]))

    def test_reference_subwindows_and_scoring_boundaries(self):
        self.assertTrue(all(s["weak_10ms_subwindows"] == 0
                            for s in probe.measure(io.BytesIO(self.wav))["slots"]))
        # Initial/final ramps are deliberately outside the measured region.
        report = self.alter(lambda i, l, r: (0, 0) if i < 4800 else (l, r))
        self.assertEqual(report["flags"], [])
        self.assertEqual(report["slots"][0]["weak_10ms_subwindows"], 0)
        silence = self.alter(lambda i, l, r: (0, 0))
        self.assertTrue(all(s["weak_10ms_subwindows"] == 80 for s in silence["slots"]))

    def test_dropout_subwindows_on_every_role_and_frequency(self):
        for slot_index in range(4):
            with self.subTest(slot=slot_index):
                start = slot_index * probe.RATE + 9600
                report = self.alter(lambda i, l, r: (0, 0) if start <= i < start + 480 else (l, r))
                self.assertEqual([s["weak_10ms_subwindows"] for s in report["slots"]],
                                 [int(i == slot_index) for i in range(4)])
                self.assertIn("weak_or_absent", report["flags"])

    def test_unaligned_quiet_intervals(self):
        # Split across 10 ms chunks, then across two 100 ms tone windows.
        for start in (5040, 9360, 9601):
            with self.subTest(start=start):
                report = self.alter(
                    lambda i, l, r: (0, 0) if start <= i < start + 480 else (l, r))
                slot = report["slots"][0]
                self.assertIn("weak_or_absent", report["flags"])
                self.assertTrue(slot["weak_10ms_sliding"])
                self.assertEqual(slot["valid_windows"], 8)
                if start != 9601:
                    self.assertEqual(slot["weak_10ms_subwindows"], 0)
                self.assertFalse(any(s["weak_10ms_sliding"] for s in report["slots"][1:]))

    def test_sliding_threshold_and_last_position(self):
        self.assertFalse(probe._has_weak_interval([100] * 481))
        self.assertTrue(probe._has_weak_interval([4096] + [99] * 480))

    def test_leakage(self):
        for divisor in (5, 20):
            report = self.alter(lambda i, l, r: (l+r//divisor,r+l//divisor))
            self.assertAlmostEqual(report["slots"][1]["worst_db"],
                                   13.98 if divisor == 5 else 26.02, delta=0.05)
            self.assertEqual("leakage" in report["flags"], divisor == 5)

    def test_short_leakage_across_tone_windows(self):
        for slot in range(4):
            with self.subTest(slot=slot):
                start = slot * probe.RATE + 9360
                report = self.alter(
                    lambda i, l, r: (l+r//5, r+l//5) if start <= i < start+480 else (l, r))
                self.assertEqual(report["flags"], ["leakage"])
                self.assertGreater(report["slots"][slot]["worst_db"], 20)
                self.assertEqual([s["leakage_10ms_sliding"] for s in report["slots"]],
                                 [i == slot for i in range(4)])

    def test_short_leakage_threshold(self):
        # Exactly 20 dB is allowed. Only the final sample crosses the limit.
        self.assertFalse(probe._has_short_leakage([100]*480, [10]*480))
        self.assertTrue(probe._has_short_leakage([100]*481, [10]*480 + [11]))
        self.assertFalse(probe._has_short_leakage([99]*480, [99]*480))

    def test_short_leakage_excludes_invalid_neighbors_and_slot_margins(self):
        # Opposite noise on an off-tone window must not spill into its neighbors.
        report = self.alter(lambda i, l, r: (1000*(-1)**i, 2000)
                            if 9600 <= i < 14400 or i < 4800 else (l, r))
        self.assertEqual(report["flags"], ["off_tone"])
        self.assertFalse(report["slots"][0]["leakage_10ms_sliding"])

    def test_short_tone_projection_is_phase_independent(self):
        for hz in (440, 880):
            for phase in (0, math.pi / 4, math.pi / 2, math.pi):
                with self.subTest(hz=hz, phase=phase):
                    samples = [round(4096 * math.sin(math.tau * hz * i / probe.RATE + phase))
                               for i in range(3 * probe.CONTINUITY_WINDOW)]
                    self.assertFalse(probe._has_short_off_tone(samples, hz))
                    samples[-probe.CONTINUITY_WINDOW:] = [2048 * (-1)**i
                                                         for i in range(probe.CONTINUITY_WINDOW)]
                    self.assertTrue(probe._has_short_off_tone(samples, hz))
        self.assertFalse(probe._has_short_off_tone([0] * probe.CONTINUITY_WINDOW, 440))

    def test_short_off_tone_crossing_aggregate_boundary(self):
        for slot, (side, _) in enumerate(probe.SLOTS):
            with self.subTest(slot=slot):
                start = slot * probe.RATE + 9360
                def replace_tone(i, left, right):
                    if start <= i < start + probe.CONTINUITY_WINDOW:
                        noise = 2048 * (-1)**i
                        return (noise, right) if side == 0 else (left, noise)
                    return left, right
                report = self.alter(replace_tone)
                self.assertEqual(report["flags"], ["off_tone"])
                self.assertEqual(report["slots"][slot]["valid_windows"], 8)
                self.assertEqual([s["off_tone_10ms_sliding"] for s in report["slots"]],
                                 [i == slot for i in range(4)])

    def test_wrong_tone_same_side(self):
        report = self.alter(lambda i, l, r: (1000*(-1)**i,0) if i < 48000 else (l, r))
        self.assertIn("off_tone", report["flags"])

    def test_clipping(self):
        for rail in (-32768, 32767):
            report = self.alter(lambda i, l, r: (rail, r) if i == 5000 else (l, r))
            self.assertIn("rail_sample", report["flags"])

    def test_noncanonical(self):
        for data in (b"", self.wav[:-1], self.wav+b"X", self.wav[:22]+b"\x01"+self.wav[23:]):
            with self.assertRaises(ValueError):
                probe.measure(io.BytesIO(data))

    def test_binary_cli(self):
        command = [sys.executable, probe.__file__]
        wav = subprocess.run(command + ["generate"], capture_output=True, check=True).stdout
        self.assertEqual(wav, self.wav)
        dropout = bytearray(wav)
        dropout[44 + 9600*4:44 + 10080*4] = bytes(480*4)
        split = bytearray(wav)
        split[44 + 9360*4:44 + 9840*4] = bytes(480*4)
        corrupted = bytearray(wav)
        for i in range(9360, 9840):
            struct.pack_into("<h", corrupted, 44 + i*4, 2048 * (-1)**i)
        for data, status in ((wav, 0), (dropout, 1), (split, 1), (corrupted, 1),
                             (wav[:44] + bytes(768000), 1), (b"PRIVATE_SENTINEL", 2)):
            result = subprocess.run(command + ["measure"], input=data, capture_output=True)
            self.assertEqual(result.returncode, status)
            self.assertNotIn(b"PRIVATE_SENTINEL", result.stdout + result.stderr)
