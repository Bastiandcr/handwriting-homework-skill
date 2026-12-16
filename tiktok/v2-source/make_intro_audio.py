import numpy as np, soundfile as sf
from scipy.signal import butter, sosfilt
SR = 48000; DUR = 275 / 30
rng = np.random.default_rng(5)
out = np.zeros((int(DUR * SR) + 1, 2))

def bp(x, lo, hi, order=4):
    return sosfilt(butter(order, [lo, hi], 'band', fs=SR, output='sos'), x)
def lp(x, hi):
    return sosfilt(butter(4, hi, 'low', fs=SR, output='sos'), x)
def env(n, a, r):
    e = np.ones(n); na = max(1, int(a * SR)); nr = max(1, int(r * SR))
    e[:na] = np.linspace(0, 1, na); e[-nr:] *= np.linspace(1, 0, nr)
    return e
def put(x, t, gain_db, pan=0.0):
    i = int(t * SR); x = x * 10 ** (gain_db / 20)
    j = min(len(out), i + len(x)); x = x[:j - i]
    out[i:j, 0] += x * (1 - max(0, pan)); out[i:j, 1] += x * (1 + min(0, pan))

# --- voice (cloned) ---
vo, sr = sf.read('vo_clone1.wav'); assert sr == SR
vo = vo.mean(1)
vo = sosfilt(butter(2, 80, 'high', fs=SR, output='sos'), vo)
orig, _ = sf.read('orig48.wav')
def active_rms(x):
    w = int(0.05 * SR); n = len(x) // w; r = np.sqrt((x[:n * w].reshape(n, w) ** 2).mean(1))
    return np.sqrt((r[r > 10 ** (-35 / 20)] ** 2).mean())
gain = active_rms(orig) / active_rms(vo[int(0.4*SR):int(10.8*SR)]) * 10 ** (-0.5 / 20)
segs = [(0.44, 3.36, 0.15), (4.38, 6.36, 3.30), (7.13, 8.39, 5.48), (9.34, 10.75, 7.30)]
for a, b, t in segs:
    x = vo[int(a * SR):int(b * SR)] * gain
    f = int(0.012 * SR); x[:f] *= np.linspace(0, 1, f); x[-f:] *= np.linspace(1, 0, f)
    put(x, t, 0)
print('voice gain', 20*np.log10(gain))

# --- foley ---
def noise(sec): return rng.standard_normal(int(sec * SR))
def slide(sec, lo=700, hi=5200):
    x = bp(noise(sec), lo, hi); n = len(x); u = np.linspace(0, 1, n)
    return x * np.sin(np.pi * u) ** 1.5 / (np.abs(x).max() + 1e-9)
def thump(f=110, sec=0.09):
    n = int(sec * SR); u = np.arange(n) / SR
    return np.sin(2 * np.pi * f * u) * np.exp(-u / 0.025) + 0.3 * lp(noise(sec), 900) * np.exp(-u / 0.012)
def click():
    n = int(0.012 * SR); u = np.arange(n) / SR
    return bp(noise(0.012), 1800, 5000) * np.exp(-u / 0.002)
def scribble(sec, lo, hi, rate, grit=0.0):
    x = bp(noise(sec), lo, hi); n = len(x); u = np.arange(n) / SR
    am = 0.55 + 0.45 * np.sin(2 * np.pi * rate * u + rng.uniform(0, 6) + 1.5 * np.sin(2 * np.pi * 1.7 * u))
    am *= 0.75 + 0.25 * np.sin(2 * np.pi * rate * 2.3 * u)
    y = x * np.clip(am, 0, None) * env(n, 0.03, 0.06)
    if grit:
        imp = (rng.random(n) < grit).astype(float) * rng.uniform(-1, 1, n)
        y += bp(imp, 2500, 9000) * 6 * np.clip(am, 0, None)
    return y / (np.abs(y).max() + 1e-9)

# typing the prompt
for t in np.arange(0.12, 1.02, 0.055):
    put(click(), t + rng.uniform(-0.012, 0.012), -31 + rng.uniform(-3, 2), pan=rng.uniform(-0.2, 0.2))
put(slide(0.55, 900, 6000), 1.38, -27)          # printout comes in
put(thump(95), 1.86, -23)                       # lands
put(slide(0.5, 600, 4000), 3.30, -30)           # sheet moved aside
put(slide(0.55, 500, 3500), 3.45, -26, pan=0.3) # exercise book slides in
put(thump(120, 0.07), 3.98, -27, pan=0.3)
put(scribble(0.92, 1800, 6500, 2.2), 4.30, -27) # red circle
put(thump(160, 0.06) + 0.5 * lp(noise(0.06), 3000) * np.exp(-np.arange(int(0.06*SR))/SR/0.01), 5.40, -22, pan=0.35)  # sticky slap
put(scribble(1.20, 2200, 7000, 8.5), 5.54, -28, pan=0.35)    # writing the note
put(scribble(0.30, 2200, 7000, 4.0), 6.72, -30, pan=0.35)    # underlines
put(slide(0.62, 200, 2600) * 1.0, 7.10, -22)                 # sponge wipe
put(scribble(1.42, 2600, 9500, 6.5, grit=0.004), 7.30, -29)  # chalk
put(slide(0.32, 250, 2800), 8.84, -24)                       # sponge wipe 2
# quiet room tone so the intro does not sit in digital silence
room = lp(np.cumsum(rng.standard_normal(len(out))) * 0.02, 1200)
room = room - lp(room, 60); room /= np.abs(room).max() + 1e-9
out[:, 0] += room * 10 ** (-54 / 20); out[:, 1] += room[::-1] * 10 ** (-54 / 20)
pk = np.abs(out).max(); print('peak dB', 20 * np.log10(pk))
if pk > 0.97: out *= 0.97 / pk
sf.write('intro_audio.wav', out.astype(np.float32), SR)
print('len', len(out) / SR)
