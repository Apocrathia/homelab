# Okta federation leg (authentik side): the okta OAuth source. HCL half
# of the canonical file pair.
#
# Pair contract: crossplane.yaml carries the Crossplane objects
# (ProviderConfig + Workspace); authentik.tf is the single source of truth
# for the HCL. kustomization.yaml stitches them at build time:
# configMapGenerator packages this file and the replacements rule copies
# its bytes into spec.forProvider.module (source: Inline, module: ""
# placeholder), so the rendered module stays byte-identical to this file.
# Never render this directory outside kustomize.
#
# UNIT: the Okta -> authentik login hop. The okta OAuth source (slug
# "okta") is a LIVE upstream object, never tofu-created: born via API
# 2026-12-08 (the retired blueprints/okta.yaml could never create it:
# the serializer requires consumer_key/consumer_secret at create time
# and the blueprint omitted them by design) and adopted here via the
# gated import below. Never fresh-create: a create would 409 on the
# slug. The login-page button binding is NOT here: the identification
# stage belongs to system/webauthn-mfa, which references this source via
# data.authentik_source (one master per object).
#
# CUSTODY: the consumer key/secret ride files materialized by the
# ProviderConfig from the okta-terraform-secrets Secret (secret.yaml
# renders the same 1Password item the CI okta stack reads): never in
# git, but they DO land in this workspace's in-cluster state Secret.
#
# TF MODELS FULL ATTRIBUTES: every field the provider's Read writes into
# state is either declared live-verbatim or provably equal to the TF
# default (omitted, commented inline). Live-verbatim: pkce (S256) and
# user_matching_mode (email_link) differ from the TF defaults (none /
# identifier); the URL set is declared because the provider marks those
# fields Optional, not Computed. authorization_code_auth_method
# (basic_auth), group_matching_mode (identifier), additional_scopes
# (""), enabled (true) match the TF defaults.

terraform {
  required_providers {
    authentik = {
      source  = "goauthentik/authentik"
      version = "2026.8.2"
    }
  }

  # PARTIAL backend (the module's versions.tf shape): the per-app args
  # (secret_suffix/namespace/in_cluster_config) come from the ProviderConfig
  # spec.backendFile: the provider writes them to crossplane.remote.tfbackend
  # and passes them via -backend-config at tofu init. The empty block MUST
  # stay: -backend-config without a backend block falls back to the LOCAL
  # backend (warning only), which reads an EMPTY state and plans a full
  # duplicate create set: the adopt-only bar dies right there.
  backend "kubernetes" {}
}

provider "authentik" {
  # House convention for in-cluster Authentik consumers: the public
  # gateway hostname. The provider appends /api/v3 itself.
  url = "https://auth.gateway.services.apocrathia.com"

  # Token file written by the ProviderConfig credentials array.
  token = file("authentik-token")
}

# Upstream source flows (live-verbatim targets of the source): the flows
# every OAuth source's authentication and enrollment point at. Shipped
# with every install; looked up, never created.
data "authentik_flow" "source-authentication" {
  slug = "default-source-authentication"
}

data "authentik_flow" "source-enrollment" {
  slug = "default-source-enrollment"
}

resource "authentik_source_oauth" "okta" {
  name          = "Okta"
  slug          = "okta"
  provider_type = "okta"

  consumer_key    = file("okta-consumer-key")
  consumer_secret = file("okta-consumer-secret")

  authentication_flow = data.authentik_flow.source-authentication.id
  enrollment_flow     = data.authentik_flow.source-enrollment.id

  authorization_url   = "https://okta.apocrathia.com/oauth2/v1/authorize"
  access_token_url    = "https://okta.apocrathia.com/oauth2/v1/token"
  profile_url         = "https://okta.apocrathia.com/oauth2/v1/userinfo"
  oidc_well_known_url = "https://okta.apocrathia.com/.well-known/openid-configuration"
  oidc_jwks_url       = "https://okta.apocrathia.com/oauth2/v1/keys"

  pkce               = "S256"
  user_matching_mode = "email_link"
}

# ---------------------------------------------------------------------------
# ADOPTION VARIABLES: the generated-id import gate. Defaults (adoption
# false, id empty) validate clean and leave the import block below
# inert. The ONLY setter is the merge-gate varmap: injected into the
# Workspace once, cleared after the adoption apply. The id itself NEVER
# appears in git.
# ---------------------------------------------------------------------------
variable "adoption" {
  description = "Merge-gate switch: adopt the live okta OAuth source into tofu state (default off)."
  type        = bool
  default     = false

  # Gate 1: adoption=true with the id empty is a miswire: abort loudly.
  # An empty id means tofu silently skips the import and plans a
  # duplicate create: the slug-409 kind, and worse on other objects.
  validation {
    condition     = !var.adoption || var.import_source_okta_uuid != ""
    error_message = "ADOPTION GATE: adoption=true requires import_source_okta_uuid (witness id from the gate varmap: gate-time only, never in git). An empty id means tofu silently skips the import and plans a duplicate create."
  }

  # Gate 2: witness id set without adoption=true is a miswire: abort
  # loudly (a stray varmap must never half-arm the import).
  validation {
    condition     = var.adoption || var.import_source_okta_uuid == ""
    error_message = "ADOPTION GATE: import ids set with adoption=false is a miswire: clear the ids or set adoption=true."
  }
}

variable "import_source_okta_uuid" {
  description = "Slug of the okta OAuth source. Despite the variable name, oauth sources import by SLUG (the API retrieves /api/v3/sources/oauth/{slug}/, not by pk): passing the pk 404s as a slug lookup and tofu reports 'cannot import non-existent'. Gate-verified live 2026-12-08."
  type        = string
  default     = ""
}

# ---------------------------------------------------------------------------
# ADOPTION IMPORT. The source uuid is GENERATED, and the import id is
# the source's SLUG (see the variable note above), so it rides the
# adoption variable above: for_each-gated (the jetkvm rule: plain
# variable-id imports blink: tofu silently skips an empty-id import and
# plans a duplicate create; count is rejected on import blocks). Default
# off (toset([])), armed once at the merge gate by the witness varmap
# and inert again while the resource is in state (tofu skips import
# blocks for in-state resources). Witness ids NEVER appear in git.
# ---------------------------------------------------------------------------
import {
  for_each = var.adoption ? toset(["okta"]) : toset([])
  to       = authentik_source_oauth.okta
  id       = var.import_source_okta_uuid
}
