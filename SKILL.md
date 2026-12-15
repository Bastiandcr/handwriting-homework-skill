---
name: handwriting-homework
description: Solves a written school assignment (essay, comment, summary, written answers; any subject and language, but text only - no math formulas, drawings or tables), then delivers it as a page in the student's OWN handwriting on their own paper template (e.g. a Goodnotes page). Use when a student uploads a worksheet or assignment and wants the answer written "in my handwriting", or asks to turn a text into their handwriting. Always starts by asking for a document the student already wrote by hand (an old essay or notes), then runs a short clickable question round (task, level, style, opinion) before writing anything.
---

# Handwriting Homework

Speak the user's language. Write the answer in the language the assignment requires.

**Setup.** `SKILL_DIR` = the folder of this file. Tools: `python3 -I "$SKILL_DIR"/scripts/hw.py <command>` (needs numpy, pillow, scipy, and pyphen for hyphenation: `pip install numpy pillow scipy pyphen`). Work in `hw_work/` and run every command there.
If `scripts/hw.py` or `assets/ShadowsIntoLight.ttf` is missing, the skill is installed incompletely. Try once to download and unpack `https://github.com/Bastiandcr/handwriting-homework-skill/archive/refs/heads/main.zip` and use that folder as `SKILL_DIR`. If that fails, tell the user: "The skill is installed incompletely: scripts/hw.py is missing. Download the repository as a ZIP and upload the whole ZIP under Settings → Capabilities → Skills, not just SKILL.md." Never write your own replacement pipeline.

**Save the user's usage limit.** Every image you read stays in the chat and is paid for again on every later turn:
- Read only the images named below (`grid.png`, `sheet.png`, `preview.png`). Never read full-size pages, `hw.py` or this file again.
- Every tool call re-reads the whole chat: chain commands in one call (`analyze && segment && grid …`, `extract … && sheet …`, `render … && preview …`) and write files with the same call.
- Ask all questions in at most two clickable rounds. Keep messages short.

**Questions.** Always ask with the clickable question tool of your app (AskUserQuestion in Claude Code, `ask_user_input` or a similar multiple-choice tool in the Claude app), at most 4 questions per call, options short. Only if no such tool exists: number the questions and letter the options so the user can reply like "1b 2a 3c".

**Ideal** (the approved reference page; Step 6 checks against it): the user's own paper (size, line spacing and colour, no added margins) · their measured ink colour · real cut-out letters, several variants each, never the same sample twice in a row, font only for characters missing from the sample · straight lines on one baseline (only a natural hint of size/lean variation) · tight letters, short but clear word gaps · long words hyphenated, nothing past the right edge · heading on line 1, one empty line, paragraphs without indent, one empty line between paragraphs · more pages if needed.

**Saved handwriting.** If `$SKILL_DIR/profile/glyphs.pkl` exists, this is the user's personal copy with their letters already cut out: `mkdir -p hw_work && cp "$SKILL_DIR"/profile/* hw_work/`, do not ask for a handwriting page, and skip Step 4 (go from Step 3 straight to Step 5). Only if they send a new page, run Step 4 as usual.

## Step 1: Handwriting and task (one turn)
Read the whole assignment if it is there (all pages, materials, word count, criteria). Then, in one turn:
1. **Ask in text** for a page they **already wrote by hand** (old essay, homework, notes):
   - as much running text as possible, a full page or more;
   - on the same lined (or squared) template they want the result on, with their usual pen (a Goodnotes PDF/PNG export is best; a phone photo works too: lighting, rotation and bent paper are corrected, but it must be sharp);
   - optional: a blank page of that template (same export size), used as the real paper background;
   - no special sheet to copy. It stays in this chat and is never published. Files do not stay between chats: in a new chat they send it again.
   - Ask for the assignment too if it is missing.
   - One short sentence, once: check that the school allows AI help, and read and understand the text before handing it in.
   - If the task needs formulas, calculations, drawings or tables, say honestly that this skill only writes running text and bullet lists.
2. **Clickable round A** in the same turn:
   - **Topic / exact task first, never chosen by you.** With a worksheet: quote the task you found and let them confirm it or pick the sub-task. Without one: ask for the topic in their own words ("Other"). Give example topics only if they ask for ideas.
   - type of task (comment, essay, summary, bullet points, answers…), grade/level, length (what the task asks, or e.g. 150/250/400 words). Language only if unclear.

## Step 2: Style and content (one clickable round B)
Up to 4 questions, only those that matter for this task:
- vocabulary and tone in one question (e.g. "simple & factual", "normal school level", "advanced/academic", "personal I-form");
- for opinion tasks: their position (task-specific options + "suggest one"), the arguments that matter most (multi-select), examples (source text, modern life, own experience, none);
- quotes/line references or teacher requirements, if the task suggests them.
Never add your own opinion; use only the position the user chose.

## Step 3: Write and save the text
Follow the answers exactly; write like a good student of that grade, with a structure that fits the task (an argumentative comment: position, argument with evidence, other side, limitation, examples, conclusion). Save `text.txt` (UTF-8):
- first block `# Heading`; blocks separated by one empty line, one block = one paragraph;
- bullet lists: lines starting with `- ` in one block (no empty lines between them), e.g. `Biografie:` then `- 1813: geboren in Goddelau`.
Do not wait for approval here: show the text with its word count in the final message, and change it afterwards if asked.

