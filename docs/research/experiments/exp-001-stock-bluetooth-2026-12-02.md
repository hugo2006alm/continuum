# EXP-001 — Stock Bluetooth baseline, 2026-12-02

## Results

| Direction | Controlled trials | Audible result | iPhone notice and Undo |
| --- | --- | --- | --- |
| iPhone to Windows | 2 | iPhone music stayed in the AirPods after wake and during Windows playback. The Windows video played through the laptop speakers. | No native notice in either trial. Undo unavailable. |
| Windows to iPhone | 2 | Windows video stayed in the AirPods when iPhone playback started. The iPhone music played through the iPhone speaker. | No native notice in either trial. Undo unavailable. |

Neither direction showed automatic audible transfer in these four trials on this bench. There was one excluded wake attempt during a call. A manual selection restored the iPhone route after the final controlled trial. No third trial in either direction was run.

## Bench

Windows 11 Home 25H2 build 26200.9974, RZ616 (USB 0489:E0D8), signed MediaTek driver 25.40.2.225, Modern Standby S0. Owner-confirmed iPhone 18 Pro Max on iOS 27.2.1, and AirPods model A3439 on firmware 9B47. The iPhone connection preference was unavailable in the menus checked and remains unknown. See the [readiness inventory](exp-001-readiness-2026-12-02.md).

## Preparation

- **Windows observation, 16:35:42 UTC.** RZ616 reported OK. No AirPods endpoints were present in the PnP snapshot. No processes matched the names of the AirPods companion apps checked. MagicPods is installed.
- **Owner observation.** The AirPods had recently been reset. The laptop still showed the old pairing. The owner attempted to connect, then removed the old pairing records from the laptop and desktop. The attempt was outside the protocol. Its exact timing, failure message and audible route were not reported.
- **Interpretation and uncertainty.** An old pairing record following a reset is one possible explanation for the connection issue. The owner's suggestion that the iPhone blocked the Windows connection is a hypothesis. The setup attempt cannot differentiate these explanations.
- **Recovery.** Establish a fresh pairing on the laptop, then verify both hosts and record the iPhone audible route before the first wake trial. The desktop is outside the experiment.
- **Recovery outcome.** The owner confirmed fresh Windows pairing via the laptop Bluetooth settings. At 2026-12-02 16:43:22 UTC, Windows listed 3 present AirPods audio endpoints (PnP status OK) and 3 present Bluetooth PnP records. No matching companion app processes were observed. Audible output was not measured.

## Method

