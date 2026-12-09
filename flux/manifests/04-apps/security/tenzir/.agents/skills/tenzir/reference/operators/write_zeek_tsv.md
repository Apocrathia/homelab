---
title: "write_zeek_tsv"
canonical: https://tenzir.com/docs/reference/operators/write_zeek_tsv
source: https://tenzir.com/docs/reference/operators/write_zeek_tsv.md
section: "Docs"
---

# write_zeek_tsv

> Transforms event stream into Zeek Tab-Separated Value byte stream.

Transforms event stream into Zeek Tab-Separated Value byte stream.

```tql
write_zeek_tsv [set_separator=str, empty_field=str, unset_field=str, disable_timestamp_tags=bool]
```

## Description

The [Zeek](https://zeek.org) network security monitor comes with its own tab-separated value (TSV) format for representing logs. This format includes additional header fields with field names, type annotations, and additional metadata.

The `write_zeek_tsv` operator (re)generates the TSV metadata based on Tenzir’s internal schema. Tenzir’s data model is a superset of Zeek’s, so the conversion into Zeek TSV may be lossy. The Zeek types `count`, `real`, and `addr` map to the respective Tenzir types `uint64`, `double`, and `ip`.

### `set_separator = str (optional)`

Specifies the set separator.

Defaults to `,`.

### `empty_field = str (optional)`

Specifies the separator for empty fields.

Defaults to `(empty)`.

### `unset_field = str (optional)`

Specifies the separator for unset “null” fields.

Defaults to `-`.

### `disable_timestamp_tags = bool (optional)`

Disables the `#open` and `#close` timestamp tags.

Defaults to `false`.

## Examples

### Write pipelines results in Zeek TSV format

```tql
subscribe "zeek-logs"
where duration > 2s and id.orig_p != 80
to_file "filtered_conn.log" {
  write_zeek_tsv
}
```

## See Also

* [`read_zeek_json`](read_zeek_json.md)
* [`read_zeek_tsv`](read_zeek_tsv.md)
* [Zeek](https://tenzir.com/product/integrations/zeek.md)

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
