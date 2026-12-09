---
title: "secret"
canonical: https://tenzir.com/docs/reference/functions/secret
source: https://tenzir.com/docs/reference/functions/secret.md
section: "Docs"
---

# secret

> Use the value of a secret.

Use the value of a secret.

```tql
secret(name:string) -> secret
```

## Description

Tenzir resolves the secret once, before the first event arrives. On a deployment connected to the Tenzir Platform, Tenzir resolves managed secrets from the platform’s secret store (and checks local environment or configuration secrets where configured). If the secret cannot be found, an error is raised.

See [Secrets](../../explanations/secrets.md) for more details.

### `name: string`

The name of the secret to use. This must be a constant.

## Legacy Model

The configuration option `tenzir.legacy-secret-model` changes the behavior of the `secret` function to return a `string` instead of a `secret`.

The legacy model only allows using secrets from local configuration. No secrets from the Tenzir Platform’s secret store will be available.

We do not recommend enabling this option.

## Examples

### Using secrets in an operator

```tql
accept_tcp "127.0.0.1:4000" {
  read_ndjson
}
to_splunk "https://localhost:8088", hec_token=secret("splunk-hec-token")
```

### Secrets cannot be stored in events

```tql
from {}
x = secret("geheim")
```

```tql
{x: "***"}
```

Tenzir stores the string `"***"` instead of the secret and emits a warning. Pass the secret directly to the operator or function that uses it.

## See Also

* [`config`](config.md)
* [`env`](env.md)

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
