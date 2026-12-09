---
title: "decode_url"
canonical: https://tenzir.com/docs/reference/functions/decode_url
source: https://tenzir.com/docs/reference/functions/decode_url.md
section: "Docs"
---

# decode_url

> Decodes URL encoded strings.

Decodes URL encoded strings.

```tql
decode_url(string: blob|string) -> blob
```

## Description

Decodes URL encoded strings or blobs, converting percent-encoded sequences back to their original characters.

### `string: blob|string`

The URL encoded string to decode.

## Examples

### Decode a URL encoded string

```tql
from {input: "Hello%20World%20%26%20Special%2FChars%3F"}
decoded = input.decode_url()
```

```tql
{
  input: "Hello%20World%20%26%20Special%2FChars%3F",
  decoded: "Hello World & Special/Chars?",
}
```

## See Also

* [`encode_url`](encode_url.md)
* [Manipulate strings](../../guides/shape/manipulate-strings.md)

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
