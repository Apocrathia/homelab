# intel OCSF operators

> **Navigation**: [← homelab operators](../../README.md)

[`normalize.tql`](./normalize.tql): the raw_data wrapper for the
OpenCTI feed. The vendored `stix::ocsf::normalize` maps the TAXII
indicator to OSINT Inventory Info (5021) and consumes the source
object; this wrapper captures the pristine record first (it rides the
map's `unmapped` residue - the one place it survives) and lifts it
onto `raw_data` after, so the ocsf.events column can carry it on its
own 30-day TTL. The opencti-taxii-factory-poll pipeline calls this
instead of the vendored normalize directly.
