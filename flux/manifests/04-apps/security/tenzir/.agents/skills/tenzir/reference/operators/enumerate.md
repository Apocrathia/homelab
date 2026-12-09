---
title: "enumerate"
canonical: https://tenzir.com/docs/reference/operators/enumerate
source: https://tenzir.com/docs/reference/operators/enumerate.md
section: "Docs"
---

# enumerate

> Add a field with the number of preceding events.

Add a field with the number of preceding events.

```tql
enumerate [out:field, group=any]
```

## Description

The `enumerate` operator adds a new field with the number of preceding events to the beginning of the input record.

### `out: field (optional)`

Sets the name of the output field.

Defaults to `"#"`.

### `group: any (optional)`

Groups events by the specified expression and enumerates within each group. When provided, an independent enumeration counter is used for each unique value of the grouping expression.

## Examples

### Enumerate the input by prepending row numbers

```tql
from {x: "a"}, {x: "b"}, {x: "c"}
enumerate
```

```tql
{"#": 0, x: "a"}
{"#": 1, x: "b"}
{"#": 2, x: "c"}
```

### Use a custom field for the row numbers

```tql
from {x: true}, {x: false}
enumerate index
```

```tql
{index: 0, x: true}
{index: 1, x: false}
```

### Count within groups

```tql
from {x: 1}, {x: 2}, {x: 1}, {x: 2}
enumerate count, group=x
count = count + 1
```

```tql
{count: 1, x: 1}
{count: 1, x: 2}
{count: 2, x: 1}
{count: 2, x: 2}
```

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
