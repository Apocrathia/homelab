---
title: "read_parquet"
canonical: https://tenzir.com/docs/reference/operators/read_parquet
source: https://tenzir.com/docs/reference/operators/read_parquet.md
section: "Docs"
---

# read_parquet

> Reads events from a Parquet byte stream.

Reads events from a Parquet byte stream.

```tql
read_parquet [encryption_key=secret, decimal_format=string]
```

## Description

Reads events from a [Parquet](https://parquet.apache.org/) byte stream.

[Apache Parquet](https://parquet.apache.org/) is a columnar storage format that a variety of data tools support.

Limitation

Tenzir currently assumes that all Parquet files use metadata recognized by Tenzir. We plan to lift this restriction in the future.

### `encryption_key = secret (optional)`

Decrypts Parquet data using the supplied raw AES key. Pass the same 16-, 24-, or 32-byte key that [`write_parquet`](write_parquet.md) used. The reader does not decode the key. If your secret stores base64 text, pass `encryption_key=decode_base64(secret("PARQUET_KEY"))`. For hexadecimal text, use `decode_hex` instead.

When you supply this argument, the reader rejects plaintext files and reports an error for an incorrect key or an authentication failure. Without it, the reader cannot read files with an encrypted footer. Specify `read_parquet` explicitly when reading encrypted files, because automatic format detection cannot supply the key.

Encrypted files written by DuckDB 1.5.6 are incompatible with this reader. DuckDB can read encrypted files written by Tenzir.

Decryption works with both buffered byte streams and seekable files, including S3 range reads, projection, filtering, and limits.

### `decimal_format = string (optional)`

Controls how Arrow `Decimal128` values are read:

* `"string"` preserves the decimal values as strings without losing precision.
* `"float"` converts them to floating-point numbers, which can lose precision. Decimal values in maps are unsupported in this mode.

Defaults to `"string"`. The setting also applies to decimal values nested in records and lists.

## Optimizations

The operator acts on the hints that the [optimizer](../../explanations/pipeline.md#optimization) pushes toward it:

* [`where`](where.md) predicates are evaluated as each row group decodes. Row groups whose statistics show that no row can match are skipped entirely. This works best for comparisons of a sorted or clustered field, such as a timestamp, with a constant.
* [`select`](select.md) narrows the decoded columns to the fields the pipeline reads, including fields that only the filter references. Selecting a field of a record decodes only that field. Fields inside lists and maps, and values such as subnets, are decoded whole.
* [`head`](head.md) stops decoding once enough events pass the filter.

The `where`, `select`, and `head` operators stay in the pipeline, so the result is the same whether or not the reader acts on the hints. A filter that calls a function conservatively keeps all columns.

When `read_parquet` heads the subpipeline of [`from_file`](from_file.md), [`from_s3`](from_s3.md), [`from_google_cloud_storage`](from_google_cloud_storage.md), or [`from_azure_blob_storage`](from_azure_blob_storage.md), the hints also decide what gets fetched. The operator reads the file’s footer first and then only the column chunks of the selected columns, one row group at a time, stopping when the limit is met. On object stores, each fetch is a range request. For example,

```tql
from_s3 "s3://logs/2026/events.parquet" {
  read_parquet
}
select timestamp, message
head 100
```

downloads the footer and then the `timestamp` and `message` column chunks of one row group after another until it has 100 events, instead of the entire object. With typical row group sizes of tens of thousands of rows, that is a single row group.

The scan is a stream: the operator fetches the next row group while it decodes the current one and releases each row group once it is decoded. Memory use is therefore bounded by the size of two row groups, not by the size of the file, so a full read of a file larger than the available memory works.

Behind a source that cannot seek, such as [`from_tcp`](from_tcp.md), standard input, or a [`decompress_gzip`](decompress_gzip.md) in front of the reader, the operator buffers the whole byte stream before decoding, because Parquet keeps its metadata at the end of the file. Pipelines with checkpointing enabled also use this mode.

## Examples

Read a Parquet file:

```tql
from_file "/tmp/data.prq" {
  read_parquet
}
```

Read decimal values as floating-point numbers when precision loss is acceptable:

```tql
from_file "/tmp/data.parquet" {
  read_parquet decimal_format="float"
}
```

Read two fields of the first 100 events from a Parquet file on S3:

```tql
from_s3 "s3://logs/2026/events.parquet" {
  read_parquet
}
select timestamp, message
head 100
```

Read encrypted Parquet from S3 using the same `PARQUET_KEY` secret used when writing the file. This example assumes that the secret contains base64 text and decodes it explicitly:

```tql
from_s3 "s3://security-archive/events.parquet" {
  read_parquet encryption_key=decode_base64(secret("PARQUET_KEY"))
}
```

## See Also

* [`read_feather`](read_feather.md)
* [`write_parquet`](write_parquet.md)

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
