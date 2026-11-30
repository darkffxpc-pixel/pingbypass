#!/usr/bin/env python3
"""
Synthesizes the client's UI sounds from scratch (pure stdlib, no samples).

    python3 tools/ui-sounds/generate.py OUT_DIR

writes OUT_DIR/<pack>/<sound>.wav (mono, 16-bit, 44.1 kHz). tools/ui-sounds/build.sh turns them into the
OGG Vorbis files under src/main/resources/assets/euclient/sounds/ui/. Every sound is deterministic (seeded noise),
so regenerating gives the same files unless a recipe below changes.
"""
import math
import os
import random
import struct
import sys
import wave

SR = 44100
TAU = 2.0 * math.pi


# ---------------------------------------------------------------- building blocks

def silence(seconds):
    return [0.0] * int(seconds * SR)


def mix(dst, src, at=0.0, gain=1.0):
    """Adds src into dst starting at `at` seconds, growing dst if needed."""
    start = int(at * SR)
    end = start + len(src)
    if end > len(dst):
        dst.extend([0.0] * (end - len(dst)))
    for i, v in enumerate(src):
        dst[start + i] += v * gain
    return dst


def env(n, attack=0.002, tau=0.05, hold=0.0):
    """Linear attack, optional hold, then exponential decay with time constant tau."""
    a = max(1, int(attack * SR))
    h = int(hold * SR)
    out = []
    for i in range(n):
        if i < a:
            out.append(math.sin(0.5 * math.pi * i / a) ** 2)
        elif i < a + h:
            out.append(1.0)
        else:
            out.append(math.exp(-(i - a - h) / (tau * SR)))
    # Every voice ends at exactly zero, a truncated decay would click
    tail = min(n, int(0.008 * SR))
    for i in range(tail):
        out[n - 1 - i] *= math.sin(0.5 * math.pi * i / tail) ** 2
    return out


def swell(n, peak=0.5):
    """Rises to 1 at `peak` (fraction of the length) and falls back to 0, both as smooth sine curves."""
    p = max(1, int(n * peak))
    out = []
    for i in range(n):
        if i < p:
            out.append(math.sin(0.5 * math.pi * i / p) ** 2)
        else:
            out.append(math.cos(0.5 * math.pi * (i - p) / max(1, n - p)) ** 2)
    return out


def osc(freq, seconds, shape="sine", harmonics=7, phase=0.0):
    """Oscillator; freq is a number or a function of time in seconds. Square/saw are band-limited sums."""
    n = int(seconds * SR)
    out = []
    ph = phase
    for i in range(n):
        f = freq(i / SR) if callable(freq) else freq
        ph += TAU * f / SR
        if shape == "sine":
            v = math.sin(ph)
        elif shape == "triangle":
            v = 0.0
            for k in range(harmonics):
                m = 2 * k + 1
                if m * f >= SR / 2:
                    break
                v += ((-1) ** k) * math.sin(m * ph) / (m * m)
            v *= 8.0 / (math.pi ** 2)
        elif shape == "square":
            v = 0.0
            for k in range(harmonics):
                m = 2 * k + 1
                if m * f >= SR / 2:
                    break
                v += math.sin(m * ph) / m
            v *= 4.0 / math.pi
        else:
            raise ValueError(shape)
        out.append(v)
    return out


def fm(carrier, ratio, index, seconds, index_tau=0.03):
    """Two-operator FM; the modulation index decays exponentially, which gives the bright-to-pure bell attack."""
    n = int(seconds * SR)
    out = []
    pc = pm = 0.0
    for i in range(n):
        t = i / SR
        f = carrier(t) if callable(carrier) else carrier
        pm += TAU * f * ratio / SR
        pc += TAU * f / SR
        idx = index * math.exp(-t / index_tau)
        out.append(math.sin(pc + idx * math.sin(pm)))
    return out


def noise(seconds, seed):
    rng = random.Random(seed)
    return [rng.uniform(-1.0, 1.0) for _ in range(int(seconds * SR))]


def mul(a, b):
    return [x * y for x, y in zip(a, b)]


def scale(a, g):
    return [x * g for x in a]


def glide(f0, f1, seconds):
    """Exponential frequency sweep from f0 to f1 over `seconds`, then holds f1."""
    def f(t):
        x = min(1.0, t / seconds)
        return f0 * (f1 / f0) ** x
    return f


# ---------------------------------------------------------------- filters

