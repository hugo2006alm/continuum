# EXP-007 — Read-only Bluetooth transport inventory, 2026-12-02

## Scope and bench

[Issue #3](https://github.com/hugo2006alm/continuum/issues/3) tracks this work alongside the [Phase 1A transport research](../phase-1a/README.md). This probe records stock Windows observations for the already-paired AirPods A3439, firmware 9B47 as previously confirmed by the owner. It does not open an accessory service, send proprietary packets, change pairing or identity, change the driver, or select a production architecture.

Bench: Windows 11 Home 25H2 build 26200.9974, integrated RZ616 with signed MediaTek driver 25.40.2.225, USB 0489:E0D8, interface 00. The present radio's PnP node reported status OK, problem code 0, service BTHUSB and bound INF oem134.inf. The signed-driver row was matched to that exact instance in memory. An additional RZ616 signed-driver row did not match the live radio and was excluded. No matching MagicPods, WPods, NTPods or AirPodsDesktop process was found in the bench snapshot. See the [earlier readiness inventory](exp-001-readiness-2026-12-02.md).

## Laptop radio

The read follows the local-controller method in the [desktop inventory](../phase-1a/hardware.md). From a normal user process, enumerate the single local radio using `BluetoothFindFirstRadio`, call `DeviceIoControl(IOCTL_BTH_GET_LOCAL_INFO)`, check the returned length, and retain only the scalar version and feature fields. `IOCTL_BTH_GET_HOST_SUPPORTED_FEATURES` separately returned the Windows host mask. The source checks the x64 SDK layout and closes both the enumeration and radio handles. There was no remote query in the local mode. [Microsoft radio output structure](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/bthioctl/ns-bthioctl-_bth_local_radio_info)

| Field | Observed on laptop |
| --- | --- |
| USB device revision field | `0x0100` from PnP hardware ID |
| HCI version / revision | `13` (`0x0D`, Bluetooth Core 5.4) / `0x0220` |
| LMP version / subversion | `13` (`0x0D`, Bluetooth Core 5.4) / `0x2509` |
| Controller manufacturer ID | `70` (`0x0046`, MediaTek, Inc.) |
| Base LMP features | `0x877BFFDBFE8D3EBF`, returned in a 292-byte local radio structure |
| Host feature mask | `0x000000000000004F`, returned in a 24-byte structure |
| HCI supported commands, extended LMP pages, LE controller feature bitmap | Not returned by these interfaces |

Selected base LMP bits set: SCO (11), CVSD (16), EDR ACL 2/3 Mbps (25/26), eSCO (31), LE (38), simultaneous LE/BR to the same device (49) and Extended Features (63). BR/EDR Not Supported (37) is clear. Host-mask bits 0–3 correspond to enhanced retransmission, streaming mode, LE and SCO over HCI in the installed SDK. Bit 6 is set and left uninterpreted because it is not labelled in that header's mask definitions. The hardware inventory was collected at 20:07–20:09 UTC. A capability bit says what the controller or host advertises. It does not establish a negotiated profile or concurrent links from two hosts. [Bluetooth SIG assigned numbers](https://www.bluetooth.com/wp-content/uploads/Files/Specification/HTML/Assigned_Numbers/out/en/index-en.html) · [Microsoft SDK feature macros](https://github.com/microsoft/win32metadata/blob/a40ed3186943620f304649a077b78f8271034736/generation/WinSDK/RecompiledIdlHeaders/shared/bthdef.h#L1338-L1386)

## Local and cached service results

The target was the single authenticated Classic device whose local name contained “AirPods”. The tool aborts if this identity filter is ambiguous. With inquiry disabled, Windows returned authenticated and remembered true and connected false before the cached lookups. The [installed-service API](https://learn.microsoft.com/en-us/windows/win32/api/bluetoothapis/nf-bluetoothapis-bluetoothenumerateinstalledservices) returned success and eight enabled service UUIDs: the six Bluetooth Base UUID forms of `0x1000`, `0x110B`, `0x110C`, `0x110E`, `0x111E`, `0x1801`, plus both full UUIDs in the table. Installed service GUIDs are a Windows configuration view. They need not equal the class lists in the SDP records.

The Winsock Bluetooth namespace (`NS_BTH`) returned eight distinct cached records across three service-search-attribute queries. Browse group `0x1002` returned seven, audio sink `0x110B` returned one repeated record, and L2CAP protocol `0x0100` returned all eight. Results below retain only the service-class list (attribute `0x0001`) and protocol descriptor list (`0x0004`). The additional protocol descriptor list (`0x000D`) returned Win32 2 for every cached record. Each lookup ended with Winsock `WSA_E_NO_MORE` (10110). [Microsoft Winsock service discovery](https://learn.microsoft.com/en-us/windows/win32/bluetooth/bluetooth-and-wsalookupservicebegin-for-service-discovery) · [Bluetooth SIG assigned numbers](https://www.bluetooth.com/wp-content/uploads/Files/Specification/HTML/Assigned_Numbers/out/en/index-en.html)

| SDP service class list | Cached protocol descriptors, in order | Explicit L2CAP PSM |
| --- | --- | --- |
| `0x1801` | L2CAP; ATT `0x0057–0x0057` | `0x001F` |
| `4715650b-5e9d-4ac2-b898-a4fc0aa5df78` | L2CAP; ATT `0x004F–0x0052` | `0x001F` |
| `74ec2172-0bad-4d01-8f77-997b2be0722a` | L2CAP | `0x1001` |
| `0x111E`, `0x1203` | L2CAP without explicit PSM; RFCOMM server channel 7 | Absent from descriptor |
| `0x110C` | L2CAP; AVCTP version `0x0104` | `0x0017` |
| `0x110E`, `0x110F` | L2CAP; AVCTP version `0x0104` | `0x0017` |
| `0x110B` | L2CAP; AVDTP version `0x0103` | `0x0019` |
| `0x1000` | L2CAP without explicit PSM; SDP | Absent from descriptor |

The numeric parameter after protocol UUID `0x0100` is the explicit PSM. RFCOMM server channels, ATT handle ranges and AVCTP/AVDTP versions are different parameters. The `0x1001` finding matches the PSM reported in the [upstream transport evidence](../phase-1a/protocol.md). A cached record cannot establish that the accessory currently advertises the service or that Windows can open it.

## Fresh SDP

At 21:28:21–21:28:24 UTC, after the owner opened the charging case near the laptop, the probe repeated the same three queries with `LUP_FLUSHCACHE`. The owner had been informed that this initiates a standard SDP exchange and can temporarily affect the audio route. No manual Bluetooth connection was needed. The device was paired and remembered, and Windows reported Classic disconnected at the start. The follow-up read at 21:28:34 UTC also reported Classic disconnected, eight installed service UUIDs and zero present AirPods audio endpoints. These samples bracket the discovery. They do not measure link activity during it or the iPhone route.

| SDP query | Cached records | Fresh records |
| --- | ---: | ---: |
| Public Browse Group `0x1002` | 7 | 8 |
| Audio Sink `0x110B` | 1 | 1 |
| L2CAP protocol `0x0100` | 8 | 8 |

The fresh result contained nine distinct records across the three queries. All eight cached service-class and protocol-descriptor combinations in the earlier table were also returned fresh. The extra fresh record was Device Identification (PnP Information, class `0x1200`), returned by the public browse query. It had no protocol descriptor list returned (attribute `0x0004`, Win32 2). The query deliberately omitted vendor, product and other device-identification values from output. All fresh records lacked a returned additional protocol descriptor list (attribute `0x000D`, Win32 2). The three queries ended normally with Winsock `WSA_E_NO_MORE` (10110). No timeout or access denial occurred.

**Observed on this A3439 bench:** both the fresh public browse and L2CAP protocol queries returned service UUID `74ec2172-0bad-4d01-8f77-997b2be0722a` with protocol UUID `0x0100` and explicit PSM `0x1001`. This establishes that the peer returned the descriptor to Windows in SDP. Microsoft documents that the temporary SDP session ends before `WSALookupServiceBegin` returns. The test did not attempt an application channel on PSM `0x1001`, test open eligibility, negotiate a transport, or send an application payload. [Microsoft Winsock service discovery](https://learn.microsoft.com/en-us/windows/win32/bluetooth/bluetooth-and-wsalookupservicebegin-for-service-discovery)

## Reproduction

Build [the disposable probe](tools/exp-007-sdp.cpp) in an x64 Visual Studio Developer Command Prompt with the Windows SDK. To keep build artifacts outside the checkout, set the source path and compile from a temporary directory.

```bat
set "EXP007_SOURCE=%CD%\docs\research\experiments\tools\exp-007-sdp.cpp"
cd /d "%TEMP%"
cl /nologo /W4 /WX /EHsc /std:c++17 "%EXP007_SOURCE%" /Fe:exp007.exe Bthprops.lib Ws2_32.lib
exp007.exe local
exp007.exe cached
```

- `local` issues only the two local radio queries, reads the paired device record with inquiry disabled, and enumerates installed service GUIDs. No SDP is attempted.
- `cached` performs three Winsock searches without `LUP_FLUSHCACHE`. The Windows cache can be empty, partial or stale. Record its result before attempting anything fresh.
- `fresh` uses `LUP_FLUSHCACHE` for standard SDP only. In this mode a temporarily established SDP channel conveys the search. No application-service socket is opened. `LUP_RETURN_BLOB` requests each record privately in memory and `BluetoothSdpGetAttributeValue` and `BluetoothSdpGetContainerElementData` decode the allowed descriptors. No addresses, device names, record handles, strings or raw records are written to output. Keep a finite process deadline and stop after the planned query set.
- The browse and targeted queries are not an exhaustive audit. A missing result might reflect the search pattern, incomplete cache, peer state, or an inaccessible service. The WinRT `RfcommDeviceService.GetSdpRawAttributesAsync` is an alternative for an RFCOMM service instance, with explicit cache selection. It is not a generic L2CAP enumerator. BLE GATT discovery is outside this Classic SDP probe. [Microsoft RFCOMM SDP API](https://learn.microsoft.com/en-us/uwp/api/windows.devices.bluetooth.rfcomm.rfcommdeviceservice.getsdprawattributesasync)
- Authentication, remembered state and the local connected flag come from `BLUETOOTH_DEVICE_INFO`. They respectively describe pairing, a remembered peer and a point-in-time Windows connection view. A Windows ACL notification can corroborate live link creation or loss. A Windows L2CAP notification can corroborate a newly established or terminated channel for the reported PSM. Neither is an enumerated list of all open channels. No L2CAP notification observer ran for these reads. The paired iPhone's state was not measured. [Microsoft Bluetooth notifications](https://learn.microsoft.com/en-us/windows/win32/bluetooth/bluetooth-and-wm-devicechange-messages)

## Backlog before a separate transport trial

| Priority | Evidence gap and action |
| --- | --- |
| Before proposing the first AACP trial | Fresh SDP confirmed the target descriptor. Before any separately authorised channel trial, record a quiet, awake baseline with pairing, link and audio state distinguished and define how the host will identify channel creation and loss. Carry forward the [EXP-006](exp-006-manual-routing-2026-12-02.md) manual recovery path. Agree scope, success condition and rollback with the transport feasibility track in issue #3. A descriptor is not an open-channel test. |
| EXP-003, defer unless a trial claims call safety | Rejection, mute and post-call recovery are valuable for call arbitration. [Existing runs](exp-003-incoming-call-2026-12-02.md) include an active Discord call with already choppy audio and no reported extra interruption at ring/answer. Keep calls out of the first isolated transport trial. |
| EXP-004, conditionally precede any audio coexistence claim | Preserve the [stereo and voice baseline](exp-004-stereo-duplex-2026-12-02.md). If a later trial claims coexistence, record endpoint/capture activity independently and measure audible separation or signal quality for that claim. Bandwidth, latency, objective separation and negotiated profile can wait for an audio-focused trial. |
| EXP-005, defer power-cycle variants until lifecycle testing | [Fast Startup](exp-005-shutdown-2026-12-02.md) and [ordinary wake](exp-001-stock-bluetooth-2026-12-02.md) produced different observed audio outcomes. Keep the first transport probe awake and avoid autostart, notifications and power transitions. Compare full shutdown, resume, incidental sounds and recovery once lifecycle behaviour is in scope. |
