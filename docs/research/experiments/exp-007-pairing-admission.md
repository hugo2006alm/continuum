# EXP-007 — Pairing admission and stop card

**Research only, 2026-12-24.** Supplement to the
[physical readiness card](exp-007-physical-readiness.md) for
[#20](https://github.com/hugo2006alm/continuum/issues/20) and
[#21](https://github.com/hugo2006alm/continuum/issues/21). Reviewed against
signed main `f571ca0150ca02032d5132c7710004126545d743`. No pairing, radio
access, reboot, elevated diagnostic, driver operation, or hardware
measurement was performed. The [dated unbonded result](exp-007-classic-peer-2026-12-04.md)
is not changed. The actual command sequence and zero-payload channel
evidence remain in [the Classic control procedure](exp-007-classic-peer.md);
this card adds an admission rule for the previously unsuccessful pairing
setup, not another transport attempt.

## Newly relevant version hazard

The previously observed Debian environment used BlueZ 5.82. The
[Debian trixie 5.82-1.1 tool manual](https://manpages.debian.org/trixie/bluez/bluetoothctl.1.en.html#pair)
states that its `pair` convenience action includes trust and connection,
and can remove an existing pairing before attempting a replacement. The
[current upstream documentation](https://github.com/bluez/bluez/blob/master/doc/bluetoothctl.rst#pair)
instead describes reconnecting an already paired device without replacing
its bond. These descriptions differ; do not assume the newer behavior
is available on the installed bench. Confirm the actually installed
version and its corresponding local manual beforehand. Do not execute
`pair`, `connect`, `trust`, `remove`, or a service/identity modification
just to discover what they do.

The [BlueZ Device API](https://github.com/bluez/bluez/blob/master/doc/org.bluez.Device.rst)
also distinguishes a paired association from retained bonding information,
connection, and trust. Treat these as separate state observations. A
trusted or connected device is not necessarily a currently verified
authenticated/encrypted Classic application channel.

**Proposal:** use only a separately approved fresh disposable radio pair
for a setup trial. If either operating system, including the other OS on
the same physical RZ616, already has a bond that might be affected, HOLD
rather than retrying a pairing action. Do not migrate keys, remove a
normal user's pairing, or infer consent from an existing relationship.
Observe only necessary pairing-state properties locally; never retain raw
device lists, addresses, passkeys, key material or authentication packets.

## One supervised setup decision

The known CSR/Linux listener and RZ616 Windows initiator were previously
available, but their current availability and distinct Linux-control
client are not established. Prefer an already available spare physical
Linux controller, otherwise a separately consented disposable Linux
session with exact restoration of the test-only pairing before booting
the same radio into Windows. Do not wake, boot, attach or repurpose the
desktop, laptop or home server without the specific approved window.
Neither a virtual control nor a discovered host can substitute for the
second physical controller.

| Stage | Required observable outcome | If not obtained |
|---|---|---|
| Before either pairing | Owner identified both disposable physical endpoints, consented to setup/cleanup, approved scope/boot/USB handoff if needed; recorded OS, controller, driver and BlueZ release; both ends can preserve normal settings and all non-bench bonds. | Unavailable or unsafe bench; no transport conclusion. |
| Linux positive control | Under the existing authorized procedure, verified normal authenticated association and retention on both test endpoints, then quiet disconnected baseline; full peer-observed secured zero-payload channel, close and listener liveness. | Stop. Do not proceed to Windows comparison on an uncalibrated or changed listener. |
| Windows normal setup | Prefer the ordinary Windows Bluetooth Settings pairing flow, with the owner supervising the matching authentication ceremony. Identify only the selected disposable listener, verify retained pairing state at both ends, close the setup window, and establish an independently confirmed quiet baseline. | Record that setup could not be completed. Do not turn a generic pairing failure or incomplete association into the stock provider's L2CAP result. |
| Optional Windows pairing diagnostic | Only after separate consent if normal Settings cannot distinguish the failure. The supported Windows basic pairing API below can record a result without inventing a driver, changing identity, or removing a bond. This would be a separate bounded setup attempt, not a production feature. | Stop on missing consent, unverified device, unavailable capability, unclear result or new prompt. Do not downgrade protection, silently route, or repeat uncertain operations. |
| Actual Windows trial | Only after measured physical Linux control and a verified normal Windows bond for that same peer/listener generation. Use the already reviewed non-elevated stock diagnostic exactly once initially, with matching peer observation, zero data and verified teardown/restoration. | Apply the existing interpretation table and repeat physical positive control only if liveness/configuration is uncertain. |

For a future approved Windows pairing diagnostic, Microsoft documents that
[ordinary basic pairing](https://learn.microsoft.com/en-us/windows/apps/develop/devices-sensors/pair-devices)
lets Windows manage necessary user interaction. A selected association
endpoint exposes `CanPair` and `IsPaired` in
[DeviceInformation.Pairing](https://learn.microsoft.com/en-us/uwp/api/windows.devices.enumeration.deviceinformationpairing).
Inspect the selected endpoint, not all discovered devices, and prefer
ordinary Settings. If the separately approved diagnostic is needed, the
documented [PairAsync protection overload](https://learn.microsoft.com/en-us/uwp/api/windows.devices.enumeration.deviceinformationpairing.pairasync)
can request `EncryptionAndAuthentication` (see
[protection levels](https://learn.microsoft.com/en-us/uwp/api/windows.devices.enumeration.devicepairingprotectionlevel)).
Require the system-owned user ceremony; do not register an inbound
pairing handler, auto-accept a request or weaken security. If the call
cannot be made as a normal user or never reaches a known settled outcome,
stop. A later successful result and
[ProtectionLevel](https://learn.microsoft.com/en-us/uwp/api/windows.devices.enumeration.deviceinformationpairing.protectionlevel)
would describe pairing, not prove the protection on a future channel.

Interpret the documented
[DevicePairingResultStatus](https://learn.microsoft.com/en-us/uwp/api/windows.devices.enumeration.devicepairingresultstatus?view=winrt-26100)
separately from socket errors:

| Observed status | Meaning for this comparison |
|---|---|
| `Paired` | Positive pairing observation only. Confirm authentication, peer retention and the matching quiet baseline before the channel trial. |
| `AlreadyPaired`, `RemoteDeviceHasAssociation` | Existing association, not a new successful ceremony. Check the original consented disposable-bond record; if uncertain, HOLD. No unconditional removal. |
| `NotReadyToPair`, `NotPaired`, `TooManyConnections`, `OperationAlreadyInProgress` | Setup not eligible or not settled. No PSM reachability inference, no concurrent retry. |
| `AuthenticationTimeout`, `AuthenticationNotAllowed`, `AuthenticationFailure`, `InvalidCeremonyData`, `ProtectionLevelCouldNotBeMet` | Authentication/setup failure or insufficient protection, not verified L2CAP service failure. Never retry by changing IO capability or lowering protection. |
| `NoSupportedProfiles` | Normal Windows pairing did not find a supported profile for this selection. The intentionally profile-free listener is an experimental control; do not silently add an unrelated service, spoof an accessory or declare D1 disproven. A revised standard comparison would need its own reviewed control and approval. |
| `ConnectionRejected`, `HardwareFailure`, `AccessDenied`, `PairingCanceled`, `RejectedByHandler`, `RequiredHandlerNotRegistered`, `Failed`, unknown or missing | Record the actual result if reviewed; HOLD. Do not infer the result from a Settings toast or local deadline, elevate privileges, install a driver, or use another identifier. |

An operator may agree to one short setup attempt and a cleanup window
in advance; a local stop/deadline is not the Windows
`AuthenticationTimeout` status. If the outcome is uncertain, restore
only the authorized test setup and do not start a new attempt until the
previous one is settled.

For each naturally observed setup result, retain only the approved
aliases, exact versions, relative time and separate reviewed yes/no/
unknown values: fresh disposable association, owner consent and
authentication witnessed, local and peer pairing retention, expected
protection level if exposed, setup settled, quiet baseline, and native
route/settings recovery. No raw pairing captures or account data; no
device or audio recording is needed for this comparison. The
[offline evidence checker](tools/classic_evidence.py) still requires
actual independently observed channel evidence; a successful setup card
cannot pass it. #22 ADR, #23 draft-driver reconciliation, #24 physical
AirPods open/close and #25 separately reviewed benign transaction remain
behind their existing independent approvals.

Codex materially assisted this independent public-source research. No
upstream application code, private evidence or hardware results were
incorporated.
