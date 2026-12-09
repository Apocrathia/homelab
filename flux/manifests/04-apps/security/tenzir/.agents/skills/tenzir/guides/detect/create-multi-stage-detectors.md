---
title: "Create multi-stage detectors"
description: "Combine packaged detection operators into higher-confidence verdicts with streaming joins, event-time windows, cross-stage state, and suppression"
canonical: https://tenzir.com/docs/guides/detect/create-multi-stage-detectors
source: https://tenzir.com/docs/guides/detect/create-multi-stage-detectors.md
section: "Docs"
---

# Create multi-stage detectors

> Combine packaged detection operators into higher-confidence verdicts with streaming joins, event-time windows, cross-stage state, and suppression

This guide shows you how to compose detections inside a single pipeline. A single sighting is a weak signal; several independent sightings on the same entity within a short time tell a story. A multi-stage detector pairs reusable **stage operators** that each emit OCSF [Detection Finding](https://schema.ocsf.io/classes/detection_finding) events with a **combinator** that decides when the combined evidence warrants a verdict.

Choose the combinator that matches the correlation semantics you need:

| Correlation need                                                                                         | TQL building blocks                                                                                                                                                                               |
| -------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Any-order stages, strict first-occurrence order, or risk accumulation on one stream                      | Fixed or hopping [`window`](../../reference/operators/window.md) with [`summarize`](../../reference/operators/summarize.md)                                   |
| Sliding three-stage ordered subsequence on one stream with bounded keys                                  | [`group`](../../reference/operators/group.md) around a trailing [`window`](../../reference/operators/window.md) with `trigger`                                |
| Ordered chains of any length, per-step gaps, cross-step field equality, or partial orders across streams | Streaming interval [`join`](../../reference/operators/join.md) (`before`, `after`, `within`, `pick`)                                                                            |
| Missing follow-up events within a timeout (absence)                                                      | Streaming [`join`](../../reference/operators/join.md) with `kind="anti"` and `after`                                                                                            |
| Long-lived facts that survive restarts (such as first-seen hosts)                                        | Lookup-table context with [`context_enrich`](../../reference/operators/context_enrich.md) and [`context_update`](../../reference/operators/context_update.md) |

The guide follows that progression: compose stage operators in one pipeline, correlate findings inside windows, correlate sequences across streams with streaming joins, manage cross-window state and suppression, and model the combined OCSF verdict.

## Compose stages as packaged operators

Package each stage as a user-defined operator that matches its telemetry and models the result as an OCSF Detection Finding, keeping source and destination wiring outside the operator. As long as every stage emits the same Detection Finding contract, the combinator needs no knowledge of how each stage works internally, and the same stage operators run over live streams, historical archives, and test fixtures.

When multiple stages read the same normalized stream, run them in parallel with [`fork_merge`](../../reference/operators/fork_merge.md) and feed their merged findings straight into the combinator in one pipeline:

```tql
from_kafka "ocsf-events", options={"group.id": "multi-stage-detector"}
this = message.parse_json(infer_types=true)
fork_merge {
  soc::detect::print_sensitive_dump
}, {
  soc::detect::smb_traffic_spike
}
// class_name: "Detection Finding"
where class_uid == 2004
// ...combinator logic...
to_splunk "https://splunk.internal:8088",
          hec_token=secret("SPLUNK_HEC_TOKEN")
```

When stages consume separate telemetry streams, combine them with [`merge`](../../reference/operators/merge.md) before a windowed combinator, or correlate them directly with a streaming [`join`](../../reference/operators/join.md) (putting one stage operator on the main stream and the next inside the join’s source subpipeline, as [chaining ordered stages](create-multi-stage-detectors.md#chain-ordered-stages-with-per-step-and-overall-bounds) shows). Keeping stages and correlation inside one pipeline preserves end-to-end back pressure, shares upstream parsing, and avoids managing intermediate pipelines.

Our guides on [matching events with TQL](match-events-with-tql.md), [modeling detections in OCSF](model-detections-in-ocsf.md), [detecting over time windows](detect-over-time-windows.md), and [adding operators to a package](../manage-packages.md#add-operators) cover how to write and package individual stage operators.

## Correlate stages within a window

Windowed combinators group findings from a single merged stream over bounded event-time intervals. They cover Sigma’s `temporal` and `temporal_ordered` correlation types as well as risk-based alerting. The examples in this section use simplified sightings carrying `time`, `host`, and `rule`. In production, those values come from Detection Finding fields: `device.hostname` for the host and `finding_info.analytic.uid` for the rule. The [combined-finding example](create-multi-stage-detectors.md#link-the-contributing-findings) maps those fields into a complete verdict.

Fixed windows use aligned, epoch-anchored time bins. For a sliding “within N minutes of each other” interpretation over aligned intervals, use a hopping window instead, as shown in the [`window`](../../reference/operators/window.md#detect-brute-force-logins-with-a-hopping-window) reference. The following fixed-window examples share one event-time clock across hosts and omit `tolerance` to keep the snippets short. In production, keep [`window`](../../reference/operators/window.md) on the outside so closing a window also expires every high-cardinality correlation group, put [`group`](../../reference/operators/group.md) inside the window when a group needs a full subpipeline, and size `tolerance` for your ingestion skew.

### Match stages in any order

A `temporal` correlation fires when several distinct rules match for the same entity within a window, in any order:

```tql
from {time: 2026-07-01T10:00:00Z, host: "ws-17", rule: "recon"},
     {time: 2026-07-01T10:03:00Z, host: "ws-17", rule: "exploit"},
     {time: 2026-07-01T10:06:00Z, host: "ws-17", rule: "exfil"},
     {time: 2026-07-01T10:01:00Z, host: "ws-9", rule: "recon"}
window size=10min, on=time {
  summarize host, rules=distinct(rule)
  where "recon" in rules and "exploit" in rules and "exfil" in rules
}
```

```tql
{
  host: "ws-17",
  rules: [
    "recon",
    "exploit",
    "exfil",
  ],
}
```

The [`distinct`](../../reference/functions/distinct.md) aggregation collects each host’s unique stage names per window, and membership testing with `in` checks that all required stages fired.

### Match first occurrences in order

A `temporal_ordered` correlation adds sequence. Aggregate each stage’s earliest timestamp with [`min`](../../reference/functions/min.md) over a conditional expression, then require those timestamps to increase strictly. This tolerates repeated sightings of a stage, which real detections produce routinely. In this example, `ws-17` triggers `recon` twice before progressing and still matches, while `ws-9` saw all three stages in reverse order and stays silent:

```tql
from {time: 2026-07-01T10:00:00Z, host: "ws-17", rule: "recon"},
     {time: 2026-07-01T10:01:00Z, host: "ws-17", rule: "recon"},
     {time: 2026-07-01T10:03:00Z, host: "ws-17", rule: "exploit"},
     {time: 2026-07-01T10:06:00Z, host: "ws-17", rule: "exfil"},
     {time: 2026-07-01T10:00:30Z, host: "ws-9", rule: "exfil"},
     {time: 2026-07-01T10:02:00Z, host: "ws-9", rule: "exploit"},
     {time: 2026-07-01T10:04:00Z, host: "ws-9", rule: "recon"},
     {time: 2026-07-01T10:05:00Z, host: "ws-5", rule: "recon"}
window size=10min, on=time {
  summarize host,
    recon_time=min(time if rule == "recon" else null),
    exploit_time=min(time if rule == "exploit" else null),
    exfil_time=min(time if rule == "exfil" else null)
  where recon_time != null and exploit_time != null and exfil_time != null \
    and recon_time < exploit_time and exploit_time < exfil_time
}
```

```tql
{
  host: "ws-17",
  recon_time: 2026-07-01T10:00:00Z,
  exploit_time: 2026-07-01T10:03:00Z,
  exfil_time: 2026-07-01T10:06:00Z,
}
```

The `!= null` guards drop hosts that never completed all three stages, such as `ws-5`, without producing warnings. Because [`min`](../../reference/functions/min.md) is order-independent, this shape needs no upfront sort and keeps bounded memory per fixed window.

This checks a **strict first-occurrence progression**: a host where an early `exploit` fires before `recon` does not match, even if a valid ordered chain follows. Because the window is aligned to fixed 10-minute boundaries, a valid chain that straddles a boundary (such as `10:09:50` to `10:10:20`) also splits across two windows.

### Match an ordered subsequence with a trailing window

To match a three-stage ordered subsequence on a single stream without fixed-boundary misses and while tolerating earlier out-of-order sightings, anchor a trailing [`window`](../../reference/operators/window.md) on the final stage with `trigger` and compare `min(recon)` against the latest `exploit` strictly before `$window.event.time`. Because trailing event-time windows retain duplicate timestamps in arrival order, restricting `exploit` candidates to `time < $window.event.time` prevents a simultaneous `exploit` and `exfil` from satisfying strict ordering while keeping any earlier valid `exploit` eligible:

```tql
from {time: 2026-07-01T10:00:00Z, host: "ws-17", rule: "exploit"},
     {time: 2026-07-01T10:01:00Z, host: "ws-17", rule: "recon"},
     {time: 2026-07-01T10:02:00Z, host: "ws-17", rule: "exploit"},
     {time: 2026-07-01T10:03:00Z, host: "ws-17", rule: "exfil"},
     {time: 2026-07-01T10:09:50Z, host: "ws-2", rule: "recon"},
     {time: 2026-07-01T10:10:05Z, host: "ws-2", rule: "exploit"},
     {time: 2026-07-01T10:10:20Z, host: "ws-2", rule: "exfil"},
     {time: 2026-07-01T10:00:30Z, host: "ws-9", rule: "exfil"},
     {time: 2026-07-01T10:02:00Z, host: "ws-9", rule: "exploit"},
     {time: 2026-07-01T10:04:00Z, host: "ws-9", rule: "recon"},
     {time: 2026-07-01T10:01:00Z, host: "ws-tie", rule: "recon"},
     {time: 2026-07-01T10:03:00Z, host: "ws-tie", rule: "exploit"},
     {time: 2026-07-01T10:03:00Z, host: "ws-tie", rule: "exfil"}
group $host=host {
  window size=10min, trailing=true, on=time, tolerance=30s, trigger=rule == "exfil" {
    summarize first_recon=min(time if rule == "recon" else null),
              last_exploit=max(time if rule == "exploit" and time < $window.event.time else null)
    where first_recon != null and last_exploit != null and first_recon < last_exploit
    this = {
      host: $host,
      first_recon: first_recon,
      last_exploit: last_exploit,
      exfil_time: $window.event.time,
    }
  }
}
sort host
```

```tql
{
  host: "ws-17",
  first_recon: 2026-07-01T10:01:00Z,
  last_exploit: 2026-07-01T10:02:00Z,
  exfil_time: 2026-07-01T10:03:00Z,
}
{
  host: "ws-2",
  first_recon: 2026-07-01T10:09:50Z,
  last_exploit: 2026-07-01T10:10:05Z,
  exfil_time: 2026-07-01T10:10:20Z,
}
```

Both `ws-17` (which saw a stray `exploit` before `recon`) and `ws-2` (whose sequence crossed the `10:10:00` boundary) match cleanly, while reverse-ordered `ws-9` and same-timestamp `ws-tie` (whose `exploit` and `exfil` both occurred at `10:03:00`) stay silent. Setting `trigger=rule == "exfil"` avoids replaying retained history for non-terminal sightings, and the trailing event-time window reorders events within `tolerance` automatically. The final [`sort`](../../reference/operators/sort.md) only makes this finite example deterministic; omit it on a live stream.

The same trailing-window pattern also handles repeated thresholds followed by a trigger event (such as five failed logins followed by a successful login within 10 minutes), as shown in the [`window`](../../reference/operators/window.md#detect-a-successful-login-after-repeated-failures) reference.

Scope trailing windows to bounded keys and three stages

An outer [`group`](../../reference/operators/group.md) keeps one subpipeline per distinct key for the lifetime of the pipeline, and a trailing window replays its retained history on every trigger. Reserve this pattern for bounded key populations (such as managed hostnames or internal users) with a selective `trigger`. For chains longer than three stages, per-step gaps, cross-step field joins, absence checks, or high-cardinality keys, use a streaming [`join`](../../reference/operators/join.md) instead.

### Accumulate risk per entity

The earlier combinators ask *whether* stages fired. Risk accumulation asks *how much* evidence accrued: every finding contributes a score, the combinator sums scores per entity, and a verdict fires when the total crosses a threshold. This absorbs low-confidence detections that should not alert on their own, the evidence posture described in our explanation of [alerting postures](../../explanations/detections.md#choose-the-alerting-posture), and mirrors the risk-based alerting model used by SIEM correlation rules built on scored observations.

The example data carries a `risk` score per sighting. Requiring both a risk threshold and at least two distinct analytics keeps one noisy detection from alerting by itself: `ws-17` crosses the threshold with three different analytics, while `ws-9` accumulates two sightings of the same analytic and stays silent on both grounds:

```tql
let $risk_threshold = 60


from {time: 2026-07-01T09:10:00Z, host: "ws-17", rule: "beacon_cadence", risk: 25},
     {time: 2026-07-01T11:40:00Z, host: "ws-17", rule: "smb_traffic_spike", risk: 20},
     {time: 2026-07-01T13:05:00Z, host: "ws-17", rule: "outbound_volume_burst", risk: 30},
     {time: 2026-07-01T10:00:00Z, host: "ws-9", rule: "smb_traffic_spike", risk: 20},
     {time: 2026-07-01T12:30:00Z, host: "ws-9", rule: "smb_traffic_spike", risk: 20}
window size=24h, on=time {
  summarize host,
            risk=sum(risk),
            analytics=distinct(rule),
            first_seen=min(time),
            last_seen=max(time)
  where risk >= $risk_threshold and analytics.length() >= 2
}
```

```tql
{
  host: "ws-17",
  risk: 75,
  analytics: [
    "beacon_cadence",
    "smb_traffic_spike",
    "outbound_volume_burst",
  ],
  first_seen: 2026-07-01T09:10:00Z,
  last_seen: 2026-07-01T13:05:00Z,
}
```

In production, the scores come from the findings themselves: stages stamp the OCSF `risk_score` field when they emit a Detection Finding, and the combinator groups by the entity fields the findings share, such as `device.hostname` or `actor.user.name`. Enrichment can scale a stage’s base score by asset criticality before the sum. For a sliding risk horizon, use a hopping window (`every=`) and suppress the repeated verdicts it produces, as shown in [suppressing repeated verdicts](create-multi-stage-detectors.md#suppress-repeated-verdicts).

Coming from MATCH\_RECOGNIZE, EQL, KQL, Sigma, or SPL?

TQL has no separate pattern sub-language for event sequences. Instead, you compose sequences from the same dataflow operators used everywhere else in a pipeline:

| Concept                     | SQL `MATCH_RECOGNIZE`                   | EQL / KQL                                                 | Sigma / SPL                                 | TQL                                                                                                                                                                                                                                                                           |
| --------------------------- | --------------------------------------- | --------------------------------------------------------- | ------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Partition                   | `PARTITION BY`                          | `sequence by` / `partition by`                            | `group-by` / `transaction <field>`          | [`join`](create-multi-stage-detectors.md#correlate-sequences-across-streams-with-streaming-joins) key, `summarize` group, or `group`                                                                                                    |
| Event time                  | `ORDER BY`                              | implicit `@timestamp` / `order by`                        | implicit time / `sort _time`                | `on=time` (with `tolerance` for disorder)                                                                                                                                                                                                                                     |
| Step condition              | `DEFINE`                                | `[ ... ]` / `step`                                        | `rules` / `startswith`, `endswith`          | [Stage operator](create-multi-stage-detectors.md#compose-stages-as-packaged-operators) or `where`                                                                                                                                       |
| Order and per-step gaps     | `PATTERN (A B C)` + `DEFINE` time check | ordered clauses / `step` or `sequence_detect` step window | `temporal_ordered` / `transaction maxpause` | [Chained `join` with `after`](create-multi-stage-detectors.md#chain-ordered-stages-with-per-step-and-overall-bounds)                                                                                                                    |
| Overall time bound          | `WITHIN` (Flink SQL) or `DEFINE`        | `with maxspan` / `sequence_detect` span                   | `timespan` / `transaction maxspan`          | Fixed or [trailing `window`](create-multi-stage-detectors.md#match-an-ordered-subsequence-with-a-trailing-window), or `where` span check                                                                                                |
| Any-order and partial order | alternation in `PATTERN`                | expand orderings / `summarize`                            | `temporal` / `stats`                        | [Fixed `window` + `distinct`](create-multi-stage-detectors.md#match-stages-in-any-order), or [`join` with `within`](create-multi-stage-detectors.md#combine-unordered-stages-before-a-final-step) |
| Quantifiers (`>= N`)        | `A{5,}` in `PATTERN`                    | `with runs=5` / counter in `scan`                         | `event_count` (`gte`) / `streamstats`       | `summarize` in a fixed or [trailing `window`](../../reference/operators/window.md#detect-a-successful-login-after-repeated-failures)                                                                                                                        |
| Absence (timeout)           | not supported natively                  | `![ ... ]` with `maxspan` / `join kind=leftanti`          | `event_count` (`eq: 0`) / `join`            | [`join` with `kind="anti"` and `after`](create-multi-stage-detectors.md#detect-missing-follow-up-events-with-anti-joins)                                                                                                                |
| Captured output             | `MEASURES`                              | sequence result / `declare` vars                          | correlated finding / merged event           | `into=` + assignments, or [OCSF `related_events`](create-multi-stage-detectors.md#link-the-contributing-findings)                                                                                                                       |

**What has no direct equivalent today:**

* **Match-skip and consumption controls** (`AFTER MATCH SKIP PAST LAST ROW`, reluctant quantifiers such as `A+?`, and one-to-one event consumption): streaming `join` matches relationally and trailing windows do not consume prior events. Place [`deduplicate`](../../reference/operators/deduplicate.md) after the combinator when you want at most one alert per entity within a cooldown interval, as [suppressing repeated verdicts](create-multi-stage-detectors.md#suppress-repeated-verdicts) shows.
* **Inline pattern alternation and between-event cancellation** (such as `PATTERN (A (B | C) D)` or EQL’s `until` expiration clause between steps): split alternatives with [`fork_merge`](../../reference/operators/fork_merge.md) or `where` predicates instead. The `anti` join checks timeout-based absence over a fixed `after` duration rather than cancellation between two matched steps.
* **Self-joining one stream with `join`:** Streaming `join` expects a source subpipeline on its right side, so it correlates separate live streams directly; for single-stream sequences, use fixed or [trailing windows](create-multi-stage-detectors.md#match-an-ordered-subsequence-with-a-trailing-window).

## Correlate sequences across streams with streaming joins

When stages arrive from separate live sources, span more than three steps, require per-step gaps, pivot across different fields between steps, or check for missing follow-up events, chain streaming interval [`join`](../../reference/operators/join.md) operators. Setting `before`, `after`, or `within` puts `join` in streaming windowed mode: a right-hand event matches a left-hand event when its timestamp falls in `[L.time - before, L.time + after]` (inclusive), while `on` selects event-time watermarks, `tolerance` absorbs out-of-order arrivals, `idle_timeout` finalizes open windows during quiet periods, and `max_memory` (default `512Mi`) bounds retained state on both sides.

Our guide on [joining event streams](../enrich/join-event-streams.md#correlate-live-streams-in-time-windows) explains `pick`, watermarks, and memory sizing in detail. The following self-contained examples use literal `from` sources so you can run them locally; in a deployed pipeline, replace each `from` source with a live source operator and its packaged stage operator.

### Chain ordered stages with per-step and overall bounds

Setting `after=5min` without `before` defaults `before` to `0s`, matching right events in `[L.time, L.time + 5min]`. Chaining a second `join` with `on=exploit.time == time` enforces a per-step gap of at most five minutes between each consecutive pair, while a trailing `where` enforces an overall ten-minute span from `recon` to `exfil`. Use `pick="all"` on intermediate joins so an early `exploit` sighting cannot shadow a later `exploit` that is the only one within five minutes of `exfil`:

```tql
from {time: 2026-07-01T10:00:00Z, host: "ws-17", stage: "recon"},
     {time: 2026-07-01T10:01:00Z, host: "ws-9", stage: "recon"},
     {time: 2026-07-01T10:09:50Z, host: "ws-2", stage: "recon"}
join host, after=5min, on=time, tolerance=30s, pick="all", into=exploit {
  from {time: 2026-07-01T10:01:00Z, host: "ws-17", stage: "exploit"},
       {time: 2026-07-01T10:04:00Z, host: "ws-17", stage: "exploit"},
       {time: 2026-07-01T10:08:00Z, host: "ws-9", stage: "exploit"},
       {time: 2026-07-01T10:10:05Z, host: "ws-2", stage: "exploit"}
}
join host, after=5min, on=exploit.time == time, tolerance=6min, pick="earliest", into=exfil {
  from {time: 2026-07-01T10:08:00Z, host: "ws-17", stage: "exfil"},
       {time: 2026-07-01T10:10:20Z, host: "ws-2", stage: "exfil"},
       {time: 2026-07-01T10:11:00Z, host: "ws-9", stage: "exfil"}
}
where exfil.time - time <= 10min
select host, recon_time=time, exploit_time=exploit.time, exfil_time=exfil.time
sort host
```

```tql
{
  host: "ws-17",
  recon_time: 2026-07-01T10:00:00Z,
  exploit_time: 2026-07-01T10:04:00Z,
  exfil_time: 2026-07-01T10:08:00Z,
}
{
  host: "ws-2",
  recon_time: 2026-07-01T10:09:50Z,
  exploit_time: 2026-07-01T10:10:05Z,
  exfil_time: 2026-07-01T10:10:20Z,
}
```

Host `ws-17` triggers two exploits at `10:01` and `10:04`, and `exfil` arrives at `10:08`. Keeping `pick="all"` on the intermediate join retains the `10:04` exploit so the `10:04` to `10:08` hop succeeds, whereas `pick="earliest"` would have kept only `10:01` and dropped the chain. Boundary-straddling `ws-2` also matches, while `ws-9` took seven minutes between `recon` (`10:01`) and `exploit` (`10:08`) and drops out at the first join.

In a live deployment, compose each stage’s packaged operator directly in the main stream and in each `join` subpipeline. When chaining joins, size each downstream join’s `tolerance` to cover the disorder introduced by the preceding hop (at least the preceding join’s `after + tolerance`), size `idle_timeout` to at least `after + tolerance` on every join, and suppress duplicate completed verdicts with [`deduplicate`](../../reference/operators/deduplicate.md):

```tql
from_kafka "ocsf-network-activity", options={"group.id": "multi-stage-intrusion"}
this = message.parse_json(infer_types=true)
soc::detect::recon_scan
join device.hostname, after=5min, on=time, tolerance=30s, idle_timeout=6min,
     pick="all", into=exploit {
  from_kafka "ocsf-process-activity", options={"group.id": "multi-stage-intrusion"}
  this = message.parse_json(infer_types=true)
  soc::detect::print_sensitive_dump
}
join device.hostname, after=5min, on=exploit.time == time, tolerance=6min,
     idle_timeout=12min, pick="all", into=exfil {
  from_kafka "ocsf-smb-activity", options={"group.id": "multi-stage-intrusion"}
  this = message.parse_json(infer_types=true)
  soc::detect::smb_traffic_spike
}
where exfil.time - time <= 10min
deduplicate device.hostname, create_timeout=10min
to_splunk "https://splunk.internal:8088",
          hec_token=secret("SPLUNK_HEC_TOKEN")
```

Three sizing details make chained streaming joins reliable in production:

* **Intermediate `pick="all"`:** Retaining all intermediate candidates trades extra candidate rows (bounded by `max_memory`) for completeness when a host fires an intermediate stage repeatedly. Using `pick="all"` on the final join with downstream [`deduplicate`](../../reference/operators/deduplicate.md) also emits matches immediately without waiting for the downstream `tolerance` window to close before finalizing.
* **Downstream `tolerance`:** Because `pick="all"` emits matches as soon as both sides arrive, two sources progressing at different rates can emit intermediate pairs out of `exploit.time` order by up to the first join’s `after + tolerance` (`5min30s` here). Setting `tolerance=6min` on the second join keeps buffered `exfil` events from expiring before a slightly delayed `(recon, exploit)` pair arrives. Raising `tolerance` on the second join is preferable to placing [`reorder`](../../reference/operators/reorder.md) between sparse stages, because `reorder` holds its buffered tail until a later event advances its clock.
* **Per-join `idle_timeout` and strict ordering:** Size `idle_timeout` to at least `after + tolerance` on each join (`6min` on the first, `12min` on the second) so a quiet stream does not finalize pending left events early. Because `after` includes the `0s` boundary (`R.time >= L.time`), add a `where` guard such as `exploit.time > time` when timestamps must be strictly increasing.

### Match cross-step fields

Streaming joins accept asymmetric key expressions (`lhs == rhs`) alongside shared keys, so a later stage can pivot on a value captured by an earlier stage. The following example matches an `exploit` on a host followed within five minutes by an `exfil` connection whose destination IP equals the exploit’s source IP (`src_ip == dst_ip`):

```tql
from {time: 2026-07-01T10:00:00Z, host: "ws-17", src_ip: 198.51.100.42, rule: "exploit"},
     {time: 2026-07-01T10:02:00Z, host: "ws-9", src_ip: 203.0.113.7, rule: "exploit"}
join host, src_ip == dst_ip, after=5min, on=time, tolerance=30s,
     pick="earliest", into=exfil {
  from {time: 2026-07-01T10:03:00Z, host: "ws-17", dst_ip: 198.51.100.42, bytes_out: 48000000},
       {time: 2026-07-01T10:04:00Z, host: "ws-17", dst_ip: 192.0.2.10, bytes_out: 12000000},
       {time: 2026-07-01T10:09:00Z, host: "ws-9", dst_ip: 203.0.113.7, bytes_out: 95000000}
}
select host, exploit_time=time, exfil_time=exfil.time,
       peer_ip=src_ip, bytes_out=exfil.bytes_out
```

```tql
{
  host: "ws-17",
  exploit_time: 2026-07-01T10:00:00Z,
  exfil_time: 2026-07-01T10:03:00Z,
  peer_ip: 198.51.100.42,
  bytes_out: 48000000,
}
```

The second flow from `ws-17` goes to a different destination IP and does not match, and `ws-9` exfiltrates seven minutes after its exploit, outside the five-minute bound. Because each hop in a join chain defines its own key expression, you can also pivot across different entities from hop to hop, for example joining a phishing email to a file write on `file.hash` and then to a network beacon on `device.hostname`.

### Combine unordered stages before a final step

Use `within` (a symmetric window `[L.time - D, L.time + D]`) to correlate two stages that may occur in either order, then chain an `after` join anchored on the later of the two timestamps. This example matches a VPN login and an MFA reset in any order, followed by a privileged role grant for the same user, all within one hour:

```tql
from {time: 2026-07-01T10:02:00Z, user: "carol", src_ip: 198.51.100.9},
     {time: 2026-07-01T10:10:00Z, user: "bob", src_ip: 198.51.100.8},
     {time: 2026-07-01T10:15:00Z, user: "alice", src_ip: 198.51.100.5}
join user, within=1h, on=time, tolerance=30s, pick="all", into=mfa {
  from {time: 2026-07-01T10:00:00Z, user: "alice", method: "totp"},
       {time: 2026-07-01T10:12:00Z, user: "carol", method: "push"},
       {time: 2026-07-01T10:20:00Z, user: "bob", method: "sms"}
}
first_time = [time, mfa.time].min()
second_time = [time, mfa.time].max()
join user, after=1h, on=second_time == time, tolerance=61min,
     pick="earliest", into=grant {
  from {time: 2026-07-01T10:05:00Z, user: "bob", role: "GlobalAdmin"},
       {time: 2026-07-01T10:25:00Z, user: "carol", role: "GlobalAdmin"},
       {time: 2026-07-01T10:30:00Z, user: "alice", role: "GlobalAdmin"}
}
where grant.time - first_time <= 1h
select user, vpn_time=time, mfa_time=mfa.time,
       grant_time=grant.time, role=grant.role
sort user
```

```tql
{
  user: "alice",
  vpn_time: 2026-07-01T10:15:00Z,
  mfa_time: 2026-07-01T10:00:00Z,
  grant_time: 2026-07-01T10:30:00Z,
  role: "GlobalAdmin",
}
{
  user: "carol",
  vpn_time: 2026-07-01T10:02:00Z,
  mfa_time: 2026-07-01T10:12:00Z,
  grant_time: 2026-07-01T10:25:00Z,
  role: "GlobalAdmin",
}
```

Both `alice` (MFA reset before VPN login) and `carol` (VPN login before MFA reset) match once their role grant arrives after both prerequisites, while `bob` (whose role grant occurred at `10:05`, before either prerequisite) is dropped. Keep `pick="all"` on the first `within` join so an earlier MFA reset near the start of the window cannot shadow a more recent one that falls within an hour of the role grant, and set the second join’s `tolerance` to at least the first join’s `within + tolerance` (`61min` here) so out-of-order intermediate pairs do not expire buffered `role_grant` events early.

### Detect missing follow-up events with anti joins

Some detections fire on **absence**: a process launch without a matching termination, an authentication request without a follow-up MFA verification, or a temporary privilege elevation that is never revoked. Use [`join`](../../reference/operators/join.md) with `kind="anti"` and `after` to emit each left event that sees no matching right event before its window closes. Because an `anti` join retains only distinct right-hand keys and discards right-hand payload fields, it stays compact in memory:

```tql
from {time: 2026-07-01T10:00:00Z, device: {uid: "ws-17"}, process: {pid: 4102, name: "powershell.exe"}},
     {time: 2026-07-01T10:05:00Z, device: {uid: "ws-17"}, process: {pid: 4218, name: "rundll32.exe"}},
     {time: 2026-07-01T10:10:00Z, device: {uid: "ws-9"}, process: {pid: 1890, name: "backup.exe"}}
join device.uid, process.pid, kind="anti", after=1h, on=time,
     tolerance=1min, idle_timeout=65min {
  from {time: 2026-07-01T10:12:00Z, device: {uid: "ws-17"}, process: {pid: 4102}},
       {time: 2026-07-01T11:30:00Z, device: {uid: "ws-9"}, process: {pid: 1890}}
}
sort time
```

```tql
{
  time: 2026-07-01T10:05:00Z,
  device: {
    uid: "ws-17",
  },
  process: {
    pid: 4218,
    name: "rundll32.exe",
  },
}
{
  time: 2026-07-01T10:10:00Z,
  device: {
    uid: "ws-9",
  },
  process: {
    pid: 1890,
    name: "backup.exe",
  },
}
```

Process `4102` on `ws-17` terminated after 12 minutes and is suppressed. Process `4218` never terminated, and process `1890` on `ws-9` terminated 80 minutes after launch (past the one-hour window), so both emit as unmatched.

Size `tolerance` and `idle_timeout` for streaming joins

In any event-time streaming `after` join, open left events wait until the right stream’s watermark passes `L.time + after`, or until the right stream has been silent for `idle_timeout` and the left event has waited at least `idle_timeout`. Setting `idle_timeout` smaller than `after + tolerance` (for example `after=1h` with `idle_timeout=5min`) finalizes five-minute-old left events early whenever the right stream goes quiet for five minutes: inner joins drop valid later matches, and `anti` joins emit false-positive absence alerts. Always set `idle_timeout` to at least `after + tolerance` (such as `65min` for `after=1h, tolerance=1min`), and when chaining joins, size each downstream `tolerance` to at least the preceding join’s `after + tolerance` (or `within + tolerance`) so out-of-order intermediate matches do not evict buffered right-hand events early. Size `max_memory` for the open state held over those horizons.

When replaying a finite archive, `join` also finalizes all remaining open left events when the right stream ends. Filter out launches in the final `after` slice of the archive (for example `where time <= $archive_end - 1h`) so processes that ended after the archive cutoff do not appear as false positives.

## Manage state beyond the window

A combinator sometimes needs memory independent of one correlation window: persistent facts that survive restarts or a re-alert interval after a verdict. Keep these stateful concerns in the combinator rather than individual stage operators.

### Remember facts with a context

Lookup-table contexts provide state that outlives any window and is shared across all pipelines of a deployment. Use them for questions such as “is this the first time we see this host?” or “is this rule rare in our fleet?”

Declare the context in your deployment’s configuration. The `persist-interval` setting keeps what it remembers across restarts:

contexts/seen\_hosts.yaml

```yaml
type: lookup-table
persist-interval: 5min
```

Then filter findings to first-time hosts. The [`context_enrich`](../../reference/operators/context_enrich.md) operator adds a field named after the context, which stays `null` for unknown keys, and [`context_update`](../../reference/operators/context_update.md) remembers the key. Two details make the pipeline correct: `context_update` consumes its input without emitting anything, so it runs on a [`fork`](../../reference/operators/fork.md) branch while the main stream continues; and because the enrich step runs before the update lands, several findings for the same new host can be in flight together, all still enriched with `null`, so [`deduplicate`](../../reference/operators/deduplicate.md) closes that gap inside the pipeline. Its `create_timeout` only needs to outlast the context update; keeping it short stops the in-pipeline cache from growing with hostname cardinality:

```tql
from {time: 2026-07-01T10:00:00Z, host: "ws-17", rule: "print-dump"},
     {time: 2026-07-01T10:02:00Z, host: "ws-17", rule: "encoded-powershell"},
     {time: 2026-07-01T10:05:00Z, host: "ws-9", rule: "smb-spike"}
context_enrich "seen_hosts", key=host
where seen_hosts == null
drop seen_hosts
deduplicate host, create_timeout=1min
fork {
  context_update "seen_hosts", key=host, value=time
}
```

The first run emits one finding per host. Neither host is known yet, and the second `ws-17` sighting arrives before the context update lands, so [`deduplicate`](../../reference/operators/deduplicate.md) suppresses it:

```tql
{
  time: 2026-07-01T10:00:00Z,
  host: "ws-17",
  rule: "print-dump",
}
{
  time: 2026-07-01T10:05:00Z,
  host: "ws-9",
  rule: "smb-spike",
}
```

Running the same pipeline again emits nothing: the context remembered both hosts, and the state survives pipeline restarts because it lives in the deployment, not in the pipeline. The context provides the persistence, and the in-pipeline [`deduplicate`](../../reference/operators/deduplicate.md) provides the atomicity. Context expiration measures wall-clock time rather than event time, so use contexts for long-lived operational memory and rely on event-time [`window`](../../reference/operators/window.md) or [`join`](../../reference/operators/join.md) operators for replay-safe temporal sequences. Our guide on [using lookup tables](../enrich/use-lookup-tables.md) covers the full context toolbox.

### Suppress repeated verdicts

Place suppression after the combinator and before destination delivery, keyed on the identity of the combined verdict:

```tql
from_kafka "ocsf-events", options={"group.id": "multi-stage-detector"}
this = message.parse_json(infer_types=true)
fork_merge {
  soc::detect::print_sensitive_dump
}, {
  soc::detect::smb_traffic_spike
}
// ...correlation logic...
deduplicate host, create_timeout=1h
to_splunk "https://splunk.internal:8088",
          hec_token=secret("SPLUNK_HEC_TOKEN")
```

Two placements are tempting but wrong:

* **Inside a stage operator.** A stage that suppresses its own findings starves every combinator that needs repeat counts, such as `event_count` or threshold triggers. Stages emit every sighting; combinators decide what is noise.
* **Inside each destination branch.** When you fan verdicts out to multiple destinations with [`fork`](../../reference/operators/fork.md), deduplicate once before branching so every destination receives the same throttled stream.

The `create_timeout` sets the wall-clock re-alert interval: one verdict per host per hour in this example.

## Model the combined verdict

A combinator should emit a complete result rather than a Boolean match alone. Its output follows the same OCSF contract as the stage operators while preserving the identity and time range of the contributing evidence.

### Link the contributing findings

The combined verdict is itself an OCSF Detection Finding (`class_uid: 2004`). It links the contributing findings through `finding_info.related_events`, where each entry’s `uid` carries the `metadata.uid` of a source finding. Every stage operator that participates in this composition must populate that event identifier; `finding_info.uid` remains the identity of the logical finding across lifecycle events. The following pipeline correlates three stage findings on the same host and rolls them up. It first narrows the stream to the three stage analytics, so unrelated findings on the same host can neither leak into `related_events` nor stretch the evidence window:

```tql
let $stage_uids = [
  "recon_scan",
  "soc::print_sensitive_dump",
  "smb_traffic_spike",
]
let $finding_time = 2026-07-01T10:06:05Z


from {
  time: 2026-07-01T10:00:00Z,
  metadata: {uid: "finding-create-recon-ws-17-1000", version: "1.9.0"},
  class_uid: 2004,
  device: {hostname: "ws-17"},
  finding_info: {
    uid: "recon-ws-17-1000",
    analytic: {name: "Recon scan", uid: "recon_scan", type_id: 1},
  },
}, {
  time: 2026-07-01T10:03:00Z,
  metadata: {uid: "finding-create-print-dump-ws-17-1003", version: "1.9.0"},
  class_uid: 2004,
  device: {hostname: "ws-17"},
  finding_info: {
    uid: "exploit-ws-17-1003",
    analytic: {
      name: "Sensitive File Dump Via Print.EXE",
      uid: "soc::print_sensitive_dump",
      type_id: 1,
    },
  },
}, {
  time: 2026-07-01T10:06:00Z,
  metadata: {uid: "finding-create-smb-spike-ws-17-1006", version: "1.9.0"},
  class_uid: 2004,
  device: {hostname: "ws-17"},
  finding_info: {
    uid: "exfil-ws-17-1006",
    analytic: {name: "SMB traffic spike", uid: "smb_traffic_spike", type_id: 3},
  },
}, {
  time: 2026-07-01T10:01:00Z,
  metadata: {uid: "finding-create-recon-ws-9-1001", version: "1.9.0"},
  class_uid: 2004,
  device: {hostname: "ws-9"},
  finding_info: {
    uid: "recon-ws-9-1001",
    analytic: {name: "Recon scan", uid: "recon_scan", type_id: 1},
  },
}
// class_name: "Detection Finding"
where class_uid == 2004
where finding_info.analytic.uid in $stage_uids
window size=10min, on=time {
  summarize host=device.hostname,
            stages=distinct(finding_info.analytic.uid),
            source_event_uids=collect(metadata.uid),
            first=min(time),
            last=max(time)
  where "recon_scan" in stages \
    and "soc::print_sensitive_dump" in stages \
    and "smb_traffic_spike" in stages
}
this = {
  time: $finding_time, // use now() in a live pipeline
  metadata: {
    product: {name: "Tenzir", vendor_name: "Tenzir"},
    uid: f"finding-create-multistage-{host}-{first}",
    version: "1.9.0",
  },
  class_uid: 2004,
  category_uid: 2,
  activity_id: 1,
  severity_id: 5,
  status_id: 1,
  is_alert: true,
  start_time: first,
  end_time: last,
  finding_info: {
    uid: f"multistage-{host}-{first}",
    title: f"Multi-stage intrusion on {host}",
    analytic: {
      name: "Multi-stage intrusion",
      uid: "multistage_intrusion",
      type_id: 1,
    },
    related_events: source_event_uids.map(uid => {uid: uid}),
    related_events_count: source_event_uids.length(),
  },
  device: {hostname: host},
}
type_uid = class_uid * 100 + activity_id
```

```tql
{
  time: 2026-07-01T10:06:05Z,
  metadata: {
    product: {
      name: "Tenzir",
      vendor_name: "Tenzir",
    },
    uid: "finding-create-multistage-ws-17-2026-07-01T10:00:00Z",
    version: "1.9.0",
  },
  class_uid: 2004,
  category_uid: 2,
  activity_id: 1,
  severity_id: 5,
  status_id: 1,
  is_alert: true,
  start_time: 2026-07-01T10:00:00Z,
  end_time: 2026-07-01T10:06:00Z,
  finding_info: {
    uid: "multistage-ws-17-2026-07-01T10:00:00Z",
    title: "Multi-stage intrusion on ws-17",
    analytic: {
      name: "Multi-stage intrusion",
      uid: "multistage_intrusion",
      type_id: 1,
    },
    related_events: [
      {
        uid: "finding-create-recon-ws-17-1000",
      },
      {
        uid: "finding-create-print-dump-ws-17-1003",
      },
      {
        uid: "finding-create-smb-spike-ws-17-1006",
      },
    ],
    related_events_count: 3,
  },
  device: {
    hostname: "ws-17",
  },
  type_uid: 200401,
}
```

The verdict follows the same conventions as its stages: `time` records when the combined finding was created, `start_time` and `end_time` span the contributing evidence, and the severity reflects the combination, not any single stage. What makes it a multi-stage verdict is the linkage: `related_events` and `related_events_count` let analysts pivot from the verdict to every contributing finding.

When you correlate stages with streaming [`join`](../../reference/operators/join.md), build `related_events` directly from each matched stage’s `metadata.uid`, for example `[{uid: metadata.uid}, {uid: exploit.metadata.uid}, {uid: exfil.metadata.uid}]`, with `start_time: time` and `end_time: exfil.time`.

### Escalate through an incident workflow

A multi-stage match is still a Detection Finding. OCSF reserves [Incident Finding](https://schema.ocsf.io/classes/incident_finding) (`class_uid: 2005`) for records that a workflow acts on: it requires `finding_info_list` and an `activity_id` from its Create/Update/Close lifecycle, and recommends `impact`, `priority`, and `desc`. Emit one only when your pipeline genuinely opens incidents, for example when handing off to a case management system, and set `is_alert: true` on creation, not on updates or closes. Until then, a Detection Finding with `related_events` carries the full composition story.

To scope findings against a finite asset or vulnerability snapshot or suppress authorized scanners inside a single pipeline, use [`join`](../../reference/operators/join.md) with `kind="semi"` or `kind="anti"`, as shown in our guide on [joining event streams](../enrich/join-event-streams.md).

## See also

* [Detections](../../explanations/detections.md)
* [Match events with TQL](match-events-with-tql.md)
* [Model detections in OCSF](model-detections-in-ocsf.md)
* [Detect over time windows](detect-over-time-windows.md)
* [Use lookup tables](../enrich/use-lookup-tables.md)
* [Join event streams](../enrich/join-event-streams.md)
* [Manage packages](../manage-packages.md)
