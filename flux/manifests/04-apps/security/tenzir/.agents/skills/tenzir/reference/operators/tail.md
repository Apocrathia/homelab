---
title: "tail"
canonical: https://tenzir.com/docs/reference/operators/tail
source: https://tenzir.com/docs/reference/operators/tail.md
section: "Docs"
---

# tail

> Limits the input to the last n events.

Limits the input to the last `n` events.

```tql
tail [n:int]
```

## Description

Forwards the last `n` events and discards the rest.

`tail n` is a shorthand notation for [`slice begin=-n`](slice.md).

### `n: int (optional)`

The number of events to keep.

Defaults to `10`.

## Examples

### Get the last 10 results

```tql
export
tail
```

### Get the last 5 results

```tql
export
tail 5
```

## See Also

* [`head`](head.md)
* [`slice`](slice.md)
* [Slice and sample data](../../guides/optimize/slice-and-sample-data.md)

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
