import sys, subprocess, numpy as np
sys.path.insert(0, '/tmp/claude-0/s/630345084050/scratchpad')
from key import fg_alpha, composite
from PIL import Image
import cv2; cv2.setNumThreads(1)
V = '/mnt/user-data/uploads/8b0ca3ea-9491-47ba-b73f-7da62e40edba/handwriting-homework-tiktok.mp4'
start, end, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
W, H, FPS = 1080, 1920, 30
Bnew = np.asarray(Image.open('/tmp/claude-0/s/630345084050/scratchpad/board.png')).astype(np.float32) / 255
dec = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', V, '-vf', f'select=between(n\\,{start}\\,{end-1})', '-fps_mode', 'passthrough',
                        '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE)
enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS),
                        '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', '12', '-pix_fmt', 'yuv420p', out], stdin=subprocess.PIPE)
n = start
while n < end:
    buf = dec.stdout.read(W * H * 3)
    if len(buf) < W * H * 3: break
    I = np.frombuffer(buf, np.uint8).reshape(H, W, 3).astype(np.float32) / 255
    a, B = fg_alpha(I, card_rgb=(13, 16, 25) if n >= 900 else None)
    o = composite(I, Bnew, a, B)
    enc.stdin.write((o * 255 + 0.5).astype(np.uint8).tobytes())
    n += 1
    if n % 50 == 0: print(out, n, flush=True)
enc.stdin.close(); enc.wait(); dec.wait()
print('done', out, n)
