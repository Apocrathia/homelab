---
title: "Split and merge streams"
description: "Branch streams to multiple destinations, run parallel transformations, and merge sources inside one pipeline"
canonical: https://tenzir.com/docs/guides/route/split-and-merge-streams
source: https://tenzir.com/docs/guides/route/split-and-merge-streams.md
section: "Docs"
---

# Split and merge streams

> Branch streams to multiple destinations, run parallel transformations, and merge sources inside one pipeline

This guide shows you how to split and merge event streams. Prefer keeping splitting, transformation, and merging inside a single pipeline with [`fork`](../../reference/operators/fork.md), [`fork_merge`](../../reference/operators/fork_merge.md), [`merge`](../../reference/operators/merge.md), and packaged user-defined operators so the entire flow shares parsing and preserves end-to-end back pressure.

Tenzir gives you two ways to split and merge streams:

* **Inside a single pipeline (recommended):** Use [`fork`](../../reference/operators/fork.md) to send copies to additional sinks, [`fork_merge`](../../reference/operators/fork_merge.md) to run independent transformations and rejoin their results, and [`merge`](../../reference/operators/merge.md) to interleave additional sources into the main stream. Package shared transformations as user-defined operators instead of chaining separate pipelines.
* **Across separate pipelines on one deployment (topics):** Use [`publish`](../../reference/operators/publish.md) and [`subscribe`](../../reference/operators/subscribe.md) only when separate pipelines truly need deployment-local handoff, such as inspecting a running pipeline from an ad-hoc Explorer query. To move events across deployments, use an external broker such as Kafka or NATS, as our guide on [sending to destinations](send-to-destinations.md) shows.

## Split streams within a single pipeline

When one pipeline owns every downstream path, keep all branches together. They share one upstream source, parse each event once, and propagate back pressure consistently.

### Fan out to multiple sinks with `fork`

The [`fork`](../../reference/operators/fork.md) operator sends a copy of every event into a side subpipeline that ends in a sink while forwarding the original stream downstream. Chain multiple `fork` blocks to feed an archive, a SIEM, and an alerting queue from one source:

```tql
from_file "/var/log/*.ndjson", watch=10s {
  read_ndjson
}
fork {
  to_s3 "s3://security-lake/logs/{uuid}.parquet" {
    write_parquet
  }
}
fork {
  where event_type == "auth" and outcome == "failure"
  to_kafka "alerts"
}
where severity in ["high", "critical"]
to_splunk "https://splunk:8088", hec_token=secret("HEC_TOKEN")
```

Every branch receives a copy of the incoming stream, applies its own filter or shaping, and writes to its own destination. To send events into subpipelines per event or per key instead of branching by purpose, our guide on [fanning out with subpipelines](fan-out-with-subpipelines.md) compares `fork` with [`each`](../../reference/operators/each.md) and [`group`](../../reference/operators/group.md).

### Branch, transform, and rejoin with `fork_merge`

Unlike `fork`, whose subpipeline must end in a sink, [`fork_merge`](../../reference/operators/fork_merge.md) runs two or more event-to-event subpipelines on copies of the same input and merges their outputs back into a single stream. This is useful when several packaged operators or independent detections inspect the same stream:

```tql
from {host: "ws-17", bytes: 4200, severity: "high"},
     {host: "ws-9", bytes: 800, severity: "low"}
fork_merge {
  where severity == "high"
  finding = "high_severity"
}, {
  where bytes > 1000
  finding = "large_transfer"
}
select host, finding
sort host, finding
```

```tql
{
  host: "ws-17",
  finding: "high_severity",
}
{
  host: "ws-17",
  finding: "large_transfer",
}
```

The order in which events from different branches appear in the merged stream is undefined. Use [`pass`](../../reference/operators/pass.md) in one branch if you want the unchanged input stream alongside transformed outputs.

### Route with event labels

Attach OCSF labels when downstream routing needs an event-level classification without making a security judgment. Package the classifier as a user-defined operator, or apply it inline before branching with [`fork`](../../reference/operators/fork.md) or `if`. The `add` function preserves existing labels and avoids duplicates:

```tql
from_kafka "endpoint-events", options={"group.id": "endpoint-label-router"}
this = message.parse_json()
if device.hostname?.starts_with("prod-") {
  metadata.labels = metadata.labels.add("deep-analysis")
} else if device.hostname?.starts_with("lab-") {
  metadata.labels = metadata.labels.add("noise")
}
fork {
  where "noise" in metadata.labels?
  to_file "/var/log/tenzir/noise.jsonl" { write_ndjson }
}
where "deep-analysis" in metadata.labels?
to_kafka "deep-analysis"
```

