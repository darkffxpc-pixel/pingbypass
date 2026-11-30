#!/usr/bin/env python3
"""
Composes and synthesizes the built-in drift phonk loops of the DeathEffects phonk edit (pure stdlib, no samples).

    python3 tools/phonk/generate_music.py OUT_DIR

writes OUT_DIR/<track>.wav (mono, 16-bit, 44.1 kHz). tools/phonk/build.sh turns them into the OGG Vorbis files under
src/main/resources/assets/euclient/sounds/phonk/. Each track is exactly two bars of 4/4, so it loops on the beat;
the tails of the last notes wrap around to the start. The BPM of every track must match PhonkLibrary.BUILTIN_TRACKS.
Everything is deterministic (seeded noise).
"""
import math
import os
import random
import struct
import sys
import wave

SR = 44100
TAU = 2.0 * math.pi
STEPS = 32  # two bars of sixteenths


def note(semitones, base=440.0):
    """Frequency of the note `semitones` above A4 (negative goes down)."""
    return base * 2.0 ** (semitones / 12.0)


# ---------------------------------------------------------------- voices

def env(n, attack, tau):
    out = []
    a = max(1, int(attack * SR))
    for i in range(n):
        out.append(i / a if i < a else math.exp(-(i - a) / (tau * SR)))
    return out


def cowbell(f, seconds=0.32):
    """808-style cowbell: two detuned pulse-ish tones (ratio ~1.48), band-passed, with a sharp clank on top."""
    n = int(seconds * SR)
    e_body = env(n, 0.001, 0.11)
    e_clank = env(n, 0.0005, 0.018)
    out = [0.0] * n
    p1 = p2 = 0.0
    lp = 0.0
    for i in range(n):
        p1 += f / SR
        p2 += f * 1.4817 / SR
        # Three odd harmonics are enough for the hollow 808 square character
        s1 = math.sin(TAU * p1) + math.sin(3 * TAU * p1) / 3 + math.sin(5 * TAU * p1) / 5
        s2 = math.sin(TAU * p2) + math.sin(3 * TAU * p2) / 3 + math.sin(5 * TAU * p2) / 5
        v = (s1 * 0.55 + s2 * 0.45) * (e_body[i] * 0.7 + e_clank[i] * 0.6)
        lp += (v - lp) * 0.55  # gentle low pass
        out[i] = lp
    # One-pole high pass removes the boom so the bell sits above the 808
    y = 0.0
    prev = 0.0
    for i in range(n):
        x = out[i]
        y = 0.97 * (y + x - prev)
        prev = x
        out[i] = y
    return out


def bass808(f0, f1, seconds, slide=0.08, drive=2.4):
    """Sine 808 that glides from f0 to f1, saturated so it is heard on small speakers."""
    n = int(seconds * SR)
    e = env(n, 0.002, 0.55)
    out = []
    ph = 0.0
    for i in range(n):
        t = i / SR
        k = min(1.0, t / slide) if slide > 0 else 1.0
        f = f0 * (f1 / f0) ** k
        ph += TAU * f / SR
        v = math.sin(ph) * e[i]
        out.append(math.tanh(drive * v) / math.tanh(drive))
    # End at zero
    tail = min(n, int(0.01 * SR))
    for i in range(tail):
        out[n - 1 - i] *= i / tail
    return out


def kick(seconds=0.35):
    n = int(seconds * SR)
    e = env(n, 0.0005, 0.12)
    out = []
    ph = 0.0
    for i in range(n):
        t = i / SR
        f = 48.0 + 130.0 * math.exp(-t / 0.03)
        ph += TAU * f / SR
        out.append(math.tanh(3.0 * math.sin(ph) * e[i]) * 0.9)
    return out


def noise(n, seed):
    rng = random.Random(seed)
    return [rng.uniform(-1.0, 1.0) for _ in range(n)]


def highpass(x, a=0.85):
    out = []
    y = prev = 0.0
    for v in x:
        y = a * (y + v - prev)
        prev = v
        out.append(y)
    return out


def snare(seed, seconds=0.25):
    n = int(seconds * SR)
    e_noise = env(n, 0.0008, 0.07)
    e_tone = env(n, 0.0008, 0.04)
    hiss = highpass(noise(n, seed), 0.7)
    out = []
    ph = 0.0
    for i in range(n):
        ph += TAU * (185.0 + 60.0 * math.exp(-i / (0.01 * SR))) / SR
        out.append(hiss[i] * e_noise[i] * 0.8 + math.sin(ph) * e_tone[i] * 0.6)
    return out


def clap(seed, seconds=0.22):
    """Three quick noise slaps, then a short tail."""
    n = int(seconds * SR)
    hiss = highpass(noise(n, seed), 0.6)
    out = [0.0] * n
    for i in range(n):
        t = i / SR
        g = 0.0
        for start in (0.0, 0.011, 0.022):
            if t >= start:
                g = max(g, math.exp(-(t - start) / 0.006))
        g = max(g, 0.5 * math.exp(-max(0.0, t - 0.022) / 0.06) if t >= 0.022 else 0.0)
        out[i] = hiss[i] * g
    return out


def hat(seed, open_=False):
    seconds = 0.2 if open_ else 0.05
    n = int(seconds * SR)
    e = env(n, 0.0003, 0.06 if open_ else 0.011)
    hiss = highpass(highpass(noise(n, seed), 0.5), 0.5)
    return [hiss[i] * e[i] for i in range(n)]


# ---------------------------------------------------------------- arrangement

