---
title: "contains"
canonical: https://tenzir.com/docs/reference/functions/contains
source: https://tenzir.com/docs/reference/functions/contains.md
section: "Docs"
---

# contains

> Searches for a value within data structures recursively.

Searches for a value within data structures recursively.

Deprecated

This function is a deprecated alias for [`search`](search.md) and emits a warning. Replace `contains(input, target)` with `search(input, target)`, or `input.contains(target)` with `input.search(target)`. The `exact` and `ignore_case` options are unchanged.

```tql
from {user: {name: "Alice"}}
found = search(user, "alice", ignore_case=true)
```

Stability: Deprecated. Scheduled for removal. The page names a replacement if there is one.
