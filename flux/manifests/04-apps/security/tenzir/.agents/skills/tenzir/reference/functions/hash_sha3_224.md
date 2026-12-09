---
title: "hash_sha3_224"
canonical: https://tenzir.com/docs/reference/functions/hash_sha3_224
source: https://tenzir.com/docs/reference/functions/hash_sha3_224.md
section: "Docs"
---

# hash_sha3_224

> Computes a SHA3-224 hash digest.

Computes a SHA3-224 hash digest.

```tql
hash_sha3_224(x:any, [seed=string]) -> string
```

## Description

The `hash_sha3_224` function calculates a SHA3-224 hash digest for the given value `x`.

## Examples

### Compute a SHA3-224 digest of a string

```tql
from {x: hash_sha3_224("foo")}
```

```tql
{x: "f4f6779e153c391bbd29c95e72b0708e39d9166c7cea51d1f10ef58a"}
```

## See Also

* [`hash_crc32`](hash_crc32.md)
* [`hash_md5`](hash_md5.md)
* [`hash_sha1`](hash_sha1.md)
* [`hash_sha224`](hash_sha224.md)
* [`hash_sha256`](hash_sha256.md)
* [`hash_sha384`](hash_sha384.md)
* [`hash_sha512`](hash_sha512.md)
* [`hash_sha3_256`](hash_sha3_256.md)
* [`hash_sha3_384`](hash_sha3_384.md)
* [`hash_sha3_512`](hash_sha3_512.md)
* [`hash_xxh3`](hash_xxh3.md)
* [Manipulate strings](../../guides/shape/manipulate-strings.md)

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
