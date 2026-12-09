---
title: "bit_xor"
canonical: https://tenzir.com/docs/reference/functions/bit_xor
source: https://tenzir.com/docs/reference/functions/bit_xor.md
section: "Docs"
---

# bit_xor

> Computes the bit-wise XOR of its arguments.

Computes the bit-wise XOR of its arguments.

```tql
bit_xor(lhs:number, rhs:number) -> number
```

## Description

The `bit_xor` function computes the bit-wise XOR (exclusive OR) of `lhs` and `rhs`. The operation is performed on each corresponding bit position of the two numbers.

### `lhs: number`

The left-hand side operand.

### `rhs: number`

The right-hand side operand.

## Examples

### Perform bit-wise XOR on integers

```tql
from {x: bit_xor(5, 3)}
```

```tql
{x: 6}
```

## See Also

* [`bit_and`](bit_and.md)
* [`bit_not`](bit_not.md)
* [`bit_or`](bit_or.md)
* [`shift_left`](shift_left.md)
* [`shift_right`](shift_right.md)

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
