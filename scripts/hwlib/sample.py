"""Reading the handwriting sample: paper, letter boxes, grouping, labels, coverage, sheets, profile."""
import glob, json, math, os, pickle, random, re, shutil, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as nd
from .common import *  # noqa: F401,F403
from .common import _norm  # noqa: F401
from .photo import fix_photo, light_mask, find_dot_grid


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
    dots = None
    if not ruled:                      # no ruled lines: dotted paper? then the rows of dots are the lines
        dots = find_dot_grid(g)
        if dots:
            spacing = dots['dy']; thick = 1; line_gray = dots['gray']
            ruled = [dots['y0'] + k * spacing for k in range(int((H - dots['y0']) / spacing) + 1)]
            notes.append(f'dotted paper: dots every {spacing:.1f} px, the rows of dots are used as lines')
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
                ink_threshold=ink_thr, ink_rgb=ink_rgb, squared=squared, dots=dots)
    if dots:
        page['line_rgb'] = [dots['gray']] * 3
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
          f'first {page["ruled"][0] if page["ruled"] else None}, line colour {page['line_rgb']}, ink {[round(c) for c in ink_rgb]}, '
          f'margins {margins}' + (f', squared paper ({squared:.0f} px)' if squared else ''))
    for nt in notes:
        print('fixed:', nt, '->', os.path.basename(page['image'])) if 'every' not in nt and 'dotted' not in nt else print('found:', nt)
    if os.path.splitext(src)[1].lower() in ('.jpg', '.jpeg', '.heic', '.webp'):
        print('note: JPG/HEIC photos wash out the colour of thin strokes (blue can turn grey). If the ink colour above '
              'looks wrong, render with --ink blue|black|#rrggbb, or ask for a PNG/PDF export.')
    if not ruled:
        print('WARNING: no ruled lines found. Ask the user for a sample on lined paper (their usual template), '
              'or a sharper, flatter photo.')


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


def box_alpha(c, g, lab, paper, inkv):
    y0, y1, x0, x1 = c['y0'], c['y1'], c['x0'], c['x1']
    m = np.isin(lab[y0:y1, x0:x1], c['ids'])
    return np.clip((paper - 20 - g[y0:y1, x0:x1]) / (paper - 20 - inkv), 0, 1) * nd.binary_dilation(m, iterations=2)


