# EXP-007 — A0 Windows service eligibility, 2026-12-02

## Observations

Read-only local PnP snapshot at approximately 23:22 UTC on the [RZ616 laptop and owner-confirmed A3439 bench](exp-007-readonly-transport-2026-12-02.md#scope-and-bench). The single present AirPods Classic device node and the eight service nodes shared a PnP container. Their immediate parent did not match the Classic device node. No historical service node matched the parent/container filter, and the system-wide AAP and UARP instance-prefix checks each found exactly one present node and zero historical nodes. No audio route, wear state or physical link was measured during A0.

| Service class | Present | CM problem code | Bound INF | Associated service |
| --- | --- | --- | --- | --- |
| AAP Server, 74ec2172-0bad-4d01-8f77-997b2be0722a | Yes | 0 | None reported | None reported |
| UARPS, 4715650b-5e9d-4ac2-b898-a4fc0aa5df78 | Yes | 0 | None reported | None reported |
| SDP server, 0x1000 | Yes | 0 | bth.inf | None reported |
| Generic Attribute, 0x1801 | Yes | 0 | None reported | None reported |
| Audio Sink, 0x110B | Yes | 0 | microsoft_bluetooth_a2dp_src.inf | BthA2dp |
| AVRCP, 0x110C and 0x110E (one node each) | Yes | 0 | microsoft_bluetooth_avrcptransport.inf | Microsoft_Bluetooth_AvrcpTransport |
| Hands-Free, 0x111E | Yes | 0 | microsoft_bluetooth_hfp_ag.inf | BthHFEnum |

All eight nodes shared the same ID pattern. Substitute the full class UUID for GUID, expanding short classes with the Bluetooth Base UUID. Hardware IDs were **BTHENUM\{GUID}_VID&0001004c_PID&2030** and **BTHENUM\{GUID}_LOCALMFG&0046**. Compatible IDs were **BTHENUM\{GUID}** and **BTHENUM\{GUID}_GENERIC**. These IDs contain product and radio manufacturer information. Device instance paths and container IDs were kept private.

For AAP and UARP, PnPUtil returned success, status Started, class Unknown, stack BthEnum and no matching driver rows. The AAP node showed no active profile-driver claimant. The current user still had MagicPods 2.0.99.0 installed. A process and service name snapshot returned no matches for MagicPods, SoundStage, NTPods, WPods or AirPodsDesktop. The [earlier readiness inventory](exp-001-readiness-2026-12-02.md) records MagicPods app services and a declared startup task.

## Interpretation and unknowns

A0 supports D2 service-binding eligibility on this bench. Windows has a present, unclaimed AAP service node with an accessory-specific hardware ID suitable for an exact INF match. Keep the candidate scoped to that AAP ID. UARP has its own UUID and node, while A2DP, AVRCP and HFP already have Windows bindings. Microsoft documents matching Bluetooth profile INF models to hardware and compatible IDs. [Bluetooth profile driver installation](https://learn.microsoft.com/en-us/windows-hardware/drivers/bluetooth/installing-a-bluetooth-device)

Actual driver selection, start, persistence across reconnect and authenticated channel open remain untested. Started and CM 0 describe the enumerated node. A1 supplies the separately observed AAP descriptor and PSM. No SDP, driver or channel operation was repeated during A0. MagicPods presents a potential runtime coexistence constraint because the snapshot cannot rule out startup or transient activity, activity under other names, or channel contention. No installed claimant or runtime conflict was demonstrated.

## Reproduction

In PowerShell, use Get-PnpDevice without PresentOnly and retain BTHENUM instances. Select the single present BTHENUM\DEV_* AirPods node. Stop if the paired target cannot be identified unambiguously. With Get-PnpDeviceProperty, read DEVPKEY_Device_Parent and DEVPKEY_Device_ContainerId for association, retaining BTHENUM service UUID nodes with the same parent target or the same nonempty container. Cross-check all system-wide AAP and UARP instance prefixes for historical copies even if association properties are missing.

For each matched service, read DEVPKEY_Device_IsPresent, ProblemCode, HardwareIds, CompatibleIds, DriverInfPath and Service (each with the DEVPKEY_Device_ prefix). For both custom UUIDs, run the following with each exact instance ID stored locally. Record the status, stack and driver rows, excluding instance identifiers. Check MagicPods with Get-AppxPackage and take process and service name snapshots with Get-Process and Get-Service. [PnPUtil enumeration syntax](https://learn.microsoft.com/en-us/windows-hardware/drivers/devtest/pnputil-command-syntax#enum-devices)

    pnputil /enum-devices /instanceid $id /drivers /stack

## Before gate B

Obtain founder approval for the specific channel trial and any driver state change. Review the exact AAP INF match, signed broker and signing route compatible with bench security settings. Agree on MagicPods runtime isolation or observation and record the original binding and rollback plan. Use a secured, awake host with wired input, a quiet bonded route and no active call. Define authenticated and encrypted open and close evidence, bounded cancellation, and ordinary PnP and audio recovery before attempting the zero-payload trial. See the [EXP-007 procedure](exp-007-aacp-transport.md) and [D2 research](../phase-1a/windows.md).
