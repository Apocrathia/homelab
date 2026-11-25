---
title: Anti-slop context-engine assessment
kind: assessment
status: complete
found_at: 2026-11-25
area: other
---

# Anti-slop context-engine assessment

> Research note (November 2026). Surveyed five external anti-slop resources
> against the homelab `.agents/` context engine for portable mechanisms and
> content. Follow-ups are proposals until they land as issues/plans or in
> the tree. Synthesis and the five scout reports live in
> `.scratch/antislop-research-2026-11-25/` (gitignored); this writeup is the
> durable record.

## Sources

| Source                                      | URL / path                                  | Role                                                                               |
| ------------------------------------------- | ------------------------------------------- | ---------------------------------------------------------------------------------- |
| No AI Slop manifesto (AIE Code Summit 2026) | https://slopmanifesto.com                   | values doc: effort-ratio slop definition, attribution, outcomes over activity      |
| taste-skill (Leonxlnx)                      | https://github.com/Leonxlnx/taste-skill     | website-design skill: second-generation copy tells, budgets, anti-overcorrection   |
| anti-slop (miqdadbadjuber)                  | https://github.com/miqdadbadjuber/anti-slop | filter rulebook: rule tiers, evidence gates, false-positive guards, dashboard slop |
| anti-slop (dmmulroy)                        | https://github.com/dmmulroy/anti-slop       | Oxlint ruleset: vendored-merge protocol, provenance READMEs, boundary honesty      |
| impeccable (pbakaus)                        | https://github.com/pbakaus/impeccable       | deterministic slop detector: dispositions, severity budgets, cheap tests           |

Licenses: taste-skill MIT, miqdad anti-slop MIT, dmmulroy anti-slop MIT,
impeccable Apache-2.0. The manifesto states no license (quoted under
short-quote review use in the scout reports).

## Hypothesis and setup

- Question surveyed: do the external resources contain mechanisms or content
  the homelab context engine lacks, and which are worth porting?
- Method: one scout report per resource (each read end to end against a
  local clone), then a cross-resource synthesis ranking findings by
  independent convergence.
- In-scope paths: `.agents/` (rules, skills, agents, context modules),
  pre-commit / CI gates, nested trees (`fleet/`, grafana, tenzir).

## What already aligns

Every scout that compared our rules against its resource found the content
at or ahead. External validation, no action:

- Rule-to-mechanism promotion paths (`enforcement.md`, `learning-loop.md`)
  are stricter than the manifesto's two-strike version (ours: three
  recurrences).
- `gitops.md` bans provenance narration in manifests outright, stricter than
  miqdad's own repo comment rule.
- `integrate-upstream` refuses baseless 2-way merges; dmmulroy's update
  procedure permits a no-base fallback. Ours matches clarify-dont-guess.
- `check_links.py` is CommonMark-aware; antislop's link check is not.
- `context-eval` (corpus + hidden graders + paired arms) is methodologically
  stronger than impeccable's skill-behavior tests.
- `untrusted-content.md` converges exactly with antislop's v3.1.3 audit fix.

## Key findings

**The gap is enforcement, not content.** Three of five resources wire
deterministic gates into the default check path. Our prose rules are advice;
our `sync_surfaces.py --check` exists but nothing runs it. The
highest-value improvements are mechanisms.

**The humanizer is first-generation.** taste-skill and miqdad ship
second-generation tells (the ones that look like good copy), severity
budgets instead of binary bans, and anti-overcorrection machinery
(false-positive guards, preserve-signals, over-correction tables). Our
known failure mode is gutting legitimate prose.

**The reviewer pair contract can be sharpened.** impeccable's closed
disposition vocabulary with an evidence gate, miqdad's evidence-per-item
PASS, and scoring-only re-review all target the `pass` | `gap` contract.

**A tail of smaller ports.** Rule tiers with written one-line reasons;
vendored-tree provenance and merge cases; code-comment tells and Python
evidence discipline; one-liners (slop definition, outcome metrics, report
ordering, conflict protocol, question menus, third-party attribution);
Grafana dashboard slop patterns.

