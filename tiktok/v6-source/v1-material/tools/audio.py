"""Mix voice (timeline.json), synthesized beat and SFX (sfx.json) into vid/mix.wav (48 kHz stereo)."""
import json, wave
import numpy as np
from scipy import signal
V = '/tmp/claude-0/s/298263313523/scratchpad/vid'
SR = 48000
TL = json.load(open(V + '/timeline.json')); SFX = json.load(open(V + '/sfx.json'))
N = int((TL['total'] + 0.6) * SR)
rng = np.random.default_rng(3)
t_ = lambda d: np.arange(int(d * SR)) / SR


def env(n, a=0.002, r=0.2, curve=4.0):
    t = np.arange(n) / SR
    e = np.minimum(1, t / max(a, 1e-4)) * np.exp(-curve * t / max(r, 1e-4))
    return e


def bp(x, lo, hi, order=2):
    b, a = signal.butter(order, [lo / (SR / 2), min(hi / (SR / 2), 0.99)], 'band'); return signal.lfilter(b, a, x)


def lp(x, f, order=2):
    b, a = signal.butter(order, f / (SR / 2), 'low'); return signal.lfilter(b, a, x)


def hp(x, f, order=2):
    b, a = signal.butter(order, f / (SR / 2), 'high'); return signal.lfilter(b, a, x)


# ---------------- SFX synthesis (mono)
def s_whoosh(d=0.42):
    n = int(d * SR); x = rng.standard_normal(n)
    out = np.zeros(n); seg = 480
    for k in range(0, n, seg):  # sweeping band-pass
        f = 300 + 3500 * np.sin(np.pi * k / n) ** 2
        out[k:k + seg] = bp(x[max(0, k - 2000):k + seg], f * .6, f * 1.6)[-len(out[k:k + seg]):]
    e = np.sin(np.pi * np.arange(n) / n) ** 2
    return out * e * 0.5


def s_swish(): return s_whoosh(0.32) * 0.8


def s_pop():
    t = t_(0.12); f = 900 * np.exp(-t * 30) + 250
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(len(t), 0.001, 0.05, 1) * 0.6


def s_tap():
    t = t_(0.06); x = hp(rng.standard_normal(len(t)), 2000) * env(len(t), 0.0005, 0.01, 1) * 0.5
    return x + np.sin(2 * np.pi * 1700 * t) * env(len(t), 0.0005, 0.02, 1) * 0.35


def s_tick():
    t = t_(0.05); return np.sin(2 * np.pi * 2600 * t) * env(len(t), 0.0005, 0.012, 1) * 0.4


def s_thud():
    t = t_(0.35); f = 120 * np.exp(-t * 9) + 45
    return np.tanh(2 * np.sin(2 * np.pi * np.cumsum(f) / SR)) * env(len(t), 0.002, 0.12, 1) * 0.8


def s_boom():
    t = t_(1.0); f = 90 * np.exp(-t * 6) + 38
    x = np.tanh(2.5 * np.sin(2 * np.pi * np.cumsum(f) / SR)) * env(len(t), 0.002, 0.35, 1)
    n = lp(rng.standard_normal(len(t)), 900) * env(len(t), 0.001, 0.12, 1) * 0.6
    return (x + n) * 0.8


def s_ding():
    t = t_(1.2); x = 0
    for f, a in ((1318.5, 1), (1975.5, .5), (2637, .25), (3951, .1)):
        x = x + a * np.sin(2 * np.pi * f * t) * np.exp(-t * (3 + f / 1500))
    return x * np.minimum(1, t / 0.003) * 0.3


def s_sparkle():
    out = np.zeros(int(0.9 * SR))
    for i, f in enumerate([2093, 2637, 3136, 3951, 4699, 5274]):
        t = t_(0.5); s = int(i * 0.06 * SR)
        y = np.sin(2 * np.pi * f * t) * np.exp(-t * 9) * 0.18
        out[s:s + len(y)] += y[:len(out) - s]
    return out


def s_send():
    t = t_(0.25); f = 400 + 1600 * (t / 0.25) ** 2
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * t / 0.25) * 0.25 + s_whoosh(0.25) * 0.5


