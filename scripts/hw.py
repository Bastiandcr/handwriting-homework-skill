#!/usr/bin/env python3
"""Handwriting toolkit: turn a photo/screenshot/PDF of someone's handwriting into
reusable letter samples and render new text with them on the same paper.

Subcommands (run in a work folder, e.g. ./hw_work):
  analyze  <page_image|page.pdf> [--no-fix]
                                        -> page.json  (paper size, ruled lines, colours, margins); photos are
                                           evened out (lighting), rotated straight and un-bent first
  segment                               -> clusters.pkl; lists the text lines, richest first
  cluster  [--threshold 0.5]             -> clusters.png / clusters.json: all letter boxes grouped by shape, to label whole groups
  grid     <lines, e.g. 3,7,9>          -> grid.png    (up to 3 lines as written, enlarged, numbered letter groups)
  extract  <labels.json> [--text t.txt] -> glyphs.pkl  (letter samples); flags labels that look wrong;
                                           with --text: which letters of t.txt still lack samples
  sheet    [--text t.txt] [--key e]     -> sheet.png   (up to 8 samples per letter t.txt uses; --key: all samples of one letter)
  preview  <page.png>                   -> preview.png (small copy of a rendered page for checking)
  profile  <out.zip>                    -> a personal copy of this skill with the user's letters built in (profile/)
  render   <text.txt> <out_prefix> [options]
                                        -> out_prefix.png / out_prefix.pdf (one PNG per page, one PDF)
     --cleanup cleanup.json   --seed N   --neat 0..1   --vary 0..1 (natural variation, default 0.5)
     --letter-gap a,b   --word-gap a,b   --lang de|en|fr|es|it|auto|off (hyphenation, default auto)
     --heading plain|underline   --template blank_page.png|pdf   --font auto|<name>   --page-width-mm N
     --ink blue|black|#rrggbb (instead of the measured ink colour)
Requires: numpy, pillow, scipy. Optional: pyphen (hyphenation), pdftoppm (PDF input).
"""
import glob, json, math, os, pickle, random, re, shutil, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as nd

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, '..', 'assets')
FALLBACK_FONT = os.path.join(ASSETS, 'ShadowsIntoLight.ttf')
FONTS = {os.path.splitext(os.path.basename(f))[0].split('-')[0]: f for f in sorted(glob.glob(os.path.join(ASSETS, '*.ttf')))}
DESC = set('gjpqy')                 # letters that go below the baseline
XH = set('acemnorsuvwxz')           # x-height letters without ascender/descender
ASC = set('bdhklt')                 # letters with an ascender
PUNCT = set("'\".,;:!?()-")
LIKE_UPPER = set('cosuvwxz')        # lowercase shapes that work as capitals when scaled
PAPER_MM = {'A4': (210.0, 297.0), 'Letter': (215.9, 279.4)}


def fail(msg):
    sys.exit('ERROR: ' + msg)


def need(path, hint):
    if not os.path.exists(path): fail(f'{path} not found - {hint}')


def pdf_to_png(pdf, out_base):
    """First page of a PDF as PNG (150 dpi) and the page size in mm."""
    mm = None
    if shutil.which('pdfinfo'):
        info = subprocess.run(['pdfinfo', pdf], capture_output=True, text=True).stdout
        m = re.search(r'Page size:\s*([\d.]+) x ([\d.]+) pts', info)
        if m: mm = (float(m.group(1)) * 25.4 / 72, float(m.group(2)) * 25.4 / 72)
    if shutil.which('pdftoppm'):
        subprocess.run(['pdftoppm', '-png', '-r', '150', '-f', '1', '-l', '1', '-singlefile', pdf, out_base], check=True)
        return out_base + '.png', mm
    try:
        import fitz
        doc = fitz.open(pdf); pg = doc[0]
        pg.get_pixmap(dpi=150).save(out_base + '.png')
        return out_base + '.png', mm or (pg.rect.width * 25.4 / 72, pg.rect.height * 25.4 / 72)
    except ImportError:
        fail('cannot read PDFs here (no pdftoppm, no PyMuPDF). Ask the user for a PNG/JPG export of the page.')


def load_gray(p):
    im = Image.open(p).convert('RGB')
    return im, np.asarray(im.convert('L')).astype(float), np.asarray(im).astype(float)


# ---------------------------------------------------------------- photo fixes
def light_mask(g, bg):
    """Ruled-line pixels: darker than the paper, lighter than ink."""
    return (g < bg - 12) & (g > 120)


