---
title: "repeat"
canonical: https://tenzir.com/docs/reference/functions/repeat
source: https://tenzir.com/docs/reference/functions/repeat.md
section: "Docs"
---

# repeat

> Repeats a string a specified number of times.

Repeats a string a specified number of times.

```tql
repeat(x:string, n:int) -> string
```

## Description

The `repeat` function returns a new string consisting of `x` repeated `n` times. If `n` is `0`, the function returns an empty string.

### `x: string`

The string to repeat.

### `n: int`

The number of times to repeat `x`. Must be non-negative.

## Examples

### Repeat a string

```tql
from {message: "na".repeat(8)}
```

```tql
{message: "nananananananana"}
```

### Repeat zero times

```tql
from {message: "na".repeat(0)}
```

```tql
{message: ""}
```

## See Also

* [`pad_end`](pad_end.md)
* [`pad_start`](pad_start.md)
* [`replace`](replace.md)
* [Manipulate strings](../../guides/shape/manipulate-strings.md)

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
