# netflow pipelines

| Pipeline                                                   | Role                                                                |
| ---------------------------------------------------------- | ------------------------------------------------------------------- |
| [`netflow-ingest.tql`](./netflow-ingest.tql)               | :2055 UDP → OCSF Network Activity + enrich + attest → `ocsf.events` |
| [`netflow-attest-verify.tql`](./netflow-attest-verify.tql) | hourly record_integrity walk, chain-scoped                          |
| [`opencti-osint-loader.tql`](./opencti-osint-loader.tql)   | 5021 read-back → this deployment's `ocsf-osint` context             |
