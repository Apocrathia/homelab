# Envoy WAF Grafana Dashboard

The Coraza WAF dashboard for the `main-gateway` Envoy fleet (WAF metrics
from Mimir, rule hits from Loki), imported into the Security folder.
`grafana.yaml` is the GrafanaDashboard CR; `kustomization.yaml` packages
`dashboard.json` into the `envoy-waf-dashboard` ConfigMap it points at.

> **Navigation**: [← Back to Gateway README](../README.md)
