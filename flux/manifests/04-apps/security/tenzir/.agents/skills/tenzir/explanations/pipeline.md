---
title: "Pipeline"
canonical: https://tenzir.com/docs/explanations/pipeline
source: https://tenzir.com/docs/explanations/pipeline.md
section: "Docs"
---

# Pipeline

> A Tenzir pipeline is a chain of operators that represents a dataflow. Operators are the atomic building blocks that produce, transform, or consume data. Think of them as Unix or Powershell commands where the result from one command is feeding into the next:

A Tenzir **pipeline** is a chain of **operators** that represents a dataflow. Operators are the atomic building blocks that produce, transform, or consume data. Think of them as Unix or Powershell commands where the result from one command is feeding into the next:

Pipeline Chaining

Our pipelines have 3 types of operators: **inputs** that produce data, **outputs** that consume data, and **transformations** that do both:

Pipeline Structure

You write pipelines in the [Tenzir Query Language (TQL)](language.md), a language that we developed from the ground up to concisely describe such dataflows. Our explanation of the [pipeline executor](executor.md) covers how Tenzir runs them, including operator fusion and parallel execution.

Learn TQL

Head over to our [language documentation](language.md) for an in-depth explanation of how TQL works. We’re continuing here with high-level architectural aspects of the pipeline execution model.

## Where Pipelines Run

A pipeline runs in one of three places, and the place decides how it starts, where its events go, and how long it lives. The three places build on each other: you try an idea on your machine or ad hoc, and once the events look right, you add the pipeline to the configuration and deploy it, as our [quickstart](../guides/quickstart.md) does.

### On Your Machine

Try TQL on local files and test packages, with no deployment and no account.

* **Starts with** `tenzir run`, in its own, local process.
* **Events go to** standard output.
* **Packages** are those that `tenzir package fetch` downloaded.
* **Runs until** it ends or you stop it.

### Ad Hoc on a Deployment

Look at data on a deployment once. The events are the result, so an ad-hoc pipeline starts with an input and has no output of its own.

* **Starts with** the Explorer in the app, `tenzir run -r`, an agent via MCP, or the API.
* **Events go to** you, streamed through the platform.
* **Packages** are those of the deployment’s configuration.
* **Runs until** it ends, you stop it, nobody reads its events for a minute, or the deployment restarts, since the deployment never stores it.
* **Limits** are 100,000 events per pipeline and four ad-hoc pipelines per deployment at a time.

### Deployed

Move data in production. The pipeline is a file in the `pipelines/` folder of the [configuration](configuration.md), so every change to it is a commit that can be reviewed.

* **Starts with** a deploy of the configuration.
* **Events go to** the pipeline’s own outputs.
* **Packages** are those of the deployment’s configuration.
* **Runs until** a configuration removes it or you stop it, across restarts.