The `metadata.labels` array classifies the event for routing without expressing that the event requires immediate attention. To record a security judgment, follow our guide to [tag an event as an alert](../detect/model-detections-in-ocsf.md#tag-an-event-as-an-alert).

## Merge streams within a single pipeline

### Merge within a single pipeline

The dual of `fork` is [`merge`](../../reference/operators/merge.md), which runs a subpipeline that starts with its own source and interleaves the events it produces into the main stream. Use `merge` when a single pipeline needs to combine multiple sources before normalizing, analyzing, or delivering them as one stream:

```tql
from_file "/var/log/suricata/eve.json" {
  read_suricata
}
merge {
  from_file "/var/log/zeek/*.log" {
    read_zeek_tsv
  }
}
to_splunk "https://splunk:8088", hec_token=secret("HEC_TOKEN")
```

Because both sources run concurrently, the order in which their events appear in the output is undefined. Both sources here are bounded, so a downstream [`sort`](../../reference/operators/sort.md) can restore timestamp order. The merged inputs share one pipeline: they start, stop, and fail together, and propagate back pressure as one unit. When you need to correlate two streams by matching keys and time windows rather than interleaving them, use [`join`](../../reference/operators/join.md), as our guide on [joining event streams](../enrich/join-event-streams.md) shows.

## Connect separate pipelines with topics

Prefer single-pipeline composition over topics

The [`publish`](../../reference/operators/publish.md) and [`subscribe`](../../reference/operators/subscribe.md) operators are a stopgap for deployment-local handoff between separate pipelines. Splitting one logical flow across topics breaks unified pipeline back pressure, duplicates work across independent pipeline graphs, and introduces shutdown edge cases for cyclic topologies. Compose packaged user-defined operators inside a single pipeline with [`fork`](../../reference/operators/fork.md), [`fork_merge`](../../reference/operators/fork_merge.md), and [`merge`](../../reference/operators/merge.md) wherever possible.

Use topics only when you have no single-pipeline alternative, such as feeding a running deployment pipeline into ad-hoc Explorer queries when no external message broker sits between them.

Kafka vs. deployment topics

Deployment topics (`publish` and `subscribe`) deliver typed Tenzir events and fan out a full copy to every subscriber. Apache Kafka works differently in two ways:

* **Consumer groups:** The `from_kafka` operator defaults to `options={"group.id": "tenzir"}`, and consumers sharing a `group.id` split partitions between them rather than each receiving every message. Give independent pipelines (such as separate detectors or enrichers) distinct `options={"group.id": "..."}` values when each must see every event, or combine them inside one pipeline with [`fork`](../../reference/operators/fork.md) or [`fork_merge`](../../reference/operators/fork_merge.md) so the topic is read once.
* **Event types:** Kafka carries raw message payloads rather than typed Tenzir records. When parsing JSON payloads, pass `infer_types=true` to `parse_json` (or convert specific fields with `.ip()` and `.time()`) so downstream joins, windows, and context lookups receive typed `time`, `ip`, and `subnet` values.

### How publish/subscribe works

The [`publish`](../../reference/operators/publish.md) operator sends events to a named channel (topic) on a deployment, and [`subscribe`](../../reference/operators/subscribe.md) receives events from one or more topics:

```tql
// Publisher pipeline
from_file "events.ndjson" {
  read_ndjson
}
publish "events"
```

```tql
// Subscriber pipeline
subscribe "events"
to_splunk "https://splunk:8088", hec_token=secret("HEC_TOKEN")
```

Multiple pipelines can publish to the same topic (fan-in) and multiple pipelines can subscribe to the same topic (fan-out). A single subscriber can also read multiple topics with `subscribe "alerts", "notices", "critical"`.

On shutdown, Tenzir drains in-flight topic data before stopping pipelines, as long as pipelines do not form a cycle. Avoid cyclic publish/subscribe topologies, because Tenzir cannot drain a cycle cleanly and may drop events on shutdown. Each topic name must be a constant string literal or `let` binding.

Ad-hoc pipelines running outside a workspace’s configured pipelines drop data from topics instead of slowing deployed publishers, so an exploratory query does not block production pipelines.

## See also

* [Send to destinations](send-to-destinations.md)
* [Fan out with subpipelines](fan-out-with-subpipelines.md)
* [Load-balance pipelines](load-balance-pipelines.md)
* [Join event streams](../enrich/join-event-streams.md)
* [Manage packages](../manage-packages.md)
