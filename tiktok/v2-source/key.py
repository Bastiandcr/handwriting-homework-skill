"""Separate the foreground (cards, captions, UI) of the original video from its
smooth glow background, and composite it onto a new background.

out = I + (1 - a) * (Bnew * s - Bold * s)
  I    original frame
  Bold smooth estimate of the old background (normalised convolution)
  a    foreground alpha (1 on cards / text, 0 on background)
  s    luminance ratio I/Bold on background pixels (keeps shadows)
"""
import numpy as np, cv2
from scipy import ndimage as ndi

def luma(x):
    return x[..., 0] * 0.299 + x[..., 1] * 0.587 + x[..., 2] * 0.114

def nc_blur(img, w, scale=8, sigma=5):
    """Normalised convolution at low resolution, filled across holes by a pyramid."""
    h, wd = w.shape
    sh, sw = h // scale, wd // scale
    im = cv2.resize(img * w[..., None], (sw, sh), interpolation=cv2.INTER_AREA)
    ww = cv2.resize(w, (sw, sh), interpolation=cv2.INTER_AREA)
    num = cv2.GaussianBlur(im, (0, 0), sigma)
    den = cv2.GaussianBlur(ww, (0, 0), sigma)[..., None]
    est = num / np.maximum(den, 1e-6)
    # fill where den tiny with coarser levels
    for s2 in (3, 8, 20):
        num2 = cv2.GaussianBlur(im, (0, 0), sigma * s2)
        den2 = cv2.GaussianBlur(ww, (0, 0), sigma * s2)[..., None]
        est2 = num2 / np.maximum(den2, 1e-6)
        k = np.clip(den / 0.15, 0, 1)
        est = est * k + est2 * (1 - k)
        den = np.maximum(den, den2)
    return cv2.resize(est, (wd, h), interpolation=cv2.INTER_CUBIC)

def fg_alpha(I, debug=False, card_rgb=None):
    Ib = cv2.GaussianBlur(I, (0, 0), 1.2)
    L = luma(Ib)
    mx = Ib.max(2); mn = Ib.min(2)
    sat = (mx - mn) / np.maximum(mx, 1e-3)
    # initial background candidates: not bright, not strongly coloured-bright
    cand = (L < 0.42) & ~((sat > 0.55) & (mx > 0.55))
    B = nc_blur(Ib, cand.astype(np.float32))
    for it in range(2):
        LB = np.maximum(luma(B), 0.02)
        ratio = L / LB
        cI = Ib / np.maximum(L, 0.02)[..., None]
        cB = B / LB[..., None]
        chroma = np.abs(cI - cB).sum(2) * np.clip(L / 0.12, 0, 1)
        d = np.abs(Ib - B).sum(2)
        fg = (ratio > 1.55) | ((chroma > 0.55) & (d > 0.12)) | (d > 0.45)
        # dark, coloured pixels are old-background glow (purple/blue), not foreground
        fg &= ~((L < 0.25) & (sat > 0.35))
        if card_rgb is not None:
            near = (np.abs(I - np.array(card_rgb, np.float32) / 255).max(2) < 0.03)
            near = ndi.binary_opening(near, iterations=3)
            lab_n, nn = ndi.label(near)
            if nn:
                sizes = ndi.sum(near, lab_n, index=np.arange(1, nn + 1))
                big = np.zeros(nn + 1, bool); big[1:] = sizes > 60000
                near = big[lab_n]
                near = ndi.binary_fill_holes(near)
            fg = fg | near
        fg = ndi.binary_opening(fg, iterations=1)
        bgm = ~ndi.binary_dilation(fg, iterations=18)
        B = nc_blur(Ib, (bgm & (L < 0.6)).astype(np.float32))
    # fill holes, but keep holes that look like background (letter counters)
    filled = ndi.binary_fill_holes(fg)
    holes = filled & ~fg
    lab, n = ndi.label(holes)
    if n:
        d = np.abs(Ib - B).sum(2)
        idx = np.arange(1, n + 1)
        mean_d = ndi.mean(d, lab, index=idx)
        area = ndi.sum(holes, lab, index=idx)
        keep_bg = np.zeros(n + 1, bool)
        keep_bg[1:] = (mean_d < 0.10) & (area <= 8000)
        filled[keep_bg[lab]] = False
        big = np.zeros(n + 1, bool); big[1:] = area > 8000
        bigpix = big[lab]
        filled[bigpix & (((d < 0.12) & (L < 0.4)) | (L < 0.3))] = False
    a = filled.astype(np.float32)
    a = cv2.GaussianBlur(a, (0, 0), 0.8)
    if debug:
        return a, B, fg
    return a, B

def composite(I, Bnew, a, B):
    LB = np.maximum(luma(B), 0.02)
    s = luma(cv2.GaussianBlur(I, (0, 0), 2.0)) / LB
    s = np.clip(s, 0.25, 1.35)[..., None]
    out = I + (1 - a)[..., None] * (Bnew * s - B * s)
    # pure background: drop the old grain residual entirely
    return np.clip(out, 0, 1)

PALETTE = [(1, 1, 1), (255/255, 90/255, 137/255), (254/255, 223/255, 72/255), (247/255, 221/255, 110/255)]

def composite_soft(I, Bnew, a, B):
    """Like composite(), but semi-transparent fg in a known colour (white text fading in,
    pink/yellow words) gets a fractional alpha, so the old background does not tint it."""
    D = I - B
    best_a = np.ones(a.shape, np.float32); best_r = np.full(a.shape, 9.0, np.float32)
    for c in PALETTE:
        P = np.array(c, np.float32) - B
        al = np.clip((D * P).sum(2) / np.maximum((P * P).sum(2), 1e-4), 0, 1)
        r = np.abs(I - (B + al[..., None] * P)).sum(2)
        upd = r < best_r
        best_a[upd] = al[upd]; best_r[upd] = r[upd]
    m = (a > 0.5) & (best_r < 0.10) & (best_a < 0.95) & (best_a > 0.05)
    a2 = np.where(m, best_a, a)
    return composite(I, Bnew, a2, B)
