---
title: "nanoseconds"
canonical: https://tenzir.com/docs/reference/functions/nanoseconds
source: https://tenzir.com/docs/reference/functions/nanoseconds.md
section: "Docs"
---

# nanoseconds

> Converts a number to equivalent nanoseconds.

Converts a number to equivalent nanoseconds.

```tql
nanoseconds(x:number) -> duration
```

## Description

This function returns nanoseconds equivalent to a number, i.e., `number * 1ns`.

### `x: number`

The number to convert.

## See Also

[`years`](years.md), [`months`](months.md), [`weeks`](weeks.md), [`days`](days.md), [`hours`](hours.md), [`minutes`](minutes.md), [`seconds`](seconds.md), [`milliseconds`](milliseconds.md), [`microseconds`](microseconds.md), [`nanoseconds`](nanoseconds.md)

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
