# Changelog

## Version 0.0.93

- **Longhorn volumes no longer ship the `pasture.longhorn.io/restore`
  annotation**: pasture-operator is archived and long gone from the
  cluster, so the annotation has been inert; new volumes stop carrying
  it. Existing volumes keep theirs (metadata-only, harmless).

## Version 0.0.91

- **main-gateway and tailnet-gateway move to envoy-system**: all-in on
  Envoy Gateway; the Cilium gateway controller is retired. Chart defaults
  follow: `authentik.gateway.namespace`, `httproute.gateway.namespace`,
  and `tailnet.gateway.namespace` now default to envoy-system, and the
  tcproute/udproute template fallback namespace flips from cilium-system
  to envoy-system.

## Version 0.0.90

- **Outpost parity restored for proxy apps on the tofu lane**: the
  chart-generated authentik tofu module now declares the per-app
  outpost (service-connection lookup + `authentik_outpost` with the full
  retired-blueprint config: parentRefs main-gateway always, tailnet when
  `tailnet.enabled`; the outpost provisions its own HTTPRoute, and
  ExternalDNS reads the route hostname for DNS). 0.0.88 dropped the
  outpost when it retired the blueprint lane, so born-tofu apps
  (cyberchef, omni-tools) were unreachable: no outpost -> no
  auto-created HTTPRoute -> no DNS record -> hostnames NXDOMAIN. The
  flipped apps' live blueprint-era outposts are untouched by this
  release (their tofu state simply gains an outpost resource that
  plans a CREATE; adopt it with `authentik.outpostAdopt` first, see
  below).
- **New values key `authentik.outpostAdopt`** (proxy mode only, default
  false); a transient wave key, deliberately separate from the
  varmap-era `var.adoption` machinery (no varmap key, no uuid in git,
  two-way validation untouched): true renders the generated module's
  outpost import ARMED so the next crossplane apply imports the app's
  live blueprint-era outpost into tofu state (an armed render resolves
  the baked outpost name through a `data "authentik_outpost"` lookup;
  outposts import by UUID, never by name); false renders the import
  inert and the outpost resource plans a plain CREATE. The W3 wave MR
  sets it true per flipped app; the cleanup MR flips it back once the
  imports land. The render fails loudly when the key is set on an
  oidc/bookmark app.

## Version 0.0.89

- **The chart-generated authentik tofu module now gates the application
  import like every other import**: it rides the same
  `for_each = var.adoption ? toset(["g"]) : toset([])` adoption gate
  (0.0.87 shipped it UNGATED). A born-tofu app has no authentik
  application yet, so the ungated import wedged tofu on "Cannot import
  non-existent remote object" forever; nothing could create an
  application that the import itself demanded at plan time (cyberchef
  was the first net-new app to hit it). With the gate, born-tofu apps
  plan a plain CREATE for the application and the chicken-and-egg is
  broken. Flips are unaffected: steady-state flipped apps already hold
  the application in tofu state (a gated import is inert and plans zero
  drift), and at the flip gate `adoption=true` arms the slug import
  exactly as before.

## Version 0.0.88

- **authentik.managedBy default flips to `terraform`**: the blueprint lane is
  retired. The three blueprint ConfigMap templates (proxy, oidc, bookmark) are
  deleted from the chart; new apps deploy tofu-first. The tofu workspace
  template (authentik-tofu-workspace.yaml) is the only authentik lane.
  Zero-behavior-change for the 62 already-flipped apps (they rendered tofu
  docs before this; they render the same docs after; the default only
  catches apps that never declared managedBy). The two dead artifacts
  (odysseus, huntarr2) are tree-commented-out and never deploy.

## Version 0.0.87 (Latest)

- **`authentik.managedBy: terraform` rewritten to the chart-generated
  inline HCL lane; the Remote+varmap antipattern is dead**:
  `templates/authentik-tofu-workspace.yaml` now renders the same
  file-pair shape the merged exemplars use (gatus proxy MINUS the
  outpost resource; the shared tofu-owned outposts own outposts now;
  immich oidc + the `oidc-client-id` file lane; jetkvm tile), with the
  CHART generating each app's HCL from the same values the blueprint
  templates read. `source: Inline`, NO varmap key, NO module ref, NO
  chart-tag pin (the create-chart-tag first-reconcile race is gone).
  `managedBy: blueprint` (default) renders byte-identical blueprint
  ConfigMaps; zero drift for un-flipped apps.
- **Adoption machinery baked into the generated HCL**: the application
  import stays UNGATED by slug literal; every generated id (provider pk,
  binding uuids, custom-mapping pm_uuids) rides a
  `for_each = var.adoption ? toset(["g"]) : toset([])` gated import;
  plain variable-id imports are BANNED (the jetkvm blink: tofu silently
  skips an empty-id import and plans a duplicate create). Two-way
  plan-time validation fails loudly both directions. Witness ids remain
  gate-time-only (recipe §8 born-with-varmap on the live Workspace,
  cleared after the gate); never in git.
- **MISP rules embedded**: oidc `grant_types` pins the values list
  live-verbatim (new `authentik.oidc.grantTypes` key, default
  `[authorization_code, refresh_token]`; the blueprint shape); declared
  2-value stays 2-value, a live default-set row reproduces the full
  seven explicitly. `response_types` never written (not in the
  goauthentik 2026.8.0 TF schema); `token_validity` never written (dead
  attr).
- **New values keys (additive, defaults match live rows)**:
  `authentik.internalHost` (proxy compose), `authentik.accessTokenValidity`
  (proxy provider attr, default `hours=1`; always sent; the TF default
  minutes=10 would PATCH live rows),
  `authentik.oidc.grantTypes`, `authentik.oidc.clientIdFromSecret`
  (enabled/name/key; the file lane; mutually exclusive with
  `oidc.clientId`, render fails on both/neither). Dead keys on the tofu
  path documented in values.yaml (outpost shape → the shared stack;
  `oidc.clientSecret`; `oidc.tokenValidity`).
- **MERGE-TIME W0 IMPERATIVE**: komga + demo-app (the live legacy-lane
  consumers) hot-switch to the new render on their next `helm upgrade`.
  Suspend their helmreleases at merge and run the W0 retirement
  same-window (`docs/plans/authentik-chart-tofu-lane.md` §Waves):
  delete the workspace CRs (prune guard → orphan) + the module-era state
  Secrets, restart the `upbound-provider-opentofu` pod (once), re-adopt
  through the normal gate. After W0 no Remote residue exists anywhere.
- **Plan**: `docs/plans/authentik-chart-tofu-lane.md` (the lane's living
  plan, checked in with this change). Flip waves W1+ are values-only MRs
  against this lane; blueprint template deletion rides W4 (D4).

