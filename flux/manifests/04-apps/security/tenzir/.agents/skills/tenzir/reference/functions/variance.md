---
title: "variance"
canonical: https://tenzir.com/docs/reference/functions/variance
source: https://tenzir.com/docs/reference/functions/variance.md
section: "Docs"
---

# variance

> Computes the variance of all grouped values.

Computes the variance of all grouped values.

```tql
variance(xs:list) -> float
```

## Description

The `variance` function returns the variance of all numeric values in `xs`.

### `xs: list`

The values to evaluate.

## Examples

### Compute the variance of values

```tql
from {x: 1}, {x: 2}, {x: 3}
summarize variance_value=variance(x)
```

```tql
{variance_value: 0.666}
```

## See Also

* [`stddev`](stddev.md)
* [`mean`](mean.md)
* [Aggregate event streams](../../guides/analyze/aggregate-event-streams.md)

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
