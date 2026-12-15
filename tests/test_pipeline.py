"""End-to-end tests on synthetic handwriting pages: python3 -m pytest tests  (or: python3 -m unittest discover tests)"""
import json, os, shutil, subprocess, sys, tempfile, unittest
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
HW = os.path.join(HERE, '..', 'scripts', 'hw.py')
sys.path.insert(0, HERE)
from make_sample import make_sample  # noqa: E402

TEXT = ('# Mein Test\n\nDies ist ein kurzer Text, der zeigt, wie die Schrift aussieht. Unverhältnismäßigkeit und '
        'Donaudampfschifffahrtsgesellschaftskapitän sind lange Wörter.\n\n- 1813: geboren\n- Café für Straße\n')


def run(cwd, *args, ok=True):
    p = subprocess.run([sys.executable, '-I', HW, *args], cwd=cwd, capture_output=True, text=True)
    if ok and p.returncode != 0:
        raise AssertionError(f'hw.py {" ".join(args)} failed:\n{p.stdout}\n{p.stderr}')
    return p.stdout + p.stderr


def matching_labels(cwd, labels):
    """Keep only lines whose box count matches the known text (a real user labels by looking at grid.png)."""
    import pickle
    C = pickle.load(open(os.path.join(cwd, 'clusters.pkl'), 'rb'))
    return [e for e in labels if e['line'] in C and sum(len(w) for w in C[e['line']]) == len(e['tokens'].split())]