def s_type():
    t = t_(0.03); return hp(rng.standard_normal(len(t)), 3000) * env(len(t), 0.0003, 0.006, 1) * 0.35


def s_blip():
    t = t_(0.07); f = 1200 + 900 * rng.random()
    return np.sin(2 * np.pi * f * t) * env(len(t), 0.001, 0.025, 1) * 0.25


def s_scan():
    t = t_(0.9); f = 500 + 1500 * t / 0.9
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.12 + bp(rng.standard_normal(len(t)), 3000, 8000) * 0.08
    return x * np.sin(np.pi * t / 0.9)


def s_stamp():
    return s_thud() * 1.2 + np.concatenate([hp(rng.standard_normal(int(0.08 * SR)), 1500) * env(int(0.08 * SR), 0.0005, 0.03, 1) * 0.5, np.zeros(int(0.27 * SR))])


def s_riser():
    t = t_(1.0); x = rng.standard_normal(len(t)); out = np.zeros(len(t)); seg = 480
    for k in range(0, len(t), seg):
        f = 400 + 5000 * (k / len(t)) ** 2
        out[k:k + seg] = bp(x[max(0, k - 2000):k + seg], f * .7, f * 1.4)[-len(out[k:k + seg]):]
    return out * (t / 1.0) ** 2 * 0.45


def s_scribble(d):
    n = int(d * SR); x = bp(rng.standard_normal(n), 1800, 6000)
    am = np.abs(np.sin(2 * np.pi * 9 * np.arange(n) / SR + 2 * np.sin(2 * np.pi * 1.3 * np.arange(n) / SR))) ** 1.5
    e = np.minimum(1, np.arange(n) / (0.05 * SR)) * np.minimum(1, (n - np.arange(n)) / (0.1 * SR))
    return x * am * e * 0.22


def s_marker():
    t = t_(0.45); x = bp(rng.standard_normal(len(t)), 900, 3500) * (0.6 + 0.4 * np.sin(2 * np.pi * 14 * t))
    return x * np.sin(np.pi * t / 0.45) * 0.2


def s_roll(d):
    n = int(d * SR); out = np.zeros(n); k = 0; i = 0
    while k < n:
        y = s_tick() * (0.4 + 0.6 * k / n); out[k:k + len(y)] += y[:n - k]
        k += int(SR * max(0.035, 0.11 - 0.07 * k / n)); i += 1
    return out


def s_confetti():
    out = np.zeros(int(1.0 * SR))
    for i in range(14):
        y = s_tap() * 0.4; s = int(rng.random() * 0.7 * SR); out[s:s + len(y)] += y
    return out


FX = dict(whoosh=s_whoosh, swish=s_swish, pop=s_pop, tap=s_tap, tick=s_tick, thud=s_thud, boom=s_boom, ding=s_ding, sparkle=s_sparkle,
          send=s_send, type=s_type, blip=s_blip, scan=s_scan, stamp=s_stamp, riser=s_riser, marker=s_marker, confetti=s_confetti)

sfx = np.zeros(N)
for e in SFX:
    name = e['name']
    if ':' in name:
        nm, d = name.split(':'); y = s_scribble(float(d)) if nm == 'scribble' else s_roll(float(d))
    else: y = FX[name]()
    s = int(e['t'] * SR)
    if s < 0: y = y[-s:]; s = 0
    y = y[:N - s]; sfx[s:s + len(y)] += y * e['gain']

# ---------------- voice
voice = np.zeros(N)
for S in TL['scenes']:
    if not S['wav']: continue
    w = wave.open(S['wav']); y = np.frombuffer(w.readframes(w.getnframes()), np.int16) / 32768
    s = int(S['vs'] * SR); voice[s:s + len(y)] += y[:N - s]
# gentle voice polish: highpass, presence, compression-ish normalize
voice = hp(voice, 80)
pk = np.max(np.abs(voice)) + 1e-9; voice = voice / pk * 0.9
voice = np.tanh(voice * 1.4) / np.tanh(1.4)

