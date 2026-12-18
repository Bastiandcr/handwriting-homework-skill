#!/usr/bin/env python3
"""v6 classroom sound (13.0 s, scene-local time). All effects are synthesised here (the Epidemic Sound effects of v5
were licensed for v5 only). Narrator and teacher come from the finished v4 sound and teacher.wav.

usage: classroom_sound.py <v4_ton.m4a> <teacher.wav> <out.wav>
As a module: track(v4, teacher) -> stereo float array, 13.0 s at SR.
"""
import subprocess, sys
import numpy as np, soundfile as sf
from scipy.signal import butter, sosfilt, fftconvolve

SR = 48000
LEN = 13.0
HOOK_V4 = 269 / 30          # the narrator's classroom line starts here in v4's sound
rng = np.random.default_rng(5)

def load(path):
    x = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-'], capture_output=True, check=True).stdout
    return np.frombuffer(x, np.float32).reshape(-1, 2).astype(np.float64)
def bp(x, lo, hi, o=4): return sosfilt(butter(o, [lo, hi], 'band', fs=SR, output='sos'), x)
def lp(x, f, o=4): return sosfilt(butter(o, f, 'low', fs=SR, output='sos'), x)
def hp(x, f, o=2): return sosfilt(butter(o, f, 'high', fs=SR, output='sos'), x)
def db(g): return 10 ** (g / 20)
def fade(x, a=0.01, b=0.01):
    x = x.copy(); na, nb = int(a * SR), int(b * SR)
    if na: x[:na] *= np.linspace(0, 1, na)[:, None] if x.ndim == 2 else np.linspace(0, 1, na)
    if nb: x[-nb:] *= np.linspace(1, 0, nb)[:, None] if x.ndim == 2 else np.linspace(1, 0, nb)
    return x

# ---------------------------------------------------------------- synthesised effects (from v5 make_audio.py)
def noise(sec): return rng.standard_normal(int(sec * SR))
def env_exp(n, tau): return np.exp(-np.arange(n) / SR / tau)
# small room reverb: decaying filtered noise impulse
IR = lp(noise(0.9), 5000) * env_exp(int(0.9 * SR), 0.16); IR[0] = 0; IR /= np.abs(IR).sum() / 9
def room(x, wet=0.25):
    y = fftconvolve(x, IR)[:len(x) + len(IR) - 1]; z = np.zeros(len(y)); z[:len(x)] = x
    return z + wet * y
def whoosh(sec, lo=300, hi=4000):
    n = int(sec * SR); x = noise(sec); y = np.zeros(n); seg = 480
    for k in range(0, n, seg):
        f = lo + (hi - lo) * np.sin(np.pi * k / n) ** 2
        y[k:k + seg] = bp(x[max(0, k - 2000):k + seg], f * .6, min(f * 1.6, 20000), 2)[-len(y[k:k + seg]):]
    return y * np.sin(np.pi * np.arange(n) / n) ** 2 / (np.abs(y).max() + 1e-9)
def thump(f=70, sec=0.5, tau=0.12, click=0.3):
    n = int(sec * SR); u = np.arange(n) / SR; ph = 2 * np.pi * np.cumsum(f * (1 + 1.2 * np.exp(-u / 0.03))) / SR
    return np.sin(ph) * np.exp(-u / tau) + click * lp(noise(sec), 2000) * np.exp(-u / 0.01)
def heel(intensity=1.0):
    n = int(0.25 * SR); u = np.arange(n) / SR
    tick = bp(noise(0.25), 1800, 7000) * np.exp(-u / 0.006)
    knock = np.sin(2 * np.pi * 190 * u) * np.exp(-u / 0.03) + 0.5 * np.sin(2 * np.pi * 410 * u) * np.exp(-u / 0.018)
    y = 0.9 * tick + 0.7 * knock * intensity
    return room(y / np.abs(y).max(), 0.35)
def clock(tock=False):
    n = int(0.06 * SR); u = np.arange(n) / SR
    f = 2300 if not tock else 1750
    y = np.sin(2 * np.pi * f * u) * np.exp(-u / 0.004) + 0.6 * bp(noise(0.06), 3000, 9000) * np.exp(-u / 0.002) + 0.4 * np.sin(2 * np.pi * 900 * u) * np.exp(-u / 0.008)
    return room(y / np.abs(y).max(), 0.3)
def heartbeat():
    def beat(f, tau): n = int(0.3 * SR); u = np.arange(n) / SR; return np.sin(2 * np.pi * f * u * (1 + 0.6 * np.exp(-u / 0.02))) * np.exp(-u / tau)
    y = np.zeros(int(0.6 * SR)); a = beat(52, 0.07); b = beat(46, 0.09) * 0.7
    y[:len(a)] += a; k = int(0.23 * SR); y[k:k + len(b)] += b
    return lp(y, 180)