def biquad(x, kind, cutoff, q=0.707):
    """RBJ biquad; cutoff may be a function of time (coefficients are refreshed every 32 samples)."""
    y = []
    x1 = x2 = y1 = y2 = 0.0
    b0 = b1 = b2 = a1 = a2 = 0.0
    for i, v in enumerate(x):
        if i % 32 == 0:
            fc = cutoff(i / SR) if callable(cutoff) else cutoff
            fc = min(max(fc, 20.0), SR * 0.45)
            w = TAU * fc / SR
            cw, sw = math.cos(w), math.sin(w)
            alpha = sw / (2.0 * q)
            if kind == "lp":
                b0, b1, b2 = (1 - cw) / 2, 1 - cw, (1 - cw) / 2
            elif kind == "hp":
                b0, b1, b2 = (1 + cw) / 2, -(1 + cw), (1 + cw) / 2
            elif kind == "bp":
                b0, b1, b2 = alpha, 0.0, -alpha
            else:
                raise ValueError(kind)
            a0 = 1 + alpha
            a1, a2 = -2 * cw / a0, (1 - alpha) / a0
            b0, b1, b2 = b0 / a0, b1 / a0, b2 / a0
        out = b0 * v + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
        x2, x1 = x1, v
        y2, y1 = y1, out
        y.append(out)
    return y


def reverb(x, wet=0.2, size=1.0, tail=0.25, damp=0.35):
    """Small Schroeder room: four damped combs into two allpasses, mixed under the dry signal."""
    x = x + [0.0] * int(tail * SR)
    combs = [(int(d * size * SR), fb) for d, fb in ((0.0297, 0.74), (0.0371, 0.72), (0.0411, 0.70), (0.0437, 0.68))]
    wet_sig = [0.0] * len(x)
    for delay, fb in combs:
        buf = [0.0] * delay
        idx = 0
        lp = 0.0
        for i, v in enumerate(x):
            out = buf[idx]
            lp = out * (1 - damp) + lp * damp
            buf[idx] = v + lp * fb
            idx = (idx + 1) % delay
            wet_sig[i] += out * 0.25
    for d, g in ((0.005, 0.7), (0.0017, 0.7)):
        delay = int(d * size * SR)
        buf = [0.0] * delay
        idx = 0
        out_sig = []
        for v in wet_sig:
            b = buf[idx]
            o = -g * v + b
            buf[idx] = v + g * o
            idx = (idx + 1) % delay
            out_sig.append(o)
        wet_sig = out_sig
    return [d + w * wet for d, w in zip(x, wet_sig)]


# ---------------------------------------------------------------- finishing

def finish(x, peak_db=-3.0, fade_in=0.0015, fade_out=0.008, floor_db=-62.0, max_len=0.4):
    """Removes DC, trims the silent tail (and caps the length), fades both ends (no clicks) and normalizes the peak."""
    x = biquad(x, "hp", 25.0)
    floor = 10 ** (floor_db / 20.0) * max(1e-9, max(abs(v) for v in x))
    end = len(x)
    while end > 1 and abs(x[end - 1]) < floor:
        end -= 1
    x = x[:min(end + int(0.004 * SR), int(max_len * SR))]
    n = len(x)
    fi, fo = max(1, int(fade_in * SR)), max(1, int(fade_out * SR))
    if end > n:
        fo = max(fo, int(0.06 * SR))
    for i in range(min(fi, n)):
        x[i] *= math.sin(0.5 * math.pi * i / fi) ** 2
    for i in range(min(fo, n)):
        x[n - 1 - i] *= math.sin(0.5 * math.pi * i / fo) ** 2
    peak = max(abs(v) for v in x) or 1.0
    g = 10 ** (peak_db / 20.0) / peak
    return [v * g for v in x]


def write_wav(path, x):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(b"".join(struct.pack("<h", int(max(-1.0, min(1.0, v)) * 32767)) for v in x))


# ---------------------------------------------------------------- instruments

def bell(f, seconds, tau, attack=0.002, bright=0.25):
    """Soft glassy bell: fundamental plus slightly inharmonic overtones that die faster."""
    n = int(seconds * SR)
    body = osc(f, seconds)
    over = osc(f * 2.0, seconds)
    shimmer = osc(f * 3.01, seconds)
    e1 = env(n, attack, tau)
    e2 = env(n, attack, tau * 0.45)
    e3 = env(n, attack, tau * 0.25)
    return [b * a + o * bright * c + s * bright * 0.35 * d for b, o, s, a, c, d in zip(body, over, shimmer, e1, e2, e3)]


def fm_bell(f, seconds, tau, ratio=1.4, index=2.0, index_tau=0.04, attack=0.0015):
    n = int(seconds * SR)
    return mul(fm(f, ratio, index, seconds, index_tau), env(n, attack, tau))


def pluck(f, seconds, tau, shape="square", harmonics=5, lp=None, attack=0.001):
    n = int(seconds * SR)
    x = mul(osc(f, seconds, shape, harmonics), env(n, attack, tau))
    return biquad(x, "lp", lp) if lp else x


