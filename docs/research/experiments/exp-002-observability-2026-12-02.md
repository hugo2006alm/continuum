# EXP-002 — Connection and audio observability, 2026-12-02

The founder closed EXP-002 after the single forward probe and its calibration. No additional trials were run.

## Bench and method

Same laptop and accessory configuration as [EXP-001](exp-001-stock-bluetooth-2026-12-02.md). The observer registers for documented [Windows Bluetooth HCI notifications](https://learn.microsoft.com/en-us/windows/win32/bluetooth/bluetooth-and-wm-devicechange-messages) on the local radio and samples the cached Win32 Classic device status every 500 ms while scheduled. Inquiry remains off. The observer filters by the paired AirPods address in memory and writes only the observation type and UTC and elapsed timestamps. It opens no audio stream and changes no Bluetooth or audio configuration. Windows PnP samples separately enumerate present audio endpoints. Human observations establish audibility.

## Positive control — manual Windows connection

- First collection window expired without a requested transition. The second started at 17:46:07 UTC with the Classic status disconnected.
- After the owner manually connected the AirPods and started Windows video, the observer received a type 1 ACL connection notification at 17:46:32.790 UTC. The Classic snapshot became connected at 17:46:33.262 UTC. The interval of about 471 ms reflects these observation times and the polling interval. It is not a measured link or audio latency.
- The owner confirmed audible Windows playback and then clarified that only the right AirPod was in use and other headphones were worn. Whether the other headphones had a physical link to either test host was not established.
- The PnP follow-up snapshot showed three AirPods audio endpoints and no matching AirPods companion app processes.
- The control validates that this setup can deliver a Windows-side ACL connection notification for the tested paired address under awake conditions. It does not validate unattended delivery through sleep, a remote iPhone link, or all Bluetooth transports.

## Target transition

### Trial 1 — iPhone to Windows, right AirPod only

**Preconditions.** Windows was awake on external power. Both hosts had paired records, the Windows video was stopped, and the owner selected the AirPods as the iPhone output and heard the music through the right AirPod. The other headphones were connected to a separate desktop. Only the right AirPod was available for this session. No matching AirPods companion process was present in the Windows snapshots.

**Procedure and expectations.** Start the observer before suspension, enter explicit Windows Sleep, aim for 60 seconds, wake and leave the laptop without deliberate playback for 30 seconds. Then start the local Windows video without changing an audio route. The EXP-001 result predicted uninterrupted iPhone audio at wake and separate audible destinations after Windows playback began. A Windows ACL notification would identify a local link transition during the observation.

| Phase | Windows observations, UTC | Human observations |
| --- | --- | --- |
| Before sleep | At 17:50:49 the observer reported the paired Classic device disconnected. The PnP snapshot showed zero AirPods audio endpoints and one Realtek endpoint. | Music audible in the right AirPod. |
| Sleep and wake | Kernel-Power recorded 506 at 17:52:40 and 507 at 17:53:04. The interval was about 24 seconds, shorter than planned. The observer resumed at 17:53:04 and reported a 23,466 ms sampling gap. The next endpoint snapshot showed zero AirPods endpoints. | The owner confirmed using Sleep and waking the laptop. The music was reported normal in the right AirPod. |
| Deliberate Windows playback | At 17:55:00 and 17:56:16 Windows listed zero AirPods audio endpoints and one Realtek endpoint. The observer had recorded no matching HCI notification and no change from the Classic disconnected snapshot through the latter read. The exact video start time was not instrumented. | iPhone music continued in the right AirPod and the Windows video was audible through the laptop speakers. No cuts or iPhone notices were reported. Undo was unavailable. |

**Outcome.** The audible behaviour matched the EXP-001 forward observations. No manual routing or recovery occurred during the measured transition. Manual iPhone route selection was part of preparation. In the control, moving back to iPhone audio also produced a Windows type 1 ACL disconnect notification at 17:49:52.313 UTC and a disconnected Classic snapshot at 17:49:52.825 UTC.

**Supported interpretation.** The validated awake observer detected both connection and disconnection in the control. During the target's observed awake periods, it found no evidence that Windows established an ACL link to the paired AirPods address. This is stronger evidence than endpoint presence alone. The observer does not establish link activity during its sleep gap, undelivered events, activity under other addresses or transports, or iPhone-side physical link state. Simultaneous physical links remain unverified.

**Scope and remaining questions.** One forward trial, one AirPod, a shorter-than-planned sleep, and no common audio event marker. PnP records were snapshots. Core Audio session, default-route callbacks and capture activity were not instrumented during this test. Any broader inference requires a new controlled test. The next observability priority is continuous local route and session evidence bracketing the resume gap if that gap matters to a product decision.