# ---------------- music: 118 BPM, Am - F - C - G
bpm = 118; beat = 60 / bpm; bar = beat * 4
mus = np.zeros(N)
def add(x, t0, g=1.0):
    s = int(t0 * SR)
    if s >= N: return
    x = x[:N - s]; mus[s:s + len(x)] += x * g
kick = lambda: np.tanh(3 * np.sin(2 * np.pi * np.cumsum(55 + 110 * np.exp(-t_(0.4) * 25)) / SR)) * env(int(.4 * SR), .001, .18, 1)
snare = lambda: (bp(rng.standard_normal(int(.25 * SR)), 1500, 7000) * env(int(.25 * SR), .001, .06, 1) * .7 +
                 np.sin(2 * np.pi * 190 * t_(.25)) * env(int(.25 * SR), .001, .05, 1) * .5)
hat = lambda: hp(rng.standard_normal(int(.06 * SR)), 7000) * env(int(.06 * SR), .0005, .012, 1) * .35
chords = [[57, 60, 64], [53, 57, 60], [48, 52, 55], [55, 59, 62]]  # Am F C G (midi)
bassn = [45, 41, 48, 43]
mf = lambda m: 440 * 2 ** ((m - 69) / 12)
def pluck(f, d):
    t = t_(d); x = sum(signal.sawtooth(2 * np.pi * f * dt * t) for dt in (1, 1.004, 0.996)) / 3
    x = lp(x, 2600) * env(len(t), 0.004, d * 0.6, 1.4)
    return x
nbars = int(TL['total'] / bar) + 2
for b in range(nbars):
    t0 = b * bar; ci = b % 4
    for k in range(4):
        add(kick(), t0 + k * beat, .9 if k in (0, 2) else .55)
        if k in (1, 3): add(snare(), t0 + k * beat, .55)
        for h in range(2): add(hat(), t0 + k * beat + h * beat / 2, .6 if h else .35)
    for k in range(8):  # pluck arpeggio 8ths
        m = chords[ci][[0, 1, 2, 1, 0, 2, 1, 2][k]] + 12
        add(pluck(mf(m), beat * 0.9), t0 + k * beat / 2, .16)
    for k in range(4):  # chord stabs on offbeats
        for m in chords[ci]: add(pluck(mf(m), beat * .45), t0 + k * beat + beat / 2, .07)
    tb = t_(bar); add(np.sin(2 * np.pi * mf(bassn[ci]) * tb) * np.minimum(1, tb / .01) * np.exp(-tb * .4) * .45, t0)
mus = lp(mus, 9000); mus /= np.max(np.abs(mus)) + 1e-9
# intro: start with a filter sweep-in feel; outro fade
tt = np.arange(N) / SR
mus *= np.minimum(1, 0.55 + tt / 1.2 * 0.45)
mus *= np.clip((TL['total'] + 0.5 - tt) / 1.0, 0, 1)
# sidechain duck on voice envelope
ve = np.abs(voice); ve = signal.lfilter([1 - 0.9995], [1, -0.9995], ve) * 12; ve = np.clip(ve, 0, 1)
duck = 1 - 0.55 * ve
mix_m = mus * 0.32 * duck
mix = voice * 0.95 + mix_m + sfx * 0.55
va = np.abs(voice) > 0.02
rms = lambda x, m: 20 * np.log10(np.sqrt(np.mean(x[m] ** 2)) + 1e-9)
print('dB in speech: voice %.1f music %.1f sfx %.1f | music alone %.1f' % (rms(voice * .95, va), rms(mix_m, va), rms(sfx * .55, va), rms(mix_m, ~va)))
mix = np.tanh(mix * 1.0) * 0.9
st = np.stack([mix, mix], 1)
# slight stereo width for music/sfx
st[:, 0] += 0.02 * np.roll(mix_m, 240); st[:, 1] -= 0.02 * np.roll(mix_m, 240)
with wave.open(V + '/mix.wav', 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(st, -1, 1) * 32767).astype(np.int16).tobytes())
print('mix', N / SR, 'peak', np.abs(st).max())
