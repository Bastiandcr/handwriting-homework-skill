"""Assets for steps.html (v6 SPONGE/S1/S2/S3).
Cuts real letters from ../heft_crop.png and builds the finished Goodnotes page from the word images of the real skill
output in docs/real-example.png (lower panel = page B, made by the skill from the upper panel's letters).
Writes rest/sa/: letters/*.png + letters.json, page_{black,blue}.png + page.json, eh_*.png."""
import json, os
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage

H = os.path.dirname(os.path.abspath(__file__))
V = os.path.dirname(H)
REPO = os.path.dirname(os.path.dirname(V))
OUT = os.path.join(H, 'sa')
os.makedirs(OUT + '/letters', exist_ok=True)
BLACK, BLUE = (27, 27, 31), (29, 63, 176)

def alpha(g, lo=185, span=120):
    return np.clip((lo - g) / span, 0, 1)

def rgba(a, col):
    o = np.zeros(a.shape + (4,), np.uint8); o[..., :3] = col; o[..., 3] = (a * 255).astype(np.uint8); return Image.fromarray(o)

# ---------- 1. letters from the exercise book (connected components picked by eye)
heft = np.asarray(Image.open(V + '/heft_crop.png').convert('L')).astype(float)
lab, n = ndimage.label(heft < 140, structure=np.ones((3, 3)))
objs = ndimage.find_objects(lab)
PICK = {'e': [30, 91, 158, 37], 'h': [3, 5, 1, 71], 'r': [33, 45, 266, 261], 's': [81, 193, 206], 't': [8, 4, 103], 'a': [27, 279]}
L = {}
for k, ids in PICK.items():
    L[k] = []
    for j, cid in enumerate(ids):
        sl = objs[cid - 1]; y0, y1, x0, x1 = sl[0].start - 3, sl[0].stop + 3, sl[1].start - 3, sl[1].stop + 3
        a = alpha(heft[y0:y1, x0:x1]) * (ndimage.binary_dilation(lab[y0:y1, x0:x1] == cid, iterations=2))
        f = f'{k}_{j}.png'; rgba(a, BLACK).save(f'{OUT}/letters/{f}')
        L[k].append(dict(f=f, x=x0, y=y0, w=x1 - x0, h=y1 - y0))
json.dump(L, open(OUT + '/letters.json', 'w'))

# ---------- 2. close-up letters: real (Heft) e/h and generated (page B) e/h, upscaled
def big(a, col, name, scale=8):
    al = Image.fromarray((a * 255).astype(np.uint8)); w, h = al.size
    al = al.resize((w * scale, h * scale), Image.BICUBIC).filter(ImageFilter.GaussianBlur(scale * 0.38))
    al = al.point(lambda v: 0 if v < 100 else min(255, int((v - 100) * 3.2)))   # re-threshold: smooth ink edge
    al = al.filter(ImageFilter.GaussianBlur(1.2))
    o = Image.new('RGBA', al.size, col + (0,)); o.putalpha(al); o.save(f'{OUT}/{name}.png')
    bb = al.point(lambda v: 255 if v > 80 else 0).getbbox()   # ink box: for matching size and baseline in the close-up
    return list(o.size) + list(bb)
eh = {}
for k, cid in (('e', 30), ('h', 5)):
    sl = objs[cid - 1]; y0, y1, x0, x1 = sl[0].start - 4, sl[0].stop + 4, sl[1].start - 4, sl[1].stop + 4
    a = alpha(heft[y0:y1, x0:x1]) * ndimage.binary_dilation(lab[y0:y1, x0:x1] == cid, iterations=2)
    eh['heft_' + k] = big(a, BLACK, 'eh_heft_' + k)

src = np.asarray(Image.open(REPO + '/docs/real-example.png').convert('L')).astype(float)
OX, OY = 60, 840  # page B crop offset in real-example.png (found by ink/word-box match)
W = json.load(open(V + '/assets/words.json'))['pageB']['lines']
def wordimg(li, wi):
    x0, y0, x1, y1 = W[li][wi]; return src[OY + y0 - 2:OY + y1 + 2, OX + x0 - 2:OX + x1 + 2], (x0 - 2, y0 - 2)
def comp(li, wi, ci):
    g, _ = wordimg(li, wi); lb, _ = ndimage.label(g < 150, structure=np.ones((3, 3))); sl = ndimage.find_objects(lb)[ci]
    y0, y1, x0, x1 = max(0, sl[0].start - 4), sl[0].stop + 4, max(0, sl[1].start - 4), sl[1].stop + 4
    sub = lb[y0:y1, x0:x1]; own = ndimage.binary_dilation(sub == ci + 1, iterations=2)
    other = ndimage.binary_dilation((sub > 0) & (sub != ci + 1), iterations=2)
    return alpha(g[y0:y1, x0:x1]) * (own & ~other)
