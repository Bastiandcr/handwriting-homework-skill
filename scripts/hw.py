#!/usr/bin/env python3
"""Handwriting toolkit: turn a photo/screenshot of someone's handwriting into
reusable letter samples and render new text with them on the same paper.

Subcommands (run in a work folder, e.g. ./hw_work):
  analyze  <page_image>                 -> page.json  (paper size, ruled lines, colours, margins)
  segment                               -> clusters.pkl; lists the text lines, richest first
  grid     <lines, e.g. 3,7,9>          -> grid.png    (up to 3 lines as written, enlarged, numbered letter groups)
  extract  <labels.json> [--text t.txt] -> glyphs.pkl  (letter samples); with --text: which letters of t.txt still lack samples
  sheet    [--text t.txt] [--key e]     -> sheet.png   (up to 8 samples per letter t.txt uses; --key: all samples of one letter)
  preview  <page.png>                   -> preview.png (small copy of a rendered page for checking)
  profile  <out.zip>                    -> a personal copy of this skill with the user's letters built in (profile/)
  render   <text.txt> <out_prefix> [--seed N] [--letter-gap a,b] [--word-gap a,b] [--cleanup cleanup.json] [--neat 0..1]
                                        -> out_prefix.png / out_prefix.pdf (one PNG per page, one PDF)
Requires: numpy, pillow, scipy.
"""
import json, os, pickle, random, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as nd

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, '..', 'assets')
FALLBACK_FONT = os.path.join(ASSETS, 'ShadowsIntoLight.ttf')
DESC = set('gjpqy')                 # letters that go below the baseline
XH = set('acemnorsuvwxz')           # x-height letters without ascender/descender
PUNCT = set("'\".,;:!?()-")
LIKE_UPPER = set('cosuvwxz')        # lowercase shapes that work as capitals when scaled


def load_gray(p):
    im = Image.open(p).convert('RGB')
    return im, np.asarray(im.convert('L')).astype(float), np.asarray(im).astype(float)


# ---------------------------------------------------------------- analyze
def analyze(img_path):
    im, g, rgb = load_gray(img_path)
    H, W = g.shape
    bg = float(np.median(g))
    ink_thr = None
    # ruled lines: rows where most pixels are "light grey" (darker than paper, lighter than ink)
    light = (g < bg - 12) & (g > 120)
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
        # snap first line to progression that best fits all detected lines
        offs = [(c - first) % spacing for c in centers]
        off = float(np.median([o if o < spacing / 2 else o - spacing for o in offs]))
        first += off
        while first - spacing > 0: first -= spacing
        ruled = [first + k * spacing for k in range(int((H - first) / spacing) + 1)]
        # writing usually starts at the first line that has content or the first detected line
        start = centers[0]
        ruled = [r for r in ruled if r >= start - 1]
    else:
        ruled = []
    # vertical margin lines (long light columns)
    lightc = ((g < bg - 12) & (g > 120)).mean(axis=0)
    vcols = np.where(lightc > 0.7)[0]
    vlines = []
    for c in vcols:
        if vlines and c - vlines[-1][-1] <= 1: vlines[-1].append(c)
        else: vlines.append([c])
    vl = [dict(x=float(np.mean(v)), w=len(v), color=[float(x) for x in np.median(rgb[:, v[0]], axis=0)]) for v in vlines]
    ink_thr = min(150.0, (line_gray or bg) - 40)
    inkmask = g < ink_thr
    ink_rgb = [float(x) for x in np.mean(rgb[g < 0.6 * ink_thr], axis=0)] if (g < 0.6 * ink_thr).any() else [20, 20, 20]
    line_rgb = [float(x) for x in np.median(rgb[[int(round(c)) for c in centers]][:, :][light[[int(round(c)) for c in centers]]], axis=0)] if lines else None
    page = dict(image=os.path.abspath(img_path), W=W, H=H, bg=bg, bg_rgb=[float(x) for x in np.median(rgb.reshape(-1, 3), axis=0)],
                ruled=ruled, spacing=spacing, line_thickness=thick, line_rgb=line_rgb, vlines=vl,
                ink_threshold=ink_thr, ink_rgb=ink_rgb)
    json.dump(page, open('page.json', 'w'), indent=1)
    print(f'page {W}x{H}, {len(ruled)} ruled lines, spacing {spacing}, first {ruled[0] if ruled else None}, '
          f'line colour {line_rgb}, ink {ink_rgb}, margins {[round(v["x"]) for v in vl]}')
    if not ruled:
        print('WARNING: no ruled lines found. Ask the user for a sample on lined paper (their usual template).')


