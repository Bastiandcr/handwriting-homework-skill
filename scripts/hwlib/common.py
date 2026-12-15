"""Shared constants, file helpers and operations on letter images (alpha arrays)."""
import glob, json, math, os, pickle, random, re, shutil, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as nd


HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))   # the skill folder
ASSETS = os.path.join(ROOT, 'assets')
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


def rescale(g, f):
    a = Image.fromarray((g['a'] * 255).astype(np.uint8))
    a = a.resize((max(1, int(a.width * f)), max(1, int(a.height * f))), Image.LANCZOS)
    bottom = g['dy'] + g['a'].shape[0]
    return dict(a=np.asarray(a) / 255., dy=bottom - a.height, w=a.width, line=g.get('line'))


def _norm(a, n=32):
    a = crop_alpha(a); h, w = a.shape; f = (n - 4) / max(h, w)
    im = resize_alpha(a, h=max(1, h * f), w=max(1, w * f))
    out = np.zeros((n, n)); y, x = (n - im.shape[0]) // 2, (n - im.shape[1]) // 2
    out[y:y + im.shape[0], x:x + im.shape[1]] = im
    out = nd.gaussian_filter(out, 1.2); out -= out.mean()
    return out / (np.linalg.norm(out) or 1)


def slant_of(a):
    """Lean of a letter: horizontal shift per pixel upward (tan of the angle; > 0 leans right)."""
    ys, xs = np.nonzero(a > 0.4)
    if len(ys) < 10: return None
    y = ys - ys.mean(); x = xs - xs.mean(); vy = float((y * y).mean())
    return float(-(x * y).mean() / vy) if vy else None


STEMS = 'lbdhkI1'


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


UMLAUT = {'ä': 'a', 'ö': 'o', 'ü': 'u', 'Ä': 'A', 'Ö': 'O', 'Ü': 'U', 'ë': 'e', 'ï': 'i', 'ÿ': 'y', 'Ë': 'E', 'Ï': 'I'}
ACCENTS = {}
for kind, pairs in (('acute', 'éeáaíióoúuýyÉEÁAÍIÓOÚU'), ('grave', 'èeàaìiòoùuÈEÀAÒOÙU'),
                    ('circ', 'êeâaîiôoûuÊEÂAÎIÔOÛU'), ('tilde', 'ñnãaõoÑNÃAÕO'), ('cedilla', 'çcÇC'),
                    ('ring', 'åaÅA'), ('caron', 'šsčczžřrěeŠSČCŽZŘR')):
    for i in range(0, len(pairs), 2): ACCENTS[pairs[i]] = (pairs[i + 1], kind)
