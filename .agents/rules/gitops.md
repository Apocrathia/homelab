---
description: GitOps workflow principles for the homelab
globs: flux/**
alwaysApply: false
---

# GitOps Workflow

- While the project uses Flux for GitOps, **iterative development may require direct cluster testing**. Have the operator apply changes directly for testing when needed; changes will be committed to the repository by the operator.
- Direct applies are observation only. Flux reasserts Git on reconcile: commit and push before expecting persistence. Suspending a child Kustomization alone may not hold if a parent manages it.
- **When referencing secrets in Flux manifests, use Flux's `fromValues` function** to reference secret values; never include the actual values.
- **Configurations should be explicitly defined** in config files rather than relying on implicit configuration.

## Manifest comments

- **Manifests show current state only.** When removing something, delete the
  lines outright; never leave "removed because <reason>" blocks or
  commented-out resources with notes.
- **No history or rationale comments** ("pinned back to X because <incident>",
  "changed from Y on <date>"). Git history (Conventional Commits body) is the
  record; if a why is not findable there, update `.agents/` context, never the
  manifest.
- **Allowed:** what the value is (semantics), what breaks if it changes
  (constraint), where the authoritative source lives (pointer); tooling
  directives (`renovate:` lines) are fine.
- **Forbidden:** how the value got there, who verified it, when it was
  observed, what research chose it, or claims about external state that can
  drift (tool lists, API versions).
- **Durable object facts only**: never narrate cross-system architecture
  (split-DNS behavior, IdP routing, exposure) in app manifests. That story
  lives once in the owning system's README or plan docs.
- **The 12-month test:** would this comment still be true and useful after a
  year of zero edits? If not, cut it.

Anti-patterns, each from a real MR, with the durable form instead:

- Incident attribution: `# scale-to-1 verified working by the incident
responder 2026-11-21` → `# kmcp restores replicas from this CR; multi-pod
races MCP initialize sessions`.
- Provenance: `# systemPrompt is byte-preserved from the 0.10.x
systemMessage` → nothing, or the constraint the reader needs.
- External-state claims: `# the whitelist matches tools/list exactly` →
  nothing; git history and the MR body carry the verification.
- Research narration: `# headersFrom cannot template the Bearer prefix, so
the key stores the full value` → `# key stores the full "Bearer <token>"
value including scheme`.
