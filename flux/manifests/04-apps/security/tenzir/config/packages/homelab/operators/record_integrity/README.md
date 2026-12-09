# record_integrity

> **Navigation**: [← Operators](../README.md)

[`attest.tql`](./attest.tql) and [`verify.tql`](./verify.tql): the
generalized OCSF `record_integrity` operators both planes stamp, the
shared
engine behind the investigations plane's scope wrappers
([`../investigations/ocsf/`](../investigations/ocsf/README.md)) and the
detection plane's direct calls (the core, tetragon, and netflow
deployments' archive rules + verify pipelines, one chain per
deployment, the chart-rendered identity each). The mechanics live here once; the chain scope is the
caller's.

[`attest.tql`](./attest.tql): stamps `attestation_list[0]` with a
SHA-256 fingerprint over the canonical serialization (sorted-key strict
JSON with null fields, null list elements, and emptied records/lists
stripped — `print_json`'s `strip=true`, the round-trip-stable form;
`serialization: "tenzir-sorted-json-snn"`, proven
insertion-order-independent by the investigations determinism test),
covering the record exactly as stored upstream of the INSERT — minus
exactly what the write path drops, and minus `raw_data` by deliberate
exclusion (both stamp and recompute null it, the same treatment
`prev_tail` gets: the ocsf.events column expires it at 30 days while
the chain must verify for the row's full horizon, so a fingerprint
that hashed it in would flag every expired row a full-store walk
reads) — so the
verifier recomputes it from read-backs alone. The chain scope and
linkage mode are parameters: `chain_uid` (per case on the
investigations plane, per deployment (the chart-rendered identity),
on the detection plane), `authority_uid` (the attesting deployment),
`genesis` (the
per-record expression that separates a legitimate chain start from the
documented restart case), and `chain`:

- `caller` (the investigations shape): the caller supplies every
  record's tail in `prev_tail`, viable for paced pipelines (the HTTP
  ingest, one envelope in flight at a time), where the
  deployment-resident lookup-table context keeps the chain state.
  One attestation per record, prev_event inside its hash.
- `stream` (the detection shape): the operator chains the batch itself
  via its internal lag, in the caller's (time, metadata.uid) sort
  order. Two attestations per linked record: `[0]` the record
  fingerprint (no prev_event, a pure function of the record, so the
  lag can carry it to the next record; the OCSF hash rule puts
  prev_event inside a chained attestation's hash, which would make the
  single-attestation shape strictly sequential, and the engine has no
  cross-position state channel for that), `[1]` the chain link
  (`prev_event` referencing the predecessor's record fingerprint,
  carried un-hashed, fingerprint is recommended-not-required; its
  integrity is enforced by the verify adjacency check, and a deleted
  link masquerades as a chain restart, the documented limit). The
  caller's `prev_tail` is the batch seam only (the previous pass's
  last record); the hash input nulls it out on both sides, the
  verify recompute reproduces the same null, byte-for-byte.

The mode split is load-bearing, not stylistic: a 100k-record
live probe (v6.19.1 engine) showed the context-read chain
mis-linking every record of a fast batch (the reads run engine-batches
ahead of the writes), while the stream mode chains 99,999/99,999
intra-batch links correctly with the first record seam-linked through
the context.

[`verify.tql`](./verify.tql): the read-back walk. Recomputes every
stored record's fingerprint over the canonical serialization, walks
the chains per `attestation_list[0].chain_uid` in (time,
metadata.uid) order (the same key pair the stamp side sorts on, the
tie-break is why the archive leg mints metadata.uid), and emits a
Detection Finding (2004) per break: content tamper
(`fingerprint_mismatch`), deletion or splice (`chain_link_mismatch`,
`chain_head_missing` in the unwindowed investigations walk). The
finding's dressing (product, title, uid prefix, scope word) is the
caller's plane identity; the record is schema-native class 2004
(`finding_info` singular, required by the class; severity 4), so both
planes' scheduled verify pipelines dress it through `ocsf_derive` +
`ocsf_cast` and INSERT it into `ocsf.events` (Detection Finding
2004), riding the
Grafana tenzir-findings alert rails; `windowed=true` covers bounded
read-backs
(the rolling-window detection walks: the walk's first record may
reference a predecessor outside the window, its link checks are
skipped, its fingerprint recompute is not); `link` selects the chain
shape attest stamped (`caller`/`stream`).

## The ocsf round trip (2026-11-05 write-outage lap)

The detection walks read the ocsf class tables back through
[`ocsf/read.tql`](./ocsf/read.tql), the bounded sql-mode read (the
window and the attestation prefilter ride INSIDE the executed query;
the old table-mode + client-side `where time > now() - 90m` shape
never reached the server, and every walk retried as an unbounded
full-table scan that 30s-timeout'd the fleet's write plane), plus
the per-table catch-all rebuild (lab-verified byte-identical to table
mode) and the artifact strip
([`ocsf/strip.tql`](./ocsf/strip.tql)), which inverts the column
artifacts the reconstruction injects for fields the pre-INSERT record
lacked (severity_id's DEFAULT 0 on API Activity, the null nullable
columns, the emptied parents) so verify's recompute sees the shape
the stamp hashed. The strip's per-class matrix is evidence-anchored to
the landed pipelines and pairs with the store's hand-DDL: a new typed
column or a new pipeline re-audits its arm.

