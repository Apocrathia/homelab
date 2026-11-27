# tetragon pipelines

| Pipeline                                                     | Role                                                      |
| ------------------------------------------------------------ | --------------------------------------------------------- |
| [`tetragon-ingest-http.tql`](./tetragon-ingest-http.tql)     | :4318 OTLP HTTP listener (parallelism 4) → `tetragon.raw` |
| [`tetragon-ocsf.tql`](./tetragon-ocsf.tql)                   | tetragon → OCSF + windowed attest → `ocsf.events`         |
| [`tetragon-attest-verify.tql`](./tetragon-attest-verify.tql) | hourly record_integrity walk over the tetragon class set  |