def boom(sec=2.2):
    n = int(sec * SR); u = np.arange(n) / SR
    f = 30 + 55 * np.exp(-u / 0.12)
    y = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-u / 0.7)
    y += 0.5 * lp(noise(sec), 400) * np.exp(-u / 0.25) + 0.25 * bp(noise(sec), 400, 3000) * np.exp(-u / 0.05)
    return y / np.abs(y).max()
def slap():
    n = int(0.4 * SR); u = np.arange(n) / SR
    y = 0.8 * bp(noise(0.4), 500, 7000) * np.exp(-u / 0.03) + 0.9 * np.sin(2 * np.pi * 85 * u) * np.exp(-u / 0.06)
    return room(y / np.abs(y).max(), 0.4)
def scribble(sec, lo, hi, rate, grit=0.0):
    x = bp(noise(sec), lo, hi); n = len(x); u = np.arange(n) / SR
    am = 0.55 + 0.45 * np.sin(2 * np.pi * rate * u + rng.uniform(0, 6) + 1.5 * np.sin(2 * np.pi * 1.7 * u))
    am *= 0.75 + 0.25 * np.sin(2 * np.pi * rate * 2.3 * u)
    y = x * np.clip(am, 0, None)
    if grit: imp = (rng.random(n) < grit).astype(float) * rng.uniform(-1, 1, n); y += bp(imp, 2500, 9000) * 6 * np.clip(am, 0, None)
    y = y * np.minimum(1, np.minimum(u / 0.02, (u[-1] - u) / 0.04 + 1e-9))
    return y / (np.abs(y).max() + 1e-9)
def drone(sec):
    n = int(sec * SR); u = np.arange(n) / SR
    y = np.sin(2 * np.pi * 55 * u) + 0.5 * np.sin(2 * np.pi * 82.4 * u + 1) + 0.25 * np.sin(2 * np.pi * 110.3 * u)
    y += 0.6 * bp(noise(sec), 90, 420, 2) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.3 * u))
    return y / np.abs(y).max()
def walla(sec):
    """a quiet class murmur: many overlapping band-limited 'syllables'"""
    n = int(sec * SR); y = np.zeros(n)
    for v in range(14):
        f0 = rng.uniform(300, 1300); base = bp(noise(sec), f0 * 0.6, f0 * 2.2, 2)
        rate = rng.uniform(3.5, 6.0); u = np.arange(n) / SR
        am = np.clip(np.sin(2 * np.pi * rate * u + rng.uniform(0, 6)) + rng.uniform(-0.4, 0.3), 0, None) ** 1.5
        gate = (np.sin(2 * np.pi * rng.uniform(0.2, 0.5) * u + rng.uniform(0, 6)) > -0.2).astype(float)
        y += base * am * lp(gate, 8, 2) * rng.uniform(0.5, 1.0)
    return room(y / np.abs(y).max(), 0.6)[:n]
def gasp_synth(sec=1.2):
    """fallback 'uuuh': a group of voiced /u/ with a teasing rise-fall"""
    n = int(sec * SR); u = np.arange(n) / SR; y = np.zeros(n)
    for v in range(16):
        f0 = rng.uniform(170, 330) * (1 + 0.35 * np.sin(np.pi * np.clip((u - rng.uniform(0, .08)) / sec, 0, 1)) - 0.25 * (u / sec) ** 2)
        ph = 2 * np.pi * np.cumsum(f0 * (1 + 0.01 * np.sin(2 * np.pi * 5.5 * u))) / SR
        src = sum(np.sin(k * ph) / k for k in range(1, 18))
        voc = bp(src, 260, 420, 2) * 1.0 + bp(src, 700, 1000, 2) * 0.5 + bp(src, 2100, 2500, 2) * 0.12
        a = rng.uniform(0, .12); e = np.clip((u - a) / 0.12, 0, 1) * np.clip((sec - u) / 0.35, 0, 1)
        y += voc * e * rng.uniform(.6, 1)
    y += 0.25 * bp(noise(sec), 500, 5000) * np.clip(u / 0.1, 0, 1) * np.clip((sec - u) / 0.3, 0, 1)
    return room(y / np.abs(y).max(), 0.5)[:n]


# ---------------------------------------------------------------- the scene (times match classroom.html: SH, STEPS, SAY, SLAP, SIX)
STEPS = [3.95, 4.25, 4.55, 4.85, 5.15]
SAY_A, SAY_B = 6.75, 8.08
SLAP, SIX, WHIP = 5.55, 10.20, 9.00

