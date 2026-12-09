---
title: "months"
canonical: https://tenzir.com/docs/reference/functions/months
source: https://tenzir.com/docs/reference/functions/months.md
section: "Docs"
---

# months

> Converts a number to equivalent months.

Converts a number to equivalent months.

```tql
months(x:number) -> duration
```

## Description

This function returns months equivalent to a number, i.e., `number * 1/12 * 1y`.

### `x: number`

The number to convert.

## See Also

[`years`](years.md), [`months`](months.md), [`weeks`](weeks.md), [`days`](days.md), [`hours`](hours.md), [`minutes`](minutes.md), [`seconds`](seconds.md), [`milliseconds`](milliseconds.md), [`microseconds`](microseconds.md), [`nanoseconds`](nanoseconds.md)

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
