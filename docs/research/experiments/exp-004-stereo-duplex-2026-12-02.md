# EXP-004 — Stereo and microphone duplex, 2026-12-02

## Bench and stimulus

Same laptop, driver, firmware and iPhone as [EXP-001](exp-001-stock-bluetooth-2026-12-02.md). Both AirPods were worn for this test. The local 32-second WAV used uncompressed stereo PCM at 48 kHz and 16 bits. Sixteen two-second slots alternated left and right from left. Each slot had a 1.3-second 440 Hz tone with a short ramp and a silent opposite channel. The file was verified programmatically for channel isolation. The test only checks whether routing remains audibly separated.

## Trial 1 — Playback without deliberate capture

- **Procedure and expectation.** Play the WAV in Windows through the AirPods with the iPhone idle and the recorder closed. Expect alternating left-only and right-only tones.
- **Owner observation.** The owner heard the two sides separately.
- **Windows observation, 2026-12-02 18:36:04 UTC.** Present AirPods audio PnP endpoints: 3 (one capture and two render). Matching AirPods companion app processes: 0. Windows Sound Recorder process detected: False. This snapshot does not measure stream activity or the negotiated transport profile.

## Trial 2 — Playback during capture

- **Procedure and expectation.** Attempt to select the AirPods microphone in Windows Sound Recorder, begin recording a short spoken test phrase, and replay the same stereo WAV during the recording. Compare audible separation and confirm the phrase on review.
- **Owner observation.** During the recording attempt the tones became much quieter and audible in both ears. The owner was unsure whether the spoken phrase was captured. The selected capture device and a usable recorded voice were not independently verified.
- **Windows observation, 2026-12-02 18:39:26 UTC.** Present AirPods audio PnP endpoints: 3 (one capture and two render), unchanged from the baseline sample. No process matched the SoundRecorder name at this later snapshot. Matching AirPods companion app processes: 0. This sample followed the observation and does not establish whether the AirPods capture stream was active during playback.

- **Recording review.** The owner heard silence on playback. A matching local recording was last written at 18:38:09 UTC. FFprobe reported mono AAC at 16 kHz and a duration of 9.289 seconds. FFmpeg decoded 148,480 floating-point samples, all exactly zero. The recording therefore contained digital silence. Its format does not identify the input device or negotiated Bluetooth transport.
- **Additional diagnostics.** The CaptureMonitor event channel was enabled with zero records. Audio Operational returned no events for the observation window. These results do not identify the capture endpoint.
- **Interim outcome.** The channel separation and volume changed during the recording attempt. The owner reported that the microphone was off during the recording attempt and then confirmed that it worked after being enabled. The exact mute or disable control and Windows microphone-test level were not reported. The silent recording cannot validate voice capture. Repeat with the AirPods microphone enabled and verify both stereo perception and the recorded phrase.

## Trial 3 — Playback during capture with the microphone enabled

- **Procedure and expectation.** Repeat with both AirPods worn, the AirPods microphone enabled and selected, and the same playback stimulus. Speak before and during the clip. Check whether voice remains intelligible, whether tones stay separated and whether playback recovers after capture stops.
- **Owner observation.** The tones behaved as in trial 2, which the owner had described as much quieter and audible in both ears. The voice was audible in the recording, and sounded worse to the owner once music started. A few seconds after stopping the recording, playback returned to normal. The recovery interval and voice quality were not measured instrumentally.
- **Recording review.** The newer local file contained mono AAC at 16 kHz and lasted 10.942 seconds. Of 175,104 decoded samples, 174,656 were nonzero. Peak was -4.43 dBFS and whole-file RMS was -28.98 dBFS. These figures confirm signal in the file. The owner identified it as the recorded voice. Whole-file levels do not quantify the reported degradation when playback began.
- **Windows observation, 19:05:15 UTC.** The post-trial snapshot showed three AirPods audio PnP endpoints and no matching AirPods companion process. No timestamped capture-endpoint selection or Bluetooth profile negotiation was recorded.

## Result and limits

In this qualitative test, playback through both AirPods preserved left/right separation before recording. Voice was audible in the recording once the microphone was enabled, but left/right separation was lost and the tones became quieter during the recording. The owner reported normal playback again a few seconds after recording stopped. This establishes simultaneous audible playback and usable voice in the app on this bench, with reduced playback separation in this run. The file duration limits the observed overlap to less than the full WAV. Neither audible behaviour nor the recording format identifies the negotiated Bluetooth profile. Voice bandwidth, acoustic isolation, latency and macOS parity remain unmeasured.
