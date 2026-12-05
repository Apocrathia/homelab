# LiteLLM's core config stack: HCL half of the canonical file pair.
#
# Pair contract: crossplane.yaml carries the Crossplane objects
# (ProviderConfig + Workspace); litellm.tf is the single source of truth
# for the HCL. kustomization.yaml stitches them at build time:
# configMapGenerator packages this file and the replacements rule copies
# its bytes into spec.forProvider.module (source: Inline, module: ""
# placeholder), so the rendered module stays byte-identical to this file.
# Never render this directory outside kustomize.
#
# SCOPE: the high-churn half of the proxy config - model deployments,
# router fallbacks, search tools, and the kagent A2A agents - applied
# through the proxy's management APIs into its database
# (store_model_in_db). litellm.yml keeps the config-file stragglers the
# TF provider cannot express plus the Prime lane (see SECRETS). Every
# resource here is a plain create:
# no adoption, no varmap, no import gates.
#
# SECRETS: no literal credential appears in this file:
#   - model_api_key values are os.environ/<VAR> refs (the literal string
#     is what lands in state); the proxy expands top-level
#     litellm_params strings at deployment load, reading the pod env
#     (litellm-secrets via environmentSecrets);
#   - the provider's own auth is litellm-master-key, the same
#     litellm-secrets/master-key the HelmRelease consumes;
#   - the Prime lane lives in litellm.yml: nested os.environ/ refs only
#     expand on the config-file path.

terraform {
  required_providers {
    litellm = {
      # Fully qualified: BerriAI/litellm is NOT mirrored on
      # registry.opentofu.org (the default for un-prefixed sources, where
      # goauthentik/authentik resolves); it lives only on the Terraform
      # registry.
      source  = "registry.terraform.io/BerriAI/litellm"
      version = "1.108.25"
    }
  }

  # PARTIAL backend: the per-app args (secret_suffix/namespace/
  # in_cluster_config) come from the ProviderConfig spec.backendFile: the
  # provider writes them to crossplane.remote.tfbackend and passes them
  # via -backend-config at tofu init. The empty block MUST stay:
  # -backend-config without a backend block falls back to the LOCAL
  # backend (warning only), which reads an EMPTY state and plans a full
  # duplicate create set.
  backend "kubernetes" {}
}

provider "litellm" {
  api_base = "http://litellm.litellm.svc.cluster.local:4000"
  api_key  = trimspace(file("litellm-master-key"))
}

# ---------------------------------------------------------------------------
# PROVIDER WILDCARDS: one deployment per provider covers its whole
# catalog, so /v1/models tracks the provider instead of git edits. The
# provider builds litellm_params.model as custom_llm_provider/base_model,
# so base_model "*" stores model "<provider>/*" and the router
# pattern-matches any <provider>/<anything> request against it.
# Configured model groups always beat wildcard patterns, so the explicit
# groups below win where they overlap.
# ---------------------------------------------------------------------------

# OpenAI catalog, keyed by the proxy pod's OPENAI_API_KEY.
resource "litellm_model" "openai_wildcard" {
  model_name          = "openai/*"
  custom_llm_provider = "openai"
  base_model          = "*"
  model_api_key       = "os.environ/OPENAI_API_KEY"
}

# Anthropic catalog, same shape.
resource "litellm_model" "anthropic_wildcard" {
  model_name          = "anthropic/*"
  custom_llm_provider = "anthropic"
  base_model          = "*"
  model_api_key       = "os.environ/ANTHROPIC_API_KEY"
}

# Ollama over its OpenAI-compatible endpoint: local tags resolve as
# ollama/<tag>.
resource "litellm_model" "ollama_wildcard" {
  model_name          = "ollama/*"
  custom_llm_provider = "openai"
  base_model          = "*"
  model_api_base      = "os.environ/OLLAMA_OPENAI_API_BASE"
}

# ---------------------------------------------------------------------------
# ABLITERATED TRIO: the openai/-compatible path (OLLAMA_OPENAI_API_BASE),
# NOT ollama_chat. prime-agent sends `store: true` on every
# chat-completions request; ollama_chat's param whitelist cannot carry it
# (hard 400 before the request reaches Ollama). The namespaced
# huihui_ai/... ids pass through the openai/ path intact.
# ---------------------------------------------------------------------------

resource "litellm_model" "qwen3_5_abliterated_small" {
  model_name          = "qwen3.5-abliterated-small"
  custom_llm_provider = "openai"
  base_model          = "huihui_ai/qwen3.5-abliterated:4b-Claude"
  model_api_base      = "os.environ/OLLAMA_OPENAI_API_BASE"
}

