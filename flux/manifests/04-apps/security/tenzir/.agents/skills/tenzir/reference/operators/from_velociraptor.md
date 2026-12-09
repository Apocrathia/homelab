---
title: "from_velociraptor"
canonical: https://tenzir.com/docs/reference/operators/from_velociraptor
source: https://tenzir.com/docs/reference/operators/from_velociraptor.md
section: "Docs"
---

# from_velociraptor

> Submits VQL to a Velociraptor server and returns the response as events.

Submits VQL to a Velociraptor server and returns the response as events.

```tql
from_velociraptor [request_name=string, org_id=string, max_rows=int,
                   subscribe=string, query=string, max_wait=duration, profile=string]
```

## Description

The `from_velociraptor` input operator provides a request-response interface to a [Velociraptor](https://docs.velociraptor.app) server:

Velociraptor

The pipeline operator is the client and it establishes a connection to a Velociraptor server. The client request contains a query written in the [Velociraptor Query Language (VQL)](https://docs.velociraptor.app/docs/vql), a SQL-inspired language with a `SELECT .. FROM .. WHERE` structure.

You can either send a raw VQL query via `from_velociraptor query "<vql>"` to a server and processs the response, or hook into a continuous feed of artifacts via `from_velociraptor subscribe <artifact>`. Whenever a hunt runs that contains this artifact, the server will forward it to the pipeline and emit the artifact payload in the response field `HuntResults`.

All Velociraptor client-to-server communication is mutually authenticated and encrypted via TLS certificates. This means you must provide client-side certificate, which you can generate as follows. (Velociraptor ships as a static binary that we refer to as `velociraptor-binary` here.)

1. Create a server configuration `server.yaml`:

   ```bash
   velociraptor-binary config generate > server.yaml
   ```

2. Create an API client:

   ```bash
   velociraptor-binary -c server.yaml config api_client name tenzir client.yaml
   ```

   Pass the values of the generated `client.yaml` to your deployment as environment variables, so that the operator can find them:

   | Key in `client.yaml`    | Variable                                              |
   | ----------------------- | ----------------------------------------------------- |
   | `api_connection_string` | `TENZIR_PLUGINS__VELOCIRAPTOR__API_CONNECTION_STRING` |
   | `ca_certificate`        | `TENZIR_PLUGINS__VELOCIRAPTOR__CA_CERTIFICATE`        |
   | `client_cert`           | `TENZIR_PLUGINS__VELOCIRAPTOR__CLIENT_CERT`           |
   | `client_private_key`    | `TENZIR_PLUGINS__VELOCIRAPTOR__CLIENT_PRIVATE_KEY`    |

   The certificates and the key span several lines. Our guide on adding a deployment shows how to set variables on a [self-hosted deployment](../../guides/add-a-deployment.md#change-the-settings-of-a-self-hosted-deployment) and on a [Tenzir-hosted deployment](../../guides/add-a-deployment.md#set-environment-variables-of-a-tenzir-hosted-deployment), which takes a value that spans lines as a JSON string.

3. Run the frontend with the server configuration:

   ```bash
   velociraptor-binary -c server.yaml frontend
   ```

Now you are ready to run VQL queries!

### `request_name = string (optional)`

An identifier for the request to the Velociraptor server.

Defaults to a randoum UUID.

### `org_id = string (optional)`

The ID of the Velociraptor organization.

Defaults to `"root"`.

### `query = string (optional)`

The [VQL](https://docs.velociraptor.app/docs/vql) query string.

### `max_rows = int (optional)`

The maxium number of rows to return in a the stream gRPC messages returned by the server.

Defaults to `1000`.

### `subscribe = string (optional)`

Subscribes to a flow artifact.

This option generates a larger VQL expression under the hood that creates one event per flow and artifact. The response contains a field `HuntResult` that contains the result of the hunt.

### `max_wait = duration (optional)`

Controls how long to wait before releasing a partial result set.

Defaults to `1s`.

### `profile = string (optional)`

Specifies the configuration profile for the Velociraptor instance. This enables connecting to multiple Velociraptor instances from the same Tenzir deployment.

To define a profile, put `PROFILES__<PROFILE>__` in front of the key in each variable of the connection. These variables define the profile `prod-eu`, because the deployment lowercases the name and turns `_` into `-`:

```sh
TENZIR_PLUGINS__VELOCIRAPTOR__PROFILES__PROD_EU__API_CONNECTION_STRING=...
TENZIR_PLUGINS__VELOCIRAPTOR__PROFILES__PROD_EU__CA_CERTIFICATE=...
TENZIR_PLUGINS__VELOCIRAPTOR__PROFILES__PROD_EU__CLIENT_CERT=...
TENZIR_PLUGINS__VELOCIRAPTOR__PROFILES__PROD_EU__CLIENT_PRIVATE_KEY=...
```

If profiles are defined, the operator defaults to the first profile.

## Optimizations

The operators that follow `from_velociraptor` always run in Tenzir. A VQL query may have effects, such as collecting artifacts, that a filter or a limit in the query would change. `max_rows` only sizes the batches of the response.

## Examples

### Show all processes

```tql
from_velociraptor query="select * from pslist()"
```

### Subscribe to a hunt flow containing the `Windows` artifact

```tql
from_velociraptor subscribe="Windows"
```

## See Also

* [Velociraptor](https://tenzir.com/product/integrations/velociraptor.md)

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
