---
title: "config"
canonical: https://tenzir.com/docs/reference/functions/config
source: https://tenzir.com/docs/reference/functions/config.md
section: "Docs"
---

# config

> Reads Tenzir’s configuration.

Reads Tenzir’s configuration.

```tql
config() -> record
```

## Description

The `config` function retrieves Tenzir’s configuration. A deployment takes it from the `TENZIR_*` environment variables of its host, as our guide on [changing the settings of a self-hosted deployment](../../guides/add-a-deployment.md#change-the-settings-of-a-self-hosted-deployment) shows. A variable such as `TENZIR_TLS__TLS_MIN_VERSION` becomes the field `tenzir.tls.tls-min-version`. Our reference on [deployment settings](../deployment.md) lists the naming rules and the settings that a deployment acts on.

Note that the `tenzir.secrets`, `tenzir.token` and `caf` options are omitted from the returned record. The former to avoid leaking secrets, the latter as it only contains internal performance-related that are developer-facing and should not be relied upon within TQL.

## Examples

### Provide a name mapping in the environment

Start the deployment with these variables:

```sh
TENZIR_FLAGS__DE=🇩🇪 TENZIR_FLAGS__US=🇺🇸 tenzir up laptop
```

```tql
let $flags = config().tenzir.flags
from (
  {country: "de"},
  {country: "us"},
  {country: "uk"},
)
select flag = $flags.get(country, "unknown")
```

```tql
{flag: "🇩🇪"}
{flag: "🇺🇸"}
{flag: "unknown"}
```

## See Also

* [`env`](env.md)
* [`secret`](secret.md)
* [`version`](version.md)

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
