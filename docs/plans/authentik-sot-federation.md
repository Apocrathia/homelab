---
title: "Authentik-SoT identity federation (authentik, Okta, UniFi)"
status: active
found_at: 2026-12-08
updated_at: 2026-12-08
area: security
---

# Authentik-SoT identity federation (authentik, Okta, UniFi)

## Goal

One human identity chain with **authentik as the source of truth and front
door**: an authenticated authentik user is an authenticated user in Okta and
in UniFi. Okta brokers work SaaS behind authentik; UniFi consoles and
Endpoint WiFi/VPN/door authenticate against authentik. Local break-glass
logins stay everywhere; each federation edge is independently reversible.

Doctrine (operator, 2026-10-25 and 2026-12-08): authentik is the SSO SoT and
portal. Okta is additive, never the portal.

## Current state (live-verified 2026-12-08)

- Okta side is real and TF-managed
  (`terraform/deployments/okta/{app,authenticator,network-zone,org,policy-signon}`):
  the `authentik` OIDC app exists (custom-domain issuer, `omit_secret`),
  Google Workspace OIN SAML, authenticators, zones, sign-on policies.
- The Okta → authentik leg **never worked**: blueprint instance `okta` has
  been in `error` state since 2026-07-25 (worker retries every ~5 min) and
  `authentik_sources_oauth_oauthsource` has 0 rows. Anticipated cause (the
  original plan's own Phase 2 note): the blueprint omits
  `consumer_key`/`consumer_secret` by design, but authentik requires them at
  create time; the source must be pre-created in the UI (slug `okta`) so the
  blueprint adopts it. The identification-stage binding (login button) also
  never shipped.
- The predecessor plan (`docs/plans/okta-authentik-federation.md`, shipped
  2026-07-25, delete-on-shipped 2026-11-20) was marked done as-built; the
  live state above is the correction of record.

## Scope

**In scope:**

- Fix the broken Okta → authentik OAuth source leg (Phase 1)
- Reverse edge: authentik SAML IdP → Okta inbound SAML, TF-managed (Phase 2)
- Okta routing rule sending the operator's domain to authentik (Phase 2)
- Safety rails: link-only matching, profile mastering off, admin exclusions,
  native Okta Super Admin break-glass, AMR claims sharing (Phase 2)
- UniFi leg: Fabrics IdP binding fed by authentik's LDAP outpost, free tier
  (Phase 3)

**Out of scope:**

- UID Enterprise paid plan ($5/user/mo, 5-user floor; SAML-only inbound and
  workspace sign-in only; VPN auth stays UID-account-based)
- Self-hosted UID Enterprise (impossible: does not run on UniFi OS Server)
- Okta inbound OIDC from authentik (token + JWKS are back-channel; tailnet-only
  authentik cannot serve it, so the reverse edge is SAML only)
- Publicly exposing authentik
- Auto-redirecting authentik's login page to the Okta source (loop guardrail;
  never)

## Decisions

- **Front door: authentik.** An Okta routing rule routes the operator's email
  domain to authentik's SAML IdP; the daily login is authentik WebAuthn.
  Reversible by disabling the routing rule.
- **Trust edges.** authentik → Okta via Okta inbound SAML (manual issuer/SSO
  URL + cert upload; browser-redirect only, so tailnet-only authentik works).
  Okta → authentik via the existing OIDC source (the reverse hop, fixed in
  Phase 1) so starting from Okta still lands in authentik.
- **Link-only, no JIT.** Both directions match existing users by email and
  never create users; profile mastering stays off. One identity record per
  IdP, mastered where it was created.
