# v6 build status (for resuming work)

Plan: GitHub issue #5. Branch `claude/wizardly-ramanujan-drj0qu`. Client (2026-12-18 01:25 CET): keep going alone,
all permissions, follow the plan, a finished video in the morning.

## State
- Finished build: `out/handwriting-homework-tiktok-v6.mp4` (gitignored; rebuild with `./build_v6.sh`).
  `check_v6.py` passes: 1080x1920, 30 fps, 45.9 s, stereo, -14.6 LUFS, TP -1.9 dBTP, last frame = first frame.
- Segments: `rest/quiz.html` (hook 0-4.9, A/B 36.6-39.95, end 39.95-45.9), `classroom/` (4.9-17.9),
  `rest/steps.html` (sponge + Schritt 1-3 + result 17.9-36.6). Timeline: `rest/SPEC.md`.
- Voice: cloned from the client's v5 narration (Higgsfield seed_audio, audio reference, one job, 2.2 credits;
  0.12 credits left). Lines in `voice6/` (`*_t.wav` tightened, `timing.json` word times are syllable estimates).
  Not verified by ear (no speech-to-text here): the end line "Anleitung im angepinnten Kommentar" seems
  swallowed by the model (0.73 s), so the video says only "Link im Profil." and shows the Anleitung as text.
- Sound: `make_v6_audio.py` (narration + classroom_sound.py + synthesised effects from `rest/cues_*.json` + soft synth bed).
- Pinned comment: `ANGEPINNTER_KOMMENTAR.txt`.

## Open
- Client listens: voice clone quality, every new line said right (hook, "Das geht auch anders...", "Und? A oder B?",
  "B war die KI.", end line).