# ---------------------------------------------------------------- segment
def segment():
    P = json.load(open('page.json'))
    _, g, _ = load_gray(P['image'])
    sp = P['spacing']; ruled = P['ruled']
    ink = g < P['ink_threshold']
    lab, n = nd.label(ink, structure=np.ones((3, 3)))
    objs = nd.find_objects(lab)
    comps = []
    for i, s in enumerate(objs):
        y0, y1, x0, x1 = s[0].start, s[0].stop, s[1].start, s[1].stop
        if (y1 - y0) > 1.5 * sp or (x1 - x0) > 5 * sp: continue       # table lines, underlines, drawings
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


# ---------------------------------------------------------------- extract
def extract(labels_path, text_path=None):
    P = json.load(open('page.json'))
    _, g, _ = load_gray(P['image'])
    C = pickle.load(open('clusters.pkl', 'rb')); lab = np.load('labels_map.npy')
    labels = json.load(open(labels_path, encoding='utf-8'))
    paper = P['bg']; inkv = float(np.mean(P['ink_rgb']))
    glyphs = {}
    for entry in labels:
        li = int(entry['line']); L = P['ruled'][li]; scale = float(entry.get('scale', 1.0))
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
            gl = dict(a=a, dy=float(y0 - L), w=x1 - x0, line=li)
            if scale != 1.0: gl = rescale(gl, scale)
            glyphs.setdefault(t, []).append(gl)
    pickle.dump(glyphs, open('glyphs.pkl', 'wb'))
    print('samples:', {k: len(v) for k, v in sorted(glyphs.items())})
    if text_path:
        print(coverage(glyphs, open(text_path, encoding='utf-8').read()))
    else:
        have = set(''.join(glyphs))
        need = set('abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789')
        print('missing characters (will use fallback):', ''.join(sorted(need - have)))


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
               and not (c in 'äöüÄÖÜ' and single.get(UMLAUT[c], 0))
               and not (c == '0' and single.get('O', 0)) and not (c == '1' and (single.get('l') or single.get('I')))]
    weak = [c for c in lacking if single.get(c, 0) or c in inside]
    none = [c for c in lacking if c not in weak]
    must = [c for c in lacking if c in "abcdefghijklmnopqrstuvwxyz" and (c in none or used[c] >= 10)]
    if not lacking:
        return 'coverage: every letter of the text has enough samples. Stop labelling.'
    msg = (f'coverage: few variants for {"".join(weak) or "-"}; none for {"".join(none) or "-"} (most frequent first). ')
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
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as z:
        for base, dirs, files in os.walk(root):
            dirs[:] = [d for d in dirs if d not in ('.git', '__pycache__', 'profile', 'hw_work')]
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


