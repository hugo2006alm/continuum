# EXP-007 — Controlled Classic L2CAP initiation probe

**Result, 2026-12-04.** An unbonded, direct Winsock `connect` to an owner-controlled Linux Classic listener at PSM `0x1001` returned `WSAENETDOWN` (10050) immediately without explicit local binding. The filtered peer observation recorded no matching link or channel activity. The result establishes the failure of this initiation attempt. A separate virtual Linux control reached the same listener implementation and negotiated authenticated encryption. The physical Linux control and the bonded Windows trial remain pending. [Procedure](exp-007-classic-peer.md) · [Tracking issue](https://github.com/hugo2006alm/continuum/issues/3)

## Bench and controls

| Role | Observed configuration |
|---|---|
| Windows client | Windows 11 Home 25H2 x64 build `26200.9974`. RZ616 (`0489:e0d8`), MediaTek driver `25.40.2.225`. Windows owned the radio for the physical probe. |
| Physical Linux peer | Debian 13.8 amd64, kernel `6.12.118+deb13-amd64`, BlueZ package `5.82-1.1`, VirtualBox `7.2.6`. The desktop CSR8510 A10 (`0a12:0001`, USB revision `0x8891`) was passed through as the sole physical controller, using OHCI without a persistent USB filter. Linux identified it as `hci0` with `btusb`. BR/EDR, SSP and powered were active. |
| Linux control environment | Debian 13.8 amd64, kernel `6.12.118+deb13-amd64`, BlueZ `5.82-1.1`, VirtualBox `7.2.4`, 1 GiB RAM and one VM vCPU. Debian's `bluez-test-tools` `5.82-1.1` package was downloaded and extracted into guest scratch space for `btvirt`. |

During bench preparation, Linux reported the RZ616 firmware file missing. After the founder approved installation of Debian `firmware-mediatek` `20250410-2` inside the laptop guest, that guest reported the RZ616 as `hci0` under `btusb`, with BR/EDR, SSP and powered active. Subsequent setup attempts could not keep the RZ616 available to the guest with xHCI or OHCI plus EHCI. VirtualBox reported one successful attachment call before the guest no longer exposed the matching HCI and a later hot detach rejected the device as unattached. These observations characterize this bench's passthrough behaviour. [Debian firmware manifest](https://packages.debian.org/trixie/all/firmware-mediatek/filelist)

The virtual control ran on the laptop guest with USB disabled and no physical controller. We created two BR/EDR virtual controllers with `btvirt -B -l2`, formed a disposable virtual bond through BlueZ, and used the experiment's [Linux client and listener](tools/exp-007-classic-peer.c). After confirming the idle baseline, the listener bound PSM `0x1001` with `BT_SECURITY_HIGH` and accepted the expected virtual peer. Both processes exited 0 and each connected socket reported `BT_SECURITY` level 3 and a 16-byte encryption key size. The peer-side monitor showed a request for PSM `0x1001`, corresponding connection responses and Encryption Change. Both programs reported zero application bytes sent. The filtered excerpt did not retain the full configuration or teardown exchange. The virtual controllers were removed after the run. This control exercises the listener and security checks with Linux sockets and simulated radios. RF reachability and secure admission on the physical CSR still need an independent client control. [Upstream BlueZ emulator build definitions](https://github.com/bluez/bluez/blob/5.82/Makefile.tools)

## Physical Windows initiation

Windows found the intended CSR in a Classic inquiry. The initial local paired-endpoint inventory contained no CSR bond. Two authorized pairing attempts using `BluetoothAuthenticateDeviceEx` returned 258 before Windows presented a numeric comparison. The Debian agent reported no confirmation request for the expected Windows radio in its observed window. No bond was established. Pairing traffic was outside the measured L2CAP window.

We closed the pairing window, stopped the agent, confirmed that the CSR had no bond with the Windows initiator and no active ACL, and kept `Pairable=false` and `Discoverable=false`. The diagnostic therefore ran unbonded, with the peer configured to enforce `BT_SECURITY_HIGH`. We started the peer-side `btmon` observation scoped to `hci0` before listening. The listener reported ready at 12:56:31 UTC, remained active at 12:56:54.850 UTC and was closed at 12:57:00.562 UTC.

| Observation | Result |
|---|---|
| Windows process window | 12:56:38.422–12:56:38.739 UTC. One [diagnostic invocation](tools/exp-007-classic-connect.c), exit 1. |
| Actual socket provider | `MSAFD L2CAP [Bluetooth]`, catalog ID 1013. Family 32, socket type 1, protocol 256. |
| Initial and final Winsock result | `connect` returned `SOCKET_ERROR` with `WSAENETDOWN` (10050), reported elapsed time 0 ms at millisecond resolution. No pending result or `FD_CONNECT` completion. The process closed the socket without reaching its deadline or requiring cancellation. |
| Peer observation | Zero HCI ACL establishment, authentication, Encryption Change or ACL disconnect events in the filtered window. Zero L2CAP requests, responses, configuration or disconnect events. Zero accepted channels. |
| Application payload | The Windows program has no send path and reported zero bytes sent. No matching dynamic channel was observed at the peer. |

Both bench radios were returned to their Windows hosts with device status `OK`. The VMs were left running with USB controllers disabled and no HCI devices. The exercise used only the designated owner-controlled radios. The public evidence excludes addresses, link keys, pairing values and raw traces.

## Interpretation

The prior independent probe recorded `WSAENOPROTOOPT` (10042) for both `SO_BTH_AUTHENTICATE` and `SO_BTH_ENCRYPT` at both tested option levels, and `WSAENETDOWN` (10050) on a separate wildcard local bind. Here the same error appeared on a direct connect with implicit local binding. The peer recorded no matching request, so this run supplies no evidence of PSM admission or of a remote service or security rejection. The peer's configured `BT_SECURITY_HIGH` does not establish that Windows can require equivalent security against arbitrary accessories. [Independent probe summary](https://github.com/hugo2006alm/continuum/issues/3#issuecomment-7409439657)

A physical Linux client control and a bonded Windows measurement against the same physical listener remain necessary to investigate the secured path. The current evidence leaves both the cause of the Windows failure and the necessity of a custom driver unresolved. KMDF development remains deferred. No AirPods connection, AACP exchange or Apple Account access took place.

Codex materially assisted with source, bench configuration, execution, interpretation and this report. The repository sources are independently authored under GPL-3.0-only. BlueZ and Debian tools were used from their respective distributions.
