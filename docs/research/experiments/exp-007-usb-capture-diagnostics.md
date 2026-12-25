# EXP-007 — Scoped RZ616 capture diagnosis

**Preparation, 2026-12-25.** Supplements the [physical readiness card](exp-007-physical-readiness.md)
and [pairing admission card](exp-007-pairing-admission.md) for [#20](https://github.com/hugo2006alm/continuum/issues/20).
Neither this document nor the accompanying observer authorizes a USB handoff,
pairing, hardware change or channel trial. No new physical control was run.

## What the retained evidence actually establishes

The [4 December report](exp-007-classic-peer-2026-12-04.md) already distinguishes
installation of the Debian MediaTek firmware, a brief RZ616 HCI observation,
loss of the matching HCI and a rejected hot detach. A read-only review of the
retained VirtualBox log for the EHCI/OHCI run found a log-open time of
2026-12-04 12:42:29.963 UTC, virtual controller initialization/reset messages
about 14 seconds later, and a detach response at approximately 12:43:40.257 UTC:
`E_INVALIDARG`, device not attached to this machine. No VUSB device-attach or
detach entries were retained in that run's release log. Other retained VM logs
had USB disabled. The host USB service logs for the original interval had
rotated; the Windows event channels consulted did not supply a correlatable
RZ616 event. These are incomplete historical observations, not proof that a
particular firmware reset or power-management transition caused the loss.
The virtual controller reset during startup is not itself a physical radio
reset observation.

The 25 December read-only laptop inventory found VirtualBox 7.2.4, the same
MediaTek 25.40.2.225 driver, USB `0489:e0d8` (revision 1.0, high speed), a
healthy Windows PnP node and a VirtualBox host status of Busy. This confirms
only the host snapshot; the prior control guest is powered off with USB off.
No device capture, controller operation or transport test was performed.
A separate disposable desktop guest reached Debian SSH on a loopback-only
port and was shut down normally, with the original saved guest retained. The
CSR was not transferred; no listener or physical HCI functionality has been
established by that boot check.

Oracle's [VirtualBox 7.2 USB guidance](https://docs.oracle.com/en/virtualization/virtualbox/7.2/user/working-with-vms.html)
describes exclusive guest ownership through the host proxy and recommends
xHCI for modern guests regardless of the USB device speed. The cumulative
[7.2.24 change log](https://download.virtualbox.org/virtualbox/7.2.24/UserManual.pdf#page=475)
(15 December 2026) does not identify a fix for this specific Windows-host
RZ616 problem. An [open upstream report for a different USB device](https://github.com/VirtualBox/virtualbox/issues/922)
describes lost guest re-enumeration after a device reset despite a captured
host state. It suggests a possible failure class to distinguish locally,
not confirmation of our cause or a reason to update the host blindly.
The [Debian firmware-mediatek package](https://packages.debian.org/trixie/firmware-mediatek)
was already installed in the previous control guest; check the actually
installed package and relevant kernel diagnostic before suggesting changes.

## One-shot, local metadata observer

The independently authored [Python observer](tools/rz616_capture_snapshot.py)
uses the standard library only. Use it **only on the owner-approved laptop and
its disposable Linux control guest**, after scope and privacy approval. It has
no socket, Bluetooth API, packet, credentials, device configuration or pairing
operation. It makes no guest or host file writes. The Windows side invokes the
existing Oracle VirtualBox executable at its normal default Windows install
path once with `list usbhost` (a query, which can start its normal management
service); no other command is dispatched. A non-default or unavailable install
must be investigated separately, not worked around with a downloaded binary.
Only a single matching USB VID/PID is eligible. The Linux side matches that
VID/PID in sysfs, checks local USB interface `btusb` driver links and matches
HCI device ancestry to that exact USB device. It reads a per-device runtime
status when available. It compares the USB generation before and after the
snapshot using the kernel's temporary local USB bus/device numbers; neither
number is emitted. A visible change causes an unavailable result. This check
does not make the snapshot atomic or demonstrate uninterrupted availability.

Run once on Windows in ordinary PowerShell and once in the isolated Linux
guest using ordinary Python 3 (no elevation required for the tool):

```powershell
python .\docs\research\experiments\tools\rz616_capture_snapshot.py host
```

```sh
python3 docs/research/experiments/tools/rz616_capture_snapshot.py guest
```

Copy only this reviewed repository source into the applicable isolated guest
by an already approved private route. Do not copy private host keys, captures,
credentials or saved-state files. No persistent observer service or polling is
installed. The host command has a five-second timeout; the parser and sysfs
entry/attribute reads have limits. The raw VirtualBox listing is processed
locally in memory and discarded; the tool emits only UTC snapshot bounds,
source, collection status and the fields below. Do not invoke it while unrelated
private devices are being deliberately investigated. It does not retain or emit device
names, Bluetooth addresses, serials, USB instance paths, UUIDs, packets or audio.
Even on a parse/command error, raw input, output and exception detail are not
printed. Keep only the redacted summary for the agreed retention period.

| Field | Observation, not an inference |
| --- | --- |
| `matching_usb_devices` | Number of matching VID/PID records in the complete observed metadata. `0` is distinct from unknown (`null`); more than one makes physical selection ambiguous. |
| `capture_state` | On a single Windows match, a recognized VirtualBox host category such as `busy`, `available`, `held`, `captured`, `unavailable` or `unsupported`. Unknown is `null`. Captured does **not** identify which VM owns it. |
| `btusb_interfaces` | Number of matching Linux interfaces currently bound to `btusb` when exactly one USB device is identified. A bound interface is not a usable controller. |
| `matching_hci_controllers` | Number of matching HCI entries whose Linux device ancestry resolves to the same USB device. Missing Bluetooth class can mean no HCI currently registered; an incomplete ancestry read is unknown. A matching entry does not prove a powered, BR/EDR-capable radio. |
| `runtime_status` | Recognized current Linux USB device runtime status if readable. `suspended` alone does not establish a fault. |

`status: observed` only means the query completed far enough to report a
snapshot; individual unknown fields remain unknown. Exit 0 is not a readiness
PASS, no channel has been opened and no association is observed by the tool.
An unavailable query exits 1 with null fields. A malformed command exits 2.
The timestamps are the local wall clock bounds, not a synchronized cross-host
trace. Check clock alignment and compare the observations separately.

## Bounded supervised repair decision card

1. Keep the desktop CSR listener and laptop test role separate. Select only
   the disposable pair, no AirPods or unrelated bonds. Confirm awake and
   sufficient battery or external power, quiet ordinary route, baseline
   device/driver/host version, and the previous guest's existing correct
   firmware and tools. Use a fresh, clean supported xHCI guest boot only
   during an approved window; preserve any saved/active original guest.
   No host driver upgrade, power or security change is implied. Confirm
   that both the intended VM and its exact USB target are unambiguous.
2. Before any separately approved ordinary manual USB handoff, observe the
   host and clean guest once. After handoff, independently verify the intended
   VM's attached-device metadata; do not infer ownership from host Captured.
   Compare the two observers at agreed brief offsets (for example 0, 10, 30 and
   60 seconds after capture, up to 120 seconds if settling). Keep only these
   bounded observations and redacted relevant event timing. Do not start a
   channel or pairing yet. Use a fresh identifier only after the actual
   expected device is re-identified locally; do not export that identifier.
3. Apply only the diagnosis supported by the observations below. When a
   first approved capture has conclusively settled, one separately supervised
   scoped detach/reattach of the same freshly identified radio can distinguish
   a lost re-enumeration. Stop on unknown ownership, busy unrelated link,
   ambiguous identity, failed restoration, new prompt or renewed instability.
   Never reattach blindly in a loop and never treat absence of a log entry as
   proof that an event did not occur.
4. Return the radio to Windows after this limited setup trial and confirm the
   previous normal route/settings and owner-visible operation. Scope cleanup
   to the disposable VM and approved test associations. If capture is stable,
   use the existing physical readiness and pairing cards to obtain actual
   BR/EDR inventory, physical independence, authenticated pairing, quiet
   baseline and peer-observed zero-payload channel evidence. These separate
   gates remain mandatory; the snapshot cannot close #20 or #21.

| Observed state | Permitted interpretation and next diagnostic |
| --- | --- |
| Host Busy/Available, guest zero after attempted capture | No guest USB observation. Review exact intended VM state and scoped host proxy events; host status alone is not a radio fault. |
| Host Captured, guest zero or unknown | Possible ownership/mapping or transport-enumeration gap. Confirm intended VM attachment and local guest USB evidence first; stop if inconclusive. |
| Guest USB present, no `btusb` binding or matching HCI | Narrow diagnosis to guest driver/firmware/initialization. Review only the selected device's kernel events from the relevant interval, redacted. A missing firmware file or reported initialization error would justify a separately approved guest-only correction. |
| Matching USB/HCI was present then disappears or generation changes | Compare host capture/VM attachment transitions and guest USB/firmware timing. A new USB generation can be consistent with a reset/re-enumeration; it is not a causal verdict. One supervised scoped reattachment can be considered after exact identity and prior operation are settled. |
| Per-device runtime suspend is repeatedly observed in temporal relation to failure | Investigate the existing guest-only per-device PM setting under scoped approval and record exact readback/reversal. A normal idle suspend or one timestamp is insufficient reason to disable global suspend. |
| Stable matching HCI across the bounded window | A candidate for the separate readiness inventory, not proof of BR/EDR, pairing, security, physical positive control or compatibility. |

If the available virtualization path remains unstable after a controlled
reproduction, a native Linux control or a third already available independent
physical BR/EDR radio remains the documented fallback. No new hardware
purchase, system-wide logging configuration, host security change or reboots
are authorized by this card.

## Verification scope

The [synthetic regression tests](tools/test_rz616_capture_snapshot.py) exercise
redaction, ambiguous/invalid host metadata, timeout-safe fixed command usage,
scoped HCI ancestry, partial sysfs, observed generation changes, unknown state
and fixed CLI output. They require no radio, VM service, networking or owner
account:

```sh
python3 -m unittest discover -s docs/research/experiments/tools -p test_rz616_capture_snapshot.py
```

Codex materially assisted the independently authored documentation, observer
and test fixtures. No upstream source code, raw private diagnostics, device-unique
identifiers or credentials were incorporated. No new transport result is
claimed. The observer
was tested using synthetic fixtures only, not the live hosts or guests.