- **Admin posture.** Okta Admin Dashboard is denied to federated arrivals
  (Okta's own recommendation); a native Okta Super Admin with a security key
  stays as break-glass and is verified before any routing rule is enabled.
  authentik admin stays local (already true).
- **MFA.** authentik WebAuthn is the factor of record. Configure AMR claims
  sharing into Okta so federated arrivals carry authentication assurance
  (inbound federation is an MFA downgrade by default). If the org does not
  expose claims sharing, document the residual downgrade instead of papering
  over it.
- **UniFi.** Free Fabrics IdP binding (LDAP roster: Entra/Google/AD/LDAP/
  JumpCloud, no generic SAML) fed by authentik's LDAP outpost. No Ubiquiti
  spend. Unverified inference: whether a Fabric whose consoles include only
  a UniFi OS Server satisfies the IdP-binding console requirement; the listed
  consoles are UDM/UCG/UNVR-Pro/ENVR families.
- **Loop guardrail.** authentik's identification stage keeps local fields plus
  source buttons and never auto-redirects; the Okta routing rule excludes the
  admin account. Circular trust with auto-redirect on either side is a
  redirect loop.

## Steps

### Phase 1: fix the broken okta → authentik edge (operator-in-loop, ~1h)

- [ ] Re-capture `default-authentication-identification` as the rollback
      artifact (the 2026-07-25 `.scratch` capture is stale)
- [ ] Read client id/secret from Okta Admin UI → Applications → Authentik
      (`omit_secret=true`, so state holds neither)
- [ ] Create the OAuth source in the authentik UI (Directory → Federation and
      Social login): slug `okta`, provider type okta, paste the credentials;
      the blueprint then adopts it instead of failing to create
- [ ] Confirm blueprint instance `okta` flips to `successful` (worker logs)
- [ ] Bind the source into `default-authentication-identification`
      (`sources`: inbuilt + okta; the M2M replaces, so list both) with a
      second admin session open as rollback
- [ ] Smoke: Okta tile → authentik authenticated; authentik login page shows
      the Okta button; local password login still works

### Phase 2: the reverse edge (authentik SAML IdP → Okta inbound)

- [ ] authentik SAML provider + application for Okta (Okta's ACS URL from the
      inbound IdP config)
- [ ] TF: `okta_idp_saml` + `okta_idp_saml_key` (cert upload), link-only,
      profile mastering off, no JIT
- [ ] AMR claims sharing (trustClaims) so WebAuthn arrivals satisfy Okta MFA
- [ ] Verify native Okta Super Admin break-glass login works (pre-rule gate)
- [ ] Routing rule (`okta_policy_rule_idp_discovery`): operator email domain
      → authentik IdP; exclude the admin account
- [ ] Smoke: fresh Okta sign-in routes to authentik → SAML assertion → Okta
      session → Google Workspace app opens; Okta admin console still requires
      native login

### Phase 3: the UniFi leg (Fabrics + authentik LDAP outpost)

- [ ] NUC online; verify the Fabric IdP-binding console requirement against
      the live consoles (UNVR model; whether UniFi OS Server qualifies)
- [ ] authentik LDAP outpost (provider + application) scoped to the Fabric
      bind DN
- [ ] Bind the Fabric IdP (LDAP) to the outpost; confirm Identity Sync
      Service sync
- [ ] Smoke: UniFi Endpoint WiFi/VPN auth via the authentik-backed identity

## Feedback loop

- `cd terraform/deployments/okta/<dep> && terragrunt validate && terragrunt plan`;
  `tofu-apply` runs automatically on `main` for `terraform/**`
- `kubectl get configmaps -n authentik -l authentik_blueprint=true` and worker
  logs for blueprint apply results (read-only)
- Read-only psql witnesses: `authentik_sources_oauth_oauthsource` row present
  with credentials; `authentik_blueprints_blueprintinstance` status for
  `okta` = successful
- Manual SSO smokes per phase (operator-in-loop)

## Notes

- Sources: help.okta.com `/oie/` inbound SAML docs (Add a SAML 2.0 IdP, IdP
  routing rules); Okta TF provider (`okta_idp_saml`, `okta_idp_saml_key`,
  `okta_policy_rule_idp_discovery`); help.ui.com UID Enterprise FAQ (no
  UniFi OS Server) and Fabrics IdP-binding docs. Full research reports with
  URLs: `.scratch/identity-federation-topology/` (2026-12-08; scratch is
  transient; the facts above are the durable copy).
