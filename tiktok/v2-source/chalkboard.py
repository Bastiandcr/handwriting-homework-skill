import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
rng = np.random.default_rng(7)
W, H = 1200, 2134   # margin for a slow drift; video frame is 1080x1920

def fbm(h, w, octaves, base, rng):
    out = np.zeros((h, w), np.float32); amp = 1.0; tot = 0
    for o in range(octaves):
        s = base * (2 ** o)
        g = rng.standard_normal((max(2, h // s + 2), max(2, w // s + 2))).astype(np.float32)
        out += amp * cv2.resize(g, (w, h), interpolation=cv2.INTER_CUBIC); tot += amp; amp *= 0.55
    out /= tot
    return out / (out.std() + 1e-6)

base = np.array([0.158, 0.247, 0.207], np.float32)          # Tafelgruen
img = np.ones((H, W, 3), np.float32) * base
mott = fbm(H, W, 5, 256, rng)                                # slow mottling
img *= (1 + 0.028 * mott)[..., None]
hue = fbm(H, W, 3, 400, rng)
img[..., 0] *= 1 + 0.03 * hue; img[..., 2] *= 1 - 0.02 * hue

# sponge wipe arcs: faint chalk haze left in sweeping bands
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
haze = np.zeros((H, W), np.float32)
for i in range(15):
    cx = rng.uniform(-300, W + 300); cy = rng.uniform(-200, H + 200)
    R = rng.uniform(380, 900); wdt = rng.uniform(60, 150)
    dx, dy = xx - cx, yy - cy
    r = np.sqrt(dx * dx + dy * dy); th = np.arctan2(dy, dx)
    t0 = rng.uniform(-np.pi, np.pi); span = rng.uniform(0.6, 1.6)
    dth = np.angle(np.exp(1j * (th - t0)))
    ang = np.clip(1 - np.abs(dth) / (span / 2), 0, 1) ** 0.6
    band = np.exp(-((r - R) / wdt) ** 2)
    streak_r = rng.standard_normal(4096).astype(np.float32)
    streak_r = cv2.GaussianBlur(streak_r.reshape(1, -1), (0, 0), 1.5).ravel()
    streak = streak_r[np.clip(r.astype(int), 0, 4095)]
    streak = 0.55 + 0.45 * np.tanh(streak * 1.5)
    haze += band * ang * streak * rng.uniform(0.35, 1.0)
haze = cv2.GaussianBlur(haze, (0, 0), 1.2)


# long horizontal sponge strokes
wipe = np.zeros((H, W), np.float32)
for i in range(7):
    y0 = rng.uniform(0, H); hgt = rng.uniform(90, 220); x0 = rng.uniform(-200, W*0.5); x1 = x0 + rng.uniform(500, 1200)
    sl = 0.0006 * rng.standard_normal()
    yc = y0 + sl * (xx - x0) * 100 / 100 + 40 * np.sin(xx / rng.uniform(300, 700))
    prof = np.exp(-((yy - yc) / hgt) ** 4)
    ends = np.clip((xx - x0) / 120, 0, 1) * np.clip((x1 - xx) / 160, 0, 1)
    lines = rng.standard_normal(H + 400).astype(np.float32)
    lines = cv2.GaussianBlur(lines.reshape(-1, 1), (0, 0), 2.0).ravel()
    st = lines[np.clip((yy - yc + 200).astype(int) + 200, 0, H + 399)]
    wipe += prof * ends * (0.5 + 0.5 * np.tanh(st * 2))
wipe = cv2.GaussianBlur(wipe, (0, 0), 1.0)

# ghost of erased writing (wiped, very faint)
ghost = Image.new('L', (W, H), 0); d = ImageDraw.Draw(ghost)
f1 = ImageFont.truetype('fonts/Kalam-Regular.ttf', 74)
f2 = ImageFont.truetype('fonts/Kalam-Regular.ttf', 58)
lines = [((80, 70), 'Erörterung: Gliederung', f2), ((700, 95), 'Pro / Contra', f2),
         ((600, 1790), 'HA: S. 54 Nr. 3a', f1), ((110, 1900), 'bis Montag!', f2)]
for (x, y), t, f in lines:
    d.text((x, y), t, fill=255, font=f)
g = np.asarray(ghost).astype(np.float32) / 255
g = cv2.GaussianBlur(g, (0, 0), 1.3)
k = np.zeros((1, 41), np.float32); k[0, :] = 1 / 41
g = 0.45 * g + 0.55 * cv2.filter2D(g, -1, k)                 # smeared sideways by the sponge
erase = np.clip(0.5 + 0.8 * fbm(H, W, 3, 90, rng), 0, 1)
g *= erase

chalk = np.array([0.92, 0.95, 0.92], np.float32)
a = np.clip(0.035 + 0.095 * haze + 0.07 * g + 0.03 * wipe, 0, 0.3)[..., None]
img = img * (1 - a) + chalk * a

# dust specks
n = 900
ys = rng.integers(0, H, n); xs = rng.integers(0, W, n)
spk = np.zeros((H, W), np.float32); spk[ys, xs] = rng.uniform(0.2, 0.9, n)
spk = cv2.GaussianBlur(spk, (0, 0), 0.7) * 3
img = img * (1 - spk[..., None] * 0.12) + chalk * spk[..., None] * 0.12

# window light from the upper left, soft vignette
light = np.clip(1 - (0.55 * xx / W + 0.45 * yy / H), 0, 1)
img *= (0.94 + 0.10 * light)[..., None]
vx = (xx / W - 0.5) * 2; vy = (yy / H - 0.5) * 2
vig = 1 - 0.16 * np.clip((vx ** 2 * 0.8 + vy ** 2 * 0.6), 0, 1.5)
img *= vig[..., None]
img += rng.normal(0, 0.006, img.shape).astype(np.float32)
img = np.clip(img, 0, 1)
Image.fromarray((img * 255 + 0.5).astype(np.uint8)).save('board_big.png')
Image.fromarray((img[107:107 + 1920, 60:60 + 1080] * 255 + 0.5).astype(np.uint8)).save('board.png')
print('ok')
