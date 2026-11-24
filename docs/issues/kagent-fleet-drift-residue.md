---
title: "kagent fleet: last 5afa2dac2 drift residue (prompt specialists, wrapper headers, dead troubleshooting line)"
kind: bug
status: open
severity: low
source: review
found_at: 2026-11-22
found_by: sustained-run handoff
area: agents
slice: afk
---

# kagent fleet: last 5afa2dac2 drift residue (prompt specialists, wrapper headers, dead troubleshooting line)

## Problem / desired state

The `5afa2dac2` convergence drift class closed across the fleet READMEs
(commits `1cfcc61d9`, `e3f0975d5`, `4aed01f17`, `c72e6ecaa`, `67b41abcb`,
`b6af701e0`) but four verified residue spots remain on main:

1. `agents/homelab/agent.yaml` systemPrompt specialist #1 lists "web searches"
   as a knowledge-agent trigger. Knowledge lost its search subAgent binding —
   it carries only qdrant/openzim/deepwiki MCP tools and has no path to
   search-agent.
2. Specialist #3 claims "helm-agent (via k8s-agent)" routing. The vendored
   k8s-agent AgentTemplate binds no subAgents (kagent-tool-server only), and
   homelab-agent binds no helm-agent — the instructed route has no backing
   edge.
3. `agents/search/agent.yaml` thin-wrapper header still justifies the template
   shape with "so other agents can bind it as a same-namespace subAgent tool"
   — nothing binds search-agent (callers reach it directly over A2A). The
   same boilerplate header sits in `agents/home/agent.yaml`; nothing binds
   home-agent either.
4. `kagent/README.md` troubleshooting still carries
   `kubectl get sandboxtemplates -A` — zero CRs of that kind exist
   cluster-wide (commit `b6af701e0` dropped the same dead line from the
   search README for exactly that reason).

## Repro

Read the four files; compare against the live Agent CRs (read-only
`kubectl get agent -n kagent` + the templates' `tools[]`) and the fleet
diagram in `agents/README.md`.

## Acceptance

- homelab's systemPrompt specialist list matches what its bindings can
  actually do (drop-not-convert per the `5afa2dac2` precedent — A2A notes
  live in human-facing surfaces, never prompts).
- Wrapper headers state the real shape (nothing binds search/home; template
  extraction is the fleet-consolidation pattern).
- The dead `sandboxtemplates` troubleshooting line gone from `kagent/README.md`.
- Verified against the live Agent CRs before editing (read-only).

## Feedback loop

- `kustomize build flux/manifests/04-apps/artificial-intelligence/agents/`
- `grep -rn "web searches" agents/homelab/` and the other stale phrases
  return nothing
- `pre-commit run --files` on the touched files

## Implementation hint

Follow the merged companions: drop-not-convert for prompt instructions; the
precedent-shaped comment at the old binding site (see homelab agent.yaml's
observability note for the shape).

## Notes

The README-level claims flagged alongside these in the drift-class MR bodies
(builtin-agents README's homelab→observability claim, the search
AgentTemplate header, the missing Firecrawl docs) are already fixed on main
by `4aed01f17` and `b6af701e0` — do not redo them. The surviving spots were
flagged in the fleet-mermaid and search-README MR bodies (mm-mr-body.md,
sr-mr-body.md — Mac-local scratch, not durable).
