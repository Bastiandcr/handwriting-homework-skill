# Handwriting Homework: a Claude skill

**Deutsch weiter unten.**

A [Claude skill](https://docs.claude.com/en/docs/agents-and-tools/agent-skills/overview) that helps with a written school assignment in any subject and any language. It delivers the result as a page in **your own handwriting** on **your own paper template**, e.g. a Goodnotes page.

## How it works
1. **Handwriting sample first.** Claude asks for a page of your handwriting on the lined template you use. `assets/handwriting_sample_sheet.md` is a short text that covers all letters, digits and umlauts.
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

Characters that are missing from your sample come from a fallback font (Shadows Into Light, OFL), sized and thickened to match your pen. Send a second sample to replace them.

## Install
- **Claude.ai / Claude app:** download this repository as a ZIP and upload it under Settings → Capabilities → Skills.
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
1. Zuerst fragt Claude nach einer Handschrift-Probe. Das Probeblatt `assets/handwriting_sample_sheet.md` deckt alle Buchstaben, Zahlen und Umlaute ab.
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

Fehlende Buchstaben werden aus einer ähnlichen Schrift nachgebaut. Mit einer zweiten Probe lassen sie sich ersetzen.

**Installieren:** Repository als ZIP herunterladen und in Claude unter Einstellungen → Fähigkeiten → Skills hochladen.

**Datenschutz:** Deine Handschrift bleibt in deiner Sitzung und wird nicht ins Repository übernommen.

**Fairness:** Prüfe, ob deine Schule KI-Hilfe erlaubt. Lies und verstehe, was du abgibst.
