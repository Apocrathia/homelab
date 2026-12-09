---
title: "length"
canonical: https://tenzir.com/docs/reference/functions/length
source: https://tenzir.com/docs/reference/functions/length.md
section: "Docs"
---

# length

> Retrieves the length of a list.

Retrieves the length of a list.

```tql
length(xs:list) -> int
```

## Description

The `length` function returns the number of elements in the list `xs`.

## Examples

### Get the length of a list

```tql
from {n: [1, 2, 3].length()}
```

```tql
{n: 3}
```

## See Also

* [`is_empty`](is_empty.md)
* [`length_bytes`](length_bytes.md)
* [`length_chars`](length_chars.md)
* [Shape lists](../../guides/shape/shape-lists.md)

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
