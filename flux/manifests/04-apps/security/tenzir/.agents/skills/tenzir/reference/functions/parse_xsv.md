---
title: "parse_xsv"
canonical: https://tenzir.com/docs/reference/functions/parse_xsv
source: https://tenzir.com/docs/reference/functions/parse_xsv.md
section: "Docs"
---

# parse_xsv

> Parses a string as delimiter separated values.

Parses a string as delimiter separated values.

```tql
parse_xsv(input:string, field_separator=string, list_separator=string, null_value=string,
          header=list<string>|string,
         [auto_expand=bool, auto_fill=bool, quotes=string, schema=string,
          selector=string, schema_only=bool, infer_types=bool,
          unflatten_separator=string]) -> record
```

## Description

The `parse_xsv` function parses a string as [XSV](https://en.wikipedia.org/wiki/Delimiter-separated_values), a generalization of CSV with a more flexible separator specification.

The following table lists existing XSV configurations:

| Format                                                            | Field Separator | List Separator | Null Value |
| ----------------------------------------------------------------- | --------------- | -------------- | ---------- |
| [`csv`](parse_csv.md) | `,`             | `;`            | empty      |
| [`ssv`](parse_ssv.md) | `<space>`       | `,`            | `-`        |
| [`tsv`](parse_tsv.md) | `\t`            | `,`            | `-`        |

### `header = list<string>|string`

A list of strings to be used as the column names, or a `string` to be parsed as the `header` for the parsed values.

### `field_separator = string`

The string separating different fields.

### `list_separator = string`

The `string` separating the elements *inside* a list. If this string is found outside of quotes in a field, that field will become a list. If this string is empty, list parsing is disabled.

### `null_value = string`

The string denoting an absent value.

### `auto_expand = bool (optional)`

Add a field for every excess value instead of dropping the excess values. The added fields are named `unnamed1`, `unnamed2`, and so on. Each string gets only the fields for its own excess values, independent of other strings.

### `auto_fill = bool (optional)`

Silently fill missing trailing values in a row with `null` instead of emitting a warning. The missing fields are already filled with `null` either way; this option only suppresses the warning.

### `quotes = string (optional)`

A string of not escaped characters that are supposed to be considered as quotes.

Defaults to the characters `"'`.

### `infer_types = bool (optional)`

Infer the types of values that the parsed format represents as strings. With `infer_types=true`, strings that spell numbers, booleans, IP addresses, subnets, times, or durations get those types. Fields that have a type in the chosen `schema` always get that type.

Defaults to `false`.

### `schema = string (optional)`

Provide the name of a schema to be used by the parser.

If a schema with a matching name is installed, the result will always have all fields from that schema.

* Fields that are specified in the schema, but did not appear in the input will be null.
* Fields that appear in the input, but not in the schema will also be kept. Use `schema_only=true` to reject fields that are not in the schema.

If the given schema does not exist, this option instead assigns the output schema name only.

The `schema` option is incompatible with the `selector` option.

### `selector = string (optional)`

Designates a field value as schema name with an optional dot-separated prefix.

The string is parsed as `<fieldname>[:<prefix>]`. The `prefix` is optional and will be prepended to the field value to generate the schema name.

For example, the Suricata EVE JSON format includes a field `event_type` that contains the event type. Setting the selector to `event_type:suricata` causes an event with the value `flow` for the field `event_type` to map onto the schema `suricata.flow`.

The `selector` option is incompatible with the `schema` option.

### `schema_only = bool (optional)`

When working with an existing schema, this option will ensure that the output schema has *only* the fields from that schema.

If the schema name is obtained via a `selector` and it does not exist, this has no effect.

This option requires either `schema` or `selector` to be set.

### `unflatten_separator = string (optional)`

A delimiter that, if present in keys, causes values to be treated as values of nested records.

A popular example of this is the [Zeek JSON](../operators/read_zeek_json.md) format. It includes the fields `id.orig_h`, `id.orig_p`, `id.resp_h`, and `id.resp_p` at the top-level. The data is best modeled as an `id` record with four nested fields `orig_h`, `orig_p`, `resp_h`, and `resp_p`.

Without an unflatten separator, the data looks like this:

Without unflattening

```json
{
  "id.orig_h": "1.1.1.1",
  "id.orig_p": 10,
  "id.resp_h": "1.1.1.2",
  "id.resp_p": 5
}
```

With the unflatten separator set to `.`, Tenzir reads the events like this:

With 'unflatten'

```json
{
  "id": {
    "orig_h": "1.1.1.1",
    "orig_p": 10,
    "resp_h": "1.1.1.2",
    "resp_p": 5
  }
}
```

### Duplicate Keys

If the parser encounters a duplicate key in an event, it will transparently upgrade the field to be a list of values instead.

For a simple example, consider this JSON file:

Duplicate Keys

```json
{"key": 7}
{"key": 0.0, "key": 1}
{"key": 42}
```

```tql
{key: 7}
{key: [0.0, 1]}
{key: 42}
```

The values keep their individual types, so the list can mix values of different types:

Mixed Types

```json
{"key": 0.0, "key": "1.1.1.1", "key": "example.com"}
```

```tql
{key: [0.0, 1.1.1.1, "example.com"]}
```

When you provide a `schema` or `selector`, the last value of a repeated key wins instead.

## Examples

```tql
from { input: "1,2,3" }
output = input.parse_xsv(
  field_separator=",",
  list_separator= ";",
  null_value="",
  header=["a","b","c"],
)
```

```tql
{
  input: "1,2,3",
  output: {
    a: "1",
    b: "2",
    c: "3",
  },
}
```

## See Also

* [`read_xsv`](../operators/read_xsv.md)
* [`parse_csv`](parse_csv.md)
* [`parse_ssv`](parse_ssv.md)
* [`parse_tsv`](parse_tsv.md)

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