Independent convergence (three-way overlap is the confidence signal):

| Finding                              | Converged by                                          |
| ------------------------------------ | ----------------------------------------------------- |
| Wire checks into pre-commit/CI       | miqdad, dmmulroy, impeccable (taste-skill: precedent) |
| Machine-enforced prose lint          | manifesto, taste-skill, miqdad, impeccable            |
| Humanizer v2                         | manifesto, taste-skill, miqdad, impeccable            |
| Reviewer contract                    | manifesto, miqdad, impeccable                         |
| Drift / provenance / merge cases     | dmmulroy, impeccable                                  |
| Rule tiers + written reasons         | miqdad                                                |
| Code-comment tells / Python evidence | miqdad, dmmulroy                                      |
| One-liners                           | manifesto, miqdad, impeccable                         |
| Grafana dashboard slop               | miqdad                                                |

## Conclusion

`proven`: the resources contain real gaps to close. Content is at parity or
ahead everywhere; the portable value is enforcement plumbing,
second-generation humanizer machinery, reviewer-contract sharpening, and a
tail of small ports.

## Recommendations

Operator decision on the ranked proposals: waves 2-4 greenlit, wave 1
deferred (not this lap).

**Wave 1, deferred** (enforcement plumbing; file-issue candidates for a
later lap):

1. CI-gate the whole reconcile-context suite: `check_discovery.py`,
   `check_frontmatter.py --strict`, `sync_surfaces.py --check` in the
   `context-links` hook and CI job, `_harnesses.json` in both trigger
   lists.
2. Net-new `check_catalog.py`: inventory `.agents/skills|agents|rules`
   against AGENTS.md routing rows and README tables, flag orphans both
   directions.
3. Net-new `check_prose.py`: deterministic slop lint over house-authored
   `.agents/` + `docs/` markdown; also lands the enforcement half of the
   open line-length issue (`docs/issues/doc-line-length-slop.md`).

**Waves 2-4, implemented** in the `feat/antislop-context-refinements` MR
as four slices:

- Slice A (`humanizer.md` v2): second-generation tells, severity budgets,
  over-correction table, false-positive guards, literal-use exemptions,
  truth-defect patterns, facts-not-synonyms, dash saturation, cheap tests.
- Slice B (reviewer contracts): closed disposition vocabulary
  (evidence | rebuild | fix | pass) in the reviewer persona, the
  pass | issue | evidence set in `manifest-verifier`, per-item evidence,
  scoring-only re-review in the `subagents.md` gap loop, stakes-scaled
  subsets, rule tiers in `ontology-framework.md`.
- Slice C1: rule one-liners + code-slop pack across `docs.md`,
  `ponytail.md`, `python.md`, `operations.md`, `output.md`,
  `response-shape.md`, `clarify-dont-guess.md`, `questions.md`.
- Slice C2 (skill and nested-tree ports): `integrate-upstream` merge cases,
  `draft-commit` / `ship-work` third-party attribution, grafana
  dashboard-slop section, `fleet-gitops` vendored split, plus this
  writeup.

## What not to do

- Em-dash hard bans on the operator's existing prose: house style uses them
  deliberately, so the saturation cap governs inherited lines. New
  agent-authored prose adds none (operator ruling, 2026-11-25). impeccable
  also rejects the `--` ASCII substitute, but that is its rationale, not a
  house rule.
- Register menus, session-start mode ceremony, installer pointer-blocks:
  conflict with voice, ADHD output shape, and protected paths.
- Stop-hook turn blocking: Claude Code native; our boundary is
  pre-commit/CI/review-loop.
- Wholesale ruleset adoption: dmmulroy is TS-only and self-deprecates to
  `cloudflare/oxlint-config`; impeccable/miqdad UI rules are out of domain
  for a GitOps monorepo.
- Inline-report mandate vs the half-screen rule: resolved by deliverable
  type. Reviews and verdicts are the answer (inline); bulk data is the
  archive (file + pointer).
