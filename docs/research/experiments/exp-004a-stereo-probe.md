# EXP-004A - Offline stereo calibration for #34

This is a new, independently authored synthetic fixture for [#34](https://github.com/hugo2006alm/continuum/issues/34). It does not reproduce the original [32-second trial](exp-004-stereo-duplex-2026-12-02.md). It targets the specific ambiguity between a quiet playback channel and a downmix while a microphone is active.

## Reproduce without devices

Use Python 3.11+ with only the standard library. Run from the repository root in a POSIX shell; the first command uses a binary pipe, not Windows PowerShell text redirection. No playback, capture, device discovery, network, or audio files are needed.

~~~sh
python3 docs/research/experiments/tools/stereo_probe.py generate | python3 docs/research/experiments/tools/stereo_probe.py measure
python3 -m unittest discover -s docs/research/experiments/tools -p test_stereo_probe.py
~~~

The generator emits one canonical 768,044-byte stereo WAV: PCM16 little endian at 48 kHz, peak 4096 counts, 10 ms linear ramps. One-second slots are L440, R880, L880, R440 (Hz), with digital silence on the opposite channel. The analyzer accepts exactly this header and duration with arbitrary test samples; no metadata chunks, compressed formats, paths or private recordings. It reads at most one byte past the expected length and emits only aggregate measurements. Do not pipe binary WAV bytes to speakers or a terminal.

## Reading the result

- A direct digital loop has four slots of eight valid windows each, zero weak 10 ms subwindows, zero finite ratios (digital silence opposite), no flags and physical acceptance HOLD. Exit 0 means no flags, 1 means a flagged observation, and 2 means invalid input. No result accepts hardware.
- Measurements assume externally aligned stereo channels, not a single microphone or the default Windows endpoint. Only the central 800 ms in each slot is scored, in eight non-overlapping 100 ms windows. No automatic alignment or gain normalization. A full-scale sample on either rail anywhere is flagged separately.
- Intended-channel RMS below 100 PCM counts (about -50 dBFS) is weak or absent. Otherwise sine/cosine projection at the expected frequency must account for at least 80% of that channel's energy. These are exploratory checks for a usable tone, not hearing thresholds. Weak and off-tone 100 ms windows are counted but excluded from separation. To prevent a short quiet gap from hiding in a healthy 100 ms average, each scored window also counts ten non-overlapping 10 ms intended-channel subwindows at the same RMS threshold (`weak_10ms_subwindows`, 0–80 per slot). Any weak subwindow sets the existing `weak_or_absent` flag even if the 100 ms tone/separation window is valid. These are separate continuity and separation measures, not a count of physical dropouts.
- The per-slot boolean `weak_10ms_sliding` also tests every 480-sample interval fully inside the scored 800 ms, at a one-sample stride. It sets `weak_or_absent` at the same strict RMS threshold, without changing the fixed subwindow count. A 10 ms silence split evenly across the 200 ms boundary therefore flags even when no fixed chunk is weak. Overlapping intervals are not counted as separate outages.
- For each remaining window measure 10 log10(intended energy / opposite energy), using broadband sums of squares, not the height of a spectral peak. Flag any ratio below the [proposed 20 dB research target](../phase-1a/audio.md) before rounding. Report the worst finite ratio per slot. Null means no finite ratio: consult valid and finite window counts to distinguish silence on both channels from a silent opposite channel. This is neither a lower bound for real hardware nor a calibrated noise-floor measurement.
- The per-slot `off_tone_10ms_sliding` boolean independently tests all full 10 ms scored intervals with usable RMS. Because neither tone spans an integral number of cycles in 10 ms, it uses the sine/cosine least-squares projection with their full Gram matrix, not the orthogonal 100 ms formula. When the expected-frequency projection accounts for less than 80% of energy, it sets the existing `off_tone` flag. A brief nonquiet off-tone interruption split across two aggregate windows can therefore flag with eight valid 100 ms windows. Weak intervals are still classified by the separate continuity screen. This exploratory screen is not a physical dropout counter.
- To check sustained separation for [#35](https://github.com/hugo2006alm/continuum/issues/35), `leakage_10ms_sliding` flags any 480-sample interval with intended RMS at least 100 counts and separation below 20 dB. It uses a one-sample stride within contiguous runs of valid 100 ms windows. Tone validity is inherited from those windows, not estimated again in 10 ms. The same `leakage` flag can therefore appear even if `worst_db` exceeds 20 dB; all ratio summaries and window counts still refer to 100 ms. This exploratory screen cannot identify the cause of opposite-channel energy.
- Synthetic mono gives 0 dB. A channel exchange lacks the intended tone. Injecting opposite-channel amplitude at one fifth or one twentieth gives approximately 14 dB (flag) or 26 dB (no leakage flag). A missing scored window remains visible even when the other seven are clean. A single aligned 10 ms quiet gap also flags even if the surrounding 100 ms window passes both aggregate tests.

## 2026-12-31 synthetic check

On Python 3.12.16, generate the canonical fixture. For each slot separately, copy the active sample divided by five (integer floor) to the opposite channel for frames 9360 through 9839 relative to slot start. Pipe each modified WAV into `measure`. This 10 ms burst straddles two windows: the worst 100 ms separation was 26.909–27.066 dB and the original CLI returned 0 for all four. With sliding checks all four returned 1 for leakage; replacing the divisor with 20 returned 0 for all four. No playback or microphone was involved.

## Boundaries

Before any separately authorized physical test, establish input/output identity, independent channel calibration, a common time reference and verified overlap with the actual capture stream. Use test audio only. Do not upload audio. Device-specific latency, gaps outside the scored region or too short to drop any 10 ms RMS below threshold, channel phase, gain, microphone bandwidth, codec, LE Audio support, actual routing and matched macOS comparison remain unverified. No Bluetooth changes, acceptance of #34/#35, ADR or release is implied.

Provenance: independently authored equations, synthetic fixtures and implementation with material Codex assistance. No copied source, third-party recording or additional dependency.
