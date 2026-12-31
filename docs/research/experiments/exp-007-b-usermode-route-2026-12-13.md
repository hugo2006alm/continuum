# EXP-007 B, candidate route D4: host WinUSB and user-mode stack, one Linux VM peer (2026-12-13)

**Status: candidate architecture, offline review only. Nothing in this document is implemented, tested or validated.** No radio was opened, no driver was assigned and no Bluetooth channel was created for this review. The AAP channel has **not** been opened by any route. Gate B stays blocked. Gate C needs separate approval. **Update:** the [first physical probe](exp-007-b-d4-probe-2026-12-13.md) assigned WinUSB successfully, restored cleanly, and got no HCI reply from the radio (unresolved). The KMDF decision stays deferred. [Tracking issue](https://github.com/hugo2006alm/continuum/issues/3) · [PR 11](https://github.com/hugo2006alm/continuum/pull/11)

This record adds a route. It does not delete earlier ones. Prior records remain valid history: [offline B preparation](exp-007-b-offline-2026-12-04.md), [transport plan](exp-007-aacp-transport.md) and the [Phase 1A driver comparison](../phase-1a/windows.md) (D1 to D3).

## Evidence classes used here

| Class | Meaning |
| --- | --- |
| Local, read-only | Observed on this laptop on 2026-12-13 with PnP queries only. |
| Upstream documentation | Stated by a project's own README, docs or licence file, fetched 2026-12-13. Not independently reproduced. |
| Inference | Reasoned from the above. Needs a test before it counts. |

## What the BlueCaster material establishes

| Claim | Class | Source |
| --- | --- | --- |
| BlueCaster assigns the inbox, Microsoft-signed WinUSB driver (`winusb.inf`, model "WinUsb Device") to a Bluetooth adapter through SetupAPI and runs a BTstack-based stack in user mode. No custom kernel driver. | Upstream documentation | [README](https://github.com/SeiyaFunaokaJP/BlueCaster), [architecture](https://seiyafunaokajp.github.io/BlueCaster/architecture) |
| While WinUSB is assigned, Windows Bluetooth cannot use that adapter. On a built-in adapter the PC has no Windows Bluetooth until the original driver is restored. | Upstream documentation | README warning |
| Restore removes the device and re-enumerates it so Windows ranks drivers again. The previous driver is recorded and checked after restore. | Upstream documentation | architecture, "Driver Assignment" |
| Verified built-in MediaTek adapters are MT7925 (`0E8D:7925`) and MT7921 (`13D3:3606`). MT7925 firmware comes from MediaTek's Windows driver. **MT7922 is not listed.** | Upstream documentation | [verified hardware](https://seiyafunaokajp.github.io/BlueCaster/hardware) |
| Chips without a loader need a loader written through a probe, a recording of the vendor driver's USB traffic and a test against an emulator. | Upstream documentation | [adding chip support](https://seiyafunaokajp.github.io/BlueCaster/chip-support) |
| BlueCaster can import Windows' stored link keys for an adapter via an elevated helper. | Upstream documentation | architecture, "Pairings" |
| BlueCaster source is Apache-2.0 or MIT. Its distributed programs include BTstack, which is licensed for personal, non-commercial use only. | Upstream documentation | README, BTstack `LICENSE` |

BlueCaster is an audio transmitter. It documents A2DP, AVRCP, SDP, RFCOMM and LE audio. It documents no arbitrary Classic L2CAP PSM client. It proves the transport technique (WinUSB plus user-mode host). It does not prove that an AAP channel opens. [Prior stock-Winsock result](exp-007-b-offline-2026-12-04.md) (L2CAP socket created, `bind` and security options rejected) is not retested by this route. This route bypasses that API.

## Local facts for this laptop (read-only, 2026-12-13)

| Item | Result |
| --- | --- |
| Internal radio enumeration | USB composite device `VID_0489&PID_E0D8` (parent service `usbccgp`) with a Bluetooth child interface `MI_00`. Both report present and OK. |
| Child driver | MediaTek Inc. package, version 25.40.2.225, service `BTHUSB`. |
| Chip family | MediaTek RZ616, expected to be MT7922. The family mapping from `E0D8` is **inference**, not read from the chip. |
| Wi-Fi | Separate from this USB device (verified in the earlier thread). |
| Secure Boot, HVCI | Not read in this pass (needs elevation). The plan never changes either. |
| Windows build | 26300.10248 per the earlier bench record. |

Conclusion: the internal adapter **is a USB device and is a WinUSB candidate**. Feasibility of the child assignment on a composite parent, and of firmware bring-up, is unproven.

## Feasibility review

### 1. Can the internal adapter go to WinUSB?

Plausible, unproven. The Bluetooth function is a child interface of a composite device. WinUSB assignment targets the `MI_00` child through the same SetupAPI route BlueCaster documents. BlueCaster has done this for MT7921 and MT7925. It has not been shown for this PID. Any other interface of the composite device (typically a voice/ISO interface) stays under the parent's control, and its handling must be observed rather than assumed.

### 2. Firmware and chip support

This is the **decisive risk**. A MediaTek radio normally receives its patch from the vendor Windows driver at start. Three unknowns follow:

1. Whether a running chip keeps its patch after the Windows driver detaches, or reboots to ROM on re-enumeration.
2. Whether a user-mode stack must download the patch itself (the vendor sequence is not public in the BlueCaster documentation for MT7922).
3. Where the patch file comes from. The vendor package already on this machine is the only licit local source. **Do not copy MediaTek firmware into the repository, an issue or a PR.** Read it from the local driver store at test time only.

BlueCaster's chip-support guide gives a safe first step: a read-only chip probe (Read Local Version, features and commands, no Reset, no vendor command). That is the right gate, but it needs the WinUSB assignment, so it needs founder approval. Without a successful bring-up this route is **no-go for the internal adapter**, and the second-radio question reopens for a *firmware* reason, not a radio-class reason.

### 3. Which stack?

| Stack | Licence | Classic L2CAP with arbitrary PSM and security | Fit |
| --- | --- | --- | --- |
| BTstack | BlueKitchen custom, non-commercial clause | Yes by design (`l2cap_create_channel`, GAP security level) | **Cannot enter this GPL-3.0 repository.** See licensing. |
| Bumble | Apache-2.0 | README states BR/EDR, L2CAP, SDP, RFCOMM, HFP, A2DP, HCI over USB. Docs state Windows USB use needs WinUSB. The exact Classic client L2CAP and authenticate/encrypt calls are **to be confirmed in a spike**. Documented vendor drivers: Realtek and Intel only. | **Recommended for the prototype.** Alpha status; a MediaTek loader would be our own work. |
| BlueZ | GPL-2.0 | Yes, on Linux | VM peer only. Not a Windows host option. |

Recommendation: **Bumble**. It is the only candidate that is licence-clean for both this repository and any later commercial use, and it runs on the Linux VM too, which gives one HCI/L2CAP trace vocabulary on both sides. The prototype must not depend on BTstack source or binaries. BlueCaster's own Apache/MIT code (for example a MediaTek loader, if one exists for MT7921/MT7925) may be studied for the loader sequence, subject to a licence check of the exact files. **Not verified**: whether a loader exists in that tree for MT7922-class chips.

### 4. Keys and pairing

- **Lab control against the Linux VM.** There is no existing bond between the internal adapter and the dongle. A **fresh pairing is required regardless**. Use temporary SSP with explicit numeric-comparison confirmation where both ends support it. Key material lives in memory or in a DPAPI-protected scratch file outside the repository. Delete it, and remove the bond on the VM, at the end. Never print a link key.
- **Real accessory (later, separate approval).** Windows stores keys under the Bluetooth service registry hive. Reading them needs elevation. Policy: copy once into process memory, never log, never write back to Windows' store. If the peer forces a key change, stop. Windows' copy would then be stale, and the accessory's side cannot be rolled back by us. Keep this out of Gate B-lab. The accessory also expects the same local BD_ADDR the bond was made with, so the user-mode stack must present the adapter's own address and not a substituted one.
- The accessory's SSP key type is likely an unauthenticated combination key (Just Works). The success criteria below therefore do not claim man-in-the-middle protection.

## Revised architecture

```text
Windows host (Windows Bluetooth service unaffected, but has NO radio during the trial)
+------------------------------------------------------------+
| Gate B test client (user mode, unelevated)                 |
|   Bumble host + MediaTek loader (our code)                 |
|   libusb  ->  WinUSB (inbox, Microsoft-signed)             |
|        |                                                   |
|   internal MT7922-class radio (USB child MI_00)            |
+--------|---------------------------------------------------+
         |  BR/EDR over the air (same room)
+--------|---------------------------------------------------+
| VirtualBox: one Linux VM (no network)                      |
|   USB-passed external dongle (already BR/EDR-validated)    |
|   BlueZ listener at PSM 0x1001, security HIGH-or-MEDIUM    |
|   btmon capture (redacted before export)                   |
+------------------------------------------------------------+
```

| Side | Role |
| --- | --- |
| Windows host | Initiator. Runs the user-mode host, pairs, requests authentication and encryption, opens one L2CAP channel to PSM `0x1001`, waits briefly, closes. Sends no payload. |
| Linux VM | Controlled peer. Listens on PSM `0x1001` with security required. Logs link events and the accept. It **simulates only the security and channel contract**. It is not a model of AirPods behaviour. |

Honest limits:

- The VM listener proves **our stack can open a secured L2CAP channel on an arbitrary PSM**. It proves nothing about AirPods acceptance, ownership, Automatic Switching or AACP.
- A single VM and the dongle suffice for the *control*, because the host's own radio is the second radio. The earlier second VM existed only to host a second radio. This route removes that need. **No second VM is required. No second dongle is required for the lab control.**

### Success criteria (lab control, all required)

1. Initiator HCI trace shows Authentication Complete with status 0 and Encryption Change with status 0 and encryption enabled **before** the L2CAP Connection Request is sent.
2. Link key type is recorded as a category only (unauthenticated or authenticated; P-192 or P-256). Encryption key size and AES-CCM versus E0 are recorded. Secure Connections is expected if both controllers support it.
3. L2CAP Connection Response result is 0 (success). Configuration completes. Negotiated MTUs recorded.
4. VM `btmon` independently shows the same sequence: authenticated, encrypted, accepted, then Disconnection.
5. **Zero application payload.** No L2CAP information frame on the dynamic channel in either direction. Only signalling.
6. One clean disconnect. Windows Bluetooth restored by the rollback procedure and verified.

### Failure or no-go

- Any channel opened before encryption is enabled.
- Link key or MAC appears in any log.
- The adapter cannot be restored by the standard procedure.
- Loader or bring-up failure (no-go for the internal radio, not for the concept).
- Success without both captures agreeing.

### Artefacts to keep

Per trial: relative timestamps, event names, status codes, security categories, MTUs, PSM, chip and firmware **version numbers only**, tool versions and hashes. Redact addresses, link keys, names and serials before saving. Store raw HCI captures privately and never in the repository.

## Security and rollback

**While the adapter is in WinUSB**: Windows has no Bluetooth radio. Any Bluetooth keyboard, mouse, headset or AirPods stops. Require **wired input** and a quiet audio route first. Existing Windows bonds stay in the registry and are not edited by this plan.

**Do not** disable Secure Boot, Memory Integrity or driver signature enforcement. WinUSB is inbox and Microsoft-signed, which is why this route can run without test mode. **Do not** install Zadig, libwdi or any self-signed certificate. **Do not** use a macOS VM.

**Record before the trial (offline, read-only):** hardware IDs, the MediaTek child package (provider, version, published INF name), the `BTHUSB` service binding, the Windows restore-point state and the current device list.

**Restore, in order of escalation:**

1. Use the project's helper to remove the WinUSB child device and re-enumerate it, then verify that the MediaTek package, version and `BTHUSB` service match the recording. This mirrors BlueCaster's documented restore.
2. Device Manager: uninstall the device without deleting the driver package, then scan for hardware changes.
3. Windows `pnputil /remove-device` of the child instance and `/scan-devices`, then reboot.
4. Reboot, then Windows Update or the vendor package reinstall.
5. System Restore point or recovery image created before the trial.

**Failure modes**: stack crash (process exit releases the handle, the chip may need a USB re-enumerate or power cycle to leave a half-loaded state); adapter stuck in WinUSB (steps 1 to 3); Windows loses Bluetooth (same). A leftover WinUSB binding after the trial is a failed trial.

**Bonding risk.** The lab control creates a bond only with the VM's dongle and deletes it afterward. Existing AirPods bonds are not touched. The only path that endangers them is the later real-accessory step (key import, key rotation), which needs its own risk record and approval.

## Licensing and product

| Question | Finding |
| --- | --- |
| Can BTstack be used in a GPL-3.0 project? | **No, not as a distributed component.** BTstack's licence adds a clause that restricts use to personal, non-commercial purposes. That is a further restriction that GPL-3.0 does not allow to be placed on a combined work. Keep it out of the repository, binaries and releases. This is an engineering reading, not legal advice. |
| BTstack in a commercial Continuum? | Only under a separate BlueKitchen commercial licence (the licence file directs enquiries to the vendor; no price was verified). |
| Could BTstack serve a personal proof of concept? | Possibly for private, undistributed, non-commercial use. This project is intended to become a product and a GPL repository. Do not rely on that. Bumble removes the question. |
| Bumble (Apache-2.0)? | Compatible with GPL-3.0 and with commercial use, with notice preservation. Alpha quality, Python runtime. A later port is an architectural cost, not a licence risk. |
| BlueCaster binaries? | Contain BTstack. Treat as personal-use reference software. Do not ship or embed them. Its Apache/MIT source is reusable subject to per-file review. |

**Three separate questions, three separate answers:**

| Scope | Verdict |
| --- | --- |
| (a) Gate B proof of concept | Host WinUSB and Bumble plus one Linux VM may be enough, conditional on MediaTek bring-up. |
| (b) Distributable Continuum architecture | A shipped user-mode stack on a whole adapter is a different product with a heavy coexistence cost. The viable distribution routes remain a Microsoft-signed profile driver (D2, KMDF deferred), adapter virtualization with USB/IP (D3), or a dedicated radio for Continuum. This record does not choose among them. |
| (c) Coexistence with native Windows Bluetooth, audio, calls and peripherals | **Not solved by this route.** Taking the whole adapter removes Windows Bluetooth. That is acceptable for a lab trial and unacceptable for a product. **The result of (a) must not be read as proof that a second radio is unnecessary for the product.** |

## Decision record (status ledger)

| Item | State |
| --- | --- |
| D2 per-service KMDF profile driver | Remains the previous candidate. **Deferred, unchanged.** |
| Two Linux VMs, two radios, RZ616 passthrough to VirtualBox | **Superseded** for the lab control by this route, because VirtualBox never delivered the RZ616 (see prior thread results in the bench log). Kept as history. |
| Second dongle purchase | **Not justified by evidence** for the lab control. Reopens only if the MediaTek bring-up fails. |
| This route (D4) | **Planned.** Not implemented, not tested, not validated. |

| Capability | Planned | Implemented | Tested | Validated |
| --- | --- | --- | --- | --- |
| Local USB enumeration of internal radio | | | Read-only, 2026-12-13 | |
| WinUSB child assignment of this PID | Yes | No | No | No |
| MediaTek bring-up in user mode | Yes | No | No | No |
| Bumble Classic secured L2CAP client | Yes | No | No | No |
| Linux listener at PSM `0x1001` | Yes | Earlier VM listener existed (deleted) | Windows stock path only | No |
| Secured open from user-mode host | Yes | No | No | No |
| Restore of vendor driver | Yes | No | No | No |
| AAP channel to a real accessory | Not planned in B-lab | No | No | **No** |

## Recommendation

**Proceed with conditions, offline first.** The idea is sound and avoids both the kernel-signing blocker and a second radio, but the decisive unknown (MediaTek bring-up) is untested. Do not buy hardware until the first physical gate answers it.

**Minimum hardware and software for the lab control**

- This laptop (internal radio) and the existing external dongle, passed to one VirtualBox Linux VM.
- Wired keyboard and mouse. A restore point or recovery image.
- Bumble in a Python virtual environment, `libusb` via its own package, and no new kernel driver.
- BlueZ and `btmon` inside the VM. A throwaway VM with no network.
- The local MediaTek driver package (read from the driver store at test time only).

**Offline preparation, no founder approval needed beyond existing authority**

1. Record the restore baseline listed above.
2. Draft the HCI trace redaction script and a trace-schema test with synthetic captures.
3. Run Bumble's Classic L2CAP and security paths against its virtual controllers to confirm the exact client API and the order of authentication, encryption and channel open. If virtual controllers cannot exercise Classic, record that and keep the criterion for the physical test.
4. Specify the VM listener with an explicit security level, an accept log and no payload handler.
5. Review chip loader prior art (MT7921 and MT7925 in BlueCaster) for the legitimate local firmware source and licence. Produce a no-firmware-in-repo checklist.
6. Write the rollback runbook and a dry-run of the PnP queries it uses.

**Founder approval checklist (physical trial)**

- [ ] Names the target laptop, internal radio, dongle, VM image and tool hashes.
- [ ] Confirms wired input and a recovery image exist.
- [ ] Approves the temporary WinUSB assignment and the restore procedure.
- [ ] Approves the read-only chip probe as its own first step, with go/no-go.
- [ ] Confirms no Secure Boot, Memory Integrity or signing change.
- [ ] Confirms the stack is Bumble, not BTstack, and no BlueKitchen or MediaTek binaries enter the repository.
- [ ] Confirms fresh pairing with the VM only. No accessory, no key import.
- [ ] Confirms zero application payload and no Gate C.
- [ ] Sets the maximum duration, stop conditions and who is present.

**Is a second dongle or second VM needed?** Not for this lab control. The earlier dual-VM plan existed only because the internal radio could not be passed to VirtualBox. Running the host stack on the internal radio over WinUSB removes that constraint. The only technical thing that could reimpose a second radio is a failed MediaTek loader, and that must be shown by the probe, not assumed.