## Step 4: Cut out only the letters the text needs
```bash
python3 -I "$SKILL_DIR"/scripts/hw.py analyze /path/to/sample.jpg   # also .pdf; page.json; fixes photos -> *_fixed.png; no ruled lines -> ask for a lined page
python3 -I "$SKILL_DIR"/scripts/hw.py segment                       # lists text lines, richest first
python3 -I "$SKILL_DIR"/scripts/hw.py grid 10,7,9                   # grid.png: these 3 lines as written, groups boxed and numbered
```
Read `grid.png` (a line continues in the strip marked `+`; even numbers above, odd below). Read each line as a whole, then add it to `labels.json`:
```json
[{"line": 7, "tokens": "O r w e l l use s ne g a t i v e ? ? ? s"},
 {"line": 3, "map": {"33": "1", "34": "9"}, "scale": 0.9}]
```
- `tokens`: exactly one token per box. A token may be several joined letters (`th`, `use`, a whole cursive word like `North`). `?` for anything unclear (half letters, lone dots, crossed-out text). Wrong labels are worse than missing ones.
- `map`: label only some boxes. `scale`: a line written clearly larger or smaller (e.g. a title).
```bash
python3 -I "$SKILL_DIR"/scripts/hw.py extract labels.json --text text.txt   # says which letters still lack samples
```
`extract` prints `CHECK` lines for samples whose size or position does not fit their label (an `a` reaching below the line, a `b` as small as an `o`): look at that box in `grid.png` again and fix the token or set `?`.
Repeat `grid` with the next 3 lines from the `segment` list until `extract` says to stop, or no line is left that has the missing letters. Missing capitals, digits, accents (é è ê ñ ç …) and umlauts are fine: they are derived or come from the font. A missing ß comes from the font; say so in Step 7.
**Joined-up writing:** if many lowercase letters are still missing after the richest lines, tell the user honestly and ask for a page written in separate letters. Never pass off a page that would mostly be font.
```bash
python3 -I "$SKILL_DIR"/scripts/hw.py sheet --text text.txt   # sheet.png: up to 8 samples per letter the text uses
```
Read `sheet.png` once. Put wrong samples into `cleanup.json` (`sheet --key e` shows all samples of one letter if needed):
`{"drop": {"b": [0, 2]}, "rename": {"Wi": "W"}, "remove_keys": ["nd"], "use_font": ["Z"]}`
Typical: b like 6, n with a stray dot, t like k, 4 like k, a "(" with a letter in it, oversized title digits. `use_font`: take a character from the font on purpose, e.g. Z when the writer's only z looks like a 2.

The tool already lines up baselines, hangs g j p q y, detects a descending f, keeps dotted i/j, derives `. : , ; ' " ! 1 I l 0 - – ( )` and umlaut dots from the writer's own strokes, uses c o s u v w x z for missing capitals, uses joined groups when single letters are missing, builds accents (é è ê à ñ ç å š) and a dotless i from their pen strokes, and never puts the same sample twice in a row. Only what is left comes from the font: of four bundled handwriting fonts it takes the one most like their letters, leaned like their writing and sized to their capitals.

## Step 5: Render
```bash
python3 -I "$SKILL_DIR"/scripts/hw.py render text.txt /home/user/<name>_handwritten --cleanup cleanup.json
```
Writes `<name>_handwritten.png` (`_p1`, `_p2` … for more pages) and one PDF at the real page size (from the PDF sample, else A4/Letter by aspect ratio; `--page-width-mm N` to override). Options:
- `--template blank.png|pdf`: the user's blank template page as paper instead of drawn lines (warns if its lines do not match);
- `--heading underline` (default `plain`); `--lang de|en|fr|es|it|off` for hyphenation (default: detected from the text);
- `--seed N` (other variants), `--letter-gap a,b` and `--word-gap a,b` (pixels), `--neat 0.6` (more even size and weight, for "nicer/neater"), `--vary 0..1` (natural size/lean variation, default 0.5; 0 = perfectly even), `--font PatrickHand|IndieFlower|Kalam|ShadowsIntoLight` (fallback font, default: closest match).

## Step 6: Check cheaply
```bash
python3 -I "$SKILL_DIR"/scripts/hw.py preview /home/user/<name>_handwritten.png   # preview.png, 1000 px wide
```
Read `preview.png` once (first page; others only if something looked wrong). Look for jumping letters, wrong samples, doubled quotes, font characters that stand out, odd hyphenation, and differences from the ideal. Fix via `cleanup.json`, render, and check once more at most.
When the user asks for changes, change only that: "closer letters" → `--letter-gap`, "shorter word gaps" → `--word-gap`, "straighter" → drop samples that sit wrong and `--vary 0.2`, "nicer" → `--neat 0.6`, "more natural" → `--vary 0.8`, "no hyphens" → `--lang off`.

## Step 7: Deliver
Send the PDF and PNG(s), show the text with its word count, and say:
- how to import it (Goodnotes: import the PDF, or insert the PNG as an image); you cannot put files into their app;
- which characters were derived from their strokes and which came from the font (and which font), and that another handwritten page with those characters would replace them;
- that the page is assembled from their letters, so it is not a substitute for understanding the text.
Never publish, upload or commit the user's sample, `glyphs.pkl` or results unless they explicitly ask.

**Keep the handwriting for all chats** (only when the user asks): memory cannot hold images. Run `hw.py profile /home/user/handwriting-homework-personal.zip` in `hw_work/` and send the ZIP: they upload it in the Claude app (Settings → Capabilities → Skills) instead of the normal skill, and every chat then has their letters. It contains their handwriting: tell them to keep it private.

The reference user rejected: handwriting fonts instead of real letters, blue ink when they write black, self-drawn paper with a red margin, slanted or wavy lines, big gaps between letters and words.
