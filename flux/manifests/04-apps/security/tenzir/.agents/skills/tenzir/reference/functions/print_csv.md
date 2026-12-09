---
title: "print_csv"
canonical: https://tenzir.com/docs/reference/functions/print_csv
source: https://tenzir.com/docs/reference/functions/print_csv.md
section: "Docs"
---

# print_csv

> Prints a record as a comma-separated string of values.

Prints a record as a comma-separated string of values.

```tql
print_csv(input:record, [list_separator=str, null_value=str]) -> string
```

## Description

The `print_csv` function prints a record’s values as a comma separated string.

A nested record contributes the values of its fields. A `null` nested record prints as a single `null_value`, like any other `null`.

### `input: record`

The record you want to print.

### `list_separator = str (optional)`

The string separating the elements in list fields.

Defaults to `“;”`.

### `null_value = str (optional)`

The string denoting an absent value.

Defaults to `“”`.

## Examples

```tql
from {
  x:1,
  y:true,
  z: "String"
}
output = this.print_csv()
```

```tql
{
  x: 1,
  y: true,
  z: "String",
  output: "1,true,String",
}
```

## See Also

* [`write_csv`](../operators/write_csv.md)
* [`parse_csv`](parse_csv.md)

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