def track(v4, teacher):
    out = np.zeros((int((LEN + 1) * SR), 2))
    def put(x, t, g=0.0, pan=0.0):
        if x.ndim == 1: x = np.stack([x * (1 - max(0, pan)), x * (1 + min(0, pan))], 1)
        i = int(round(t * SR)); j = min(len(out), i + len(x)); out[i:j] += x[:j - i] * db(g)
    narr = v4[int(HOOK_V4 * SR):int((HOOK_V4 + 3.28) * SR)].copy()
    put(fade(narr, 0.0, 0.06), 0.05)                                     # "Ein Schüler hat seine Hausaufgaben mit ChatGPT gemacht."
    put(whoosh(0.35, 500, 7000), 0.12, -27)                              # the printout drops in
    put(thump(80, 0.3, 0.05, 0.5), 1.30, -24)
    put(whoosh(0.40, 400, 6000), 1.80, -20)                              # push into the classroom
    put(fade(walla(2.2), 0.25, 0.7), 1.95, -13)                          # murmur, hushes when she starts to walk
    n = int(0.5 * SR); u = np.arange(n) / SR                             # glasses glint when she looks up (3.3)
    glint = sum(np.sin(2 * np.pi * f * u) for f in (3150, 4720, 6290)) * np.exp(-u / 0.12) * (0.6 + 0.4 * np.sin(2 * np.pi * 23 * u))
    put(room(glint / 3, 0.5), 3.30, -33)
    for k, t in enumerate(STEPS): put(heel(0.6 + 0.15 * k), t - 0.01, -25 + 2.5 * k, pan=0.15 - 0.03 * k)
    for k, t in enumerate(np.arange(4.05, 8.0, 0.5)): put(clock(k % 2 == 1), t, -23 + min(5, k * 0.6), pan=0.35)
    for t in np.arange(4.60, 7.95, 0.70): put(heartbeat(), t, -16 + 3 * (t - 4.6) / 3.4)
    d = drone(8.0 - 3.9); d *= np.linspace(0, 1, len(d)) ** 1.6; d[-int(0.02 * SR):] *= np.linspace(1, 0, int(0.02 * SR))
    put(d, 3.9, -19)                                                     # rising drone, cut dead at 8.0
    put(slap(), SLAP, -9); put(thump(60, 0.5, 0.09, 0.4), SLAP + 0.01, -16)
    tv = teacher.mean(1); tv = hp(tv, 90)
    def active_rms(x):
        k = int(0.05 * SR); m = len(x) // k; r = np.sqrt((x[:m * k].reshape(m, k) ** 2).mean(1)); return np.sqrt((r[r > 10 ** (-35 / 20)] ** 2).mean())
    g = active_rms(narr.mean(1)) / active_rms(tv[int(0.3 * SR):int(1.45 * SR)]) * db(1.5)
    put(room(fade(tv[int(0.30 * SR):int(1.50 * SR)], 0.01, 0.08) * g, 0.15), SAY_A - 0.05, 2)   # "Das ist nicht ..."
    put(room(fade(tv[int(3.70 * SR):int(4.68 * SR)], 0.01, 0.04) * g, 0.15), SAY_B - 0.05, 2)   # "... deine Handschrift."
    for k in range(3): put(lp(scribble(0.2, 1800, 6500, 3.0), 2500), 8.10 + 0.24 * k, -32)      # three circles round the e
    bm = boom()
    put(bm, WHIP, -5); put(whoosh(0.35, 600, 7000), WHIP - 0.03, -24); put(gasp_synth(1.3), WHIP, -14)   # BOOM, whip, "Ohhh"
    put(scribble(0.18, 1500, 6000, 6.0), SIX, -15)                       # the 6, slammed
    put(bm, SIX + 0.18, -3); put(thump(55, 0.6, 0.12, 0.6), SIX + 0.18, -11); put(slap(), SIX + 0.18, -16)
    put(scribble(0.6, 2000, 7000, 8.5), 10.75, -24)                      # "Ungenügend." written
    d2 = drone(2.4); d2 *= np.linspace(1, 0, len(d2)) ** 1.2; put(d2, SIX + 0.2, -23)
    rt = lp(np.cumsum(noise(11.0)) * 0.02, 900); rt = rt - lp(rt, 60); rt /= np.abs(rt).max()   # room tone
    rt[int((8.0 - 2.0) * SR):int((8.1 - 2.0) * SR)] *= 0.25
    put(fade(rt, 0.2, 0.5), 2.0, -50)
    return out[:int(LEN * SR)]

if __name__ == '__main__':
    y = track(load(sys.argv[1]), load(sys.argv[2]))
    print('peak', round(20 * np.log10(np.abs(y).max()), 2), 'dB')
    sf.write(sys.argv[3], (y / max(1.0, np.abs(y).max() / 0.89)).astype(np.float32), SR)
