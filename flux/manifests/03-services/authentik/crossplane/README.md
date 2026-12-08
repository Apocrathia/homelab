# Authentik crossplane substrate

> **Navigation**: [← Back to Authentik README](../README.md)

The shared pieces every provider-opentofu workspace in ns authentik
consumes. Not tiles, not app units: substrate.

- `authentik-terraform-token.yaml`: the OnePasswordItem rendering the
  scoped service-account token every unit's ProviderConfig materializes
  as `authentik-token` in its tofu workdir. That Secret must outlive any
  single unit.
