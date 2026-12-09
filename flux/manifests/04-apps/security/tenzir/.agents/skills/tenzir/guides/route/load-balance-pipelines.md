---
title: "Load-balance pipelines"
canonical: https://tenzir.com/docs/guides/route/load-balance-pipelines
source: https://tenzir.com/docs/guides/route/load-balance-pipelines.md
section: "Docs"
---

# Load-balance pipelines

> This guide shows you how to distribute events across multiple destinations using the loadbalance operator. You’ll learn to route events to multiple endpoints for high availability and throughput.

This guide shows you how to distribute events across multiple destinations using the [`load_balance`](../../reference/operators/load_balance.md) operator. You’ll learn to route events to multiple endpoints for high availability and throughput.

## How load balancing works

The `load_balance` operator spawns a nested pipeline for each element in a configuration list. Incoming events are distributed to exactly one of the nested pipelines, enabling you to spread load across multiple destinations.

```tql
let $endpoints = ["host1:8080", "host2:8080", "host3:8080"]
from_kafka "events", options={"group.id": "tcp-forwarders"}
this = message.parse_json()
load_balance $endpoint=$endpoints {
  to_tcp $endpoint { write_json }
}
```

Each event goes to exactly one endpoint. Setting an explicit Kafka `group.id` also lets you run multiple pipeline replicas that share the same group so Kafka splits topic partitions across them. The operator may reorder the event stream to optimize throughput.

## Basic patterns

### Multiple TCP endpoints

Distribute events across multiple TCP receivers:

```tql
let $endpoints = ["192.168.0.30:8080", "192.168.0.31:8080"]


from_file "/var/log/events/*.ndjson", watch=10s {
  read_ndjson
}
load_balance $endpoint=$endpoints {
  to_tcp $endpoint { write_json }
}
```

### Multiple Kafka brokers

Balance writes across Kafka clusters:

```tql
let $brokers = [
  {host: "kafka1.example.com", topic: "events"},
  {host: "kafka2.example.com", topic: "events"},
]


accept_tcp "0.0.0.0:5140" { read_ndjson }
load_balance $broker=$brokers {
  to_kafka $broker.topic, options={"bootstrap.servers": $broker.host}
}
```

## Complex configurations

### Splunk with different credentials

Route to multiple Splunk instances, each with its own authentication:

```tql
let $targets = [
  {ip: "192.168.0.30", token: "token-1234"},
  {ip: "192.168.0.31", token: "token-5678"},
]


from_kafka "events", options={"group.id": "splunk-forwarders"}
this = message.parse_json()
load_balance $target=$targets {
  let $endpoint = f"{$target.ip}:8088"
  to_splunk $endpoint, hec_token=$target.token
}
```

### OpenSearch with index routing

Balance across OpenSearch clusters with per-cluster configuration:

```tql
let $clusters = [
  {url: "https://es1.example.com:9200", index: "logs-primary"},
  {url: "https://es2.example.com:9200", index: "logs-secondary"},
]


from_kafka "logs", options={"group.id": "opensearch-forwarders"}
this = message.parse_json()
load_balance $cluster=$clusters {
  to_opensearch $cluster.url, action="index", index=$cluster.index
}
```

## When to use load\_balance

Use `load_balance` when you need to:

* **Scale throughput**: Distribute events across multiple receivers
* **Achieve high availability**: Route to backup endpoints when primary is busy
* **Handle heterogeneous destinations**: Route to endpoints with different credentials or configurations

### Comparison with other operators

| Operator                                                                      | Behavior                               | Use case                             |
| ----------------------------------------------------------------------------- | -------------------------------------- | ------------------------------------ |
| [`load_balance`](../../reference/operators/load_balance.md) | Events go to exactly one target        | Throughput scaling, HA               |
| [`fork`](../../reference/operators/fork.md)                 | Events copied to all sinks             | Archiving, multi-destination routing |
| [`fork_merge`](../../reference/operators/fork_merge.md)     | Events copied to branches, merged back | Parallel analytics in one pipeline   |

## Requirements

The nested pipeline inside `load_balance` must end with a sink operator. The configuration variable must be declared with `let` before use.

## See also

* [Send to destinations](send-to-destinations.md)
* [Split and merge streams](split-and-merge-streams.md)
* [Fan out with subpipelines](fan-out-with-subpipelines.md)
