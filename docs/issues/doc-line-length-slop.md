---
title: "Doc slop: line length, paragraph size, diagram density (repo-wide cleanup)"
kind: spec
status: open
severity: medium
source: review
found_at: 2026-10-29
---

# Doc slop: line length, paragraph size, diagram density (repo-wide cleanup)

## Problem / desired state

Operator directive from the !5655 review (2026-10-29): docs carry
lines that wrap 5-10x at reading width, paragraphs too long to read,
and diagrams so dense their mermaid render shrinks unreadable. If a
doc is too much text, it does not get read.

Measured across tracked markdown; 485 files, vendored skills and
generated files excluded:

- 5,399 lines over 80 columns, 1,469 of them over 150
- 620 prose paragraphs longer than 4 wrapped lines
- worst offenders: `docs/research/misp-opencti-deployment.md`
  (255 long lines), `helm/generic-app/README.md` (195, 136 over
  150), `.agents/rules/humanizer.md` (101), `terraform/README.md`
  (91), `scripts/longhorn/README.md` (76)

## Rules

1. **Line length: 120 columns max** for markdown prose — decided
   (operator, 2026-11-26). 120 matches ruff's `line-length = 120`
   (`.agents/rules/python.md`) and the operator's prior
   GitHub-homelab prettier config. The earlier 80 was agent-picked,
   never ratified, and the "existing house norm" claim for it was
   false.
2. **Paragraph cap: 4 wrapped lines** (about 480 characters of
   prose between blank lines). Break the idea into two paragraphs,
   a list, or a table cell row instead. Open future work; the
   number stays tunable by the operator.
3. **Diagram density: split before it shrinks.** A mermaid diagram
   that renders unreadably small is slop; the store-schema precedent
   in !5655 split a 12-entity ER into four small renders grouped by
   plane. House cap: keep one diagram to a handful of entities or
   roughly 40 statements. Open future work.

Irreducible exceptions (not violations): fenced code blocks, YAML
frontmatter, table rows, link-only lines (single markdown-link
tokens, bare URLs, autolinks — URLs cannot wrap), and vendored or
generated trees — the same classes the ratchet hook exempts. Wide
table cells that would force over-length source lines get
restructured into lists; tables cannot wrap internally, so lists
win for long content.

## Enforcement

- `.prettierrc` pins `proseWrap: "preserve"` — never bake hard wraps
  into prose. The operator's ruling (2026-11-26): hard wraps break
  dynamic window rendering; the reader's own wrapping wins.
- The 120-column cap is a ratchet: `scripts/hooks/md_line_cap.py`
  (pre-commit id `md-line-cap`) fails new and changed lines over
  120 columns. Lines whose exact rstripped content exists at
  merge-base with origin/main are grandfathered; the stock decays
  via touch-it-fix-it as files get edited.
- A one-time repo-wide reflow is REJECTED (operator, 2026-11-26);
  MR !6296 was rebuilt from main to ship this policy instead of the
  496-file 80-column reflow.
- Paragraph and diagram caps stay future work: a small local
  pre-commit hook (markdown-aware, code-fence aware) when the
  operator asks for it.

## Acceptance

- [ ] `.prettierrc` (`proseWrap: "preserve"`) merged
- [ ] `md-line-cap` ratchet hook merged; pre-commit CI green
- [ ] No NEW lines over 120 columns outside the exempt classes —
      enforced by the ratchet in pre-commit and CI (replaces the
      earlier "zero wrappable lines over 80" scan criterion; the
      grandfathered stock decays via touch-it-fix-it, not a reflow)
- [ ] Paragraph cap and diagram density: open future work, tracked
      here until the operator picks the numbers

## Feedback loop

- The ratchet is the loop: every touched doc runs
  `pre-commit run md-line-cap --files <changed>` or the commit and
  CI fail.
- Re-run the Notes scan to watch the grandfathered stock decay; the
  over-120 count moves toward zero as files get touched.

## Notes

- Scan (from repo root): `git ls-files '*.md'` minus vendored
  (`.agents/skills/`) and generated (`.prime/`) paths; count lines
  over 120/150 and paragraphs over 480 characters outside code
  fences. Numbers in the Problem section come from the 2026-10-29
  run at the old 80-column threshold.
- Protected paths (`AGENTS.md`/`CLAUDE.md`, `.agents/rules`,
  `.claude`) need operator confirmation before their
  cleanup edits per protected-paths.
- Adapter-duplicated personas exist under `.agents` and `.claude`:
  the same fix must land in every copy. (`.cursor` was retired and
  deleted from the repo; 2026-10-22.)
- Vendored content stays byte-identical (upstream sync rule); the
  caps apply to house-authored docs only.
