#!/usr/bin/env python3
"""v6 full sound track (45.9 s). Narration: cloned lines (voice6/*_t.wav) + v1 lines; classroom scene from
classroom/classroom_sound.py; every effect synthesised (no Epidemic Sound files: those were licensed for v5 only).

usage (from tiktok/v6-source): python3 make_v6_audio.py out.wav
"""
import sys, json
import numpy as np, soundfile as sf
sys.path.insert(0, 'classroom')
import classroom_sound as cs
from classroom_sound import rng, SR, db, fade, lp, hp, whoosh, thump, scribble, noise, room

TOTAL = 45.9
CLASS0 = 4.90
NARR = [  # (file, start s)
    ('voice6/hook_t.wav', 0.00),
    ('voice6/anders_t.wav', 17.95),
    ('v1-material/voice/line_2.wav', 22.00),
    ('v1-material/voice/line_3.wav', 25.40),
    ('v1-material/voice/line_4.wav', 30.90),
    ('voice6/und_t.wav', 36.65), ('voice6/ab_t.wav', 37.10), ('voice6/bwar_t.wav', 38.50),
    ('voice6/github_t.wav', 40.00), ('voice6/profil_t.wav', 43.00), ('voice6/stern_t.wav', 44.20),
]
# sound-effect cues outside the classroom: (time, kind, gain dB). Filled from the scene builders' reports.
import glob
CUES = [c for f in sorted(glob.glob('rest/cues_*.json')) for c in json.load(open(f))]

def mono(path):
    x, sr = sf.read(path); x = x.mean(1) if x.ndim > 1 else x
    if sr != SR:
        from scipy.signal import resample_poly; from math import gcd
        g = gcd(SR, sr); x = resample_poly(x, SR // g, sr // g)
    return x

def active_rms(x):
    k = int(0.05 * SR); m = len(x) // k; r = np.sqrt((x[:m * k].reshape(m, k) ** 2).mean(1))
    return np.sqrt((r[r > 10 ** (-35 / 20)] ** 2).mean())

def pop():
    n = int(0.12 * SR); u = np.arange(n) / SR
    f = 900 * np.exp(-u / 0.03) + 300
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-u / 0.035)

def tick():
    n = int(0.04 * SR); return hp(noise(0.04), 2500) * np.exp(-np.arange(n) / SR / 0.006)

def typing():
    y = np.zeros(int(0.75 * SR))
    for k in range(9):
        i = int(k * 0.075 * SR); x = tick() * (0.6 + 0.4 * rng.random()); y[i:i + len(x)] += x
    return y

def stamp():
    return thump(65, 0.5, 0.08, 0.9) + 0.5 * lp(noise(0.5), 1800) * np.exp(-np.arange(int(0.5 * SR)) / SR / 0.03)

def chime():
    n = int(1.2 * SR); u = np.arange(n) / SR
    return sum(np.sin(2 * np.pi * f * u) * np.exp(-u / (0.5 / k)) / k for k, f in enumerate((1318.5, 1975.5, 2637.0), 1))

def sweep_up(sec=0.5):
    w = whoosh(sec, 300, 6000); return w * np.linspace(0.2, 1, len(w)) ** 2

KIND = {
    'whoosh': lambda: whoosh(0.35, 400, 6000), 'whoosh_big': lambda: whoosh(0.55, 250, 7000),
    'wipe': lambda: lp(scribble(0.55, 300, 2500, 4.0), 3000), 'chalk': lambda: scribble(0.9, 2500, 8000, 9.0),
    'pop': pop, 'tick': tick, 'type': typing,
    'stamp': stamp, 'pen': lambda: scribble(0.5, 2000, 7000, 8.0), 'chime': chime, 'riser': sweep_up,
    'thump': lambda: thump(70, 0.4, 0.08, 0.5),
}

def bed(sec, bpm=96):
    """Soft synthesised pulse bed (A minor - F - C - G), kept far under the voice."""
    out = np.zeros(int(sec * SR)); beat = 60 / bpm
    chords = [(220.0, 261.6, 329.6), (174.6, 220.0, 261.6), (196.0, 261.6, 329.6), (196.0, 246.9, 293.7)]
    t = 0.0; k = 0
    while t < sec:
        ch = chords[(k // 4) % 4]; n = int(beat * 0.9 * SR); u = np.arange(n) / SR
        note = sum(np.sin(2 * np.pi * f * u) + 0.3 * np.sin(4 * np.pi * f * u) for f in ch) / 3 * np.exp(-u / 0.22)
        i = int(t * SR); j = min(len(out), i + n); out[i:j] += note[:j - i] * (1.0 if k % 2 == 0 else 0.6)
        if k % 4 == 0:  # low root
            m = int(beat * 3.5 * SR); v = np.arange(m) / SR
            r = np.sin(2 * np.pi * ch[0] / 2 * v) * np.exp(-v / 0.9); j = min(len(out), i + m); out[i:j] += 0.8 * r[:j - i]
        t += beat; k += 1
    return lp(out, 3500)

def build():
    out = np.zeros((int((TOTAL + 2) * SR), 2))
    def put(x, t, g=0.0):
        if x.ndim == 1: x = np.stack([x, x], 1)
        i = int(round(t * SR)); j = min(len(out), i + len(x)); out[i:j] += x[:j - i] * db(g)
    v4 = cs.load('ton/v4_ton.m4a'); teacher = cs.load('teacher.wav')
    target = active_rms(v4[int(cs.HOOK_V4 * SR):int((cs.HOOK_V4 + 3.28) * SR)].mean(1))
    for f, t in NARR:
        x = hp(mono(f), 80); x = x * target / active_rms(x)
        put(fade(x, 0.005, 0.03), t)
    put(cs.track(v4, teacher), CLASS0)
    b = bed(TOTAL)
    gate = np.ones(len(b)); a, z = int((CLASS0 - 0.3) * SR), int((CLASS0 + 13.0 + 0.2) * SR)
    gate[a:z] = 0; gate = lp(gate, 3)                                 # no bed in the classroom
    gate[int((38.40) * SR):int(38.50 * SR)] *= np.linspace(1, 0.2, int(0.1 * SR))   # dip before the reveal
    gate[int(38.50 * SR):int(39.0 * SR)] *= 0.2
    put(b * gate[:len(b)], 0.0, -31)
    for t, kind, g in CUES: put(KIND[kind](), t, g)
    y = out[:int(TOTAL * SR)]
    n = int(0.25 * SR); y[-n:] *= np.linspace(1, 0.6, n)[:, None]    # soften the loop seam
    return y

if __name__ == '__main__':
    y = build()
    print('peak', round(20 * np.log10(np.abs(y).max()), 2), 'dB')
    sf.write(sys.argv[1], (y / max(1.0, np.abs(y).max() / 0.89)).astype(np.float32), SR)