eh['gen_e'] = big(comp(1, 3, 3), BLUE, 'eh_gen_e')
eh['gen_h'] = big(comp(4, 2, 0), BLUE, 'eh_gen_h')

# ---------- 3. finished page: reflow page B's real word images onto a Goodnotes page (Deutsch, Kl. 10, 1 Seite)
RULED = [2.5, 72.5, 136.5, 200.5, 264.5, 328.5, 392.5, 456.5]
def base(li):
    bots = sorted(b[3] for b in W[li]); m = bots[len(bots) // 2]
    return min(r for r in RULED if r >= m - 16)
words = []  # (alpha, dy_from_baseline)
def add(li, wi):
    g, (x0, y0) = wordimg(li, wi); words.append((alpha(g), y0 - base(li)))
for wi in range(3): add(0, wi)
words.append('P')
for li, cnt in ((1, 15), (2, 14), (3, 4)):
    for wi in range(cnt): add(li, wi)
words.append('P')
for wi in range(14): add(4, wi)
# "ist." = "ist" + the full stop of "verstrickt."
gi, (ix, iy) = wordimg(1, 2); gv, (vx, vy) = wordimg(2, 7)
lb, nn = ndimage.label(gv < 150, structure=np.ones((3, 3))); sls = ndimage.find_objects(lb)
dot = max(range(nn), key=lambda i: sls[i][1].start)
sl = sls[dot]; dg = gv[sl[0].start - 2:sl[0].stop + 2, sl[1].start - 2:sl[1].stop + 2]
vy = int(round(vy - base(2) + base(1)))  # put the stop on the line of "ist" (both relative to their own ruled line)
top = min(iy, vy + sl[0].start - 2); bot = max(iy + gi.shape[0], vy + sl[0].stop + 2)
GAP = -5
comb = np.full((bot - top, gi.shape[1] + GAP + dg.shape[1]), 255.0)
comb[iy - top:iy - top + gi.shape[0], :gi.shape[1]] = gi
oy = vy + sl[0].start - 2 - top; comb[oy:oy + dg.shape[0], gi.shape[1] + GAP:] = np.minimum(comb[oy:oy + dg.shape[0], gi.shape[1] + GAP:], dg)
words.append((alpha(comb), top - base(1)))

PW, PH, Y0, PITCH, XL, XR = 1000, 1414, 214, 78, 112, 952
rng = np.random.default_rng(7)
def layout(s):
    lines, cur, x, k = [], [], XL, 0
    for w in words:
        if w == 'P':
            if cur: lines.append((k, cur)); k += 1
            cur, x = [], XL; k += 1; continue
        a, dy = w; ww = a.shape[1] * s
        if cur and x + ww > XR:
            lines.append((k, cur)); k += 1; cur, x = [], XL
        cur.append((x, a, dy)); x += ww + 21 * s
    if cur: lines.append((k, cur))
    return lines
s = 1.4
while True:
    lines = layout(s)
    if lines[-1][0] <= 14: break
    s -= 0.02
S2 = 2  # png at 2x
for name, col in (('black', BLACK), ('blue', BLUE)):
    canvas = np.zeros((PH * S2, PW * S2), float)
    for k, items in lines:
        by = Y0 + k * PITCH
        for x, a, dy in items:
            h, w = a.shape; im = Image.fromarray((a * 255).astype(np.uint8)).resize((max(1, int(w * s * S2)), max(1, int(h * s * S2))), Image.LANCZOS)
            arr = np.asarray(im).astype(float) / 255; X, Y = int(x * S2), int((by + dy * s) * S2)
            hh, ww = arr.shape; canvas[Y:Y + hh, X:X + ww] = np.maximum(canvas[Y:Y + hh, X:X + ww], arr[:PH * S2 - Y, :PW * S2 - X])
    canvas = np.clip(canvas * 1.15, 0, 1)
    rgba(canvas, col).save(f'{OUT}/page_{name}.png')
meta = dict(w=PW, h=PH, y0=Y0, pitch=PITCH, xl=XL, scale=round(s, 3),
            lines=[dict(k=k, x0=int(items[0][0]), x1=int(items[-1][0] + items[-1][1].shape[1] * s)) for k, items in lines], eh=eh)
json.dump(meta, open(OUT + '/page.json', 'w'))
print('scale', round(s, 2), 'lines', [(k, len(i)) for k, i in lines])

# data for steps.html as a script (fetch() of file:// JSON is blocked in Chromium)
with open(OUT + '/steps_data.js', 'w') as f:
    f.write('window.LET=' + json.dumps(L) + ';\nwindow.PAGE=' + json.dumps(meta) + ';\n')
