# core pipelines

| Pipeline                                                             | Role                                                                     |
| -------------------------------------------------------------------- | ------------------------------------------------------------------------ |
| [`authentik-pull.tql`](./authentik-pull.tql)                         | authentik events API pull → `authentik.raw`                              |
| [`authentik-ocsf.tql`](./authentik-ocsf.tql)                         | authentik → OCSF + attest → `ocsf.events`                                |
| [`detection-attest-verify.tql`](./detection-attest-verify.tql)       | hourly record_integrity walk over the core class set                     |
| [`fleet-assets-pull.tql`](./fleet-assets-pull.tql)                   | Fleet host inventory → OCSF 5001 → `ocsf.events`                         |
| [`fleet-assets-loader.tql`](./fleet-assets-loader.tql)               | latest-per-uuid 5001 read-back → `fleet_assets` context                  |
| [`fleet-ocsf.tql`](./fleet-ocsf.tql)                                 | fleet osquery rows → OCSF Base Event + attest → `ocsf.events`            |
| [`http-ingest.tql`](./http-ingest.tql)                               | :8080 listener → fleet osquery / trivy envelopes                         |
| [`k8s-audit-ingest-grpc.tql`](./k8s-audit-ingest-grpc.tql)           | :4317 OTLP gRPC listener → `k8s-audit.raw`                               |
| [`k8s-audit-ingest-http.tql`](./k8s-audit-ingest-http.tql)           | :4318 OTLP HTTP listener → `k8s-audit.raw`                               |
| [`k8s-audit-ocsf.tql`](./k8s-audit-ocsf.tql)                         | k8s audit → OCSF API Activity + attest → `ocsf.events`                   |
| [`opencti-osint-loader.tql`](./opencti-osint-loader.tql)             | 5021 read-back → `ocsf-osint` context                                    |
| [`opencti-taxii-factory-poll.tql`](./opencti-taxii-factory-poll.tql) | TAXII added_after polls → `ocsf.events` (5021)                           |
| [`opencti-taxii-factory-walk.tql`](./opencti-taxii-factory-walk.tql) | daily TAXII full walk → `ocsf.events` (5021)                             |
| [`sigma-detect.tql`](./sigma-detect.tql)                             | sigma over the `ocsf` bus (rules from package constants) → `ocsf.events` |
| [`trivy-ocsf.tql`](./trivy-ocsf.tql)                                 | trivy reports → OCSF findings + attest → `ocsf.events`                   |
