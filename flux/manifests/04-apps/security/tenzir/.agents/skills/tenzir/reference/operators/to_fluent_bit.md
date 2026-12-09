---
title: "to_fluent_bit"
canonical: https://tenzir.com/docs/reference/operators/to_fluent_bit
source: https://tenzir.com/docs/reference/operators/to_fluent_bit.md
section: "Docs"
---

# to_fluent_bit

> Sends events via Fluent Bit.

Sends events via Fluent Bit.

```tql
to_fluent_bit plugin:string, [options=record, fluent_bit_options=record,
              tls=record]
```

## Description

The `to_fluent_bit` operator acts as a bridge into the [Fluent Bit](https://docs.fluentbit.io) ecosystem, making it possible to send events to Fluent Bit [output plugin](https://docs.fluentbit.io/manual/pipeline/outputs).

An invocation of the `fluent-bit` commandline utility

```bash
fluent-bit -o plugin -p key1=value1 -p key2=value2 -p…
```

translates to our `to_fluent_bit` operator as follows:

```tql
to_fluent_bit "plugin", options={key1: value1, key2:value2, …}
```

Read from Fluent Bit

You can acquire events from Fluent Bit using the [`from_fluent_bit`](from_fluent_bit.md) operator.

### `plugin: string`

The name of the Fluent Bit plugin.

Run `fluent-bit -h` and look under the **Outputs** section of the help text for available plugin names. The web documentation often comes with an example invocation near the bottom of the page, which also provides a good idea how you could use the operator.

### `options = record (optional)`

Sets plugin configuration properties.

The key-value pairs in this record are equivalent to `-p key=value` for the `fluent-bit` executable.

### `fluent_bit_options = record (optional)`

Sets global properties of the Fluent Bit service. E.g., `fluent_bit_options={flush:1, grace:3}`.

Consult the list of available [key-value pairs](https://docs.fluentbit.io/manual/administration/configuring-fluent-bit/classic-mode/configuration-file#config_section) to configure Fluent Bit according to your needs.

To set a service property for every pipeline of a deployment, set the environment variable `TENZIR_PLUGINS__FLUENT_BIT__<PROPERTY>` of the deployment, such as `TENZIR_PLUGINS__FLUENT_BIT__FLUSH=1`. A property in `fluent_bit_options` takes precedence. Our reference on [deployment settings](../deployment.md#plugins-and-schemas) describes how variables become settings.

### `tls = record (optional)`

TLS configuration. Provide an empty record (`tls={}`) to enable TLS with defaults or set fields to customize it.

```tql
{
  skip_peer_verification: bool, // skip certificate verification.
  cacert: string,               // CA bundle to verify peers.
  certfile: string,             // client certificate to present.
  keyfile: string,              // private key for the client certificate.
  min_version: string,          // minimum TLS version (`"1.0"`, `"1.1"`, `"1.2"`, "1.3"`).
  ciphers: string,              // OpenSSL cipher list string.
  client_ca: string,            // CA to validate client certificates.
  require_client_cert: bool,    // require clients to present a certificate.
}
```

The `client_ca` and `require_client_cert` options are only valid for operators that accept incoming client connections.

A field that the record leaves out takes its value from the deployment’s `TENZIR_TLS__*` environment variables, as our reference on [deployment settings](../deployment.md#tls-for-operators) describes. Without such a variable, the operator doesn’t use the field.

## Direct operator usage

Use `to_fluent_bit` directly to send events to Fluent Bit:

```tql
to_fluent_bit "plugin"
```

## Examples

### Slack

Send events to [Slack](https://docs.fluentbit.io/manual/pipeline/outputs/slack):

```tql
let $slack_hook = "https://hooks.slack.com/services/T00000000/B00000000/XXXXXXXXXXXXXXXXXXXXXXXX"
to_fluent_bit "slack", options={webhook: $slack_hook}
```

## See Also

* [`from_fluent_bit`](from_fluent_bit.md)
* [Fluent Bit](https://tenzir.com/product/integrations/fluent-bit.md)

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
