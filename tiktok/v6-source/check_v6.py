#!/usr/bin/env python3
"""Check the finished v6 MP4: what you see and hear, nothing else (issue #5, Testing Decisions).

usage: python3 check_v6.py <video.mp4> [stills_dir]
Checks 1080x1920, 30 fps, 44-46 s, stereo, -14 LUFS +/-1, true peak < -1.5 dBTP, last frame ~ first frame,
and writes stills at fixed times (hook, teacher, three e, result moment, reveal, end card) for the visual checklist.
"""
import json, re, subprocess, sys, os
import numpy as np

STILLS = {'hook': 1.0, 'lehrerin': 12.4, 'drei_e': 13.6, 'ergebnis': 34.0, 'eh_nah': 35.8, 'aufloesung': 39.3, 'endbild': 42.5}
CHECKLIST = """Sichtprüfung der Standbilder:
- hook/aufloesung: A- und B-Abzeichen verdecken kein Wort
- alle: nichts Wichtiges im unteren TikTok-Streifen (unter y=1520) und nicht rechts unter den Buttons
- ergebnis/eh_nah: Fach Deutsch, Klasse 10, 1 Seite, Thema passt zum Rest
- endbild: "Skill kostenlos auf GitHub", "Link im Profil" lesbar"""

def run(*a): return subprocess.run(a, capture_output=True, text=True)

def frame(path, t):
    r = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{t:.3f}', '-i', path, '-frames:v', '1', '-f', 'rawvideo',
                        '-pix_fmt', 'gray', '-s', '270x480', '-'], capture_output=True)
    return np.frombuffer(r.stdout, np.uint8).astype(float)

def main(path, stills_dir=None):
    ok = True
    def check(name, cond, val):
        nonlocal ok; ok &= bool(cond); print(f"{'OK  ' if cond else 'FAIL'} {name}: {val}")
    p = json.loads(run('ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', path).stdout)
    v = next(s for s in p['streams'] if s['codec_type'] == 'video')
    a = next((s for s in p['streams'] if s['codec_type'] == 'audio'), None)
    dur = float(p['format']['duration']); num, den = map(int, v['r_frame_rate'].split('/'))
    check('Auflösung 1080x1920', (v['width'], v['height']) == (1080, 1920), f"{v['width']}x{v['height']}")
    check('30 fps', abs(num / den - 30) < 0.01, f'{num / den:.2f}')
    check('Länge 44-46 s', 44 <= dur <= 46, f'{dur:.2f} s')
    check('Audio stereo', a is not None and a.get('channels') == 2, a and a.get('channels'))
    e = run('ffmpeg', '-nostats', '-i', path, '-map', '0:a', '-af', 'ebur128=peak=true', '-f', 'null', '-').stderr
    i_lufs = float(re.findall(r'I:\s+(-?[\d.]+) LUFS', e)[-1]); tp = float(re.findall(r'Peak:\s+(-?[\d.]+) dBFS', e)[-1])
    check('Lautheit -14 LUFS +/-1', abs(i_lufs + 14) <= 1, f'{i_lufs} LUFS')
    check('True Peak < -1.5 dBTP', tp < -1.5, f'{tp} dBTP')
    f0, f1 = frame(path, 0), frame(path, dur - 1 / 30 - 0.01)
    diff = np.abs(f0 - f1).mean() if len(f0) == len(f1) and len(f0) else 999
    check('letztes Bild = erstes Bild', diff < 6, f'mittlere Abweichung {diff:.1f}/255')
    if stills_dir:
        os.makedirs(stills_dir, exist_ok=True)
        for n, t in STILLS.items():
            run('ffmpeg', '-v', 'error', '-y', '-ss', str(t), '-i', path, '-frames:v', '1', f'{stills_dir}/{n}_{t:.1f}.png')
        print(f'Standbilder in {stills_dir}\n' + CHECKLIST)
    print('ALLES OK' if ok else 'FEHLER')
    return 0 if ok else 1

if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:]))
