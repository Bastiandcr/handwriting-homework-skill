"""Preparing the cut-out letters, characters derived from the writer's strokes, the fallback font."""
import glob, json, math, os, pickle, random, re, shutil, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as nd
from .common import *  # noqa: F401,F403
from .common import _norm  # noqa: F401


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


def writer_slant(G):
    v = [slant_of(g['a']) for k in STEMS for g in G.get(k, [])]
    v = [x for x in v if x is not None]
    return float(np.median(v)) if len(v) >= 3 else 0.0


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
        scores = {}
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
        # the font is sized to the writer's capitals; small letters are scaled to the writer's own x-height,
        # because many people write small letters much smaller in relation to their capitals than a font does
        if not ch.isupper() and not ch.isdigit() and ch not in PUNCT:
            xa, _ = self.raw('x')
            fx = self.M['xh'] / max(1, xa.shape[0]) if xa is not None else 1.0
            if abs(fx - 1) > 0.05:
                fx = float(np.clip(fx, 0.5, 1.5))
                a = resize_alpha(a, h=a.shape[0] * fx, w=a.shape[1] * fx); t0 *= fx; h0 = a.shape[0]
        # same lean, pen width and darkness as the writer's own letters
        if abs(self.slant - self.font_slant) > 0.02:
            a = shear_alpha(a, self.slant - self.font_slant, -t0)
        a = crop_alpha(match_weight(np.pad(a, 4), self.M['pen']))
        # keep the glyph centred where the font put it (thickening grows it by a pixel or two)
        g = dict(a=a, dy=self.M['base'] + t0 - (a.shape[0] - h0) / 2, w=a.shape[1], line=-1)
        self.cache[ch] = g
        return g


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
