---
title: "hairpin-census residue: dead [ingress,host] rules, tak 8446 chart config"
kind: feature
status: open
severity: low
source: agent
found_at: 2026-11-21
found_by: sustained-run handoff
area: networking
slice: afk
---

# hairpin-census residue: dead [ingress,host] rules, tak 8446 chart config

## Problem / desired state

The 2026-11-21 CNP hairpin census and its fixes (!6211 merged,
!6214 merged 2026-11-21) handled the confirmed-broken policies. The residue
flagged "for later" is still on main:

1. **tak's vestigial 8446 enrollment config.** Gateway listeners `tak-8446`
   in both `03-services/gateway/gateway.yaml` and
   `03-services/tailscale/tailnet-gateway.yaml`, the nginx `https-8446.conf`
   configmap entry, containerPort and Service port 8446 in
   `04-apps/social/tak/`. The census live-verified the listener dead (TLS
   handshake to 10.100.1.99:8446 accepts then read-times-out; enrollment
   traffic no longer uses it).
2. **Dead `fromEntities: [ingress, host]` ingress rules** from the
   pre-Envoy-Gateway-migration pattern. The census verified prime-agent's
   webui rule dead (webui works via the outpost, 302 in ~0.06s live); the
   same rule shape sits in the openaev, pentagi, tak, and copyparty
   NetworkPolicies (unverified individually).

Desired state: dead rules and dead listeners/config gone after per-target
live verification; no functional change to what works.

## Repro

Read-only probes from the census: TLS connect to the gateway LB on 8446
(read-timeout), hubble INGRESS verdicts for the `[ingress, host]`-shaped
rules (no traffic matches them), curl the affected webuis via the outpost
(302 fast).

## Acceptance

- tak 8446 references gone from both gateways and the tak chart config
  (render still valid; enrollment path if any re-checks).
- Each removed `[ingress, host]` rule was live-verified unused before
  removal (probe evidence in the MR), or kept with a comment saying why.
- No behavioral regression: the affected webuis and services still answer.

## Feedback loop

- `kustomize build` on touched trees
- Read-only post-merge probes (same shapes as Repro)

## Implementation hint

One MR, mechanical. Do the live verification per target first (read-only);
drop only what probes prove dead. Follow the !6214 edit shapes for the tak
NetworkPolicy file.

## Notes

Out of scope: the jupyterhub z2jh chart NetworkPolicy decision (chart-values
proxy/singleuser policy — operator call, not this cleanup), and a stale
NetworkPolicy in the `default` namespace that exists only live (not in git;
operator deletes out-of-band if wanted). Census evidence:
cnp-hairpin-census.md (Mac-local scratch; durable refs: !6211, !6214).