def transient(seconds, seed, hp=None, lp=None, tau=0.002):
    n = int(seconds * SR)
    x = mul(noise(seconds, seed), env(n, 0.0003, tau))
    if hp:
        x = biquad(x, "hp", hp)
    if lp:
        x = biquad(x, "lp", lp)
    return x


def whoosh(seconds, f0, f1, seed, q=1.2, peak=0.55, lp=None):
    n = int(seconds * SR)
    x = biquad(noise(seconds, seed), "bp", glide(f0, f1, seconds), q)
    if lp:
        x = biquad(x, "lp", lp)
    return mul(x, swell(n, peak))


# ---------------------------------------------------------------- packs

def soft():
    """Warm and rounded: sine bells, filtered air, a little room."""
    s = {}

    x = mul(osc(glide(1250, 900, 0.025), 0.07), env(int(0.07 * SR), 0.001, 0.012))
    mix(x, mul(osc(2500, 0.07), env(int(0.07 * SR), 0.001, 0.006)), gain=0.15)
    mix(x, transient(0.006, 11, lp=3000), gain=0.12)
    s["click"] = finish(x, -3.5)

    x = bell(784.0, 0.3, 0.06)
    mix(x, bell(1174.7, 0.3, 0.075), at=0.055)
    s["toggle_on"] = finish(reverb(biquad(x, "lp", 5000), 0.16, 0.6, 0.15), -3.0)

    x = bell(1174.7, 0.3, 0.05)
    mix(x, bell(784.0, 0.3, 0.065), at=0.055, gain=0.9)
    s["toggle_off"] = finish(reverb(biquad(x, "lp", 4200), 0.16, 0.6, 0.15), -4.0)

    x = whoosh(0.3, 350, 2200, 21, 1.4, 0.6, lp=4500)
    n = int(0.3 * SR)
    mix(x, mul(osc(glide(300, 600, 0.3), 0.3), swell(n, 0.6)), gain=0.18)
    mix(x, bell(1568.0, 0.2, 0.05, bright=0.15), at=0.17, gain=0.22)
    s["gui_open"] = finish(reverb(x, 0.2, 0.8, 0.2), -4.0)

    x = whoosh(0.24, 2000, 300, 22, 1.4, 0.35, lp=4500)
    n = int(0.24 * SR)
    mix(x, mul(osc(glide(520, 260, 0.24), 0.24), swell(n, 0.35)), gain=0.18)
    s["gui_close"] = finish(reverb(x, 0.18, 0.8, 0.15), -4.5)

    x = mul(osc(2600, 0.025), env(int(0.025 * SR), 0.0005, 0.004))
    mix(x, mul(osc(5200, 0.025), env(int(0.025 * SR), 0.0005, 0.002)), gain=0.12)
    s["slider_tick"] = finish(x, -9.0, fade_out=0.004)

    x = mul(osc(3200, 0.016), env(int(0.016 * SR), 0.0006, 0.0025))
    s["hover"] = finish(x, -18.0, fade_out=0.003)

    x = fm_bell(1318.5, 0.55, 0.17, 1.4, 1.6, 0.05)
    mix(x, fm_bell(1760.0, 0.55, 0.2, 1.4, 1.4, 0.05), at=0.09, gain=0.85)
    s["notify"] = finish(reverb(biquad(x, "lp", 6500), 0.24, 1.0, 0.3), -3.0, max_len=0.8)

    n = int(0.2 * SR)
    x = mul(osc(glide(520, 180, 0.07), 0.2), env(n, 0.001, 0.035))
    mix(x, mul(osc(glide(1040, 360, 0.07), 0.2), env(n, 0.001, 0.02)), gain=0.3)
    mix(x, transient(0.004, 31, lp=4000), gain=0.15)
    mix(x, bell(2093.0, 0.15, 0.03, bright=0.1), at=0.035, gain=0.12)
    s["pop"] = finish(reverb(x, 0.12, 0.5, 0.1), -3.0, max_len=0.6)

    n = int(0.1 * SR)
    x = mul(osc(1450, 0.1), env(n, 0.0008, 0.018))
    mix(x, mul(osc(2900, 0.1), env(n, 0.0008, 0.008)), gain=0.25)
    mix(x, transient(0.012, 41, hp=1800, lp=6000, tau=0.004), gain=0.35)
    s["hit"] = finish(x, -3.0)

    x = []
    for i, f in enumerate((1046.5, 1318.5, 1568.0, 2093.0)):
        last = i == 3
        mix(x, bell(f, 0.6 if last else 0.3, 0.3 if last else 0.12, bright=0.2), at=0.06 * i, gain=1.0 if last else 0.85)
    s["kill"] = finish(reverb(biquad(x, "lp", 7000), 0.25, 1.0, 0.3), -3.0, max_len=0.8)
    return s


