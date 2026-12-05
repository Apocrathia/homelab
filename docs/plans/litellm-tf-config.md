---
title: "LiteLLM config to Terraform (Crossplane OpenTofu) — lap 1"
status: active
found_at: 2026-12-04
updated_at: 2026-12-04
area: apps
---

# LiteLLM config to Terraform — lap 1 (models, fallbacks, search, agents)

## Goal

Stop hand-maintaining `litellm.yml`. Move the high-churn half of the LiteLLM
proxy config (model_list, router fallbacks, search_tools, kagent A2A agents)
into a tofu-managed stack that applies through the in-cluster Crossplane
OpenTofu provider, following the proven `authentik.tf` + `crossplane.yaml`
house pattern in the same directory. Add provider wildcard routes plus
`check_provider_endpoint` so `/v1/models` auto-populates from provider
catalogs instead of git edits.

## Scope

**In scope:**

- New `litellm.tf` (HCL) + `litellm` ProviderConfig/Workspace in
  `crossplane.yaml` + kustomize stitch in `kustomization.yaml`
- `litellm.yml` shrink: model_list reduced to the 3 provider-gap stragglers
  PLUS glm-5.3-prime and the `prime/*` wildcard (see Decisions); search_tools
  section removed; 8 kagent agents removed
- Prime catalog auto-population (slice 2, operator ask 2026-12-05): drop the
  4 remaining explicit Prime entries; consumers repointed to wildcard ids
  (spec below)
- `helmrelease.yaml`: router_settings.fallbacks removed (moves to
  `litellm_fallback`), `check_provider_endpoint: true` added to
  proxy_config.litellm_settings

**Out of scope (lap 2+):**

- Prime Inference models as TF resources: the X-Prime-Team-ID header value
  cannot ride `os.environ/` through the DB path (nested dict values are not
  expanded), and a literal value leaks conditionally into the Workspace CR
  status.conditions and namespace Events on any failed apply (the provider
  embeds request bodies in error strings; extra_headers is not in its
  redaction list). The config-file loader DOES expand nested os.environ/
  refs, so the Prime lane stays in litellm.yml where the value never
  resolves outside the proxy pod.

- guardrails, policies/policy_attachments (no TF surface; policy→DB-guardrail
  cross-source resolution unverified)
- mcp_servers (TF resource lacks extra_headers/static_headers; 4 entries need
  header forwarding; DB path uses a different ${NAME} env-var mechanism)
- hermes-agent / prime-agent TF resources (static_headers bearer values would
  land as literals in tofu state; no env resolution for DB agents)
- glm-5.3-prime TF resource + the two embeddings (TF provider ModelInfo
  exposes no reasoning_effort_levels / discoverable)
- teams / virtual keys / budgets (not currently in config)

## Decisions

- Provider: `BerriAI/litellm` v1.108.25 (tracks the deployed proxy v1.108.2
  line; registry source BerriAI/terraform-provider-litellm). Renovate bumps.
- House pattern: `crossplane.yaml` carries the Crossplane objects,
  `litellm.tf` is the single HCL source of truth, kustomize
  configMapGenerator + replacements stitch the bytes into
  `spec.forProvider.module` (source Inline). Never render outside kustomize.
- Fallbacks are config-side (router_settings in helm values), NOT
  litellm_fallback (first-apply finding, 2026-12-05): the /fallback API
  validates targets against exact model-group names, and wildcard-routed
  ids (prime/deepseek/deepseek-v4-pro) are not groups — the tofu create
  400s. The runtime fallback re-routes targets through full name
  resolution, so wildcard ids work from config. Verified against
  v1.108.2 run_async_fallback.
- State: kubernetes partial backend, `secret_suffix = "litellm"` (the app
  name, same choice as the authentik workspace), namespace litellm. The
  backend names the state Secret `tfstate-{CR-name}-{secret_suffix}`, so
  Workspace litellm → `tfstate-litellm-litellm`. Separate from
  the authentik state (`tfstate-litellm-authentik-litellm`) and the CI
  `terraform/` stack.
