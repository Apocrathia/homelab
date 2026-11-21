# OpenTAXII

TAXII server for the homelab threat-intel exchange. Serves both TAXII 1.x and TAXII 2.1; the OpenCanary triage lane pushes STIX indicators here and OpenCTI's taxii2 connector pulls them into the knowledge graph (see [Feeders](#feeders)).

> **Navigation**: [← Back to Security README](../README.md)

## Overview

This deployment includes:

- OpenTAXII served by gunicorn on port 9000, internal ClusterIP only
- PostgreSQL via CloudNativePG (both persistence and auth tables - no SQLite, no `/data` volume)
- TAXII 1.x services and one collection preloaded from a `data-configuration.yml` ConfigMap on every boot
- TAXII 2.1 enabled by default (api roots/collections created via CLI, see below)
- Two live feeders: the `opencanary-stix-push` CronJob and the `misp-stix-push` CronJob pushing STIX 2.1 content into the public-write `stix-feed` collection ([Feeders](#feeders))

## Image and TAXII support matrix

The upstream image ships both TAXII implementations in every recent tag; what differs is whether TAXII 2.1 is switched on by default:

| Tag                     | TAXII 1.0/1.1 | TAXII 2.1      | Notes                                                                                                |
| ----------------------- | ------------- | -------------- | ---------------------------------------------------------------------------------------------------- |
| `0.9.3` (stable, 2022)  | on            | off by default | gunicorn 20.0.4 (CVE-2024-1135), Python 3.9 EOL; needs a full `opentaxii.yml` override to enable 2.1 |
| `0.10.0b1` (beta, 2026) | on            | on by default  | gunicorn 22.0.0, Python 3.10; current upstream line                                                  |

Deployed tag: `0.10.0b1`. The beta label is the tradeoff; it buys TAXII 2.1 out of the box (0.9.3 requires hand-maintaining the entire config to get it), current gunicorn, and the fixes queued for 0.10.0. If it misbehaves, dropping to `0.9.3` means losing default TAXII 2.1.

OpenCTI's TAXII2 connector only speaks TAXII 2.0/2.1, and MISP-to-OpenCTI exchange is STIX 2.x, so TAXII 2.1 is the one that matters for the integration path.

## Access

No external route. TAXII clients speak basic auth or bearer tokens; an Authentik proxy would break them. In-cluster only:

```text
http://opentaxii.opentaxii.svc.cluster.local:9000
```

| Endpoint              | Purpose                             |
| --------------------- | ----------------------------------- |
| `/taxii2/`            | TAXII 2.1 discovery (anonymous)     |
| `/services/discovery` | TAXII 1.x discovery (anonymous)     |
| `/management/health`  | Liveness/readiness probe target     |
| `/management/auth`    | POST username/password -> JWT token |

## Configuration

The image entrypoint generates `/tmp/opentaxii.yml` from `DATABASE_*` and `AUTH_DATABASE_*` env vars and points both TAXII servers at CNPG (`opentaxii-postgres-rw.opentaxii.svc.cluster.local`). TAXII 1.x services/collections come from the `opentaxii-data-configuration` ConfigMap (`config/data-configuration.yml`), synced by `opentaxii-sync-data` on every boot.

Any `OPENTAXII_*` env var overrides config keys (`__` separates nesting). See `helmrelease.yaml` for the full set.

### Secrets

1Password item `vaults/Secrets/items/opentaxii-secrets` provides:

- `username`, `password` - CNPG bootstrap and app database login
- `auth-secret` - JWT signing secret for `/management/auth` (the entrypoint default is a known string)

## Authentication

One account exists: the non-admin `opencti-taxii2` service account for the OpenCTI taxii2 connector's authenticated pull. That account cannot be declared in `data-configuration.yml` (its password must not land in git), and `opentaxii-sync-data` prunes accounts not declared there on every boot - so accounts created out-of-band die on the next container restart. A postStart lifecycle hook in `helmrelease.yaml` re-ensures the account after sync-data completes, using the `taxii2-username` / `taxii2-password` fields of the `opentaxii-secrets` 1Password item. The public collection is not enough for that client: the connector's requests-based client always sends a basic-auth header (`HTTPBasicAuth(None, None)` with no credentials configured), and OpenTAXII 401s well-formed basic auth against a missing account. Anonymous headerless access still applies to the public TAXII 2.1 collection and the TAXII 1.x services - `authentication_required: no` on the 1.x side grants anonymous full access (fine while the service is reachable only inside the cluster), and `stix-feed` keeps public read + public write. Accounts stay optional for every other feeder.

When a feeder needs real auth, create accounts out-of-band:

```bash
kubectl exec -n opentaxii deploy/opentaxii -- \
  opentaxii-create-account --username <user> --password <pw>
```

Then flip `authentication_required: yes` on the affected services in `config/data-configuration.yml`.

## TAXII 2.1 bootstrap

TAXII 2.1 api roots and collections are not part of `data-configuration.yml`; they are created via CLI once (commands kept for re-bootstrap), then feeders point at `/taxii2/<api-root-id>/`:

```bash
kubectl exec -n opentaxii deploy/opentaxii -- \
  opentaxii-add-api-root --title Default --description "Default api root" --default --public
kubectl exec -n opentaxii deploy/opentaxii -- \
  opentaxii-add-collection --rootid <api-root-id> --title "stix-feed" --public
```

Live bootstrap state:

- api root `9d2329b4-6a06-4f01-9c94-a2c3e6d1a501` - title "Default", default + public
- collection `952c801c-e4c8-4316-a565-5f97221e799f` - title "stix-feed", public read + public write

The OpenCTI taxii2 import connector consumes discovery at `http://opentaxii.opentaxii.svc.cluster.local:9000/taxii2/` with collections defaulting to `*.*` (polls the single api root/collection), so no per-collection env is needed.

### Feeders

- **`opencanary-stix-push` (shipped)**: CronJob in the [opencanary](../opencanary/README.md) namespace, every 15 minutes - Loki triage of honeypot attacker alerts into one STIX 2.1 indicator per event, POSTed anonymously to `stix-feed` (public write; deterministic `uuid5` ids make lookback-overlap re-POSTs storage no-ops). Mechanism and verify commands: opencanary README.
- **`misp-stix-push` (shipped)**: CronJob in the [misp](../misp/README.md) namespace, hourly - MISP `restSearch` STIX 2.1 export of published events (one request per event, byte-capped envelopes), re-wrapped into TAXII 2.1 and POSTed anonymously to `stix-feed` (public write; misp-stix derives STIX ids from MISP uuids, so re-pushes are storage no-ops). First push is scope-gated to a single event pending the operator's double-import verdict against the direct MISP connector; mechanism, scope knob, and verify commands: MISP README.

Verify collection content:

```bash
kubectl exec -n opentaxii opentaxii-postgres-1 -- psql -U postgres -d opentaxii \
  -t -c "select count(*) from opentaxii_stixobject"

kubectl run -it --rm curl --image=curlimages/curl -n opentaxii -- \
  curl -s -H "Accept: application/taxii+json;version=2.1" \
  http://opentaxii.opentaxii.svc.cluster.local:9000/taxii2/9d2329b4-6a06-4f01-9c94-a2c3e6d1a501/collections/952c801c-e4c8-4316-a565-5f97221e799f/objects/
```

## Dashboard

`grafana/dashboard.json` ships "OpenTAXII Workload", a Grafana dashboard in the **Security** folder, managed by grafana-operator:

- Pod CPU and memory (working set) for the deployment
- Container restarts stat
- gunicorn/opentaxii JSON log volume by level (Loki)

The image runs gunicorn with access logging off, so there is no per-request log stream; gatus probes `/management/health` for availability.

## Troubleshooting

```bash
# Pod status
kubectl get pods -n opentaxii

# Application logs
kubectl logs -n opentaxii deploy/opentaxii -f

# Health check
kubectl run -it --rm curl --image=curlimages/curl -n opentaxii -- \
  curl -s http://opentaxii.opentaxii.svc.cluster.local:9000/management/health

# TAXII 2.1 discovery
kubectl run -it --rm curl --image=curlimages/curl -n opentaxii -- \
  curl -s http://opentaxii.opentaxii.svc.cluster.local:9000/taxii2/
```

The entrypoint prints `cp: cannot create regular file '/opentaxii.yml'` on every boot - expected under non-root; the working config is `/tmp/opentaxii.yml` via `OPENTAXII_CONFIG`.

CNPG-restart stale-pool flake: after a postgres pod restart, the gunicorn app pool can hold dead SSL connections and serve 500s - log signature `psycopg2.OperationalError: SSL SYSCALL error / decryption failed or bad record mac`. Requests self-heal as SQLAlchemy invalidates the poisoned connections (retries succeed ~9/10). Durable fix: `pool_pre_ping` is wired for all three DB pools via the `OPENTAXII_*__PARAMETERS__POOL_PRE_PING` env vars in `helmrelease.yaml` (config `parameters:` keys map 1:1 to the API constructor kwargs, which flow through `**engine_parameters` into `create_engine`); the manual remedy remains `kubectl rollout restart deploy/opentaxii -n opentaxii`.

Account missing after a restart (connector 401s with correct creds): the postStart hook should heal it within ~a minute of pod start. Manual remedy:

```bash
kubectl exec -n opentaxii deploy/opentaxii -- \
  opentaxii-create-account --username <user> --password <pw>
```

Hook failures are logged in pod events/logs but never crash the container.

## References

- [OpenTAXII GitHub repository](https://github.com/EclecticIQ/OpenTAXII) - source and issues
- [OpenTAXII documentation](https://opentaxii.readthedocs.io/en/latest/) - install, configuration, docker pages
- [Changelog](https://github.com/EclecticIQ/OpenTAXII/blob/master/CHANGES.rst) - TAXII version support history
- [OpenCTI TAXII 2 connector](https://github.com/OpenCTI-Platform/connectors/tree/master/external-import/taxii2) - import consumer of this server, deployed via the opencti HelmRelease `connectors:` list