The [EXP-001 procedure](https://github.com/hugo2006alm/continuum/blob/d950159975339e5f24d5743986f6ef2343e4a250/docs/research/experiments/exp-001-stock-bluetooth-procedure.md) defines the sequence. Use worn AirPods paired to both hosts and distinguishable music and video. For the forward direction, confirm iPhone audio in the earbuds, select Sleep in the Windows power menu, wait about 60 seconds, and wake. Observe for 30 seconds before starting the Windows video without changing an audio route. For the reverse direction, establish audible Windows playback in the AirPods with the iPhone idle, then start iPhone media without changing an audio route. Check the iPhone for notices. Test Undo only if offered. Log manual route selection separately between trials. Use the same power state and media across repeats where possible.

## Trials

### Trial 1 — iPhone to Windows

- **Human observation before sleep.** The owner confirmed iPhone media was audible in the worn AirPods. No Windows playback was requested.
- **Windows observation before sleep, 2026-12-02 16:44:12 UTC.** External power Online. Present AirPods audio PnP endpoints: 0. Matching AirPods companion app processes: 0.
- **Planned wake transition.** Enter Sleep explicitly, wait about 60 seconds, and wake without starting Windows media. The reference expectation is that iPhone audio remains audible in the AirPods during the wake-only window. Observe for 30 seconds.

- **Human observation at wake.** The owner heard the iPhone media immediately before wake and throughout the 30-second wake-only observation. No interruption was reported. Notification status was not yet reported.
- **Windows observation after wake, 16:46:19 UTC.** Present AirPods audio PnP endpoints: 0. Matching AirPods companion app processes: 0. The System log recorded Kernel-Power 506 at 16:44:45 UTC and 507 at 16:45:46 UTC, consistent with the reported sleep interval. A shorter 506/507 pair immediately preceded it. These events identify power transitions and do not establish Bluetooth link state.

- **Human observation after deliberate Windows playback.** The owner heard the laptop video on the laptop speakers and the iPhone music through the AirPods. The expected automatic Windows takeover did not occur at the observation. Notification and Undo status were still pending.
- **Windows observation during deliberate playback, 2026-12-02 16:48:11 UTC.** Present PnP endpoints: 0 AirPods, 1 Realtek. Matching AirPods companion app processes: 0. This snapshot is consistent with the wearer's report but does not measure sound or establish physical link state.

- **iPhone notification and Undo.** The owner reported no native notice at wake or after starting the Windows video. No Undo action was available to test.
- **Outcome.** The wake-only expectation was met. Automatic iPhone-to-Windows audio transfer was absent in this trial. The trial shows separate audible playback destinations and leaves simultaneous physical links unresolved. No manual routing or recovery was performed during the trial.

### Trial 1 — Windows to iPhone

- **Setup and human observation.** The owner established audible Windows video playback in the worn AirPods after being asked to pause iPhone playback and connect the AirPods in Windows. The owner did not report whether a separate Windows output selection was needed. Both hosts were awake.
- **Windows observation before iPhone playback, 2026-12-02 16:49:29 UTC.** Present AirPods audio PnP endpoints: 3. Matching AirPods companion app processes: 0.
- **Planned transition.** Start the iPhone clip with Windows playback still running, without manually changing either audio route. The reference expectation is audible iPhone playback through the AirPods. Observe the actual audio, interruptions and iPhone notices for 30 seconds.

- **Human observation after starting iPhone playback.** The owner heard the music from the iPhone speaker, reported no interruption and saw no Undo. The Windows video remained audible through the AirPods for 30 seconds. No native iPhone notification appeared. The expected audible iPhone takeover was absent at the observation.
- **Windows observation after iPhone playback started, 2026-12-02 16:50:31 UTC.** Present AirPods audio PnP endpoints: 3. Matching AirPods companion app processes: 0.

- **Outcome.** Automatic Windows-to-iPhone audio transfer was absent. Undo was unavailable. The observed outputs remained distinct, and simultaneous physical links were not established. The owner performed manual setup before the trial. No recovery was reported during the trial.

### Trial 2 — iPhone to Windows

- **Between-trial setup.** The owner reported that iPhone music initially stayed on the iPhone speaker. The owner selected the AirPods in the iPhone output picker. Audible destination after selection remained to be confirmed.
- **Historical context, outside the controlled trials.** The owner recalled an automatic connection only when a computer was shut down. The device, direction, timing and audible route were not yet verified. This is a separate condition for EXP-005.

- **Human observation before sleep.** The owner confirmed iPhone music became audible through the AirPods after manual selection on the iPhone. The manual selection was outside the measured transition.
- **Windows observation before sleep, 2026-12-02 16:53:07 UTC.** External power Online. Present AirPods audio PnP endpoints: 0. Matching AirPods companion app processes: 0.
- **Planned wake transition.** Repeat explicit Sleep for about 60 seconds, then observe for 30 seconds after wake with no deliberate Windows playback. Expect uninterrupted iPhone audio through the AirPods.

- **Attempt excluded from the media baseline.** The owner performed the sleep/wake step during a live call and reported that the call briefly hung. No further effect was reported. The report does not establish when the interruption occurred, which route was active or what caused it. No call details were collected.
- **Windows observation, 17:03:00 UTC.** Present AirPods audio PnP endpoints: 0. Matching AirPods companion app processes: 0. The only recent Kernel-Power pair was 506 at 17:01:37 UTC and 507 at 17:01:42 UTC. The logged low-power interval was five seconds. The media-only precondition and intended wait interval were not established. Retry with media only.

- **Media-only retry, 2026-12-02 17:03:48 UTC.** The owner confirmed iPhone music audible through the AirPods after the call. External power Online. Windows listed 0 present AirPods audio PnP endpoints and 0 matching companion app processes.

- **Human observation at wake.** The owner described the suspension and 30-second wake-only period as the same as trial 1, with no change from the first observed iPhone playback outcome.
- **Windows observation after wake, 17:06:23 UTC.** Present AirPods audio PnP endpoints: 0. Matching companion app processes: 0. Kernel-Power recorded 506 at 17:04:45 UTC and 507 at 17:05:55 UTC, a 70-second interval. A shorter 506/507 pair immediately preceded it.

- **Human observation after deliberate Windows playback.** The owner reported the same outcome as trial 1: iPhone music through the AirPods and Windows video through the laptop speakers. No iPhone notice appeared, so Undo was unavailable.
- **Windows observation during deliberate playback, 2026-12-02 17:08:35 UTC.** Present PnP endpoints: 0 AirPods, 1 Realtek. Matching companion app processes: 0.
- **Outcome.** The wake-only expectation was met again. No automatic transfer to Windows was observed. No manual routing or recovery was reported during the controlled retry.

### Trial 2 — Windows to iPhone

- **Setup and expected behaviour.** The owner indicated normal setup after being asked to establish audible Windows playback in the AirPods with the iPhone idle. Whether an extra Windows output selection was required was not reported. The reference expectation was that deliberate iPhone playback would move the AirPods to iPhone audio.
- **Human observation after starting iPhone playback.** The owner reported the same outcome as the first reverse trial, with the Windows video remaining in the AirPods and iPhone music through the iPhone speaker. No notice was reported. Undo was unavailable. The exact length of this observation was not independently timed.
- **Windows observation after iPhone playback started, 2026-12-02 17:10:10 UTC.** Present AirPods audio PnP endpoints: 3. Matching AirPods companion app processes: 0. No separate Windows pre-transition snapshot was captured.
- **Outcome.** No automatic transfer to the iPhone was observed. No recovery was reported during the controlled transition.

## Restoration and limitations

After the four measured trials, the owner reported that the iPhone audio route returned to the state observed in the first forward trial following the requested manual setup. This restoration was outside the measured trials. No further playback transition was attempted.

Human reports establish which source was audible in the AirPods and through each host's speakers. Timestamped Windows PnP snapshots establish local endpoint presence only. They neither resolve short connection transitions nor establish simultaneous physical Bluetooth links. Timing of most audio transitions, firmware internals, and codec and microphone behaviour were not measured. The iPhone selection preference remains unknown. MagicPods was installed, with no matching running process in the snapshots. This cannot exclude transient activity between samples. These findings apply to the observed configurations. There is no comparative macOS measurement.

[EXP-002](exp-002-observability-proposal.md) proposes correlating Bluetooth events, endpoint presence, per-endpoint sessions and audible output to distinguish a missing Windows link from a retained link with no active audio route.