resource "litellm_model" "qwen3_5_abliterated_medium" {
  model_name          = "qwen3.5-abliterated-medium"
  custom_llm_provider = "openai"
  base_model          = "huihui_ai/qwen3.5-abliterated:9b-Claude"
  model_api_base      = "os.environ/OLLAMA_OPENAI_API_BASE"
}

resource "litellm_model" "qwen3_5_abliterated_large" {
  model_name          = "qwen3.5-abliterated-large"
  custom_llm_provider = "openai"
  base_model          = "huihui_ai/qwen3.5-abliterated:27b-Claude"
  model_api_base      = "os.environ/OLLAMA_OPENAI_API_BASE"
}

# llm-d inference-sim: in-cluster vLLM service, OpenAI-compatible.
resource "litellm_model" "inference_sim" {
  model_name          = "inference-sim"
  custom_llm_provider = "openai"
  base_model          = "llm-d/inference-sim"
  model_api_base      = "http://llm-d-modelservice.llm-d.svc.cluster.local:8000/v1"
}

# glm-5.3-prime (a litellm.yml straggler) -> closest Prime Inference
# capability peers. The /fallback API rejects config-owned keys, so
# router_settings.fallbacks cannot coexist in the helm values.
resource "litellm_fallback" "glm_5_3_prime" {
  model           = "glm-5.3-prime"
  fallback_models = ["prime/deepseek/deepseek-v4-pro", "prime/moonshotai/kimi-k3"]
}

# SearXNG search lane at /v1/search/searxng (productivity/searxng
# instance, JSON format).
resource "litellm_search_tool" "searxng" {
  search_tool_name = "searxng"

  litellm_params = jsonencode({
    search_provider = "searxng"
    api_base        = "http://searxng.searxng.svc.cluster.local:8080"
  })
}

# ---------------------------------------------------------------------------
# KAGENT A2A AGENTS: the kagent controller serves each agent card; these
# register the cards with the proxy for A2A discovery. Agents needing
# static_headers (hermes-agent, prime-agent) stay in litellm.yml.
# ---------------------------------------------------------------------------

resource "litellm_agent" "git_agent" {
  agent_name = "git-agent"

  agent_card_params = jsonencode({
    name            = "Git Agent"
    url             = "http://kagent-controller.kagent.svc.cluster.local:8083/agents/kagent/git-agent"
    protocolVersion = "1.0"
  })
}

resource "litellm_agent" "home_agent" {
  agent_name = "home-agent"

  agent_card_params = jsonencode({
    name            = "Home Agent"
    url             = "http://kagent-controller.kagent.svc.cluster.local:8083/agents/kagent/home-agent"
    protocolVersion = "1.0"
  })
}

resource "litellm_agent" "homelab_agent" {
  agent_name = "homelab-agent"

  agent_card_params = jsonencode({
    name            = "Homelab Agent"
    url             = "http://kagent-controller.kagent.svc.cluster.local:8083/agents/kagent/homelab-agent"
    protocolVersion = "1.0"
  })
}

resource "litellm_agent" "infrastructure_agent" {
  agent_name = "infrastructure-agent"

  agent_card_params = jsonencode({
    name            = "Infrastructure Agent"
    url             = "http://kagent-controller.kagent.svc.cluster.local:8083/agents/kagent/infrastructure-agent"
    protocolVersion = "1.0"
  })
}

resource "litellm_agent" "investigator_agent" {
  agent_name = "investigator-agent"

  agent_card_params = jsonencode({
    name            = "Investigator Agent"
    url             = "http://kagent-controller.kagent.svc.cluster.local:8083/agents/kagent/investigator-agent"
    protocolVersion = "1.0"
  })
}

resource "litellm_agent" "knowledge_agent" {
  agent_name = "knowledge-agent"

  agent_card_params = jsonencode({
    name            = "Knowledge Agent"
    url             = "http://kagent-controller.kagent.svc.cluster.local:8083/agents/kagent/knowledge-agent"
    protocolVersion = "1.0"
  })
}

resource "litellm_agent" "media_agent" {
  agent_name = "media-agent"

  agent_card_params = jsonencode({
    name            = "Media Agent"
    url             = "http://kagent-controller.kagent.svc.cluster.local:8083/agents/kagent/media-agent"
    protocolVersion = "1.0"
  })
}

resource "litellm_agent" "search_agent" {
  agent_name = "search-agent"

  agent_card_params = jsonencode({
    name            = "Search Agent"
    url             = "http://kagent-controller.kagent.svc.cluster.local:8083/agents/kagent/search-agent"
    protocolVersion = "1.0"
  })
}
