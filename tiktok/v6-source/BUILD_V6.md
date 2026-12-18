# TikTok v6: how to rebuild

Needs Node + Playwright (Chromium), Python 3 with numpy, scipy, soundfile, ffmpeg. Run everything from `tiktok/v6-source/`.

| time | segment | source | render |
|---|---|---|---|
| 0.00-4.90 | hook: quiz A/B | `rest/quiz.html` | `rest/out/hook.mp4` (`t_hook.json`, i/30, 147 frames) |
| 4.90-17.90 | classroom | `classroom/classroom.html` | `classroom/stills/classroom_silent.mp4` (`t_class.json`, 390 frames) |
| 17.90-36.60 | sponge, Schritt 1-3, result | `rest/steps.html` | `rest/out/steps.mp4` (`t_steps.json`, 17.90+i/30, 561 frames) |
| 36.60-45.90 | A/B reveal, GitHub end card, loop | `rest/quiz.html` | `rest/out/abend.mp4` (`t_abend.json`, 36.60+i/30, 279 frames) |

1. Assets: `python3 rest/make_quiz_pages.py` and `python3 rest/make_steps_assets.py` (outputs are committed too);
   `board.png`, `heft_crop.png`, `smear.png`, `chalkmask.png` from `../v2-source/assets.zip`.
2. Render each page: `cd rest && node ../render.js quiz.html video out/hook.mp4 out/t_hook.json` (same for the others; about 1 s per frame).
3. `./build_v6.sh` concatenates, mixes the sound (`make_v6_audio.py`), normalises to -14 LUFS and runs `check_v6.py`
   (stills for the visual checklist land in `out/check/`).

Sound: all effects synthesised (the Epidemic Sound effects of v5 were licensed for v5 only).
Voice: `voice6/clone_all.wav` is one Higgsfield seed_audio job with the client's v5 narration as audio reference;
`voice6/cut_lines.py` / `tighten.py` cut it into lines. Kept lines from v1: `v1-material/voice/line_2..4.wav`; classroom narrator from `ton/v4_ton.m4a`.
