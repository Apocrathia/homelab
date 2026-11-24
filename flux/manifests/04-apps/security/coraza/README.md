# Coraza Playground

Local mirror of the Coraza Playground (`playground.coraza.io`), the
browser-based WAF testing tool for writing SecLang rules. An init container
fetches the site into nginx, and Authentik proxies the Gateway HTTPRoute at
`coraza.gateway.services.apocrathia.com`.

The Coraza WAF itself runs as `coraza-proxy-wasm` inside the Envoy gateways
([`envoyextensionpolicy.yaml`](../../../03-services/gateway/envoyextensionpolicy.yaml));
this namespace hosts only the playground mirror, hence the
`coraza-playground` resource names.

> **Navigation**: [← Back to Security README](../README.md)
