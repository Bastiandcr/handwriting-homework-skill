"""Fixes for phone photos: uneven light, rotation, bent paper, tilted camera."""
import glob, json, math, os, pickle, random, re, shutil, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as nd
from .common import *  # noqa: F401,F403
from .common import _norm  # noqa: F401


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


def find_dot_grid(g):
    """Dotted paper (bullet journal, Goodnotes "dotted"): small grey dots on a regular lattice.
    Returns dict(y0, dy, x0, dx, r, gray) or None. Dots right next to ink are ignored (JPG edges look like dots)."""
    bg = float(np.median(g)); H, W = g.shape
    ink = nd.binary_dilation(g < min(150, bg - 60), iterations=5)
    lab, n = nd.label((g < bg - 25) & ~ink)
    cands = [s for s in nd.find_objects(lab) if 2 <= s[0].stop - s[0].start <= 9 and s[1].stop - s[1].start <= 9]
    if len(cands) < 100: return None
    ys = np.array([(s[0].start + s[0].stop - 1) / 2 for s in cands]); xs = np.array([(s[1].start + s[1].stop - 1) / 2 for s in cands])

    def period(v, size):
        h = np.bincount(np.round(v).astype(int), minlength=size).astype(float)
        h = nd.gaussian_filter1d(h, 1.0); h -= h.mean()
        ac = np.correlate(h, h, 'full')[len(h) - 1:]
        lo, hi = 12, min(200, size // 4)
        lag = int(np.argmax(ac[lo:hi]) + lo)
        return lag, float(ac[lag] / ac[0]) if ac[0] else 0.0

    dy, qy = period(ys, H); dx, qx = period(xs, W)
    if min(qy, qx) < 0.5 or abs(dy - dx) > 0.15 * max(dy, dx): return None
    # refine the spacing to sub-pixel and find where the lattice starts (circular mean of the positions)
    def phase(v, d):
        ang = 2 * np.pi * (v % d) / d
        return float((np.angle(np.mean(np.exp(1j * ang))) % (2 * np.pi)) / (2 * np.pi) * d)
    for _ in range(2):
        k = np.round((ys - phase(ys, dy)) / dy); dy = float(np.polyfit(k, ys, 1)[0]) if np.ptp(k) > 3 else dy
        k = np.round((xs - phase(xs, dx)) / dx); dx = float(np.polyfit(k, xs, 1)[0]) if np.ptp(k) > 3 else dx
    sizes = [max(s[0].stop - s[0].start, s[1].stop - s[1].start) for s in cands]
    gray = float(np.median([g[s].min() for s in cands]))
    return dict(y0=phase(ys, dy), dy=dy, x0=phase(xs, dx), dx=dx, r=float(np.median(sizes)) / 2, gray=gray)
