---
title: "collect"
canonical: https://tenzir.com/docs/reference/functions/collect
source: https://tenzir.com/docs/reference/functions/collect.md
section: "Docs"
---

# collect

> Creates a list of all non-null grouped values, preserving duplicates.

Creates a list of all non-null grouped values, preserving duplicates.

```tql
collect(xs:list) -> list
```

## Description

The `collect` function returns a list of all non-null values in `xs`, including duplicates.

### `xs: list`

The values to collect.

## Examples

### Collect values into a list

```tql
from {x: 1}, {x: 2}, {x: 2}, {x: 3}
summarize values=collect(x)
```

```tql
{values: [1, 2, 2, 3]}
```

## See Also

* [`collect_record`](collect_record.md)
* [`distinct`](distinct.md)
* [`sum`](sum.md)
* [Aggregate event streams](../../guides/analyze/aggregate-event-streams.md)

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
