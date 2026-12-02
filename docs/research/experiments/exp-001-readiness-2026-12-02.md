# EXP-001 — Readiness inventory, 2026-12-02

Read-only preflight on the Windows laptop. No playback transition was attempted. [Issue #3](https://github.com/hugo2006alm/continuum/issues/3) tracks execution.

| Item | Observation and source |
| --- | --- |
| Windows | Windows 11 Home 25H2 build 26200.9974, from the Windows version registry. |
| Adapter | RZ616 Bluetooth adapter, USB 0489:E0D8. Device problem code 0. Signed MediaTek driver 25.40.2.225. PnP reports BTHUSB as the service and MTKBTFilterX64 as the device lower filter. No class upper or lower filters were reported. |
| Pairing and local status | The Win32 Bluetooth API returned remembered and authenticated true and connected false for the AirPods in one snapshot, with inquiry disabled. PnP entries for the AirPods were present. |
| Endpoints | Present-only inventory returned the laptop speakers and microphone array and an iPhone hands-free render and capture pair. It returned no AirPods audio endpoint at that snapshot. Endpoint availability and Bluetooth status were sampled separately. |
| Third-party software | MagicPods 2.0.99.0 is installed. No matching process, service, scheduled task or signed driver entry was observed by name. Its package declares app services and a startup task. The startup task manifest default is disabled. A process snapshot and manifest default do not establish inactivity through wake. Recheck before and after the first trial. |
| Sleep | `powercfg /a` reports S0 Low Power Idle (network connected), hibernation and Fast Startup. S3 is unavailable. Use explicit Sleep for the wake trial and distinguish screen-off from actual standby. |
| iPhone and AirPods | The owner confirmed iPhone 18 Pro Max and iOS 27.2.1. The owner also confirmed model A3439 and firmware 9B47 for the AirPods. With the AirPods worn and the iPhone reporting them connected, the owner did not find Connect to This iPhone in AirPods Bluetooth details or Audio & Routing. The iPhone is the only Apple host reported on the bench. The configured preference and reason for its absence remain unknown. The initial audible route remains unverified. |

The observed adapter stack is suitable for a provisional OEM-driver baseline if MagicPods remains inactive through the trial. Record its installed status and any observed app activity. Treat a trial with unresolved third-party activity as confounded. Leave software, drivers and pairing unchanged during measurement. No physical link overlap, automatic switch, audible transfer, notification, Undo or recovery was observed in this inventory.

See the [EXP-002 proposal](exp-002-observability-proposal.md) for available diagnostic channels, signal boundaries and the escalation plan.
