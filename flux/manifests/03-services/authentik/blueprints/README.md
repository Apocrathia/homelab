# Authentik blueprints

> **Navigation**: [← Back to Authentik README](../README.md)

The last blueprint-mode ConfigMap: the one-shot companion whose
`state: absent` shape makes tofu the wrong lane. Each yaml here renders
as a `authentik_blueprint`-labeled ConfigMap; the authentik worker
imports them every discovery pass.

What remains and why:

- `openclaw-cleanup.yaml`: the one-shot `state: absent` companion that
  deletes the retired openclaw proxy provider + outpost; a state:absent
  companion has no tofu shape to migrate to

The former `okta.yaml` (Okta federation source) moved to the tofu lane
2026-12-08: `federation/okta/` adopts the live source, with its
consumer creds riding the `okta-terraform-secrets` Secret; the
in-cluster state Secret holds the secret, git never does.

The tofu lane owns the rest of the former blueprint surface: the app
tiles (`tiles/`), the kubernetes OIDC blueprint (`kube-auth/`), the LDAP
outpost stack (`04-apps/social/tak/`), the system units (`system/`:
the access-tier groups, the default login flow's MFA stages, the tofu
tier's own service account, and the kube-apiserver's OIDC issuer), and
the federation units (`federation/`: the Okta login-hop source). The
service account: its circularity (tofu authenticating
with the very token it manages) resolves on the adoption gate: the
`system/terraform-service-account/` pair adopts the live token and never
rotates it.
