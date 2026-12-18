# v6 rest of the video: build spec

Plan: GitHub issue #5 (`gh api repos/Bastiandcr/handwriting-homework-skill/issues/5 --jq .body`).
The classroom scene (`../classroom/`, 13.0 s) is finished. This spec covers everything else.
All times below are **absolute video seconds** (final MP4, 30 fps, 1080x1920, total 45.9 s).

## Timeline (fixed: the narration is already cut to it)

| segment | from–to | picture | voice (start; word times in `../voice6/timing.json`, v1 lines in `../v1-material/voice/line_N.words.json`) |
|---|---|---|---|
| HOOK | 0.00–4.90 | quiz A/B, both pages readable, movement from frame 1 | hook_t 0.00: "Eine davon hab ich geschrieben, die andere eine KI. Welche? Schreib's in die Kommentare." |
| CLASS | 4.90–17.90 | done (`../classroom/`) | – |
| SPONGE | 17.90–21.90 | sponge wipes the board, chalk sentence written | anders_t 17.95: "Das geht auch anders: Ich hab Claude meine echte Schrift beigebracht." |
| S1 | 21.90–25.30 | **Schritt 1**: upload an old exercise-book page to Claude | v1 line_2 22.00: "Ich hab Claude einfach eine alte Seite aus meinem Heft gegeben." |
| S2 | 25.30–30.85 | **Schritt 2**: letters are cut out; red stamp **KEIN FONT** slams at 28.26 (word "kein" = line_3 2.86 s); then Claude's questions (Fach, Klasse, Stil, Länge) | v1 line_3 25.40: "Der Skill schneidet meine echten Buchstaben aus, kein Font, und fragt, was ich schreiben will." |
| S3 | 30.85–36.60 | **Schritt 3**: time-lapse writing, Goodnotes, ink colour; **result moment**: full-screen finished Goodnotes page from 33.05 ("meine Schrift"), then 34.90–36.60 close-up: a real "e" and "h" from the exercise book next to generated ones | v1 line_4 30.90: "Am Ende kommt eine Seite raus: meine Schrift, mein Papier, meine Tintenfarbe." |
| AB | 36.60–39.95 | quiz A/B again; "Und? A oder B?" beat (viewer decides), then reveal: **B = KI** at 38.50 | und_t 36.65, ab_t 37.10, bwar_t 38.50 ("B war die KI.") |
| END | 39.95–45.90 | GitHub end card: "Skill kostenlos auf GitHub", "Link im Profil", "Anleitung im angepinnten Kommentar" (text only), star; last ~0.4 s cross-fades into the HOOK first frame so **the last frame equals the first frame** (loop) | github_t 40.00 "Der Skill ist kostenlos auf GitHub.", profil_t 43.00 "Link im Profil.", stern_t 44.20 "Lasst mir einen Stern da!" |

Sound effects (whooshes, pops, stamp, chalk) are mixed later by the main chat; do not make audio.
Write the moments you want a sound on into your report (time + what).

## Consistency rules (issue #5)
- Quiz texts A and B unchanged. The A/B badges must not cover any word (v5 bug: badge covered "Richter").
- One caption at a time in the hook, not two in a row. Keep the comment question visible before the reveal.
- "Schritt 1", "Schritt 2", "Schritt 3", all three, same design. Cards 30–40 % bigger than v5.
- Everywhere the same task: Fach **Deutsch**, **Klasse 10**, Länge **1 Seite** (no "½ Seite", no "9b").
  Topic: Erörterung "Ist Richter Adam eine komische Figur?" (Kleist, Der zerbrochne Krug), as the classroom printout.
- Pointing hand (if any) stays inside its card.
- "KEIN FONT" shown once, big, red stamp, at 28.26.
- The bottom TikTok strip stays free: nothing important below y = 1520, and keep the right 150 px free of key text from y = 900 down (like/comment buttons).
- No burned-in subtitles of the whole narration. Short on-screen labels are fine.

## Look
Palette (same as the classroom, `../classroom/STYLE.md`): board #2E4A3E, chalk #EEF1EA, paper #FDFDFB, one yellow #F7D94C,
one red #E8413A (red only for "KI", the KEIN FONT stamp, teacher pen). Fonts: Inter Display (IDB/IDS @font-face in
`../classroom/classroom.html`), Kalam / Caveat for chalk. Board textures: `../board.png`, `../smear.png`, `../chalkmask.png`, `../heft_crop.png`.
Motion: motion-graphics style, eased (no linear moves), overshoot only on pops/stamps, every shot has some movement
(slow push, parallax, float). Use the Emil Kowalski / impeccable motion skills' rules: ease-out for entrances ~0.3–0.5 s,
stagger 40–80 ms, nothing pops without anticipation.

## Reuse
`../main.html` is v5's hook + rest (v1 `index.html` re-coloured by `../make_main.py`; times there are v1 seconds, see `../BUILD.md`
and `../t_hook.json`, `../t_rest.json`). Reuse its DOM, CSS, quiz pages, letter assets (`../assets/`), chat/Goodnotes mock-ups, as you see fit.
v1 letter material for the e/h close-up: `../assets/letters/`, `../assets/words.json`, `../assets/data.js`.

## Output contract
- One HTML per agent in `rest/` with `window.render(t)` taking **absolute** video seconds, and `window.ready` (Promise).
- Render with `node ../render.js <page> video <out.mp4> <times.json>` (times = list of absolute seconds, 30 fps) and stills with
  `node ../render.js <page> stills <prefix> t1,t2,...` (run from `rest/`; ~1 s per frame).
- Put render output in `rest/out/` (gitignored). Check stills yourself (Read the PNGs) and fix what you see.
