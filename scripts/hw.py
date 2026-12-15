#!/usr/bin/env python3
"""Handwriting toolkit: turn a photo/screenshot/PDF of someone's handwriting into
reusable letter samples and render new text with them on the same paper.

Subcommands (run in a work folder, e.g. ./hw_work):
  analyze  <page_image|page.pdf> [--no-fix]
                                        -> page.json  (paper size, ruled lines, colours, margins); photos are
                                           evened out (lighting), rotated straight and un-bent first
  segment                               -> clusters.pkl; lists the text lines, richest first
  cluster  [--threshold 0.5]             -> clusters_1.png, _2 ... / clusters.json: letter boxes grouped by shape, to label whole groups
  grid     <lines, e.g. 3,7,9>          -> grid.png    (up to 3 lines as written, enlarged, numbered letter groups)
  extract  <labels.json> [--text t.txt] -> glyphs.pkl  (letter samples); flags labels that look wrong;
                                           with --text: which letters of t.txt still lack samples
  wishline --text t.txt [--lang de]     -> wish.txt: a few words with exactly the missing characters, for the user to write
  autolabel <wish.txt>                  -> labels.json for a photographed wish line (its text is known)
  merge    <other work folder>          -> adds the letters cut out there (wish line, 2nd page) to glyphs.pkl here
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
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # python3 -I leaves the script folder off the path
from hwlib.common import fail  # noqa: E402
from hwlib.sample import analyze, segment, grid, cluster, extract, sheet, preview, save_profile, wishline, autolabel, merge  # noqa: E402
from hwlib.layout import render  # noqa: E402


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
    elif cmd == 'wishline':
        t = opt('--text'); lang = opt('--lang')
        if not t: fail('wishline --text text.txt [--lang de]')
        wishline(t, lang)
    elif cmd == 'autolabel':
        if len(rest) != 1: fail('autolabel <wish.txt>')
        autolabel(rest[0])
    elif cmd == 'merge':
        if len(rest) != 1: fail('merge <other work folder>')
        merge(rest[0])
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
