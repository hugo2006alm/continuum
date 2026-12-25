# SPDX-License-Identifier: GPL-3.0-only
"""Read-only metadata snapshots for the approved EXP-007 RZ616 capture bench.

No Bluetooth API, pairing, USB handoff, packet capture, connection or file output.
Snapshot evidence is not a physical-control result or permission to run a trial.
"""

from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
import sys

VBOXMANAGE = r"C:\Program Files\Oracle\VirtualBox\VBoxManage.exe"
MAX_HOST_TEXT = 256 * 1024
MAX_ENTRIES = 512
MAX_ATTR_TEXT = 64
VID, PID = "0489", "e0d8"
HOST_STATES = {state: state for state in ("available", "busy", "captured", "held", "unavailable")}
HOST_STATES["not supported"] = "unsupported"
RUNTIME_STATES = {"active", "suspended", "suspending", "resuming", "unsupported", "error"}
USB_DEVICE = re.compile(r"(?:usb[0-9]+|[0-9]+-[0-9]+(?:\.[0-9]+)*)\Z")
HCI_DEVICE = re.compile(r"hci[0-9]+\Z")


class ObservationError(ValueError):
    """A redacted, fixed diagnostic error. Never embed raw command output or paths."""


def host_fields(count=None, state=None):
    return {"matching_usb_devices": count, "capture_state": state}


def guest_fields(count=None, interfaces=None, hci=None, runtime=None):
    return {"matching_usb_devices": count, "btusb_interfaces": interfaces,
            "matching_hci_controllers": hci, "runtime_status": runtime}


def parse_host(text):
    """Return only matching-ID count and allowlisted current-state category."""
    if not isinstance(text, str) or len(text) > MAX_HOST_TEXT:
        raise ObservationError("host output exceeds parser limit")
    lines = text.splitlines()
    if not lines or lines[0].strip() != "Host USB Devices:":
        raise ObservationError("unrecognized host output")
    body = "\n".join(lines[1:]).strip()
    if body == "<none>":
        return host_fields(0)
    if not body.startswith("UUID:"):
        raise ObservationError("incomplete host records")
    records = re.split(r"(?m)^UUID:", body)[1:]
    if not records or len(records) > MAX_ENTRIES:
        raise ObservationError("invalid host record count")
    matches = []
    for record in records:
        ids = []
        for field in ("VendorId", "ProductId"):
            entries = re.findall(rf"(?mi)^{field}:([^\n]*)$", record)
            if len(entries) != 1:
                raise ObservationError("incomplete host device identity")
            value = re.fullmatch(r"\s*0x([0-9a-f]{4})(?:\s+\(([0-9a-f]{4})\))?\s*",
                                 entries[0], re.IGNORECASE)
            if value is None or (value[2] is not None and value[1].lower() != value[2].lower()):
                raise ObservationError("invalid host device identity")
            ids.append(value[1].lower())
        if tuple(ids) != (VID, PID):
            continue
        states = re.findall(r"(?mi)^Current State:([^\n]*)$", record)
        if len(states) > 1:
            raise ObservationError("ambiguous host capture state")
        matches.append(HOST_STATES.get(states[0].strip().lower()) if states else None)
    return host_fields(len(matches), matches[0] if len(matches) == 1 else None)


def collect_host():
    """Call the existing Windows VirtualBox CLI once; never emit its raw output."""
    try:
        result = subprocess.run([VBOXMANAGE, "list", "usbhost"], stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                timeout=5, check=False)
    except (OSError, subprocess.SubprocessError):
        raise ObservationError("host query failed") from None
    if result.returncode != 0:
        raise ObservationError("host query failed")
    if len(result.stdout) > MAX_HOST_TEXT:
        raise ObservationError("host output exceeds parser limit")
    return parse_host(result.stdout.decode("utf-8", errors="replace"))


def entries(directory):
    found = []
    for item in directory.iterdir():
        if len(found) >= MAX_ENTRIES:
            raise ObservationError("sysfs entry limit exceeded")
        found.append(item)
    return found


