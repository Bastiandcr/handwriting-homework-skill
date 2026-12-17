#!/usr/bin/env python3
"""v5 sound: v4's finished mix, re-cut (new intro, no "Lesen & verstehen"), plus the classroom's sound design.

usage: make_audio.py <v4.mp4> <teacher.wav> <out.wav> [sfx_dir]
sfx_dir (optional) holds real recordings (.mp3 or .wav) that replace the synthesised sounds:
  walla (class murmur), heels (footsteps), tick (wall clock), heart (heartbeat), slap (paper slapped on a desk),
  boom (low hit), ohhh (the class's reaction). Missing files fall back to synthesis.
  v5 used Epidemic Sound effects via Higgsfield: they are licensed per video, so they are not in the repository.
"""
import os, subprocess, sys
import numpy as np, soundfile as sf
from scipy.signal import butter, sosfilt, fftconvolve

SR = 48000
V4, TEACHER, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
SFXD = sys.argv[4] if len(sys.argv) > 4 else None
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
def ext(name):
    if SFXD and os.path.exists(os.path.join(SFXD, name)):
        y = load(os.path.join(SFXD, name)); return y / (np.abs(y).max() + 1e-9)
    return None

v4 = load(V4)
def v4seg(a, b): return v4[int(round(a * SR)):int(round(b * SR))].copy()

# ---------------------------------------------------------------- timeline of v5 (seconds)
HOOK = 269 / 30            # v4 0 .. 8.967
INTRO = 481 / 30           # new intro
REST1 = 583 / 30           # v4 18.1 .. 37.533 (up to the end of the reveal)
REST2 = 131 / 30           # v4 41.467 .. 45.833 (GitHub end card)
TOTAL = HOOK + INTRO + REST1 + REST2
out = np.zeros((int(TOTAL * SR) + SR, 2))
def put(x, t, g=0.0, pan=0.0):
    if x.ndim == 1: x = np.stack([x * (1 - max(0, pan)), x * (1 + min(0, pan))], 1)
    i = int(round(t * SR)); j = min(len(out), i + len(x)); out[i:j] += x[:j - i] * db(g)

put(fade(v4seg(0, HOOK), 0, 0.03), 0)
I = HOOK                                                     # intro starts here in v5
put(fade(v4seg(HOOK, HOOK + 3.28), 0.0, 0.06), I)            # narrator: "Ein Schüler hat seine Hausaufgaben mit ChatGPT gemacht."
put(fade(v4seg(HOOK + 7.08, 18.1), 0.03, 0.0), I + 13.96)    # sponge, chalk, "Das muss jetzt aber nicht mehr so sein."
R1 = I + INTRO
put(fade(v4seg(18.1, 18.1 + REST1), 0.0, 0.03), R1)
R2 = R1 + REST1
put(fade(v4seg(41.4667, 41.4667 + REST2), 0.03, 0.05), R2)

# ---------------------------------------------------------------- classroom sounds (intro-local times, added at I + t)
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

def clip(name, a, b):
    """a slice [a, b) s of a real recording in SFXD (mono, normalised), or None"""
    if not SFXD: return None
    for ext_ in ('.wav', '.mp3'):
        f = os.path.join(SFXD, name + ext_)
        if os.path.exists(f):
            y = load(f).mean(1)[int(a * SR):int(b * SR)]; return fade(y / (np.abs(y).max() + 1e-9), 0.004, 0.03)
    return None

def sx(name, synth):
    y = ext(name)
    return synth() if y is None else y.mean(1)

# whoosh into the classroom
put(whoosh(0.45, 400, 6000), I + 3.08, -20)
# the class murmurs, then goes quiet when she starts to walk
w = clip('walla', 44.0, 47.2)
w = walla(3.2) if w is None else w
put(fade(w, 0.25, 0.9), I + 3.25, -13)
# heels, louder as she comes closer
hl = ext('heels.wav')
HEEL_ON = [0.15, 0.69, 1.21, 1.74, 2.26]          # onsets of single steps in heels.mp3
for k, t in enumerate([5.30, 5.80, 6.27, 6.70, 7.10]):
    st = clip('heels', HEEL_ON[k] - 0.01, HEEL_ON[k] + 0.42)
    if st is None: put(heel(0.6 + 0.15 * k), I + t - 0.01, -25 + 2.5 * k, pan=0.15 - 0.03 * k)
    else: put(room(st, 0.25), I + t - 0.01, -16 + 2.4 * k, pan=0.15 - 0.03 * k)
# clock: tick tock every half second, from the hush until the cut to the close-up
TICK = clip('tick', 3.05, 3.35)
for k, t in enumerate(np.arange(5.62, 9.97, 0.5)):
    if TICK is None: put(clock(k % 2 == 1), I + t, -23 + min(5, k * 0.6), pan=0.35)
    else: put(TICK if k % 2 == 0 else lp(TICK, 3500), I + t - 0.02, -12 + min(5, k * 0.6), pan=0.35)
