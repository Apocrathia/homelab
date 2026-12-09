---
title: "reverse"
canonical: https://tenzir.com/docs/reference/functions/reverse
source: https://tenzir.com/docs/reference/functions/reverse.md
section: "Docs"
---

# reverse

> Reverses the characters of a string.

Reverses the characters of a string.

```tql
reverse(x:string) -> string
```

## Description

The `reverse` function returns a new string with the characters of `x` in reverse order.

This function operates on Unicode codepoints, not grapheme clusters. Hence, it will not correctly reverse grapheme clusters composed of multiple codepoints.

## Examples

### Reverse a string

```tql
from {x: reverse("hello")}
```

```tql
{x: "olleh"}
```

## See Also

* [`slice`](slice.md)
* [`length_chars`](length_chars.md)
* [Manipulate strings](../../guides/shape/manipulate-strings.md)

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
