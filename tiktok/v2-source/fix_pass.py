import sys, subprocess, numpy as np
sys.path.insert(0, '/tmp/claude-0/s/630345084050/scratchpad')
from key import fg_alpha, composite_soft
from PIL import Image
V = '/mnt/user-data/uploads/8b0ca3ea-9491-47ba-b73f-7da62e40edba/handwriting-homework-tiktok.mp4'
W, H, OFF = 1080, 1920, 275
Bnew = np.asarray(Image.open('board.png')).astype(np.float32) / 255
# 1) entrance frames of the main part, re-keyed with soft alpha
orig = subprocess.run(['ffmpeg', '-v', 'error', '-i', V, '-vf', 'select=lt(n\\,10)', '-fps_mode', 'passthrough',
                       '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True).stdout
fixed = {}
for k in range(10):
    I = np.frombuffer(orig[k*W*H*3:(k+1)*W*H*3], np.uint8).reshape(H, W, 3).astype(np.float32) / 255
    a, B = fg_alpha(I)
    fixed[OFF + k] = (composite_soft(I, Bnew, a, B) * 255 + 0.5).astype(np.uint8)
# 2) wipe panels recoloured into the school palette
CREAM, RED, SLATE = (239, 233, 216), (211, 38, 46), (24, 38, 31)
WIPES = {}
for n in (271, 272, 273): WIPES[n] = [((56, 240, 168), CREAM)]
for n in (388, 389, 390): WIPES[n] = [((120, 208, 248), CREAM)]
for n in (565, 566, 567): WIPES[n] = [((160, 136, 248), CREAM)]
for n in (736, 737):      WIPES[n] = [((248, 88, 136), RED)]
for n in (274, 391, 568, 738, 861, 978):
    WIPES.setdefault(n, []).append(((16, 16, 24), SLATE))
dec = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', 'final/video_only.mp4', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE)
enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', '30', '-i', '-',
                        '-c:v', 'libx264', '-preset', 'slow', '-crf', '17', '-pix_fmt', 'yuv420p', 'final/video_fixed.mp4'], stdin=subprocess.PIPE)
n = 0; changed = 0
while True:
    b = dec.stdout.read(W * H * 3)
    if len(b) < W * H * 3: break
    f = np.frombuffer(b, np.uint8).reshape(H, W, 3)
    if n in fixed:
        f = fixed[n]; changed += 1
    m = n - OFF
    if m in WIPES:
        f = f.astype(np.int16).copy()
        for src, dst in WIPES[m]:
            d = np.abs(f - np.array(src)).max(2)
            sel = d < 34
            f[sel] = np.clip(np.array(dst) + (f[sel] - np.array(src)) * 0.4, 0, 255)
        f = f.astype(np.uint8); changed += 1
    enc.stdin.write(np.ascontiguousarray(f).tobytes()); n += 1
enc.stdin.close(); enc.wait(); dec.wait()
print('frames', n, 'changed', changed)
