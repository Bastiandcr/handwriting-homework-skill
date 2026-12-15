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
                light=0.0, squared=False, size=None, text=TEXT, every=1, seed=1):
    rnd = np.random.RandomState(seed)
    paper, line, ink = (250, 250, 248), (190, 196, 205), (25, 30, 70)
    im = Image.new('RGB', (W, H), paper); d = ImageDraw.Draw(im)
    step = spacing
    y = first
    while y < H:
        d.line([(0, y), (W, y)], fill=line, width=2); y += step
    if squared:
        x = 10
        while x < W:
            d.line([(x, 0), (x, H)], fill=line, width=2); x += step
    else:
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
                d.text((x - bb[0], base), ch, fill=ink, font=F, anchor='ls')
                x += (bb[2] - bb[0]) + 5 + rnd.randint(0, 3)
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
    im = Image.fromarray(a.clip(0, 255).astype(np.uint8))
    if angle:
        im = im.rotate(angle, resample=Image.BICUBIC, fillcolor=paper)
    im.save(path)
    return labels


if __name__ == '__main__':
    import sys, json
    print(json.dumps(make_sample(sys.argv[1] if len(sys.argv) > 1 else 'sample.png'), indent=1))
