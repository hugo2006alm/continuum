# Handoff for the next Continuum research session

Start with the [feasibility report](airpods-feasibility.md), its hardware table and the [engineering policy](../policies/engineering.md). This handoff is self-contained for a new session without access to the owner's chats. Speak Portuguese (Portugal) with the owner and write repository documentation in English.

## Current decision

Continue Phase 1A research. The owner wants macOS-like AirPods behaviour between Windows and iPhone. Genuine Apple Account recognition is preferred where legitimately supported. An independent implementation is acceptable if the observable experience is equivalent, including notifications, Undo and protection of active calls. The available hardware is recorded in the report. Assume no Mac access. The project has no application build, production driver or independently verified compatibility claim. Earlier results belong to the cited upstream projects. No stack, fork, driver, access to Apple production services or implementation has been approved as part of this phase.

## First task for the next AI

Coordinate a stock Windows–iPhone baseline on the listed laptop with the owner. The owner operates the phone and reports what was audible and visible. Remote agents without bench access can prepare the observation sheet and analyse a returned record. Keep unobserved fields marked unknown. Leave the existing Bluetooth driver and pairing configuration intact during the run. Record whether each host was already paired and what the iPhone connection preference was; if a precondition is missing, record it.

1. With the laptop asleep and the earbuds in use, play media on the iPhone. Confirm the audible destination.
2. Wake the laptop with no local playback. Record whether the phone's media continues, pauses, becomes silent or moves. Record what each host reports about its connection.
3. Start a local video on the laptop. Record the actual audible source, any interruption, the Windows endpoint and the exact iPhone banner or its absence.
4. If the iPhone offers a move-back action, tap it. Record where playback resumes and whether ownership persists while the PC video remains open. Record any manual recovery separately.
5. Repeat in the reverse direction, starting with audible PC playback. Count completed attempts in each direction and document changed conditions between runs.

Use one row per transition. Keep the date, software versions, adapter and settings alongside the rows. Use a shared timing marker when measuring durations. A human observation with no synchronised clock can support a functional result; leave precise timings unknown.

| Run / step / direction | Action and timestamp | Host connection state on each side | What was actually audible before and after | Banner / action / resulting route | Interruption / timing method | Recovery / uncertainty |
| --- | --- | --- | --- | --- | --- | --- |
| Pending physical run | | | | | | |

**Deliverable:** add a dated, redacted baseline record under `docs/research/` and link it from this handoff. State separately whether two live links were demonstrated, the audible source moved, a native iPhone notice appeared, Undo persisted, and manual reconnection was needed. A single Connected label is inconclusive for simultaneous links. If operating-system data cannot distinguish a reconnect from concurrent links, preserve that uncertainty.

## Follow-up by outcome

- **Laptop wake interrupts phone audio.** Isolate wake, application autostart, a short notification sound and deliberate local playback in separate trials. Record which event first changes the route.
- **Audio moves silently or requires reconnecting.** Preserve this as the stock baseline. Compare the observations against EarPort, podsd and LibrePods, including firmware and host-identity prerequisites. Record the native-notification and simultaneous-link requirements as open where appropriate.
- **The notice and Undo work.** Repeat in both directions. Check whether a still-playing application immediately reclaims ownership. Exercise a false Playing indication from a remote Spotify Connect session.
- **Call protection.** Test active Windows Discord with and without mute, iPhone media playback, incoming phone call, reject, accept and return to Discord. Record interruptions, user choices and restored route. Also cover removing and reinserting one earbud and competing playback. Use test media and consenting participants.
- **Duplex quality.** With the AirPods microphone selected, play distinct left/right signals. Record channel separation and capture continuity. Measure voice bandwidth and playback latency with the measurement method and limitations. Report switching latency separately. Absolute Windows results are useful without a Mac. Mark parity with macOS unverified until comparable external measurements exist.
- **Before architecture selection.** Compare user-mode Windows interfaces, profile drivers and adapter virtualisation against the evidence. Check signing, Secure Boot, recovery, coexistence with other Bluetooth devices and upstream licensing. Bring the trade-offs back to the owner before choosing an architecture. Continue account integration research using documented public interfaces.

## Evidence to preserve

Keep owner-reported configuration, local inventory, official documentation, upstream experiments, proposed tests and locally observed results distinguishable. Use dated records and exact revisions for code. Report trial counts, failures and limitations before making a compatibility claim. Publish redacted summaries; keep personal identifiers, account data and private recordings out of the repository. No hardware run is implied by the publication of this handoff.
