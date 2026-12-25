# SPDX-License-Identifier: GPL-3.0-only
"""Synthetic, offline tests for the scoped capture observer."""

import contextlib
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import rz616_capture_snapshot as snap


def record(vid="0489", pid="e0d8", state="Busy", extra=""):
    return ("UUID: PRIVATE-Identifier\n"
            f"VendorId: 0x{vid} ({vid})\n"
            f"ProductId: 0x{pid} ({pid})\n"
            "SerialNumber: PRIVATE-Serial\nAddress: PRIVATE-Address\n"
            f"{extra}Current State: {state}\n")


def host(*records):
    return "Host USB Devices:\n\n" + "\n".join(records)


class HostTests(unittest.TestCase):
    def test_exact_device_and_states(self):
        for original, expected in (("Busy", "busy"), ("Available", "available"),
                                   ("Captured", "captured"), ("Held", "held")):
            with self.subTest(state=original):
                observed = snap.parse_host(host(record("AAAA", "bbbb"), record(state=original)))
                self.assertEqual(observed, {"matching_usb_devices": 1,
                                            "capture_state": expected})

    def test_absence_versus_ambiguous(self):
        self.assertEqual(snap.parse_host(host("<none>")),
                         {"matching_usb_devices": 0, "capture_state": None})
        self.assertEqual(snap.parse_host(host(record("aaaa", "bbbb"))),
                         {"matching_usb_devices": 0, "capture_state": None})
        self.assertEqual(snap.parse_host(host(record(), record(state="Captured"))),
                         {"matching_usb_devices": 2, "capture_state": None})

    def test_state_unknown_not_leaked(self):
        for state in ("", "PRIVATE-State"):
            observed = snap.parse_host(host(record(state=state)))
            self.assertIsNone(observed["capture_state"])
            self.assertNotIn("PRIVATE", json.dumps(observed))

    def test_malformed_and_truncated_not_absence(self):
        bad = ("", "permission denied PRIVATE-error", "Host USB Devices:\n",
               host(record().replace("ProductId: 0xe0d8 (e0d8)\n", "")),
               host(record(extra="VendorId: 0x0489 (0489)\n")),
               host(record(vid="0489", pid="short")),
               host(record().replace("0x0489 (0489)", "0x0489 (1234)")),
               host(record()) + "\nUUID: truncated\n",
               "X" * (snap.MAX_HOST_TEXT + 1))
        for text in bad:
            with self.subTest(case=len(text)), self.assertRaises(snap.ObservationError):
                snap.parse_host(text)

    def test_error_output_does_not_expose_stdout_stderr(self):
        completed = subprocess.CompletedProcess([], 1, b"PRIVATE-stdout", b"PRIVATE-stderr")
        with patch.object(snap.subprocess, "run", return_value=completed):
            with self.assertRaisesRegex(snap.ObservationError, "^host query failed$"):
                snap.collect_host()

    def test_timeout_and_oversized_raw_output_remain_redacted(self):
        timeout = subprocess.TimeoutExpired("PRIVATE-command", 5, output=b"PRIVATE-output")
        with patch.object(snap.subprocess, "run", side_effect=timeout):
            with self.assertRaisesRegex(snap.ObservationError, "^host query failed$"):
                snap.collect_host()
        completed = subprocess.CompletedProcess([], 0, bytes(snap.MAX_HOST_TEXT + 1), b"")
        with patch.object(snap.subprocess, "run", return_value=completed):
            with self.assertRaisesRegex(snap.ObservationError, "^host output exceeds parser limit$"):
                snap.collect_host()

    def test_hardened_host_invocation(self):
        completed = subprocess.CompletedProcess([], 0, host(record()).encode(), b"")
        with patch.object(snap.subprocess, "run", return_value=completed) as called:
            self.assertEqual(snap.collect_host()["capture_state"], "busy")
        args, kwargs = called.call_args
        self.assertEqual(args[0], [snap.VBOXMANAGE, "list", "usbhost"])
        self.assertEqual(kwargs["timeout"], 5)
        self.assertEqual(kwargs["stdin"], subprocess.DEVNULL)
        self.assertEqual(kwargs["stderr"], subprocess.DEVNULL)
        self.assertFalse(kwargs.get("shell", False))


class GuestTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.bus = self.root / "bus/usb/devices"
        self.bus.mkdir(parents=True)
        self.devices = self.root / "devices"
        self.devices.mkdir()
        self.bluetooth = self.root / "class/bluetooth"
        self.bluetooth.mkdir(parents=True)
        self.btusb = self.root / "drivers/btusb"
        self.btusb.mkdir(parents=True)

    def usb(self, name="1-2", vid="0489", pid="E0D8", bound=True, runtime="active"):
        device = self.devices / name
        device.mkdir()
        (device / "idVendor").write_text(vid + "\n", encoding="ascii")
        (device / "idProduct").write_text(pid + "\n", encoding="ascii")
        (device / "serial").write_text("PRIVATE-serial", encoding="ascii")
        (device / "busnum").write_text("001", encoding="ascii")
        (device / "devnum").write_text("057", encoding="ascii")
        (device / "power").mkdir()
        (device / "power/runtime_status").write_text(runtime, encoding="ascii")
        iface = device / f"{name}:1.0"
        iface.mkdir()
        if bound:
            (iface / "driver").symlink_to(self.btusb, target_is_directory=True)
        (self.bus / name).symlink_to(device, target_is_directory=True)
        (self.bus / iface.name).symlink_to(iface, target_is_directory=True)
        return device, iface

    def hci(self, iface, name="hci0"):
        controller = iface / name
        controller.mkdir()
        (controller / "device").symlink_to(iface, target_is_directory=True)
        (controller / "address").write_text("PRIVATE-Address", encoding="ascii")
        (self.bluetooth / name).symlink_to(controller, target_is_directory=True)

    def test_usb_driver_and_same_device_hci(self):
        _, other = self.usb("9-9", "1234", "5678")
        self.hci(other, "hci9")
        _, scoped = self.usb()
        self.hci(scoped)
        observed = snap.scan_guest(self.root)
        self.assertEqual(observed, {"matching_usb_devices": 1, "btusb_interfaces": 1,
                                    "matching_hci_controllers": 1, "runtime_status": "active"})
        self.assertNotIn("PRIVATE", json.dumps(observed))

    def test_pnp_not_hci_and_not_bredr(self):
        _, other = self.usb("9-9", "1234", "5678")
        self.hci(other, "hci9")
        self.usb(bound=False, runtime="suspended")
        self.assertEqual(snap.scan_guest(self.root),
                         {"matching_usb_devices": 1, "btusb_interfaces": 0,
                          "matching_hci_controllers": 0, "runtime_status": "suspended"})

    def test_absent_and_ambiguous(self):
        self.assertEqual(snap.scan_guest(self.root),
                         {"matching_usb_devices": 0, "btusb_interfaces": None,
                          "matching_hci_controllers": None, "runtime_status": None})
        self.usb()
        self.usb("1-3")
        self.assertEqual(snap.scan_guest(self.root),
                         {"matching_usb_devices": 2, "btusb_interfaces": None,
                          "matching_hci_controllers": None, "runtime_status": None})

    def test_missing_devices_directory_unknown(self):
        self.bus.rmdir()
        with self.assertRaises(snap.ObservationError):
            snap.scan_guest(self.root)

    def test_missing_class_no_registered_hci(self):
        self.usb()
        self.bluetooth.rmdir()
        self.assertEqual(snap.scan_guest(self.root)["matching_hci_controllers"], 0)

    def test_broken_hci_link_preserves_unknown(self):
        self.usb()
        (self.bluetooth / "hci0").symlink_to(self.devices / "missing")
        self.assertIsNone(snap.scan_guest(self.root)["matching_hci_controllers"])

    def test_unknown_runtime_only(self):
        _, iface = self.usb(runtime="PRIVATE-status")
        self.hci(iface)
        self.assertEqual(snap.scan_guest(self.root),
                         {"matching_usb_devices": 1, "btusb_interfaces": 1,
                          "matching_hci_controllers": 1, "runtime_status": None})

    def test_half_present_device_not_treated_as_absence(self):
        device, _ = self.usb()
        (device / "idProduct").unlink()
        with self.assertRaises(snap.ObservationError):
            snap.scan_guest(self.root)


    def test_guest_generation_changes_during_snapshot(self):
        device, _ = self.usb()
        original = snap.count_btusb

        def changed(path):
            value = original(path)
            (device / "devnum").write_text("058", encoding="ascii")
            return value

        with patch.object(snap, "count_btusb", side_effect=changed):
            with self.assertRaisesRegex(snap.ObservationError, "changed during observation"):
                snap.scan_guest(self.root)

    def test_guest_generation_unavailable(self):
        device, _ = self.usb()
        (device / "devnum").unlink()
        with self.assertRaises(snap.ObservationError):
            snap.scan_guest(self.root)


class CliTests(unittest.TestCase):
    def run_cli(self, args):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = snap.main(args)
        return code, stdout.getvalue(), stderr.getvalue()

    def test_wrong_platform_does_not_query_native_tool(self):
        with patch.object(snap.sys, "platform", "linux"), patch.object(snap, "collect_host") as fn:
            code, out, err = self.run_cli(["host"])
        self.assertEqual(code, 1)
        self.assertEqual(err, "")
        self.assertEqual(json.loads(out)["status"], "unavailable")
        self.assertIsNone(json.loads(out)["observation"]["matching_usb_devices"])
        fn.assert_not_called()

    def test_failure_does_not_echo_private_values(self):
        with patch.object(snap.sys, "platform", "win32"), patch.object(
                snap, "collect_host", side_effect=snap.ObservationError("PRIVATE-Address")):
            code, out, err = self.run_cli(["host"])
        self.assertEqual(code, 1)
        self.assertNotIn("PRIVATE", out + err)
        code, out, err = self.run_cli(["PRIVATE-Argument"])
        self.assertEqual(code, 2)
        self.assertNotIn("PRIVATE", out + err)

    def test_success_is_snapshot_not_trial_result(self):
        with patch.object(snap.sys, "platform", "win32"), patch.object(
                snap, "collect_host", return_value=snap.host_fields(1, "captured")):
            code, out, err = self.run_cli(["host"])
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        value = json.loads(out)
        self.assertEqual(set(value), {"schema", "side", "status", "started_utc", "finished_utc",
                                      "observation"})
        self.assertEqual(value["observation"], snap.host_fields(1, "captured"))


if __name__ == "__main__":
    unittest.main()
