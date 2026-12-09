---
title: "print_tsv"
canonical: https://tenzir.com/docs/reference/functions/print_tsv
source: https://tenzir.com/docs/reference/functions/print_tsv.md
section: "Docs"
---

# print_tsv

> Prints a record as a tab-separated string of values.

Prints a record as a tab-separated string of values.

```tql
print_tsv(input:record, [list_separator=str, null_value=str]) -> string
```

## Description

The `print_tsv` function prints a record’s values as a tab separated string.

A nested record contributes the values of its fields. A `null` nested record prints as a single `null_value`, like any other `null`.

### `input: record`

The record you want to print.

### `list_separator = str (optional)`

The string separating the elements in list fields.

Defaults to `“,”`.

### `null_value = str (optional)`

The string denoting an absent value.

Defaults to `“-”`.

## Examples

```tql
from {
  x:1,
  y:true,
  z: "String"
}
output = this.print_tsv()
```

```tql
{
  x: 1,
  y: true,
  z: "String",
  output: "1\ttrue\tString",
}
```

## See Also

* [`write_tsv`](../operators/write_tsv.md)
* [`parse_tsv`](parse_tsv.md)

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
