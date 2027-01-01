# SPDX-License-Identifier: GPL-3.0-only
"""EXP-004A synthetic stereo calibration; no playback, recording or devices."""

import argparse
import io
import json
import math
import struct
import sys
import wave

RATE = 48000
WINDOW = RATE // 10
CONTINUITY_WINDOW = RATE // 100
MIN_RMS = 100
# Each side receives both tones; the second pair reverses the coding.
SLOTS = ((0, 440), (1, 880), (0, 880), (1, 440))
NBYTES = RATE * 4 * len(SLOTS)


def _header():
    return struct.pack('<4sI4s4sIHHIIHH4sI', b'RIFF', 36 + NBYTES, b'WAVE',
                       b'fmt ', 16, 1, 2, RATE, RATE*4, 4, 16, b'data', NBYTES)


def stimulus():
    output = io.BytesIO()
    with wave.open(output, "wb") as wav:
        wav.setparams((2, 2, RATE, 0, "NONE", "not compressed"))
        for side, hz in SLOTS:
            data = bytearray(RATE * 4)
            for i in range(RATE):
                ramp = min(i, RATE - 1 - i, 480) / 480
                value = round(4096 * ramp * math.sin(math.tau * hz * i / RATE))
                struct.pack_into("<h", data, 4*i + 2*side, value)
            wav.writeframesraw(data)
    return output.getvalue()


def _basis(hz):
    phase = [math.tau * hz * i / RATE for i in range(WINDOW)]
    return [math.sin(x) for x in phase], [math.cos(x) for x in phase]


def _tone_energy(samples, basis):
    # Both tones span an integer number of cycles per window.
    return 2 * sum(math.fsum(x*y for x, y in zip(samples, axis))**2
                   for axis in basis) / WINDOW


def _interval_energies(samples):
    # Every full 10 ms interval, using exact rolling integer sums.
    width = CONTINUITY_WINDOW
    if len(samples) < width:
        return
    energy = sum(x*x for x in samples[:width])
    yield energy
    for end in range(width, len(samples)):
        incoming, outgoing = samples[end], samples[end-width]
        energy += incoming*incoming - outgoing*outgoing
        yield energy


def _has_weak_interval(samples):
    threshold = CONTINUITY_WINDOW * MIN_RMS**2
    return any(energy < threshold for energy in _interval_energies(samples))


def _has_short_leakage(intended, opposite):
    threshold = CONTINUITY_WINDOW * MIN_RMS**2
    return any(threshold <= energy < 100 * other
               for energy, other in zip(_interval_energies(intended),
                                        _interval_energies(opposite)))


def _has_short_off_tone(samples, hz):
    # A 10 ms interval need not span whole cycles (4.4 or 8.8 cycles here).
    # Fit the expected sinusoid with both sine and cosine, solving their
    # nonorthogonal two-column Gram matrix instead of assuming equal energies.
    width = CONTINUITY_WINDOW
    phase = [math.tau * hz * i / RATE for i in range(len(samples))]
    sine, cosine = [math.sin(x) for x in phase], [math.cos(x) for x in phase]
    products = (
        [x*x for x in sine], [x*x for x in cosine],
        [x*y for x, y in zip(sine, cosine)],
        [x*y for x, y in zip(samples, sine)],
        [x*y for x, y in zip(samples, cosine)],
    )
    sums = [math.fsum(values[:width]) for values in products]
    threshold = width * MIN_RMS**2
    for start, energy in enumerate(_interval_energies(samples)):
        if start:
            incoming, outgoing = start + width - 1, start - 1
            for i, values in enumerate(products):
                sums[i] += values[incoming] - values[outgoing]
        if energy < threshold:
            continue  # weak intervals use the independent continuity screen
        ss, cc, sc, ys, yc = sums
        determinant = ss*cc - sc*sc
        projected = (cc*ys*ys - 2*sc*ys*yc + ss*yc*yc) / determinant
        if projected < 0.8 * energy:
            return True
    return False


def measure(stream):
    data = stream.read(NBYTES + 45)
    if len(data) != NBYTES + 44 or data[:44] != _header():
        raise ValueError("expected canonical four-second stereo PCM")
    flags = set()
    rows = []
    for index, (side, hz) in enumerate(SLOTS):
        block = data[44 + index*RATE*4:44 + (index+1)*RATE*4]
        channels = tuple(zip(*struct.iter_unpack("<hh", block)))
        if any(min(c) == -32768 or max(c) == 32767 for c in channels):
            flags.add("rail_sample")
        ratios = []
        weak = off_tone = weak_subwindows = 0
        sliding_weak = _has_weak_interval(channels[side][WINDOW:RATE-WINDOW])
        if sliding_weak:
            flags.add("weak_or_absent")
        sliding_off_tone = _has_short_off_tone(channels[side][WINDOW:RATE-WINDOW], hz)
        if sliding_off_tone:
            flags.add("off_tone")
        sliding_leakage = False
        last_valid_end = None
        basis = _basis(hz)
        for start in range(WINDOW, RATE - WINDOW, WINDOW):
            intended = channels[side][start:start+WINDOW]
            opposite = channels[1-side][start:start+WINDOW]
            # A brief quiet gap can be hidden by good aggregate 100 ms
            # energy and tone-purity scores. Count independent 10 ms chunks
            # before excluding weak or off-tone windows from separation.
            for offset in range(0, WINDOW, CONTINUITY_WINDOW):
                short = intended[offset:offset+CONTINUITY_WINDOW]
                if sum(x*x for x in short) < CONTINUITY_WINDOW * MIN_RMS**2:
                    weak_subwindows += 1
                    flags.add("weak_or_absent")
            energy = sum(x*x for x in intended)
            other = sum(x*x for x in opposite)
            if energy < WINDOW * MIN_RMS**2:
                weak += 1
                flags.add("weak_or_absent")
                continue
            if _tone_energy(intended, basis) < 0.8 * energy:
                flags.add("off_tone")
                off_tone += 1
                continue
            # Include intervals crossing into this window only when the
            # preceding 100 ms window also passed strength and tone checks.
            if not sliding_leakage:
                first = start - (CONTINUITY_WINDOW - 1) if last_valid_end == start else start
                sliding_leakage = _has_short_leakage(
                    channels[side][first:start+WINDOW], channels[1-side][first:start+WINDOW])
                if sliding_leakage:
                    flags.add("leakage")
            last_valid_end = start + WINDOW
            if other:
                ratios.append(10 * math.log10(energy / other))
                if energy < 100 * other:
                    flags.add("leakage")
        rows.append({"side": "LR"[side], "hz": hz, "weak_windows": weak,
                     "leakage_10ms_sliding": sliding_leakage,
                     "weak_10ms_sliding": sliding_weak,
                     "off_tone_10ms_sliding": sliding_off_tone,
                     "weak_10ms_subwindows": weak_subwindows,
                     "off_tone_windows": off_tone, "valid_windows": 8 - weak - off_tone,
                     "finite_windows": len(ratios),
                     "worst_db": round(min(ratios), 3) if ratios else None})
    return {"physical_acceptance": "HOLD", "slots": rows, "flags": sorted(flags)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("generate", "measure"))
    args = parser.parse_args()
    if args.operation == "generate":
        if sys.stdout.isatty():
            parser.error("redirect binary output to a new local WAV file")
        sys.stdout.buffer.write(stimulus())
        return 0
    try:
        report = measure(sys.stdin.buffer)
    except (OSError, ValueError):
        print("Invalid probe input; expected canonical WAV", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2))
    return 1 if report["flags"] else 0


if __name__ == "__main__":
    sys.exit(main())
