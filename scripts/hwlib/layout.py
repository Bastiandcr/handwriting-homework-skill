"""Setting the text on the page: letter choice, hyphenation, variation, paper, PDF."""
import glob, json, math, os, pickle, random, re, shutil, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as nd
from .common import *  # noqa: F401,F403
from .photo import light_mask, line_rows
from .common import pdf_to_png
from .letters import prepare, Fallback, Deriver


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
            if P.get('dots'):        # dotted paper: draw the dots, not lines
                dd = P['dots']; r = max(1.0, dd['r'])
                yy, xx = np.mgrid[0:H, 0:W]
                fy = (yy - dd['y0']) - np.round((yy - dd['y0']) / dd['dy']) * dd['dy']
                fx = (xx - dd['x0']) - np.round((xx - dd['x0']) / dd['dx']) * dd['dx']
                cov = np.clip(r + 0.5 - np.sqrt(fx * fx + fy * fy), 0, 1)[..., None]
                img = img * (1 - cov) + linec * cov
            for r in ([] if P.get('dots') else P.get('ruled_all', P['ruled'])):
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