def mix_loop(dst, src, at, gain):
    """Adds src into the loop at sample `at`; whatever runs past the end wraps to the start."""
    n = len(dst)
    for i, v in enumerate(src):
        dst[(at + i) % n] += v * gain


def render(track):
    bpm = track["bpm"]
    step = 60.0 / bpm / 4.0
    length = int(round(STEPS * step * SR))
    out = [0.0] * length
    root = track["root"]  # semitones from A4 for the 808; the cowbell plays two octaves up
    seed = track["seed"]

    def at(s):
        return int(round(s * step * SR))

    for s, semis in track["bell"]:
        mix_loop(out, cowbell(note(root + 24 + semis)), at(s), 0.34)

    previous = note(root - 12)
    bass = track["bass"]
    for idx, (s, semis, length_steps) in enumerate(bass):
        f = note(root - 12 + semis)
        mix_loop(out, bass808(previous, f, length_steps * step, slide=0.07 if previous != f else 0.0), at(s), 0.55)
        previous = f

    for s in track["kick"]:
        mix_loop(out, kick(), at(s), 0.75)
    for i, s in enumerate(track["snare"]):
        mix_loop(out, snare(seed + i), at(s), 0.42)
        mix_loop(out, clap(seed + 50 + i), at(s), 0.3)
    for i, s in enumerate(track["hats"]):
        open_ = s in track.get("open", ())
        mix_loop(out, hat(seed + 100 + i, open_), at(s), 0.12 if open_ else 0.16)

    # Glue: soft clip the bus, then normalize to -1 dBFS
    out = [math.tanh(1.6 * v) for v in out]
    mean = sum(out) / len(out)
    out = [v - mean for v in out]
    peak = max(abs(v) for v in out) or 1.0
    g = 10 ** (-1.0 / 20) / peak
    return [v * g for v in out]


def eighths(skip=()):
    return [s for s in range(0, STEPS, 2) if s not in skip]


def roll(start, count, spacing):
    """Hat roll: `count` hits from step `start`, `spacing` steps apart (fractions give triplets and 32nds)."""
    return [start + i * spacing for i in range(count)]


# Half-time drift phonk: kick on 1, snare on 3, cowbell riff in sixteenths, sliding 808 under it; the last one is
# four on the floor.
# Melodies are minor pentatonic around the root (0, 3, 5, 7, 10, 12).
TRACKS = {
    "drift": {
        "bpm": 130.0, "root": -3, "seed": 11,  # F# minor
        "bell": [(0, 0), (3, 0), (6, 3), (8, 5), (10, 7), (12, 5), (14, 3),
                 (16, 0), (19, 0), (22, 3), (24, 7), (26, 10), (28, 7), (30, 5)],
        "bass": [(0, 0, 12), (12, 3, 4), (16, 0, 8), (24, -2, 8)],
        "kick": [0, 12, 16, 28], "snare": [8, 24],
        "hats": eighths() + roll(28, 6, 2 / 3), "open": (),
    },
    "cowbell": {
        "bpm": 140.0, "root": -5, "seed": 23,  # E minor
        "bell": [(0, 12), (2, 10), (4, 7), (6, 10), (7, 7), (8, 5), (10, 3), (12, 5), (14, 7),
                 (16, 12), (18, 10), (20, 7), (22, 10), (23, 12), (24, 15), (26, 12), (28, 10), (30, 7)],
        "bass": [(0, 0, 8), (8, 5, 4), (12, 3, 4), (16, 0, 8), (24, 7, 4), (28, -2, 4)],
        "kick": [0, 6, 16, 22], "snare": [8, 24],
        "hats": eighths() + roll(12, 4, 0.5) + roll(28, 8, 0.5), "open": (6, 22),
    },
    "midnight": {
        "bpm": 120.0, "root": -7, "seed": 37,  # D minor
        "bell": [(0, 0), (2, 0), (4, 3), (6, 0), (8, 7), (11, 5), (14, 3),
                 (16, 0), (18, 0), (20, 3), (22, 5), (24, 10), (27, 7), (30, 3)],
        "bass": [(0, 0, 12), (12, -5, 4), (16, 0, 8), (24, 3, 4), (28, -2, 4)],
        "kick": [0, 3, 16, 19, 30], "snare": [8, 24],
        "hats": eighths() + roll(14, 3, 2 / 3) + roll(30, 3, 2 / 3), "open": (4, 20),
    },
    "overdrive": {
        "bpm": 150.0, "root": -2, "seed": 53,  # G minor
        "bell": [(s, semis) for s, semis in zip(range(0, 32, 2), [0, 3, 7, 3, 10, 7, 3, 7, 0, 3, 7, 12, 10, 7, 5, 3])],
        "bass": [(0, 0, 6), (6, 3, 2), (8, 0, 8), (16, 0, 6), (22, 5, 2), (24, 7, 4), (28, 10, 4)],
        "kick": list(range(0, STEPS, 4)), "snare": [4, 12, 20, 28],  # four on the floor
        "hats": [s for s in range(STEPS)], "open": (),
    },
}


def write_wav(path, x):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(b"".join(struct.pack("<h", max(-32767, min(32767, int(round(v * 32767))))) for v in x))


if __name__ == "__main__":
    out_dir = sys.argv[1] if len(sys.argv) > 1 else "out"
    for name, track in TRACKS.items():
        data = render(track)
        write_wav(os.path.join(out_dir, name + ".wav"), data)
        print(f"{name}: {track['bpm']:.0f} BPM, {len(data) / SR:.3f}s")
