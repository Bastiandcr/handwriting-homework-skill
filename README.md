# Handwriting Homework: a Claude skill

**Your text, in your own handwriting, on your own paper.** · **[Deutsch weiter unten](#deutsch).**

![A real handwritten page, and a new text set by the skill in the same handwriting](docs/real-example.png)

**Quick start:** green **Code** button → **Download ZIP** → in the Claude app: Settings → Capabilities → Skills → upload the whole ZIP. Then send Claude a page you wrote by hand and your assignment. If you like it, a ⭐ on GitHub helps others find it.

A [Claude skill](https://docs.claude.com/en/docs/agents-and-tools/agent-skills/overview) that helps with a written school assignment (essays, comments, summaries, written answers) in any subject and any language. It delivers the result as a page in **your own handwriting** on **your own paper template**, e.g. a Goodnotes page.

**What it does not do:** math formulas, calculations, drawings, tables, crossings-out. It writes running text and bullet lists.

## How it works
![Demo: a crooked phone photo of a page, and the new page set from its letters](docs/demo.png)

1. **Your handwriting first.** Claude asks for something you already wrote by hand, e.g. an old essay or notes, on the lined, squared or dotted template you use (PNG, JPG or PDF). More text gives a more natural result.
2. **Measure the paper.** Phone photos are corrected first (uneven light, rotation, bent paper, a camera held at an angle). Page size, line spacing, line colour, margins, squared paper, writing on every second line and ink colour are measured from your page.
3. **Cut out your letters.** All letters of your sample are sorted into groups of the same shape, so Claude names a whole group at once ("these 20 are all e") and only reads single lines for the rest. Labels whose shape does not fit (an `a` reaching below the line, a `b` as small as an `o`) are flagged automatically. Several variants are kept per letter. A sample that is about two letters wide (two joined letters labelled as one) is flagged too.
4. **Question round.** Claude asks for:
   - subject, task type, grade level and length
   - vocabulary level, tone and sentence style
   - quotes or no quotes
   - your opinion and arguments, if the task needs them
5. **Write.** Claude writes the text, shows it in the chat and changes it until you are happy.
6. **Render.** The text is set with your real letters:
   - straight lines and one baseline, with a natural hint of size and lean variation (`--vary`)
   - never the same letter sample twice in a row
   - tight letter spacing and natural word gaps
   - hyphenation of long words only where a student would (German, English, French, Spanish, Italian …), nothing runs past the edge
   - your measured ink colour, or a colour you choose (`--ink blue`)
   - your ink colour and your paper, or your blank template page as the real background (`--template`)
   - optional underlined heading (`--heading underline`)
   - PNG + PDF output at the real page size (A4, Letter, or the size of your PDF), more pages if needed
7. **Check.** Claude compares the page with a quality checklist from an approved reference page.

Characters that are missing from your document are rebuilt from your own strokes: dots from your i-dots, `! 1 I l` from your l, brackets and dashes with your pen width, umlaut dots from your i-dots, accents (é è ê à ñ ç å š) with your pen width. Only what is still missing, e.g. `?`, `ß` or a capital you never wrote, comes from a fallback font: of four bundled handwriting fonts (Patrick Hand, Indie Flower, Kalam, Shadows Into Light; all OFL, see `assets/OFL-*.txt`) the one closest to your letters is chosen, leaned like your writing and sized to match it.

**Wish line:** if letters still had to come from the font, Claude suggests a few short words that contain exactly those letters (e.g. "Wolke Dach Esel Maus Quiz"). You write them by hand and send a photo; Claude labels them automatically (the words are known) and adds them to your letters. A second sample page can be added the same way.

**Joined-up (cursive) writing** works only partly: whole word pieces from your sample are reused, but there are no connecting strokes between letters. A page in separate letters gives the best result.

## Install
- **Claude.ai / Claude app:** download this repository as a ZIP (green **Code** button → **Download ZIP**) and upload **the whole ZIP** under Settings → Capabilities → Skills. Uploading only `SKILL.md` does not work: the skill needs `scripts/hw.py` and the font in `assets/`.
- **Claude Code:** copy the folder to `~/.claude/skills/handwriting-homework/`.

Requirements for the scripts: Python 3, `numpy`, `pillow`, `scipy` and (for hyphenation) `pyphen`: `pip install numpy pillow scipy pyphen`. PDF samples need `pdftoppm` (poppler) or PyMuPDF.

## Tests
`python3 -m pytest tests` runs the whole pipeline on synthetic handwriting pages: a clean scan, untidy letters, a rotated, bent and unevenly lit photo, a tilted JPG photo, squared paper with every second line, dotted paper, the wish line from suggestion to merge, two joined letters labelled as one, a PDF in Letter size with a template, labelling by groups, deliberately wrong labels, an overlong word, the personal profile ZIP, and error messages. The test pages are generated from a handwriting font, not real handwriting.

Code: `scripts/hw.py` is the command line; the work is in `scripts/hwlib/` (`photo`, `sample`, `letters`, `layout`, `common`).

## Privacy
Your handwriting sample and the letters cut from it stay in your session. `.gitignore` blocks images, PDFs and letter files, so they are never committed by accident.

## Fair use
Use this for your own work, and check whether your school allows AI help with homework. Handing in AI-written text as your own work is cheating at most schools. Letters in your handwriting do not make a text your own work. Read it, understand it, and make it yours. The skill says this once at the start of every run.

---

## Deutsch

**Kurzstart:** grüner Button **Code** → **Download ZIP** → in der Claude-App: Einstellungen → Fähigkeiten → Skills → die ganze ZIP hochladen. Dann Claude eine handgeschriebene Seite und die Aufgabe schicken. Gefällt dir der Skill, hilft ein ⭐ auf GitHub anderen, ihn zu finden.

Ein Claude-Skill, der bei Schreibaufgaben (Aufsatz, Kommentar, Zusammenfassung, schriftliche Antworten) in **jedem Fach und jeder Sprache** hilft. Das Ergebnis kommt als Seite in **deiner eigenen Handschrift** auf **deiner eigenen Vorlage**, z. B. einer Goodnotes-Seite. **Nicht möglich:** Formeln, Rechenwege, Zeichnungen, Tabellen.

**Ablauf:**
1. Zuerst fragt Claude nach etwas, das du schon von Hand geschrieben hast, z. B. einem alten Aufsatz oder Notizen, auf deiner üblichen Linierung, Karierung oder deinem Punktraster (PNG, JPG oder PDF).
2. Dann vermisst Claude dein Papier. Handyfotos werden vorher korrigiert: Licht, Schräglage, gewölbtes Papier, schräg gehaltene Kamera.
3. Danach schneidet Claude deine echten Buchstaben aus. Gleich aussehende Buchstaben werden in Gruppen sortiert, damit Claude eine ganze Gruppe auf einmal benennt. Labels, die nicht zur Form passen, werden automatisch markiert.
4. In einer Fragerunde geht es um:
   - Fach, Klassenstufe und Länge
   - Wortschatz-Niveau, Sprechstil und Satzbau
   - Zitate
   - deine Meinung, falls die Aufgabe eine verlangt
5. Claude schreibt den Text und passt ihn an, bis er dir gefällt.
6. Der Text wird mit deinen Buchstaben gesetzt:
   - gerade Zeilen mit leichter, natürlicher Variation in Größe und Neigung
   - nie zweimal hintereinander dieselbe Buchstabenvariante
   - enge Buchstaben, natürliche Wortabstände, Silbentrennung nur bei langen Wörtern
   - deine gemessene Tintenfarbe oder eine selbst gewählte (`--ink blue`)
   - deine Tintenfarbe und deine Linierung, oder deine leere Vorlage als echter Hintergrund
   - PDF in der echten Seitengröße (A4, Letter oder wie dein PDF)
7. Am Ende prüft Claude die Seite anhand einer Checkliste.

Fehlende Satzzeichen und Zeichen baut Claude aus deinen eigenen Strichen nach: Punkte aus deinen i-Punkten, `!` und `1` aus deinem l, Klammern, Striche und Akzente (é, è, ñ, ç …) in deiner Stiftbreite. Nur was dann noch fehlt, z. B. `?` oder `ß`, kommt aus der ähnlichsten von vier Handschrift-Schriften, geneigt wie deine Schrift.

**Wunschzeile:** Fehlen Buchstaben, schlägt Claude ein paar kurze Wörter vor, die genau diese Buchstaben enthalten (z. B. „Wolke Dach Esel Maus Quiz“). Du schreibst sie von Hand und schickst ein Foto. Claude labelt sie automatisch und übernimmt sie in deine Buchstaben. Eine zweite Probeseite geht genauso.

**Installieren:** Repository als ZIP herunterladen (grüner Button **Code** → **Download ZIP**) und **die ganze ZIP-Datei** in Claude unter Einstellungen → Fähigkeiten → Skills hochladen. Nur die `SKILL.md` hochzuladen reicht nicht: Der Skill braucht auch `scripts/hw.py` und die Schrift in `assets/`.

**Schreibschrift:** Am besten funktioniert eine Schrift mit getrennten Buchstaben. Bei verbundener Schreibschrift setzt Claude ganze Wortstücke aus deiner Schrift zusammen. Fehlen dann noch viele Buchstaben, bittet Claude um eine zweite Seite in Druckschrift.

**Datenschutz:** Deine Handschrift bleibt in deiner Sitzung und wird nicht ins Repository übernommen.

**Fairness:** Prüfe, ob deine Schule KI-Hilfe erlaubt. KI-Text als eigene Arbeit abzugeben gilt an den meisten Schulen als Täuschung. Lies und verstehe, was du abgibst. Der Skill weist zu Beginn jedes Laufs einmal darauf hin.