**The design fork, closed by the 2026-11-22 canonical-form lap**
(was: pinned by `tetragon-verify-roundtrip-fork`):
Tenzir's own serializer, not ClickHouse, omits null object fields and
null list elements recursively when writing JSON columns and the
catch-all (the vendored `integrations/clickhouse.md` page, dropped
upstream at the 568c838d refresh — delete-on-ship'd, git history is
the archive — read: "Tenzir omits null object fields and null list
elements recursively when serializing records"), irrecoverably, a
pre-INSERT record with
JSON-borne null fields (the tetragon maps' unmapped literals, the
netflow vendor map's fields, the trivy vulnerability lists,
findings/stamp's subject nulls where they do not lift to columns, and
— the one that made it universal — the k8s-audit map's nulls for
absent optional source fields: `unmapped.request_object` on every
Request-level event, 100% of the pipeline's traffic) leaves no trace in
the row, so no read-side inversion can reproduce its hash input. The
parity probe (2026-11-22, `.scratch/ledger-clearout/
tenzir-fingerprint-parity.md`) proved it universal: 0/134 normal
k8s-audit rows verified, 134/134 reproduced exactly under
map-null-restored reconstruction — the mismatch was never seam- or
window-specific. The fix is the round-trip-stable canonical form:
attest hashes `print_json(x.sort(), strip=true)` — the same shape the
serializer's row keeps — versioned as
`serialization: "tenzir-sorted-json-snn"`; verify recomputes over the
identical form. Rows stamped under the pre-cutover contract
(`"tenzir-sorted-json"`) can never verify from the row and are
skipped per-row, self-describing off the stored serialization string
(no time-window hack), passing through marked `_skipped_orphan` for
the walk pipelines' skipped-orphan metric (Mimir,
`tenzir_attest_skipped_orphans`) — the ~15.7M already-stamped rows
stay visible as an explicit exclusion instead of a
~11.5M findings/day flood, decaying to zero as the rolling windows
slide past the cutover. What the orphan cohort loses is the
content-tamper verdict only: the chain adjacency checks compare
stored fingerprints, scheme-independent, and still run
(`detection-verify-skip` pins the skip, the marked pass-through, and
the orphan-with-a-real-break finding).

Tests: the investigations baselines pin the caller shape byte-identical
(`investigations-ocsf-attest*`, `investigations-ocsf-verify-*`); the
detection baselines pin the stream shape, the per-deployment
cross-class chain, the (time, uid) tie-break, the window-edge
tolerance, the restart shape, and both break types
(`detection-attest`, `detection-verify-clean`,
`detection-verify-tamper`);
`detection-verify-roundtrip` pins the round-trip parity proof, stamp
the attest fixture, apply the store's write transforms (the JSON
null-drop, the severity_id DEFAULT-0 artifact injection), strip, and
verify to ZERO findings, the k8s-audit mass's exact chain — including
a Request-level fixture WITHOUT the optional source fields
(requestObject, userAgent, objectRef, user.uid all absent, the
real-traffic shape whose map-written nulls broke 100% of the
pipeline;
the original fixtures were fully-populated best cases and let the
null-drop slip);
`tetragon-verify-roundtrip-fork` pins the design fork's CLOSURE on
the same chain: the null-carrying records (the maps' unmapped nulls)
now ride the same round trip clean, null-free and null-carrying
alike;
`detection-verify-skip` pins the old-contract skip: a
pre-cutover-serialization row does not flag (whatever its stored
fingerprint), passes through marked `_skipped_orphan`, still serves
as the chain predecessor, and an orphan with a real chain break
still finds (computed_fingerprint honestly null);
`detection-verify-finding` pins the finding record's rails shape:
class 2004 schema-native (`finding_info` singular), passing
`ocsf_derive` + `ocsf_cast` clean, with severity 4 + class 2004 +
`finding_info.title` landing inside the Grafana tenzir-findings rule's
WHERE clauses (the scheduled verify pipelines write these findings
into `ocsf.events` (Detection Finding 2004) to ride the existing
alert rails); and
the 100k throughput harness measures the stamping cost
(`detection-throughput`). The tetragon and netflow baselines pin the
two remaining deployments the same way:
`tetragon-attest`/`-verify-clean`/`-verify-tamper` (the cross-class
1007→1001→4001 chain at flood scale, with `tetragon-throughput` timing
the 100k-record leg on the flood's own class) and
`netflow-attest`/`-verify-clean`/`-verify-tamper` (the single-class
chain with the same-timestamp v5 flow ties that make the (time, uid)
tie-break the NORM on that pipeline). The netflow tamper fixture is the
one that exposed the homogeneous-batch restart hole in the verify
operator (schema unification typing the out-of-bounds link access as
the empty string instead of null, a false `chain_link_mismatch` on
every post-restart record; the structural length guard fixed it, and
the tamper baseline now pins the restart silence). The narrative, the
honest limits, and the cost math live in the datalake README's
attestation section
([`../../../../../clickhouse/README.md`](../../../../../clickhouse/README.md)).
