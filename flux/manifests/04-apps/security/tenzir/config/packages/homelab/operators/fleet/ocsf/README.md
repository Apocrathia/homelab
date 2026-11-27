# fleet OCSF maps

> **Navigation**: [← fleet operators](../README.md)

- [`map.tql`](./map.tql): osquery result row -> OCSF Base Event. A
  row's meaning comes from its query and no scheduled query exists
  yet, so no class can be named.
- [`host_inventory.tql`](./host_inventory.tql): Fleet host row ->
  OCSF Inventory Info (5001, Collect). The fleet-assets-pull pipeline
  feeds it; the fleet-assets-loader reads the events back
  latest-per-uuid into the `fleet_assets` context.
