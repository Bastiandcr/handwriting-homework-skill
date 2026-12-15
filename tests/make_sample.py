"""Synthetic handwriting samples for the tests: text "written" letter by letter with a handwriting
font on a lined (or squared) page, optionally rotated, bent and unevenly lit like a phone photo.

make_sample(path, ...) returns the labels the pipeline should get: one token per letter, per text line.
"""
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
WRITER_FONT = os.path.join(HERE, '..', 'assets', 'IndieFlower-Regular.ttf')

TEXT = [
    "the quick brown fox jumps over",
    "a lazy dog while seven big",
    "wolves hide in the dark woods",
    "Many happy children quietly",
    "dance and sing for joy every day",
    "Grandma bakes fresh pies with",
    "sweet apples plums and cherries",
    "Peter likes reading exciting books",
    "about knights castles and dragons",
    "Zebras quickly jump over fences",
]


def make_sample(path, W=1240, H=1754, spacing=60, first=220, margin=150, angle=0.0, bend=0.0,
                light=0.0, squared=False, size=None, text=TEXT, every=1, seed=1, rough=False, tilt=0.0, dotted=False):
    """rough: every letter a little rotated, scaled, shifted and bolder or thinner, plus blur and noise,
    so the tests do not only see perfect font letters. tilt: camera tilted forward (top of the page wider)."""
    rnd = np.random.RandomState(seed)
    paper, line, ink = (250, 250, 248), (190, 196, 205), (25, 30, 70)
    im = Image.new('RGB', (W, H), paper); d = ImageDraw.Draw(im)
    step = spacing
    y = first
    while y < H and not dotted:
        d.line([(0, y), (W, y)], fill=line, width=2); y += step
    if dotted:    # dotted paper: grey dots on a square lattice, no lines and no margin
        for yy in range(first % step, H, step):
            for xx in range(12, W, step):
                d.ellipse([xx - 2, yy - 2, xx + 2, yy + 2], fill=(175, 175, 178))
    if squared:
        x = 10
        while x < W:
            d.line([(x, 0), (x, H)], fill=line, width=2); x += step
    elif not dotted:
        d.line([(margin, 0), (margin, H)], fill=(225, 120, 120), width=2)
    F = ImageFont.truetype(WRITER_FONT, size or int(spacing * 0.75))
    labels = []
    for k, row in enumerate(text):
        li = k * every
        base = first + li * step - 0.12 * spacing
        x = (margin if not squared else 2 * step) + 20
        toks = []
        for word in row.split():
            for ch in word:
                bb = F.getbbox(ch)
                if not rough:
                    d.text((x - bb[0], base), ch, fill=ink, font=F, anchor='ls')
                    x += (bb[2] - bb[0]) + 5 + rnd.randint(0, 3)
                else:
                    s_ = 1 + rnd.uniform(-0.1, 0.1)
                    Fi = ImageFont.truetype(WRITER_FONT, max(8, int(F.size * s_)))
                    n = int(F.size * 2.4)
                    lay = Image.new('L', (n, n), 0); ld = ImageDraw.Draw(lay)
                    ld.text((n // 2, n // 2), ch, fill=255, font=Fi, anchor='ls', stroke_width=int(rnd.rand() < 0.3))
                    lay = lay.rotate(rnd.uniform(-7, 7), resample=Image.BICUBIC, center=(n // 2, n // 2))
                    bx = lay.getbbox()
                    if bx is None: continue
                    dy = rnd.uniform(-0.04, 0.04) * spacing
                    im.paste(Image.new('RGB', lay.size, ink), (int(x - bx[0]), int(base - n // 2 + dy)), lay)
                    x += (bx[2] - bx[0]) + 3 + rnd.randint(0, 5)
                toks.append(ch)
            x += int(0.55 * spacing)
        labels.append(dict(line=k, tokens=' '.join(toks)))   # index among the lines written on
    a = np.asarray(im).astype(float)
    if bend:      # paper that is not flat: lines bow up and down across the page
        Y, X = np.mgrid[0:H, 0:W]
        dy = bend * np.sin(np.pi * X / W)
        from scipy import ndimage as nd
        a = np.stack([nd.map_coordinates(a[..., c], [Y + dy, X], order=1, mode='nearest') for c in range(3)], -1)
    if light:     # uneven lighting: darker toward one corner
        Y, X = np.mgrid[0:H, 0:W]
        a = a * (1 - light * (X / W * 0.6 + Y / H * 0.4))[..., None]
    if rough:
        from scipy import ndimage as nd
        a = nd.gaussian_filter(a, (0.7, 0.7, 0)) + rnd.normal(0, 4, a.shape)
    im = Image.fromarray(a.clip(0, 255).astype(np.uint8))
    if tilt:      # perspective: top edge wider than the bottom edge, as with a phone held at an angle
        k = tilt * W
        coeffs = _perspective([(0, 0), (W, 0), (W, H), (0, H)], [(-k, 0), (W + k, 0), (W - k, H), (k, H)])
        im = im.transform((W, H), Image.PERSPECTIVE, coeffs, Image.BICUBIC, fillcolor=paper)
    if angle:
        im = im.rotate(angle, resample=Image.BICUBIC, fillcolor=paper)
    im.save(path)
    return labels


def _perspective(dst, src):
    """Coefficients for PIL's PERSPECTIVE transform mapping output points dst to input points src."""
    A, b = [], []
    for (x, y), (u, v) in zip(dst, src):
        A += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]; b += [u, v]
    return list(np.linalg.solve(np.array(A, float), np.array(b, float)))


if __name__ == '__main__':
    import sys, json
    print(json.dumps(make_sample(sys.argv[1] if len(sys.argv) > 1 else 'sample.png'), indent=1))
