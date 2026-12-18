# v6 build status (for resuming work)

Plan: GitHub issue #5. Branch `claude/wizardly-ramanujan-drj0qu`. The client said (2026-12-18 01:25 CET): keep going
alone after the usage limit resets at 04:30, all permissions, follow the plan, a finished video in the morning.
That replaces "show the classroom first": build everything, then show the result.

## Done
- Classroom scene (13.0 s): `classroom/` (STYLE.md, classroom.html harness, cast.js, shots/*.js, classroom_sound.py).
  Reviewed by impeccable-motion-reviewer + impeccable-finish-reviewer, fixes applied, re-render running
  (`classroom/stills/classroom_preview.mp4`, frames list `classroom/stills/t_class.json` = i/30 for i<390).
- Sounds: all synthesised (Epidemic Sound effects of v5 are not reused, licence).

## Facts
- Higgsfield: 2.32 credits (free plan), no cloned voice in list_voices. No voice sample was attached.
  New voice lines cannot be generated with the client's voice. Fallback: splice words from existing recordings
  (`v1-material/voice/line_*.wav` + `.words.json`, `ton/v4_ton.m4a`); otherwise on-screen text, and tell the client.
- Assets from `../v2-source/assets.zip` unpacked here (board.png, heft_crop.png, smear.png, chalkmask.png).
- render: `node render.js <page> video <out.mp4> <times.json>` (window.render(t)); ~1 s per frame.

## Next (issue #5 scene plan)
1. Hook 0-4.5 s (quiz A/B, badge must not cover text, one caption, movement) -> main.html via make_main.py.
2. Classroom 4.5-17.5 (done).
3. Sponge + chalk 17.5-20.5: "Das geht auch anders: Ich hab Claude meine echte Schrift beigebracht."
4. Schritt 1-3 bigger cards (+30-40 %), consistent (Deutsch, Klasse 10, 1 Seite), KEIN FONT stamp, result moment.
5. A/B again + reveal, GitHub end card ("Skill kostenlos auf GitHub", "Link im Profil"), loop back to frame 1.
6. Audio mix -14 LUFS, TP < -1.5; check script (1080x1920, 30 fps, 44-46 s, stereo, last frame = first frame).
7. Pinned comment text file with the 3 install steps from README.
