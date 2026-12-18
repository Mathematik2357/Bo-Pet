"""Generate approved character effects. Default to Hatsune for compatibility."""
from array import array
from math import cos, exp, pi, sin, tau
from pathlib import Path
import argparse
from struct import pack
from math import sqrt
import sys
import wave


SAMPLE_RATE = 44_100
PCM_MAX = 32_767
CLICK_PEAK = 0.3640231068949056
DROP_PEAK = 0.385
CLICK_GAIN_DB = 2.8
DROP_GAIN_DB = -2.8
SOUNDS_DIR = Path(__file__).resolve().parents[1] / "assets" / "hatsune" / "sounds"


def smoothstep(value):
    value = max(0.0, min(value, 1.0))
    return value * value * (3.0 - 2.0 * value)


def voice(duration, start_hz, end_hz, attack, decay, release_at, partials):
    sample_count = round(duration * SAMPLE_RATE)
    phase = 0.0
    samples = []
    for index in range(sample_count):
        elapsed = index / SAMPLE_RATE
        progress = index / (sample_count - 1)
        frequency = start_hz + (end_hz - start_hz) * smoothstep(progress)
        phase += tau * frequency / SAMPLE_RATE
        attack_gain = smoothstep(elapsed / attack)
        release_progress = max(0.0, (progress - release_at) / (1.0 - release_at))
        release_gain = (1.0 + cos(pi * release_progress)) / 2.0
        tone = sum(amplitude * sin(phase * ratio + offset)
                   for ratio, amplitude, offset in partials)
        samples.append(attack_gain * exp(-elapsed / decay) * release_gain * tone)
    return samples


def bubble_click():
    return voice(
        0.079, 735.0, 1240.0, 0.021, 0.069, 0.45,
        ((1.0, 1.0, 0.0), (2.0, 0.105, 0.36), (3.0, 0.028, -0.50)),
    )


def soft_landing():
    body = voice(
        0.142, 650.0, 408.0, 0.026, 0.080, 0.44,
        ((1.0, 1.0, 0.0), (2.0, 0.096, 0.36), (3.0, 0.022, -0.55)),
    )
    rebound = voice(
        0.048, 438.0, 620.0, 0.012, 0.033, 0.40,
        ((1.0, 1.0, 0.0), (2.0, 0.072, 0.33)),
    )
    offset = round(0.094 * SAMPLE_RATE)
    for index, sample in enumerate(rebound, offset):
        body[index] += sample * 0.22
    return body


def write_wave(path, samples, peak_fraction, gain_db):
    reference_gain = peak_fraction * PCM_MAX / max(map(abs, samples))
    balance_gain = 10 ** (gain_db / 20)
    # Apply the approved balance to the original quantized PCM samples.
    pcm = array("h", (round(round(sample * reference_gain) * balance_gain) for sample in samples))
    if sys.byteorder != "little":
        pcm.byteswap()
    with wave.open(str(path), "wb") as stream:
        stream.setnchannels(1)
        stream.setsampwidth(2)
        stream.setframerate(SAMPLE_RATE)
        stream.writeframes(pcm.tobytes())


def generate(output_dir=SOUNDS_DIR):
    output_dir.mkdir(parents=True, exist_ok=True)
    write_wave(output_dir / "click.wav", bubble_click(), CLICK_PEAK, CLICK_GAIN_DB)
    write_wave(output_dir / "drop.wav", soft_landing(), DROP_PEAK, DROP_GAIN_DB)


def chime(length_ms, start, end, glide_ms, rise_ms, decay_ms, fade_ms, modes):
    """Each partial has a frequency ratio, strength, phase and extra damping."""
    count = round(SAMPLE_RATE * length_ms / 1000)
    phase = 0.0
    sound = []
    for i in range(count):
        t = i * 1000 / SAMPLE_RATE
        left = (count - 1 - i) * 1000 / SAMPLE_RATE
        hz = start + (end - start) * smoothstep(t / glide_ms)
        gain = smoothstep(t / rise_ms) * exp(-t / decay_ms)
        gain *= (1 - cos(pi * min(1, left / fade_ms))) / 2
        sound.append(gain * sum(amp * exp(-damping * t / decay_ms)
                                * sin(phase * ratio + offset)
                                for ratio, amp, offset, damping in modes))
        phase += tau * hz / SAMPLE_RATE
    return sound


def click(note, length):
    # A soft pitch scoop into G5 or B5. The metallic overtones fade first.
    return chime(length, note * 0.876, note, 35, 19, 86, 39, (
        (1, 1, 0, 0), (2.012, .148, .48, .67),
        (2.72, .085, -.62, 1.55), (4.09, .035, .2, 2.45)))


def landing():
    body = chime(144, 665, 392, 103, 26, 81, 75, (
        (1, 1, 0, 0), (2.01, .11, .32, .6), (2.72, .053, -.3, 1.3)))
    tip = chime(52, 411, 587.33, 40, 14, 41, 29, (
        (1, 1, 0, 0), (2.012, .12, .48, .65), (2.72, .05, -.62, 1.5)))
    for index, value in enumerate(tip, len(body) - len(tip)):
        body[index] += .265 * value
    return body


def pcm(samples, target_db, ceiling):
    rms = sqrt(sum(x * x for x in samples) / len(samples))
    factor = min(10 ** (target_db / 20) / rms, ceiling / max(map(abs, samples)))
    return [round(32768 * factor * x) for x in samples]


def hutao_effects():
    return {
        "click_1.wav": pcm(click(783.991, 96), -14.35, .473),
        "click_2.wav": pcm(click(987.767, 94), -14.55, .473),
        "drop.wav": pcm(landing(), -19.6, .293),
    }


def generate_hutao(output_dir):
    output_dir.mkdir(parents=True, exist_ok=True)
    for name, samples in hutao_effects().items():
        with wave.open(str(output_dir / name), "wb") as out:
            out.setparams((1, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))
            out.writeframes(pack(f"<{len(samples)}h", *samples))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role", nargs="?", choices=("hatsune", "hutao"), default="hatsune")
    parser.add_argument("--output", type=Path, help="Override the destination sounds directory")
    args = parser.parse_args()
    render = generate_hutao if args.role == "hutao" else generate
    render(args.output or SOUNDS_DIR.parents[1] / args.role / "sounds")
