# TikTok v2: how it was built

1. `chalkboard.py` draws the chalkboard background (`board.png`, 1080×1920).
2. `key.py` + `render_main.py` take the first video, separate cards, captions and UI from its
   glow background, and put them on the chalkboard (`out = I + (1 - a) · (board − old background)`;
   shadows carry over through the luminance ratio).
3. `fix_pass.py` re-keys the first entrance frames with soft alpha and recolours the colour wipes
   into school colours (paper cream, red pen, slate).
4. `intro.html` is the 9 s intro (chat → printout → teacher's red pen and sticky note → sponge wipe →
   chalk sentence), rendered frame by frame with `render_intro.js` (Playwright, served over http).
   It needs `board.png`, `chalkmask.png`, `smear.png`, `heft_crop.png` (a crop of
   `docs/real-example.png`, part 1) and the Google Fonts Kalam 700 and Caveat 600 as woff2.
5. `make_intro_audio.py` places the cloned voice lines (Higgsfield Seed Audio, from a 15 s sample
   of the owner's voice) and synthesised paper, pen, chalk and sponge sounds.

`assets.zip` holds the images and fonts the intro and the background step need: `board.png`,
`chalkmask.png`, `smear.png`, `heft_crop.png`, `kalam-700.woff2`, `caveat-600.woff2`, with the fonts'
licences (SIL Open Font License, `OFL-Kalam.txt`, `OFL-Caveat.txt`). Unzip it into the folder that
holds `intro.html`. The cloned voice track is not in the repository: rebuilding the audio needs a new
voice take, or your own recording of the three sentences.

The scripts still point at the working folders of the session that made them (`/tmp/...`, the uploaded MP4); change those paths before running them again.
