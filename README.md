# Handwriting Homework: a Claude skill

**Deutsch weiter unten.**

A [Claude skill](https://docs.claude.com/en/docs/agents-and-tools/agent-skills/overview) that helps with a written school assignment in any subject and any language. It delivers the result as a page in **your own handwriting** on **your own paper template**, e.g. a Goodnotes page.

## How it works
1. **Your handwriting first.** Claude asks for something you already wrote by hand, e.g. an old essay or notes, on the lined template you use. More text gives a more natural result.
2. **Measure the paper.** Page size, line spacing, line colour, margins and ink colour are measured from your page.
3. **Cut out your letters.** Every letter group is cut from your sample, labelled and checked. Several variants are kept per letter.
4. **Question round.** Claude asks for:
   - subject, task type, grade level and length
   - vocabulary level, tone and sentence style
   - quotes or no quotes
   - your opinion and arguments, if the task needs them
5. **Write.** Claude writes the text, shows it in the chat and changes it until you are happy.
6. **Render.** The text is set with your real letters:
   - straight lines and one baseline
   - tight letter spacing and natural word gaps
   - random letter variants
   - your ink colour and your paper
   - PNG + PDF output, more pages if needed
7. **Check.** Claude compares the page with a quality checklist from an approved reference page.

Characters that are missing from your document are rebuilt from your own strokes: dots from your i-dots, `! 1 I l` from your l, brackets and dashes with your pen width, umlaut dots from your i-dots. Only what is still missing, e.g. `?` or a capital you never wrote, comes from a fallback font (Shadows Into Light, OFL) sized to match your writing.

## Install
- **Claude.ai / Claude app:** download this repository as a ZIP (green **Code** button → **Download ZIP**) and upload **the whole ZIP** under Settings → Capabilities → Skills. Uploading only `SKILL.md` does not work: the skill needs `scripts/hw.py` and the font in `assets/`.
- **Claude Code:** copy the folder to `~/.claude/skills/handwriting-homework/`.

Requirements for the scripts: Python 3, `numpy`, `pillow` and `scipy` (`pip install numpy pillow scipy`).

## Privacy
Your handwriting sample and the letters cut from it stay in your session. `.gitignore` blocks images, PDFs and letter files, so they are never committed by accident.

## Fair use
Use this for your own work, and check whether your school allows AI help with homework. Letters in your handwriting do not make a text your own work. Read it, understand it, and make it yours.

---

## Deutsch

Ein Claude-Skill, der bei Schreibaufgaben in **jedem Fach und jeder Sprache** hilft. Das Ergebnis kommt als Seite in **deiner eigenen Handschrift** auf **deiner eigenen Vorlage**, z. B. einer Goodnotes-Seite.

**Ablauf:**
1. Zuerst fragt Claude nach etwas, das du schon von Hand geschrieben hast, z. B. einem alten Aufsatz oder Notizen, auf deiner üblichen Linierung.
2. Dann vermisst Claude dein Papier.
3. Danach schneidet Claude deine echten Buchstaben aus und prüft sie.
4. In einer Fragerunde geht es um:
   - Fach, Klassenstufe und Länge
   - Wortschatz-Niveau, Sprechstil und Satzbau
   - Zitate
   - deine Meinung, falls die Aufgabe eine verlangt
5. Claude schreibt den Text und passt ihn an, bis er dir gefällt.
6. Der Text wird mit deinen Buchstaben gesetzt:
   - gerade Zeilen
   - enge Buchstaben, natürliche Wortabstände
   - deine Tintenfarbe und deine Linierung
7. Am Ende prüft Claude die Seite anhand einer Checkliste.

Fehlende Satzzeichen und Zeichen baut Claude aus deinen eigenen Strichen nach: Punkte aus deinen i-Punkten, `!` und `1` aus deinem l, Klammern und Striche in deiner Stiftbreite. Nur was dann noch fehlt, z. B. `?`, kommt aus einer ähnlichen Schrift.

**Installieren:** Repository als ZIP herunterladen (grüner Button **Code** → **Download ZIP**) und **die ganze ZIP-Datei** in Claude unter Einstellungen → Fähigkeiten → Skills hochladen. Nur die `SKILL.md` hochzuladen reicht nicht: Der Skill braucht auch `scripts/hw.py` und die Schrift in `assets/`.

**Schreibschrift:** Am besten funktioniert eine Schrift mit getrennten Buchstaben. Bei verbundener Schreibschrift setzt Claude ganze Wortstücke aus deiner Schrift zusammen. Fehlen dann noch viele Buchstaben, bittet Claude um eine zweite Seite in Druckschrift.

**Datenschutz:** Deine Handschrift bleibt in deiner Sitzung und wird nicht ins Repository übernommen.

**Fairness:** Prüfe, ob deine Schule KI-Hilfe erlaubt. Lies und verstehe, was du abgibst.
