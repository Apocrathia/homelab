---
title: "microseconds"
canonical: https://tenzir.com/docs/reference/functions/microseconds
source: https://tenzir.com/docs/reference/functions/microseconds.md
section: "Docs"
---

# microseconds

> Converts a number to equivalent microseconds.

Converts a number to equivalent microseconds.

```tql
microseconds(x:number) -> duration
```

## Description

This function returns microseconds equivalent to a number, i.e., `number * 1us`.

### `x: number`

The number to convert.

## See Also

[`years`](years.md), [`months`](months.md), [`weeks`](weeks.md), [`days`](days.md), [`hours`](hours.md), [`minutes`](minutes.md), [`seconds`](seconds.md), [`milliseconds`](milliseconds.md), [`microseconds`](microseconds.md), [`nanoseconds`](nanoseconds.md)

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
