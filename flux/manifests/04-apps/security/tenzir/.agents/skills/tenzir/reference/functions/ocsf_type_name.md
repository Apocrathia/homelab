---
title: "ocsf_type_name"
canonical: https://tenzir.com/docs/reference/functions/ocsf_type_name
source: https://tenzir.com/docs/reference/functions/ocsf_type_name.md
section: "Docs"
---

# ocsf_type_name

> Returns the typename for a given typeuid.

Returns the `type_name` for a given `type_uid`.

```tql
ocsf_type_name(id:int) -> string
```

## Description

### `id: int`

The `type_uid` for which `type_name` should be returned.

## See Also

* [`ocsf_type_uid`](ocsf_type_uid.md)

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
