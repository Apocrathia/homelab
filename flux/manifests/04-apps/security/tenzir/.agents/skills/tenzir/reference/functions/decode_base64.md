---
title: "decode_base64"
canonical: https://tenzir.com/docs/reference/functions/decode_base64
source: https://tenzir.com/docs/reference/functions/decode_base64.md
section: "Docs"
---

# decode_base64

> Decodes bytes as Base64.

Decodes bytes as Base64.

```tql
decode_base64(bytes: blob|string) -> blob
```

## Description

Decodes bytes as Base64.

### `bytes: blob|string`

The value to decode as Base64.

## Examples

### Decode a Base64 encoded string

```tql
from {bytes: "VGVuemly"}
decoded = bytes.decode_base64()
```

```tql
{bytes: "VGVuemly", decoded: "Tenzir"}
```

## See Also

* [`encode_base64`](encode_base64.md)
* [Manipulate strings](../../guides/shape/manipulate-strings.md)

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
