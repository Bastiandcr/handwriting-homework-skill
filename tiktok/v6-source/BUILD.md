# TikTok v5: how it was built

v5 = v4 with a new teacher scene, one palette for the whole video, and without the "Lesen & verstehen" scene.

| v5 time | what | source |
|---|---|---|
| 0.0 – 9.0 s | hook "Eine davon hab ICH geschrieben" and "Kommentar: A oder B" | v1 `index.html`, re-rendered as `main.html` |
| 9.0 – 25.0 s | **new intro**: chat → printout → classroom (POV, before the whole class) → chalk sentence | `intro.html` |
| 25.0 – 48.8 s | Schritt 1 … "B war die KI" → GitHub end card | v1 `index.html`, re-rendered as `main.html` |

## The classroom (intro.html, intro-local seconds)

| time | shot | sound |
|---|---|---|
| 0 – 3.3 | chat + printout (as v2) | narrator: "Ein Schüler hat seine Hausaufgaben mit ChatGPT gemacht." |
| 3.3 – 5.2 | your seat: the class, the board ("Abgabe: heute!"), the teacher holding the printout | class murmur |
| 5.2 – 7.4 | she walks down the aisle to you, heads turn | murmur stops; heels, clock, heartbeat, rising drone |
| 7.4 – 8.6 | your desk from above: she slaps the printout down next to your exercise book | slap, thud |
| 8.6 – 10.0 | her face from below, glasses catch the light | teacher: "Das ist nicht …" |
| 10.0 – 11.0 | close on the printout, red pen circles it | silence, then "… deine Handschrift." |
| 11.0 – 12.1 | whip pan: the whole class turns round, eyes on you | boom, "Ohhh" |
| 12.1 – 14.0 | a red 6 slammed on the printout, "Ungenügend." | boom, pen |
| 14.0 – 16.0 | sponge wipe, chalk: "Das muss jetzt aber nicht mehr so sein." (as v2) | narrator |

## Palette

Chalkboard green, chalk white, paper white, one yellow `#F7D94C`, one red `#E8413A` (only the teacher's pen and "KI").
`make_main.py` turns v1's colours into this palette (pink, blue, orange, purple, cyan and green badges are gone, headline emoji too),
replaces the colour wipes with sponge wipes on the chalkboard, and does at the source what v4's `recut.py` did to the pixels
(no burned-in subtitles, no pointing hand on the A/B pages, end card with "Link im Profil" and no Watch/Fork/Star row).

## Rebuild

Needs: Node + Playwright (Chromium), Python 3 with numpy, scipy, soundfile; ffmpeg; Inter Display fonts in `/usr/share/fonts/opentype/inter/`.

1. Unpack the v1 project ZIP (`tiktok-v1-projekt`) and the v2 ZIP (`tiktok-v2-html`) into one folder with these files:
   `index.html`, `timeline.js`, `assets/` (v1); `board.png`, `smear.png`, `chalkmask.png`, `heft_crop.png`, `kalam-700.woff2`, `caveat-600.woff2` (v2).
2. `python3 make_main.py` writes `main.html`.
3. Frame lists (30 fps; times are v1 seconds for `main.html`):
   - `t_hook.json`: frames 0–268 (the first 12 show frame 12),
   - `t_intro.json`: 481 frames, `i/30`,
   - `t_rest.json`: v1 frames 276–858, 977–1051, 1124–1179 (skips "Lesen & verstehen" and the star click).
4. `node render.js main.html video main_hook.mp4 t_hook.json`, the same for `t_rest.json` and `node render.js intro.html video intro.mp4 t_intro.json`.
5. `python3 make_audio.py handwriting-homework-tiktok-v4.mp4 teacher.wav mix.wav <sfx_dir>` cuts v4's finished sound to the new timeline and adds the classroom.
   `<sfx_dir>` holds the Epidemic Sound effects downloaded through Higgsfield for this video (`walla`, `heels`, `tick`, `heart`, `slap`, `boom`, `ohhh` as MP3).
   They are licensed per video and not in the repository: without them the script synthesises every sound.
6. Concatenate hook + intro + rest and mux with `mix.wav` (loudnorm to −14 LUFS, limiter at 0.85), as in v1's LIESMICH.

`teacher.wav`: the teacher's line, Seed Audio (Higgsfield), "Das ist nicht … deine Handschrift."
