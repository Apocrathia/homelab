---
title: "Deployment"
canonical: https://tenzir.com/docs/reference/deployment
source: https://tenzir.com/docs/reference/deployment.md
section: "Docs"
---

# Deployment

> A deployment is the program that runs your pipelines. You start one with tenzir up, which connects it to the platform and keeps its key and its state on your machine. The Docker installation and the deployments that Tenzir hosts run the same program. This page describes how a deployment connects to the platform and lists the settings that it reads from its environment.

A [deployment](../explanations/deployment.md) is the program that runs your pipelines. You start one with [`tenzir up`](cli.md#run-a-deployment-on-this-machine), which connects it to the platform and keeps its key and its state on your machine. The Docker installation and the deployments that Tenzir hosts run the same program. This page describes how a deployment connects to the platform and lists the settings that it reads from its environment.

## Connection to the platform

A deployment opens the connection to the platform itself, so it needs no inbound port and no public address. At startup, it learns the platform’s address, its own deployment id, and the file with its deployment key from the command that starts it. It then connects in these steps:

1. It asks the platform at `/.well-known/tenzir-platform` for the address of its gateway.
2. It opens a WebSocket to the gateway over HTTPS and authenticates with its deployment key. When the gateway rejects the key, the deployment reads the key file again, so a key that you replace takes effect without a restart.
3. It answers the platform’s requests through that WebSocket. Each request carries a short-lived token that the platform signed, which the deployment checks against the keys that the platform publishes.

Next to the WebSocket, the deployment calls the platform’s API with the same key: it sends its logs, its metrics, and the events of ad-hoc pipelines, and it fetches the secrets that its pipelines use. When the connection drops, the deployment keeps running its pipelines and reconnects in the background, as our explanation of [how deployments connect](../explanations/platform.md#how-deployments-connect) describes.

All of this traffic uses the [proxies](deployment.md#proxies) and the [TLS settings for the platform](deployment.md#platform-connection) from the environment that the deployment started with. The configuration that the platform delivers can’t change them, so a configuration can’t cut a deployment off from the platform that would deliver its fix.

## Settings

A deployment reads no configuration file, so you tune it with `TENZIR_*` environment variables. Our guide on adding a deployment shows how to set them on the host of a [self-hosted deployment](../guides/add-a-deployment.md#change-the-settings-of-a-self-hosted-deployment) and in the platform for a [Tenzir-hosted deployment](../guides/add-a-deployment.md#set-environment-variables-of-a-tenzir-hosted-deployment). The following sections explain how a variable becomes a setting and list the variables that a deployment acts on and the ones that it ignores.

### Names and values

Every `TENZIR_*` variable names a setting. The deployment reads it at startup, so a change takes effect when the deployment restarts. To get from the name of a variable to its setting, the deployment drops the `TENZIR_` prefix, splits the rest at `__` into levels, turns each remaining `_` into `-`, and lowercases the letters. Any setting that doesn’t start with `plugins.` or `caf.` gets `tenzir.` in front:

| Variable                               | Setting                             |
| -------------------------------------- | ----------------------------------- |
| `TENZIR_CONSOLE_VERBOSITY`             | `tenzir.console-verbosity`          |
| `TENZIR_TLS__SKIP_PEER_VERIFICATION`   | `tenzir.tls.skip-peer-verification` |
| `TENZIR_PLUGINS__PYTHON__CREATE_VENVS` | `plugins.python.create-venvs`       |

The settings of the AMQP, Fluent Bit, and Velociraptor plugins use `_` in their names, so the last level of such a setting keeps its underscores: `TENZIR_PLUGINS__AMQP__MAX_CHANNELS` sets `plugins.amqp.max_channels`.

A value has to match the type of its setting:

| Type     | Format                                                                   |
| -------- | ------------------------------------------------------------------------ |
| Boolean  | `true` or `false`; `1`, `yes`, and `on` or `0`, `no`, and `off` work too |
| Number   | a whole number, such as `10`                                             |
| Duration | a number with a unit, such as `30s` or `10min`                           |
| List     | items separated by commas, where `\,` is a comma inside an item          |
| PEM      | the content of a PEM file, starting with `-----BEGIN`, not its path      |

An empty variable counts as unset. When a value doesn’t fit its setting, the deployment starts anyway, ignores the variable, and logs a warning that names the variable but not its value. The deployment’s logs in the app show these warnings.

Pipelines see every setting through [`config`](functions/config.md), so a variable such as `TENZIR_ALERTING__CHANNEL` turns into `config().tenzir.alerting.channel`. The deployment itself acts only on the settings that this page lists. Pipelines can also read any variable as it is with [`env`](functions/env.md). Keep credentials in [secrets](../explanations/secrets.md) rather than in variables.

### Runtime

The platform shows how to update a self-hosted deployment based on what runs it. A deployment detects its runtime from its environment, and a variable overrides that:

| Variable                    | Description                                                                                                                                                                              |
| --------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `TENZIR_DEPLOYMENT_RUNTIME` | What runs the deployment, at most 64 characters. Without it, the deployment reports `ecs`, `kubernetes`, `docker`, `systemd`, or `unmanaged`. The Docker installer sets it to `compose`. |

### Logging

A deployment writes its logs to standard error and sends them to the platform:

| Variable                   | Description                                                                                                                                                                                                          |
| -------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `TENZIR_CONSOLE_VERBOSITY` | The lowest level that reaches standard error: `quiet`, `error`, `warning`, `info`, `verbose`, `debug`, or `trace`. Defaults to `info`. The logs that the deployment sends to the platform stay at `info` regardless. |

### Directories

A deployment keeps its pipelines and their state in the store that it starts with. Next to it, operators use two local directories:

| Variable                 | Description                                                                                                                                                                                                                                                                                                                                                                 |
| ------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `TENZIR_CACHE_DIRECTORY` | Files that the deployment can recreate, such as the virtual environments of the [`python`](operators/python.md) operator and the certificates from PEM variables. Defaults to the first directory in `$CACHE_DIRECTORY`, then `$XDG_CACHE_HOME/tenzir`, then `$HOME/.cache/tenzir`, then `tenzir-cache-<uid>` in the temporary directory. |
| `TENZIR_STATE_DIRECTORY` | Files that operators keep across restarts, such as the bookmarks of [`accept_wef`](operators/accept_wef.md). Defaults to the first directory in `$STATE_DIRECTORY`, then `tenzir.db` in the working directory.                                                                                                                            |

Under systemd, `CacheDirectory=` and `StateDirectory=` set `$CACHE_DIRECTORY` and `$STATE_DIRECTORY`, so a service needs neither variable.

### Proxies

A deployment sends the HTTP traffic of its operators and its own connection to the platform through a proxy when you configure one:

| Variable             | Fallback                     | Description                                                                |
| -------------------- | ---------------------------- | -------------------------------------------------------------------------- |
| `TENZIR_HTTP_PROXY`  | `HTTP_PROXY`, `http_proxy`   | The proxy for `http://` requests.                                          |
| `TENZIR_HTTPS_PROXY` | `HTTPS_PROXY`, `https_proxy` | The proxy for `https://` requests.                                         |
| `TENZIR_NO_PROXY`    | `NO_PROXY`, `no_proxy`       | Hosts, domains, and address ranges to reach directly, separated by commas. |

A proxy is a URL with the scheme `http` or `https`, a host, and an explicit port, such as `http://proxy.example.com:3128`. When a proxy doesn’t fit that format, the deployment logs a warning and connects directly. Operators always reach `localhost`, loopback, and link-local addresses directly. An empty `TENZIR_NO_PROXY` overrides `NO_PROXY` with an empty list, so that everything goes through the proxy. The deployment verifies an `https://` proxy against the general CA bundle that the [TLS settings](deployment.md#tls-for-operators) describe.

### TLS for operators

Operators that take a `tls` option, such as [`from_http`](operators/from_http.md), use these settings as their defaults. What you pass to an operator’s `tls` option takes precedence:

| Variable                             | Description                                                                                                                      |
| ------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------- |
| `TENZIR_TLS__ENABLE`                 | Whether operators use TLS when a pipeline doesn’t say. A boolean.                                                                |
| `TENZIR_TLS__SKIP_PEER_VERIFICATION` | Whether to accept any server certificate. A boolean, `false` by default. Use it only for testing.                                |
| `TENZIR_TLS__CACERT`                 | The CA certificates that verify servers, as PEM content.                                                                         |
| `TENZIR_TLS__CERTFILE`               | The path to the client certificate.                                                                                              |
| `TENZIR_TLS__KEYFILE`                | The path to the client’s private key.                                                                                            |
| `TENZIR_TLS__PASSWORD`               | The password that decrypts the private key.                                                                                      |
| `TENZIR_TLS__TLS_MIN_VERSION`        | The lowest TLS version to accept: `1.0`, `1.1`, `1.2`, or `1.3`.                                                                 |
| `TENZIR_TLS__TLS_CIPHERS`            | The ciphers to offer, as an OpenSSL cipher list.                                                                                 |
| `TENZIR_TLS__TLS_CLIENT_CA`          | The path to the CA certificate that verifies clients, for operators that accept connections.                                     |
| `TENZIR_TLS__REQUIRE_CLIENT_CERT`    | Whether operators that accept connections require a client certificate that the client CA signed. A boolean, `false` by default. |
| `TENZIR_CACERT`                      | The path to a CA bundle, used when `TENZIR_TLS__CACERT` is unset.                                                                |

Without either CA setting, the deployment uses the bundle in `SSL_CERT_FILE`, or else the bundle of the system. Settings that take a path need a file on the host, which only a self-hosted deployment can provide. On a deployment that Tenzir hosts, pass PEM content to `TENZIR_TLS__CACERT` as a JSON string, as the guide on [setting environment variables](../guides/add-a-deployment.md#set-environment-variables-of-a-tenzir-hosted-deployment) describes for values that span lines.

### Platform connection

The deployment’s own connection to the platform has TLS settings of its own. Each of these falls back to its counterpart for operators, so `TENZIR_TLS__SKIP_PEER_VERIFICATION` also turns off the verification of the platform unless you set the platform’s own variable:

| Variable                                           | Fallback                                                                            | Description                                                                              |
| -------------------------------------------------- | ----------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------- |
| `TENZIR_PLUGINS__PLATFORM__CACERT`                 | `TENZIR_TLS__CACERT`                                                                | The CA certificates that verify the platform, as PEM content.                            |
| `TENZIR_PLUGINS__PLATFORM__CERTFILE`               | `TENZIR_TLS__CERTFILE`                                                              | The path to a client certificate for the platform.                                       |
| `TENZIR_PLUGINS__PLATFORM__KEYFILE`                | `TENZIR_TLS__KEYFILE`                                                               | The path to the private key of that certificate.                                         |
| `TENZIR_PLUGINS__PLATFORM__TLS_MIN_VERSION`        | `TENZIR_TLS__TLS_MIN_VERSION`                                                       | The lowest TLS version to accept: `1.0`, `1.1`, `1.2`, or `1.3`.                         |
| `TENZIR_PLUGINS__PLATFORM__TLS_CIPHERS`            | `TENZIR_TLS__TLS_CIPHERS`                                                           | The ciphers to offer, as an OpenSSL cipher list.                                         |
| `TENZIR_PLUGINS__PLATFORM__SKIP_PEER_VERIFICATION` | `TENZIR_PLATFORM_SKIP_PEER_VERIFICATION`, then `TENZIR_TLS__SKIP_PEER_VERIFICATION` | Whether to accept any certificate from the platform. A boolean. Use it only for testing. |

Without a CA setting for the platform, the deployment verifies it like any other server, against `TENZIR_CACERT`, `SSL_CERT_FILE`, or the bundle of the system.

### Publishing and subscribing

A topic buffers events for each pipeline that subscribes to it. When a subscriber falls behind and its buffer fills up, the pipelines that publish to the topic wait for it:

| Variable                              | Description                                                                                                                                       |
| ------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------- |
| `TENZIR_DEMAND__MAX_ELEMENTS__EVENTS` | How many events a subscriber buffers before publishers wait for it, and how many a publisher collects before it sends them. Defaults to `260096`. |
| `TENZIR_DEMAND__MAX_BATCHES`          | How many batches a subscriber buffers before publishers wait for it, and how many a publisher collects before it sends them. Defaults to `10`.    |

### Plugins and schemas

A deployment loads its plugins and their settings at startup:

| Variable                                        | Description                                                                                                                                                                                                                                                                                                      |
| ----------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `TENZIR_DISABLE_PLUGINS`                        | Plugins not to load, as a list of their names.                                                                                                                                                                                                                                                                   |
| `TENZIR_SCHEMA_DIRS`                            | Additional directories with schema files, as a list.                                                                                                                                                                                                                                                             |
| `TENZIR_PLUGINS__PYTHON__CREATE_VENVS`          | Whether the [`python`](operators/python.md) operator creates a virtual environment for each pipeline. Defaults to `true`.                                                                                                                                                      |
| `TENZIR_PLUGINS__PYTHON__IMPLICIT_REQUIREMENTS` | The packages that the `python` operator installs into every virtual environment, separated by spaces.                                                                                                                                                                                                            |
| `TENZIR_PLUGINS__AMQP__<OPTION>`                | Defaults for the `options` of [`from_amqp`](operators/from_amqp.md) and [`to_amqp`](operators/to_amqp.md), such as `TENZIR_PLUGINS__AMQP__HOSTNAME`.                                                                                         |
| `TENZIR_PLUGINS__KAFKA__<OPTION>`               | Defaults for the librdkafka `options` of [`from_kafka`](operators/from_kafka.md) and [`to_kafka`](operators/to_kafka.md), with `__` for each `.` in the option, such as `TENZIR_PLUGINS__KAFKA__BOOTSTRAP__SERVERS` for `bootstrap.servers`. |
| `TENZIR_PLUGINS__NATS__URL`                     | The default URL of [`from_nats`](operators/from_nats.md) and [`to_nats`](operators/to_nats.md). Defaults to `nats://localhost:4222`.                                                                                                         |
| `TENZIR_PLUGINS__FLUENT_BIT__<PROPERTY>`        | Defaults for the Fluent Bit service properties of [`from_fluent_bit`](operators/from_fluent_bit.md) and [`to_fluent_bit`](operators/to_fluent_bit.md).                                                                                       |
| `TENZIR_PLUGINS__VELOCIRAPTOR__<KEY>`           | The connection of [`from_velociraptor`](operators/from_velociraptor.md), with the keys of a Velociraptor API client file, such as `TENZIR_PLUGINS__VELOCIRAPTOR__API_CONNECTION_STRING`. For a profile, put `PROFILES__<NAME>__` before the key.                               |

### Ignored variables

Container images set some variables for Tenzir 6 nodes, which select a configuration file, plugins, or a node and its connection to the platform. A deployment has none of these, and skips the following variables and all settings below them without a warning:

* `TENZIR_CONFIG`, `TENZIR_BARE_MODE`, `TENZIR_PLUGIN_DIRS`, and `TENZIR_PLUGINS`
* `TENZIR_ENDPOINT`, `TENZIR_TOKEN`, and `TENZIR_NODE_NAME`
* `TENZIR_PLATFORM_CONTROL_ENDPOINT` and `TENZIR_PLATFORM_EXTRA_HEADERS`
* `TENZIR_PLUGINS__PLATFORM__` followed by `CONTROL_ENDPOINT`, `EXTRA_HEADERS`, `TENANT_ID`, `WORKSPACE_ID`, `API_KEY`, `REGISTRATION_KEY`, `TOKEN`, `EPHEMERAL`, or `NODE_NAME`

The platform address and the key of a deployment come from the command that starts it instead. A deployment also has no use for the following settings, and ignores them with a warning:

| Variable                               | Reason                                                   |
| -------------------------------------- | -------------------------------------------------------- |
| `TENZIR_SECRETS__*`                    | A deployment takes its secrets from the platform.        |
| `TENZIR_LEGACY_SECRET_MODEL`           | A deployment resolves every secret through the platform. |
| `TENZIR_ENABLE_ASSERT_SECRET_OPERATOR` | A deployment doesn’t offer `assert_secret`.              |
| `TENZIR_PIPELINE_SUBPROCESSES`         | A deployment runs its pipelines in its own process.      |
| `TENZIR_PLUGINS__COMPACTION__*`        | A deployment keeps no database to compact.               |

With the settings in place, our guide on [changing configurations](../guides/change-configurations.md) covers what a deployment runs.

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
