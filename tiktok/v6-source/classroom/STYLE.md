# Classroom scene v6: style plan (shared by every shot)

Source of truth for everyone who draws a shot. Issue #5 (Q13-Q25) decided the content; this file fixes the look.
Scene length 13.0 s (intro-local time, 0 = first frame of the scene; in the final video it runs 4.5-17.5 s).

## Look in one sentence

Semi-realistic editorial illustration in 2.5D: real human proportions, painted-looking soft gradients instead of
outlines, one warm window light from the left, cool green-teal shadows, shallow depth of field, a camera that always
moves a little and has weight. Think multiplane camera (flat painted layers at different depths, camera moves
through them), not cartoon, not 3D render. No black outlines; shapes are separated by value and light.

References used (technique, not copied art): 2.5D parallax / multiplane camera work (layers at depth, camera moves,
gradual blur for depth of field, "small relative movements, soft shadows and very gradual depth-of-field effects go a
long way to represent reality"); portrait lighting with a side key from a window plus a thin warm rim to separate the
figure; film reverse-angle teacher shots lit by a strong side light with the far side of the frame darker.

## Palette (CSS variables in classroom.html)

Video palette, unchanged: `--board #2E4A3E` chalkboard green, `--chalk #EEF1EA`, `--paper #FDFDFB`,
`--yel #F7D94C`, `--red #E8413A` (red ONLY for the teacher's pen, the circles and the 6).
Realism needs a few natural tones; keep them desaturated and pulled toward green in shadow:

| use | light side | shadow side |
|---|---|---|
| walls | `#D9D2BF` | `#7F8C80` |
| wood (desks, floor) | `#B98A5E` | `#5B4636` |
| skin A (teacher) | `#E9B999` | `#9C6E5C` |
| skin B, C (pupils) | `#D9A47F` / `#8D5B3E` | `#8A5C47` / `#4B2F22` |
| teacher hair | `#3A2A22` with one grey streak `#8C857C` | `#1C1512` |
| teacher cardigan | `#2F4F4A` (deep teal) | `#18292A` |
| teacher blouse | `#EDE6D6` | `#9AA095` |
| sun light | `#FFE9B0` (screen blend, 20-45 %) | |
| ambient shadow tint | `#1E3A36` (multiply, 25-40 %) | |

## Light

- Key: low morning sun through tall windows on the LEFT wall (as seen from the student's seat). Warm, soft-edged
  window shapes fall on desks and floor to the right; faint god rays with slow dust motes in the room shots.
- Fill: cool, from the room, never black. Darkest value `#0E1714`.
- Rim: thin warm rim on the side of heads and shoulders facing the window.
- Faces: the side toward the window is lit (warm), the other side in cool shadow; soft terminator (gradient ~15 % of
  face width), cast shadow under nose, brow and chin. Glasses catch a short specular glint when she looks up.
- Mood ramps with the beats: the room gets a darker vignette while she walks (handled globally by the harness).

## Camera

- Every shot moves: slow push or drift; nothing is ever fully static. Moves ease in/out (no linear starts).
- Depth: build each shot from 3-6 layers, each with a depth `z` (0 = focus plane). Use `CAM.apply(layers, cam)` from
  `lib.js`: parallax offset ∝ 1/(1+z), blur ∝ |z - focus|. Foreground layers (desk edge, a pupil's shoulder) are blurred
  and move most; background (board, windows) moves least.
- Handheld feel: `drift(t, amount)` from `lib.js`, amount 0.5-1 in calm shots, `shake()` for the slap and the 6.
- Weight: things that land (printout, hand, the 6) overshoot or squash and settle in 2-4 frames, then hold.
- Whip pan between face and class: motion blur via `filter: blur()` along the direction plus a 3-frame smear.

## Cast (cast.js builds these; every shot uses cast.js, nobody redraws the teacher)

- **Frau Brandt, the teacher**: mid 40s, tall, slim; chin-length dark bob with one grey streak over her left temple;
  thin dark rectangular glasses; deep teal cardigan over an off-white blouse; dark trousers; holds the printout.
  Expressions (parameters, blended 0-1): `neutral`, `suspicious` (one brow down, eyes narrowed, lips pressed),
  `stern` (both brows down and in, nostrils, mouth corners down), plus visemes `a`, `e`, `i`, `o`, `m` for speaking and
  `blink`. Head turn -1..1, gaze x/y.
- **Pupils** (8 in the room, 3 rows of 3 minus your seat): mixed hair (ponytail, short, curly, hoodie, braids),
  skin A/B/C mixed. From behind: head, hair, shoulders, chair back. Turned round (S6): faces with `curious`, `shocked`
  (`Ohhh`: round mouth, raised brows, wide eyes), `smirk`.
- **You** (the student): only seen as your hands, sleeves light grey hoodie `#B9BDB6`, skin B.

## Shots (intro-local seconds)

| id | time | content | camera | sound sync |
|---|---|---|---|---|
| chat | 0.00-2.00 | chat UI: prompt typed, answer, printout drops in (a handwriting FONT, Indie Flower) | push up out at 1.85-2.05 with blur | narrator line starts at 0.1 |
| room | 2.00-5.40 | your seat: three rows, board "Abgabe: heute!", clock, window light; teacher at the board lifts the printout to her eyes (2.4-3.0), lowers it, looks straight at you (3.3, glasses glint), walks down the aisle (steps 3.95, 4.25, 4.55, 4.85, 5.15), heads turn as she passes | slow push 2.0-3.9, then creep forward and down while she walks; room darkens | murmur until 3.9, then heels on the steps, clock, heartbeat |
| desk | 5.40-6.60 | your desk from above: your exercise book (real handwriting, `heft_crop.png`) and your hands; her hand slaps the printout down at 5.55 next to it | shake on 5.55, slow push after | slap at 5.55 |
| face | 6.60-8.00 | her face from below, suspicious to stern; says "Das ist nicht …" (6.75-7.80) | slow push-in, slight dutch tilt | teacher line part 1 |
| ecu | 8.00-9.00 | close on the printout: the red pen circles three identical "e" (same glyph, three places) | macro, very shallow DOF, slide along the line | silence then "… deine Handschrift." (8.08-8.95) |
| klass | 9.00-10.10 | whip pan in, the whole class has turned round, eyes on you | whip pan 9.00-9.15, then slow push | boom, "Ohhh" |
| grade | 10.10-13.00 | back on the printout: a red 6 is slammed on it at 10.20, "Ungenügend." written at 10.6-11.2; hold | shake at 10.20, slow push | boom, pen |

## Printout

Same text as v5 (`SHEET_HTML` in `../intro.html`) but set in **Indie Flower** (`indieflower.woff2`, OFL), ink
`#1E2A55` ballpoint-blue like a printed "handwriting" font. Meta line `Deutsch · Hausaufgabe` / `Klasse 10`
(matches the rest of the video). Must stay a real, readable DOM/SVG text layer above the illustration. Because it is a
font, every "e" is the identical glyph: that is the story of the ecu shot.

## Contract for shot modules (see classroom.html)

```js
SHOT('id', {
  build(root) { /* root: a 1080x1920 div. Build DOM/SVG once. */ },
  render(lt, t) { /* lt = seconds since the shot started, t = scene time. Pure: same t gives same frame. */ }
});
```

Rules: no `Date.now`, no CSS transitions/animations, no `requestAnimationFrame`; everything is a function of `t`.
No randomness unless seeded (`rng(seed)` in lib.js). Keep the bottom 380 px free of text (TikTok UI); faces and
key action between y 300 and 1450. Fonts: Kalam (chalk), Indie Flower (printout), IDB/IDS (Inter Display) for UI.

## Motion rules (from the Emil Kowalski / Impeccable motion guidance)

- Ease-out for things entering, ease-in-out for camera, ease-in only for things leaving fast.
- Nothing linear except the clock hand and dust.
- Stagger groups (heads turning, pupils reacting) by 40-90 ms, not all at once.
- Overshoot only for impacts; keep it to one bounce.
- Hold a beat after every impact (≥ 6 frames) so the eye can read it.
