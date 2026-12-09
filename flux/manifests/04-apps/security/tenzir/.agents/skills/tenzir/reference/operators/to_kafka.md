---
title: "to_kafka"
canonical: https://tenzir.com/docs/reference/operators/to_kafka
source: https://tenzir.com/docs/reference/operators/to_kafka.md
section: "Docs"
---

# to_kafka

> Sends messages to an Apache Kafka topic.

Sends messages to an Apache Kafka topic.

```tql
to_kafka topic:string, [message=blob|string, key=string, timestamp=time,
         options=record, aws_iam=record, aws_region=string]
```

## Description

The `to_kafka` operator sends one message per event to a Kafka topic.

The implementation uses the official [librdkafka](https://github.com/confluentinc/librdkafka) from Confluent and supports all [configuration options](https://github.com/confluentinc/librdkafka/blob/master/CONFIGURATION.md). You can specify them via `options` parameter as `{key: value, ...}`.

The operator injects the following default librdkafka configuration values unless the deployment’s settings or `options` include them:

* `bootstrap.servers`: `localhost`
* `client.id`: `tenzir`
* `compression.type`: `zstd`, as described in [Compression](to_kafka.md#compression)

### `topic: string`

The exact Kafka topic to send messages to. Regular expressions aren’t supported for producers.

### `message = blob|string (optional)`

An expression that evaluates to the message content for each row.

Defaults to `this.print_ndjson()` when not specified.

### `key = string (optional)`

Sets a fixed key for all messages. This keeps the operator on a single instance, as described in [Parallelism](to_kafka.md#parallelism).

### `timestamp = time (optional)`

Sets a fixed timestamp for all messages.

### `options = record (optional)`

A record of key-value configuration options for [librdkafka](https://github.com/confluentinc/librdkafka), e.g., `{"acks": "all", "batch.size": 16384}`.

The `to_kafka` operator passes the key-value pairs directly to [librdkafka](https://github.com/confluentinc/librdkafka). Consult the list of available [configuration options](https://github.com/confluentinc/librdkafka/blob/master/CONFIGURATION.md) to configure Kafka according to your needs.

To set an option for every pipeline of a deployment, set an environment variable of the deployment that starts with `TENZIR_PLUGINS__KAFKA__` and separates the parts of the option with `__`, such as `TENZIR_PLUGINS__KAFKA__BOOTSTRAP__SERVERS` for `bootstrap.servers`. The `options` record takes precedence. Our reference on [deployment settings](../deployment.md#plugins-and-schemas) describes how variables become settings.

### `aws_iam = record (optional)`

Configures explicit AWS credentials or IAM role assumption. If not specified, the operator uses the AWS SDK’s default credential chain.

```tql
{
  region: string,            // AWS region for API requests.
  access_key_id: string,     // AWS access key ID.
  secret_access_key: string, // AWS secret access key.
  session_token: string,     // session token for temporary credentials.
  assume_role: string,       // ARN of IAM role to assume.
  session_name: string,      // session name for role assumption.
  external_id: string,       // external ID for role assumption.
  web_identity: record,      // OIDC web identity token configuration.
}
```

See [AWS Authentication](../aws-authentication.md) for a description of every field, the default credential chain, web identity configuration, and local authentication with the AWS CLI.

### `aws_region = string (optional)`

The AWS region used to construct the MSK authentication URL. Required when connecting to MSK with IAM authentication.

## Parallelism

In a [parallel pipeline](../../explanations/executor.md#parallel-execution), each instance of `to_kafka` sends through its own producer. Unlike [`from_kafka`](from_kafka.md), the operator scales past the topic’s partition count, because any producer may write to any partition.

Kafka orders messages only within a partition, and without a `key` the partitioner spreads messages across all of them, so a topic never reflects the pipeline’s event order. Parallelism does change what a single partition sees: instead of a contiguous run of events from one producer, it receives messages interleaved from all of them. Keep parallelism disabled if a consumer of the topic relies on the order within one partition.

Setting `key` keeps the operator on a single instance. The key is one constant for the whole run, so every message hashes to the same partition. Independent producers would interleave their requests into that partition without gaining any throughput, because a partition accepts writes at the same rate no matter how many producers target it.

## Compression

The operator compresses messages with zstd by default to reduce the bytes it sends over the network. Kafka consumers decompress messages transparently, so readers of the topic need no changes. A batch that compression would not make smaller, such as a single very short message, goes out uncompressed.

Brokers accept zstd-compressed messages from Kafka 2.1 onwards. For older brokers, or to trade compression ratio for lower CPU usage, set `compression.type` to `lz4`, `snappy`, or `gzip` in `options`. To disable compression, set it to `none`, as in `options={"compression.type": "none"}`. A value for `compression.type` or its alias `compression.codec` in `options` or in the deployment’s settings takes precedence over the default.

The operator’s bytes-written metrics count the message payload before compression.

## Examples

### Send NDJSON-formatted events to topic `events` (using default)

Stream security events to a Kafka topic with automatic JSON formatting:

```tql
subscribe "security-alerts"
where severity >= "high"
select timestamp, source_ip, alert_type, details
to_kafka "events"
```

This pipeline subscribes to security alerts, filters for high-severity events, selects relevant fields, and sends them to Kafka as JSON. Each event is formatted using `this.print_ndjson()`, producing one compact JSON object per message:

```json
{"timestamp":"2024-03-15T10:30:00.000000","severity":"high"}
```

### Send NDJSON-formatted events with explicit message

```tql
subscribe "logs"
to_kafka "events", message=this.print_ndjson()
```

### Send specific field values with a timestamp

```tql
subscribe "logs"
to_kafka "alerts", message=alert_msg, timestamp=2024-01-01T00:00:00
```

### Send data with a fixed key for partitioning

```tql
metrics
to_kafka "metrics", message=this.print_ndjson(), key="server-01"
```

### Send uncompressed messages

Disable the default zstd compression, for example when a broker or consumer cannot handle compressed messages:

```tql
subscribe "logs"
to_kafka "events", options={"compression.type": "none"}
```

## See Also

* [`from_kafka`](from_kafka.md)
* [Kafka](https://tenzir.com/product/integrations/kafka.md)

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.

Parallelizable: a parallel pipeline may run this operator on several cores at once.
