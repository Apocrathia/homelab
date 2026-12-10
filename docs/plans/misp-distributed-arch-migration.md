---
title: "MISP distributed-architecture migration (cmu-sei chart → MISP/misp-docker chart)"
status: draft
found_at: 2026-12-10
updated_at: 2026-12-10
area: apps
---

# MISP distributed-architecture migration

## Goal

Migrate MISP off the frozen `cmu-sei/misp-helm` chart (v5.0.1, monolith
topology, pinned at misp-core v2.5.44) to MISP's own in-tree Helm chart in
[MISP/misp-docker](https://github.com/MISP/misp-docker), running the
distributed architecture: misp-core v2.5.54 (PHP-FPM :9002) + misp-nginx
v2.5.54 sidecar (:8080) + misp-modules v3.1.7. All data (MariaDB corpus,
attachment store) and integrations (authentik OIDC, 4 CronJobs, OpenTAXII
stix-push, kopia backups) keep working.

Why: the SEI chart is upstream-dead (no release after v5.0.1, 2026-08-26;
renders no nginx container and probes `:80`, so any core ≥ v2.5.46
kill-loops: the 2026-10-19 outage). Pinned v2.5.44 carries 27 CVEs fixed in
v2.5.47 (incl. authenticated-user RCE) plus v2.5.48 security fixes. The
misp-docker chart is the blessed, maintained path.

Planning evidence (do not re-derive): `.scratch/misp-mr-check/upstream-state.md`
and `.scratch/misp-mr-check/transcript-context.md` (2026-12-10), plus a local
shallow clone of misp-docker @ `eb289ff` rendered with `helm template`
(draft values + rendered output under `.scratch/misp-migration-draft-values5.yaml`
/ `.scratch/misp-render5.yaml`).

## Scope

**In scope:**

- Swap the Flux chart source: GitRepository `misp` → MISP/misp-docker pinned
  to commit `eb289ffa3b14d3a4d523ce5c79205b504cea7703` (repo has no git tags;
  the commit pin is the chart-version pin, same contract as today's tag pin).
- Rewrite `helmrelease.yaml` for the new chart's values schema; keep the
  HelmRelease name `misp` (namespace `misp`) so subchart/service names line up.
- Preserve: MariaDB data (PVC `data-mariadb-0` rebinding), MISP DB corpus,
  authentik OIDC SSO, 1Password `misp-secrets` wiring, all 4 CronJobs,
  Gateway API exposure on `main-gateway`, kopia + logical-dump backups.
- Hand-write the two manifests the new chart does not render: `HTTPRoute`
  (chart is Ingress-only) and `misp-modules` Deployment+Service (chart ships
  no modules template).
- Renovate re-pointing: group core+nginx bumps, close held MRs !5481/!5482,
  correct the README pin-hold section (says v2.5.50; the real split boundary
  is v2.5.46).

**Out of scope:**

- Contributing fixes upstream to misp-docker (the FASTCGI chart bug the
  2026-11-05 research flagged is already fixed upstream: see D2; a different
  chart bug found during planning is recorded in Notes as a follow-up).
- misp-core beyond v2.5.54 / modules beyond v3.1.7 (this MR lands exactly the
  pairing verified 2026-12-10).
- MariaDB major changes (stay on 11.8.2: the live datadir version; never
  downgrade a datadir).
- SMTP subchart (still disabled), misp-guard, transit mode.

## Decisions

Decisions are ordered by blast radius. D3, D4, D5 and D9 change live state;
read their rollback notes before executing.

- **D1: Target chart: MISP/misp-docker `kubernetes/helm-chart` @ commit
  `eb289ff`.** Options: (a) keep waiting for cmu-sei (dead upstream, no
  timeline), (b) fork the SEI chart and add the split (permanent fork tax),
  (c) third-party `MaximeWewer/misp-helm` (no LICENSE: legal blocker),
  (d) upstream in-tree chart. Chosen: (d): blessed, maintained post-split,
  vendored subcharts ride the git tree. Reversible: yes, git revert (plus the
  object surgery in the rollback runbook).
- **D2, FASTCGI fix: use the chart's own defaults, no override.** The
  2026-11-05 research ("chart never sets FASTCGI_LISTEN / …\_STATUS → nginx
  config-test crashloop") is **stale**: commit `9eef553` (2026-12-07, "Add
  OpenShift compatibility…", #432) added `FASTCGI_LISTEN: 127.0.0.1:9002`,
  `FASTCGI_LISTEN_STATUS: 127.0.0.1:9003` (+ timeouts) to
  `misp.nginx.extraEnvVars` defaults in values.yaml. Verified in the local
  clone at the pin and in the rendered output. The loopback pair is correct
  for the same-pod sidecar topology (docker-compose uses `misp-core:9002`
  because its containers are separate pods/hosts). We add
  `FASTCGI_LISTEN_STATUS: 127.0.0.1:9003` to the **core** container's
  `misp.extraEnvVars` so the image enables its optional fpm-status listener
  on :9003 (`entrypoint_fpm.sh` only enables it when that env is non-empty).
- **D3: MariaDB name continuity via `fullnameOverride: mariadb` + one-time
  STS delete.** The live bitnami-mariadb-19.0.5 StatefulSet `mariadb` and the
  new 20.5.3 render differ in immutable fields (`spec.selector` gains
  `app.kubernetes.io/part-of`; `serviceName` `mariadb` → `mariadb-headless`),
  so helm upgrade cannot update it in place. Keeping `fullnameOverride:
mariadb` makes the new STS name, claim template (`data`), PVC
  (`data-mariadb-0`, 25Gi, longhorn, RWO), and Service (`mariadb:3306`)
  byte-compatible with live: after the operator deletes the old STS
  (cascade; PVCs survive STS deletion). Alternatives rejected: default
  `misp-mariadb` naming (forces a PVC data move for zero benefit). DB
  downtime ≈ one pod recreation, inside the migration window.
- **D4: Drop the `misp-attachments` PVC (verified empty).** Live check
  2026-12-10: the 20Gi PVC contains 20K (`lost+found` only). MISP's actual
  `attachments_dir` is `/var/www/MISP/app/files` (verified via `cake Admin
getSetting`), which the old chart never persisted: it lived in the
  container overlay (276M of rebuildable feed/warninglist/galaxy cache; no
  attachment payload directories exist). The new chart's `misp-data` PVC
  (persistent, rsync-seeded from the image at boot) makes `app/files`
  persistent for the first time: a durability improvement. Consequence:
  helm deletes the old helm-tracked PVC during upgrade (empty; kopia
  SnapshotPolicy has nightly snapshots of it as a safety net). The
  SnapshotPolicy source list moves to `misp-data-misp`. If the operator
  wants belt-and-braces, take a Longhorn snapshot of `misp-attachments`
  before cutover.
- **D5: Service port 8080 + CronJob URL updates (not `service.port: 80`).**
  The chart's Service `misp` (name = release name, same as today) defaults to
  port 8080 targeting nginx 8080. Options: (a) set `service.port: 80` so the
  two CronJobs' `http://misp.misp.svc.cluster.local:80` keeps working
  untouched: but the rendered `containerPort` follows `service.port`, so it
  would declare a port nothing listens on (probes/targetPort are hardcoded
  8080); (b) keep 8080 and update the two CronJob `MISP_URL` values +
  README. Chosen (b): honest render, chart defaults intact, and the only
  in-repo consumers are `prune-events-cronjob.yaml`, `stix-push-cronjob.yaml`
  and one README line (grepped).
- **D6: misp-modules as a hand-written manifest.** The chart renders no
  modules deployment (helpers exist, no template; the kustomize manifests
  don't ship one either). Write `misp-modules.yaml` (Deployment + Service,
  name `misp-modules`, port 6666, same shape the SEI chart rendered) so the
  `MISP_MODULES_FQDN`/`Plugin.*_services_url` value stays valid. Also fixes a
  pre-existing bug: the live configmap carried `MISP_MODULE_URL:
http://misp-modules` (port-less → :80, nothing there); the new env sets
  `MISP_MODULES_FQDN: http://misp-modules:6666`.
- **D7: OIDC wiring via the chart's `misp.auth.oidc` map + two workarounds
  for chart bugs.** (i) The deployment template gates the OIDC env block on
  `misp.auth.oidc.enabled` but the values key is `enable`: set
  `enable: null` (removes the key, avoids a duplicate `OIDC_ENABLE` env that
  k8s rejects) and `enabled: true` (opens the gate; renders
  `OIDC_ENABLE=true`). (ii) `client_id: null` removes the chart default so
  `OIDC_CLIENT_ID`/`OIDC_CLIENT_SECRET` come from the `misp-secrets`
  OnePasswordItem (`username`/`password` keys: the existing authentik client
  credentials) via `misp.extraEnvVarsSecret`; the DB username steer
  (usernames live in the vault) is preserved. The rest of the old env surface
  maps to `misp.auth.oidc` keys (`provider_url`, `roles_property`,
  `roles_mapping`, `default_org`, `code_challenge_method: S256`,
  `scopes`, `auth_method: client_secret_post`) plus `misp.extraEnvVars`
  (`OIDC_MIXEDAUTH`, `OIDC_ALLOW_EMAIL_LINKING`,
  `OIDC_REQUIRE_EMAIL_VERIFIED`, `OIDC_LOGOUT_URL`,
  `OIDC_CHECK_USER_VALIDITY`: the last is inert on this image, kept for
  intent, matching the old README note). The chart's `custom_logout_url`
  renders a `CUSTOM_LOGOUT_URL` env the image never reads: leave empty, use
  `OIDC_LOGOUT_URL`. `authentik.tf` is untouched (provider, redirect URIs,
  external URL all unchanged).
- **D8: Redis password from the vault, not the chart's random secret.** The
  chart renders Secret `<fullname>-valkey` (`misp-valkey`) with
  `randAlphaNum 20`: regenerated on every helm upgrade (upgrade-unstable:
  the valkey pod keeps the old password, any restarted core pod reads the new
  one → AUTH mismatch). Fix: point the valkey subchart at the vault
  (`valkey.auth.existingSecret: misp-secrets`,
  `existingSecretPasswordKey: REDIS_PASSWORD`) and postRenderer-patch the
  core container's `REDIS_PASSWORD` env to `secretKeyRef: misp-secrets /
REDIS_PASSWORD` (same wiring as today). The chart-rendered `misp-valkey`
  secret becomes an unused no-op; noted in the README. Valkey stays
  ephemeral (`master.persistence.enabled: false`, feed/job cache only),
  standalone architecture (`architecture: standalone`: chart default is
  replication, which would run a pointless replica STS).
- **D9: ADMIN_KEY env removed via postRenderer (authkey preservation).**
  The chart injects `ADMIN_KEY` from its generated `misp-misp-secrets`
  (`apikey`, random-stable). On first boot that value does not match the
  existing admin authkey hash, so `configure_misp.sh` would run
  `cake User change_authkey 1 <random>`: silently rotating the admin key the
  operator minted into the `opencti-misp-connector` 1Password item (and
  breaking that connector). Removing the env flips the image to its
  `AUTOGEN_ADMIN_KEY` path, which only regenerates when user 1 has no valid
  key: i.e. never, for us. Alternative (valuesFrom a vault field) rejected:
  it would duplicate the key's source of truth. Index-based JSON6902 with
  `test` ops so drift fails loudly (see step 4).
- **D10: Renovate: group core+nginx, manual chart-commit pin.** nginx is
  tagged with `CORE_TAG` upstream (same version as core), so the two images
  must move in one MR: add a `packageRules` group (house pattern: the
  gitlab-runner lockstep rule). `misp-modules` keeps its own version line
  (loose pairing, reviewed per bump). The GitRepository commit pin gets **no**
  Renovate annotation: no manager tracks `spec.ref.commit` (this is the first
  commit-pinned GitRepository in the fleet); chart-commit bumps are manual,
  folded into image-bump MRs when upstream chart changes matter (README
  runbook). The old `git-tags` annotation on the cmu-sei repo is removed with
  the source swap.
- **D11: Held MRs !5481/!5482 closed as superseded** (operator action,
  `glab mr close` + comment linking this MR). Their targets (core v2.5.51 /
  modules v3.1.4 on the SEI chart) are obsolete; this MR lands v2.5.54 /
  v3.1.7 on the new chart.
- **D12: `externalsecret.yaml` (misp-mysql-credentials) removed.** It
  existed to reshape vault fields into the SEI chart's
  `mysqlCredentialsSecretName` contract. The new chart reads MySQL creds from
  its own `misp-mariadb` secret, valuesFrom-fed from `misp-secrets`
  (`MYSQL_USER`/`MYSQL_PASSWORD`/`MYSQL_ROOT_PASSWORD`), so the ExternalSecret
  is orphaned. Vault item fields are unchanged.

## Steps

Worktree: `.worktrees/feat/misp-distributed-arch-migration` (branch
`feat/misp-distributed-arch-migration`). Paths below are repo-relative.

### Phase A: pre-flight (operator; read-only except the backup)

- [x] 1. **Capture pre-migration state** (baseline for the MR body and the
     data-intact check). Read-only:

  ```bash
  kubectl -n misp get deploy,sts,svc,pvc,secret -o wide
  kubectl -n misp exec deploy/misp -- /var/www/MISP/app/Console/cake Admin getSetting MISP.uuid
  # corpus counts for the post-migration comparison (record in the MR body):
  kubectl -n misp exec sts/mariadb -- sh -c \
    'mariadb -u misp -p"$MARIADB_PASSWORD" misp -N -e \
     "SELECT (SELECT COUNT(*) FROM events), (SELECT COUNT(*) FROM attributes), (SELECT COUNT(*) FROM users), (SELECT COUNT(*) FROM organisations);"'
  ```

  (The exec needs the password env already present in the STS pod; if the
  one-liner fights quoting, run the counts from a throwaway pod using the
  `misp-mariadb` credentials shape instead. Record the four numbers.)

- [x] 2. **Fresh DB backup: hard gate, do not skip.** The 2026-10-19 outage
     proved core runs DB schema migrations during boot, before any probe fires;
     v2.5.44 → v2.5.54 migrates on first boot. The logical-dump CronJob exists
     (`backup-cronjob.yaml`: `mariadb-dump --single-transaction` → rustfs bucket
     `misp-mariadb-backups`, 14-day retention; kopia/kopiur `SnapshotPolicy
misp-backup` additionally snapshots the PVCs nightly: see `backup.yaml`).
     Trigger an on-demand dump and verify it landed:

  ```bash
  kubectl -n misp create job --from=cronjob/misp-mariadb-backup misp-mariadb-backup-pre-migration
  kubectl -n misp wait --for=condition=complete job/misp-mariadb-backup-pre-migration --timeout=20m
  kubectl -n misp logs job/misp-mariadb-backup-pre-migration -c upload | tail -5   # expect the s3:// PUT lines
  ```

  Rollback anchor: this dump is the restore point if the schema gets poisoned.

  Executed 2026-12-10 (parent agent, operator-authorized mutations):
  baseline saved to `.scratch/misp-mr-check/pre-migration-baseline.md`
  (uuid f837c55d-4fd9-400d-9fef-6112ada4a649; events=69, attributes=198908,
  users=3, organisations=34; mariadb 11.8.2-debian-12-r3 confirmed live).
  Dump landed: `s3://misp-mariadb-backups/misp-mariadb-2026-12-10.sql.gz`
  (85.9 MiB, job Complete in 34s). D4 belt-and-braces also taken: Longhorn
  VolumeSnapshot `misp-attachments-pre-migration` (readyToUse=true,
  snapcontent-0deb6317, backup-ff41aa20a2884167).

### Phase B: manifests (implementer, in the worktree)

- [x] 3. **Repoint the chart source**: `flux/manifests/01-bootstrap/helm/repositories/misp.yaml`:

  ```yaml
  apiVersion: source.toolkit.fluxcd.io/v1
  kind: GitRepository
  metadata:
    name: misp
    namespace: flux-system
  spec:
    interval: 1h
    url: https://github.com/MISP/misp-docker
    ref:
      # MISP/misp-docker has no git tags; the commit SHA is the chart pin
      # (chart tree at kubernetes/helm-chart, subcharts vendored in charts/).
      # Chart-version bump = move this SHA, manually, paired with the image
      # bump MR (see README update runbook). No renovate annotation: no
      # manager tracks spec.ref.commit.
      commit: eb289ffa3b14d3a4d523ce5c79205b504cea7703
    timeout: 3m
  ```

  Drop the `renovate: datasource=git-tags` comment (cmu-sei is gone). Keep
  name/namespace/interval identical so the HelmRelease sourceRef is stable.

- [x] 4. **Rewrite `helmrelease.yaml`.** Same apiVersion/kind/name/namespace.
     Chart spec: `chart: kubernetes/helm-chart` (was `./`), `reconcileStrategy:
Revision`, same sourceRef. `valuesFrom` (Flux-level secret merge: no
     literal values in git):

  | valuesKey (misp-secrets) | targetPath                             |
  | ------------------------ | -------------------------------------- |
  | `MYSQL_USER`             | `mariadb.auth.username`                |
  | `MYSQL_USER`             | `misp.mariadb.user`                    |
  | `MYSQL_PASSWORD`         | `mariadb.auth.password`                |
  | `MYSQL_ROOT_PASSWORD`    | `mariadb.auth.rootPassword`            |
  | `ADMIN_EMAIL`            | `misp.mispConfig.initialAdminUsername` |
  | `ADMIN_EMAIL`            | `misp.auth.adminEmail`                 |
  | `ADMIN_PASSWORD`         | `misp.auth.adminPassword`              |

  The `values` block below is the validated target (rendered clean at the
  pinned commit; see Notes for provenance). Image digests fetched live
  2026-12-10 from ghcr.io (multi-arch amd64+arm64 indexes):

  ```yaml
  fullnameOverride: ""

  misp:
    replicaCount: 1
    updateStrategy:
      type: Recreate # chart default; RWO misp-data PVC (same reason as the old postRenderer)
    image:
      # Pairing: core v2.5.54 + nginx v2.5.54 (nginx is tagged with CORE_TAG
      # upstream) + modules v3.1.7 (misp-modules.yaml). Bump core+nginx in one
      # MR (renovate group "misp core images"); modules rides its own line.
      # renovate: datasource=docker depName=ghcr.io/misp/misp-docker/misp-core
      repository: ghcr.io/misp/misp-docker/misp-core
      tag: v2.5.54@sha256:9b03c586f77447a9df5ed05d27824d80480689d2e83a11cc4b06e023d0a7acfd
      pullPolicy: IfNotPresent
    initContainers:
      # Chart default is bare `busybox` / `latest`; house style pins digests.
      # renovate: datasource=docker depName=docker.io/library/busybox
      image: docker.io/library/busybox:1.37.0@sha256:a7dbc319b1438115a207e11930dc4bb3e643dcb3ec0bdd694bb36cd8fad289ec
      pullPolicy: IfNotPresent
      waitForDbAndValkey:
        # Chart default hardcodes <release>-mariadb; our mariadb keeps
        # fullnameOverride `mariadb` (D3). Valkey uses chart-default naming.
        command:
          - /bin/sh
          - -c
          - |
            echo "Waiting for MariaDB Database, Valkey Database to be ready..."
            until nc -z -w 5 mariadb 3306; do
              echo "waiting for MariaDB..."; sleep 10;
            done;
            echo "MariaDB is ready.";
            until nc -z -w 5 {{ .Release.Name }}-valkey-master 6379; do
              echo "waiting for Valkey..."; sleep 10;
            done;
            echo "Valkey is ready.";
            echo "All services are ready"
    podLabels:
      # Chart default injects sidecar.istio.io/inject=true; no Istio here.
      sidecar.istio.io/inject: null
    mispConfig:
      image: # misp-logs sidecar; same pin rationale
        registry: docker.io
        repository: library/busybox
        # renovate: datasource=docker depName=docker.io/library/busybox
        tag: 1.37.0@sha256:a7dbc319b1438115a207e11930dc4bb3e643dcb3ec0bdd694bb36cd8fad289ec
        pullPolicy: IfNotPresent
      persistence: # the misp-data PVC: /var/www/MISP incl. app/files
        size: 10Gi
        spec:
          storageClassName: longhorn
      extraVars:
        # Chart defaults are "Demo"/devlab placeholders: they rename org 1
        # on boot (configure_misp.sh ADMIN_ORG). Pin the real values.
        ORGNAME: Apocrathia
        ADMIN_ORG: Apocrathia
        EMAIL: ian@apocrathia.com
        CONTACT: ian@apocrathia.com
    auth:
      oidc:
        # Chart bug workaround (D7): template gates on `enabled`, values ship
        # `enable`. enable:null avoids a duplicate OIDC_ENABLE env (k8s
        # rejects duplicate env keys); enabled:true opens the gate and
        # renders OIDC_ENABLE=true.
        enable: null
        enabled: true
        client_id: null # injected from the vault via extraEnvVarsSecret
        provider_url: https://auth.gateway.services.apocrathia.com/application/o/misp/
        roles_property: roles
        roles_mapping: '{"misp-admin": "1"}'
        default_org: Apocrathia
        code_challenge_method: S256
        scopes: '["profile", "email", "roles"]'
        auth_method: client_secret_post
    extraEnvVars:
      # OIDC surface the chart does not render (entrypoint defaults are
      # mixedAuth=false, allow_email_linking=false, require_email_verified=true
      #: same values the old postRenderers injected):
      OIDC_MIXEDAUTH: "true"
      OIDC_ALLOW_EMAIL_LINKING: "true"
      OIDC_REQUIRE_EMAIL_VERIFIED: "false"
      # Inert on this image (plugin config the entrypoint never writes);
      # kept for intent, same as the old deployment.
      OIDC_CHECK_USER_VALIDITY: "300"
      # The image reads OIDC_LOGOUT_URL (the chart's custom_logout_url renders
      # a CUSTOM_LOGOUT_URL env the image ignores).
      OIDC_LOGOUT_URL: https://auth.gateway.services.apocrathia.com/application/o/misp/end-session/
      # Chart default is port-less http://misp-modules; service listens 6666.
      MISP_MODULES_FQDN: http://misp-modules:6666
      # Core-side: enables the fpm-status listener on :9003 that the nginx
      # sidecar's FASTCGI_LISTEN_STATUS (chart default) proxies to.
      FASTCGI_LISTEN_STATUS: 127.0.0.1:9003
    extraEnvVarsSecret:
      # OIDC client credentials from the misp-secrets OnePasswordItem
      # (username = client_id "misp", password = authentik client secret).
      # NOTE: the chart renders extraEnvVarsSecret on the misp, misp-logs and
      # init-copy-files containers: the busybox sidecars get the env too;
      # same pod, accepted.
      - name: OIDC_CLIENT_ID
        valueFrom:
          secretKeyRef:
            name: misp-secrets
            key: username
      - name: OIDC_CLIENT_SECRET
        valueFrom:
          secretKeyRef:
            name: misp-secrets
            key: password
    mariadb:
      host: mariadb # pairs with fullnameOverride below
      database: misp
      # user via valuesFrom (MYSQL_USER -> misp.mariadb.user)
    valkey:
      host: "" # default -> <release>-valkey-master (chart-default naming)
    hostname: https://misp.gateway.services.apocrathia.com
    service:
      type: ClusterIP
      port: 8080 # D5; Service `misp` 8080 -> nginx 8080
    ingress:
      enabled: false # Gateway API only (hand-written HTTPRoute, step 5)
    istio:
      enabled: false
    startup:
      # Chart default 40x5s=200s; the migration boot runs DB migrations
      # (image allows 300s start_period). 120x5s=600s headroom; tighten after
      # the first successful boot if desired.
      failure: 120
    resources:
      requests:
        cpu: 500m
        memory: 2Gi
      limits:
        cpu: "2"
        memory: 4Gi
    nginx:
      image:
        # renovate: datasource=docker depName=ghcr.io/misp/misp-docker/misp-nginx
        repository: ghcr.io/misp/misp-docker/misp-nginx
        tag: v2.5.54@sha256:95e53eafffc7ad4c87fc386413354fc57b32bf2382b86048fb302aef6f895588
        pullPolicy: IfNotPresent
      # extraEnvVars defaults already carry the FASTCGI pair + timeouts (D2);
      # no override needed.

  mariadb:
    fullnameOverride: mariadb # D3: STS/Service/PVC names stay `mariadb`/`data-mariadb-0`
    image:
      # Chart default is 11.4.7; live datadir runs 11.8.2 (!5210): never
      # downgrade a datadir. Same digest as the dump/prune CronJobs use.
      # renovate: datasource=docker depName=docker.io/bitnamilegacy/mariadb
      tag: 11.8.2-debian-12-r3@sha256:2cd074dbfcdcfb3ad99955d1c35c7be51fdadc8c6bfa2d997b66251b271c1e7c
    auth:
      # username/password/rootPassword via valuesFrom; existingSecret is the
      # chart-rendered misp-mariadb secret (chart default, stated explicitly).
      database: misp
      existingSecret: misp-mariadb
    primary:
      podLabels:
        sidecar.istio.io/inject: null
      persistence:
        enabled: true
        size: 25Gi # must match the existing claim exactly (immutable template)
        storageClass: longhorn
    podLabels:
      sidecar.istio.io/inject: null

  valkey:
    architecture: standalone # chart default `replication` runs a pointless replica STS
    auth:
      # D8: valkey ACL password straight from the vault item.
      existingSecret: misp-secrets
      existingSecretPasswordKey: REDIS_PASSWORD
    master:
      podLabels:
        sidecar.istio.io/inject: null
      persistence:
        enabled: false # feed/job cache only, same as today
    podLabels:
      sidecar.istio.io/inject: null
  ```

  The `postRenderers` section replaces the old five-patch block. Two JSON6902 patches
  on Deployment `misp` (container index 1 = `misp`; env indexes verified in
  the step-12 render; `test` ops make drift fail loudly). **Order matters**:
  patch `REDIS_PASSWORD` (env/18 — the D7 `enabled: true` OIDC gate inserts
  12 OIDC envs before it; the original env/6 target was the pre-OIDC index)
  first, then remove `ADMIN_KEY` (env/2); the removal happens after the
  replace, so the higher index stays valid.

  ```yaml
  postRenderers:
    - kustomize:
        patches:
          # D8: core REDIS_PASSWORD from the vault, not the chart's
          # upgrade-unstable <fullname>-valkey secret.
          - target:
              group: apps
              version: v1
              kind: Deployment
              name: misp
            patch: |
              - op: test
                path: /spec/template/spec/containers/1/env/6/name
                value: REDIS_PASSWORD
              - op: replace
                path: /spec/template/spec/containers/1/env/6/valueFrom
                value:
                  secretKeyRef:
                    name: misp-secrets
                    key: REDIS_PASSWORD
          # D9: ADMIN_KEY must not reach the container: configure_misp.sh
          # would reset the admin authkey to the chart's random value,
          # breaking the operator-minted key (opencti-misp-connector).
          - target:
              group: apps
              version: v1
              kind: Deployment
              name: misp
            patch: |
              - op: test
                path: /spec/template/spec/containers/1/env/2/name
                value: ADMIN_KEY
              - op: remove
                path: /spec/template/spec/containers/1/env/2
  ```

  (Two separate patch entries on purpose: kustomize applies them in list
  order, and the second one's `test` runs after the first patch has already
  rewritten env/6: the indexes above are the pre-patch render indexes for
  each entry's own view of the list. The old Recreate-strategy and ConfigMap
  REDIS_PASSWORD-stripping patches die with the old chart: Recreate is now a
  chart default, and the new chart has no misp-env/misp-modules-env
  ConfigMaps.)

  **Fix-round additions (2026-12-10 review, fix round):** three values/patch
  additions, all empirically verified against the pinned image (see Notes):

  - `misp.podSecurityContext`: `runAsUser: 33`, `fsGroup: 33`,
    `fsGroupChangePolicy: OnRootMismatch`. Boot prerequisite on vanilla
    k8s: the chart hardcodes `runAsNonRoot` on its busybox containers
    (which declare no user → CreateContainerConfigError without a pinned
    UID), and the Longhorn misp-data PVC mounts root:root (CSIDriver
    fsGroupPolicy ReadWriteOnceWithFSType) so a non-root pod without
    fsGroup cannot seed it — the seeding fails silently (rsync exit 23 is
    tolerated by the command's own guard, PVC stays empty).
  - Third postRenderer patch (Deployment `misp`, initContainers/1):
    replaces the whole init-copy-files command. The chart's intended
    seeding is `rsync --ignore-existing` (new files only — a core bump
    would never patch the PVC-held PHP code or run the shipped DB
    migrations); the rendered command also carries an accidental plain
    `rsync -a` (upstream Go-template comment bug) that overwrites changed
    files but never removes files dropped upstream. The replacement is a
    full `rsync -rlptD --delete --omit-dir-times` over /var/www/MISP with
    excludes preserving the mutable paths (`/app/files/`, `/app/tmp/`,
    `/app/Config/`, `/.gnupg/`, `/app/webroot/gpg.asc`, `/lost+found/`);
    the four ephemeral volumes keep the chart's own rsync. Two `test` ops
    (container name + the exact rendered command string) fail the apply
    loudly on chart drift; a chart-pin bump must re-render and update the
    pinned string.
  - `misp.nginx.extraEnvVars.NGINX_HSTS_MAX_AGE: "31536000"`: chart
    default "0" makes nginx/files/03-conditional-headers.sh emit an
    explicit `max-age=0` HSTS opt-out (any non-empty value emits the
    header). Map merge keeps the chart's FASTCGI defaults.

- [x] 5. **Hand-write `httproute.yaml`** (chart has no Gateway API template).
     Copy the opencti pattern (`flux/manifests/04-apps/security/opencti/httproute.yaml`):

  ```yaml
  apiVersion: gateway.networking.k8s.io/v1
  kind: HTTPRoute
  metadata:
    name: misp
    namespace: misp
    labels:
      app.kubernetes.io/name: misp
  spec:
    parentRefs:
      - name: main-gateway
        namespace: envoy-system
        sectionName: https
    hostnames:
      - misp.gateway.services.apocrathia.com
    rules:
      - matches:
          - path:
              type: PathPrefix
              value: /
        backendRefs:
          - name: misp
            port: 8080
  ```

- [x] 6. **Hand-write `misp-modules.yaml`** (D6). Deployment + Service
     `misp-modules` (port 6666), shape mirrored from the SEI chart's rendered
     output (`helm template` of v5.0.1) with house hardening: digest-pinned
     `ghcr.io/misp/misp-docker/misp-modules:v3.1.7@sha256:75c5e27e167748157ddf73f4b3cd9e1582a757d9c19da65bcbcc53d8c71daef3`
     (+ `# renovate: datasource=docker depName=ghcr.io/misp/misp-docker/misp-modules`),
     `IfNotPresent`, runAsUser 10001 / runAsNonRoot, drop ALL caps + NET_RAW etc.
     (match the old SEI containerSecurityContext), tcpSocket probes on 6666
     (liveness 20s/5, readiness 10s/3), resources requests 100m/256Mi limits
     500m/512Mi (current live values), env `REDIS_BACKEND:
misp-valkey-master` (the new valkey service name; the old chart used
     `valkey`), `REDIS_PORT: "6379"`,
     and `REDIS_PW` from `secretKeyRef misp-secrets / REDIS_PASSWORD`
     (secret-key injection, not the old chart's ConfigMap). No
     `KUBERNETES_CLUSTER_DOMAIN` env (SEI-ism). Labels: `app.kubernetes.io/name:
misp-modules` + component labels: do NOT reuse the old SEI selector
     (`app: misp-modules` + helm.sh labels); the object is recreated fresh after
     the cutover pre-delete.

- [x] 7. **Update the four CronJob touchpoints:**

  - `prune-events-cronjob.yaml` line ~60 and `stix-push-cronjob.yaml` line
    ~64: `MISP_URL: http://misp.misp.svc.cluster.local:8080` (D5).
  - `prune-cronjob.yaml` (~line 89) and `backup-cronjob.yaml` (~line 68):
    `secretKeyRef.name: mariadb` → `misp-mariadb` (helm deletes the old
    subchart secret `mariadb`; the new chart-rendered `misp-mariadb` secret
    carries the same `mariadb-password` key, vault-fed via valuesFrom).
    Update the adjacent comments.

- [x] 8. **Kustomization + orphan removal.** In
     `flux/manifests/04-apps/security/misp/kustomization.yaml`: remove
     `externalsecret.yaml` from `resources` (D12), add `httproute.yaml` and
     `misp-modules.yaml`. Delete `externalsecret.yaml` from the tree.

- [x] 9. **`backup.yaml`**: SnapshotPolicy `misp-backup` sources: replace
     `misp-attachments` with `misp-data-misp` (D4); keep `data-mariadb-0`.
     Update the mover-UID comment: the core pod now runs non-root (chart
     securityContext; arbitrary-UID image from #432): verify the first nightly
     snapshot succeeds and adjust `mover.podSecurityContext` if the mover can't
     read the volume.

- [x] 10. **`renovate.json`** (repo root): add one packageRule (D10), house
      lockstep pattern:

  ```json
  {
    "description": "MISP core and nginx are tagged together upstream (nginx carries CORE_TAG): bump as one MR; modules tracks its own line",
    "matchDatasources": ["docker"],
    "matchDepNames": [
      "ghcr.io/misp/misp-docker/misp-core",
      "ghcr.io/misp/misp-docker/misp-nginx"
    ],
    "groupName": "misp core images"
  }
  ```

- [x] 11. **README rewrite** (`flux/manifests/04-apps/security/misp/README.md`,
      ~30k: edit the affected sections only):
  - Chart source: misp-docker GitRepository, commit pin mechanics, chart tree
    at `kubernetes/helm-chart`, vendored subcharts.
  - **Pin-hold section**: replace with the migration record: correct the
    boundary (distributed starts core **v2.5.46**, split merged upstream
    2026-09-10; the old text said v2.5.50), state the hold is lifted by this
    migration, and document the new update runbook: Renovate opens core+nginx
    as one grouped MR, modules separately; chart-commit pin moves manually in
    the same MR when upstream chart changes matter; pairing comment lives in
    helmrelease.yaml.
  - Images table: core/nginx/modules digests + the mariadb pin (unchanged).
  - Secrets table: drop `misp-mysql-credentials`; note `misp-mariadb`
    (chart-rendered, valuesFrom-fed) as the DB-credential secret the CronJobs
    read; document the unused chart-rendered `misp-valkey` secret and the
    `misp-supervisor` secret.
  - Topology section: three containers (misp / misp-nginx / misp-logs) +
    init containers; hand-written HTTPRoute + misp-modules manifests; service
    port 8080; internal URL change for CronJobs.
  - Backups: PVC list change (`misp-data-misp`, `data-mariadb-0`).
  - Fix-round additions: update runbook items 5–6 (what a core bump
    actually does — init-copy-files full `--delete` reseed with the
    excludes list, migrations via `cake Admin runUpdates`; chart-pin bump
    procedure now includes re-checking the postRenderer `test` strings);
    chart-quirks entries for the seeding patch, the OpenShift-assumption
    fix (runAsUser/fsGroup), and the HSTS default.

### Phase C: local verification (implementer)

- [x] 12. **Render and inspect.** Clone the pinned commit and render with
      the real values (stub the valuesFrom secrets locally: never commit them):

  ```bash
  git clone --depth 1 https://github.com/MISP/misp-docker .scratch/misp-docker-render
  cd .scratch/misp-docker-render && git checkout eb289ffa3b14d3a4d523ce5c79205b504cea7703
  helm template misp kubernetes/helm-chart -n misp \
    -f <(yq e '.spec.values' <path-to-worktree>/flux/manifests/04-apps/security/misp/helmrelease.yaml \
      | yq e '.misp.auth.adminEmail = "stub" | .misp.auth.adminPassword = "stub" | .mariadb.auth.username = "stub" | .misp.mariadb.user = "stub"' -) \
    > .scratch/misp-render-check.yaml
  ```

  Checklist (all verified in the planning render; re-verify after any values
  edit):

  - [x] Deployment `misp`: containers `[misp-logs, misp, misp-nginx]`; init
        containers `[wait-for-db-and-valkey, init-copy-files]`; no duplicate env
        keys on any container (chart has history here); `MYSQL_HOST=mariadb`,
        `REDIS_HOST=misp-valkey-master`; OIDC set present
        (`OIDC_ENABLE`, `OIDC_PROVIDER_URL`, `OIDC_AUTH_METHOD`,
        `OIDC_CODE_CHALLENGE_METHOD`, `OIDC_SCOPES`, `OIDC_ROLES_*`,
        `OIDC_CLIENT_ID`/`OIDC_CLIENT_SECRET` from `misp-secrets`,
        `OIDC_MIXEDAUTH`, `OIDC_ALLOW_EMAIL_LINKING`,
        `OIDC_REQUIRE_EMAIL_VERIFIED`, `OIDC_LOGOUT_URL`); nginx env has
        `FASTCGI_LISTEN=127.0.0.1:9002` + `FASTCGI_LISTEN_STATUS=127.0.0.1:9003`.
  - [x] postRenderer env indexes still match (`env/2 = ADMIN_KEY`,
        `env/18 = REDIS_PASSWORD` on containers/1; the plan's `env/6` was the
        OIDC-gate-closed index — D7's `enabled: true` opens the gate and
        inserts 12 OIDC envs before REDIS_HOST, so the patch uses env/18,
        verified in the render and via a local kustomize patch pass): the
        `test` ops fail the apply loudly if they drift, but catch it in the
        render first.
  - [x] Service `misp` 8080→8080; Service `mariadb` 3306; STS `mariadb` with
        claim template `data` (25Gi, longhorn, RWO) and image digest
        `11.8.2-debian-12-r3@…`; PVC `misp-data-misp` (10Gi, longhorn); valkey
        STS `misp-valkey-master` ephemeral with `VALKEY_PASSWORD` from
        `misp-secrets/REDIS_PASSWORD`; no `sidecar.istio.io/inject` anywhere; no
        `misp-valkey-replicas` STS.
  - [x] No Ingress rendered; no NetworkPolicy on `misp` (subchart NPs on
        mariadb/valkey are permissive, same as live).
  - [x] Fix-round: pod securityContext `runAsUser: 33` / `fsGroup: 33` /
        `OnRootMismatch` on the misp Deployment; nginx env
        `NGINX_HSTS_MAX_AGE=31536000` with the chart FASTCGI defaults intact;
        init-copy-files command string byte-identical to the postRenderer
        patch's pinned `test` value; all three patches apply clean through a
        local kustomize build (misp-fix2-kustomize-sim under .scratch), and a
        corrupted test value fails the build loudly.

- [x] 13. **Repo-level checks** (or let CI run them on the MR: both):

  ```bash
  kustomize build flux/manifests/04-apps/security/misp > /dev/null && echo OK
  yamllint flux/manifests/04-apps/security/misp flux/manifests/01-bootstrap/helm/repositories/misp.yaml
  trivy config --scanners misconfig,secret flux/manifests/04-apps/security/misp
  gitleaks detect --source . --redact
  kube-linter lint flux/manifests/04-apps/security/misp   # house CI runs this
  ```

  Expected: clean. New findings introduced by this diff get fixed in-scope;
  pre-existing unrelated findings are reported, not fixed.

### Phase D: ship (operator actions marked)

- [ ] 14. **Open the MR** (pre-authorized; agents never merge). Body must
      address every part: chart swap, image pairing, data continuity (STS
      surgery + PVC rebinding + backup), FASTCGI status (already fixed upstream;
      no values override), OIDC/secret wiring, CronJob updates, Renovate policy,
      held-MR closure, README correction. Include the step-1 baseline numbers.
      CI green (gitleaks, trivy, kube-linter, semgrep, kustomize-diff,
      mr-change-summary). Report merge-ready and wait.

- [ ] 15. **Operator: close the held MRs**:

  ```bash
  glab mr close 5481 --comment "Superseded by the misp-distributed-arch-migration MR (chart migration to MISP/misp-docker; core v2.5.54 + modules v3.1.7)."
  glab mr close 5482 --comment "Superseded by the misp-distributed-arch-migration MR (chart migration to MISP/misp-docker; core v2.5.54 + modules v3.1.7)."
  ```

- [ ] 16. **Operator: cutover.** In one maintenance window (~10–20 min
      downtime for MISP; the cluster otherwise unaffected):

  ```bash
  # a) delete the objects helm cannot update in place (immutable selectors)
  #    or would race the kustomize apply on. PVCs survive all of these.
  kubectl -n misp delete deployment misp misp-modules --wait=true
  kubectl -n misp delete svc misp-modules
  kubectl -n misp delete httproute misp
  kubectl -n misp delete statefulset mariadb --cascade=foreground   # pod down; data-mariadb-0 stays Bound
  # b) merge the MR; Flux reconciles (helm upgrade + kustomize apply):
  flux -n flux-system reconcile source git flux-system --with-source   # or wait for the poll
  flux -n misp reconcile helmrelease misp    # if needed once the GitRepository has the new commit
  ```

  What helm does on upgrade: creates STS `mariadb` fresh (pod rebinds
  `data-mariadb-0`), creates Deployment `misp` fresh, deletes old-release
  objects absent from the new chart: Deployment/Service `valkey`, ConfigMaps
  `misp-env`/`misp-modules-env`, Secret `mariadb`, **PVC `misp-attachments`
  (empty: D4)**. Expect one possibly-failed kustomize or helm reconcile
  cycle while controllers race the deletions above; they self-heal on retry.

### Phase E: post-merge validation (read-only checks; operator or agent)

- [ ] 17. **Acceptance criteria**: all must pass:

  ```bash
  kubectl -n misp get pods -o wide                                   # misp-<pod> 3/3 Running; mariadb-0 1/1; misp-valkey-master-0 1/1; misp-modules-<pod> 1/1
  kubectl -n misp get pvc                                            # data-mariadb-0 Bound SAME volume as step 1; misp-data-misp Bound (new)
  kubectl -n misp describe pod -l app.kubernetes.io/component=misp | grep -A3 "Started\|Liveness\|Readiness"
  kubectl -n misp logs deploy/misp -c misp | grep -iE "migrat|error|live" | tail -30   # migrations ran; "MISP is live"
  kubectl -n misp get httproute misp -o jsonpath='{.status.parents[*].conditions}'    # Accepted
  curl -sSI https://misp.gateway.services.apocrathia.com | head -3                    # 200/302 via envoy -> nginx
  kubectl -n misp exec deploy/misp -- curl -s http://127.0.0.1:8080/users/heartbeat    # nginx->FPM path
  ```

  - [ ] SSO login works: authentik `admins`-group login on the MISP URL
        links to the existing admin user (operator browser check; break-glass
        local login also works: `OIDC_MIXEDAUTH`).
  - [ ] CronJobs succeed against the new port/secret: trigger both manually
        (`kubectl -n misp create job --from=cronjob/misp-event-prune …` and
        `…misp-stix-push…`) and check `complete`; the nightly
        `misp-mariadb-backup` run after cutover must also succeed (it now reads
        secret `misp-mariadb`).
  - [ ] Modules: `kubectl -n misp exec deploy/misp -- curl -s
http://misp-modules:6666/modules` returns the module list; MISP UI →
        Input Filters → Enrichment services show the module list.
  - [ ] Data intact: re-run the step-1 count query; numbers must match. Spot
        check one event renders with attributes in the UI.
  - [ ] First post-migration kopia snapshot of `misp-data-misp` succeeds
        (step 9 comment).

- [ ] 18. **Post-cutover tidy (operator, read-only first):** confirm the
      old objects are gone (`deploy valkey`, `svc valkey`, `cm misp-env
misp-modules-env`, `secret mariadb`, `pvc misp-attachments`); Longhorn
      will show the detached `misp-attachments` volume for reclamation once the
      PVC deletion settles. Consider tightening `misp.startup.failure` back
      toward the chart default now that migrations have run.

- [ ] 19. **Follow-ups (record, separate laps):**
  - Upstream PR to misp-docker: the `misp.auth.oidc` `enable`/`enabled` key
    mismatch (D7): cheap first PR, their external k8s PRs merge in days.
  - Optional: upstream the note that `extraEnvVarsSecret` leaks into the
    busybox sidecars.
  - Revisit modules/core pairing on the next modules bump (upstream pairs
    v3.1.7 with core v2.5.54).

## Feedback loop

- `helm template misp kubernetes/helm-chart -n misp -f <values>` at the
  pinned commit: the render IS the contract (step 12 checklist).
- `kustomize build flux/manifests/04-apps/security/misp`: kustomization
  still builds after the resource list change.
- `yamllint` on changed paths; repo pre-commit (ruff for the .py files is
  untouched but runs anyway).
- CI on the MR: gitleaks, trivy (config + secret), kube-linter, semgrep,
  shellcheck, kustomize-diff (posts the rendered diff to the MR),
  mr-change-summary.
- Live (read-only): `flux get sources git misp`, `flux -n misp get
helmreleases`, `kubectl -n misp get pods/pvc/httproute`, pod logs for the
  migration boot. Any mutation (step 16 deletes, backup trigger, CronJob
  probes) is operator-run.
- Follow `.agents/skills/helm-deployment/SKILL.md` chart-review and
  post-deploy validation checklists for steps 4–6 and 17 (env-var existence
  was verified against the image source, not assumed).

## Notes

### Fix-round findings (2026-12-10 review; fix recorded above in step 4)

- **SEC-001 (HIGH), image bumps do not patch the application code.** The
  chart persists /var/www/MISP on the misp-data PVC and its INTENDED
  seeding is `rsync --ignore-existing` (templates/deployment.yaml ~line
  113): only new files ever appear, so a core+nginx Renovate bump would
  restart the pod on the new image while the PHP code (and the DB
  migrations `cake Admin runUpdates` runs from it) stayed at the seeded
  version. The security review's empirical test observed exactly this —
  but it tested the visible `--ignore-existing` command in isolation.
  Re-testing the FULL rendered command against the pinned image showed a
  wrinkle: the rendered command also runs a plain `rsync -a` FIRST,
  because upstream's attempt to comment out that append
  (`#{{- $rsyncCommands = append ... }}` in the template) is a botched
  Go-template comment — the `#` is emitted as literal text and the
  append still executes. So changed files DO get overwritten today, by
  accident. Chosen fix: own the semantics instead of relying on the bug —
  the third postRenderer patch replaces the whole command with a full
  `--delete` sync + mutable-path excludes (evaluated against chart source;
  the hand-written one-shot reseed Job alternative was rejected: RWO
  volume attach conflicts with the running deployment, a manual
  per-bump step is exactly the forgettable failure being fixed, and it
  leaves a mixed-code serving window the patch eliminates). If upstream
  ever fixes their comment bug, our `test` op fails the apply loudly
  instead of silently reverting to ignore-existing semantics.
  **Upstream follow-up to file:** PVC-held code never updates on image
  bump by design; the init-copy-files rsync needs `--delete` + excludes
  (or code should live in the image layer with only data on the PVC).
- **VER-001 (cutover blocker, found by the verifier arbiter), duplicate
  label keys in ConfigMap misp-customize.** The chart's custom-scripts
  template stacks `common.labels.standard` on `misp.labels`, emitting
  name/instance/chart/version/managed-by twice; helm-controller v1.7.2
  runs kustomize postRenderers in-process (krusty, kustomize api v0.21.1)
  and kustomize refuses duplicate mapping keys at parse time — before
  patches apply, so the postRenderers this HelmRelease depends on would
  hard-fail at apply (reconcile failure, MISP never deploys). Fixed in
  values: `misp.mispConfig.customScripts.enabled: false` (shipped script
  is an unused `[[ -x ]]`-gated placeholder; our customization is
  env-driven). **Upstream follow-up to file:** the double label include
  is a one-line fix.
- **SEC-002 (MEDIUM), HSTS opt-out.** Chart default
  `NGINX_HSTS_MAX_AGE: "0"`: nginx/files/03-conditional-headers.sh emits
  `Strict-Transport-Security: max-age=0; includeSubdomains` for any
  non-empty value — an explicit opt-out. Fixed via values ("31536000").
- **Boot blockers found while verifying the fix (both fixed in the same
  values/patch round, both would have failed the cutover):**
  1. The chart hardcodes `runAsNonRoot: true` on the
     wait-for-db-and-valkey and misp-logs busybox containers; busybox
     declares no user (root), and with no `runAsUser` anywhere kubelet
     rejects them (CreateContainerConfigError). OpenShift hides this by
     injecting UIDs via SCC; vanilla k8s does not. Fixed with
     `misp.podSecurityContext.runAsUser: 33` (www-data, the core image's
     own user; nginx-unprivileged supports arbitrary UIDs).
  2. No fsGroup + non-root pod + Longhorn ext4 PVC (root:root mount root,
     CSIDriver fsGroupPolicy ReadWriteOnceWithFSType, verified live
     read-only: every non-root Longhorn consumer in the fleet sets
     fsGroup) = the init-copy-files seeding fails EACCES on every write,
     silently (rsync exit 23 tolerated by the command's own guard; the
     init container exits 0 having seeded nothing; the pod then boots an
     empty webroot). Fixed with `fsGroup: 33` +
     `fsGroupChangePolicy: OnRootMismatch` (house pattern).
- **Empirical evidence** (podman, pinned core image, simulated PVC;
  artifacts under `.scratch/`, fixture tar `misp-fix2-fixture.tar`): fresh
  root:root volume + uid 33 → all writes EACCES, init exits 0, volume
  stays empty; seeded fixture + chart command → changed file updated only
  via the accidental `rsync -a`, upstream-removed file lingers, `.git`
  never syncs (glob skips dotfiles); seeded fixture + replacement command
  → changed updated, removed deleted, dotfiles synced, config salt /
  attachments / tmp / .gnupg / gpg.asc / lost+found all survive, exit 0
  with zero stderr, and a second run is a byte-level no-op (dry-run
  itemize empty).

### Verified upstream facts (citations)

- SEI chart frozen: no tag past v5.0.1; main == v5.0.1 for the deployment
  surface; zero open issues/PRs: `.scratch/misp-mr-check/upstream-state.md` §1.
- Split boundary: core v2.5.45 last monolith (2026-09-02 build), v2.5.46
  first distributed; no monolith tag since; nginx image line starts at
  v2.5.46: upstream-state.md §2 (README's "v2.5.50" is wrong; corrected in
  step 11).
- Pairing today: `CORE_TAG=v2.5.54`, `MODULES_TAG=v3.1.7` (template.env);
  nginx tagged with CORE_TAG (docker-bake.hcl); all images amd64+arm64.
  Source: upstream-state.md §2. Digests fetched live 2026-12-10 (this plan).
- Chart facts: `kubernetes/helm-chart` chart 1.0.0 / appVersion 2.5.27
  (stale placeholder), not published to any registry, no repo tags → commit
  pin; vendored subcharts mariadb 20.5.3 / valkey 1.0.2 / common 2.31.4;
  Ingress-only; placeholder image values: upstream-state.md §3, confirmed
  against the local clone @ eb289ff.
- FASTCGI fix upstream: commit `9eef553` (2026-12-07, #432) added the
  FASTCGI env defaults to the chart values (git log -S in the clone); the
  2026-11-05 "chart never sets FASTCGI_LISTEN_STATUS" finding in
  `.scratch/misp-chart-research/split-wiring.md` predates it. **The pin
  commit includes the fix.**
- Image contracts: nginx listens 8080/8443, requires BASE_URL + FASTCGI env
  (templates envsubst'd, unset vars fail config-test); core FPM :9002, fpm
  status :9003 only when `FASTCGI_LISTEN_STATUS` non-empty; `ADMIN_KEY`
  non-empty → `change_authkey 1` unless it already matches;
  `AUTOGEN_ADMIN_KEY=true` only regenerates when user 1 has no valid key.
  Sources (read at the pin commit): `nginx/files/*`, `core/files/entrypoint*.sh`,
  `core/files/configure_misp.sh` (read at the pin commit).
- Live-state facts (kubectl, read-only, 2026-12-10): STS `mariadb` selector
  lacks `part-of` (immutable mismatch vs 20.5.3); Deployment `misp` selector
  `{app, instance, name}` (immutable mismatch vs the new chart's
  `{component, part-of}`); `attachments_dir = /var/www/MISP/app/files`
  (cake getSetting); `misp-attachments` PVC holds 20K (`lost+found`);
  CronJobs read secret `mariadb`; modules service 6666 but live
  `MISP_MODULE_URL` is port-less.
- Values provenance: the embedded block is draft 5, rendered clean (23 docs,
  no duplicate env keys, no istio labels): `.scratch/misp-migration-draft-values5.yaml`
  and `.scratch/misp-render5.yaml`.

### Risks & rollback

- **Schema migrations on first boot** (the 2026-10-19 lesson): v2.5.54 runs
  migrations before probes fire. Mitigations: step 2 backup is a hard gate;
  startup probe budget raised to 600s (D5 block) so migrations don't
  kill-loop; Recreate strategy means one pod, no rolling mix.
- **Rollback runbook** (if the rollout fails or the schema is poisoned):
  1. `flux -n misp suspend helmrelease misp` (stop the remediation loop).
  2. Git-revert the MR; re-run the same cutover deletes (the old chart's
     STS/Deployment selectors are equally immutable in reverse):
     `kubectl -n misp delete statefulset mariadb --cascade=foreground;
kubectl -n misp delete deployment misp misp-modules; kubectl -n misp
delete svc misp-modules; kubectl -n misp delete httproute misp`, then
     resume Flux. Core returns to v2.5.44/monolith.
  3. If the API 500s on the reverted stack (migrated schema, Oct-19 class):
     restore the step-2 dump per the README "Backups" procedure (proven
     2026-10-20: 554MB gz / 3.5GB SQL restore). The corpus is then at the
     pre-migration state; any events created in the window are lost (single
     operator, accepted).
  4. `misp-attachments` (empty) is unrecoverable by design (D4); kopia has
     its snapshots if ever needed.
- **Race noise at cutover**: one failed reconcile cycle is expected while
  helm and kustomize fight over `misp-modules`/`httproute` ownership; the
  step-16 pre-deletes make this a non-event. If reconcile stays failed >10
  min, read the helmrelease events before touching anything.
- **Known-benign leftovers**: chart-rendered Secret `misp-valkey` (random
  password, no consumers: D8) and `misp-supervisor` (chart-internal worker
  control). Documented in the README.
- **Session invalidation**: the fresh `misp-data` PVC regenerates
  `config.php` with a new random `Security.salt` (the old one was ephemeral
  anyway: every pod restart rotated it; live `encryption_key` is empty).
  One re-login via authentik at cutover; API keys are bcrypt hashes in the
  DB and are unaffected.

### MR sizing

~700–800 changed lines across 12 files (helmrelease rewrite ~380 with
comments, httproute ~30, misp-modules ~100, cronjobs ~8, kustomization ~4,
backup.yaml ~10, renovate.json ~12, misp.yaml ~15, README ~150,
externalsecret.yaml −40). Single MR, under the ~1000-line guidance. If the
README rewrite balloons, split it into a follow-up docs MR: do not split
the manifest changes from the cutover runbook they document.

### Open questions (planning-time; none block execution)

1. **D4 confirmation**: dropping the (verified-empty) `misp-attachments`
   PVC diverges from the original brief ("existing PVCs … rebind"). The
   empty-PVC finding is live-verified; confirm before cutover if you want
   the volume snapshotted first.
2. Modules/core pairing on future bumps stays policy, not tooling.
   Renovate cannot verify API compat; the grouped core+nginx MR and the
   modules MR are reviewed separately by design.
3. Whether to tighten `misp.startup.failure` after the migration boot
   (step 18): cosmetic, operator call.
