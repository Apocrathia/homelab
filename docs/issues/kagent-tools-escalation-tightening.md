---
title: "kagent-tools escalation tightening: residual paths above the new guards"
kind: feature
status: open
severity: high
source: review
found_at: 2026-11-20
area: security
slice: hitl
branch: fix/kagent-tools-guards
---

# kagent-tools escalation tightening: residual paths above the new guards

## Problem / desired state

The kagent-tools SA keeps its full-wildcard ClusterRole by operator decision
(agents need broad powers). Branch `fix/kagent-tools-guards` ships the first
fence: NetworkPolicy `kagent-tools-ingress` plus ValidatingPolicy
`kagent-tools-escalation-guard`. The adversarial review of that change ranked
the paths that stay open; this issue is the tighten-later backlog. Done when
the CRITICAL/HIGH items are fenced or consciously accepted in writing here.

Ranked residuals:

1. HIGH fence self-removal: kagent-tools can delete the guard objects or
   create a PolicyException. Fix: deny that identity's writes on
   policies.kyverno.io and admissionregistration.k8s.io objects.
2. HIGH controller laundering: kagent-tools writes Flux CD CRs
   (GitRepository, OCIRepository, Bucket, Kustomization, HelmRelease,
   Receiver) so the Flux controllers (cluster-admin) act on them. Fix:
   deny that identity's writes on those CR kinds.
3. MEDIUM remaining near-wildcard paths (read-any-secret cluster-wide,
   exec into privileged pods, privileged/hostPath pod creation) — accept
   or close via a scoped-ruleset lap.

Closed 2026-11-20 by the kagent-tools read-role change (branch
`fix/kagent-tools-impersonation`): impersonate, bind, escalate, approve,
and sign verbs and all nonResourceURLs are no longer granted — the
impersonation bypass and the CSR-minting and /debug/pprof residuals went
with them.
privileged pods, privileged/hostPath pod creation, CSR minting,
nonResourceURLs /debug/pprof) — accept or close via a scoped-ruleset lap.

## Repro

N/A — review finding; evidence rides the guard MR review on branch
`fix/kagent-tools-guards`.

## Acceptance

- `kubectl auth can-i impersonate --as=system:serviceaccount:kagent:kagent-tools` says no.
- kagent-tools cannot write policies.kyverno.io, admissionregistration.k8s.io, or Flux CD CRs.
- Every item above is fenced or explicitly accepted by the operator in Notes.

## Feedback loop

- kubectl kustomize flux/manifests/03-services/kyverno
- kubectl kustomize flux/manifests/04-apps/artificial-intelligence/kagent
- yamllint -c .yamllint on touched policies

## Implementation hint

Item 1 is admission-unfenceable and needs its own design lap (RBAC carve-out).
Items 2-3 are two more deny rules in kagent-tools-escalation-guard.yaml.
Adjacent, separate: SA k8s-credential-provider (ate-system) holds a
cluster-wide get-secrets ClusterRole (k8s-credential-provider-secret-reader) —
a read-everything oracle outside the fence.

## Notes

Protected-ns list may want onepassword-system and crossplane-system added.
Kyverno ValidatingPolicy webhooks are failurePolicy=Fail: with Kyverno down,
all secret CUD cluster-wide is rejected (ESO sync included).