def crisp():
    """Bright and tight: band-limited squares, FM plucks, fast transients."""
    s = {}

    x = pluck(2000, 0.04, 0.006, harmonics=3)
    mix(x, transient(0.003, 12, hp=3000, tau=0.0008), gain=0.3)
    s["click"] = finish(x, -4.0, fade_out=0.005)

    x = fm_bell(1320.0, 0.16, 0.035, 2.0, 3.0, 0.012, 0.0008)
    mix(x, fm_bell(1980.0, 0.18, 0.045, 2.0, 3.0, 0.012, 0.0008), at=0.04)
    s["toggle_on"] = finish(reverb(x, 0.08, 0.4, 0.08), -3.5)

    x = fm_bell(1320.0, 0.16, 0.03, 2.0, 2.5, 0.012, 0.0008)
    mix(x, fm_bell(880.0, 0.18, 0.04, 2.0, 2.5, 0.012, 0.0008), at=0.04)
    s["toggle_off"] = finish(reverb(x, 0.08, 0.4, 0.08), -4.5)

    x = whoosh(0.15, 1000, 6000, 23, 2.0, 0.75)
    mix(x, pluck(880, 0.08, 0.02, harmonics=4, lp=5000), at=0.06, gain=0.12)
    mix(x, pluck(1320, 0.08, 0.025, harmonics=4, lp=5000), at=0.11, gain=0.12)
    s["gui_open"] = finish(reverb(x, 0.1, 0.5, 0.1), -4.5)

    x = whoosh(0.13, 6000, 1000, 24, 2.0, 0.3)
    mix(x, pluck(1320, 0.07, 0.018, harmonics=4, lp=5000), at=0.0, gain=0.1)
    mix(x, pluck(880, 0.08, 0.022, harmonics=4, lp=5000), at=0.05, gain=0.1)
    s["gui_close"] = finish(reverb(x, 0.1, 0.5, 0.1), -5.0)

    x = pluck(4000, 0.015, 0.002, harmonics=3)
    s["slider_tick"] = finish(x, -11.0, fade_out=0.003)

    x = mul(osc(5000, 0.01), env(int(0.01 * SR), 0.0004, 0.0015))
    s["hover"] = finish(x, -20.0, fade_out=0.002)

    x = pluck(1568.0, 0.18, 0.05, "triangle", 6)
    mix(x, fm_bell(1568.0, 0.18, 0.04, 3.0, 1.2, 0.01), gain=0.25)
    mix(x, pluck(2093.0, 0.3, 0.09, "triangle", 6), at=0.08)
    mix(x, fm_bell(2093.0, 0.3, 0.06, 3.0, 1.2, 0.01), at=0.08, gain=0.25)
    s["notify"] = finish(reverb(x, 0.12, 0.6, 0.2), -3.0, max_len=0.8)

    n = int(0.12 * SR)
    x = mul(fm(glide(1600, 400, 0.06), 1.5, 2.0, 0.12, 0.02), env(n, 0.0006, 0.03))
    mix(x, transient(0.003, 32, hp=2500, tau=0.0007), gain=0.25)
    s["pop"] = finish(x, -3.0)

    n = int(0.07 * SR)
    x = mul(osc(2700, 0.07), env(n, 0.0004, 0.01))
    mix(x, mul(osc(5400, 0.07), env(n, 0.0004, 0.005)), gain=0.4)
    mix(x, transient(0.008, 42, hp=3000, tau=0.0025), gain=0.45)
    s["hit"] = finish(x, -3.0, fade_out=0.005)

    x = []
    for i, f in enumerate((1568.0, 2093.0, 2637.0, 3136.0)):
        last = i == 3
        mix(x, pluck(f, 0.4 if last else 0.15, 0.2 if last else 0.07, "triangle", 5), at=0.045 * i, gain=0.9)
        mix(x, fm_bell(f, 0.4 if last else 0.15, 0.12 if last else 0.04, 2.0, 1.0, 0.01), at=0.045 * i, gain=0.2)
    s["kill"] = finish(reverb(x, 0.15, 0.7, 0.2), -3.0, max_len=0.8)
    return s


PACKS = {"soft": soft, "crisp": crisp}

if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "out"
    for pack, build in PACKS.items():
        for name, data in build().items():
            path = os.path.join(out, pack, name + ".wav")
            write_wav(path, data)
            print(f"{pack}/{name}: {len(data) / SR:.3f}s peak {20 * math.log10(max(abs(v) for v in data)):.1f} dBFS")
