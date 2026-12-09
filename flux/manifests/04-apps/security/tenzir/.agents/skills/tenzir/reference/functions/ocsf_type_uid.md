---
title: "ocsf_type_uid"
canonical: https://tenzir.com/docs/reference/functions/ocsf_type_uid
source: https://tenzir.com/docs/reference/functions/ocsf_type_uid.md
section: "Docs"
---

# ocsf_type_uid

> Returns the typeuid for a given typename.

Returns the `type_uid` for a given `type_name`.

```tql
ocsf_type_uid(name:string) -> int
```

## Description

### `name: string`

The `type_name` for which `type_uid` should be returned.

## See Also

* [`ocsf_type_name`](ocsf_type_name.md)

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