class Fallback:
    def __init__(self, M):
        self.M = M
        size = 20
        while size < 200:
            F = ImageFont.truetype(FALLBACK_FONT, size)
            bb = F.getbbox('H')
            if bb[3] - bb[1] >= M['cap_h']: break
            size += 1
        self.F = F
        self.cache = {}

    def glyph(self, ch):
        if ch in self.cache: return self.cache[ch]
        F = self.F; asc = F.getmetrics()[0]
        im = Image.new('L', (int(F.size * 3), int(F.size * 2)), 0); d = ImageDraw.Draw(im)
        d.text((F.size // 2, F.size // 4), ch, fill=255, font=F)
        a = np.asarray(im) / 255.
        # same pen width and darkness as the writer's own letters
        bb0 = Image.fromarray((a * 255).astype(np.uint8)).getbbox()
        if not bb0: return None
        a = np.pad(match_weight(a[bb0[1]:bb0[3], bb0[0]:bb0[2]], self.M['pen']), 4)
        bb = Image.fromarray((a * 255).astype(np.uint8)).getbbox()
        if not bb: return None
        a = a[bb[1]:bb[3], bb[0]:bb[2]]
        baseline_y = F.size // 4 + asc
        # keep the glyph centred where the font put it (thickening grows it by a pixel or two)
        t0, h0 = bb0[1] - baseline_y, bb0[3] - bb0[1]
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


UMLAUT = {'ä': 'a', 'ö': 'o', 'ü': 'u', 'Ä': 'A', 'Ö': 'O', 'Ü': 'U', 'ë': 'e', 'ï': 'i'}


def units_for(word, G, FB, M, rnd, used_fallback, D=None, used_derived=None):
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
                out.append(rnd.choice(G[s])); i += n; done = True; break
        if done: continue
        ch = word[i]; i += 1
        if ch in M.get('use_font', ()):
            fg = FB.glyph(ch)
            if fg is not None:
                used_fallback.add(ch); out.append(fg); continue
        if ch in G: out.append(rnd.choice(G[ch])); continue
        if ch in '"“”„' :
            q = rnd.choice(G["'"]) if "'" in G else (D.get("'") if D else None)
            if q is not None:
                out += [q, 'DQ']; continue
        if ch in UMLAUT and UMLAUT[ch] in G:
            out.append(('UML', rnd.choice(G[UMLAUT[ch]]))); continue
        if ch.isupper() and ch.lower() in LIKE_UPPER and ch.lower() in G:
            g = rnd.choice(G[ch.lower()]); f = M['cap_h'] / max(1, g['a'].shape[0])
            a2 = scale_keep_stroke(g['a'], f, M['sw'])
            a2 = match_weight(a2, M['pen'])
            out.append(dict(a=a2, dy=M['base'] - a2.shape[0], w=a2.shape[1], line=-3)); continue
        if ch.islower() and ch.upper() in G and ch in LIKE_UPPER:
            g = rnd.choice(G[ch.upper()]); f = M['xh'] / max(1, g['a'].shape[0])
            gg = rescale(g, f); gg['dy'] = M['base'] - gg['a'].shape[0]; out.append(gg); continue
        dg = D.get(ch) if D else None
        if dg is not None:
            used_derived.add(ch); out.append(dg); continue
        fg = FB.glyph(ch)
        if fg is not None:
            used_fallback.add(ch); out.append(fg)
    return out


# ---------------------------------------------------------------- render
def render(text_path, out_prefix, seed=3, letter_gap=None, word_gap=None, cleanup_path=None, neat=0.0):
    P = json.load(open('page.json'))
    G = pickle.load(open('glyphs.pkl', 'rb'))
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
    # margins
    starts = [ws[0][0]['x0'] for ws in C.values() if ws]
    ends = [ws[-1][-1]['x1'] for ws in C.values() if ws]
    left = float(np.percentile(starts, 20)) if starts else 0.03 * W
    vx = [v['x'] for v in P['vlines'] if v['x'] < W / 3]
    if vx: left = max(left, max(vx) + 0.15 * sp)
    right = min(W * 0.98, float(np.percentile(ends, 95)) + 0.5 * sp) if ends else W * 0.97
    FB = Fallback(M)
    rnd = random.Random(seed)
    D = Deriver(G, M, rnd); used_der = set()
    raw = open(text_path, encoding='utf-8').read().replace('\r', '')
    blocks = [b for b in raw.split('\n\n') if b.strip()]
    pages = []; used_fb = set()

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

    digit_gap = (1.5 * sp / 59.5, 4 * sp / 59.5)

    def write_word(word, x, Lb):
        # numbers get a small positive gap: a "1" pushed into an "8" reads as "B"
        gap = digit_gap if any(c.isdigit() for c in word) else letter_gap
        for u in units_for(word, G, FB, M, rnd, used_fb, D, used_der):
            if u == 'DQ':
                u = rnd.choice(G["'"]) if "'" in G else D.get("'"); x += 2 * sp / 59.5
            if isinstance(u, tuple):
                u = u[1]; place(u, x, Lb); dots_over(u, x, Lb)
            else:
                place(u, x, Lb)
            x += u['w'] + rnd.uniform(*gap)
        return x

    def width_of(word):
        st = rnd.getstate(); tmp = dark.copy()
        xe = write_word(word, 0, -10 * H)  # off-page dry run
        rnd.setstate(st); dark[:] = tmp
        return xe

    def write_item(text, bullet=False):
        # one paragraph or one list item; returns nothing, advances `row`
        nonlocal dark, row
        if row >= len(ruled): dark = new_page(); row = 0
        x = left + rnd.uniform(0, 0.08 * sp)
        hang = 0
        if bullet:
            x = write_word('-', x, ruled[row]) + 0.5 * sum(word_gap) + 2
            hang = x - left
        for w in text.split():
            wd = width_of(w)
            if x + wd > right and x > left + hang + 1:
                row += 1; x = left + hang + rnd.uniform(0, 0.08 * sp)
                if row >= len(ruled): dark = new_page(); row = 0
            x = write_word(w, x, ruled[row]) + rnd.uniform(*word_gap)
        row += 1

    row = 0
    for bi, b in enumerate(blocks):
        lines = [l.strip() for l in b.strip().split('\n')]
        if any(l.startswith('- ') for l in lines):
            # list block: every line starts a new row; "- " lines get a dash and a hanging indent
            for l in lines:
                write_item(l[2:] if l.startswith('- ') else l, bullet=l.startswith('- '))
        else:
            write_item(' '.join(lines).lstrip('# ').strip())
        row += 1  # one empty line after every block, like the reference page
    # paint pages
    files = []
    ink = np.array(P['ink_rgb']); paper = np.array(P['bg_rgb']); linec = np.array(P['line_rgb'] or [218, 218, 218])
    for pi, dark in enumerate(pages):
        img = np.ones((H, W, 3)) * paper
        t = P['line_thickness']
        for r in P['ruled']:
            y = int(round(r - t / 2))
            if 0 <= y < H: img[y:y + t, :] = linec
        for v in P['vlines']:
            x0 = int(round(v['x'] - v['w'] / 2)); img[:, x0:x0 + v['w']] = v['color']
        img = img * (1 - dark[..., None]) + ink * dark[..., None]
        im = Image.fromarray(img.clip(0, 255).astype(np.uint8))
        name = f'{out_prefix}.png' if len(pages) == 1 else f'{out_prefix}_p{pi + 1}.png'
        im.save(name); files.append(im)
    files[0].save(f'{out_prefix}.pdf', save_all=True, append_images=files[1:], resolution=W / 8.27)
    print(f'pages: {len(pages)}, last line used: {row - 2} of {len(ruled)}')
    print('derived from your own strokes:', ''.join(sorted(used_der)) or '-')
    print('fallback font used for:', ''.join(sorted(used_fb)) or '-')
    print('written:', f'{out_prefix}.pdf', 'and png')


if __name__ == '__main__':
    a = sys.argv[1:]
    if not a: sys.exit(__doc__)
    cmd = a[0]
    if cmd == 'analyze': analyze(a[1])
    elif cmd == 'segment': segment()
    elif cmd == 'grid': grid([int(x) for x in a[1].split(',')])
    elif cmd == 'extract': extract(a[1], a[a.index('--text') + 1] if '--text' in a else None)
    elif cmd == 'sheet': sheet(a[a.index('--text') + 1] if '--text' in a else None, a[a.index('--key') + 1] if '--key' in a else None)
    elif cmd == 'preview': preview(a[1])
    elif cmd == 'profile': save_profile(a[1])
    elif cmd == 'render':
        opts = dict(seed=3)
        rest = a[1:]; pos = []
        i = 0
        while i < len(rest):
            if rest[i] == '--seed': opts['seed'] = int(rest[i + 1]); i += 2
            elif rest[i] == '--letter-gap': opts['letter_gap'] = tuple(float(v) for v in rest[i + 1].split(',')); i += 2
            elif rest[i] == '--word-gap': opts['word_gap'] = tuple(float(v) for v in rest[i + 1].split(',')); i += 2
            elif rest[i] == '--cleanup': opts['cleanup_path'] = rest[i + 1]; i += 2
            elif rest[i] == '--neat': opts['neat'] = float(rest[i + 1]); i += 2
            else: pos.append(rest[i]); i += 1
        render(pos[0], pos[1], **opts)
    else: sys.exit(__doc__)
