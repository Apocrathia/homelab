# misp stix_push tests

Stdlib-only behavior test for
[`misp_stix_push.py`](../misp_stix_push.py): runs the script as a subprocess
against a fake MISP (canned `/events/index` minimal rows and per-event
`restSearch` stix2 bundles) and a fake OpenTAXII (scripted 202-clean /
202-dirty-job / 504 / hang responses), asserting exit codes,
count-and-continue failure accounting, the scope filters in the MISP request
bodies, the auth split (MISP key only on MISP requests, anonymous TAXII
POSTs), and the POSTed TAXII 2.1 envelopes including byte-budget chunking.
No framework, no fixtures, no cluster access.

```bash
python3 tests/test_misp_stix_push.py
```

> **Navigation**: [← Back to MISP README](../README.md)