def cluster(threshold=0.5, show=8):
    """Group all letter boxes of the page by shape, size and position on the line, so whole groups can be
    labelled at once. Writes clusters.json and clusters_1.png, clusters_2.png ... (24 groups each, biggest first)."""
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
    for mem in groups:
        cen = np.mean([f for _, f in mem], axis=0)
        mem.sort(key=lambda bf: -float(np.linalg.norm(bf[1] - cen)))   # most unusual first
    # picture: one row per group, its most unusual members numbered
    # thumbnails sized by the writer's letters, not by the line spacing: small writing on wide lines
    # must still be big enough to tell n from u
    xh = float(np.percentile([c['y1'] - c['y0'] for _, _, c in boxes], 30))
    f = float(np.clip(26 / max(4.0, xh), 46 / sp, 3.0))
    top, bot = min(1.0 * sp, 3.0 * xh), min(0.45 * sp, 1.3 * xh); rh = int((top + bot) * f) + 18
    gray = im.convert('L')
    Fn = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 13) if os.path.exists('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf') else ImageFont.load_default()
    # several pictures of 24 groups each, biggest groups first: one huge picture would be shrunk when read
    cw, cols, per = 506, 3, 36
    for old in glob.glob('clusters*.png'): os.remove(old)
    files = []
    # within each picture similar groups sit next to each other (all e-groups together), so they can be
    # labelled in one go with {"clusters": [..], "token": "e"}; the numbering follows the picture
    from scipy.cluster.hierarchy import leaves_list
    ordered = []
    for p0 in range(0, len(groups), per):
        page = groups[p0:p0 + per]
        if len(page) > 2:
            cen = np.array([np.mean([f for _, f in m], axis=0) for m in page])
            page = [page[i] for i in leaves_list(linkage(cen, method='average'))]
        ordered += page
    groups = ordered
    out = {str(n): [[b[0], b[1]] for b, _ in mem] for n, mem in enumerate(groups, 1)}
    json.dump(out, open('clusters.json', 'w'))
    for p0 in range(0, len(groups), per):
        page = groups[p0:p0 + per]; rows = (len(page) + cols - 1) // cols
        sheet_ = Image.new('L', (cw * cols, max(1, rows) * rh), 255); d = ImageDraw.Draw(sheet_)
        for n, mem in enumerate(page):
            X, Y = (n // rows) * cw, (n % rows) * rh
            d.text((X + 4, Y + rh // 3), f'C{p0 + n + 1}', fill=0, font=Fn); d.text((X + 4, Y + rh // 3 + 15), f'({len(mem)})', fill=90, font=Fn)
            x = X + 52
            for j, ((li, i, c), _) in enumerate(mem[:show]):
                L = P['ruled'][li]
                crop = gray.crop((c['x0'] - 2, int(L - top), c['x1'] + 2, int(L + bot)))
                crop = crop.resize((max(1, int(crop.width * f)), int((top + bot) * f)), Image.LANCZOS)
                if x + crop.width > X + cw - 8: break
                sheet_.paste(crop, (x, Y + 14)); d.text((x, Y), str(j), fill=0, font=Fn)
                x += crop.width + 10
            d.line([X, Y + rh - 1, X + cw - 10, Y + rh - 1], fill=200)
        name = f'clusters_{p0 // per + 1}.png'; sheet_.save(name); files.append(name)
    n_in = sum(len(m) for m in groups)
    print(f'{", ".join(files)}: {len(groups)} groups with {n_in} of {len(boxes)} boxes, biggest groups first '
          '(most unusual members first in each row). Read clusters_1.png first; the next ones only if letters are still missing. '
          'Label a group with {"cluster": N, "token": "e"} in labels.json; add "except": [numbers] for members that '
          'are a different letter; skip groups that are mixed or unclear.')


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
        if 'cluster' not in e and 'clusters' not in e: continue
        need('clusters.json', 'run cluster first')
        CJ = json.load(open('clusters.json'))
        ids = e['clusters'] if 'clusters' in e else [e['cluster']]
        for cid in ids:
            if str(cid) not in CJ: fail(f'cluster {cid} does not exist (see clusters_1.png ...)')
            skip = set(int(x) for x in e.get('except', [])) if len(ids) == 1 else set()
            for j, (li, i) in enumerate(CJ[str(cid)]):
                if j in skip or (li, i) in explicit: continue
                by_line.setdefault(li, {})[str(i)] = e['token']
    labels = [e for e in labels if 'cluster' not in e and 'clusters' not in e] + [dict(line=li, map=m) for li, m in by_line.items()]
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
    # typical width of one letter: small letters and capitals separately (m, w, M, W are wide by nature)
    WIDE = set('mwMW')
    lw = [g['a'].shape[1] for k, v in singles.items() if k.islower() and k not in WIDE | set('lijtf') for g in v]
    cw = [g['a'].shape[1] for k, v in singles.items() if (k.isupper() or k.isdigit()) and k not in WIDE for g in v]
    lw_m = float(np.median(lw)) if lw else xh
    cw_m = float(np.median(cw)) if len(cw) >= 3 else 1.3 * lw_m
    typical_w = lambda k: cw_m if (k.isupper() or k.isdigit()) else lw_m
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
            elif k not in WIDE and (w > 1.6 * mw if len(v) >= 3 and k not in 'lIi1j!ft' else w > 1.75 * typical_w(k)):
                why = 'about two letters wide (two joined letters?)'
            if why and 'src' in g: out.append((g['src'], k, why))
    # shape: a sample that looks like none of the other samples of its letter
    for k, v in singles.items():
        if len(v) < 3: continue
        D = np.array([_norm(g['a']).ravel() for g in v]); S = D @ D.T
        sim = (S.sum(1) - 1) / (len(v) - 1)
        lim = min(0.3, float(np.median(sim)) - 0.3)
        for g, sm in zip(v, sim):
            if sm < lim and 'src' in g and not any(o[0] == g['src'] for o in out):
                out.append((g['src'], k, 'looks unlike its other samples'))
    return sorted(out)


def coverage(glyphs, text):
    """Which letters of the text still need samples. Lowercase letters want 2-6 variants (more for frequent ones),
    so the page keeps the same variety as with a fully labelled sample."""
    from collections import Counter
    used = Counter(c for c in text if c.isalnum())
    single = {k: len(v) for k, v in glyphs.items() if len(k) == 1}
    inside = set(''.join(k for k in glyphs if len(k) > 1))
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
    root = ROOT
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


# ---------------------------------------------------------------- wish line: the user writes the missing letters
WISH_WORDS = {
    'de': ('Apfel Baum Dach Esel Fisch Garten Haus Insel Jacke Kuchen Lampe Maus Nase Ofen Pferd Quelle Regen Sonne '
           'Tisch Uhr Vogel Wolke Xylofon Yoga Zebra Ärger Öl Übung Boxkampf Quiz Hexe Taxi Typ Joghurt Vulkan '
           'Straße Fuß groß weiß Bär Käse König schön Tür Glück kalt bunt frech witzig Juli Pyjama Zwerg Wal '
           'Qualle Clown Mixer Yak Ziege Woche viel jung'),
    'en': ('Apple Bird Cat Dog Egg Fish Goat House Ice Jam King Lamp Moon Nose Owl Pig Queen Rain Sun Tree Umbrella '
           'Van Wolf Xray Yak Zebra quick brown fox jumps over lazy dog wizard jinx boxing quiz vivid hymn '
           'zigzag kayak jewel'),
}


def needed_chars(glyphs, text):
    """Characters of the text that have no (or too few) samples and cannot be built from the writer's strokes."""
    from collections import Counter
    from .common import ACCENTS, UMLAUT
    used = Counter(c for c in text if c.isalnum())
    single = {k: len(v) for k, v in glyphs.items() if len(k) == 1}
    inside = set(''.join(k for k in glyphs if len(k) > 1))
    out = []
    for c in sorted(used, key=lambda c: -used[c]):
        have = single.get(c, 0)
        if c in UMLAUT and single.get(UMLAUT[c]): continue
        if c in ACCENTS and single.get(ACCENTS[c][0]): continue
        if c.isupper() and c.lower() in LIKE_UPPER and single.get(c.lower()): continue
        if c == '0' and single.get('O') or c == '1' and (single.get('l') or single.get('I')): continue
        want = 2 if (c.islower() or c == 'ß') else 1
        if have < want and not (c in inside and have): out.append(c)
    return out


def wishline(text_path, lang=None, out='wish.txt'):
    """A few short words to write by hand that contain exactly the characters still missing: one handwritten
    line replaces almost all font letters. Writes wish.txt (one line per row to write)."""
    need('glyphs.pkl', 'run extract first'); need(text_path, 'write the text first')
    from .layout import guess_lang
    text = open(text_path, encoding='utf-8').read()
    G = pickle.load(open('glyphs.pkl', 'rb'))
    miss = needed_chars(G, text)
    if not miss:
        print('wish line: nothing missing - every character of the text has samples.'); return
    lang = lang or guess_lang(text); words = WISH_WORDS.get(lang, WISH_WORDS['de']).split()
    todo = set(miss); chosen = []
    digits = ''.join(c for c in miss if c.isdigit()); todo -= set(digits)
    while todo:                                    # greedy: the word that covers most missing characters
        best = max(words, key=lambda w: (len(set(w) & todo), -len(w)))
        if not set(best) & todo: break
        chosen.append(best); todo -= set(best); words.remove(best)
    rows, row = [], []
    for w in chosen:
        row.append(w)
        if len(row) == 5: rows.append(' '.join(row)); row = []
    if row: rows.append(' '.join(row))
    if digits: rows.append(' '.join(digits))
    if todo: rows.append(' '.join(sorted(todo)))   # characters no word covers: write them alone
    open(out, 'w', encoding='utf-8').write('\n'.join(rows) + '\n')
    print('missing:', ''.join(miss))
    print('wish line (saved in wish.txt) - ask the user to write this on their usual paper, one row per line,')
    print('with their normal pen and size, letters a little apart, then photograph or export it:')
    for r in rows: print('   ', r)


def autolabel(wish_path):
    """Label a photographed wish line automatically: its text is known, so each written line whose letter boxes
    match the letters of a wish row gets those letters as labels. Writes labels.json."""
    for f, h in (('page.json', 'run analyze first'), ('clusters.pkl', 'run segment first'), (wish_path, 'give wish.txt')): need(f, h)
    C = pickle.load(open('clusters.pkl', 'rb'))
    rows = [r.strip() for r in open(wish_path, encoding='utf-8').read().splitlines() if r.strip()]
    lines = [li for li in sorted(C) if sum(len(w) for w in C[li]) >= 1]
    labels, bad = [], []
    for k, r in enumerate(rows):
        toks = [c for c in r if not c.isspace()]
        # the k-th written line, or any later one with the right number of boxes
        cand = [li for li in lines if sum(len(w) for w in C[li]) == len(toks)]
        li = lines[k] if k < len(lines) and lines[k] in cand else (cand[0] if cand else None)
        if li is None:
            bad.append(r); continue
        lines.remove(li); labels.append(dict(line=li, tokens=' '.join(toks)))
    json.dump(labels, open('labels.json', 'w', encoding='utf-8'), ensure_ascii=False)
    print(f'labels.json: {len(labels)} of {len(rows)} wish rows labelled automatically.')
    if bad:
        print('not matched (letters touch or a stroke broke apart) - label these with grid:', ' | '.join(bad))


def merge(other):
    """Add the letters cut out in another work folder (a wish line, a second sample page) to glyphs.pkl here,
    scaled to the same letter size."""
    need('glyphs.pkl', 'run extract here first'); need(os.path.join(other, 'glyphs.pkl'), f'run extract in {other} first')
    G = pickle.load(open('glyphs.pkl', 'rb')); O = pickle.load(open(os.path.join(other, 'glyphs.pkl'), 'rb'))
    P = json.load(open('page.json')); PO = json.load(open(os.path.join(other, 'page.json')))

    def xheight(D):
        h = [g['a'].shape[0] for k in XH for g in D.get(k, [])]
        return float(np.median(h)) if len(h) >= 3 else None
    a, b = xheight(G), xheight(O)
    f = a / b if a and b else P['spacing'] / PO['spacing']
    off = 1000 * (1 + max([g['line'] for v in G.values() for g in v if g.get('line', 0) >= 1000] + [0]) // 1000)
    # same pen: another photo or pen gives thinner or paler strokes; bring them to this page's pen width and darkness
    pen = [stroke_width(g['a']) for k in XH for g in G.get(k, [])[:8]]
    pen = float(np.median(pen)) if pen else None
    n = 0
    for k, v in O.items():
        for g in v:
            al = resize_alpha(g['a'], h=g['a'].shape[0] * f, w=g['a'].shape[1] * f) if abs(f - 1) > 0.02 else g['a']
            if pen and len(k) == 1 and k not in PUNCT and abs(stroke_width(al) / pen - 1) > 0.15:
                bottom = g['dy'] * f + al.shape[0]; al = match_weight(al, pen)
                g = dict(g, dy=(bottom - al.shape[0]) / f)
            ink = al[al > 0.1]
            if ink.size: al = np.clip(al / max(0.3, float(np.percentile(ink, 95))), 0, 1)
            G.setdefault(k, []).append(dict(a=al, dy=g['dy'] * f, w=al.shape[1], line=off + g['line']))
            n += 1
    pickle.dump(G, open('glyphs.pkl', 'wb'))
    print(f'merged {n} samples from {other} (scaled x{f:.2f} to this letter size):', {k: len(v) for k, v in sorted(O.items())})
