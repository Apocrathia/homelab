---
title: "from_tcp"
canonical: https://tenzir.com/docs/reference/operators/from_tcp
source: https://tenzir.com/docs/reference/operators/from_tcp.md
section: "Docs"
---

# from_tcp

> Connects to a remote TCP or TLS endpoint and receives events.

Connects to a remote TCP or TLS endpoint and receives events.

```tql
from_tcp endpoint:string, [tls=record, { … }]
```

## Description

Connects to the specified TCP endpoint as a client and reads bytes from the connection, running them through an optional nested pipeline.

If the connection fails, the operator retries with exponential backoff.

### `endpoint: string`

The remote endpoint to connect to. Must be of the form `[tcp://]<hostname>:<port>`.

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

### `{ … } (optional)`

The pipeline to run for the TCP connection. Use this to parse the incoming byte stream into events, for instance `{ read_json }`.

Inside the pipeline, the `$peer` variable is available as a record with the following fields:

| Field  | Type    | Description                        |
| ------ | ------- | ---------------------------------- |
| `ip`   | `ip`    | The IP address of the remote peer  |
| `port` | `int64` | The port number of the remote peer |

## Examples

### Connect to a remote server and read JSON

```tql
from_tcp "example.org:4000" {
  read_json
}
```

### Connect with TLS

```tql
from_tcp "example.org:4443", tls={} {
  read_json
}
```

### Connect with TLS and a custom CA certificate

```tql
from_tcp "example.org:4443", tls={cacert: "ca.pem"} {
  read_json
}
```

## See Also

* [`to_tcp`](to_tcp.md)
* [`accept_tcp`](accept_tcp.md)
* [`serve_tcp`](serve_tcp.md)
* [`from_unix_socket`](from_unix_socket.md)
* [TCP](https://tenzir.com/product/integrations/tcp.md)

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
