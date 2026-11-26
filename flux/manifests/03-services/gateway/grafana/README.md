# Envoy WAF Grafana Dashboard

The Coraza WAF dashboard for the Envoy gateway fleets (WAF metrics from
Mimir, rule hits from Loki), imported into the Security folder. WAF rule
series exist only on fleets with a WAF policy attached (`main-gateway`
today); every fleet contributes the envoy memory panels.
`grafana.yaml` is the GrafanaDashboard CR; `kustomization.yaml` packages
`dashboard.json` into the `envoy-waf-dashboard` ConfigMap it points at.

> **Navigation**: [← Back to Gateway README](../README.md)