class Pipeline(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix='hwtest_')
        open(os.path.join(self.d, 'text.txt'), 'w', encoding='utf-8').write(TEXT)

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def prepare(self, name='sample.png', min_lines=8, **kw):
        labels = make_sample(os.path.join(self.d, name), **kw)
        out = run(self.d, 'analyze', name)
        run(self.d, 'segment')
        if kw.get('dotted'):     # rows of dots start above the first text line: shift the expected line numbers
            P = json.load(open(os.path.join(self.d, 'page.json')))
            shift = int(round((kw.get('first', 220) - P['ruled'][0]) / P['spacing']))
            labels = [dict(e, line=e['line'] + shift) for e in labels]
        good = matching_labels(self.d, labels)
        self.assertGreaterEqual(len(good), min_lines, f'only {len(good)} lines segmented like the text\n{out}')
        json.dump(good, open(os.path.join(self.d, 'labels.json'), 'w'))
        out += run(self.d, 'extract', 'labels.json', '--text', 'text.txt')
        return out

    def page(self, name='out.png'):
        return np.asarray(Image.open(os.path.join(self.d, name)).convert('L')).astype(float)

    def test_clean_scan(self):
        out = self.prepare()
        self.assertEqual(out.count('writing lines'), 1)     # each command runs once (it once ran twice)
        self.assertNotIn('CHECK', out)                      # correct labels are not flagged
        P = json.load(open(os.path.join(self.d, 'page.json')))
        self.assertAlmostEqual(P['spacing'], 60, delta=1)
        self.assertEqual(P['page_mm_source'], 'A4')
        out = run(self.d, 'render', 'text.txt', 'out', '--heading', 'underline')
        self.assertIn('hyphenation: de', out)
        self.assertNotIn(' 0 word(s) split', out)           # the long words were split
        self.assertIn('IndieFlower', out)                    # picks the font closest to the writer
        self.assertIn('é', out.split('derived')[1].split('\n')[0])   # accent built from strokes, not the font
        g = self.page()
        right_margin = g[:, int(g.shape[1] * 0.975):]
        self.assertGreater(right_margin.min(), 120)          # nothing runs off the right edge
        self.assertTrue(os.path.exists(os.path.join(self.d, 'out.pdf')))

    def test_no_identical_neighbours(self):
        self.prepare()
        sys.path.insert(0, os.path.join(HERE, '..', 'scripts'))
        from hwlib.layout import Picker
        import random
        pick = Picker(random.Random(1)); lst = ['a', 'b', 'c']
        seq = [pick('x', lst) for _ in range(200)]
        self.assertTrue(all(a != b for a, b in zip(seq, seq[1:])))
        self.assertTrue(all(len({a, b, c}) == 3 for a, b, c in zip(seq, seq[1:], seq[2:])))

    def test_phone_photo(self):
        out = self.prepare('photo.png', angle=2.5, bend=9, light=0.35)
        self.assertIn('rotated', out)
        self.assertNotIn('JPG', out)
        self.assertIn('lighting', out)
        run(self.d, 'render', 'text.txt', 'out')

    def test_tilted_rough_jpg_photo(self):
        # untidy letters, camera tilted forward, rotated, shadow, JPG: the hardest realistic case
        out = self.prepare('photo.jpg', min_lines=8, rough=True, tilt=0.06, angle=1.5, light=0.25)
        self.assertIn('evened out', out)
        self.assertIn('upright', out)
        self.assertIn('JPG', out)
        self.assertNotIn('CHECK', out)                      # correct labels, no false alarms
        run(self.d, 'render', 'text.txt', 'out', '--ink', 'blue')
        g = np.asarray(Image.open(os.path.join(self.d, 'out.png')).convert('RGB')).astype(int)
        inky = g[g.sum(-1) < 400]
        self.assertGreater((inky[:, 2] - inky[:, 0]).mean(), 40)   # the chosen blue ink, not grey

    def test_rough_labels_no_false_alarms(self):
        out = self.prepare(rough=True)
        self.assertNotIn('CHECK', out)

    def test_label_by_cluster(self):
        labels = make_sample(os.path.join(self.d, 'sample.png'), rough=True)
        run(self.d, 'analyze', 'sample.png'); run(self.d, 'segment')
        out = run(self.d, 'cluster')
        self.assertTrue(os.path.exists(os.path.join(self.d, 'clusters_1.png')))
        good = matching_labels(self.d, labels)
        truth = {(e['line'], i): t for e in good for i, t in enumerate(e['tokens'].split())}
        CJ = json.load(open(os.path.join(self.d, 'clusters.json')))
        from collections import Counter
        entries, mixed, covered = [], 0, 0
        for k, mem in CJ.items():               # label each group like Claude would: by its majority letter
            ts = [truth.get(tuple(m)) for m in mem]
            top, n = Counter(t for t in ts if t).most_common(1)[0]
            mixed += any(t is not None and t != top for t in ts)
            covered += sum(t is not None for t in ts)
            bad = [j for j, t in enumerate(ts) if t != top]       # unknown boxes are left out too
            entries.append(dict(cluster=int(k), token=top, **({'except': bad} if bad else {})))
        self.assertEqual(mixed, 0, 'groups must hold one letter only')
        self.assertGreater(covered, 0.85 * len(truth))      # most boxes are labelled by group
        json.dump(entries, open(os.path.join(self.d, 'labels.json'), 'w'))
        out = run(self.d, 'extract', 'labels.json', '--text', 'text.txt')
        self.assertNotIn('CHECK', out)
        run(self.d, 'render', 'text.txt', 'out')

    def test_hyphenation_is_rare_in_normal_text(self):
        body = 'Dies ist ein langer Absatz mit vielen Wörtern, der zeigt, wie sich mehrere Seiten verhalten. ' * 12
        open(os.path.join(self.d, 'text.txt'), 'w', encoding='utf-8').write('# Lang\n\n' + body)
        self.prepare()
        out = run(self.d, 'render', 'text.txt', 'out')
        n = int(out.split('hyphenation: de, ')[1].split(' ')[0])
        self.assertLessEqual(n, 2)

    def test_wrong_labels_are_flagged(self):
        labels = make_sample(os.path.join(self.d, 'sample.png'))
        run(self.d, 'analyze', 'sample.png'); run(self.d, 'segment')
        good = matching_labels(self.d, labels)
        e = good[0]; toks = e['tokens'].split()
        # mislabel: call an x-height letter a "b" and a descender letter an "o"
        i = next(k for k, t in enumerate(toks) if t in 'aceos'); toks[i] = 'b'
        j = next(k for k, t in enumerate(toks) if t in 'gpqy'); toks[j] = 'o'
        e['tokens'] = ' '.join(toks)
        json.dump(good, open(os.path.join(self.d, 'labels.json'), 'w'))
        out = run(self.d, 'extract', 'labels.json')
        self.assertIn(f"line {e['line']} box {i} 'b'", out)
        self.assertIn(f"line {e['line']} box {j} 'o'", out)

    def test_squared_paper_every_second_line(self):
        out = self.prepare(squared=True, spacing=30, first=120, every=2, size=44)
        P = json.load(open(os.path.join(self.d, 'page.json')))
        self.assertTrue(P['squared'])
        self.assertAlmostEqual(P['spacing'], 60, delta=1)     # writes on every second grid line
        self.assertGreater(len(P['ruled_all']), len(P['ruled']))
        self.assertFalse(any(v['margin'] for v in P['vlines']))   # grid columns are not margins
        run(self.d, 'render', 'text.txt', 'out')

    def test_pdf_input_and_template(self):
        img = os.path.join(self.d, 'sample.png')
        labels = make_sample(img)
        # letter-size PDF of the page
        Image.open(img).convert('RGB').save(os.path.join(self.d, 'sample.pdf'), resolution=1240 / 8.5)
        run(self.d, 'analyze', 'sample.pdf'); run(self.d, 'segment')
        P = json.load(open(os.path.join(self.d, 'page.json')))
        self.assertAlmostEqual(P['page_mm'][0], 215.9, delta=1)
        json.dump(matching_labels(self.d, labels), open(os.path.join(self.d, 'labels.json'), 'w'))
        run(self.d, 'extract', 'labels.json')
        make_sample(os.path.join(self.d, 'blank.png'), text=[])
        out = run(self.d, 'render', 'text.txt', 'out', '--template', 'blank.png')
        self.assertNotIn('WARNING', out)
        self.assertIn('216 mm', out)

    def test_overlong_word_and_no_pyphen(self):
        open(os.path.join(self.d, 'text.txt'), 'w').write('a' * 3 + 'b' * 120 + ' end')
        self.prepare()
        out = run(self.d, 'render', 'text.txt', 'out', '--lang', 'off')
        g = self.page()
        self.assertGreater(g[:, int(g.shape[1] * 0.975):].min(), 120)
        self.assertIn('hyphenation: off', out)

    def test_profile_zip_is_complete(self):
        self.prepare()
        run(self.d, 'profile', 'me.zip')
        import zipfile
        names = zipfile.ZipFile(os.path.join(self.d, 'me.zip')).namelist()
        for f in ('scripts/hw.py', 'scripts/hwlib/layout.py', 'assets/Kalam-Regular.ttf', 'profile/glyphs.pkl', 'SKILL.md'):
            self.assertIn('handwriting-homework/' + f, names)
        self.assertFalse(any('tests/' in n or '__pycache__' in n for n in names))
        # the profile works on its own: unpack it, copy the letters into a new work folder and render
        w = os.path.join(self.d, 'unpacked'); zipfile.ZipFile(os.path.join(self.d, 'me.zip')).extractall(w)
        work = os.path.join(self.d, 'work2'); os.makedirs(work)
        prof = os.path.join(w, 'handwriting-homework', 'profile')
        for f in os.listdir(prof): shutil.copy(os.path.join(prof, f), work)
        shutil.copy(os.path.join(self.d, 'text.txt'), work)
        p = subprocess.run([sys.executable, '-I', os.path.join(w, 'handwriting-homework', 'scripts', 'hw.py'),
                            'render', 'text.txt', 'out'], cwd=work, capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)

    def test_dotted_paper(self):
        out = self.prepare(dotted=True, spacing=52, first=200)
        self.assertIn('dotted paper', out)
        P = json.load(open(os.path.join(self.d, 'page.json')))
        self.assertAlmostEqual(P['spacing'], 52, delta=0.5)
        run(self.d, 'render', 'text.txt', 'out')
        g = self.page()
        self.assertLess(g[5:60, :].min(), 230)                # dots are drawn on the page
        rows = (g < 230).mean(1)
        self.assertLess(rows.max(), 0.5)                       # but no ruled lines

    def test_wish_line_flow(self):
        # the main sample lacks letters; the wish line written by the user (on other paper, other size)
        # is labelled automatically and merged in, so the font is no longer needed for them
        short = ['the quick brown fox', 'a lazy dog while']
        labels = make_sample(os.path.join(self.d, 'sample.png'), text=short)
        run(self.d, 'analyze', 'sample.png'); run(self.d, 'segment')
        json.dump(matching_labels(self.d, labels), open(os.path.join(self.d, 'labels.json'), 'w'))
        open(os.path.join(self.d, 'text.txt'), 'w').write('Gemma jumps over kind zebras, Max and Vera play.\n')
        run(self.d, 'extract', 'labels.json', '--text', 'text.txt')
        out = run(self.d, 'wishline', '--text', 'text.txt', '--lang', 'en')
        wish = open(os.path.join(self.d, 'wish.txt'), encoding='utf-8').read().split('\n')
        wish = [w for w in wish if w.strip()]
        self.assertTrue(wish)
        wd = os.path.join(self.d, 'wish'); os.makedirs(wd)
        make_sample(os.path.join(wd, 'wish.png'), text=wish, spacing=72, size=58, first=260)
        shutil.copy(os.path.join(self.d, 'wish.txt'), wd)
        run(wd, 'analyze', 'wish.png'); run(wd, 'segment')
        out = run(wd, 'autolabel', 'wish.txt')
        self.assertIn(f'{len(wish)} of {len(wish)} wish rows labelled', out)
        run(wd, 'extract', 'labels.json')
        before = run(self.d, 'render', 'text.txt', 'out1').split('fallback font')[1].split(':')[1].split('\n')[0].strip()
        out = run(self.d, 'merge', 'wish')
        self.assertIn('scaled', out)
        after = run(self.d, 'render', 'text.txt', 'out2').split('fallback font')[1].split(':')[1].split('\n')[0].strip()
        self.assertGreater(len(before), 3)
        self.assertLessEqual(len(after.replace('-', '')), 1, f'font still used for {after!r} (before: {before!r})')

    def test_two_joined_letters_flagged(self):
        sys.path.insert(0, os.path.join(HERE, '..', 'scripts'))
        from hwlib.sample import check_labels
        rnd = np.random.RandomState(0)

        def glyph(w, h, src, dy=-20):
            a = np.zeros((h, w)); a[2:-2, 2:4] = 1; a[2:4, 2:-2] = 1; a[-4:-2, 2:-2] = 1; a[2:-2, -4:-2] = 1
            return dict(a=a + rnd.rand(h, w) * 0.01, dy=dy, w=w, line=src[0], src=src)
        G = {k: [glyph(14, 18, (1, i)) for i in range(4)] for k in 'aceonrsu'}
        G['b'] = [glyph(28, 34, (2, 5), dy=-36)]                 # "bs" labelled as b: twice a letter's width
        G['h'] = [glyph(14, 34, (3, i), dy=-36) for i in range(3)]
        flagged = {(src, k) for src, k, why in check_labels(G)}
        self.assertIn(((2, 5), 'b'), flagged)
        self.assertEqual(len(flagged), 1, flagged)

    def test_label_several_groups_at_once(self):
        labels = make_sample(os.path.join(self.d, 'sample.png'))
        run(self.d, 'analyze', 'sample.png'); run(self.d, 'segment'); run(self.d, 'cluster')
        good = matching_labels(self.d, labels)
        truth = {(e['line'], i): t for e in good for i, t in enumerate(e['tokens'].split())}
        CJ = json.load(open(os.path.join(self.d, 'clusters.json')))
        e_groups = [int(k) for k, m in CJ.items() if all(truth.get(tuple(x)) == 'e' for x in m)]
        self.assertGreaterEqual(len(e_groups), 1)
        json.dump([{'clusters': e_groups, 'token': 'e'}], open(os.path.join(self.d, 'labels.json'), 'w'))
        out = run(self.d, 'extract', 'labels.json')
        n_e = sum(len(CJ[str(k)]) for k in e_groups)
        self.assertIn(f"'e': {n_e}", out)

    def test_friendly_errors(self):
        out = run(self.d, 'segment', ok=False)
        self.assertIn('run analyze first', out)
        self.assertNotIn('Traceback', out)
        out = run(self.d, 'render', 'text.txt', ok=False)
        self.assertNotIn('Traceback', out)


if __name__ == '__main__':
    unittest.main()
