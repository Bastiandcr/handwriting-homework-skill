"""mp3 -> trimmed 48k mono wav + word timings (pause-aligned phrases, syllable-weighted words)."""
import json, re, subprocess, sys, wave
import numpy as np
V = '/tmp/claude-0/s/298263313523/scratchpad/vid/voice'
sys.path.insert(0, '/tmp/claude-0/s/298263313523/scratchpad/tools')
LINES = [l[1] for l in __import__('timeline').LINES] if False else None


def load(p):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', p, '-ac', '1', '-ar', '48000', '-f', 's16le', '-'], capture_output=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768


def save(p, x):
    with wave.open(p, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(48000)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())


def syl(w):
    w = w.lower()
    n = len(re.findall(r'[aeiouyäöü]+', w))
    return max(1, n) + 0.15 * len(re.sub(r'\W', '', w))


def process(i, text):
    x = load(f'{V}/line_{i}.mp3'); sr = 48000
    hop = 480; fr = np.array([np.sqrt(np.mean(x[k:k + 960] ** 2)) for k in range(0, len(x) - 960, hop)])
    th = max(0.012, fr.max() * 0.06)
    act = fr > th
    idx = np.where(act)[0]
    a, b = idx[0], idx[-1]
    s0 = max(0, a * hop - int(0.03 * sr)); s1 = min(len(x), (b + 1) * hop + 960 + int(0.06 * sr))
    y = x[s0:s1].copy()
    fade = int(0.01 * sr); y[:fade] *= np.linspace(0, 1, fade); y[-fade:] *= np.linspace(1, 0, fade)
    save(f'{V}/line_{i}.wav', y)
    # pauses inside trimmed clip
    act2 = act[a:b + 1]; pauses = []
    k = 0
    while k < len(act2):
        if not act2[k]:
            j = k
            while j < len(act2) and not act2[j]: j += 1
            if (j - k) * hop / sr >= 0.07: pauses.append(((k * hop) / sr + 0.03, (j * hop) / sr + 0.03))
            k = j
        else: k += 1
    words = text.split()
    breaks = [n for n, w in enumerate(words[:-1]) if w[-1] in ',.:?!']
    dur = len(y) / sr
    # align punctuation breaks to pauses: monotonic DP, near expected position, prefer longer pauses
    ws_all = np.array([syl(w) for w in words]); cum = np.cumsum(ws_all) / ws_all.sum()
    exp = [0.03 + cum[n] * (dur - 0.08) for n in breaks]
    P = pauses; INF = 1e9; nb, npz = len(breaks), len(P)
    def c(bi, pj):
        cen = (P[pj][0] + P[pj][1]) / 2
        return abs(cen - exp[bi]) - 1.6 * min(P[pj][1] - P[pj][0], 0.4)
    best = {}
    def f(bi, pj):  # min cost assigning breaks bi.. using pauses pj..
        if bi == nb: return 0, []
        if (bi, pj) in best: return best[(bi, pj)]
        opts = []
        for j in range(pj, npz):
            v, r = f(bi + 1, j + 1); opts.append((c(bi, j) + v, [j] + r))
        v, r = f(bi + 1, pj); opts.append((0.35 + v, [None] + r))
        best[(bi, pj)] = min(opts, key=lambda o: o[0]); return best[(bi, pj)]
    _, assign = f(0, 0)
    chosen = []
    for bi, j in enumerate(assign):
        if j is None: chosen.append((exp[bi], exp[bi]))
        else: chosen.append(P[j])
    phrases = []; st = 0
    for n in breaks: phrases.append(words[st:n + 1]); st = n + 1
    phrases.append(words[st:])
    bounds = [0.03] + [v for p in chosen for v in p] + [dur - 0.05]
    out = []
    for pi, ph in enumerate(phrases):
        t0, t1 = bounds[2 * pi], bounds[2 * pi + 1]
        ws = np.array([syl(w) for w in ph]); c = np.concatenate([[0], np.cumsum(ws)]) / ws.sum()
        for wi, w in enumerate(ph):
            out.append([w, round(t0 + c[wi] * (t1 - t0), 3), round(t0 + c[wi + 1] * (t1 - t0), 3)])
    json.dump(out, open(f'{V}/line_{i}.words.json', 'w'), ensure_ascii=False)
    print(i, f'{dur:.2f}s', 'pauses', [(round(p[0], 2), round(p[1], 2)) for p in chosen])


if __name__ == '__main__':
    import importlib.util
    spec = importlib.util.spec_from_file_location('tl', '/tmp/claude-0/s/298263313523/scratchpad/tools/timeline.py')
    src = open('/tmp/claude-0/s/298263313523/scratchpad/tools/timeline.py').read()
    L = eval(src[src.index('LINES=') + 6:src.index(']\n', src.index('LINES=')) + 1])
    for i in map(int, sys.argv[1:]): process(i, L[i][1])
