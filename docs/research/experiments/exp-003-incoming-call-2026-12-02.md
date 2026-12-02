# EXP-003 — Incoming iPhone call and manual routing, 2026-12-02

## Bench

Same laptop and paired devices as [EXP-001](exp-001-stock-bluetooth-2026-12-02.md). A preliminary owner-reported observation preceded the overlapping-call run below. The number of AirPods worn and the prior Windows audio activity were not recorded at the time.

## Observed incoming call

- **Initial condition.** The AirPods were connected to the Windows laptop. The owner reported their connection remained with the laptop regardless of its audio content. The owner confirmed there was no active Discord call.
- **Ringing.** The owner noticed no automatic transfer when the iPhone rang.
- **Answering.** The owner answered. The call played through the iPhone speaker. The owner noticed no automatic move to AirPods.
- **Manual route.** The owner reported moving the call to AirPods with a manual selection. Whether Windows audio was interrupted, the microphone route and the post-call route were not reported.
- **Windows diagnostics.** A later snapshot at 19:16:17 UTC listed zero present AirPods audio PnP endpoints and did not find a matching native Discord process. It occurred outside the call and does not establish the Windows state during the observation.

## Interim outcome

One accepted iPhone call with no reported automatic transfer at ring or answer while AirPods were connected to the laptop without an active Discord call. A manual selection changed the call route. No reject or recovery condition was observed in the preliminary trial.

## Trial 2 — Answer with Discord active

- **Initial condition.** Discord was active on Windows with the AirPods in use. The owner heard choppy, poor-quality Discord audio before the iPhone rang. The other Discord participant could understand the owner, though the reported sound quality was poor.
- **Procedure and expectation.** Keep Discord active, receive and answer the iPhone call without manually changing output, and check for additional interruptions or automatic audio transfer.
- **Owner observation.** The owner heard no additional dropouts at ringing or answer. Discord playback remained on its existing route and continued at the same poor quality. The exact output used for the iPhone call was not separately reported.
- **Diagnostics and limits.** No synchronized audio or Bluetooth telemetry was collected for this run. No reject, mute or post-call recovery comparison was performed. The poor Discord audio predates the incoming call in this run. The cause was not measured.
