---
title: "reverse"
canonical: https://tenzir.com/docs/reference/operators/reverse
source: https://tenzir.com/docs/reference/operators/reverse.md
section: "Docs"
---

# reverse

> Reverses the event order.

Reverses the event order.

```tql
reverse
```

## Description

`reverse` is a shorthand notation for [`slice stride=-1`](slice.md).

Potentially High Memory Usage

Use caution when applying this operator to large inputs. It currently buffers all data in memory. Out-of-core processing is on our roadmap.

## Examples

### Reverse a stream of events

```tql
from {x: 1}, {x: 2}, {x: 3}
reverse
```

```tql
{x: 3}
{x: 2}
{x: 1}
```

## See Also

* [`sort`](sort.md)
* [Slice and sample data](../../guides/optimize/slice-and-sample-data.md)

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