## Version 0.0.86

- **`authentik.terraform.varmap` passthrough REMOVED; the values surface is
  compose-only**: the workspace varmap is built entirely from the
  chart-composed inputs (`authentik` values; the same surface the blueprint
  templates read); the `authentik.terraform.varmap` values merge and its
  documented block in values.yaml are gone. Steady-state renders are
  byte-identical for apps that never overrode it (the passthrough was a
  no-op for them; komga: 26/26 composed, zero overrides). Adoption
  injection is a live WORKSPACE merge-patch on `spec.forProvider.varmap` at
  gate time (the OIDC adopt-gate recipe §1 step 4; kubectl patch, Flux
  suspended); never values: the komga pilot's helmrelease-values injection
  worked only because this passthrough existed, and a documented varmap
  block invites ids into git. Per-app config deltas become proper
  `authentik` values keys (the compose surface), never a raw varmap. The
  adoption-shape render gates are gone with it; the module's plan-time
  variable validation is the adoption guard (adoption requires every shape
  id; ids without adoption fail). The workspace `spec.forProvider.varmap`
  stays as the module interface: composed by the chart, patched at gates.
  Module untouched.

## Version 0.0.85

- **Custom scope-mapping adoption support (authentik-app module)**: the
  shared `terraform/modules/authentik-app` module gains
  `import_custom_scope_mapping_ids` (map: mapping name → live pm_uuid) and a
  keyed import block for `authentik_property_mapping_provider_scope.custom`
  (for_each-gated to zero instances on the empty map; blip and steady
  shapes carry no import at all, so behavior is unchanged outside adoption).
  Fixes the komga pilot's wave-1a blocker: an adopt apply for an oidc app
  with custom scope mappings planned "N to import, 1 to add" and the create
  failed HTTP 400 on the unique property-mapping name. Unblocks adoption for
  the six oidc fleet apps carrying custom mappings (komga, kavita, chaptarr,
  mealie, romm, calibre-web-automated). The map rides the same gate-time
  adoption varmap patch as the other import ids; never git; the module's
  adoption validation now fails loudly when an adopt app with a declared
  custom mapping lacks its pm_uuid, and rejects non-empty ids without
  adoption. Module-only change: zero chart template diffs (workspace ref
  self-pins to generic-app-0.0.85, landed by CI as usual).

## Version 0.0.84

- **Authentik tofu-native support (`authentik.managedBy`)**: new values knob;
  `blueprint` (default; zero behavior change for existing apps) or
  `terraform` (the fleet path). `managedBy: terraform` renders the
  provider-opentofu docs from chart templates (OnePasswordItem +
  ProviderConfig + Workspace) and suppresses the blueprint ConfigMaps. The
  values-only contract: the chart composes the module's standard inputs from
  the `authentik` values and the app's `authentik.terraform.varmap` (native
  types; booleans stay booleans, import ids are quoted strings) merges on
  top. No per-app `terraform.tf`, no module ConfigMap, no `valuesFrom`, no
  kustomization additions. proxy and oidc modes (bookmark stays blueprint
  and fails the render loudly under terraform). The Workspace pulls the
  shared root module `terraform/modules/authentik-app` via `source: Remote`
  with `remotePullPolicy: IfNotPresent`, ref-pinned to this chart's own git
  tag (`generic-app-<version>`). Known behavior: right after a chart bump
  the tag lands via CI minutes after merge, so the first workspace
  reconcile fails once (`pathspec ... did not match`) and self-heals on the
  next poll; one transient ReconcileError cycle per chart bump is expected.
  The Workspace renders `managementPolicies: [Observe, Create, Update]`:
  crossplane v2 removed `deletionPolicy`, so excluding the Delete action is
  the v2-native orphan; a GitOps prune of the Workspace object can never
  run tofu destroy on the live Authentik stack.

## Version 0.0.83

- **SMB mount options**: SMB volumes now default `spec.mountOptions` to
  `vers=3.0,uid=1000,noperm` (per-volume `mountOptions` list overrides for
  that volume). SMB3.1.1 POSIX negotiation makes `chmod(2)` fail with EPERM
  on CIFS shares, which broke RomM's RA hash cache and any atomic write;
  `vers=3.0` drops the negotiation, `uid` aligns client-side file ownership
  with the container user so the VFS owner check passes, and `noperm` leaves
  permission decisions to the server (the SMB session user is the real gate).
  Applies to all SMB volumes on their next pod re-stage; live mounts are
  untouched until then. (The template/values change itself landed under
  0.0.82 content; this release pins it.)

## Version 0.0.81

- **Fix launch URL attr**: the Application entry in the proxy and OIDC
  templates wrote `launch_url`, a read-only serializer field that
  Authentik silently ignores on blueprint import. Tiles only worked
  via the provider-URL fallback, which also meant `ssoLaunchUrl` from
  0.0.80 had no effect. Both templates now write `meta_launch_url`
  (the actual model field; bookmark mode already did). Visible
  behavior is unchanged for apps that don't set `ssoLaunchUrl`.

## Version 0.0.80 (Latest)

- **Authentik SSO launch URLs**: new optional `authentik.ssoLaunchUrl` value
  (default empty = the app's `externalHost`). When set, the Application
  `launch_url` / `meta_launch_url` in all three blueprint modes (proxy, OIDC,
  bookmark) deep-links the library tile to the app's direct SSO entrypoint
  instead of its own login page. Apps that don't set it render unchanged.
- **Template rename**: `templates/authentik-blueprint.yaml` ->
  `templates/authentik-proxy-blueprint.yaml` (it renders only proxy mode);
  frees the generic `authentik-blueprint.yaml` name for a future consolidated
  template. Pure rename - rendered output is unchanged.

## Version 0.0.79

- **Kopia backup values**: Optional top-level `backup:` block (default
  `enabled: false`) renders a kopiur `SnapshotPolicy` + `SnapshotSchedule`
  for the app's Longhorn volumes. `volumes` selects Longhorn volume names
  (empty = all); GFS retention defaults to keepDaily 7 / keepWeekly 4; the
  nightly window defaults to `H 2 * * *` with 30m jitter. The mover inherits
  the app's securityContext (`pvcConsumer`), so owner-only files are readable.
  Requires the app namespace to carry the ClusterRepository's
  `backup.apocrathia.com/repo` label (namespaces are app-owned).

## Version 0.0.78

- **Authentik app-access bindings**: the chart's blueprints (proxy, OIDC,
  bookmark) now render an `admins` group binding (order 10) whenever
  `authentik.enabled` is true, plus a `users` group binding (order 20) when
  `authentik.shared` is true. The jellyfin + demo-app guinea-pig access
  blueprints are retired; their bindings persist through the swap (blueprints
  upsert by target + group identifiers and never garbage-collect).

