# Graph Report - handwriting-homework-skill  (2026-12-17)

## Corpus Check
- Corpus is ~29,021 words - fits in a single context window. You may not need a graph.

## Summary
- 274 nodes · 622 edges · 13 communities (12 shown, 1 thin omitted)
- Extraction: 98% EXTRACTED · 2% INFERRED · 0% AMBIGUOUS · INFERRED: 13 edges (avg confidence: 0.87)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- sample.py
- common.py
- Pipeline
- numpy
- Handwriting Homework Claude sk
- How it works (7-step pipeline)
- render()
- Deriver
- Fallback
- match_weight()
- render_intro.js
- Agent skills configuration

## God Nodes (most connected - your core abstractions)
1. `Pipeline` - 23 edges
2. `render()` - 22 edges
3. `run()` - 17 edges
4. `main()` - 16 edges
5. `fail()` - 13 edges
6. `need()` - 11 edges
7. `Deriver` - 11 edges
8. `make_sample()` - 11 edges
9. `crop_alpha()` - 10 edges
10. `_norm()` - 10 edges

## Surprising Connections (you probably didn't know these)
- `Pipeline` --uses--> `Picker`  [INFERRED]
  tests/test_pipeline.py → scripts/hwlib/layout.py
- `handwriting-homework skill definition` --semantically_similar_to--> `Handwriting Homework Claude skill`  [INFERRED] [semantically similar]
  SKILL.md → README.md
- `Brand commitments` --conceptually_related_to--> `Chalk sentence 'Das muss jetzt aber nicht mehr so sein.'`  [INFERRED]
  PRODUCT.md → tiktok/v2-source/intro.html
- `First TikTok video (39 s, MP4 only)` --shares_data_with--> `TikTok v2 build pipeline`  [EXTRACTED]
  PRODUCT.md → tiktok/v2-source/BUILD.md
- `Step 5: Render` --semantically_similar_to--> `How it works (7-step pipeline)`  [INFERRED] [semantically similar]
  SKILL.md → README.md

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **Agent skill config docs** — claude_md_agent_skills, docs_agents_domain_domain_docs, docs_agents_issue_tracker_github_issues, docs_agents_triage_labels_labels [EXTRACTED 1.00]
- **Skill workflow steps 1-7** — skill_step1_handwriting_task, skill_step2_style_content, skill_step3_write_text, skill_step4_cut_letters, skill_step5_render, skill_step6_check, skill_step7_deliver [EXTRACTED 1.00]
- **TikTok v2 build scripts** — tiktok_v2_source_chalkboard, tiktok_v2_source_build_key_render_main, tiktok_v2_source_fix_pass, tiktok_v2_source_build_render_intro_js, tiktok_v2_source_make_intro_audio [EXTRACTED 1.00]

## Communities (13 total, 1 thin omitted)

### Community 0 - "sample.py"
Cohesion: 0.11
Nodes (23): main(), opt(), fail(), load_gray(), need(), _norm(), guess_lang(), find_dot_grid() (+15 more)

### Community 1 - "common.py"
Cohesion: 0.13
Nodes (9): pdf_to_png(), load_template(), even_lighting(), fix_photo(), light_mask(), line_rows(), skew_angle(), unbend() (+1 more)

### Community 2 - "Pipeline"
Cohesion: 0.12
Nodes (5): Picker, make_sample(), matching_labels(), Pipeline, run()

### Community 3 - "numpy"
Cohesion: 0.14
Nodes (16): _perspective(), fbm(), composite(), composite_soft(), fg_alpha(), luma(), nc_blur(), active_rms() (+8 more)

### Community 4 - "Handwriting Homework Claude sk"
Cohesion: 0.09
Nodes (20): Evidence images (real-example.png, demo.png), First TikTok video (39 s, MP4 only), Higgsfield stills and voice (free plan), Success goals (installs, stars, followers), Owner's personal TikTok account, Target users: students, Video format 1080x1920 30fps ffmpeg, German section (+12 more)

### Community 5 - "How it works (7-step pipeline)"
Cohesion: 0.09
Nodes (22): Cursive writing only partly supported, Four bundled fallback fonts (OFL), How it works (7-step pipeline), scripts/hw.py CLI, scripts/hwlib (photo, sample, letters, layout, common), Tests on synthetic handwriting pages, Wish line, cleanup.json (+14 more)

### Community 6 - "render()"
Cohesion: 0.26
Nodes (13): Hyphenator, parse_ink(), render(), accent_over(), best_prefix(), dots_over(), draw(), draw_underline() (+5 more)

### Community 7 - "Deriver"
Cohesion: 0.30
Nodes (4): compose(), crop_alpha(), resize_alpha(), Deriver

### Community 8 - "Fallback"
Cohesion: 0.24
Nodes (5): shear_alpha(), slant_of(), vary_glyph(), Fallback, writer_slant()

### Community 9 - "match_weight()"
Cohesion: 0.18
Nodes (9): components(), match_weight(), rescale(), scale_keep_stroke(), stroke_width(), thin_to(), units_for(), make_neat() (+1 more)

### Community 10 - "render_intro.js"
Cohesion: 0.17
Nodes (6): { chromium }, fs, http, path, server, { spawn }

### Community 11 - "Agent skills configuration"
Cohesion: 0.25
Nodes (9): Agent skills configuration, Graphify rule for codebase questions, docs/adr/ decision records, Domain docs consumption rules, GLOSSARY.md, Cloud sessions use gh api REST only, GitHub issue tracker conventions, Wayfinding operations (map, child tickets, blocking) (+1 more)

## Knowledge Gaps
- **25 isolated node(s):** `Install (ZIP upload / Claude Code)`, `Tests on synthetic handwriting pages`, `scripts/hwlib (photo, sample, letters, layout, common)`, `Four bundled fallback fonts (OFL)`, `Cursive writing only partly supported` (+20 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 101 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **1 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `TikTok v2 build pipeline` connect `Handwriting Homework Claude sk` to `numpy`?**
  _High betweenness centrality (0.230) - this node is a cross-community bridge._
- **What connects `Install (ZIP upload / Claude Code)`, `Tests on synthetic handwriting pages`, `scripts/hwlib (photo, sample, letters, layout, common)` to the rest of the system?**
  _25 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `sample.py` be split into smaller, more focused modules?**
  _Cohesion score 0.1073170731707317 - nodes in this community are weakly interconnected._
- **Should `common.py` be split into smaller, more focused modules?**
  _Cohesion score 0.1349206349206349 - nodes in this community are weakly interconnected._
- **Should `Pipeline` be split into smaller, more focused modules?**
  _Cohesion score 0.12063492063492064 - nodes in this community are weakly interconnected._
- **Should `numpy` be split into smaller, more focused modules?**
  _Cohesion score 0.13636363636363635 - nodes in this community are weakly interconnected._
- **Should `Handwriting Homework Claude sk` be split into smaller, more focused modules?**
  _Cohesion score 0.09 - nodes in this community are weakly interconnected._