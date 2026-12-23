# EXP-007 — Controlled Classic L2CAP peer

Status: an unbonded Windows initiation probe and a virtual Linux control have been completed. The bonded Windows trial and the independent physical Linux control remain pending. [Dated result](exp-007-classic-peer-2026-12-04.md) · [Tracking issue](https://github.com/hugo2006alm/continuum/issues/3)

Test whether the stock Windows provider can initiate and complete a Classic L2CAP channel to a controlled Linux listener at PSM `0x1001`. The PSM is supplied directly. The listener registers no SDP record, advertises no accessory service, and exchanges no application data. This procedure uses only founder-approved, owner-controlled radios. KMDF development remains deferred. [EXP-007 transport gates](exp-007-aacp-transport.md)

For the remaining physical legs, see the [readiness and offline evidence review](exp-007-physical-readiness.md). It does not record a new experiment or authorize hardware work.

## Starting evidence and bind choice

The independent local probe selected `MSAFD L2CAP [Bluetooth]` on a stream socket. Both `SO_BTH_AUTHENTICATE` and `SO_BTH_ENCRYPT` returned `WSAENOPROTOOPT` (10042) at both `SOL_RFCOMM` and `SOL_L2CAP`. A separate wildcard local bind on a fresh socket returned `WSAENETDOWN` (10050). The RFCOMM controls accepted the options and bind. No remote connection was attempted. [Independent result in issue #3](https://github.com/hugo2006alm/continuum/issues/3#issuecomment-7409439657)

Begin with one direct connect and omit explicit bind. The SDK allows a PSM in `SOCKADDR_BTH.port`; Microsoft's public desktop socket documentation describes RFCOMM and automatic local addressing. Treat implicit bind on the L2CAP provider as a hypothesis. A request at the peer proves explicit bind was unnecessary to initiate it. A corroborated open proves explicit bind was unnecessary for this trial. An error alone cannot establish that an explicit bind would help. The earlier bind control already supplies the measured wildcard-bind failure for that configuration. Repeat that local control only if the Windows build, radio or provider changes. [Microsoft socket contract](https://learn.microsoft.com/en-us/windows/win32/bluetooth/bluetooth-and-socket) · [Microsoft address reference](https://learn.microsoft.com/en-us/windows/win32/api/ws2bth/ns-ws2bth-sockaddr_bth) · [SDK header at d31cac6](https://github.com/microsoft/win32metadata/blob/d31cac6680cadbaf39045301128048baccec92d2/generation/WinSDK/RecompiledIdlHeaders/um/ws2bth.h)

## Bench and approvals

The Windows laptop's RZ616 is present and was used for the earlier Classic investigation. Keep it as the Windows initiator. The desktop's CSR Bluetooth 4.0 USB adapter is owner-reported; its chip revision, firmware, Linux driver binding and BR/EDR access remain unverified. Read-only laptop inventory found WSL 2 Ubuntu stopped, Docker Desktop running, and VirtualBox 7.2.4 installed with an inaccessible VM registration. The desktop's software state and other spare hardware have yet to be confirmed.

| Linux peer candidate | Use and constraints |
|---|---|
| An existing native Linux machine with a spare Classic controller | First choice if available. Use a disposable bench identity and leave the Windows laptop running. |
| Desktop CSR passed through to an existing isolated Linux guest | Preserves the desktop session and allows a disposable guest. Requires operational USB passthrough already available, exclusive guest ownership of the CSR, and a working Linux HCI controller. Prefer a single manual attachment scoped to this adapter, with no persistent USB filters or host-disk mounts. |
| Desktop Linux Live USB with the CSR | Uses native Linux access to the adapter and avoids the USB proxy. Requires a desktop reboot, compatible already available boot media and a live session with usable tools. Keep internal disks unmounted and Secure Boot as configured. Use an ephemeral session or dedicated bench storage. |
| WSL 2 | Native controller access is unconfirmed. USB/IP attachment would require explicit USB ownership transfer, compatible kernel support and an existing approved setup. Docker or WSL reporting Linux does not establish access to a radio. |

[VirtualBox USB guidance](https://download.virtualbox.org/virtualbox/7.2.8/UserManual.pdf#page=81) · [Microsoft WSL USB guidance](https://learn.microsoft.com/en-us/windows/wsl/connect-usb)

1. Inventory the desktop's already available Linux guest or Live USB and any spare Linux-capable host or radio. Identify what each physical radio is already paired with by checking the known device lists locally. Do not read, copy or import link keys. Check whether each proposed radio pair already has a bond in any OS that uses those same physical addresses.
2. Obtain separate founder approval before installing software, starting another OS, changing USB ownership, using elevated access, pairing, or running a physical connection trial. After the approved boot or attachment, run the Linux inventory below. Select the topology only after both Linux test ends show usable BR/EDR controllers.
3. Use a second Linux controller as the independent client. Prefer an existing spare Linux host with its own radio. The same test program in client mode uses the independent Linux socket stack and sends no application data. If only the two known controllers are available, a laptop Live USB can serve as the control only after a separate boot approval and a written plan to retire the Linux control bond before the Windows test. Both OSes on that laptop would present the same RZ616 address to the CSR and can clash in the CSR's bond store. Use this fallback only for a fresh disposable radio pair, after verifying there is no existing bond to preserve. After the control, remove only the approved disposable bond at both control ends while Linux is still running, verify it is gone, then boot Windows and create a fresh bench bond. If the founder cannot establish that the pair is disposable, pause for a distinct spare controller. Do not migrate keys or change controller identities.

Linux inventory, after the relevant approval:

```sh
uname -sr
bluetoothctl --version
btmon --version
lsusb
rfkill list bluetooth
bluetoothctl list
sudo btmgmt --index 0 info
```

Replace `0` with the intended HCI index. Match the USB device to the HCI controller using its sysfs device path (`readlink -f /sys/class/bluetooth/hci0/device`). Record the USB VID/PID, driver, HCI version, kernel, BlueZ version and whether supported and current settings both include `br/edr`. Require `powered`, no rfkill block, and distinct addresses for the two active ends. A USB enumeration alone is insufficient. Report the Windows build, driver and adapter for the Windows leg. Redact Bluetooth addresses. [BlueZ management protocol](https://github.com/bluez/bluez/blob/master/doc/mgmt-protocol.rst)

## Build without a radio trial

Linux requires a C compiler, BlueZ headers and `libbluetooth` (for example `libbluetooth-dev` on Debian or Ubuntu), `btmon`, `bluetoothctl`, `btmgmt`, and GNU `timeout`. From the repository root, build into a fresh private scratch directory:

```sh
src="$PWD/docs/research/experiments/tools/exp-007-classic-peer.c"
out=$(mktemp -d)
cd "$out"
cc -std=c17 -Wall -Wextra -Werror "$src" -lbluetooth -o classic-peer
./classic-peer
```

Expect usage and exit 2 with no arguments. Windows requires the existing x64 MSVC tools and Windows SDK. From the repository root in an x64 Developer Command Prompt:

```bat
set "SRC=%CD%\docs\research\experiments\tools\exp-007-classic-connect.c"
set "OUT=%TEMP%\exp007-classic-%RANDOM%-%RANDOM%"
mkdir "%OUT%" && cd /d "%OUT%"
cl /std:c17 /W4 /WX /analyze "%SRC%" ws2_32.lib
.\exp-007-classic-connect.exe
```

Expect usage and exit 2. Run the Windows trial at normal user privilege. Preparation checks passed with GCC 12.2 and BlueZ 5.66 headers and library in a container without Bluetooth access, and with x64 MSVC and Windows SDK 10.0.26100.0 on the laptop. Both binaries rejected missing arguments and an all-zero address before creating a socket. [Linux peer and control source](tools/exp-007-classic-peer.c) · [Windows diagnostic source](tools/exp-007-classic-connect.c)

## Approved pairing and trial order

Keep the bench awake and quiet. Keep AirPods and unrelated devices out of the bench traffic. For each leg, confirm both radio addresses locally before pairing. Use normal interactive pairing and verify matching passkeys or an authenticated passkey-entry association. On the bench Linux host, `bluetoothctl` can register an interactive agent with `agent DisplayYesNo` and `default-agent`. Enable pairability and discoverability only during the approved pairing window if the UI requires them. Use the other Linux host's pairing UI for the control or Windows Settings **Add device** for the test. Stop if offered Just Works, if the identity differs, or if a pre-existing non-bench bond would be affected. After pairing, turn discoverability and pairability off and wait for pairing/profile traffic and the Classic ACL to end. Confirm the bond locally without copying key material. The measured trials start with a quiet, bonded, disconnected baseline and abort on a new pairing prompt. Pairing is setup, and acceptance requires separate negotiated security evidence.

Before each trial, agree who can view the monitor and when private data is discarded. Verify the disconnected baseline locally with `sudo btmgmt --index 0 con` on the selected index. Start the monitor on that controller before starting the listener, using a local private terminal with session logging disabled:

```sh
sudo env TZ=UTC btmon -i hci0 -T
```

Use the actual HCI index. Avoid creating a raw capture; even a post-pairing trace can show link key material, identifiers and unrelated traffic. Stop the monitor after channel teardown and the agreed idle observation window (up to 10 seconds after the client exits). Keep only manually redacted event summaries and clear private scrollback after review. If the controller is busy or the ACL was already established when observation started, stop and re-establish the baseline before attribution. [BlueZ btmon](https://github.com/bluez/bluez/blob/master/doc/btmon.rst)

1. **Linux control.** Set `LISTENER_ADDR` and `CLIENT_ADDR` locally to the listener and control radio addresses. On the listener, run the first command and wait for `listener_ready`. On the second Linux host, use the same addresses in the second command. `timeout` caps the listener and client and signals a bounded cancellation. Expect one accepted channel and correlate the control with the monitor before proceeding.

   ```sh
   timeout --kill-after=2s 45s ./classic-peer listen "$LISTENER_ADDR" "$CLIENT_ADDR"
   timeout --kill-after=2s 15s ./classic-peer connect "$CLIENT_ADDR" "$LISTENER_ADDR"
   ```

2. **Windows test.** Repeat the baseline and start a fresh listener with `CLIENT_ADDR` set to the approved Windows radio. Have the founder cross-check the Windows command's sole address against the CSR or selected Linux radio before invoking it. With `listener_ready` visible, run one connect:

   ```powershell
   .\exp-007-classic-connect.exe $ListenerAddress
   ```

   The Windows diagnostic logs the live socket's provider, initiates a nonblocking connect, and records the immediate error or `FD_CONNECT` completion error. A local 15-second deadline closes a pending socket. Ctrl+C cancels the wait or the two-second post-success hold. If the program hangs in a provider call, stop that specific diagnostic process at 25 seconds and record forced termination. Exit 3 means operator cancellation; exit 4 means a local deadline, distinct from provider error `WSAETIMEDOUT`. Observe peer teardown independently, as socket close and process exit do not establish it.
3. **Cleanup.** Stop the listener and monitor, restore the approved bench settings and return the CSR to the desktop host if it was transferred. Retire only the disposable pairings whose removal the founder approved. Record whether the channel closed and whether the ACL persisted past the observation window. An ACL can outlive a channel. Repeat the Linux control if Windows fails and the bench or listener may have changed.

The listener requires `BT_SECURITY_HIGH` before listening, binds only the selected Classic controller and checks the expected address after accept. That comparison filters application admission after kernel negotiation. Keep other devices out of the test window; the address check does not prefilter HCI traffic. Both Linux ends query connected `BT_SECURITY` and `L2CAP_CONNINFO`. The accepted socket must report at least level 3 and a nonzero encryption key size. Corroborate those readings on the same Classic ACL. [BlueZ L2CAP security levels](https://manpages.debian.org/testing/libbluetooth-dev/l2cap.7.en.html) · [Linux v6.12 connected socket semantics](https://github.com/torvalds/linux/blob/v6.12/net/bluetooth/l2cap_sock.c)

## Evidence and interpretation

Record per leg the approved topology, software and controller versions, UTC start and relative event times, and the following observations. Use labels such as `WIN`, `PEER`, `CONTROL`, `ACL1` and consistent CID aliases.

- Windows provider name, catalog ID, family, socket type and protocol from `SO_PROTOCOL_INFOW`. Record initial `connect` status, any `FD_CONNECT` status, numeric errors, elapsed times, deadline or cancellation, and close status.
- Linux listener status, matching accept, negotiated security level, key size in bytes and ACL handle alias. Record the successful BR/EDR ACL establishment and encryption enabled via Encryption Change for that handle. Record Authentication Complete and status when visible, or mark the event unavailable and distinguish the kernel-reported authenticated level from a directly observed authentication exchange.
- Match the inbound L2CAP Connection Request for PSM `0x1001` and all corresponding responses including pending states, results, direction, signaling identifier and CID aliases. Match configuration completion and channel acceptance. Look for L2CAP Disconnection Request/Response or termination of the same ACL, and record missing teardown explicitly.
- Both diagnostic sources contain no application send call. Check the observed dynamic CIDs in both directions for zero application payload, separately from signaling and any unrelated profiles. Record gaps as unverified. Treat channel readability or local close alone as insufficient evidence.

| Observation after a passing control | Interpretation |
|---|---|
| Immediate Windows error, no matching ACL or L2CAP traffic | No evidence that this attempt reached the listener. Investigate client/provider, paging and observation coverage. |
| Matching ACL or authentication activity, no L2CAP request | Link/security path progressed. PSM reachability remains unverified. |
| Matching L2CAP request and refusal or security failure | Windows reached the remote PSM signaling path. Attribute the rejection only as far as the peer result and security evidence allow. |
| Windows success, peer acceptance, same-link authenticated/encrypted evidence, configuration and observed teardown with zero payload | Stock Windows reached this secured peer using implicit local binding. |
| Windows success with incomplete peer evidence, mismatched channels or a failed control | Inconclusive. Record the missing observations before any retry. |

Peer enforcement is the experimental control. Any success applies to this peer and configuration. It supplies no evidence that Windows can require equivalent security against arbitrary accessories using the rejected client options. AirPods service admission, AACP exchange and custom driver necessity remain open.

After an approved physical trial, prepare a dated redacted report and focused PR against `main`, linked to issue #3. Include material AI assistance, provenance, check results, exact bench configuration, raw-evidence exclusions and the founder's personal DCO certification. Update issue #3 with the verified result and PR link. Keep the independent local probe in its own PR.