- Prune guard: managementPolicies [Observe, Create, Update] — a GitOps prune
  can never run tofu destroy against the live proxy config.
- Provider keys stay out of git AND state: `model_api_key` values are literal
  `os.environ/OPENAI_API_KEY`-style refs. Verified in v1.108.2 source:
  `_resolve_db_litellm_param` expands top-level `os.environ/` strings in
  DB-stored litellm_params at deployment load, reading the proxy pod env
  (litellm-secrets via environmentSecrets).
- Prime lane stays in litellm.yml (security review, 2026-12-04):
  `X-Prime-Team-ID` cannot ride `os.environ/` through the DB path (nested
  dict values are NOT expanded, only top-level strings), and a file()-read
  literal leaks conditionally into the Workspace CR status.conditions and
  namespace Warning Events on any failed apply — the BerriAI provider
  embeds the full request body in error strings and its redaction list
  covers api_key/token but not extra_headers; provider-opentofu then pipes
  tofu stderr into the CR condition and Events. The config-file loader
  expands nested os.environ/ refs at load (glm-5.3-prime proves it live),
  so the value stays an unexpanded ref everywhere except the proxy pod.
  Cost: new Prime models need a yml edit (rare) — OpenAI/Anthropic/Ollama
  churn, the actual pain, is wildcard-covered.
- Prime discovery works (verified 2026-12-05, unauthenticated): Prime
  serves its catalog at BOTH https://api.pinference.ai/v1/models and
  /api/v1/models (140 models, OpenAI list shape). The OpenAI discovery
  client reconstructs scheme://host:port/v1/models from the deployment
  api_base (path dropped), so the `prime/*` wildcard + check_provider_endpoint
  lists the catalog under `prime/<id>` with zero manual entries. glm-5.3-prime
  stays explicit per operator (kagent + mecatl pin it; model_info gap).
