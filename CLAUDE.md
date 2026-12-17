# CLAUDE.md

## Agent skills

### Issue tracker

Issues are tracked in this repo's GitHub Issues (`Bastiandcr/handwriting-homework-skill`). See `docs/agents/issue-tracker.md`.

### Triage labels

The five default triage labels, unrenamed: `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`. See `docs/agents/triage-labels.md`.

### Graphify

For any question about the codebase (architecture, file relationships, where something lives), invoke the `graphify:graphify` skill first. If `graphify-out/` does not exist, build the graph before searching raw files.

### Domain docs

Single-context: one `GLOSSARY.md` and `docs/adr/` at the repo root, both created as needed. See `docs/agents/domain.md`.