# heartbeat
hb = clip('heart', 0.1, 0.1 + 3.65)
if hb is None:
    for t in np.arange(6.30, 9.95, 0.74): put(heartbeat(), I + t, -16 + 3 * (t - 6.3) / 3.6)
else:
    hb = lp(hb, 400) * np.linspace(0.5, 1.0, len(hb)); hb[-int(0.03 * SR):] *= np.linspace(1, 0, int(0.03 * SR)); put(hb, I + 6.30, -9)
# rising drone; cut dead at 9.98 (silence before "deine Handschrift")
d = drone(9.98 - 5.2); d *= np.linspace(0, 1, len(d)) ** 1.6; d[-int(0.02 * SR):] *= np.linspace(1, 0, int(0.02 * SR))
put(d, I + 5.2, -19)
# printout slapped on the desk, a finger tap
sl = clip('slap', 0.40, 1.0)
put(slap() if sl is None else room(sl, 0.3), I + 7.50 - (0 if sl is None else 0.05), -9); put(thump(60, 0.5, 0.09, 0.4), I + 7.51, -16)
put(heel(0.3) * 0.5, I + 7.94, -26)
# glint on her glasses
n = int(0.5 * SR); u = np.arange(n) / SR
glint = sum(np.sin(2 * np.pi * f * u) for f in (3150, 4720, 6290)) * np.exp(-u / 0.12) * (0.6 + 0.4 * np.sin(2 * np.pi * 23 * u))
put(room(glint / 3, 0.5), I + 8.64, -33)
# her voice: "Das ist nicht." ... "Deine Handschrift."
tv = load(TEACHER).mean(1); tv = hp(tv, 90)
def active_rms(x):
    k = int(0.05 * SR); m = len(x) // k; r = np.sqrt((x[:m * k].reshape(m, k) ** 2).mean(1)); return np.sqrt((r[r > 10 ** (-35 / 20)] ** 2).mean())
narr = v4seg(HOOK, HOOK + 3.1).mean(1)
g = active_rms(narr) / active_rms(tv[int(0.3 * SR):int(1.45 * SR)]) * db(1.5)
a = fade(tv[int(0.30 * SR):int(1.50 * SR)], 0.01, 0.08) * g
b = fade(tv[int(3.70 * SR):int(4.68 * SR)], 0.01, 0.04) * g
put(room(a, 0.15), I + 8.75 - 0.05, 2); put(room(b, 0.15), I + 10.06 - 0.05, 2)
# the red pen circles the printout, hard
put(lp(scribble(0.44, 1800, 6500, 3.0), 2500), I + 10.29, -34)
# BOOM on "Handschrift"
bm = clip('boom', 0.44, 4.3); BOFF = 0.05
if bm is None: bm = boom(); BOFF = 0
put(bm, I + 11.00 - BOFF, -5)
# whip to the class, and their "uuuh"
put(whoosh(0.35, 600, 7000), I + 10.97, -24)
gs = clip('ohhh', 0.10, 2.9)
if gs is None: put(gasp_synth(1.3), I + 11.00, -14)
else: put(fade(room(gs, 0.3), 0.01, 0.5)[:int(1.75 * SR)], I + 11.03 - 0.06, -9)
# the 6: two fast strokes, slammed
put(scribble(0.32, 1500, 6000, 6.0), I + 12.15, -15)
put(scribble(0.2, 1500, 6000, 5.0), I + 12.50, -20)
put(bm, I + 12.46 - BOFF, -3); put(thump(55, 0.6, 0.12, 0.6), I + 12.46, -11); put(slap() if sl is None else sl, I + 12.46 - (0 if sl is None else 0.05), -16)
# "Ungenügend." written
put(scribble(0.66, 2000, 7000, 8.5), I + 12.78, -24)
# a quiet low bed under the grade, fading into the dark
d2 = drone(1.6); d2 *= np.linspace(1, 0, len(d2)) ** 1.2; put(d2, I + 12.47, -23)
# room tone through the classroom so it never sits in digital silence (except the hush before "deine")
rt = lp(np.cumsum(noise(10.8)) * 0.02, 900); rt = rt - lp(rt, 60); rt /= np.abs(rt).max()
rt[int((9.98 - 3.2) * SR):int((10.20 - 3.2) * SR)] *= 0.25
put(fade(rt, 0.2, 0.5), I + 3.2, -50)

pk = np.abs(out).max(); print('peak', round(20 * np.log10(pk), 2), 'dB; length', round(TOTAL, 3), 's')
out = out[:int(TOTAL * SR)]
sf.write(OUT, out.astype(np.float32), SR)