def even_lighting(rgb):
    """Divide out shadows and uneven light (phone photos). No change for a flat scan or export."""
    g = rgb.mean(-1); H, W = g.shape
    small = np.asarray(Image.fromarray(g.astype(np.float32), 'F').resize((max(8, W // 4), max(8, H // 4)), Image.BILINEAR))
    bgest = nd.gaussian_filter(nd.grey_closing(small, size=(15, 15)), 6)   # closing removes thin dark lines and ink
    if bgest.std() / max(1.0, bgest.mean()) < 0.025: return rgb, False
    bg = np.asarray(Image.fromarray(bgest.astype(np.float32), 'F').resize((W, H), Image.BILINEAR))
    target = float(np.percentile(bgest, 90))
    return np.clip(rgb * (target / np.maximum(bg, 30))[..., None], 0, 255), True


def skew_angle(g):
    """Rotation (degrees, PIL convention) that makes the ruled lines horizontal."""
    bg = float(np.median(g)); m = light_mask(g, bg) | (g < bg - 60)
    H, W = m.shape
    m = m[:H // 2 * 2, :W // 2 * 2].reshape(H // 2, 2, W // 2, 2).max(axis=(1, 3))   # half size, thin lines kept
    im = Image.fromarray((m * 255).astype(np.uint8))
    score = lambda a: float((np.asarray(im.rotate(a, resample=Image.BILINEAR)).astype(float).sum(1) ** 2).sum())
    best = max(np.arange(-8, 8.01, 0.5), key=score)
    best = max(np.arange(best - 0.5, best + 0.51, 0.1), key=score)
    return float(best)


def line_rows(frac, thr):
    rows = np.where(frac > thr)[0]; lines, cur = [], []
    for r in rows:
        if cur and r - cur[-1] > 1: lines.append(cur); cur = []
        cur.append(r)
    if cur: lines.append(cur)
    return [float(np.mean(l)) for l in lines]


def unbend(rgb, strips=8):
    """Paper that is not flat (photos): follow every ruled line across vertical strips and move the
    columns up/down so each line becomes straight. Returns (rgb, max shift in px)."""
    g = rgb.mean(-1); H, W = g.shape; bg = float(np.median(g))
    m = light_mask(g, bg)
    sw = W // strips; xs, found = [], []
    for s in range(strips):
        xs.append(s * sw + sw / 2)
        found.append(line_rows(m[:, s * sw:(s + 1) * sw].mean(1), 0.45))
    mid = strips // 2
    ref = found[mid]
    if len(ref) < 4: return rgb, 0.0
    sp = float(np.median(np.diff(ref)))
    # follow each line of the middle strip outwards, strip by strip
    Y = np.full((len(ref), strips), np.nan); Y[:, mid] = ref
    for direction in (1, -1):
        s = mid + direction
        while 0 <= s < strips:
            prev = Y[:, s - direction]
            for k, y in enumerate(prev):
                if np.isnan(y) or not found[s]: continue
                c = min(found[s], key=lambda v: abs(v - y))
                if abs(c - y) < 0.35 * sp: Y[k, s] = c
                else: Y[k, s] = y if s - 2 * direction < 0 or s - 2 * direction >= strips or np.isnan(Y[k, s - 2 * direction]) \
                    else 2 * y - Y[k, s - 2 * direction]
            s += direction
    ok = ~np.isnan(Y).any(1)
    if ok.sum() < 4: return rgb, 0.0
    Y = Y[ok]; ym = Y[:, mid]
    # number the lines (a missed line leaves a gap of two spacings), then make them evenly spaced:
    # with a tilted camera the spacing grows from top to bottom
    d = np.diff(ym); k = [0]
    for i, dd in enumerate(d):
        loc = float(np.median(d[max(0, i - 2):i + 3]))
        k.append(k[-1] + max(1, int(round(dd / loc))))
    k = np.array(k, float)
    bsl, a0 = np.polyfit(k, ym, 1)
    target = a0 + bsl * k
    D = Y - target[:, None]                                    # how far each line is off, per strip
    shift = float(np.percentile(np.abs(D), 95))
    if shift < 1.5: return rgb, shift
    rows = np.arange(H)
    def follow(dcol):
        # between lines: interpolate; above the first and below the last line (text written above the
        # first line, a header area): continue the trend for up to 1.5 spacings, then hold
        v = np.interp(rows, target, dcol)
        for end, nxt in ((0, 1), (-1, -2)):
            slope = (dcol[nxt] - dcol[end]) / (target[nxt] - target[end])
            dist = np.clip(rows - target[end], -1.5 * bsl, 1.5 * bsl)
            out = (rows < target[0]) if end == 0 else (rows > target[-1])
            v[out] = dcol[end] + slope * dist[out]
        return v
    Dcol = np.stack([follow(D[:, s]) for s in range(strips)], 1)   # H x strips
    cols = np.arange(W)
    field = np.stack([np.interp(cols, xs, Dcol[r]) for r in range(0, H, 4)], 0)       # every 4th row
    field = np.asarray(Image.fromarray(field.astype(np.float32), 'F').resize((W, H), Image.BILINEAR))
    YY, XX = np.mgrid[0:H, 0:W]
    out = np.stack([nd.map_coordinates(rgb[..., c], [YY + field, XX], order=1, mode='nearest') for c in range(3)], -1)
    return out, shift


def unslant_verticals(rgb, bands=24):
    """A margin line (or the columns of squared paper) that leans or converges, as with a tilted camera:
    shift and stretch each row so the vertical lines stand upright again. Returns (rgb, max shift in px)."""
    g = rgb.mean(-1); H, W = g.shape; m = light_mask(g, float(np.median(g)))
    bh = H // bands; found = []
    for b in range(bands):
        found.append(line_rows(m[b * bh:(b + 1) * bh].mean(0), 0.45))
    ys = np.array([b * bh + bh / 2 for b in range(bands)])
    mid = bands // 2; ref = found[mid]
    if not ref: return rgb, 0.0
    X = np.full((len(ref), bands), np.nan); X[:, mid] = ref
    for direction in (1, -1):
        b = mid + direction
        while 0 <= b < bands:
            for i in range(len(ref)):
                prev = X[i, b - direction]
                if np.isnan(prev) or not found[b]: continue
                c = min(found[b], key=lambda v: abs(v - prev))
                if abs(c - prev) < 0.01 * W: X[i, b] = c
            b += direction
    lines = [i for i in range(len(ref)) if np.sum(~np.isnan(X[i])) >= bands // 2 + 1]
    if not lines: return rgb, 0.0
    fits = [np.polyfit(ys[~np.isnan(X[i])], X[i][~np.isnan(X[i])], 1) for i in lines]
    tx = np.array([np.polyval(f, H / 2) for f in fits])          # where each line should stand
    rows = np.arange(H)
    xr = np.stack([np.polyval(f, rows) for f in fits], 1)        # where it is, per row
    if len(fits) >= 2 and np.ptp(tx) > 0.2 * W:                  # two lines far apart: shift and stretch
        sc = np.array([np.polyfit(tx, xr[r], 1) for r in range(0, H, 8)])
        sc = np.stack([np.interp(rows, np.arange(0, H, 8), sc[:, j]) for j in range(2)], 1)
    else:                                                         # one line: shift only
        off = np.median(xr - tx[None, :], axis=1)
        sc = np.stack([np.ones(H), off], 1)
    XX = np.arange(W)[None, :] * sc[:, :1] + sc[:, 1:2]
    shift = float(np.abs(XX - np.arange(W)[None, :]).max())
    if shift < 1.5: return rgb, shift
    YY = np.repeat(rows[:, None], W, 1).astype(float)
    out = np.stack([nd.map_coordinates(rgb[..., c], [YY, XX], order=1, mode='nearest') for c in range(3)], -1)
    return out, shift


def fix_photo(path):
    """Even lighting, rotate straight, un-bend. Writes <name>_fixed.png when anything changed."""
    im = Image.open(path).convert('RGB'); rgb = np.asarray(im).astype(float); notes = []
    rgb, lit = even_lighting(rgb)
    if lit: notes.append('lighting evened out')
    ang = skew_angle(rgb.mean(-1))
    if abs(ang) >= 0.15:
        bgc = tuple(int(v) for v in np.median(rgb.reshape(-1, 3), axis=0))
        rgb = np.asarray(Image.fromarray(rgb.clip(0, 255).astype(np.uint8)).rotate(ang, resample=Image.BICUBIC, fillcolor=bgc)).astype(float)
        notes.append(f'rotated {ang:+.1f} deg')
    rgb, bent = unbend(rgb)
    if bent >= 1.5: notes.append(f'ruled lines straightened and evened out (by up to {bent:.0f} px)')
    rgb, sl = unslant_verticals(rgb)
    if sl >= 1.5: notes.append(f'leaning margin set upright (by up to {sl:.0f} px)')
    if not notes: return path, []
    out = os.path.abspath(os.path.splitext(os.path.basename(path))[0] + '_fixed.png')
    Image.fromarray(rgb.clip(0, 255).astype(np.uint8)).save(out)
    return out, notes


# ---------------------------------------------------------------- analyze
def analyze(img_path, fix=True):
    need(img_path, 'give the path of the handwriting page')
    page_mm = None; src = os.path.abspath(img_path)
    if img_path.lower().endswith('.pdf'):
        img_path, page_mm = pdf_to_png(img_path, os.path.splitext(os.path.basename(img_path))[0] + '_page1')
    notes = []
    if fix: img_path, notes = fix_photo(img_path)
    im, g, rgb = load_gray(img_path)
    H, W = g.shape
    bg = float(np.median(g))
    # ruled lines: rows where most pixels are "light grey" (darker than paper, lighter than ink)
    light = light_mask(g, bg)
    frac = light.mean(axis=1)
    rows = np.where(frac > 0.55)[0]
    lines, cur = [], []
    for r in rows:
        if cur and r - cur[-1] > 1:
            lines.append(cur); cur = []
        cur.append(r)
    if cur: lines.append(cur)
    centers = [float(np.mean(l)) for l in lines]
    thick = int(round(np.median([len(l) for l in lines]))) if lines else 2
    line_gray = float(np.median([np.median(g[l[0]:l[-1] + 1][light[l[0]:l[-1] + 1]]) for l in lines])) if lines else None
    spacing = float(np.median(np.diff(centers))) if len(centers) > 2 else None
    # regularise: keep the main arithmetic progression and extend it over the page
    if spacing:
        first = centers[0]
        offs = [(c - first) % spacing for c in centers]
        off = float(np.median([o if o < spacing / 2 else o - spacing for o in offs]))
        first += off
        while first - spacing > 0: first -= spacing
        ruled = [first + k * spacing for k in range(int((H - first) / spacing) + 1)]
        start = centers[0]
        ruled = [r for r in ruled if r >= start - 1]
    else:
        ruled = []
    # vertical lines: a margin, or the columns of squared paper
    lightc = light.mean(axis=0)
    vcols = np.where(lightc > 0.7)[0]
    vlines = []
    for c in vcols:
        if vlines and c - vlines[-1][-1] <= 1: vlines[-1].append(c)
        else: vlines.append([c])
    vl = [dict(x=float(np.mean(v)), w=len(v), color=[float(x) for x in np.median(rgb[:, v[0]], axis=0)]) for v in vlines]
    ink_thr = min(150.0, (line_gray or bg) - 40)
    ink_rgb = [float(x) for x in np.mean(rgb[g < 0.6 * ink_thr], axis=0)] if (g < 0.6 * ink_thr).any() else [20, 20, 20]
    line_rgb = [float(x) for x in np.median(rgb[[int(round(c)) for c in centers]][light[[int(round(c)) for c in centers]]], axis=0)] if lines else None
    squared = None
    if len(vl) >= 6:
        xs = np.array([v['x'] for v in vl]); d = np.diff(xs); md = float(np.median(d))
        if md > 0 and np.mean(np.abs(d - md) < 0.15 * md) > 0.7:
            squared = md
            # margins are the vertical lines that are not part of the grid (other colour or off the grid)
            for v in vl:
                off = abs(((v['x'] - xs[0]) / md) - round((v['x'] - xs[0]) / md)) * md
                col = max(abs(a - b) for a, b in zip(v['color'], line_rgb or v['color']))
                v['margin'] = bool(off > 0.2 * md or col > 35)
    for v in vl: v.setdefault('margin', True)
    page = dict(image=os.path.abspath(img_path), source=src, W=W, H=H, bg=bg,
                bg_rgb=[float(x) for x in np.median(rgb.reshape(-1, 3), axis=0)],
                ruled=ruled, spacing=spacing, line_thickness=thick, line_rgb=line_rgb, vlines=vl,
                ink_threshold=ink_thr, ink_rgb=ink_rgb, squared=squared)
    # page size: from the PDF, else guessed from the aspect ratio (A4 / Letter), for the PDF output
    if page_mm: page['page_mm'] = list(page_mm); page['page_mm_source'] = 'pdf'
    else:
        r = H / W
        name = min(PAPER_MM, key=lambda k: abs(PAPER_MM[k][1] / PAPER_MM[k][0] - r))
        ok = abs(PAPER_MM[name][1] / PAPER_MM[name][0] - r) < 0.02
        page['page_mm'] = list(PAPER_MM[name if ok else 'A4']) if ok else [210.0, 210.0 * r]
        page['page_mm_source'] = name if ok else 'guess (A4 width)'
    # does the writer use every line, or every second one (squared paper, double spacing)?
    if spacing and len(ruled) > 4:
        lab, n = nd.label(g < ink_thr, structure=np.ones((3, 3)))
        hits = np.zeros(len(ruled))
        R = np.array(ruled)
        for s_ in nd.find_objects(lab):
            y0, y1 = s_[0].start, s_[0].stop
            if y1 - y0 < 0.15 * spacing or y1 - y0 > 4 * spacing: continue
            k = int(np.argmin(np.abs(R - y1)))
            if -0.3 * spacing < y1 - R[k] < 0.15 * spacing: hits[k] += 1
        used = [k for k in range(len(ruled)) if hits[k] >= max(3, 0.25 * hits.max())]
        if len(used) >= 4:
            step = int(np.median(np.diff(used)))
            if step >= 2 and np.mean(np.diff(used) % step == 0) > 0.8:
                page['ruled_all'] = ruled
                page['ruled'] = [r for k, r in enumerate(ruled) if k >= used[0] and (k - used[0]) % step == 0]
                page['spacing'] = spacing * step
                notes.append(f'text sits on every {step}. line: writing on those lines only')
    json.dump(page, open('page.json', 'w'), indent=1)
    margins = [round(v['x']) for v in vl if v['margin']]
    print(f'page {W}x{H} ({page["page_mm_source"]}), {len(page["ruled"])} writing lines, spacing {page["spacing"]}, '
          f'first {page["ruled"][0] if page["ruled"] else None}, line colour {line_rgb}, ink {[round(c) for c in ink_rgb]}, '
          f'margins {margins}' + (f', squared paper ({squared:.0f} px)' if squared else ''))
    for nt in notes: print('fixed:', nt, '->', os.path.basename(page['image']) if 'every' not in nt else '')
    if os.path.splitext(src)[1].lower() in ('.jpg', '.jpeg', '.heic', '.webp'):
        print('note: JPG/HEIC photos wash out the colour of thin strokes (blue can turn grey). If the ink colour above '
              'looks wrong, render with --ink blue|black|#rrggbb, or ask for a PNG/PDF export.')
    if not ruled:
        print('WARNING: no ruled lines found. Ask the user for a sample on lined paper (their usual template), '
              'or a sharper, flatter photo.')


# ---------------------------------------------------------------- segment
def segment():
    need('page.json', 'run analyze first')
    P = json.load(open('page.json'))
    if not P['ruled'] or not P['spacing']: fail('no ruled lines in page.json - ask for a lined page')
    _, g, _ = load_gray(P['image'])
    sp = P['spacing']; ruled = P['ruled']
    ink = g < P['ink_threshold']
    lab, n = nd.label(ink, structure=np.ones((3, 3)))
    objs = nd.find_objects(lab)
    comps = []
    for i, s in enumerate(objs):
        y0, y1, x0, x1 = s[0].start, s[0].stop, s[1].start, s[1].stop
        if (y1 - y0) > 1.5 * sp or (x1 - x0) > 5 * sp: continue       # table lines, underlines, drawings
        if any(v.get('margin', True) and x0 >= v['x'] - v['w'] - 3 and x1 <= v['x'] + v['w'] + 3 for v in P['vlines']): continue   # bits of a margin line
        if (lab[s] == i + 1).sum() < 3: continue
        cand = [k for k, r in enumerate(ruled) if r > y0 + 3]
        if not cand: continue
        comps.append(dict(id=i + 1, x0=x0, x1=x1, y0=y0, y1=y1, line=cand[0]))
    by = {}
    for c in comps: by.setdefault(c['line'], []).append(c)
    out = {}
    gap_word = 0.37 * sp
    for li, cs in sorted(by.items()):
        cs.sort(key=lambda c: c['x0'])
        cl = []
        for c in cs:
            if cl:
                p = cl[-1]; ov = min(p['x1'], c['x1']) - max(p['x0'], c['x0'])
                if ov > 0.35 * min(c['x1'] - c['x0'], p['x1'] - p['x0']) or ov > 0.07 * sp:
                    p['x0'] = min(p['x0'], c['x0']); p['x1'] = max(p['x1'], c['x1'])
                    p['y0'] = min(p['y0'], c['y0']); p['y1'] = max(p['y1'], c['y1']); p['ids'].append(c['id']); continue
            cl.append(dict(x0=c['x0'], x1=c['x1'], y0=c['y0'], y1=c['y1'], ids=[c['id']]))
        words = [[cl[0]]]
        for c in cl[1:]:
            if c['x0'] - words[-1][-1]['x1'] > gap_word: words.append([c])
            else: words[-1].append(c)
        out[li] = words
    np.save('labels_map.npy', lab)
    pickle.dump(out, open('clusters.pkl', 'wb'))
    rich = sorted(out, key=lambda li: -sum(len(w) for w in out[li]))
    print('text lines (line: letter groups), richest first:')
    print('  ' + ', '.join(f'{li}: {sum(len(w) for w in out[li])}' for li in rich))
    print('next: python3 hw.py grid ' + ','.join(str(li) for li in rich[:3]))


def grid(lines):
    """The chosen lines as they are written (each split into two halves and enlarged), every letter
    group boxed and numbered: even numbers above, odd below. Up to 3 lines per call keeps it readable."""
    P = json.load(open('page.json')); C = pickle.load(open('clusters.pkl', 'rb'))
    sp = P['spacing']; ruled = P['ruled']
    im = Image.open(P['image']).convert('L')
    lines = [li for li in lines if li in C][:3]
    top, bot = int(1.0 * sp), int(0.45 * sp)
    strips = []                                   # (line, first index, groups)
    for li in lines:
        cl = [c for w in C[li] for c in w]
        n, best = len(cl), None                   # split between two words, near half of the groups
        acc = 0
        for w in C[li][:-1]:
            acc += len(w)
            if best is None or abs(acc - len(cl) / 2) < abs(best - len(cl) / 2): best = acc
        if best: n = best
        strips.append((li, 0, cl[:n]))
        if cl[n:]: strips.append((li, n, cl[n:]))
    width = max(g[-1]['x1'] - g[0]['x0'] for _, _, g in strips) + 8
    f = min(1.9, 1450 / width)
    fs = max(14, int(9 * f))
    F = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', fs) if os.path.exists('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf') else ImageFont.load_default()
    pad = fs + 4; sh = int((top + bot) * f); rh = sh + 2 * pad + 4
    out = Image.new('L', (int(width * f) + 70, rh * len(strips)), 255); d = ImageDraw.Draw(out)
    for r, (li, k0, cl) in enumerate(strips):
        L = ruled[li]; Y = r * rh; x0 = cl[0]['x0'] - 4; x1 = cl[-1]['x1'] + 4
        crop = Image.new('L', (width, top + bot), 255)        # only this half; white beyond it
        crop.paste(im.crop((x0, int(L - top), min(x1, P['W']), int(L + bot))), (0, 0))
        out.paste(crop.resize((int(crop.width * f), sh), Image.LANCZOS), (70, Y + pad))
        d.text((4, Y + pad + sh // 3), f'L{li}' + ('' if k0 == 0 else '+'), fill=0, font=F)
        for k, c in enumerate(cl, start=k0):
            a, b = 70 + (c['x0'] - x0) * f, 70 + (c['x1'] - x0) * f
            d.rectangle([a - 1, Y + pad, b, Y + pad + sh - 1], outline=170)
            d.text((a, Y + 1 if k % 2 == 0 else Y + pad + sh + 1), str(k), fill=0, font=F)
        d.line([0, Y + rh - 1, out.width, Y + rh - 1], fill=120)
    out.save('grid.png')
    print('grid.png:', ', '.join(f'line {li} = {sum(len(w) for w in C[li])} groups' for li in lines),
          '(a line continues in the strip marked +)')


# ---------------------------------------------------------------- cluster
def box_alpha(c, g, lab, paper, inkv):
    y0, y1, x0, x1 = c['y0'], c['y1'], c['x0'], c['x1']
    m = np.isin(lab[y0:y1, x0:x1], c['ids'])
    return np.clip((paper - 20 - g[y0:y1, x0:x1]) / (paper - 20 - inkv), 0, 1) * nd.binary_dilation(m, iterations=2)


def cluster(threshold=0.5, show=12):
    """Group all letter boxes of the page by shape, size and position on the line, so whole groups can be
    labelled at once. Writes clusters.json and clusters.png (the most unusual members of each group first)."""
    for f, h in (('page.json', 'run analyze first'), ('clusters.pkl', 'run segment first')): need(f, h)
    from scipy.cluster.hierarchy import linkage, fcluster
    P = json.load(open('page.json')); C = pickle.load(open('clusters.pkl', 'rb')); lab = np.load('labels_map.npy')
    im, g, _ = load_gray(P['image']); sp = P['spacing']; inkv = float(np.mean(P['ink_rgb']))
    boxes, feats = [], []
    for li, ws in C.items():
        cl = [c for w in ws for c in w]
        if len(cl) < 3: continue
        L = P['ruled'][li]
        for i, c in enumerate(cl):
            if c['x1'] - c['x0'] > 1.6 * sp: continue                 # long joined groups: label those in grid.png
            a = box_alpha(c, g, lab, P['bg'], inkv)
            if a.sum() < 4: continue
            geo = np.array([c['y1'] - c['y0'], c['y1'] - L, c['x1'] - c['x0']], float) / sp
            parts = min(3, components(a)[1])                          # i, j, ä have more than one piece
            feats.append(np.concatenate([_norm(a).ravel(), geo * np.array([2.2, 2.2, 1.0]), [0.6 * parts]]))
            boxes.append((li, i, c))
    if len(boxes) < 4: fail('too few letter boxes to group - use grid instead')
    F = np.array(feats)
    ids = fcluster(linkage(F, method='average'), threshold, criterion='distance')
    groups = {}
    for k, b, f in zip(ids, boxes, F): groups.setdefault(int(k), []).append((b, f))
    groups = sorted((v for v in groups.values() if len(v) >= 2), key=len, reverse=True)
    out = {}
    for n, mem in enumerate(groups, 1):
        cen = np.mean([f for _, f in mem], axis=0)
        mem.sort(key=lambda bf: -float(np.linalg.norm(bf[1] - cen)))   # most unusual first
        out[str(n)] = [[b[0], b[1]] for b, _ in mem]
    json.dump(out, open('clusters.json', 'w'))
    # picture: one row per group, its most unusual members numbered
    f = 46 / sp; top, bot = 1.0 * sp, 0.45 * sp; rh = int((top + bot) * f) + 18
    Fn = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 13) if os.path.exists('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf') else ImageFont.load_default()
    cw, cols = 760, 2; rows = (len(groups) + cols - 1) // cols
    sheet_ = Image.new('L', (cw * cols, max(1, rows) * rh), 255); d = ImageDraw.Draw(sheet_)
    for n, mem in enumerate(groups):
        X, Y = (n // rows) * cw, (n % rows) * rh
        d.text((X + 4, Y + rh // 3), f'C{n + 1}', fill=0, font=Fn); d.text((X + 4, Y + rh // 3 + 15), f'({len(mem)})', fill=90, font=Fn)
        x = X + 52
        for j, ((li, i, c), _) in enumerate(mem[:show]):
            L = P['ruled'][li]
            crop = im.convert('L').crop((c['x0'] - 2, int(L - top), c['x1'] + 2, int(L + bot)))
            crop = crop.resize((max(1, int(crop.width * f)), int((top + bot) * f)), Image.LANCZOS)
            if x + crop.width > X + cw - 8: break
            sheet_.paste(crop, (x, Y + 14)); d.text((x, Y), str(j), fill=0, font=Fn)
            x += crop.width + 10
        d.line([X, Y + rh - 1, X + cw - 10, Y + rh - 1], fill=200)
    sheet_.save('clusters.png')
    n_in = sum(len(m) for m in groups)
    print(f'clusters.png: {len(groups)} groups with {n_in} of {len(boxes)} boxes (most unusual members shown first). '
          'Label a group with {"cluster": N, "token": "e"} in labels.json; add "except": [numbers] for members that '
          'are a different letter; skip groups that are mixed or unclear.')


# ---------------------------------------------------------------- extract
def extract(labels_path, text_path=None):
    for f, h in (('page.json', 'run analyze first'), ('clusters.pkl', 'run segment first'), (labels_path, 'write the labels first')):
        need(f, h)
    P = json.load(open('page.json'))
    _, g, _ = load_gray(P['image'])
    C = pickle.load(open('clusters.pkl', 'rb')); lab = np.load('labels_map.npy')
    labels = json.load(open(labels_path, encoding='utf-8'))
    paper = P['bg']; inkv = float(np.mean(P['ink_rgb']))
    glyphs = {}
    # labels by group (cluster) fill the boxes that no line label covers
    explicit = {(int(e['line']), int(k)) for e in labels if 'line' in e
                for k in (range(len(e['tokens'].split())) if 'tokens' in e else e['map'])}
    by_line = {}
    for e in labels:
        if 'cluster' not in e: continue
        need('clusters.json', 'run cluster first')
        CJ = json.load(open('clusters.json'))
        if str(e['cluster']) not in CJ: fail(f'cluster {e["cluster"]} does not exist (see clusters.png)')
        skip = set(int(x) for x in e.get('except', []))
        for j, (li, i) in enumerate(CJ[str(e['cluster'])]):
            if j in skip or (li, i) in explicit: continue
            by_line.setdefault(li, {})[str(i)] = e['token']
    labels = [e for e in labels if 'cluster' not in e] + [dict(line=li, map=m) for li, m in by_line.items()]
    for entry in labels:
        li = int(entry['line'])
        if li not in C: fail(f'line {li} has no letter groups (see the segment list)')
        L = P['ruled'][li]; scale = float(entry.get('scale', 1.0))
        cl = [c for w in C[li] for c in w]
        if 'tokens' in entry:
            toks = entry['tokens'].split()
            if len(toks) != len(cl):
                sys.exit(f'line {li}: {len(toks)} tokens but {len(cl)} groups - fix labels.json')
            spec = dict(enumerate(toks))
        else:
            spec = {int(k): v for k, v in entry['map'].items()}
        for i, t in spec.items():
            if t == '?': continue
            c = cl[i]; y0, y1, x0, x1 = c['y0'], c['y1'], c['x0'], c['x1']
            m = np.isin(lab[y0:y1, x0:x1], c['ids'])
            md = nd.binary_dilation(m, iterations=2)
            a = np.clip((paper - 20 - g[y0:y1, x0:x1]) / (paper - 20 - inkv), 0, 1) * md
            if i >= len(cl): fail(f'line {li}: box {i} does not exist (the line has {len(cl)} boxes)')
            gl = dict(a=a, dy=float(y0 - L), w=x1 - x0, line=li)
            if scale != 1.0: gl = rescale(gl, scale)
            gl['src'] = (li, i)
            glyphs.setdefault(t, []).append(gl)
    pickle.dump(glyphs, open('glyphs.pkl', 'wb'))
    print('samples:', {k: len(v) for k, v in sorted(glyphs.items())})
    sus = check_labels(glyphs)
    if sus:
        print('CHECK these labels (shape does not fit the letter) - look at them in grid.png, fix labels.json or use "?":')
        for (li, i), t, why in sus[:20]: print(f'  line {li} box {i} {t!r}: {why}')
        if len(sus) > 20: print(f'  ... and {len(sus) - 20} more')
    if text_path:
        print(coverage(glyphs, open(text_path, encoding='utf-8').read()))
    else:
        have = set(''.join(glyphs))
        wanted = set('abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789')
        print('missing characters (will use fallback):', ''.join(sorted(wanted - have)))


def check_labels(glyphs):
    """Flag samples whose size or position does not fit their label: an 'a' that reaches far below the line,
    a 'b' as small as an 'o', a 'g' without a descender, or one sample far wider than the others."""
    singles = {k: v for k, v in glyphs.items() if len(k) == 1 and k.isalnum()}
    xs = [g for k in XH for g in singles.get(k, [])]
    if len(xs) < 5: return []
    xh = float(np.median([g['a'].shape[0] for g in xs]))
    base = float(np.median([g['dy'] + g['a'].shape[0] for g in xs]))
    tall = [g['a'].shape[0] for k in ASC for g in singles.get(k, [])]
    asc_h = float(np.median(tall)) if len(tall) >= 3 else 1.5 * xh     # this writer's usual ascender height
    small = lambda h: h < 1.08 * xh and h < 0.8 * asc_h
    out = []
    for k, v in singles.items():
        ws = np.array([g['a'].shape[1] for g in v], float); mw = float(np.median(ws))
        for g, w in zip(v, ws):
            h = g['a'].shape[0]; bottom = g['dy'] + g['a'].shape[0]; top = g['dy']; why = None
            if k in XH and h > 1.6 * xh: why = 'too tall for a small letter'
            elif k in XH and bottom > base + 0.45 * xh: why = 'reaches below the line'
            elif k in DESC and bottom < base + 0.25 * xh: why = 'has no part below the line'
            elif (k in ASC or k.isupper() or k.isdigit()) and small(h) and k.lower() not in LIKE_UPPER:
                why = 'as small as a small letter'
            elif k in XH and top < base - 1.7 * xh: why = 'sits too high'
            elif len(v) >= 3 and k not in 'lIi1j!f' and (w > 2.0 * mw or w < 0.4 * mw):
                why = 'much wider or narrower than its other samples'
            if why and 'src' in g: out.append((g['src'], k, why))
    return sorted(out)


def coverage(glyphs, text):
    """Which letters of the text still need samples. Lowercase letters want 2-6 variants (more for frequent ones),
    so the page keeps the same variety as with a fully labelled sample."""
    from collections import Counter
    used = Counter(c for c in text if c.isalnum())
    single = {k: len(v) for k, v in glyphs.items() if len(k) == 1}
    inside = set(''.join(k for k in glyphs if len(k) > 1))
    swap = lambda c: c.lower() if c.isupper() else c.upper()
    lacking = [c for c in sorted(used, key=lambda c: -used[c])
               if single.get(c, 0) < (min(6, 2 + used[c] // 10) if c.islower() else 1)
               and not (c.isupper() and c.lower() in LIKE_UPPER and single.get(c.lower(), 0))
               and not (c in UMLAUT and single.get(UMLAUT[c], 0)) and not (c in ACCENTS and single.get(ACCENTS[c][0], 0))
               and not (c == '0' and single.get('O', 0)) and not (c == '1' and (single.get('l') or single.get('I')))]
    weak = [c for c in lacking if single.get(c, 0) or c in inside]
    none = [c for c in lacking if c not in weak]
    must = [c for c in lacking if c in "abcdefghijklmnopqrstuvwxyz" and (c in none or used[c] >= 10)]
    if not lacking:
        return 'coverage: every letter of the text has enough samples. Stop labelling.'
    msg = (f'coverage: few variants for {"".join(weak) or "-"}; none for {"".join(none) or "-"} (most frequent first). ')
    if 'ß' in none:
        msg += ('ß has no sample: label a line with ß if the page has one; otherwise it comes from the font '
                '(tell the user: one handwritten line like "Straße, groß, weiß" replaces it). ')
    if must:
        return msg + f'Label 3 more lines for {"".join(must)} - stop if the last batch did not reduce this list or 12 lines are labelled.'
    return msg + 'Enough to render: the rest is derived or comes from the font. Stop labelling.'


def rescale(g, f):
    a = Image.fromarray((g['a'] * 255).astype(np.uint8))
    a = a.resize((max(1, int(a.width * f)), max(1, int(a.height * f))), Image.LANCZOS)
    bottom = g['dy'] + g['a'].shape[0]
    return dict(a=np.asarray(a) / 255., dy=bottom - a.height, w=a.width, line=g.get('line'))


# ---------------------------------------------------------------- sheet
def sheet(text_path=None, key=None):
    G = pickle.load(open('glyphs.pkl', 'rb'))
    F = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 12) if os.path.exists('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf') else ImageFont.load_default()
    keys = sorted(G)
    if text_path:   # only what the text needs: its letters, and groups made of its letters
        t = open(text_path, encoding='utf-8').read()
        keys = [k for k in keys if len(k) == 1 and k in t]
    if key:         # one letter with all its samples, wrapped over several rows
        keys = []; allg = G.get(key, [])
        for i in range(0, len(allg), 8): G[f'{key}#{i}'] = allg[i:i + 8]; keys.append(f'{key}#{i}')
    # three columns, at most 8 samples a key: one readable image instead of a very long strip
    cw, rh, cols = 520, 78, 3
    rows = (len(keys) + cols - 1) // cols
    img = Image.new('L', (cw * cols, rh * max(1, rows)), 255); d = ImageDraw.Draw(img)
    for n, k in enumerate(keys):
        X, Y = (n // rows) * cw, (n % rows) * rh
        d.text((X + 4, Y + 30), repr(k), fill=0, font=F); x = X + 56
        for j, gl in enumerate(G[k][:8]):
            im = Image.fromarray((255 - gl['a'] * 255).astype(np.uint8))
            if im.height > rh - 14: im = im.resize((max(1, im.width * (rh - 14) // im.height), rh - 14))
            if x + im.width > X + cw - 6: break
            d.text((x, Y + 1), str(j + (int(k.split('#')[1]) if '#' in k else 0)), fill=0, font=F)
            img.paste(im, (x, Y + 13 + max(0, min(rh - 14 - im.height, int(gl['dy'] + 50))))); x += max(im.width, 20) + 8
        d.line([X, Y + rh - 1, X + cw - 10, Y + rh - 1], fill=225)
    img.save('sheet.png'); print('sheet.png written,', len(keys), 'keys')


def save_profile(zip_path):
    """Pack this skill plus the user's cut-out letters into one installable ZIP, so their handwriting
    is available in every chat without uploading the sample again. Private: never publish it."""
    import zipfile
    root = os.path.normpath(os.path.join(HERE, '..'))
    P = json.load(open('page.json'))
    img = P.get('image', '')
    ext = os.path.splitext(img)[1] or '.jpg'
    P['image'] = 'sample' + ext                       # relative: the profile is copied into hw_work/
    P.pop('source', None)
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as z:
        for base, dirs, files in os.walk(root):
            dirs[:] = [d for d in dirs if not d.startswith('.') and d not in ('__pycache__', 'profile', 'hw_work', 'tests')]
            for f in files:
                if f.startswith('.'): continue
                full = os.path.join(base, f)
                z.write(full, os.path.join('handwriting-homework', os.path.relpath(full, root)))
        z.writestr('handwriting-homework/profile/page.json', json.dumps(P, indent=1))
        for f in ('glyphs.pkl', 'clusters.pkl', 'cleanup.json', 'labels.json'):
            if os.path.exists(f): z.write(f, 'handwriting-homework/profile/' + f)
        if os.path.exists(img): z.write(img, 'handwriting-homework/profile/sample' + ext)
    print(f'{zip_path} written: the skill with this handwriting built in (profile/). Private - do not publish.')


def preview(page):
    im = Image.open(page).convert('L'); f = 1000 / im.width
    im.resize((1000, int(im.height * f)), Image.LANCZOS).save('preview.png'); print('preview.png written')


# ---------------------------------------------------------------- render helpers
def components(a):
    labm, n = nd.label(a > 0.3)
    return labm, n


def stroke_width(a):
    m = np.pad(a > 0.4, 2)          # padded: a stroke touching the crop edge must not count as endless
    if m.sum() < 5: return 3.0
    dt = nd.distance_transform_edt(m)
    return float(2 * np.percentile(dt[m], 90))


def thin_to(a, sw, limit=1.3):
    """Erode a letter that is clearly bolder than the writer's usual pen width."""
    for _ in range(2):
        if stroke_width(a) <= limit * sw: break
        a = nd.grey_erosion(a, footprint=np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], bool))
    return a


def match_weight(a, target):
    """Make a letter's pen width and darkness match the writer's: font letters, enlarged capitals and
    outlier samples otherwise look thinner, bolder or paler than the rest of the page."""
    cross = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], bool)
    a = np.pad(a, 3)
    cands = [a]
    for _ in range(3):                                   # thicker: +1 px (2x2) and +2 px (cross) steps
        b = cands[-1]
        cands += [np.maximum(b, nd.grey_dilation(b, size=(2, 2))), nd.grey_dilation(b, footprint=cross)]
    ink0 = float(a.sum()); b = a
    for _ in range(2):                                   # thinner, but never so far that it pales or breaks
        b = nd.grey_erosion(b, footprint=cross)
        if b.sum() < 0.6 * ink0: break
        cands.append(b)
    best = min(cands, key=lambda c: abs(stroke_width(c) - target))
    ink = best[best > 0.1]
    if ink.size: best = best / max(0.3, float(np.percentile(ink, 95)))
    return crop_alpha(np.clip(best, 0, 1))


def make_neat(G, F, base, xh, xtop, cap_h, sw, desc):
    """'Neater' handwriting: same letters, but more even sizes and pen weight.
    F in 0..1 pulls every sample's height toward a target (x-height letters -> x-height,
    capitals -> capital height, others -> their own median) and drops extreme outliers."""
    digits = [g['a'].shape[0] for k, v in G.items() if len(k) == 1 and k.isdigit() for g in v]
    dig_h = float(np.median(digits)) if digits else cap_h
    out = {}
    for k, v in G.items():
        if len(k) != 1 or k in PUNCT or k in "'\"":
            out[k] = v; continue
        hs = np.array([g['a'].shape[0] for g in v], float); med = float(np.median(hs))
        if len(v) >= 4:   # drop samples far bigger or smaller than the rest
            keep = [g for g, h in zip(v, hs) if 0.72 <= h / med <= 1.35]
            if len(keep) >= 3: v = keep
        if k in XH: T = xh
        elif k.isupper(): T = 0.5 * med + 0.5 * cap_h
        elif k.isdigit(): T = 0.5 * med + 0.5 * dig_h
        else: T = med
        nv = []
        for g in v:
            h = g['a'].shape[0]
            f = (T / h) ** F
            a = scale_keep_stroke(g['a'], f, sw) if abs(f - 1) > 0.04 else g['a']
            g2 = dict(g, a=a, w=a.shape[1])
            if k in desc - {'f', 'j'}: g2['dy'] = xtop
            elif k in desc: g2['dy'] = g['dy'] + h - a.shape[0] if k == 'j' else g['dy']
            else: g2['dy'] = base - a.shape[0]
            nv.append(g2)
        out[k] = nv
    return out


def prepare(G, P, cleanup, neat=0.0):
    sp = P['spacing']
    for k, v in cleanup.get('rename', {}).items():
        if k in G: G.setdefault(v, []).extend(G.pop(k))
    for k, idx in cleanup.get('drop', {}).items():
        if k in G: G[k] = [g for j, g in enumerate(G[k]) if j not in set(idx)]
    for k in cleanup.get('remove_keys', []): G.pop(k, None)
    G = {k: v for k, v in G.items() if v}
    # 0) strip stray marks: tiny separate pieces in letters that are written in one stroke
    multi = set('ijäöüÄÖÜ!?:;"%=') | PUNCT
    for k, v in G.items():
        if any(c in multi for c in k): continue
        for g in v:
            labm, n = nd.label(g['a'] > 0.3)
            if n < 2: continue
            sizes = nd.sum(np.ones_like(labm), labm, range(1, n + 1))
            keep = np.isin(labm, [j + 1 for j, sz in enumerate(sizes) if sz >= 0.2 * sizes.max()])
            g['a'] = g['a'] * nd.binary_dilation(keep, iterations=2)
    # 1) per source line baseline offset (median bottom of x-height letters)
    bottoms = {}
    for k, v in G.items():
        if k in XH:
            for g in v: bottoms.setdefault(g['line'], []).append(g['dy'] + g['a'].shape[0])
    allb = [b for v in bottoms.values() for b in v]
    base = float(np.median(allb)) if allb else -0.18 * sp
    for k, v in G.items():
        for g in v:
            if g['line'] in bottoms: g['dy'] += base - float(np.median(bottoms[g['line']]))
    xh = float(np.median([g['a'].shape[0] for k in XH for g in G.get(k, [])])) if any(k in G for k in XH) else 0.2 * sp
    xtop = base - xh
    # does this writer's f go below the line?
    f_desc = False
    if 'f' in G:
        fb = np.median([g['dy'] + g['a'].shape[0] for g in G['f']])
        f_desc = fb > base + 0.25 * xh
    desc = DESC | ({'f'} if f_desc else set())
    # 2) drop multi-letter groups containing descenders (they break the baseline)
    for k in list(G):
        if len(k) > 1 and any(c in desc for c in k): G.pop(k)
    # 3) snap baselines: no-descender glyphs sit on the line, descender letters hang from x-height
    for k, v in G.items():
        if any(c in PUNCT for c in k): continue
        if len(k) == 1 and k in desc - {'f', 'j'}:
            for g in v: g['dy'] = xtop - 0.0
            continue
        if any(c in desc for c in k): continue
        for g in v: g['dy'] = base - g['a'].shape[0]
    # 4) i / j: prefer samples that kept their dot
    for k in ('i', 'j'):
        if k in G:
            dotted = [g for g in G[k] if components(g['a'])[1] >= 2]
            if dotted: G[k] = dotted
    # 5) quotes: use the larger samples only
    if "'" in G:
        mx = max(g['a'].shape[0] for g in G["'"])
        G["'"] = [g for g in G["'"] if g['a'].shape[0] >= 0.75 * mx]
    if '0' not in G and 'O' in G: G['0'] = G['O']
    caps = [g['a'].shape[0] for k, v in G.items() if len(k) == 1 and k.isupper() for g in v]
    cap_h = float(np.median(caps)) if caps else 1.45 * xh
    sw = float(np.median([stroke_width(g['a']) for k in XH for g in G.get(k, [])[:6]])) if any(k in G for k in XH) else 3
    if neat > 0:
        G = make_neat(G, neat, base, xh, xtop, cap_h, sw, desc)
    # the writer's typical pen width over all real single letters; outlier samples are brought to it
    widths = {id(g): stroke_width(g['a']) for k, v in G.items() if len(k) == 1 and k not in PUNCT for g in v}
    pen = float(np.median(list(widths.values()))) if widths else sw
    for k, v in G.items():
        if len(k) != 1 or k in PUNCT: continue
        for g in v:
            w0 = widths.get(id(g), pen)
            if w0 > 1.35 * pen or w0 < 0.75 * pen:
                bottom = g['dy'] + g['a'].shape[0]
                g['a'] = match_weight(g['a'], pen); g['w'] = g['a'].shape[1]; g['dy'] = bottom - g['a'].shape[0]
    for ch in cleanup.get('use_font', []): G.pop(ch, None)   # characters the user wants from the font
    return G, dict(base=base, xh=xh, xtop=xtop, cap_h=cap_h, sw=sw, pen=pen, f_desc=f_desc,
                   use_font=set(cleanup.get('use_font', [])))


def slant_of(a):
    """Lean of a letter: horizontal shift per pixel upward (tan of the angle; > 0 leans right)."""
    ys, xs = np.nonzero(a > 0.4)
    if len(ys) < 10: return None
    y = ys - ys.mean(); x = xs - xs.mean(); vy = float((y * y).mean())
    return float(-(x * y).mean() / vy) if vy else None


STEMS = 'lbdhkI1'


def writer_slant(G):
    v = [slant_of(g['a']) for k in STEMS for g in G.get(k, [])]
    v = [x for x in v if x is not None]
    return float(np.median(v)) if len(v) >= 3 else 0.0


def shear_alpha(a, sh, yb):
    """Lean a letter by sh (tan) around its baseline row yb, keeping the baseline where it is."""
    h, w = a.shape; pad = int(math.ceil(abs(sh) * max(abs(yb), abs(h - yb)))) + 1
    out = nd.affine_transform(a, [[1, 0], [sh, 1]], offset=[0, -(pad + sh * yb)], output_shape=(h, w + 2 * pad), order=1)
    cols = np.where(out.max(0) > 0.02)[0]
    return out[:, cols[0]:cols[-1] + 1] if len(cols) else out


def vary_glyph(g, f, sh, base):
    """Same letter, slightly larger/smaller and leaning a little more or less: real writing is never identical."""
    a = g['a']; yb = base - g['dy']               # baseline row inside the letter
    if abs(f - 1) > 0.012:
        a = resize_alpha(a, h=a.shape[0] * f, w=a.shape[1] * f); yb *= f
    if abs(sh) * a.shape[0] >= 0.8:
        a = shear_alpha(a, sh, yb)
    return dict(g, a=a, w=a.shape[1], dy=base - yb)


def _norm(a, n=32):
    a = crop_alpha(a); h, w = a.shape; f = (n - 4) / max(h, w)
    im = resize_alpha(a, h=max(1, h * f), w=max(1, w * f))
    out = np.zeros((n, n)); y, x = (n - im.shape[0]) // 2, (n - im.shape[1]) // 2
    out[y:y + im.shape[0], x:x + im.shape[1]] = im
    out = nd.gaussian_filter(out, 1.2); out -= out.mean()
    return out / (np.linalg.norm(out) or 1)


class Fallback:
    """Font letters for what the writer never wrote. Picks the bundled handwriting font that looks most like
    the writer's own letters and leans it like the writer does."""
    def __init__(self, M, G=None, font='auto'):
        self.M = M; self.cache = {}
        self.slant = writer_slant(G or {})
        if font != 'auto':
            hit = [k for k in FONTS if k.lower().startswith(font.lower())]
            if not hit: fail(f'font {font!r} not found; choose one of {", ".join(FONTS)}')
            self.name = hit[0]
        else:
            self.name = self.choose(G or {}) if len(FONTS) > 1 else next(iter(FONTS))
        self.F = self.sized(FONTS[self.name])
        self.font_slant = float(np.median([slant_of(self.raw(c)[0]) or 0 for c in 'lbdhk']))

    def sized(self, path):
        size = 20
        while size < 200:
            F = ImageFont.truetype(path, size)
            bb = F.getbbox('H')
            if bb[3] - bb[1] >= self.M['cap_h']: break
            size += 1
        return F

    def raw(self, ch, F=None):
        F = F or self.F
        im = Image.new('L', (int(F.size * 3), int(F.size * 2)), 0); d = ImageDraw.Draw(im)
        d.text((F.size // 2, F.size // 4), ch, fill=255, font=F)
        a = np.asarray(im) / 255.; bb = im.getbbox()
        if not bb: return None, None
        return a[bb[1]:bb[3], bb[0]:bb[2]], (bb, F.size // 4 + F.getmetrics()[0])

    def choose(self, G):
        letters = [k for k in G if len(k) == 1 and k.isalpha()][:30]
        if len(letters) < 5: return 'ShadowsIntoLight' if 'ShadowsIntoLight' in FONTS else next(iter(FONTS))
        best, scores = None, {}
        for name, path in FONTS.items():
            F = self.sized(path)
            fs = float(np.median([slant_of(self.raw(c, F)[0]) or 0 for c in 'lbdhk']))
            sc = []
            for k in letters:
                a, _ = self.raw(k, F)
                if a is None: continue
                fa = _norm(shear_alpha(a, self.slant - fs, a.shape[0]))
                sc.append(max(float((fa * _norm(g['a'])).sum()) for g in G[k][:4]))
            scores[name] = float(np.mean(sc)) if sc else -1
        self.scores = scores
        return max(scores, key=scores.get)

    def glyph(self, ch):
        if ch in self.cache: return self.cache[ch]
        a, info = self.raw(ch)
        if a is None: return None
        (bb0, baseline_y) = info
        h0 = a.shape[0]; t0 = bb0[1] - baseline_y
        # same lean, pen width and darkness as the writer's own letters
        if abs(self.slant - self.font_slant) > 0.02:
            a = shear_alpha(a, self.slant - self.font_slant, -t0)
        a = crop_alpha(match_weight(np.pad(a, 4), self.M['pen']))
        # keep the glyph centred where the font put it (thickening grows it by a pixel or two)
        g = dict(a=a, dy=self.M['base'] + t0 - (a.shape[0] - h0) / 2, w=a.shape[1], line=-1)
        self.cache[ch] = g
        return g


# ---------------------------------------------------------------- characters derived from the writer's own strokes
def compose(parts):
    """parts: list of (alpha, x, top_y) in a local frame (top_y relative to the baseline). Returns a glyph."""
    x0 = min(p[1] for p in parts); y0 = min(p[2] for p in parts)
    x1 = max(p[1] + p[0].shape[1] for p in parts); y1 = max(p[2] + p[0].shape[0] for p in parts)
    a = np.zeros((int(round(y1 - y0)) + 1, int(round(x1 - x0)) + 1))
    for al, x, y in parts:
        yy, xx = int(round(y - y0)), int(round(x - x0))
        reg = a[yy:yy + al.shape[0], xx:xx + al.shape[1]]
        reg[:] = np.maximum(reg, al[:reg.shape[0], :reg.shape[1]])
    return dict(a=a, dy=float(y0), w=a.shape[1], line=-2)


def crop_alpha(a):
    ys, xs = np.where(a > 0.05)
    return a[ys.min():ys.max() + 1, xs.min():xs.max() + 1] if len(ys) else a


def resize_alpha(a, h=None, w=None):
    im = Image.fromarray((a * 255).astype(np.uint8))
    H0, W0 = a.shape
    h = h or H0; w = w or W0
    return np.asarray(im.resize((max(1, int(round(w))), max(1, int(round(h)))), Image.LANCZOS)) / 255.


def scale_keep_stroke(a, f, sw):
    """Scale a letter by f but keep the pen width (plain scaling would make strokes f times thicker)."""
    out = resize_alpha(a, h=a.shape[0] * f, w=a.shape[1] * f)
    r = int(round(sw * (f - 1) / 2 * 0.5))  # gentle: stronger erosion breaks thin joins
    if r >= 1:
        Y, X = np.ogrid[-r:r + 1, -r:r + 1]
        out = nd.grey_erosion(out, footprint=(X * X + Y * Y) <= r * r)
        out = nd.grey_dilation(out, size=(2, 2)) * 0.5 + out * 0.5   # soften the eroded edge
    ink = out[out > 0.1]
    if ink.size: out = out / max(0.3, float(np.percentile(ink, 95)))   # same darkness as the writer's pen
    return np.clip(out, 0, 1)


class Deriver:
    """Builds punctuation and missing characters from strokes the writer actually made
    (i-dots, the stem of l, the curve of c, ...) before falling back to a font."""
    def __init__(self, G, M, rnd):
        self.G, self.M, self.rnd = G, M, rnd
        self.dots = []
        for g in G.get('.', []): self.dots.append(crop_alpha(g['a']))
        for g in G.get('i', []) + G.get('j', []):
            labm, n = components(g['a'])
            if n >= 2:
                tops = [np.where(labm == k)[0].min() for k in range(1, n + 1)]
                k = int(np.argmin(tops)) + 1          # the dot is the highest part of i / j
                self.dots.append(crop_alpha(g['a'] * (nd.binary_dilation(labm == k, iterations=1))))
        # real dots are at least about one pen width; tiny specks are noise
        self.dots = [d for d in self.dots if min(d.shape) >= 0.6 * M['sw']]
        # a long dash-like dot makes ":" look like ";" -- keep the round ones when there are enough
        round_ = [d for d in self.dots if max(d.shape) <= 1.6 * min(d.shape)]
        if len(round_) >= 3: self.dots = round_
        if not self.dots:
            r = max(1, int(round(M['sw'] / 2))); Y, X = np.ogrid[-r:r + 1, -r:r + 1]
            self.dots = [((X * X + Y * Y) <= r * r).astype(float)]
        self.stems = [crop_alpha(g['a']) for k in ('l', 'I', '1') for g in G.get(k, [])]
        # i without its dot, for accented i (í, î, ï ...)
        self.dotless = []
        for g in G.get('i', []):
            labm, n = components(g['a'])
            if n >= 2:
                tops = [np.where(labm == k)[0].min() for k in range(1, n + 1)]
                k = int(np.argmin(tops)) + 1
                body = g['a'] * ~nd.binary_dilation(labm == k, iterations=2)
                ys = np.where(body.max(1) > 0.05)[0]
                if len(ys): self.dotless.append(dict(g, a=body[ys[0]:ys[-1] + 1], dy=g['dy'] + ys[0]))

    def dotless_i(self):
        if self.dotless: return self.rnd.choice(self.dotless)
        if self.stems:
            s0 = self.rnd.choice(self.stems); a = resize_alpha(s0, h=self.M['xh'], w=s0.shape[1])
            return dict(a=a, dy=self.M['base'] - a.shape[0], w=a.shape[1], line=-2)
        return None

    def accent(self, kind):
        """Accent marks drawn with the writer's pen width."""
        xh = self.M['xh']; rnd = self.rnd
        if kind == 'acute': return self.stroke_line(0.38 * xh, 58 + rnd.uniform(-6, 6))
        if kind == 'grave': return self.stroke_line(0.38 * xh, 122 + rnd.uniform(-6, 6))
        if kind in ('circ', 'caron'):
            l, r = self.stroke_line(0.3 * xh, 55), self.stroke_line(0.3 * xh, 125)
            g = compose([(l, 0, 0), (r, l.shape[1] * 0.75, 0)])['a']
            return g[::-1] if kind == 'caron' else g
        if kind == 'tilde':
            sw = max(2, self.M['sw']); S = 4; w = 0.7 * xh; h = 0.18 * xh
            im = Image.new('L', (int((w + 2 * sw) * S), int((h + 2 * sw) * S)), 0); d = ImageDraw.Draw(im)
            pts = [((sw + t * w) * S, (sw + h / 2 - h / 2 * math.sin(2 * math.pi * t)) * S) for t in np.linspace(0, 1, 24)]
            d.line(pts, fill=255, width=int(sw * S), joint='curve')
            return crop_alpha(np.asarray(im.resize((im.width // S, im.height // S), Image.LANCZOS)) / 255.)
        if kind == 'ring':
            sw = max(2, self.M['sw']); S = 4; r = 0.16 * xh
            n = int((2 * r + 2 * sw) * S); im = Image.new('L', (n, n), 0); d = ImageDraw.Draw(im)
            d.ellipse([sw * S, sw * S, n - sw * S, n - sw * S], outline=255, width=int(sw * S))
            return crop_alpha(np.asarray(im.resize((n // S, n // S), Image.LANCZOS)) / 255.)
        if kind == 'cedilla': return self.comma_alpha()
        return None

    def dot(self):
        return self.rnd.choice(self.dots)

    def stroke_line(self, length, angle_deg):
        sw = max(2, self.M['sw']); L = int(length) + 2 * int(sw) + 4
        im = Image.new('L', (L * 4, L * 4), 0); d = ImageDraw.Draw(im)
        c = L * 2; ang = np.radians(angle_deg)
        dx, dy = np.cos(ang) * length * 2, -np.sin(ang) * length * 2
        d.line([(c - dx, c - dy), (c + dx, c + dy)], fill=255, width=int(sw * 4))
        im = im.resize((L, L), Image.LANCZOS)
        return crop_alpha(np.asarray(im) / 255.)

    def comma_alpha(self):
        if "'" in self.G: return crop_alpha(self.rnd.choice(self.G["'"])['a'])
        dot = self.dot(); tail = self.stroke_line(0.3 * self.M['xh'], 65)
        return crop_alpha(compose([(dot, tail.shape[1] * 0.45, 0), (tail, 0, dot.shape[0] * 0.4)])['a'])

    def get(self, ch):
        G, M, rnd = self.G, self.M, self.rnd
        base, xh, cap = M['base'], M['xh'], M['cap_h']
        if ch == '.':
            d = self.dot(); return compose([(d, 0, base - d.shape[0])])
        if ch == ':':
            d1, d2 = self.dot(), self.dot()
            return compose([(d1, 0, base - xh * 0.95), (d2, 0, base - d2.shape[0])])
        if ch == ',':
            c = self.comma_alpha(); return compose([(c, 0, base - c.shape[0] * 0.35)])
        if ch == ';':
            c = self.comma_alpha(); d = self.dot()
            return compose([(d, c.shape[1] * 0.2, base - xh * 0.85), (c, 0, base - c.shape[0] * 0.35)])
        if ch in "'’‘":
            if ',' in G: c = crop_alpha(rnd.choice(G[','])['a'])
            elif self.stems: s0 = rnd.choice(self.stems); c = s0[:max(3, int(s0.shape[0] * 0.35))]
            else: return None
            return compose([(c, 0, base - cap)])
        if ch == '!' and self.stems:
            s0 = rnd.choice(self.stems); st = s0[:int(s0.shape[0] * 0.72)]; d = self.dot()
            st = resize_alpha(st, h=cap * 0.66, w=st.shape[1])
            return compose([(st, 0, base - cap), (d, (st.shape[1] - d.shape[1]) / 2, base - d.shape[0])])
        if ch in '-–':
            ln = self.stroke_line((0.75 if ch == '-' else 1.2) * xh, rnd.uniform(-4, 4))
            return compose([(ln, 0, base - xh * 0.5 - ln.shape[0] / 2)])
        if ch in '()':
            h = cap * 1.35; w = h * 0.32; sw = max(2, M['sw']); S = 4
            im = Image.new('L', (int((w * 2 + sw * 2) * S), int((h + sw * 2) * S)), 0); d = ImageDraw.Draw(im)
            box = [sw * S, sw * S, (w * 2 + sw) * S, (h + sw) * S]
            d.arc(box, 100 + rnd.uniform(-5, 5), 260 + rnd.uniform(-5, 5), fill=255, width=int(sw * S))
            a = crop_alpha(np.asarray(im.resize((im.width // S, im.height // S), Image.LANCZOS)) / 255.)
            if ch == ')': a = a[:, ::-1]
            return compose([(a, 0, base - cap * 1.1)])
        if ch == '0':
            for k in ('O', 'o'):
                if k in G:
                    o = crop_alpha(rnd.choice(G[k])['a']); o = resize_alpha(o, h=cap, w=o.shape[1] * cap / max(1, o.shape[0]) * 0.85)
                    return compose([(o, 0, base - cap)])
        if ch in '1Il|' and self.stems:
            s0 = rnd.choice(self.stems); h = cap if ch != 'l' else max(cap, s0.shape[0])
            s0 = resize_alpha(s0, h=h, w=s0.shape[1]); return compose([(s0, 0, base - h)])
        return None


UMLAUT = {'ä': 'a', 'ö': 'o', 'ü': 'u', 'Ä': 'A', 'Ö': 'O', 'Ü': 'U', 'ë': 'e', 'ï': 'i', 'ÿ': 'y', 'Ë': 'E', 'Ï': 'I'}
ACCENTS = {}
for kind, pairs in (('acute', 'éeáaíióoúuýyÉEÁAÍIÓOÚU'), ('grave', 'èeàaìiòoùuÈEÀAÒOÙU'),
                    ('circ', 'êeâaîiôoûuÊEÂAÎIÔOÛU'), ('tilde', 'ñnãaõoÑNÃAÕO'), ('cedilla', 'çcÇC'),
                    ('ring', 'åaÅA'), ('caron', 'šsčczžřrěeŠSČCŽZŘR')):
    for i in range(0, len(pairs), 2): ACCENTS[pairs[i]] = (pairs[i + 1], kind)


class Picker:
    """Random sample of a letter, but never the same sample as the last one or two times: repeated
    identical letters are what gives pasted handwriting away."""
    def __init__(self, rnd): self.rnd, self.last = rnd, {}

    def __call__(self, key, lst):
        if len(lst) == 1: return lst[0]
        recent = self.last.get(key, [])
        i = self.rnd.choice([j for j in range(len(lst)) if j not in recent] or list(range(len(lst))))
        self.last[key] = (recent + [i])[-min(2, len(lst) - 1):]
        return lst[i]


def units_for(word, G, FB, M, rnd, used_fallback, D=None, used_derived=None, pick=None):
    pick = pick or (lambda k, l: rnd.choice(l))
    out = []; i = 0
    maxn = max((len(k) for k in G), default=1)
    while i < len(word):
        done = False
        # joined groups: always take a group when one of its letters has no single sample
        # (joined-up writers), otherwise mix in 2-3 letter groups now and then
        for n in range(min(maxn, len(word) - i), 1, -1):
            s = word[i:i + n]
            if s not in G: continue
            needed = any(c not in G for c in s)
            if needed or (n <= 3 and rnd.random() < 0.55):
                out.append(pick(s, G[s])); i += n; done = True; break
        if done: continue
        ch = word[i]; i += 1
        if ch in M.get('use_font', ()):
            fg = FB.glyph(ch)
            if fg is not None:
                used_fallback.add(ch); out.append(fg); continue
        if ch in G: out.append(pick(ch, G[ch])); continue
        if ch in '"“”„' :
            q = pick("'", G["'"]) if "'" in G else (D.get("'") if D else None)
            if q is not None:
                out += [q, 'DQ']; continue
        if ch in UMLAUT or ch in ACCENTS:
            b, kind = (UMLAUT[ch], 'UML') if ch in UMLAUT else ACCENTS[ch]
            bg = None
            if b == 'i' and D: bg = D.dotless_i()
            elif b in G: bg = pick(b, G[b])
            elif b.isupper() and b.lower() in LIKE_UPPER and b.lower() in G:
                g = pick(b.lower(), G[b.lower()]); a2 = match_weight(scale_keep_stroke(g['a'], M['cap_h'] / max(1, g['a'].shape[0]), M['sw']), M['pen'])
                bg = dict(a=a2, dy=M['base'] - a2.shape[0], w=a2.shape[1], line=-3)
            elif D and b in '1Il':
                bg = D.get(b)
            if bg is not None:
                if used_derived is not None and kind != 'UML': used_derived.add(ch)
                out.append(('UML', bg) if kind == 'UML' else ('ACC', bg, kind)); continue
        if ch.isupper() and ch.lower() in LIKE_UPPER and ch.lower() in G:
            g = pick(ch.lower(), G[ch.lower()]); f = M['cap_h'] / max(1, g['a'].shape[0])
            a2 = scale_keep_stroke(g['a'], f, M['sw'])
            a2 = match_weight(a2, M['pen'])
            out.append(dict(a=a2, dy=M['base'] - a2.shape[0], w=a2.shape[1], line=-3)); continue
        if ch.islower() and ch.upper() in G and ch in LIKE_UPPER:
            g = pick(ch.upper(), G[ch.upper()]); f = M['xh'] / max(1, g['a'].shape[0])
            gg = rescale(g, f); gg['dy'] = M['base'] - gg['a'].shape[0]; out.append(gg); continue
        dg = D.get(ch) if D else None
        if dg is not None:
            used_derived.add(ch); out.append(dg); continue
        fg = FB.glyph(ch)
        if fg is not None:
            used_fallback.add(ch); out.append(fg)
    return out


# ---------------------------------------------------------------- hyphenation
LANG_WORDS = {
    'de': 'der die das und ist nicht ein eine mit auch sich dass wird von zu den',
    'en': 'the and is of to in that it with not this are was for be',
    'fr': 'le la les et est des une pas que dans pour qui sur au du',
    'es': 'el los las y es que una por con para del se no como',
    'it': 'il gli che di una per non sono della nel con si anche',
}
PYPHEN = {'de': 'de_DE', 'en': 'en_US', 'fr': 'fr_FR', 'es': 'es_ES', 'it': 'it_IT', 'nl': 'nl_NL', 'pt': 'pt_PT'}


def guess_lang(text):
    t = ' ' + re.sub(r'[^\w]+', ' ', text.lower()) + ' '
    sc = {k: sum(t.count(f' {w} ') for w in v.split()) for k, v in LANG_WORDS.items()}
    sc['de'] += 2 * len(re.findall('[äöüß]', t)); sc['fr'] += len(re.findall('[èêç]', t)); sc['es'] += 2 * len(re.findall('[ñ¿¡]', t))
    return max(sc, key=sc.get)


class Hyphenator:
    def __init__(self, lang, text):
        self.dic, self.note, self.lang = None, '', None
        if lang == 'off': return
        self.lang = guess_lang(text) if lang == 'auto' else lang
        try:
            import pyphen
            self.dic = pyphen.Pyphen(lang=PYPHEN.get(self.lang, self.lang), left=2, right=3)
        except ImportError:
            self.note = 'pyphen is not installed (pip install pyphen): long words break only at "-"'
        except KeyError:
            self.note = f'no hyphenation rules for {self.lang!r}: long words break only at "-"'

    def positions(self, word):
        pos = {i + 1 for i, c in enumerate(word[:-1]) if c == '-' and i > 0}   # after a hyphen in the word
        for m in re.finditer(r'[^\W\d_]{5,}', word):                             # each run of letters
            if self.dic: pos |= {m.start() + p for p in self.dic.positions(m.group())}
        return pos


def load_template(path, W, H, P):
    """A blank page of the user's own template, used as the paper instead of drawn lines."""
    need(path, 'give the path of the blank template page')
    if path.lower().endswith('.pdf'): path, _ = pdf_to_png(path, 'template_page1')
    im = Image.open(path).convert('RGB')
    r0, r1 = H / W, im.height / im.width
    if abs(r0 - r1) / r0 > 0.02:
        print(f'WARNING: template is {im.width}x{im.height}, the sample {W}x{H}: different shape, it will be stretched.')
    im = im.resize((W, H), Image.LANCZOS)
    g = np.asarray(im.convert('L')).astype(float)
    cs = line_rows(light_mask(g, float(np.median(g))).mean(1), 0.55)
    drawn = P.get('ruled_all', P['ruled'])
    if len(cs) > 2 and len(drawn) > 2:
        sp_t, sp_s = float(np.median(np.diff(cs))), float(np.median(np.diff(drawn)))
        off = min(abs(c - drawn[0]) for c in cs)
        if abs(sp_t - sp_s) > 0.03 * sp_s or off > 0.15 * sp_s:
            print(f'WARNING: the template lines (every {sp_t:.0f} px) do not match the sample lines (every {sp_s:.0f} px, '
                  f'offset {off:.0f} px): the text will not sit on the template lines. Use the same template and export size.')
    return np.asarray(im).astype(float)


# ---------------------------------------------------------------- render
def render(text_path, out_prefix, seed=3, letter_gap=None, word_gap=None, cleanup_path=None, neat=0.0,
           vary=0.5, lang='auto', heading='plain', template=None, font='auto', page_width_mm=None, ink_color=None):
    for f, h in (('page.json', 'run analyze first'), ('clusters.pkl', 'run segment first'),
                 ('glyphs.pkl', 'run extract first'), (text_path, 'write the text first')):
        need(f, h)
    P = json.load(open('page.json'))
    G = pickle.load(open('glyphs.pkl', 'rb'))
    if not G: fail('glyphs.pkl has no letters - label some lines and run extract')
    cleanup = json.load(open(cleanup_path)) if cleanup_path and os.path.exists(cleanup_path) else {}
    G, M = prepare(G, P, cleanup, neat)
    W, H, sp = P['W'], P['H'], P['spacing']; ruled = P['ruled']
    C = pickle.load(open('clusters.pkl', 'rb'))
    # spacing measured from the sample, then tightened the way the reference user preferred
    intra = [b['x0'] - a['x1'] for ws in C.values() for w in ws for a, b in zip(w, w[1:])]
    inter = [b[0]['x0'] - a[-1]['x1'] for ws in C.values() for a, b in zip(ws, ws[1:])]
    mi = float(np.median(intra)) if intra else 0.05 * sp; mw = float(np.median(inter)) if inter else 0.45 * sp
    letter_gap = letter_gap or (mi - 3.5 * sp / 59.5, mi - 0.5 * sp / 59.5)
    word_gap = word_gap or (0.6 * mw, 0.82 * mw)
    jit = 0.4 * sp / 59.5
    vary = max(0.0, vary) * (1 - 0.5 * min(1.0, neat))      # "neater" also means less variation
    # margins: text starts and ends of the sample, and margin lines of the paper (not squared-paper columns)
    starts = [ws[0][0]['x0'] for ws in C.values() if ws]
    ends = [ws[-1][-1]['x1'] for ws in C.values() if ws]
    left = float(np.percentile(starts, 20)) if starts else 0.03 * W
    mvs = [v['x'] for v in P['vlines'] if v.get('margin', True)]
    vx = [x for x in mvs if x < W / 3]
    if vx: left = max(left, max(vx) + 0.15 * sp)
    right = min(W * 0.98, float(np.percentile(ends, 95)) + 0.5 * sp) if ends else W * 0.97
    vr = [x for x in mvs if x > 2 * W / 3]
    if vr: right = min(right, min(vr) - 0.15 * sp)
    rnd = random.Random(seed)
    FB = Fallback(M, G, font)
    D = Deriver(G, M, rnd); used_der = set(); pick = Picker(rnd)
    raw = open(text_path, encoding='utf-8').read().replace('\r', '')
    HY = Hyphenator(lang, raw); n_hyph = 0
    blocks = [b for b in raw.split('\n\n') if b.strip()]
    pages = []; used_fb = set()
    bg_img = load_template(template, W, H, P) if template else None

    def new_page():
        dark = np.zeros((H, W)); pages.append(dark); return dark
    dark = new_page()

    def place(gl, x, Lb):
        a = gl['a']; y = int(round(Lb + gl['dy'] + rnd.uniform(-jit, jit))); x = int(round(x))
        h, w = a.shape; ys, xs = max(0, y), max(0, x)
        sub = a[ys - y:min(h, H - y), xs - x:min(w, W - x)]
        if sub.size == 0: return
        reg = dark[ys:ys + sub.shape[0], xs:xs + sub.shape[1]]; sub = sub[:reg.shape[0], :reg.shape[1]]
        reg[:sub.shape[0], :sub.shape[1]] = np.maximum(reg[:sub.shape[0], :sub.shape[1]], sub)

    def dots_over(gl, x, Lb):
        # umlaut dots made from the writer's own i-dots (or pen-sized dots)
        yy = Lb + gl['dy'] - 0.12 * sp
        for cx in (x + gl['w'] * 0.25, x + gl['w'] * 0.75):
            d = D.dot(); place(dict(a=d, dy=-d.shape[0], w=d.shape[1]), cx - d.shape[1] / 2, yy)

    def accent_over(gl, kind, x, Lb):
        a = D.accent(kind)
        if a is None: return
        cx = x + gl['w'] / 2 - a.shape[1] / 2
        if kind == 'cedilla': place(dict(a=a, dy=M['base'] - 0.1 * M['xh'], w=a.shape[1]), cx, Lb)
        else: place(dict(a=a, dy=-a.shape[0], w=a.shape[1]), cx + (0.08 * M['xh'] if kind == 'acute' else 0), Lb + gl['dy'] - 0.1 * sp)

    digit_gap = (1.5 * sp / 59.5, 4 * sp / 59.5)

    def layout(word):
        """The letters of one word with their x offsets; nothing is drawn yet. Returns (items, width)."""
        # numbers get a small positive gap: a "1" pushed into an "8" reads as "B"
        gap = digit_gap if any(c.isdigit() for c in word) else letter_gap
        wf = 1 + max(-0.06, min(0.06, rnd.gauss(0, 0.03 * vary)))     # size and lean drift per word
        wsh = rnd.gauss(0, 0.025 * vary)
        items, x = [], 0.0
        for u in units_for(word, G, FB, M, rnd, used_fb, D, used_der, pick):
            if u == 'DQ':
                u = pick("'", G["'"]) if "'" in G else D.get("'"); x += 2 * sp / 59.5
            kind = None
            if isinstance(u, tuple):
                kind = u[2] if u[0] == 'ACC' else 'UML'; u = u[1]
            if vary > 0:
                f = wf * (1 + max(-0.05, min(0.05, rnd.gauss(0, 0.02 * vary))))
                u = vary_glyph(u, f, wsh + rnd.gauss(0, 0.015 * vary), M['base'])
            items.append((u, x, kind))
            x += u['w'] + rnd.uniform(*gap)
        return items, x

    def draw(items, x0, Lb):
        Lb = Lb + slope * (x0 - left) + rnd.gauss(0, 0.012 * sp * vary)
        for u, dx, kind in items:
            place(u, x0 + dx, Lb)
            if kind == 'UML': dots_over(u, x0 + dx, Lb)
            elif kind: accent_over(u, kind, x0 + dx, Lb)

    def best_prefix(word, room, force=False):
        """Longest piece of the word that fits into `room` with a hyphen: at syllables, or anywhere if forced."""
        cands = HY.positions(word) if not force else set(range(1, len(word)))
        for pos in sorted(cands, reverse=True):
            pre = word[:pos]
            items, wd = layout(pre if pre.endswith('-') else pre + '-')
            if wd <= room: return items, wd, word[pos:]
        return None

    row = 0; slope = 0.0; hyph_rows = []

    def next_row():
        nonlocal dark, row, slope
        row += 1
        if row >= len(ruled): dark = new_page(); row = 0
        slope = max(-0.004, min(0.004, rnd.gauss(0, 0.002 * vary)))   # lines are never perfectly level

    def write_item(text, bullet=False, underline=False):
        # one paragraph or one list item; advances `row`
        nonlocal dark, row, n_hyph
        if row >= len(ruled): dark = new_page(); row = 0
        x = left + rnd.uniform(0, 0.08 * sp)
        hang = 0
        if bullet:
            items, wd = layout('-'); draw(items, x, ruled[row])
            x += wd + 0.5 * sum(word_gap) + 2
            hang = x - left
        line_start = left + hang; x_first = x
        for w in text.split():
            rest = w
            while rest:
                items, wd = layout(rest)
                if x + wd <= right or (x <= line_start + 0.1 * sp + 1 and len(rest) == 1):
                    draw(items, x, ruled[row]); x += wd + rnd.uniform(*word_gap); rest = ''
                    continue
                fresh = x <= line_start + 0.1 * sp + 1
                # hyphenate like a student would: only long words, only when the gap at the end of the line
                # would otherwise be big, and never on two lines in a row
                room = right - x
                worth = (sum(c.isalpha() for c in rest) >= 8 and room > max(2.5 * M['xh'], 0.15 * (right - line_start))
                         and hyph_rows[-1:] != [row - 1])
                part = best_prefix(rest, room) if worth else None
                if part is None and fresh:          # longer than a whole line: break it anywhere
                    part = best_prefix(rest, right - x, force=True)
                if part:
                    draw(part[0], x, ruled[row]); rest = part[2]; n_hyph += 1; hyph_rows.append(row)
                elif fresh:                          # not even one letter fits: write it anyway
                    draw(items, x, ruled[row]); rest = ''
                    continue
                if underline and row == ul_row[0]: ul_row.append(x if not part else x + part[1])
                next_row(); x = line_start + rnd.uniform(0, 0.08 * sp)
        if underline:
            x_end = x - 0.5 * sum(word_gap)
            ul_row.append(x_end); draw_underline(x_first, ul_row)
        next_row()

    ul_row = []

    def draw_underline(x0, info):
        # one hand-drawn line under the heading's first line
        row0, x1 = info[0], info[1]
        a = D.stroke_line(max(4, x1 - x0), rnd.uniform(-0.25, 0.25))
        y = int(round(ruled[row0] + 0.1 * sp - a.shape[0] / 2)); xi = int(round(x0))
        reg = dark[max(0, y):y + a.shape[0], xi:xi + a.shape[1]]
        reg[:] = np.maximum(reg, a[:reg.shape[0], :reg.shape[1]])

    for bi, b in enumerate(blocks):
        lines = [l.strip() for l in b.strip().split('\n')]
        if any(l.startswith('- ') for l in lines):
            # list block: every line starts a new row; "- " lines get a dash and a hanging indent
            for l in lines:
                write_item(l[2:] if l.startswith('- ') else l, bullet=l.startswith('- '))
        else:
            is_head = lines[0].startswith('#')
            if is_head and heading == 'underline': ul_row[:] = [row]
            write_item(' '.join(lines).lstrip('# ').strip(), underline=is_head and heading == 'underline')
        row += 1  # one empty line after every block, like the reference page
    # paint pages
    files = []
    ink = np.array(parse_ink(ink_color) if ink_color else P['ink_rgb']); paper = np.array(P['bg_rgb']); linec = np.array(P['line_rgb'] or [218, 218, 218])
    for pi, dark in enumerate(pages):
        if bg_img is not None:
            img = bg_img.copy()
        else:
            img = np.ones((H, W, 3)) * paper
            t = P['line_thickness']
            for r in P.get('ruled_all', P['ruled']):
                y = int(round(r - t / 2))
                if 0 <= y < H: img[y:y + t, :] = linec
            for v in P['vlines']:
                x0 = int(round(v['x'] - v['w'] / 2)); img[:, x0:x0 + v['w']] = v['color']
        img = img * (1 - dark[..., None]) + ink * dark[..., None]
        im = Image.fromarray(img.clip(0, 255).astype(np.uint8))
        name = f'{out_prefix}.png' if len(pages) == 1 else f'{out_prefix}_p{pi + 1}.png'
        im.save(name); files.append(im)
    wmm = page_width_mm or P.get('page_mm', [210.0])[0]
    files[0].save(f'{out_prefix}.pdf', save_all=True, append_images=files[1:], resolution=W / (wmm / 25.4))
    print(f'pages: {len(pages)}, last line used: {row - 2} of {len(ruled)}; PDF page width {wmm:.0f} mm '
          f'({P.get("page_mm_source", "A4")})' if not page_width_mm else f'pages: {len(pages)}; PDF page width {wmm:.0f} mm')
    print('hyphenation:', f'{HY.lang}, {n_hyph} word(s) split' if HY.lang else 'off', ('- ' + HY.note) if HY.note else '')
    print('derived from your own strokes:', ''.join(sorted(used_der)) or '-')
    print(f'fallback font ({FB.name}, leaned to match) used for:', ''.join(sorted(used_fb)) or '-')
    print('written:', f'{out_prefix}.pdf', 'and png')


INKS = {'black': (28, 28, 34), 'blue': (32, 52, 150), 'darkblue': (25, 35, 95), 'royalblue': (40, 70, 190),
        'red': (190, 30, 40), 'green': (20, 110, 60), 'grey': (90, 90, 95), 'gray': (90, 90, 95)}


def parse_ink(v):
    v = v.strip().lower()
    if v in INKS: return INKS[v]
    m = re.fullmatch(r'#?([0-9a-f]{6})', v)
    if not m: fail(f'--ink: use one of {", ".join(INKS)} or a colour like #1a2b8c')
    return tuple(int(m.group(1)[i:i + 2], 16) for i in (0, 2, 4))


USAGE_ERR = 'usage: see the top of hw.py (python3 hw.py with no arguments prints it)'


def main(a):
    if not a: sys.exit(__doc__)
    cmd, rest = a[0], a[1:]

    def opt(name, default=None, conv=str):
        if name not in rest: return default
        i = rest.index(name)
        if i + 1 >= len(rest): fail(f'{name} needs a value')
        v = rest.pop(i + 1); rest.pop(i)
        try: return conv(v)
        except ValueError: fail(f'{name}: cannot read {v!r}')
    pair = lambda v: tuple(float(x) for x in v.split(','))
    if cmd == 'analyze':
        fix = '--no-fix' not in rest
        pos = [r for r in rest if r != '--no-fix']
        if len(pos) != 1: fail('analyze <page image or pdf> [--no-fix]')
        analyze(pos[0], fix)
    elif cmd == 'segment': segment()
    elif cmd == 'grid':
        if len(rest) != 1: fail('grid <line numbers, e.g. 3,7,9>')
        try: lines = [int(x) for x in rest[0].split(',')]
        except ValueError: fail('grid wants line numbers like 3,7,9')
        grid(lines)
    elif cmd == 'cluster':
        cluster(opt('--threshold', 0.5, float))
    elif cmd == 'extract':
        t = opt('--text')
        if len(rest) != 1: fail('extract <labels.json> [--text text.txt]')
        extract(rest[0], t)
    elif cmd == 'sheet':
        t, k = opt('--text'), opt('--key'); sheet(t, k)
    elif cmd == 'preview':
        if len(rest) != 1: fail('preview <page.png>')
        preview(rest[0])
    elif cmd == 'profile':
        if len(rest) != 1: fail('profile <out.zip>')
        save_profile(rest[0])
    elif cmd == 'render':
        o = dict(seed=opt('--seed', 3, int), letter_gap=opt('--letter-gap', None, pair), word_gap=opt('--word-gap', None, pair),
                 cleanup_path=opt('--cleanup'), neat=opt('--neat', 0.0, float), vary=opt('--vary', 0.5, float),
                 lang=opt('--lang', 'auto'), heading=opt('--heading', 'plain'), template=opt('--template'),
                 font=opt('--font', 'auto'), page_width_mm=opt('--page-width-mm', None, float), ink_color=opt('--ink'))
        if o['heading'] not in ('plain', 'underline'): fail('--heading is plain or underline')
        if len(rest) != 2: fail('render <text.txt> <out_prefix> [options]')
        render(rest[0], rest[1], **o)
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main(sys.argv[1:])