- Consumer id mapping for the dropped explicit Prime entries (catalog
  verified 2026-12-05):
  - `kimi-k3-prime` -> `prime/moonshotai/kimi-k3` (hermes hard alias +
    fallback_providers + curated list; prime-agent settings.json + README)
  - `llama3.1-8b-prime` -> `prime/qwen/qwen3.5-9b-fast` (hermes smol alias +
    8 auxiliary lanes + curated list). The underlying
    meta-llama/llama-3.1-8b-instruct is RETIRED from the Prime catalog
    (absent from the 140-model list), so the old lane was already dead
    upstream; qwen3.5-9b-fast is the small/fast replacement (multimodal:
    text/image/video input, 262K context — catalog-verified; operator may
    swap — one-line change)
  - fallback targets `deepseek-v4-prime`/`kimi-k3-prime` ->
    `prime/deepseek/deepseek-v4-pro` / `prime/moonshotai/kimi-k3` in
    litellm.tf
  - `qwen3.8-prime` -> dropped entirely, nothing consumes it; resolves
    docs/issues/litellm-qwen38-prime-drift.md (upstream qwen/qwen3.8-max
    also absent from the catalog — the hourly-404 issue's own finding),
    which is DELETED per the issues README delete-on-ship convention
    (acceptance arm "entry is gone from litellm.yml" met by this diff;
    precedents d99c02912, 75709cd3a)
  - `prime-agent/agent/extensions/litellm/index.ts` DEFAULT_MODEL_ID ->
    `prime/moonshotai/kimi-k3` (live consumer the mapping initially
    missed: /litellm-refresh switches to it after login and silently
    falls back to the first catalog entry if absent)
- Master key: ProviderConfig materializes `litellm-master-key` from Secret
  litellm-secrets key master-key (same vault item the HelmRelease consumes).
- Wildcards: `litellm_model` builds `litellm_params.model` as
  `custom_llm_provider/base_model`, so base_model `"*"` yields e.g.
  `openai/*`. Public names: `openai/*`, `anthropic/*`, `ollama/*` (over
  openai-compatible Ollama base), `prime/*`. Configured model groups always
  beat wildcard patterns, so kept-name explicit entries win where they
  overlap.
- Fallbacks: the v1.108.2 `/fallback` API REJECTS writes for config-owned
  keys (`_reject_config_owned_rules`), so `router_settings.fallbacks` must be
  removed from helm values in the same change that creates
  `litellm_fallback`.
- `check_provider_endpoint: true` (proxy_config.litellm_settings in helm
  values): makes `/v1/models` list live provider catalogs for wildcard
  deployments, using each deployment's own credentials. Verified present in
  v1.108.2 (`litellm.check_provider_endpoint` in utils.py, OpenAI/Anthropic
  discover_models).
- Name-compat audit (repo-wide grep): hermes-agent (kimi-k3-prime,
  llama3.1-8b-prime), pyrit (qwen3.5-abliterated-medium), kagent + mecatl
  (glm-5.3-prime) all pin names that keep existing (explicit TF resources or
  yml stragglers). No repo consumer pins the bare names that become
  wildcard-prefixed (gpt-5, `claude-*`, llama3.2, `qwen3.5-*`...). Open WebUI
  pickers will show the new prefixed ids — accepted.
- Provider endpoints all verified present in the v1.108.2 API:
  /model/new, /fallback CRUD, /search_tools CRUD, /v1/agents CRUD.

## Steps

- [x] `litellm.tf` (new) — see file spec below
- [x] `crossplane.yaml` — append litellm ProviderConfig + Workspace
- [x] `kustomization.yaml` — configMapGenerator litellm-module +
      replacements rule into Workspace litellm
- [x] `litellm.yml` — shrink model_list to 3 stragglers + Prime lane,
      drop search_tools, drop 8 kagent agents
- [x] `helmrelease.yaml` — drop router_settings.fallbacks, add
      check_provider_endpoint
- [x] `README.md` — model-config-split section (operator ruling 2026-12-05:
      tofu-managed half + yml stragglers, 3-6 lines)
- [x] Validate: kustomize build + stitch byte-identity, tofu fmt/validate,
      yamllint, prettier, gitleaks
- [x] Slice 2: drop the 4 explicit Prime entries from litellm.yml
- [x] Slice 2: repoint litellm.tf fallback_models to wildcard ids
- [x] Slice 2: repoint hermes-agent config.yaml (hard/smol/aux/curated) and
      prime-agent settings.json + README to wildcard ids
- [x] Slice 2: resolve docs/issues/litellm-qwen38-prime-drift.md per the
      issues README convention
- [x] Slice 2: re-run the full feedback loop

## litellm.tf spec

Header comment: pair contract with crossplane.yaml + kustomization stitch
(same shape as authentik.tf's header, adapted).

```hcl
terraform {
  required_providers {
    litellm = {
      # registry.terraform.io, NOT the un-prefixed form: registry.opentofu.org
      # does not mirror berriai/litellm (404; the authentik provider IS
      # mirrored there, which is why authentik.tf works un-prefixed). Live-
      # verified with tofu init on v1.108.25.
      source  = "registry.terraform.io/BerriAI/litellm"
      version = "1.108.25"
    }
  }
  backend "kubernetes" {} # partial: args come from ProviderConfig backendFile
}

provider "litellm" {
  api_base = "http://litellm.litellm.svc.cluster.local:4000"
  api_key  = trimspace(file("litellm-master-key"))
}
```

Wildcards (4 resources, comments explaining each):

- `litellm_model.openai_wildcard`: model_name `openai/*`,
  custom_llm_provider "openai", base_model `*`,
  model_api_key "os.environ/OPENAI_API_KEY"
- `litellm_model.anthropic_wildcard`: model_name `anthropic/*`,
  custom_llm_provider "anthropic", base_model `*`,
  model_api_key "os.environ/ANTHROPIC_API_KEY"
- `litellm_model.ollama_wildcard`: model_name `ollama/*`,
  custom_llm_provider "openai", base_model `*`,
  model_api_base "os.environ/OLLAMA_OPENAI_API_BASE"
  Abliterated trio (parity with current main after fefbbe59b — the ollama_chat
  stanza in an earlier draft of this plan was written from a stale checkout):

- `litellm_model.qwen3_5_abliterated_small`: model_name
  "qwen3.5-abliterated-small", custom_llm_provider "openai", base_model
  "huihui_ai/qwen3.5-abliterated:4b-Claude", model_api_base
  "os.environ/OLLAMA_OPENAI_API_BASE"
- `..._medium`: "qwen3.5-abliterated-medium",
  "huihui_ai/qwen3.5-abliterated:9b-Claude"
- `..._large`: "qwen3.5-abliterated-large",
  "huihui_ai/qwen3.5-abliterated:27b-Claude"

Comment for the trio: openai/ path + OLLAMA_OPENAI_API_BASE, NOT ollama_chat
— prime-agent sends `store: true` on every chat-completions request and
ollama_chat's param whitelist cannot carry it (UnsupportedParamsError hard
400); huihui_ai/... namespaced ids pass intact through openai/ on v1.108.2
(fefbbe59b evidence).

- `litellm_model.inference_sim`: model_name "inference-sim",
  custom_llm_provider "openai", base_model "llm-d/inference-sim",
  model_api_base "http://llm-d-modelservice.llm-d.svc.cluster.local:8000/v1"

Search tool:

- `litellm_search_tool.searxng`: search_tool_name "searxng",
  litellm_params jsonencode({ search_provider = "searxng",
  api_base = "http://searxng.searxng.svc.cluster.local:8080" })

A2A agents (8 kagent cards; agent_card_params jsonencode with name/url/
protocolVersion exactly as in the yml today):

- git-agent "Git Agent", home-agent "Home Agent", homelab-agent
  "Homelab Agent", infrastructure-agent "Infrastructure Agent",
  investigator-agent "Investigator Agent", knowledge-agent
  "Knowledge Agent", media-agent "Media Agent", search-agent
  "Search Agent" — url
  `http://kagent-controller.kagent.svc.cluster.local:8083/agents/kagent/<agent-name>`,
  protocolVersion "1.0"

## crossplane.yaml additions

```yaml
---
apiVersion: opentofu.m.upbound.io/v1beta1
kind: ProviderConfig
metadata:
  name: litellm
  namespace: litellm
spec:
  credentials:
    - filename: litellm-master-key
      source: Secret
      secretRef:
        name: litellm-secrets
        namespace: litellm
        key: master-key
  backendFile: |
    secret_suffix     = "litellm"
    namespace         = "litellm"
    in_cluster_config = true
---
apiVersion: opentofu.m.upbound.io/v1beta1
kind: Workspace
metadata:
  name: litellm
  namespace: litellm
spec:
  # Prune guard (v2-native Orphan): same rationale as litellm-authentik.
  managementPolicies:
    - Observe
    - Create
    - Update
  providerConfigRef:
    kind: ProviderConfig
    name: litellm
  forProvider:
    # Inline module, stitched at kustomize build time from litellm.tf
    # (configMapGenerator litellm-module + replacements rule).
    source: Inline
    module: ""
```

Comments to include: master-key comes from the same OnePasswordItem
(litellm-secrets) the HelmRelease consumes via valuesFrom; state Secret
tfstate-litellm-litellm is deliberately separate from the authentik
workspace state (tfstate-litellm-authentik-litellm) and the CI terraform/
stack; two stacks, two states. litellm.tf + crossplane.yaml are the canonical
pair; HCL file is the single source of truth.

## kustomization.yaml additions

- configMapGenerator: `- name: litellm-module`, namespace litellm,
  files: [litellm.tf]
- replacements: source ConfigMap litellm-module fieldPath
  data.[litellm.tf] → targets Workspace litellm fieldPaths
  [spec.forProvider.module]

Mirror the authentik stitch comments (crossplane.yaml + kustomization.yaml
are the canonical pair; rendered module must stay byte-identical).

## litellm.yml shrink

model_list keeps exactly (comments preserved/adapted):

- text-embedding-3-small (openai/, os.environ/OPENAI_API_KEY)
- glm-5.3-prime (full entry incl. model_info supports_reasoning +
  reasoning_effort_levels) — kagent + mecatl pin this name; TF provider
  ModelInfo has no surface for these fields
- nomic-embed-text (ollama/, drop_params, mode embedding)
- glm-5.3-prime is the ONLY explicit Prime entry (slice 2 dropped
  qwen3.8-prime, deepseek-v4-prime, kimi-k3-prime, llama3.1-8b-prime —
  the catalog comes from discovery, consumers use `prime/<id>` wildcard
  ids; see Decisions for the mapping)
- a new `prime/*` wildcard entry: model_name `prime/*`, litellm_params
  model `openai/*`, api_base "https://api.pinference.ai/api/v1",
  api_key "os.environ/PRIME_API_KEY", extra_headers X-Prime-Team-ID
  "os.environ/PRIME_TEAM_ID" — same shape as the existing prime rows so
  the loader expands the nested ref; comment states why the lane is not
  tofu-managed

Remove: all OpenAI/Anthropic/Ollama-chat/Prime/llm-d entries now covered by
TF. Remove the whole search_tools section. agents: keep hermes-agent +
prime-agent only. Add a short header comment on model_list: dynamic half
lives in litellm.tf (tofu-managed, database badge); these three are the
config-file stragglers the TF provider cannot express.

## helmrelease.yaml edits

- router_settings: delete `fallbacks:` (keep num_retries, retry_after,
  allowed_fails, timeout). Comment: fallbacks moved to litellm_fallback in
  litellm.tf; the /fallback API rejects config-owned keys so they cannot
  coexist.
- proxy_config.litellm_settings: add `check_provider_endpoint: true`.
  Comment: /v1/models lists live provider catalogs for the tofu-created
  wildcard deployments using each deployment's own credentials.

## Feedback loop

- `kustomize build flux/manifests/04-apps/artificial-intelligence/litellm`
  renders clean
- Stitch byte-identity: extract spec.forProvider.module from the rendered
  Workspace litellm and diff against litellm.tf (must be identical)
- `tofu fmt -check -diff` on litellm.tf; `tofu init -backend=false &&
tofu validate` in the litellm dir (provider pulled from the registry)
- `yamllint` + `prettier --check` on changed YAML
- `gitleaks detect` on the worktree
- pre-commit run on changed files

## Notes

- Wildcard breadth is an accepted feature, not a gap (security review
  2026-12-04): any unrestricted key can route to any model in the
  openai/anthropic/ollama/prime catalogs, bounded by the global defaults
  (60k TPM / 600 RPM per key). Curation tool when wanted: key/team
  `models` allowlists. Per-deployment tpm/rpm caps on the wildcards were
  deliberately NOT set — one deployment carries the whole provider lane,
  so a cap there throttles all of it.
- Later-lap candidate: a dedicated revocable proxy_admin virtual key for
  the litellm workspace instead of the master key (scim-token lane
  is the repo precedent for minted integration keys).

- Cutover behavior on merge: Flux syncs the shrunk ConfigMap + Workspace;
  Crossplane applies tofu (creates DB rows) while the HelmRelease rolls
  pods. Moved model groups can be absent for a minute between pod rollout
  and tofu apply. Wildcard-prefixed names (openai/gpt-5 etc.) are new
  regardless. Merge in a quiet window.
- The tofu apply targets the LIVE proxy (master key, in-cluster service
  URL). Merging this MR mutates LiteLLM DB config. Operator merges with
  that understanding.
- Bootstrap/DR: on a fresh cluster the Workspace retries until the proxy is
  up; Crossplane backoff handles it.
- In-cluster egress: the workspace pod pulls the provider from
  registry.terraform.io (the authentik workspace pulls from
  registry.opentofu.org today). Watch the litellm Workspace conditions
  at first apply.
- Verify-after-merge (operator or next lap): /v1/models lists wildcard
  catalogs; fallback GET /fallback/glm-5.3-prime shows the chain; search
  tool + agents visible in Admin UI with database badges.
