---
title: "discard"
canonical: https://tenzir.com/docs/reference/operators/discard
source: https://tenzir.com/docs/reference/operators/discard.md
section: "Docs"
---

# discard

> Discards all incoming events.

Discards all incoming events.

```tql
discard
```

## Description

The `discard` operator discards all the incoming events immediately, without rendering them or doing any additional processing.

This operator is mainly used to test or benchmark pipelines.

## Examples

### Benchmark to see how long it takes to export everything

```tql
export
discard
```

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.

Parallelizable: a parallel pipeline may run this operator on several cores at once.
