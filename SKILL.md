---
name: handwriting-homework
description: Solves a written school assignment in any subject and language, then delivers it as a page in the student's OWN handwriting on their own paper template (e.g. a Goodnotes page). Use when a student uploads a worksheet or assignment and wants the answer written "in my handwriting", or asks to turn a text into their handwriting. Always starts by asking for a document the student already wrote by hand (an old essay or notes), then runs a question round (subject, level, vocabulary, tone, opinion) before writing anything.
---

# Handwriting Homework

Speak to the user in **their** language. Write the assignment text in the language the assignment requires.

All tooling is in `scripts/hw.py` (needs `numpy`, `pillow`, `scipy`; install with `pip install numpy pillow scipy` if missing).
`SKILL_DIR` below means the folder that contains this SKILL.md (set it first, e.g. `SKILL_DIR=/path/to/handwriting-homework`).
Work in a separate folder, e.g. `hw_work/`, and run every command from inside it.

**Before Step 1, check the installation.** `$SKILL_DIR/scripts/hw.py` and `$SKILL_DIR/assets/ShadowsIntoLight.ttf` must exist.
If they are missing, the skill was installed incompletely (often only SKILL.md was uploaded):
1. Try once to fetch the full skill: download `https://github.com/Bastiandcr/handwriting-homework-skill/archive/refs/heads/main.zip`, unpack it into a new folder and use that folder as `SKILL_DIR`.
2. If that is not possible, stop and tell the user in their language: "The skill is installed incompletely: the tool scripts/hw.py is missing. Please download handwriting-homework.zip from the repository's Releases page (or the repository as a ZIP) and upload the whole ZIP in Claude under Settings → Capabilities → Skills, not just SKILL.md."
3. Do not write your own replacement pipeline. It cannot reach the quality this skill is built for.

The approved reference result ("ideal") that defined every default below had these properties. Step 9 checks against them:

| Property | Ideal |
|---|---|
| Paper | the student's own template, same size, line spacing, line colour, no added margins |
| Ink | the student's ink colour, measured from the sample (black in the reference) |
| Letters | real cut-out letters from the student's sample, several variants per letter, no computer font except for characters missing from the sample |
| Lines | perfectly straight, no slope, letters sit on one baseline (±0.4 px jitter) |
| Letter spacing | tight, letters almost touching (tighter than the raw sample) |
| Word spacing | clear but short (about 0.6–0.8 × the sample's word gap) |
| Layout | heading on the first line, one empty line, paragraphs without indent, one empty line between paragraphs |
| Length | fits the page, or continues on a second page |

---

## Step 1: Ask for a document in the user's handwriting (always first)
Before anything else, ask the user for an image or PDF of something they have **already written by hand**, e.g. an old essay, a homework page or class notes:
- It should contain as much running text as possible. One full page or more is ideal: more text gives more variants per letter and a more natural result.
- It should be on the **same lined template** they want the result on, written with their usual pen and colour. A page exported from their notes app (e.g. Goodnotes) is best. A phone scan of paper works if it is flat, sharp, evenly lit and shows the whole page.
- Several pages are fine. Analyse the first and cut letters from all of them if they use the same template.
- Do not hand them a special sheet to copy. Work with what they already wrote.
- Tell them the document stays in this session/folder and is never uploaded or published.
- Files do not stay between chats. To use the skill again in a new chat, the user sends the same handwriting document again. You cannot store letter images in memory.

**Joined-up (cursive) handwriting.** The tool finds letters by the small gaps between them. If most words are written in one stroke, there are few single letters:
- Label whole joined groups as one token, e.g. `North` or `div ide`. The renderer uses these groups for any word that contains them, preferring longer groups, and fills the rest with single letters.
- If after Step 3 the sample still lacks many lowercase letters, say so honestly and ask for a second page the user wrote in separate letters (print), e.g. other notes. Never pass the result off as their writing if most of it would come from the fallback font.

Then ask for the assignment itself (worksheet, PDF, photo or text) if it is not already there. If the user has no worksheet, do not invent a task: ask for the topic in Step 4.

## Step 2: Measure the paper
```bash
mkdir -p hw_work && cd hw_work
python3 -I "$SKILL_DIR"/scripts/hw.py analyze /path/to/sample.jpg      # writes page.json
```
Check the printout: number of ruled lines, spacing, line colour, ink colour, margin lines.
- If no ruled lines are found, ask for a sample on lined paper. The renderer needs the lines as its baselines.
- If the sample has a header area or a table, that is fine. Only text between the ruled lines is used.

## Step 3: Cut out the letters
```bash
python3 -I "$SKILL_DIR"/scripts/hw.py segment     # clusters.pkl + grid_XX.png per text line
```
Open every `grid_XX.png` with the Read tool. Each box is one connected letter group, numbered from 0. For each line you want to use, write what each box contains into `labels.json`:
```json
[
  {"line": 7, "tokens": "O r w e l l use s ne g a t i v e ? ? ? s"},
  {"line": 3, "map": {"33": "1", "34": "9"}, "scale": 0.9}
]
```
- `tokens` lists exactly one token per box, separated by spaces. A token can be one character or several (`th`, `use`) when letters are joined.
- Use `?` for anything unclear: half letters, i-dots on their own, quote fragments, crossed-out text. Wrong labels are worse than missing ones.
- Use `map` to label only some boxes of a line, e.g. lines with drawings or tables.
- Use `scale` for a line written noticeably larger or smaller than the rest, e.g. a title.
- The "line" number is the number in the grid filename.
- Read the line as a whole first, so you know the words, then assign each box. Do not guess letters from context alone: if a box is ambiguous, use `?`.

```bash
python3 -I "$SKILL_DIR"/scripts/hw.py extract labels.json   # glyphs.pkl, prints missing characters
python3 -I "$SKILL_DIR"/scripts/hw.py sheet                 # sheet.png: every sample with its index
```
Open `sheet.png` and check every row. Wrong samples go into `cleanup.json`:
```json
{"drop": {"b": [0, 2], "t": [11]}, "rename": {"Wi": "W"}, "remove_keys": ["nd"]}
```
- `drop`: indexes as shown on the sheet.
- `rename`: a group that really is a single letter.
- `remove_keys`: groups that look wrong.
- `use_font`: characters to take from the fallback font on purpose, e.g. `["Z"]` when the writer's only `z` looks like a `2` and an enlarged copy would read as a digit.

Typical problems:
- a "b" that looks like a "6"
- an "n" with a stray dot
- a "t" that looks like a "k"
- digits picked up from an oversized title

Characters the document does not contain are handled in this order:
1. **The writer's own letters** of another case, scaled with pen width kept. Only for shapes that look the same in both cases: c o s u v w x z.
2. **Derived from the writer's own strokes:**
   - `.` and `:` from their i-dots or full stops
   - `,` from their apostrophe, or a dot with a pen-width tail
   - `'` and `"` from their comma or the top of their l
   - `!` from the stem of their l/I plus a dot
   - `1`, `I` and `l` from their stems
   - `0` from their O
   - `-` and `–` as a pen-width stroke
   - `( )` as pen-width arcs
   - `;` from a dot and a comma
   - umlaut dots from their i-dots
3. **Fallback font** (Shadows Into Light), sized to the writer's capital height. Only for whatever is still missing, e.g. `? J K P`. The render printout lists characters for steps 2 and 3. Tell the user which ones came from the font.

Without being told, the renderer already does this:
- lines up all samples on one baseline
- hangs g, j, p, q and y from the x-height
- detects whether this writer's "f" has a descender
- keeps only dotted "i"/"j" samples
- uses only the larger quote marks
- drops joined groups that contain descenders

## Step 4: Question round about the assignment
Read the whole assignment first: all pages, source texts, word count, vocabulary lists, marking criteria.
Then ask, using the question tool (AskUserQuestion, at most 4 questions per call), before writing anything.

**Round 1: the task**
1. **Topic / exact question.** Always ask this first and never choose it yourself:
   - With a worksheet: quote the task you found and ask the user to confirm it, or to name the exact sub-task if there are several.
   - Without a worksheet: ask for the topic and the exact question or title in their own words. Offer "Other" so they can type it. Only give example topics if they explicitly ask for ideas.
2. Subject and type of task, e.g. comment, essay, analysis, summary, letter, lab report, answers to questions. Confirm what you detected.
3. Grade / level, e.g. "Year 9", "Grade 12 advanced course", "University".
4. Length: what the task says, or a choice such as "about 150 / 250 / 400 words".
5. Language of the answer, if not obvious.

If this is more than 4 questions, split it into two calls. Ask about the topic before anything else, because it decides the other answers.

**Round 2: style**
1. Vocabulary level: "simple and clear", "normal school level", "advanced", or "use the vocabulary list from the worksheet".
2. Tone / speaking style: "neutral and factual", "personal (I-form)", "persuasive", "formal/academic", "casual".
3. Sentences: "short and simple" or "mixed and varied".
4. Quotes and line references: "yes, with line numbers", "a few", "none".

**Round 3: content.** Only for tasks that need an opinion or a choice.
1. Their position, with options that fit the task plus "suggest one".
2. The arguments that matter most to them (multi-select, 3–4 options taken from the task).
3. Examples: from the source text, modern or everyday life, their own experience, or none.
4. Anything to avoid or include, e.g. a teacher's specific requirements.

Never insert your own opinion. Use only the position the user chose.

## Step 5: Write the text
- Follow the answers from Step 4 exactly: level, tone, length and position.
- Use a clear structure that fits the task type. For an argumentative comment, as in the reference:
  1. intro with the user's position
  2. argument with evidence
  3. comparison or other side
  4. limitation
  5. modern examples
  6. conclusion
- Write at the level of a good student in that grade, not like a textbook.
- Show the text in the chat with its word count. Shorten, lengthen or change it until the user is happy.

## Step 6: Save the text
Write `text.txt` (UTF-8):
- a first block starting with `# ` is the heading, e.g. `# Comment:`
- blocks are separated by one empty line; each block is one paragraph
- bullet lists: inside a block, every line that starts with `- ` becomes its own item with a dash and a hanging indent; the lines of a list block follow each other without empty lines, e.g.
  ```
  Biografie:
  - 1813: geboren in Goddelau
  - 1831: Studium der Anatomie
  ```

## Step 7: Render
```bash
python3 -I "$SKILL_DIR"/scripts/hw.py render text.txt /home/user/<name>_handwritten --cleanup cleanup.json
```
This writes `<name>_handwritten.png` (with `_p2`, `_p3` … if it needs more pages) and one `<name>_handwritten.pdf`.

Options:
- `--seed N`: a different random choice of letter variants.
- `--letter-gap a,b`: letter gap range in pixels. Negative values make letters overlap.
- `--word-gap a,b`: word gap range in pixels.
- `--neat F` (0–1, e.g. 0.6): neater writing with the same letters. It drops samples that are far too big or small and pulls every letter's height toward its usual size (x-height letters to the x-height, capitals to the capital height). Enlarged capitals are also thinned so they are not bolder than the rest. Use it when the user asks for "nicer" or "neater" writing.

The printout says which characters came from the fallback font (`assets/ShadowsIntoLight.ttf`, sized and thickened to match).

## Step 8: Check it yourself
1. Look at the whole page.
2. Look at 2–3 zoomed crops, e.g. with PIL `Image.open(p).crop((0, y0, W, y1)).save('crop.png')` and the Read tool.
3. Look for:
   - letters that jump up or down
   - wrong samples
   - doubled quote marks
   - fallback characters that stand out
   - words cut off at the right edge
4. Fix wrong samples in `cleanup.json` and render again.

## Step 9: Compare with the ideal
Go through the table at the top line by line and fix every point that does not match. When the user asks for changes, change only that, e.g. "closer letters" means `--letter-gap`, "shorter word gaps" means `--word-gap`, "straighter" means fixing samples that sit wrong, "nicer/neater" means `--neat 0.6`.

## Step 10: Deliver
1. Send the PDF and the PNG.
2. Tell the user how to import it into their app (e.g. Goodnotes: import PDF, or insert the PNG as an image on a page). You cannot put files into their app's folders.
3. Say clearly which characters were derived from their strokes and which come from the fallback font. Offer that they send another handwritten page that contains those characters.
4. Never publish, upload or commit the user's handwriting sample, `glyphs.pkl` or results anywhere unless the user explicitly asks you to.

## Lessons from the reference user
The reference user rejected these, so don't do them:
- handwriting fonts instead of real samples ("doesn't look handwritten")
- blue ink when they write in black: always use the measured ink colour
- self-drawn paper with a red margin: always reproduce their own template
- slanted or wavy lines, and big gaps between letters and words