Our explanation of [deployments](deployment.md#what-a-deployment-runs) covers what else a deployment runs, and our explanation of [metering](metering.md) describes how Tenzir measures the bytes that deployed and ad-hoc pipelines read and write.

## Typed Operators

Tenzir pipelines operate both ond unstructured stream of bytes and typed event streams. The execution model ensures type safety while maintaining high performance through batching and parallel processing.

An operator has an **upstream** and **downstream** type:

Upstream and Downstream Types

This typing ensures pipelines are well-formed. Adjacent operators must have matching types: the downstream type of one operator must match the upstream type of the next, i.e., upstream/downstream types of adjacent operators have to match. Otherwise the pipeline is malformed.

With these operators as building blocks, you can create all kinds of pipelines, as long as they follow the two principal rules of (1) sequencing inputs, transformations, and outputs, and (2) ensuring that operator upstream/downstream types match. Here are examples of other valid pipeline variations:

Operator Composition Examples

## Multi-Schema Dataflows

Pipelines transport both bytes and events. Events travel in batches that store many events column by column, allowing operators to process many values in one loop.

A single pipeline, and even a single batch, can hold events with multiple schemas. Database tables and data frames typically require a fixed schema; in Tenzir, schemas can change from one event to the next. You write transformations for individual events, as in a document-oriented engine, while Tenzir executes them over columnar batches:

<!--?xml version="1.0" standalone="no"?-->Structured vs document-oriented engines

The schema variance begins early in the data flow, where parsers emit events with changing fields, and the same field may hold an IP address in one event and a hostname in the next. Tenzir keeps such events together in one batch. Every event keeps its own fields in their original order, and a field with values of different types stores them side by side. Neither a new field nor a changed type forces a new batch, so even a stream in which every event has a different schema than its predecessor flows in large batches and in its original order. Our explanation of the [data model](data-model.md) describes how batches achieve this.

Some operators only work with exactly one schema at a time, such as the CSV printer [`write_csv`](../reference/operators/write_csv.md), which first writes a header and then all subsequent rows have to adhere to the emitted schema. Such operators cannot handle events with changing schemas.

Most transformations only need field names, for example `where id.orig_h in 10.0.0.0/8` or `select src_ip, dest_ip, proto`. Schemas are inferred automatically in parsers, but you can also seed a parser with a schema that you define explicitly.

## Optimization

Before a pipeline runs, the **optimizer** rewrites it so that the source reads, transfers, and decodes only what the rest of the pipeline needs. It walks the pipeline from its last operator to its first and hands every operator a request from its downstream neighbor. The request captures four things:

* **Predicates** from [`where`](../reference/operators/where.md) that filter the operator’s output.
* An **ordering** requirement: whether downstream depends on the event order.
* A **limit** from [`head`](../reference/operators/head.md): how many events downstream needs at most.
* A **projection** from [`select`](../reference/operators/select.md): the fields downstream reads.

An operator that does not affect a requirement passes it on. One that does, adjusts or stops it: [`set`](../reference/operators/set.md) rewrites a predicate over the fields it assigns, [`sort`](../reference/operators/sort.md) stops a limit because it needs all of its input, and any reference to `this` widens a projection to all fields. The source at the start receives what survived and acts on the parts it understands.

The rewrite through [`set`](../reference/operators/set.md) lets a filter pass field renames, constants, record literals, and whole-event assignments such as `this = move this.ocsf`. For example, `y = x | where y == 42` turns into `where x == 42 | y = x`. A field that `move` or [`drop`](../reference/operators/drop.md) removes reads as `null`. When a predicate reads a field without an exact equivalent in the input, for example one assigned from `now()`, the predicate stays after the assignment. This is how a filter on OCSF fields reaches the source through a normalization operator.

The operands of a top-level `and` move independently, because `where a and b` keeps the same events as `where a | where b`. After `t = now()`, the predicate `x == 1 and t > 2024-01-01` splits: `x == 1` moves in front of the assignment, and `t > 2024-01-01` stays after it. An `and` inside `or` or `not` stays whole. An operand runs only on the events that the operands before it keep. So when the left operand is `null`, the right one no longer runs, and its warnings and errors disappear. An operand that moves ahead can also warn for events that an operand left behind drops.

On the way, the optimizer simplifies every predicate. It evaluates the parts that do not depend on the event and removes the branches of `and` and `or` that cannot change the result. After `class_uid = 3002`, the predicate `class_uid == 3002 and src_ip == 1.2.3.4` becomes `src_ip == 1.2.3.4`, and `class_uid == 4001` becomes `false`. The optimizer does not evaluate a part that would emit a warning at runtime, such as `1 / 0`. Removing a branch can still drop its warnings: `x == 1 / 0 or true` becomes `true` and no longer warns.

A filter also moves in front of `if` and `match`. Every event takes exactly one branch, so the optimizer rewrites the predicate through each branch and combines the results with the conditions that send an event to that branch. For example, `if x == 1 { y = a } else { y = b } | where y == 42` turns into `where a == 42 if x == 1 else b == 42` in front of the `if`. Branches that can’t keep an event drop out of the predicate. Behind a `match` on the event ID whose arms assign different OCSF classes, `where class_uid == 3002` becomes a predicate on the event IDs of the arms that assign `3002`. A branch that ends in a sink still receives all of its events. The filter stays inside the branches if the optimizer can’t repeat the routing in a predicate, for example when the condition calls `random()`, or when a `match` pattern is a list or a record.

A filter also reads through some functions whose result it accesses. Behind `this = ocsf_cast(this)`, the predicate `src_endpoint.hostname == "dc01"` turns into one on the input’s `src_endpoint.hostname`. A cast keeps or drops a field depending on the schema that an event resolves to, so the predicate first carries the schema lookup along. Once the mapping before the cast assigns `class_uid` and `metadata.version` as constants, the lookup folds away: the predicate becomes `Computer == "dc01"` for a mapping that copies `Computer`, plus a check that the value is a string, which the cast requires. Filters on the fields that [`select_matching`](../reference/functions/select_matching.md) and [`drop_matching`](../reference/functions/drop_matching.md) keep read the input, and those on fields they drop read `null`.

Take this pipeline:

```tql
from_clickhouse table="logs.events"
where severity > 3 or source == "fw"
select id, message
head 100
```

Read literally, it fetches every row and column, then discards most of them. Instead, ClickHouse takes over the three operators, and [`from_clickhouse`](../reference/operators/from_clickhouse.md) sends a single query equivalent to:

```sql
SELECT id, message
FROM logs.events
WHERE (severity > 3 OR source = 'fw')
LIMIT 100
```

Sources use what the optimizer tells them in one of two ways, and the two differ in whose semantics the result follows.

### Sources that act on hints

A source that reads local data, such as [`read_parquet`](../reference/operators/read_parquet.md), treats the request as **hints**: it skips row groups that no predicate can match, decodes only the fields of the projection, and stops after the limit. The [`where`](../reference/operators/where.md), [`select`](../reference/operators/select.md), and [`head`](../reference/operators/head.md) stay in the pipeline and run on what the source produces, so a source that acts on a hint only partially, or not at all, still produces the same output. The result is always TQL’s.

### Sources whose target takes over operators

A remote source, such as [`from_clickhouse`](../reference/operators/from_clickhouse.md), [`from_splunk`](../reference/operators/from_splunk.md), or [`from_microsoft_defender`](../reference/operators/from_microsoft_defender.md), writes the operators after it into the request to the system it reads from, its **target**. After the walk, the optimizer offers the source the chain of [`where`](../reference/operators/where.md), [`select`](../reference/operators/select.md), [`drop`](../reference/operators/drop.md), [`summarize`](../reference/operators/summarize.md), [`sort`](../reference/operators/sort.md), and [`head`](../reference/operators/head.md) directly behind it. The source takes over the longest run of that chain that its target can spell, and those operators leave the pipeline: they run in the target, with the target’s semantics, such as how it compares `null` and text in a filter or where it sorts `null`. The first operator that the target cannot spell, and everything after it, runs in Tenzir with TQL semantics. Tenzir splits a [`where`](../reference/operators/where.md) at `and`, so the target can still take over the conjuncts that it spells.

This is what lets a database compute a summary and return one row per group, or a SIEM sort and limit its results, instead of shipping every event to Tenzir. To run every operator in Tenzir with TQL semantics instead, set `pushdown=false` on the source, which then still reads only the fields that the pipeline uses.

Our explanation of [transpilation](transpilation.md) covers this remote execution model, plan-time diagnostics, and truncation limits in detail. Our [optimizations reference](../reference/optimizations.md) lists the sources, compares what their targets compute, and links a page per target that describes its native semantics. When downstream does not depend on event order, operators may take faster code paths that reorder events, for example a parser that splits its input across several jobs.

Federated Search

These optimizations reach any source, including operators that query remote storage, databases, or SIEMs, which is what makes **federated search** across distributed systems a transparent capability of the engine rather than a feature you configure.
