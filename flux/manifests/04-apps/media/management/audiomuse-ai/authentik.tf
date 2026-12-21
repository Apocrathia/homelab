# AudioMuse-AI's Authentik stack: HCL half of the canonical file pair.
#
# Pair contract: crossplane.yaml carries the Crossplane objects
# (OnePasswordItem + ProviderConfig + Workspace); authentik.tf is the
# single source of truth for the HCL. kustomization.yaml stitches them at
# build time: configMapGenerator packages this file and the replacements
# rule copies its bytes into spec.forProvider.module (source: Inline,
# module: "" placeholder), so the rendered module stays byte-identical to
# this file. Never render this directory outside kustomize.
#
# FRESH CREATE: no live tfstate Secret and no blueprint-era objects. The
# resources below are UNGATED: the first sync creates everything.
#
# Proxy mode: provider + application + admins binding + outpost. NOT
# shared: admins binding only (no users binding, no tailnet parentRef on
# the outpost). The outpost provisions its own HTTPRoute: no hand-written
# route lives in this dir. The app itself has local JWT auth only (OIDC
# is an open upstream PR, NeptuneHub/AudioMuse-AI#1080); when it ships in
# a release, swap authentik_provider_proxy for authentik_provider_oauth2
# and add the redirect URIs from the app's setup wizard.

terraform {
  required_providers {
    authentik = {
      source  = "goauthentik/authentik"
      version = "2026.11.0"
    }
  }

  # PARTIAL backend (the module's versions.tf shape): the per-app args
  # (secret_suffix/namespace/in_cluster_config) come from the ProviderConfig
  # spec.backendFile: the provider writes them to crossplane.remote.tfbackend
  # and passes them via -backend-config at tofu init. The empty block MUST
  # stay: -backend-config without a backend block falls back to the LOCAL
  # backend (warning only), which reads an EMPTY state and plans a full
  # duplicate create set.
  backend "kubernetes" {}
}

provider "authentik" {
  # House convention for in-cluster Authentik consumers (kagent, the
  # tak LDAP outpost, the kube-apiserver OIDC issuer): the public
  # gateway hostname. The provider appends /api/v3 itself.
  url = "https://auth.gateway.services.apocrathia.com"

  # Token file written by the ProviderConfig credentials array.
  token = file("authentik-token")
}

# Blueprint !Find lookups become data sources. authentik ships these
# three flows with every install, so they pre-exist any apply.
data "authentik_flow" "provider-authorization" {
  slug = "default-provider-authorization-implicit-consent"
}

data "authentik_flow" "invalidation" {
  slug = "default-invalidation-flow"
}

data "authentik_flow" "authentication" {
  slug = "default-authentication-flow"
}

# Admins-group binding source, order-10 parity with every other proxy app.
# include_users=false keeps the group's member list out of the state
# Secret.
data "authentik_group" "admins" {
  name          = "admins"
  include_users = false
}

# The service connection the outpost runs through: the one authentik
# creates on install, looked up by name.
data "authentik_service_connection_kubernetes" "local" {
  name = "Local Kubernetes Cluster"
}

# Proxy provider: local JWT auth in front (the app login), Authentik gate
# in front of that.
resource "authentik_provider_proxy" "app" {
  name                = "audiomuse-ai-proxy-provider"
  mode                = "proxy"
  authorization_flow  = data.authentik_flow.provider-authorization.id
  invalidation_flow   = data.authentik_flow.invalidation.id
  authentication_flow = data.authentik_flow.authentication.id

  internal_host = "http://audiomuse-ai-flask-service.audiomuse.svc.cluster.local:8000"
  external_host = "https://audiomuse.gateway.services.apocrathia.com"

  # FALSE is the house live value for proxy apps: the TF resource default
  # is TRUE, so an omitted attribute would PATCH the row to true.
  intercept_header_auth = false

  # hours=1 is the authentik model default: the TF resource default
  # minutes=10 would PATCH the row on the first apply, so it is always
  # sent explicitly.
  access_token_validity = "hours=1"

  # Machine lane for the Music Assistant provider plugin (runs on the HA
  # host, outside the cluster, so it enters through the external URL and
  # cannot complete an SSO login). Nitter skipPathRegex precedent. The
  # five paths are the plugin's entire HTTP surface (client.py:
  # /api/health, /api/clap/stats, /api/similar_tracks, /api/clap/search,
  # /api/lyrics/search/text); every one except /api/health still requires
  # the app's Bearer API token, so only the health check is truly open.
  # The plugin is experimental upstream: if a Music Assistant update
  # calls a new endpoint, widen this regex.
  #
  # TRANSITIONAL: this bypass dies at the OIDC cutover (upstream PR
  # #1080): the plan is authentik_provider_oauth2 plus a hand-written
  # HTTPRoute (immich shape) replacing the outpost-provisioned route.
  skip_path_regex = "^/api/(health|similar_tracks|clap/(stats|search)|lyrics/search/text)$"
}

# AudioMuse-AI tile on the Authentik dashboard.
resource "authentik_application" "app" {
  name            = "AudioMuse-AI"
  slug            = "audiomuse-ai"
  group           = "Media"
  meta_launch_url = "https://audiomuse.gateway.services.apocrathia.com"
  open_in_new_tab = true

  meta_icon        = "https://cdn.gateway.services.apocrathia.com/homelab/flux/manifests/04-apps/media/management/audiomuse-ai/icon.png"
  meta_description = "Music library sonic analysis and playlist generation"
  meta_publisher   = "NeptuneHub"

  protocol_provider = authentik_provider_proxy.app.id
}

# IMMEDIATELY after the application: a proxy app without policies is open
# to ALL authenticated users until this binding lands. The window is
# intra-apply (seconds, single apply): chaos-mesh precedent. No count: the
# binding always exists, so its state address carries no [0] index.
resource "authentik_policy_binding" "admins" {
  target = authentik_application.app.uuid
  group  = data.authentik_group.admins.id
  order  = 10
}

# The outpost itself: config parity with the other per-app proxy outposts;
# the parentRef list is the not-shared shape (main-gateway only, no tailnet
# parentRef) and jsonencode key order is tofu-canonical (sorted). The
# outpost provisions its own HTTPRoute from
# kubernetes_httproute_parent_refs: no hand-written route lives in this
# dir.
resource "authentik_outpost" "app" {
  name = "audiomuse-ai-outpost"
  type = "proxy"

  service_connection = data.authentik_service_connection_kubernetes.local.id
  protocol_providers = [authentik_provider_proxy.app.id]

  config = jsonencode({
    authentik_host          = "https://auth.gateway.services.apocrathia.com"
    authentik_host_insecure = true
    authentik_host_browser  = ""
    log_level               = "info"
    object_naming_template  = "ak-outpost-%(name)s"
    kubernetes_replicas     = 1
    kubernetes_namespace    = "authentik"
    kubernetes_httproute_parent_refs = [
      {
        name        = "main-gateway"
        namespace   = "envoy-system"
        sectionName = "https"
      }
    ]
    kubernetes_json_patches = {
      deployment = [
        {
          op    = "add"
          path  = "/spec/template/spec/automountServiceAccountToken"
          value = false
        }
      ]
    }
  })
}
