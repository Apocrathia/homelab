# Authentik federation units

> **Navigation**: [← Back to Authentik README](../README.md)

Tofu units for identity federation into and out of authentik — the
authentik-side halves of the Okta/UniFi design
(`docs/plans/authentik-sot-federation.md`). One directory per federation
leg; the counterpart sides live elsewhere (Okta TF in `terraform/`,
UniFi in console land).

- `okta/`: both Okta edges — the → authentik login hop (`okta` OAuth
  source, creds from the `okta-terraform-secrets` Secret) and the ←
  reverse hop (SAML IdP provider + application for Okta-as-SP, signing
  key from the `okta-authentik-secrets` Secret; tofu-created, no
  adoption). Phase 2 (authentik SAML IdP for
  Okta-as-SP) lands here too.

The login-page button binding lives with the stage it decorates:
`system/webauthn-mfa/` declares `sources = [data.authentik_source.okta]`
(one master per object; the stage is that unit's).

## Custody

Consumer credentials never ride git: the OnePasswordItem in each unit
renders a Secret, the unit's ProviderConfig materializes files, and the
HCL reads them with `file()`. They do land in the unit's in-cluster
tfstate Secret — same custody class as the outpost tokens. Import ids
are gate-time-only varmap values, never in git.
