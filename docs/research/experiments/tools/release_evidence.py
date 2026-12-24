# SPDX-License-Identifier: GPL-3.0-only
"""EXP-009: offline byte and declaration consistency, never a release gate."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import stat


PROJECT = "hugo2006alm/continuum"
MANIFEST_LIMIT = 128 * 1024
RECEIPT_LIMIT = 8 * 1024 * 1024
PACKAGE_LIMIT = 512 * 1024 * 1024
GATES = {
    "approved-route": "decision-record",
    "installer-signature": "platform-verification",
    "build-provenance": "attestation-verification",
    "inventory-and-license": "supply-chain-review",
    "audible-handoff-call-lifecycle": "physical-observation",
    "native-notice-and-undo": "physical-observation",
    "hd-stereo-and-airpods-mic": "physical-observation",
    "clean-install-and-servicing": "protected-windows-test",
    "rollback-and-stock-restore": "protected-windows-test",
    "fault-and-privacy-regression": "privacy-and-fault-review",
}
DRIVER_GATES = {
    "driver-catalog-and-integrity": "platform-verification",
    "driver-bind-and-unbind": "protected-windows-test",
}
CANDIDATE_KEYS = {
    "project", "commit", "tree", "version", "build_run", "sealed_at",
    "platform", "route", "installer_sha256", "driver_package_sha256",
}
RECEIPT_KEYS = {"gate", "kind", "subject", "source", "at", "status", "sha256"}
BUILD_RUN = r"[1-9][0-9]{0,19}/[1-9][0-9]{0,5}"


class InvalidKit(ValueError):
    """Report a type, path, byte or binding mismatch without echoing input."""


@dataclass(frozen=True)
class Intake:
    kind: str
    blockers: tuple[str, ...]


@dataclass(frozen=True)
class ReviewAnchors:
    commit: str
    tree: str
    build_run: str
    installer_sha256: str
    driver_package_sha256: str | None = None


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise InvalidKit(message)


def _has_keys(value: object, keys: set[str]) -> bool:
    return type(value) is dict and value.keys() == keys


def _matches(value: object, pattern: str) -> bool:
    return type(value) is str and re.fullmatch(pattern, value) is not None


def _hex(value: object, digits: int) -> bool:
    return _matches(value, f"[0-9a-f]{{{digits}}}") and value != "0" * digits


def _utc(value: object) -> datetime:
    _require(_matches(value, r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z"),
             "expected UTC timestamp to whole seconds")
    try:
        return datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError:
        raise InvalidKit("invalid UTC timestamp") from None


def _reparse(info: os.stat_result) -> bool:
    return bool(getattr(info, "st_file_attributes", 0) &
                getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0))


def _file_id(info: os.stat_result) -> tuple:
    # Compare like APIs (path -> path or descriptor -> descriptor). Keep
    # ctime checks on each, including platforms where it is creation time.
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns,
            info.st_ctime_ns, info.st_nlink, stat.S_IFMT(info.st_mode),
            getattr(info, "st_birthtime_ns", None),
            getattr(info, "st_file_attributes", None),
            getattr(info, "st_reparse_tag", None))


def _windows_cross_file_id(info: os.stat_result) -> tuple:
    # Windows path stat and fd stat need not give the same st_ctime. Use
    # volume/file index plus the documented creation time and data metadata
    # for the cross-API comparison, and compare ctime within each API.
    birth = getattr(info, "st_birthtime_ns", None)
    _require(info.st_dev != 0 and info.st_ino != 0 and birth is not None
             and getattr(info, "st_file_attributes", None) is not None
             and getattr(info, "st_reparse_tag", None) is not None,
             "Windows file identity unavailable (requires supported filesystem and Python 3.12+)")
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, birth,
            info.st_nlink, stat.S_IFMT(info.st_mode),
            getattr(info, "st_file_attributes", None),
            getattr(info, "st_reparse_tag", None))


def _ordinary_file(info: os.stat_result) -> bool:
    return stat.S_ISREG(info.st_mode) and not _reparse(info)


def _open_readonly(path: Path) -> int:
    if os.name != "nt":
        flags = os.O_RDONLY
        for option in ("O_BINARY", "O_NOFOLLOW", "O_NONBLOCK"):
            flags |= getattr(os, option, 0)
        return os.open(path, flags)

    # Windows has no POSIX O_NOFOLLOW. Open the final reparse point itself
    # instead of following it. This is a static-kit reviewer, so deny
    # sharing for writes/deletion while reading. No privilege, no execution.
    import ctypes
    from ctypes import wintypes
    import msvcrt

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    create = kernel.CreateFileW
    create.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                       wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    create.restype = wintypes.HANDLE
    close = kernel.CloseHandle
    close.argtypes = [wintypes.HANDLE]
    close.restype = wintypes.BOOL
    generic_read, file_share_read, open_existing = 0x80000000, 0x1, 3
    open_reparse_point = 0x00200000  # FILE_FLAG_OPEN_REPARSE_POINT
    handle = create(str(path), generic_read, file_share_read, None,
                    open_existing, open_reparse_point, None)
    if handle == wintypes.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        # Ownership transfers to the descriptor on success.
        return msvcrt.open_osfhandle(handle, os.O_RDONLY | os.O_BINARY)
    except BaseException:
        close(handle)
        raise


def _windows_handle_stamp(fd: int) -> tuple:
    # A same-handle native check ensures that the object itself is an
    # ordinary disk file, and observes metadata ChangeTime independently of
    # Python's ambiguous Windows st_ctime. LastAccessTime is intentionally
    # excluded: the act of reading may update it.
    import ctypes
    from ctypes import wintypes
    import msvcrt

    class BasicInfo(ctypes.Structure):
        _fields_ = [(name, ctypes.c_longlong) for name in (
            "CreationTime", "LastAccessTime", "LastWriteTime", "ChangeTime")
        ] + [("FileAttributes", wintypes.DWORD)]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    file_type = kernel.GetFileType
    file_type.argtypes = [wintypes.HANDLE]
    file_type.restype = wintypes.DWORD
    get_info = kernel.GetFileInformationByHandleEx
    get_info.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD]
    get_info.restype = wintypes.BOOL
    handle = msvcrt.get_osfhandle(fd)
    _require(file_type(handle) == 1, "expected ordinary disk file")
    info = BasicInfo()
    if not get_info(handle, 0, ctypes.byref(info), ctypes.sizeof(info)):
        raise ctypes.WinError(ctypes.get_last_error())  # FileBasicInfo
    _require(not (info.FileAttributes & (stat.FILE_ATTRIBUTE_DIRECTORY |
                                         stat.FILE_ATTRIBUTE_REPARSE_POINT)),
             "expected ordinary disk file")
    return (info.CreationTime, info.LastWriteTime, info.ChangeTime, info.FileAttributes)


def _read(directory: Path, name: str, limit: int, *, digest: bool = True) -> bytes | str:
    """Read fixed file names only, from a caller-owned static directory."""
    path = directory / name
    try:
        initial = path.lstat()
        _require(_ordinary_file(initial), f"{name}: expected ordinary file")
        _require(0 < initial.st_size <= limit, f"{name}: size outside experiment bounds")
        with os.fdopen(_open_readonly(path), "rb") as stream:
            opened = os.fstat(stream.fileno())
            windows = os.name == "nt"
            cross_id = _windows_cross_file_id if windows else _file_id
            _require(_ordinary_file(opened) and cross_id(initial) == cross_id(opened),
                     f"{name}: file changed before read")
            native_stamp = _windows_handle_stamp(stream.fileno()) if windows else None
            if digest:
                hasher = hashlib.sha256()
                remaining = opened.st_size
                while remaining:
                    chunk = stream.read(min(remaining, 1024 * 1024))
                    _require(bool(chunk), f"{name}: unexpected end of file")
                    hasher.update(chunk)
                    remaining -= len(chunk)
                result = hasher.hexdigest()
            else:
                result = stream.read(opened.st_size)
                _require(len(result) == opened.st_size, f"{name}: unexpected end of file")
            _require(not stream.read(1) and _file_id(opened) == _file_id(os.fstat(stream.fileno())),
                     f"{name}: file changed during read")
            if windows:
                _require(native_stamp == _windows_handle_stamp(stream.fileno()),
                         f"{name}: native file metadata changed during read")
            final = path.lstat()
            _require(_ordinary_file(final) and _file_id(initial) == _file_id(final),
                     f"{name}: file path changed during read")
            return result
    except OSError:
        raise InvalidKit(f"{name}: cannot read evidence file") from None


def _unique_pairs(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = {}
    for key, value in pairs:
        _require(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def _bad_constant(_: str) -> None:
    raise InvalidKit("non-JSON number")


def _manifest(directory: Path) -> dict:
    try:
        return json.loads(_read(directory, "kit.json", MANIFEST_LIMIT, digest=False).decode("utf-8"),
                          object_pairs_hook=_unique_pairs, parse_constant=_bad_constant)
    except InvalidKit:
        raise
    except (ValueError, RecursionError):
        raise InvalidKit("invalid UTF-8/JSON manifest") from None


def inspect(directory: Path, *, anchors: ReviewAnchors, as_of: str) -> Intake:
    """Check internal consistency against separately supplied review anchors."""
    _require(_hex(anchors.commit, 40) and _hex(anchors.tree, 40) and
             _matches(anchors.build_run, BUILD_RUN) and _hex(anchors.installer_sha256, 64) and
             (anchors.driver_package_sha256 is None or _hex(anchors.driver_package_sha256, 64)),
             "invalid independent review anchors")
    cutoff = _utc(as_of)
    try:
        info = directory.lstat()
    except OSError:
        raise InvalidKit("kit directory unavailable") from None
    _require(stat.S_ISDIR(info.st_mode) and not _reparse(info), "expected ordinary kit directory")

    manifest = _manifest(directory)
    _require(_has_keys(manifest, {"schema", "kind", "candidate", "receipts"}),
             "unknown manifest schema")
    _require(type(manifest["schema"]) is int and manifest["schema"] == 1, "unknown schema version")
    kind = manifest["kind"]
    _require(kind in ("synthetic", "claimed-candidate"), "unknown evidence kind")
    candidate = manifest["candidate"]
    _require(_has_keys(candidate, CANDIDATE_KEYS), "candidate fields do not match schema")
    _require(candidate["project"] == PROJECT and candidate["platform"] == "windows-x64",
             "unexpected project or platform")
    _require(candidate["commit"] == anchors.commit and candidate["tree"] == anchors.tree,
             "different commit or Git tree")
    _require(candidate["build_run"] == anchors.build_run, "different build run/attempt")
    _require(candidate["installer_sha256"] == anchors.installer_sha256,
             "different installer identity")
    _require(_matches(candidate["version"], r"(?:0|[1-9][0-9]{0,5})(?:\.(?:0|[1-9][0-9]{0,5})){2}"),
             "invalid stable version")
    sealed = _utc(candidate["sealed_at"])
    _require(sealed <= cutoff, "candidate sealed after review cutoff")
    route = candidate["route"]
    _require(route in ("user-mode", "profile-driver"), "route not covered by experiment")
    driver_hash = candidate["driver_package_sha256"]
    _require((route == "user-mode" and driver_hash is None) or
             (route == "profile-driver" and _hex(driver_hash, 64)),
             "incorrect driver package identity for route")
    _require(driver_hash == anchors.driver_package_sha256, "different driver package identity")

    expected = dict(GATES)
    if route == "profile-driver":
        expected.update(DRIVER_GATES)

    receipts = manifest["receipts"]
    _require(type(receipts) is list and len(receipts) <= len(expected), "invalid receipt list")
    seen: set[str] = set()
    hashes = {anchors.installer_sha256}
    if driver_hash is not None:
        _require(driver_hash not in hashes, "same bytes declared as installer and driver package")
        hashes.add(driver_hash)
    hold = []

    for receipt in receipts:
        _require(_has_keys(receipt, RECEIPT_KEYS), "receipt fields do not match schema")
        gate = receipt["gate"]
        _require(type(gate) is str and gate in expected, "unknown gate for candidate route")
        _require(gate not in seen, f"{gate}: duplicate receipt")
        seen.add(gate)
        _require(receipt["kind"] == kind and receipt["subject"] == candidate,
                 f"{gate}: different evidence kind or candidate binding")
        _require(receipt["source"] == expected[gate], f"{gate}: wrong evidence class")
        _require(sealed <= _utc(receipt["at"]) <= cutoff, f"{gate}: receipt outside review window")
        digest = receipt["sha256"]
        _require(_hex(digest, 64) and digest not in hashes, f"{gate}: invalid or reused receipt digest")
        hashes.add(digest)
        status = receipt["status"]
        _require(status in ("pass", "fail", "hold", "unknown"), f"{gate}: unknown reported status")
        _require(_read(directory, f"{gate}.receipt", RECEIPT_LIMIT) == digest,
                 f"{gate}: receipt bytes do not match declaration")
        if status != "pass":
            hold.append(f"{gate}: reported {status}")

    _require(_read(directory, "installer.bin", PACKAGE_LIMIT) == anchors.installer_sha256,
             "installer bytes do not match review anchor")
    if driver_hash is not None:
        _require(_read(directory, "driver-package.bin", PACKAGE_LIMIT) == driver_hash,
                 "driver package bytes do not match declaration")
    else:
        _require(not os.path.lexists(directory / "driver-package.bin"),
                 "unexpected driver package in user-mode kit")

    hold.extend(f"{gate}: no receipt" for gate in expected.keys() - seen)
    return Intake(kind, tuple(sorted(hold)))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--expected-commit", required=True)
    parser.add_argument("--expected-tree", required=True)
    parser.add_argument("--expected-build-run", required=True, help="reviewed run id/attempt")
    parser.add_argument("--expected-installer-sha256", required=True)
    parser.add_argument("--expected-driver-package-sha256")
    parser.add_argument("--as-of", required=True, help="review cutoff in UTC YYYY-MM-DDTHH:MM:SSZ")
    args = parser.parse_args()
    anchors = ReviewAnchors(args.expected_commit, args.expected_tree, args.expected_build_run,
                            args.expected_installer_sha256, args.expected_driver_package_sha256)
    try:
        result = inspect(args.directory, anchors=anchors, as_of=args.as_of)
    except InvalidKit as exc:
        print(f"Invalid evidence kit: {exc}. No release decision.")
        return 2
    if result.blockers:
        print(f"{result.kind}: hold at intake. No release decision.")
        for blocker in result.blockers:
            print(f"- {blocker}")
        return 1
    print(f"{result.kind}: bytes and declarations consistent; independent verification required. "
          "No release decision.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
