# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack
No website yet. The surface in use is in-video graphics for TikTok: vertical MP4, 1080×1920, 30 fps, built from code (HTML/CSS frames or Python) and assembled with ffmpeg. Generated stills and voice come from Higgsfield. A link-in-bio page, if one is built later, defaults to static HTML/CSS.

## Users
All students, school and university alike, who write essays, summaries, comments and written answers by hand or on a tablet (e.g. Goodnotes). They meet the account on TikTok while scrolling, not while searching for a tool.

## Product Purpose
The owner's personal TikTok account. Handwriting Homework (this repository: a Claude skill that writes a school assignment as a page in the student's own handwriting, on their own paper template) is one topic on it, not the whole account.

Success means, in the owner's words:
- people install the skill (download the ZIP from GitHub and upload it to Claude);
- the repository gets GitHub stars, so more people find it;
- viewers see a real result, a page in someone's own handwriting;
- the account itself gains followers.

## Positioning
The skill writes with the student's real cut-out letters on their real paper, not a handwriting font: one handwritten page in, a new text in the same handwriting out (see README "How it works").

## Operating Context
- Viewers watch on phones, vertically, with sound often off, so every spoken line is also on screen.
- Installing means leaving TikTok: GitHub → green Code button → Download ZIP → Claude app Settings → Capabilities → Skills → upload the whole ZIP.
- Videos for this topic are in German so far, narrated in the owner's own voice. The skill's docs are English and German.
- Higgsfield runs on a free plan with a small credit balance: plan stills and short voice lines, not full generated video clips, unless the owner tops up.

## Capabilities and Constraints
- The skill writes running text and bullet lists only: no math formulas, calculations, drawings, tables or crossings-out. Joined-up (cursive) writing works only partly.
- The first TikTok video (39 s, "A oder B?" quiz → how it works → GitHub) was built from an HTML project (`index.html`, frame by frame); the owner keeps that project as a ZIP. v2 and v4 were built on top of it, v5 rebuilds its scenes from that project (`tiktok/v5-source/`).
- Open decisions: link-in-bio page, profile look, whether later videos are also in English.

## Brand Commitments
- Fair use: the README's text stays (check whether the school allows AI help; handing in AI-written text as your own work is cheating at most schools; read, understand and make the text your own), and the skill says it once at the start of every run.
- Video hooks: the owner decided (December 2026) that a video may open on the scenario of a student whose AI homework was caught because it was not in his handwriting, followed by "Das muss jetzt aber nicht mehr so sein." Since v5 (December 2026) the owner decided that a video does not have to carry the line that you have to read and understand the text yourself ("Verstehen muss man den Text trotzdem selbst"); that reminder stays in the README and in the skill, which says it at the start of every run.
- Privacy: a viewer's or student's handwriting is never published without their consent; the repository never commits anyone's handwriting.
- School context: graphics should feel like school (paper, chalkboard, red pen, notebooks), not like a glossy AI product.
- Video palette (since v5): chalkboard green, chalk white and paper white, plus one yellow (#F7D94C) for highlights and one red (#E8413A) for the teacher's pen and "KI". No other accent colours (no pink, blue, orange, purple, cyan or green badges), and no decorative emoji in headlines.

## Evidence on Hand
- `docs/real-example.png`: a real handwritten page and a new text set in the same handwriting, published on purpose by the repository owner.
- `docs/demo.png`: a synthetic demo (a crooked phone photo and the page set from its letters); its handwriting comes from a font, not a real person.
- `README.md`: the feature list, install steps and fair-use text, in English and German.
- The first TikTok video, `handwriting-homework-tiktok.mp4` (branch `claude/compassionate-darwin-utvtud`), with the owner's voice.
- TikTok v5, `tiktok/handwriting-homework-tiktok-v5.mp4`, with its sources in `tiktok/v5-source/`: the classroom scene, the reduced palette, no "Lesen & verstehen" scene.
- None on hand: follower or view counts, download numbers, star counts, testimonials, press. Do not invent them.

## Product Principles
1. Show the real result: the handwritten page is the proof, so it leads.
2. Make installing easy to follow: one clear path from TikTok to the skill.
3. Honest about limits: no promises the skill cannot keep (no maths, partial cursive); the reminder to understand the text yourself lives in the README and the skill.
4. The account is personal: the skill is one topic, so its look and voice fit the owner's account rather than a company brand.
