---
title: "hash_md5"
canonical: https://tenzir.com/docs/reference/functions/hash_md5
source: https://tenzir.com/docs/reference/functions/hash_md5.md
section: "Docs"
---

# hash_md5

> Computes an MD5 hash digest.

Computes an MD5 hash digest.

```tql
hash_md5(x:any, [seed=string])
```

## Description

The `hash` function calculates a hash digest of a given value `x`.

### `x: any`

The value to hash.

### `seed = string (optional)`

The seed for the hash.

## Examples

### Compute an MD5 digest of a string

```tql
from { x: hash_md5("foo") }
```

```tql
{ x: "acbd18db4cc2f85cedef654fccc4a4d8" }
```

## See Also

* [`hash_crc32`](hash_crc32.md)
* [`hash_sha1`](hash_sha1.md)
* [`hash_sha224`](hash_sha224.md)
* [`hash_sha256`](hash_sha256.md)
* [`hash_sha512`](hash_sha512.md)
* [`hash_sha384`](hash_sha384.md)
* [`hash_sha3_224`](hash_sha3_224.md)
* [`hash_sha3_256`](hash_sha3_256.md)
* [`hash_sha3_384`](hash_sha3_384.md)
* [`hash_sha3_512`](hash_sha3_512.md)
* [`hash_xxh3`](hash_xxh3.md)
* [Manipulate strings](../../guides/shape/manipulate-strings.md)

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