def attribute(path):
    with path.open("r", encoding="ascii") as stream:
        value = stream.read(MAX_ATTR_TEXT + 1)
    if len(value) > MAX_ATTR_TEXT:
        raise ObservationError("sysfs attribute exceeds parser limit")
    return value.strip().lower()


def matching_usb(root):
    found = []
    try:
        for item in entries(root / "bus/usb/devices"):
            if not USB_DEVICE.fullmatch(item.name):
                continue
            pair = tuple(attribute(item / key) for key in ("idVendor", "idProduct"))
            if any(not re.fullmatch(r"[0-9a-f]{4}", value) for value in pair):
                raise ObservationError("invalid guest device identity")
            if pair == (VID, PID):
                found.append(item.resolve(strict=True))
    except (OSError, UnicodeError, RuntimeError):
        raise ObservationError("guest USB inventory unavailable") from None
    return found


def count_btusb(device):
    count = 0
    try:
        pattern = re.compile(re.escape(device.name) + r":[0-9]+\.[0-9]+\Z")
        for iface in entries(device):
            if not pattern.fullmatch(iface.name):
                continue
            driver = iface / "driver"
            if driver.is_symlink() and driver.resolve(strict=True).name == "btusb":
                count += 1
    except (OSError, ObservationError, RuntimeError):
        return None
    return count


def count_hci(root, device):
    directory = root / "class/bluetooth"
    try:
        controllers = entries(directory)
    except FileNotFoundError:
        # On Linux the class may not have been registered at this instant.
        try:
            if (root / "class").is_dir() and not directory.is_symlink():
                return 0
        except OSError:
            pass
        return None
    except (OSError, ObservationError):
        return None
    count = 0
    try:
        for item in controllers:
            if not HCI_DEVICE.fullmatch(item.name):
                continue
            parent = (item / "device").resolve(strict=True)
            if parent == device or device in parent.parents:
                count += 1
    except (OSError, RuntimeError):
        return None
    return count


def usb_generation(device):
    # The kernel's temporary USB bus/device numbers are local comparison tokens
    # only. They are never emitted. A reset can preserve the sysfs path.
    try:
        tokens = tuple(attribute(device / key) for key in ("busnum", "devnum"))
    except (OSError, UnicodeError):
        raise ObservationError("guest USB generation unavailable") from None
    if any(not re.fullmatch(r"[0-9]{1,6}", token) for token in tokens):
        raise ObservationError("guest USB generation unavailable")
    return tokens


def scan_guest(root):
    found = matching_usb(root)
    if len(found) != 1:
        return guest_fields(len(found))
    device = found[0]
    generation = usb_generation(device)
    try:
        runtime = attribute(device / "power/runtime_status")
    except (OSError, ObservationError, UnicodeError):
        runtime = None
    interfaces, hci = count_btusb(device), count_hci(root, device)
    # Check for visible changes during this one snapshot; this neither makes
    # the reads atomic nor proves continuous presence between snapshots.
    if matching_usb(root) != found or usb_generation(device) != generation:
        raise ObservationError("guest USB inventory changed during observation")
    return guest_fields(1, interfaces, hci,
                        runtime if runtime in RUNTIME_STATES else None)


def utc_timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def main(argv):
    if argv == ["--help"]:
        print("usage: rz616_capture_snapshot.py host|guest")
        return 0
    if argv not in (["host"], ["guest"]):
        print("usage: rz616_capture_snapshot.py host|guest", file=sys.stderr)
        return 2
    side = argv[0]
    started = utc_timestamp()
    try:
        if side == "host" and sys.platform == "win32":
            observation = collect_host()
        elif side == "guest" and sys.platform.startswith("linux"):
            observation = scan_guest(Path("/sys"))
        else:
            raise ObservationError("wrong operating system for observation")
        status = "observed"
    except (ObservationError, OSError, UnicodeError, RuntimeError):
        observation = host_fields() if side == "host" else guest_fields()
        status = "unavailable"
    print(json.dumps({"schema": 1, "side": side, "status": status,
                      "started_utc": started, "finished_utc": utc_timestamp(),
                      "observation": observation}, sort_keys=True))
    return 0 if status == "observed" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
