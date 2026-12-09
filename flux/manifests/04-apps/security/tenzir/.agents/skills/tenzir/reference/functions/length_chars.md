---
title: "length_chars"
canonical: https://tenzir.com/docs/reference/functions/length_chars
source: https://tenzir.com/docs/reference/functions/length_chars.md
section: "Docs"
---

# length_chars

> Returns the length of a string in characters.

Returns the length of a string in characters.

```tql
length_chars(x:string) -> int
```

## Description

The `length_chars` function returns the character length of the `x` string.

## Examples

### Get the character length of a string

For ASCII strings, the character length is the same as the number of bytes:

```tql
from {x: "hello".length_chars()}
```

```tql
{x: 5}
```

For Unicode, this may not be the case:

```tql
from {x: "👻".length_chars()}
```

```tql
{x: 1}
```

## See Also

* [`length`](length.md)
* [`length_bytes`](length_bytes.md)
* [Manipulate strings](../../guides/shape/manipulate-strings.md)

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
