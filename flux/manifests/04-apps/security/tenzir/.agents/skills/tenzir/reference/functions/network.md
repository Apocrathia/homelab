---
title: "network"
canonical: https://tenzir.com/docs/reference/functions/network
source: https://tenzir.com/docs/reference/functions/network.md
section: "Docs"
---

# network

> Retrieves the network address of a subnet.

Retrieves the network address of a subnet.

```tql
network(x:subnet) -> ip
```

## Description

The `network` function returns the network address of a subnet.

## Examples

### Get the network address of a subnet

```tql
from {subnet: 192.168.0.0/16}
select ip = subnet.network()
```

```tql
{ip: 192.168.0.0}
```

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
