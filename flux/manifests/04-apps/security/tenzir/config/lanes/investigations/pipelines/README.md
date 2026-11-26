# investigations pipelines

| Pipeline                                                                 | Role                                              |
| ------------------------------------------------------------------------ | ------------------------------------------------- |
| [`investigations-ingest-http.tql`](./investigations-ingest-http.tql)     | :8080 agent write lane → `investigations.records` |
| [`investigations-attest-verify.tql`](./investigations-attest-verify.tql) | hourly per-case record_integrity walk             |