## Version 0.0.77

- **OIDC provider grant types**: OAuth2/OIDC blueprints set `grant_types` to
  `authorization_code` and `refresh_token` on the Authentik oauth2provider
  entry (required for Authentik 2026.5+ token exchange).

## Version 0.0.76

- **Gatus default on**: `gatus.enabled` now defaults to `true`. ClusterIP
  Service annotations are stamped unless a release sets `enabled: false`.
  Set `path:` (or `url:`) when the app's health check is not `/`. Opt out
  Jobs-ish / no-HTTP / noisy workloads explicitly.

## Version 0.0.75

- **Gatus uptime probe values**: Optional top-level `gatus:` block (default
  `enabled: false`) stamps `gatus.home-operations.com/*` annotations on the
  ClusterIP Service for [gatus-sidecar](https://github.com/home-operations/gatus-sidecar).
  Defaults to an in-cluster HTTP URL and `[STATUS] == 200`. Overrides for
  `group`, `url`, `path`, `interval`, `conditions`, plus an `endpoint` merge
  escape hatch. Template guards use `kindIs` / `hasKey` / non-empty string
  checks so missing blocks, bad types, and empty defaults stay quiet.

## Version 0.0.74

- **Falsy numeric and boolean defaults (`hasKey`)**: Several fields used `| default`, which treats `0` and `false` as empty in Go templates.
  - Pod `fsGroup: 0` was rendered as `1000` (e.g. Firecrawl Postgres, Hashtopolis MySQL on fresh Longhorn volumes).
  - `app.replicas: 0` was rendered as `2`.
  - Longhorn `numberOfReplicas: 0` (per-volume or chart default) was replaced by the next default.
  - Sidecar `runAsUser: 0` without `securityContext.runAsUser` fell back to `1000` instead of inheriting the app or sidecar value.
  - Authentik `openInNewTab: false`, `authentikHostInsecure: false`, and OIDC `includeClaimsInIdToken: false` were rendered as `true` when omitted from values was not the issue; explicit `false` was.
  - `interceptHeaderAuth: false` was already safe (`default false`) but aligned to `hasKey` for consistency.

## Version 0.0.73

- **`hasKey` for boolean securityContext fields on initContainers and sidecars**: Truthy gates (`{{- if .X.Y }}`) on `readOnlyRootFilesystem`, `allowPrivilegeEscalation`, and `runAsNonRoot` silently dropped explicit `false` values because Go templates treat `false` as falsy. Switched to `hasKey` so explicit `false` is rendered. Also fixes `postgres.affinity.enablePodAntiAffinity` (CNPG default is `true`, so consumers couldn't actually disable pod anti-affinity). User-visible impact: consumer helmreleases that set `allowPrivilegeEscalation: false` on init containers (gluetun, install scripts, etc.) or `runAsNonRoot: false` / `readOnlyRootFilesystem: false` on sidecars will now actually emit those fields. Most affected: init containers that need `allowPrivilegeEscalation: false`; K8s default is `true`, so the bug left them able to escalate.

## Version 0.0.72

- **`stdin` and `tty` passthroughs on main container and sidecars**: Added optional `app.container.stdin`/`app.container.tty` and per-sidecar `stdin`/`tty` fields. Renders the corresponding container spec fields when set, omitted otherwise. Enables CLI-as-server patterns where the workload reads from stdin and exits on EOF (e.g., DuckDB's `start_ui_server()`, which dies when the duckdb CLI's stdin closes). Strictly additive; no behavior change for existing releases.

## Version 0.0.71

- **Nil-safe optional blocks (`helm upgrade --reuse-values`)**: `tcproute`, `udproute`, and `loadbalancer` templates guard with `| default dict` (and `default list` for route slices) so missing keys do not nil-dereference when the live release predates those values blocks.

## Version 0.0.70

- **Longhorn default replica count**: Chart default for `storage.longhorn.numberOfReplicas` is **2** again (was 1), aligned with cluster Longhorn `defaultReplicaCount` / StorageClass. Releases that set `numberOfReplicas: 1` per volume still override and stay single-replica until changed.

## Version 0.0.69

- **SMB `createSubDir`**: Optional per-volume `createSubDir` on `storage.smb.volumes[]` is passed through to the SMB CSI driver `volumeAttributes` (e.g. `"true"`) so the `subDir` path can be created on the share when missing. Documented in README and `values.yaml` example.

## Version 0.0.68

- **Cilium IP pool API version**: Updated `CiliumLoadBalancerIPPool` manifests and template output to use `cilium.io/v2` instead of the deprecated `cilium.io/v2alpha1`.

## Version 0.0.67

- **HTTPRoute parent Gateway**: Documented `httproute.gateway` (`name`, `namespace`, `sectionName`) for attaching routes to a non-default Gateway (e.g. a dedicated Gateway with its own LoadBalancer IP).

## Version 0.0.66

- **Longhorn default replica count**: Chart default for `storage.longhorn.numberOfReplicas` is now **1** (was 2), matching a cluster-wide Longhorn `defaultReplicaCount` of 1. Set `numberOfReplicas: 2` on releases or per-volume for HA-critical workloads.

## Version 0.0.65

- **Longhorn volume replica count**: Exposed `storage.longhorn.numberOfReplicas` as an explicit chart value (default: 2). Per-volume `numberOfReplicas` override also supported for mixed-redundancy setups.

## Version 0.0.64

- **Secret volume support for main container**: Added `app.volumes.secret` alongside existing `emptyDir` and `configMap` volume types
  - Mount Kubernetes Secrets directly into the main application container
  - Supports `name`, `mountPath`, `secretName`, `subPath`, and `readOnly`
  - Uses `.secretName | default .name` for the volume source, matching the `configMap` pattern
  - Integrated into the volume deduplication strategy; no duplicate volumes across containers

## Version 0.0.63

- **Pod and sidecar runAsUser/runAsGroup**: Use `hasKey` for pod-level and sidecar `runAsUser`/`runAsGroup` so explicit `0` (root) is rendered. Previously `| default 1000` treated `0` as empty in Go templates and replaced it with 1000.

## Version 0.0.62

- **Container securityContext.runAsNonRoot**: Use `hasKey` so `runAsNonRoot: false` is rendered when set (e.g. init containers that run as root). Previously the template only emitted the field when the value was truthy, so explicit `false` was dropped.

## Version 0.0.61

- **Secret volume support for initContainers and sidecars**: Added `volumes.secret` alongside existing `emptyDir` and `configMap` volume types
  - Mount Kubernetes Secrets (e.g. TLS certs from cert-manager) directly into init containers and sidecar containers
  - Supports `name`, `mountPath`, `secretName`, `subPath`, and `readOnly`
  - Integrated into the volume deduplication strategy; no duplicate volumes across containers

## Version 0.0.60

- **Authentik bookmark mode**: Added `authentik.mode: "bookmark"` for dashboard-only entries with no auth provider or outpost
  - Creates an `authentik_core.application` with `meta_launch_url`; shows up in the authentik dashboard as a clickable link
  - Supports `metaDescription` and `metaPublisher` for richer dashboard entries
  - Replaces the need to hand-roll blueprint ConfigMaps in kustomization.yaml (as Plex was doing)
  - No deployment, service, or routing behavior changes; bookmark mode only affects the authentik blueprint

## Version 0.0.59

- **Fixed DNS config option values rendered as numbers instead of strings**: Kubernetes requires `dnsConfig.options[].value` to be a string, but the template output bare values causing `cannot unmarshal number into Go struct field` errors
  - **Fix**: Added `| quote` to the dnsConfig options value in the deployment template
  - **Impact**: `ndots` and other numeric DNS options now deploy correctly

## Version 0.0.58

- **Added DNS Configuration Support**: Added support for configuring pod DNS settings via `app.dnsConfig`
  - **New Configuration**: `app.dnsConfig` supports `nameservers`, `searches`, and `options`
  - **Use Case**: Useful for applications that need custom DNS settings, such as setting `ndots` to improve external domain resolution
  - **Template Updates**: Added `dnsConfig` block to deployment template that conditionally renders based on values
  - **Documentation**: Added DNS configuration examples to README and values.yaml

## Version 0.0.57

- **Removed Tmpfs Abstraction**: Removed `tmpfs` volume type from chart API - use `emptyDir` with `medium: Memory` instead
  - **Rationale**: Kubernetes doesn't support `tmpfs` as a volume type, so we shouldn't pretend it does
  - **Change**: `app.volumes.tmpfs` removed - use `app.volumes.emptyDir` with `medium: Memory` for RAM-based storage
  - **Breaking Change**: Existing configurations using `tmpfs` must be migrated to `emptyDir` with `medium: Memory`
  - **Template Updates**: `emptyDir` volumes now support `medium` and `sizeLimit` options directly
  - **Documentation**: Updated README and examples to use `emptyDir` with `medium` option

## Version 0.0.56

- **Fixed Tmpfs Volume Implementation**: Fixed tmpfs volumes to use proper Kubernetes `emptyDir` volumes instead of invalid `tmpfs` type
  - **Problem Solved**: The chart was generating invalid Kubernetes YAML with `tmpfs:` volume type, which Kubernetes doesn't support
  - **Solution**: Tmpfs volumes are now converted to `emptyDir` volumes with `medium: Memory` for RAM-based storage
  - **New Configuration Options**:
    - `medium` - Set to `Memory` for tmpfs (RAM-based) or omit for filesystem (default)
    - `sizeLimit` - Size limit can be set directly (e.g., `"2Gi"`) or parsed from legacy `options` string
  - **Backward Compatible**: Existing configurations using `options` string format continue to work - `size=` values are automatically parsed as `sizeLimit`
  - **Template Updates**: Updated `deployment.yaml` to properly convert tmpfs volumes to emptyDir with configurable medium
  - **Consistency**: Uses `hasKey` pattern for optional field checks, consistent with rest of template

## Version 0.0.55

- **Changed Longhorn Volume Replica Default**: Reduced default replica count from 3 to 2 for better storage efficiency
  - **Storage Optimization**: Reduces storage overhead by 33% (2 replicas instead of 3)
  - **Template Update**: Updated `storage-longhorn.yaml` template to use 2 as the default replica count
  - **Rationale**: With daily backups to NAS, 2 replicas provides sufficient redundancy while conserving cluster storage
  - **Reverts 0.0.47**: Returns to the original default of 2 replicas
  - **Backward Compatible**: Existing deployments with explicit `numberOfReplicas` configuration are unaffected

## Version 0.0.54

- **NEW: LoadBalancer Service Labels**: Added support for custom labels on LoadBalancer services
  - **Configuration**: Define custom labels via `loadbalancer.labels` to add to the LoadBalancer service metadata
  - **Use Case**: Enables Cilium IP pool selection via label selectors (e.g., `apocrathia.com/ingest: "true"`)
  - **Shared IP Support**: Multiple services can share the same LoadBalancer IP by using matching labels with a `CiliumLoadBalancerIPPool`
  - **Template Update**: Updated `service-loadbalancer.yaml` to include optional custom labels
  - **Backward Compatible**: Defaults to empty object, no impact on existing deployments

## Version 0.0.53

- **Fixed Numeric Zero Value Handling**: Fixed template bug where `0` values were treated as falsy and omitted from rendered output
  - **Problem Solved**: Setting `runAsUser: 0`, `runAsGroup: 0`, or `initialDelaySeconds: 0` had no effect because Go templates treat `0` as falsy, causing `{{- if .value }}` conditionals to skip the field entirely
  - **Template Fix**: Replaced direct value checks with `hasKey` checks for numeric fields that can legitimately be `0`
  - **Fields Fixed**:
    - InitContainers: `securityContext.runAsUser`, `securityContext.runAsGroup`
    - Sidecars: `securityContext.runAsUser`
    - Health probes (main + sidecars): `initialDelaySeconds`, `periodSeconds`, `timeoutSeconds`, `failureThreshold`, `successThreshold`
  - **Impact**: Containers running as root (`runAsUser: 0`) now render correctly instead of being silently dropped
  - **Backward Compatible**: No changes required to existing deployments - only affects deployments using `0` values

## Version 0.0.52

- **Reverted Authentik Proxy Timeout Configuration**: Removed HTTPRoute timeout patches from authentik blueprints
  - **Issue**: Timeout JSON patches were breaking authentik HTTPRoute creation
  - **Removed**: `authentik.timeouts.request` and `authentik.timeouts.backendRequest` configuration
  - **Backward Compatible**: Existing deployments continue working without timeout patches

## Version 0.0.51

- **NEW: Authentik Proxy Timeout Configuration**: Added HTTPRoute timeout configuration for authentik proxy outposts
  - **Timeout Control**: Configure request and backend request timeouts via `authentik.timeouts.request` and `authentik.timeouts.backendRequest`
  - **Connection Stability**: Prevents authentik proxy from closing connections prematurely during long-running requests
  - **Gateway API Integration**: Uses `kubernetes_json_patches` to configure timeouts on HTTPRoutes created by authentik outposts
  - **Default Values**: Defaults to `request: 5m` and `backendRequest: 2m` for reasonable timeout behavior
  - **Configurable**: Override per-app or use chart defaults
  - **Proxy Mode Only**: Only applies when `authentik.mode: "proxy"` (outpost-managed HTTPRoutes)
  - **Backward Compatible**: Existing deployments automatically get timeout configuration on next reconciliation

## Version 0.0.50

- **Enhanced OIDC Provider Mode**: Extended OAuth2/OpenID Connect support with additional configuration options
  - **Token Validity**: Added `authentik.oidc.tokenValidity` for apps requiring explicit token validity (e.g., Mealie, RomM)
  - **Application Metadata**: Added `authentik.metaDescription` and `authentik.metaPublisher` for Authentik dashboard
  - **Custom Scope Mappings**: Added `authentik.oidc.customScopeMappings` for apps requiring modified claim expressions
    - Define app-specific scope mappings with custom expressions (e.g., `email_verified: True`)
    - Automatically replaces standard scopes when custom mapping shares the same scope name
    - References custom mappings by name instead of scope_name
  - **Migration Ready**: Enables migration of Komga, Mealie, and RomM to chart-managed OIDC blueprints

## Version 0.0.49

- **Security: Disable SA Token Mounting in Authentik Outposts**: Added `kubernetes_json_patches` to outpost config
  - **Outpost Hardening**: Authentik proxy outposts no longer mount Kubernetes API tokens
  - **Uses Native Config**: Leverages authentik's `kubernetes_json_patches` to inject `automountServiceAccountToken: false`
  - **No API Access Needed**: Proxy outposts only communicate with authentik server over HTTP, not the K8s API
  - **Policy Compliance**: Resolves ~41 additional violations of `audit-automount-sa-token` Kyverno policy for generic-app outposts
  - **Combined with 0.0.48**: Together, these changes secure both the app deployment AND its authentik outpost

## Version 0.0.48

- **Security: Disable ServiceAccount Token Mounting by Default**: Added `automountServiceAccountToken: false` to pod spec
  - **Security Best Practice**: Pods no longer mount Kubernetes API tokens unless explicitly needed
  - **Policy Compliance**: Resolves ~74 violations of `audit-automount-sa-token` Kyverno policy across all generic-app deployments
  - **Configurable Override**: Set `app.automountServiceAccountToken: true` if your app legitimately needs Kubernetes API access
  - **Backward Compatible**: Existing deployments automatically become more secure upon next reconciliation
  - **References**: [CIS Kubernetes Benchmark 5.1.6](https://www.cisecurity.org/benchmark/kubernetes), [Kyverno Policy](https://kyverno.io/policies/pod-security/baseline/disallow-auto-mount-service-account-token/)

## Version 0.0.47

- **Changed Longhorn Volume Replica Default**: Updated default replica count from 2 to 3 for better data redundancy
  - **Default Behavior**: All Longhorn volumes now default to 3 replicas when `storage.longhorn.numberOfReplicas` is not specified
  - **Template Update**: Updated `storage-longhorn.yaml` template to use 3 as the default replica count
  - **High Availability**: Matches Longhorn's recommended configuration for production workloads
  - **Backward Compatible**: Existing deployments with explicit `numberOfReplicas` configuration are unaffected
  - **Migration**: Existing volumes created with 2 replicas will continue to use 2 replicas until explicitly updated

## Version 0.0.46

- **NEW: OIDC Provider Mode for Authentik**: Added OAuth2/OpenID Connect provider support alongside existing proxy mode
  - **Mode Selection**: New `authentik.mode` setting - `"proxy"` (default, backward compatible) or `"oidc"`
  - **Proxy Mode**: Existing behavior unchanged - creates proxy provider + outpost for network-layer authentication
  - **OIDC Mode**: Creates OAuth2 provider for apps with native OIDC/OAuth support
    - Use with `httproute.enabled: true` for routing (no outpost needed)
    - Configurable redirect URIs, scopes, token validity
    - Optional pre-defined client credentials for GitOps workflows
  - **New Values**:
    - `authentik.mode`: Provider mode selection
    - `authentik.oidc.redirectUris`: OAuth callback URLs
    - `authentik.oidc.scopes`: Token scopes (default: openid, email, profile)
    - `authentik.oidc.clientType`: "confidential" or "public"
    - `authentik.oidc.subMode`: Subject claim mode
    - `authentik.oidc.signingKey`: JWT signing key
    - `authentik.oidc.accessCodeValidity`, `accessTokenValidity`, `refreshTokenValidity`: Token lifetimes
    - `authentik.oidc.clientId`, `clientSecret`: Optional pre-defined credentials
  - **Use Case**: Apps like Immich, Grafana, Recommendarr that support OAuth/OIDC natively
  - **Backward Compatible**: Existing deployments with `authentik.enabled: true` continue using proxy mode

## Version 0.0.45

- **NEW: Pod Annotations Support**: Added `app.podAnnotations` configuration for adding custom annotations to pod templates
  - **OpenTelemetry Integration**: Enables OpenTelemetry auto-instrumentation via pod annotations
  - **Template Enhancement**: Added annotations block to deployment pod template metadata
  - **Flexible Configuration**: Any key-value pairs can be added as pod annotations
  - **Use Case**: Perfect for OTel auto-instrumentation (`instrumentation.opentelemetry.io/inject-python: "otel-system/python"`)
  - **Backward Compatible**: Defaults to empty object, no impact on existing deployments

## Version 0.0.44

- **NEW: Pasture-Operator Restore Annotation**: Added automatic restore annotation to Longhorn volumes
  - **Restore Support**: All Longhorn volumes created by the chart now include `pasture.longhorn.io/restore: "true"` annotation
  - **Automatic Restore**: Enables pasture-operator to automatically restore volumes from backups when available
  - **Template Enhancement**: Annotation automatically applied to all Longhorn Volume resources in `storage-longhorn.yaml`
  - **Zero Configuration**: No values.yaml configuration required - annotation is always applied
  - **Backward Compatible**: Existing deployments automatically benefit from restore functionality

## Version 0.0.43

- **Fixed Boolean Security Context Overrides**: Fixed template bug where `false` values for security context booleans were ignored
  - **Problem Solved**: Setting `readOnlyRootFilesystem: false` or `runAsNonRoot: false` had no effect because Go templates treat `false` as "empty", causing `| default true` to always return `true`
  - **Template Fix**: Replaced `| default true` pattern with `hasKey` checks for `readOnlyRootFilesystem` and `runAsNonRoot` in deployment template
  - **Impact**: Containers that require writable filesystems (e.g., PostgreSQL, Playwright) can now properly disable read-only root filesystem
  - **Backward Compatible**: Defaults remain `true` when not explicitly set

## Version 0.0.42

- **NEW: PostgreSQL Resource Limits Support**: Added resource requests and limits configuration for PostgreSQL pods
  - **Resource Configuration**: Configure CPU and memory requests/limits for PostgreSQL pods via `postgres.resources`
  - **OOM Prevention**: Prevents OOM kills by giving PostgreSQL pods memory guarantees and limits
  - **Template Enhancement**: Updated `postgres.yaml` template to support resource configuration in CloudNativePG Cluster spec
  - **Optional Configuration**: Resources are optional - existing deployments without resource limits continue to work
  - **Best Practice**: Recommended for production workloads to ensure stable database performance and prevent unexpected pod terminations
  - **Documentation**: Added resource configuration examples and values reference table entry

## Version 0.0.41

- **Fixed Volume Deduplication**: Fixes duplicate volume errors across all container types
  - **Problem Solved**: Duplicate volume definitions when multiple containers (main, initContainers, sidecars) reference the same configMap or emptyDir
  - **Deduplication**: Uses a dict to track ALL created volumes across all sources - first occurrence wins
  - **Cross-Container Safe**: Multiple initContainers, sidecars, or any combination can reference the same volume name without conflicts
  - **emptyDir Support**: Deduplicates emptyDir volumes (not just configMaps)
  - **Backward Compatible**: Existing deployments continue to work unchanged
  - **Cleaner Pattern**: Define a volume once in any location and mount it from multiple containers without conflicts

## Version 0.0.40

- **Fixed PostgreSQL Storage Conflict with CloudNativePG**: Removed `postgres-storage.yaml` template that was creating conflicting PVCs
  - **Problem Solved**: Template was creating a PVC named `{app-name}-postgres-data` when postgres was enabled with longhorn storage, but CloudNativePG manages its own PVCs (e.g., `{app-name}-postgres-1`)
  - **Root Cause**: The postgres-storage template was meant to pre-create Longhorn volumes, but CNPG doesn't need or use manually created PVCs - it creates and manages its own storage
  - **Template Removed**: Deleted `postgres-storage.yaml` template entirely since CNPG handles all storage management
  - **Impact**: HelmReleases using postgres with CNPG will no longer have PVC conflicts or stuck upgrades
  - **Backward Compatible**: No changes required to existing deployments - CNPG continues to manage its own storage as before

## Version 0.0.39

- **CRITICAL: Fixed Nil Pointer Error in Longhorn Storage Templates**: Resolved template error when `storage.longhorn.numberOfReplicas` is not explicitly set
  - **Problem Solved**: Template was attempting to access `$.Values.storage.longhorn.numberOfReplicas` without checking if `storage.longhorn` exists, causing "nil pointer evaluating interface {}.storage" errors
  - **Template Fix**: Updated `storage-longhorn.yaml` and `postgres-storage.yaml` to safely check for `storage.longhorn` existence before accessing `numberOfReplicas`
  - **Default Behavior**: Maintains default of 2 replicas when `numberOfReplicas` is not specified
  - **Backward Compatible**: No changes required to existing deployments - this only fixes the template error
  - **Impact**: All HelmReleases using Longhorn storage now render correctly, even when `numberOfReplicas` is not explicitly configured

## Version 0.0.38

- **NEW: Longhorn Volume Replica Configuration**: Added `storage.longhorn.numberOfReplicas` configuration option
  - **Replica Control**: Configure the number of replicas for Longhorn volumes (default: 2)
  - **High Availability**: Increase replicas for better data redundancy and availability
  - **Resource Optimization**: Decrease replicas for storage-constrained environments
  - **Template Integration**: Automatically applied to all Longhorn volumes created by the chart
  - **Backward Compatible**: Defaults to 2 replicas, matching Longhorn's default behavior
  - **Documentation**: Added to values reference table and example configuration

## Version 0.0.37

- **NEW: PostgreSQL Database Support**: Added optional PostgreSQL database deployment using CloudNativePG (CNPG)
  - **Database Integration**: Enable PostgreSQL clusters directly in the chart with `postgres.enabled: true`
  - **CloudNativePG Operator**: Uses CNPG for Kubernetes-native PostgreSQL management with enterprise-grade features
  - **Named Storage Volumes**: Pre-creates Longhorn volumes with meaningful names (`{app-name}-postgres-data`) for better visibility in Longhorn UI
  - **Automatic Services**: CNPG automatically creates read-write and read-only services for database connections
  - **Service Patterns**: Applications connect via `{app-name}-postgres-rw.{namespace}.svc.cluster.local` (read-write) or `{app-name}-postgres-ro.{namespace}.svc.cluster.local` (read-only)
  - **Secret Integration**: Uses same 1Password secrets as the application (`{app-name}-secrets`) with `username` and `password` keys
  - **Configurable Parameters**: Full PostgreSQL configuration parameter support (max_connections, logging, etc.)
  - **Pod Anti-Affinity**: Configurable pod anti-affinity for better performance and high availability
  - **Monitoring Support**: Optional PodMonitor integration for Prometheus metrics (follows CNPG v1.27+ best practices, does not use deprecated `enablePodMonitor`)
  - **Backward Compatible**: Disabled by default, no impact on existing deployments
  - **Documentation**: Connection examples and configuration patterns

## Version 0.0.36

- **CRITICAL: Fixed PersistentVolume Namespace Issue**: Removed invalid namespace field from PersistentVolume metadata
  - **Problem Solved**: PersistentVolumes are cluster-scoped resources and cannot have a namespace field, causing Helm to silently fail creating PVs and PVCs
  - **Impact**: Longhorn volumes were being created but PVs and PVCs were not, preventing pods from mounting storage
  - **Template Fix**: Removed `namespace` field from PersistentVolume metadata in `storage-longhorn.yaml` template
  - **Backward Compatible**: No changes required to existing deployments - this only affects new volume creation
  - **Result**: Helm now successfully creates PersistentVolumes and PersistentVolumeClaims for Longhorn storage

## Version 0.0.35

- **FIXED: Init Container readOnlyRootFilesystem Support**: Added missing `readOnlyRootFilesystem` support for init container security contexts
  - **Problem Solved**: Init containers requiring writable filesystem (e.g., for package installation) couldn't override pod-level read-only setting
  - **Template Enhancement**: Added `readOnlyRootFilesystem` to init container securityContext template rendering
  - **Use Cases**: Enables init containers to install packages (apk, apt, etc.), write temporary files, or perform other filesystem operations
  - **Backward Compatible**: Existing init containers without `readOnlyRootFilesystem` continue to work with default behavior
  - **Documentation**: Updated examples and documentation to include `readOnlyRootFilesystem` configuration

## Version 0.0.34

- **NEW: Authentik Unauthenticated Paths Support**: Added `skipPathRegex` configuration option for bypassing authentik authentication on specific paths
  - **Configuration**: Define regex patterns for paths that should bypass authentik authentication
  - **Use Cases**: Perfect for API endpoints, health checks, public resources, or well-known paths
  - **Blueprint Integration**: Automatically configures `skip_path_regex` in authentik proxy provider blueprint
  - **Backward Compatible**: Defaults to empty array, no impact on existing deployments
  - **Pattern Matching**: Supports multiple regex patterns for flexible path matching
  - **Example Usage**: `skipPathRegex: ["^/$", "^/.well-known/", "^/api/", "^/v1/"]`

## Version 0.0.33

- **NEW: Health Check Probes**: Added optional health check probe support for main containers and sidecars
  - **Liveness Probes**: Detect if container is alive and restart if unhealthy
  - **Readiness Probes**: Detect if container is ready to receive traffic
  - **Startup Probes**: Allow slow-starting containers additional time before liveness/readiness probes take over
  - **Multiple Probe Types**: Support for `httpGet`, `exec`, and `tcpSocket` probe mechanisms
  - **Opt-in by Default**: Probes are disabled by default (`enabled: false`) to ensure zero impact on existing deployments
  - **Sidecar Support**: Health checks can be configured for both main containers and sidecar containers
  - **Flexible Configuration**: All probe fields configurable including timing, thresholds, and probe-specific settings
  - **Backward Compatible**: Existing deployments continue to work unchanged without any probe configuration

## Version 0.0.31

- **VPN Sidecar Documentation**: Added documentation and examples for VPN sidecar patterns using init containers with `restartPolicy: Always`
  - **New Documentation**: Added dedicated VPN Sidecar Pattern section with generic configuration examples
  - **Generic Examples**: Provided flexible VPN sidecar configuration template applicable to various VPN clients
  - **Best Practices**: Documented key benefits including device access, elevated privileges, persistent connections, and network isolation
  - **Values Examples**: Added commented VPN sidecar example in values.yaml for easy reference
  - **Use Case Coverage**: Covers common VPN scenarios for privacy, compliance, and geo-restricted content access

## Version 0.0.30

- **Authentik Category Control**: Added `authentik.category` configuration option
  - Control application grouping in Authentik dashboard
  - Defaults to "Applications" for backward compatibility
  - Use "Infrastructure", "External", etc. to organize your dashboard

## Version 0.0.29

- **Fixed SMB Volume ReadOnly Configuration**: Resolved issue where SMB volumes were always mounted as read-only regardless of configuration
  - **Problem Solved**: SMB volumes were hardcoded to `readOnly: true` in deployment template, ignoring the `readOnly: false` setting in values
  - **Template Logic Fixed**: Updated deployment template to properly respect the `readOnly` setting from SMB volume configuration
  - **Default Behavior**: Maintains safe default of read-only access when `readOnly` is not specified
  - **Write Access**: Now correctly enables write access when `readOnly: false` is explicitly set
  - **Consistent Pattern**: Uses same semantic pattern (`| default`) as other template configurations

## Version 0.0.27

- **NEW: Init Container restartPolicy Support**: Added support for `restartPolicy` in init containers to enable persistent sidecar-like behavior
  - **Use Case**: Allows init containers to stay running instead of exiting after completion
  - **VPN Support**: Enables VPN containers (like Gluetun) to run as init containers with persistent connections
  - **Device Access**: Retains init container privileges for TUN device creation and elevated security contexts
  - **Template Enhancement**: Added conditional restartPolicy rendering in deployment template
  - **Documentation**: Added examples and use cases for the restartPolicy feature

## Version 0.0.26

- **CRITICAL: Fixed Sidecar Security Context Inheritance**: Resolved issue where sidecar containers weren't properly applying custom security context settings

  - **Problem Solved**: Sidecar containers were ignoring custom `securityContext` configurations and always falling back to app-level defaults
  - **Template Logic Fixed**: Updated deployment template to properly handle sidecar-specific security context with conditional inheritance
  - **Inheritance Behavior**: Sidecars now correctly inherit from `app.securityContext` when no sidecar-specific context is defined
  - **Override Support**: Sidecars can now override specific security settings while inheriting others from the app level
  - **VPN Container Support**: Enables proper configuration of VPN sidecars (like Gluetun) that require elevated privileges and capabilities

- **Documentation**: Added sidecar security context docs with examples and inheritance behavior

## Version 0.0.23

- **CRITICAL: Default Deployment Strategy Changed**: Changed default strategy from RollingUpdate to Recreate to prevent Multi-Attach errors

  - **Problem Solved**: RollingUpdate strategy causes Multi-Attach errors when upgrading apps with persistent volumes, leading to stuck HelmRelease upgrades
  - **New Default**: All apps now use Recreate strategy by default, which eliminates Multi-Attach errors completely
  - **Data Safety**: No data loss - persistent volumes survive pod restarts and maintain all application data
  - **Brief Downtime**: Apps experience ~30-60 seconds of downtime during upgrades (acceptable for homelab use)
  - **Stateless Override**: Stateless apps can explicitly set `strategy: "RollingUpdate"` to maintain zero-downtime updates
  - **Automatic Protection**: New apps with persistent volumes are automatically protected from Multi-Attach errors

- **BREAKING CHANGE: Strategy Configuration**: Deployment strategy now defaults to Recreate instead of RollingUpdate
  - **Migration Required**: Stateless apps must add `strategy: "RollingUpdate"` to maintain zero-downtime updates
  - **Stateful Apps**: No changes needed - automatically get the safe Recreate strategy
  - **Template Logic**: Simplified strategy logic - defaults to Recreate, only uses RollingUpdate when explicitly requested
  - **Documentation**: Updated values.yaml and README with clear guidance on when to use each strategy

## Version 0.0.22

- **ENHANCED: Improved Volume Mount Logic**: Fixed volume mounting to support both local and pod-wide storage simultaneously

  - **Dual Volume Support**: Chart now properly handles both `app.volumes` (local storage) and `app.volumeMounts` (pod-wide storage) in the same deployment
  - **Backward Compatible**: Existing deployments using only `app.volumes` or only `app.volumeMounts` continue to work unchanged
  - **Flexible Configuration**: Applications can now define local storage (emptyDir, configMap) alongside pod-wide storage (Longhorn, SMB) without conflicts
  - **Proper Volume Naming**: Volume names are correctly prefixed with app name for pod-wide storage, while local storage uses names as-is

- **FIXED: Volume Mount Conflicts**: Resolved issues where defining both `app.volumes` and `app.volumeMounts` caused deployment failures
  - **Template Logic Updated**: Chart now processes both volume types independently instead of using either/or logic
  - **Volume Creation**: All volumes (local and pod-wide) are properly created in the deployment
  - **Mount Resolution**: Volume mounts correctly reference their corresponding volumes

## Version 0.0.21

- **MAJOR: Complete Storage Architecture Overhaul**: Redesigned storage system with two-tier architecture

  - **Pod-wide Storage**: Longhorn/SMB volumes defined in `storage` section with `enabled` flags and `volumes` arrays
  - **Container-specific Storage**: EmptyDir/ConfigMap volumes defined in `app.volumes` with mount info included
  - **Consistent Structure**: All storage types now follow the same pattern with explicit `enabled` flags
  - **Enhanced Flexibility**: Container-specific volumes now available for main container, init containers, and sidecars

- **CRITICAL: Fixed Volume Mount Logic**: Resolved completely broken volume mounting system

  - **Fixed Conditional Logic**: Corrected `if .Values.app.volumeMounts` condition that was preventing custom mounts
  - **Proper Volume References**: Volume mounts now correctly reference prefixed volume names
  - **Resolved Mount Errors**: Fixed "volume not found" errors when using custom volume mounts

- **CRITICAL: Fixed Init Container Rendering**: Init containers now render properly

  - **Template Logic Fixed**: Init container template conditions now execute correctly
  - **Volume Mount Support**: Init containers can now mount both pod-wide and container-specific volumes
  - **Environment Variables**: Init container environment variables now render correctly

- **CRITICAL: Fixed Environment Variable Rendering**: Container environment variables now work

  - **Template Execution**: Environment variable loops now execute properly
  - **Value Rendering**: Environment variables from values.yaml now render in deployment

- **Enhanced Container-Specific Volumes**: Extended volume support to all container types

  - **Init Containers**: Can define `volumes.emptyDir` and `volumes.configMap` with mount info
  - **Sidecars**: Can define `volumes.emptyDir` and `volumes.configMap` with mount info
  - **Main Container**: Existing `app.volumes` support maintained and improved

- **Updated Documentation**: Documentation overhaul
  - **Storage Architecture**: Clear explanation of pod-wide vs container-specific storage
  - **Usage Examples**: Updated examples showing new structure and capabilities
  - **Volume Naming**: Documented volume naming conventions and patterns

## Version 0.0.20

- **Fixed Volume Processing Logic**: Resolved critical issue where storage volumes weren't being created
  - **Removed Problematic Conditions**: Fixed template conditions that prevented longhorn/SMB volumes from being processed
  - **Direct Volume Processing**: Storage volumes are now processed directly from configuration arrays
  - **Resolved Mount Errors**: Fixed "volume not found" errors when using custom volume mounts
  - **Maintained Override Logic**: Custom volumeMounts still properly override default volumes

## Version 0.0.19

- **Fixed Volume Mount Logic**: Custom `volumeMounts` now properly override default volumes
  - **Clean Volume Configuration**: When `app.volumeMounts` is defined, default nginx volumes are excluded
  - **Fixed Volume Creation**: Longhorn volumes are now properly created in deployment spec
  - **Resolved Mount Errors**: Fixed "volume not found" errors when using custom volume mounts
  - **Improved Flexibility**: Better separation between default and custom volume configurations

## Version 0.0.18

- **BREAKING CHANGE: Multi-Volume Storage Support**: Complete rewrite of storage configuration
  - **New Array-Based Storage**: Define multiple volumes per storage type using simple arrays
  - **Container-Specific Mounting**: Each container specifies which volumes to mount and where
  - **Simplified Configuration**: Remove `enabled` flags and `mountPath` from storage definitions
  - **Consistent Volume Naming**: Volumes automatically prefixed with app name (e.g., `my-app-data`)
  - **Flexible Volume Usage**: Init containers, sidecars, and main containers can all mount different volumes
  - **Migration Required**: Existing deployments must update to new format (see Breaking Changes section)

## Version 0.0.17

- **Fixed Volume Naming Consistency**: Longhorn volume names now match PVC names
  - Volume name changed from hardcoded `app-data` to dynamic `{{ .Values.app.name }}-data`
  - Ensures consistent naming between PVC creation and pod volume references
  - Resolves confusion when referencing volumes in init containers and sidecars

## Version 0.0.16

- **Init Container Support**: Added support for init containers
  - `initContainers`: Configure init containers for setup tasks before main container starts
  - Perfect for fixing volume permissions, database initialization, and dependency setup
  - Full configuration support including security context, volume mounts, and resources
  - Resolves complex permission issues that `fsGroup` alone cannot handle

## Version 0.0.15

- **Enhanced Volume Permission Management**: Added `fsGroupChangePolicy` support
  - `fsGroupChangePolicy`: Automatically change volume ownership when it doesn't match fsGroup
  - Set to `"OnRootMismatch"` to automatically fix volume permissions on mount
  - Essential for applications with persistent volumes that need specific user/group ownership
  - Resolves common permission issues with mounted volumes in Kubernetes

## Version 0.0.14

- **Enhanced Authentik Integration**: Added configurable header-based authentication
  - `interceptHeaderAuth`: Enable/disable header-based authentication for reverse proxy auth
  - Essential for applications like Grocy that use reverse proxy authentication
  - Maintains backward compatibility with existing configurations

## Version 0.0.13

- **Fixed Pod-Level Security Context**: Made pod `runAsNonRoot` configurable instead of hardcoded
  - Resolves conflicts between pod and container security contexts
  - Essential for LinuxServer.io containers that need to run as root
  - Ensures consistent security settings across pod and container levels

## Version 0.0.12

- **Enhanced Capabilities Configuration**: Added support for configurable Linux capabilities
  - Can now add specific capabilities (SETUID, SETGID, CHOWN, DAC_OVERRIDE, etc.)
  - Supports both adding and dropping capabilities
  - Applied to both main container and sidecar containers
- **LinuxServer.io Support**: Full support for containers requiring elevated privileges during initialization

## Version 0.0.11

- **Enhanced Security Context Options**: Added configurable security settings
  - `runAsNonRoot`: Allow or disallow running as root user
  - `allowPrivilegeEscalation`: Control privilege escalation permissions
  - Templates updated to use values-driven configuration instead of hardcoded settings

## Version 0.0.10

- **Read-Only Root Filesystem Control**: Added `readOnlyRootFilesystem` option
  - Configurable read-only root filesystem (default: true)
  - Essential for LinuxServer.io containers that need write access during s6-overlay initialization
  - Templates updated to use dynamic configuration from values.yaml
