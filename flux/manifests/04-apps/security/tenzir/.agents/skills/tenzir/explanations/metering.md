---
title: "Metering"
description: "Understand where Tenzir measures ingress, egress, and transport bytes across your pipelines and ingest endpoints, what counts toward billing, and how usage converts into credits under Community and Enterprise."
canonical: https://tenzir.com/docs/explanations/metering
source: https://tenzir.com/docs/explanations/metering.md
section: "Docs"
---

# Metering

> Understand where Tenzir measures ingress, egress, and transport bytes across your pipelines and ingest endpoints, what counts toward billing, and how usage converts into credits under Community and Enterprise.

Every [deployment](deployment.md) reports how much external data its pipelines take in (**ingress**, in bytes and events) and deliver (**egress**, in bytes and events), attributing each measurement to the operator that recorded it. Tenzir bills only one traffic figure: **ingress bytes**, the external payload bytes entering your pipelines plus HTTP request bodies accepted by platform ingest endpoints. Together with Tenzir-hosted deployment runtime, billed ingress converts into [credits](metering.md#credits-and-rates). Every other measurement is reported for visibility and never billed.

## Where Tenzir measures data

All byte measurements use decimal units (`1 GB = 1,000,000,000 bytes`) and exclude protocol framing such as TCP and TLS records, HTTP status lines and headers, and chunked transfer framing.

Start with a pipeline without compression operators: [`from_kafka`](../reference/operators/from_kafka.md) reads events from Kafka, [`where`](../reference/operators/where.md) filters them, and [`to_clickhouse`](../reference/operators/to_clickhouse.md) writes the matching events to ClickHouse, alongside a platform ingest endpoint whose buffered events a pipeline pulls with [`ingest`](../reference/operators/ingest.md):

The diagram shows where Tenzir measures data across a deployment (data plane) and the platform (control plane) for a pipeline without compression operators:

* **External pipeline (`from_kafka "logs" | where severity >= 4 | to_clickhouse table="alerts"`):** bytes enter from the wire (not measured) into `from_kafka`, flow through `where`, leave through `to_clickhouse`, and go onto the wire (not measured).

  * **(1) Leaving `from_kafka` (ingress):** ingress bytes (billed) and ingress events (reported).
  * **(2) Entering `to_clickhouse` (egress):** egress bytes and egress events. Reported, not billed.

* **Ingest endpoint (`HTTPS` -> `Ingest endpoint "app-events"` -> `ingest "app-events"`):** senders post events over HTTPS to the platform’s ingest endpoint, which buffers them for pipelines pulling with `ingest`.

  * **(1) Entering the ingest endpoint (ingress, HTTP body on `202`):** billed once upon `202 Accepted` on the received HTTP request body at the Tenzir-hosted ingress rate into an organization-wide `Ingest endpoints` bucket.
  * **(3) Leaving `ingest` (internal, not billed):** internal bytes and internal events emitted inside the deployment, reported for pipeline visibility and never billed.

* **Deployment (data plane):** reports per-operator measurements to the platform once per second, separating external traffic from internal traffic.

* **Platform (control plane):** bills ingress directly at the ingest endpoint, combines deployment and endpoint metrics, and displays them across pipeline views and in **Settings → Usage**.

Each numbered point in the diagram corresponds to one measurement:

| Measurement                    | Billed  | What it counts                                                                                                                                                                                                                                                                                                                                                    |
| ------------------------------ | ------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Ingress** (point 1)          | **Yes** | External payload bytes entering a pipeline source or a platform ingest endpoint (upon `202 Accepted`). Pipeline sources also report **ingress events** (not billed).                                                                                                                                                                                              |
| **Egress** (point 2)           | No      | Payload bytes (**egress bytes**) and events (**egress events**) delivered by a pipeline sink to an external destination.                                                                                                                                                                                                                                          |
| **Internal traffic** (point 3) | No      | Bytes and **internal events** staying inside a deployment ([`publish`](../reference/operators/publish.md), [`subscribe`](../reference/operators/subscribe.md), [`ingest`](../reference/operators/ingest.md), [`discard`](../reference/operators/discard.md), literal `from`). |

Here is how those figures appear across the platform:

* **Pipelines, Overview, and Pipeline pages:** The **In** and **Out** figures show external **ingress** and **egress** in both `EPS` (**ingress events** and **egress events**) and `B/s` (**ingress bytes** and **egress bytes**). On the Pipelines list, the **Activity** sparkline counts all events moved by every source and sink, internal connectors included, so internal-only pipelines still show activity when **In** and **Out** are zero.
* **Settings → Usage:** Shows billed **ingress bytes** per deployment and connector alongside one organization-wide **Ingest endpoints** row under Tenzir-hosted ingress. The CLI, the REST API, and MCP return the same measurements.

### Example without compression operators

Consider the direct pipeline from the diagram:

```tql
from_kafka "logs"
this = message.parse_json()
where severity >= 4
to_clickhouse table="alerts"
```

Suppose [`from_kafka`](../reference/operators/from_kafka.md) consumes **250,000** messages totaling **100 MB** of message payloads (after `librdkafka` transparently undoes any Kafka batch compression), and `where severity >= 4` keeps **12,500** events:

* **Ingress is 100 MB and 250,000 events (point (1)):** [`from_kafka`](../reference/operators/from_kafka.md) reports the payload as **ingress bytes** (billed) and **ingress events** (shown under **In** as `EPS`). Calling [`parse_json`](../reference/functions/parse_json.md) transforms events already inside the pipeline and adds no extra ingress.
* **Egress is 12,500 events and \~5 MB estimated (point (2)):** [`to_clickhouse`](../reference/operators/to_clickhouse.md) counts each batch once ClickHouse confirms the insert. Because the ClickHouse client library does not expose serialized wire sizes, egress bytes are an [estimate of the event values](metering.md#known-limitations) and are never billed.

## Compression and transport bytes

When a pipeline reads or writes compressed files or streams through a subpipeline, points **(1)** and **(2)** each split into two measurements: the compressed **transport bytes** moved by the source or sink, and the uncompressed **ingress bytes** or **egress bytes** at the [parser](glossary.md#parser) (`read_*`) or [printer](glossary.md#printer) (`write_*`).

The diagram zooms into a pipeline using [`from_s3`](../reference/operators/from_s3.md) with `{ decompress_gzip | read_json }` and [`to_s3`](../reference/operators/to_s3.md) with `{ write_json | compress_gzip }`:

The diagram shows how compression splits points **(1)** and **(2)** inside a pipeline:

* **Ingress (`from_s3 "s3://acme-logs/firewall/" { decompress_gzip | read_json }`):** bytes enter from the wire (not measured) into `from_s3`, move through `decompress_gzip | read_json`, and emerge as **ingress events**.

  * **(1a) Leaving `from_s3` (transport bytes, before decompression):** the compressed object downloaded from S3. Reported for comparison, not billed.
  * **(1b) Entering `read_json` (ingress bytes, billed, decompressed):** the decompressed payload entering the parser. Billed.

* **Egress (`to_s3 "s3://acme-archive/" { write_json | compress_gzip }`):** **egress events** enter `write_json`, pass through `compress_gzip` into `to_s3`, and leave onto the wire (not measured).

  * **(2a) Leaving `write_json` (egress bytes, uncompressed):** the uncompressed payload produced by the printer. Reported for comparison, not billed.
  * **(2b) Entering `to_s3` (transport bytes, after compression):** the compressed object written to S3. Reported for comparison, not billed.

| Measurement                          | Billed  | What it counts                                                                                                                              |
| ------------------------------------ | ------- | ------------------------------------------------------------------------------------------------------------------------------------------- |
| **Transport bytes (in)** (point 1a)  | No      | Bytes a source reads from outside before decompression, such as a compressed S3 object                                                      |
| **Ingress bytes** (point 1b)         | **Yes** | Decompressed payload entering a parser such as [`read_json`](../reference/operators/read_json.md)                      |
| **Egress bytes** (point 2a)          | No      | Uncompressed payload leaving a printer such as [`write_json`](../reference/operators/write_json.md) before compression |
| **Transport bytes (out)** (point 2b) | No      | Bytes a sink writes to its destination after compression, such as a compressed S3 object                                                    |

Which measurements an operator reports depends on its role in the pipeline:

* **Transports** move bytes across the external boundary and delegate parsing or printing to a subpipeline, such as [`from_s3`](../reference/operators/from_s3.md) with `{ decompress_gzip | read_json }` or [`to_s3`](../reference/operators/to_s3.md) with `{ write_json | compress_gzip }`. They report **transport bytes** only (points **(1a)** and **(2b)**).
* **Parsers and printers** convert between bytes and events, such as [`read_json`](../reference/operators/read_json.md) and [`write_json`](../reference/operators/write_json.md). A parser reports **ingress bytes** (point **(1b)**) and **ingress events**; a printer reports **egress events** and **egress bytes** (point **(2a)**).
* **Direct sources and sinks** handle transport and event conversion in a single operator, such as [`from_kafka`](../reference/operators/from_kafka.md), [`to_clickhouse`](../reference/operators/to_clickhouse.md), or [`to_splunk`](../reference/operators/to_splunk.md). They report ingress or egress directly, and their transport bytes equal those payload bytes unless the operator applies or removes compression itself. For example, [`to_splunk`](../reference/operators/to_splunk.md) reports the uncompressed payload as egress bytes and the compressed HTTP request body as transport bytes.

Every operator reports under its own name, so `from_s3` shows the compressed bytes it downloaded and `read_json` shows the decompressed bytes it parsed. In **Settings → Usage**, pipeline views, the CLI, the REST API, and MCP, transport bytes appear alongside ingress and egress bytes so you can inspect compression ratios without affecting billing.

### Example with compressed files

Suppose an S3 object `events.ndjson.gz` occupies **12 MB** in compressed form and expands to **100 MB** of uncompressed NDJSON text containing **250,000** events:

```tql
from_s3 "s3://logs-bucket/2026/11/24/events.ndjson.gz"
where severity >= 4
to_s3 "s3://alerts-bucket/alerts.ndjson.gz" {
  write_ndjson
  compress_gzip
}
```

The pipeline reports these measurements:

* **Transport bytes (in) are 12 MB (point (1a)):** [`from_s3`](../reference/operators/from_s3.md) downloads the compressed object. Reported for comparison, not billed.
* **Ingress bytes are 100 MB, with 250,000 ingress events (point (1b)):** [`read_ndjson`](../reference/operators/read_ndjson.md), which [`from_s3`](../reference/operators/from_s3.md) infers from the file extension, parses the decompressed text. The 100 MB figure is billed and stays 100 MB however many events the filter drops afterwards.
* **Egress bytes are 5 MB, with 12,500 egress events (point (2a)):** Suppose `where severity >= 4` keeps 5% of the events. Those egress events enter [`write_ndjson`](../reference/operators/write_ndjson.md), which prints 5 MB of uncompressed NDJSON.
* **Transport bytes (out) are 0.7 MB (point (2b)):** [`compress_gzip`](../reference/operators/compress_gzip.md) shrinks the output, and [`to_s3`](../reference/operators/to_s3.md) writes 0.7 MB to the bucket.

## Ingress

Ingress measures external payload data entering Tenzir on an uncompressed basis so volumes are comparable across formats and transports: either the ingress bytes entering the parsers and direct sources in your pipelines (points **(1)** and **(1b)**), or the HTTP request body posted to a platform ingest endpoint (also point **(1)**). The sum of both is what Tenzir bills. Inbound transport bytes (point **(1a)**) and ingress events appear alongside ingress bytes for comparison and never count toward billing.

### Bytes count after decompression

Because ingress is measured at the parser, compression on the way in never changes what you pay:

* **Protocol framing not measured:** Network and protocol overhead such as TCP and TLS records, HTTP status lines and headers, and chunked transfer framing is never measured by pipeline meters.

* **Compressed input reported as transport bytes (1a):** The bytes a transport hands to its subpipeline, compressed or not, count as its inbound transport bytes. For [`from_http`](../reference/operators/from_http.md), [`accept_http`](../reference/operators/accept_http.md), and [`accept_splunk`](../reference/operators/accept_splunk.md), these are the HTTP bodies as received before `Content-Encoding` is undone.

* **Decompressed payload entering the parser (1b):** Billed ingress counts the bytes that reach the parser after any decompression:

  * **Compressed files and objects:** Files and objects read by [`from_file`](../reference/operators/from_file.md), [`from_s3`](../reference/operators/from_s3.md), [`from_google_cloud_storage`](../reference/operators/from_google_cloud_storage.md), and [`from_azure_blob_storage`](../reference/operators/from_azure_blob_storage.md) count their decompressed size, whether Tenzir infers decompression from the file extension or you invoke a decompressor such as [`decompress_gzip`](../reference/operators/decompress_gzip.md) or [`decompress_zstd`](../reference/operators/decompress_zstd.md) explicitly.
  * **Protocol and content encoding:** Compression negotiated by the protocol, such as HTTP `Content-Encoding` and Kafka message batch compression, is undone before the parser counts the bytes.

### Every parser counts what it parses

Each parser reports the bytes it parses, so a pipeline that parses, prints, and parses again reports, and is billed for, every parse:

```tql
from_file "events.json" {
  read_json
  write_csv
  read_csv
}
```

Here [`read_json`](../reference/operators/read_json.md) and [`read_csv`](../reference/operators/read_csv.md) both report ingress, and

[`write_csv`](../reference/operators/write_csv.md) reports egress in between. To transform events, parse once and apply operators to the resulting events instead so ingress reflects only the bytes the source read.

### Columnar formats count the bytes they read

Columnar and container formats such as Parquet, Feather, and Avro compress data inside the file rather than wrapping it in an outer codec. Their parsers count the file or stream bytes they read, without expanding that internal compression:

* **Parquet ([`read_parquet`](../reference/operators/read_parquet.md)):** When a seekable file or object-store source ([`from_file`](../reference/operators/from_file.md), [`from_s3`](../reference/operators/from_s3.md), [`from_google_cloud_storage`](../reference/operators/from_google_cloud_storage.md), or [`from_azure_blob_storage`](../reference/operators/from_azure_blob_storage.md)) reads a file with range requests, only the bytes actually read count, so selecting a few columns or row groups reads, and bills, less. On streaming sources such as [`from_http`](../reference/operators/from_http.md), or behind an explicit `decompress_*` operator, the whole file reaches the parser and counts.
* **Feather and Arrow IPC ([`read_feather`](../reference/operators/read_feather.md)) and Avro ([`read_avro`](../reference/operators/read_avro.md)):** The whole file or stream counts as it reaches the parser, compressed blocks included.

### Ingest endpoints

Data sent to a Tenzir-hosted [ingest endpoint](platform.md#ingest-endpoints) counts as **ingress once at the endpoint**, not when pipelines read it, shown as point **(1)** in the first diagram:

* **Billed upon `202 Accepted` (1):** The endpoint bills the received HTTP request body bytes after Kafka delivery to the endpoint-owning organization at the Tenzir-hosted ingress rate (`0.28` credits/GB). The endpoint does not decompress `Content-Encoding` headers and meters the request body as received. Billing applies whether zero, one, or multiple pipelines read the buffered events, and even when every reading deployment is self-hosted. Ingest endpoint traffic never counts toward Community’s `100 GB` per UTC day self-hosted ingress allowance; on Community it draws credits from the first byte.

* **What is not measured at the endpoint:** HTTP headers, query strings, JSON escaping, internal Kafka envelope bytes, and rejected requests (`401`, `403`, `413`, or `415`) are not measured. Our guide on [receiving events with ingest endpoints](../guides/collect/receive-events-with-ingest-endpoints.md) covers payload size limits and request validation.

* **Reads with [`ingest`](../reference/operators/ingest.md) are internal (3):** When deployments pull buffered events from an endpoint with the [`ingest`](../reference/operators/ingest.md) operator, the pipeline reports them as internal traffic, like topics with [`publish`](../reference/operators/publish.md) and [`subscribe`](../reference/operators/subscribe.md), so endpoint data is never billed twice, however many pipelines read it. The [`ingest`](../reference/operators/ingest.md) operator still appears in the pipeline’s metrics as an internal connector.

* **Usage reporting and deletion:** Ingest endpoint traffic appears in **Settings → Usage**, the REST API, MCP, and the CLI as one organization-wide **Ingest endpoints** row under Tenzir-hosted ingress (using an organization-wide nil-UUID bucket rather than a workspace or deployment). Deleting an ingest endpoint removes it from live endpoint metrics without erasing organization usage or billing history.

* **Gating, suspension, and creation limits:**

  * On **Community**, new HTTP requests are refused immediately with `403` once the organization reaches zero credits or exceeds the hosted internet egress guardrail, and remain refused until you upgrade or receive new credits and explicitly resume the endpoint.
  * On **Enterprise**, endpoints accept requests normally on pay-as-you-go when no monthly budget is set. When a monthly budget is reached, endpoints continue accepting requests into Kafka during the 24-hour budget grace period (remaining billable), then refuse new requests with `403` once suspended until you raise or remove the budget or add credits and explicitly resume them. Events already buffered in Kafka remain readable within the endpoint’s 24-hour / 10 GB topic retention window.
  * Creating a new ingest endpoint is refused with `409` while the organization’s usage limit suspends Tenzir-hosted resources, and with `402` when a Community organization already has its one allowed ingest endpoint.

### When ingress counts

Bytes count as soon as a parser or direct source reads them, regardless of what downstream operators do with the resulting events:

* **Filtering and drops:** Events that later operators remove with [`where`](../reference/operators/where.md), [`drop`](../reference/operators/drop.md), [`sample`](../reference/operators/sample.md), or [`discard`](../reference/operators/discard.md), or that a destination rejects, still count toward ingress because the source or parser already read them.
* **Re-ingestion:** Reading the same file, object, topic range, or query window more than once counts each read.
* **Deployed and ad-hoc pipelines:** Both deployed pipelines and [ad-hoc pipelines](pipeline.md#ad-hoc-on-a-deployment) running on a deployment (started from the Explorer, `tenzir run -r`, MCP, or the API) count external ingress.
* **Remote pushdown:** When a remote source pushes filters, projections, or summaries into the target system through [transpilation](transpilation.md), only the data returned to Tenzir enters the pipeline.

## Connector examples

Different protocols carry payloads in different ways. The following examples show what common connectors report:

* **Kafka ([`from_kafka`](../reference/operators/from_kafka.md) and [`to_kafka`](../reference/operators/to_kafka.md)):** Both parse or print messages themselves and report the message payload as both ingress and inbound transport bytes, or both egress and outbound transport bytes. On the way in, that is the payload after the Kafka client (`librdkafka`) undoes broker or batch compression, such as gzip, Snappy, LZ4, or Zstandard. On the way out, a message counts once brokers acknowledge it.
* **Ingest endpoints:** The endpoint bills received HTTP request body bytes once upon `202 Accepted` (point **(1)**) at the Tenzir-hosted ingress rate (`0.28` credits/GB). Reading the endpoint with [`ingest`](../reference/operators/ingest.md) (point **(3)**) is internal traffic.
* **HTTP sources and listeners ([`from_http`](../reference/operators/from_http.md), [`accept_http`](../reference/operators/accept_http.md), and [`accept_splunk`](../reference/operators/accept_splunk.md)):** Inbound transport bytes are the response or request bodies as they arrived, before HTTP `Content-Encoding` is undone, excluding status lines, headers, and chunked transfer framing. Ingress bytes are what reaches the parser after decompression, including any explicit `decompress_*` operator, such as in `from_http "https://example.com/logs.ndjson.zst" { decompress_zstd | read_ndjson }`.
* **Windows Event Forwarding ([`accept_wef`](../reference/operators/accept_wef.md)):** Parses events itself and counts every HTTP request body as it crossed the network, before Kerberos decryption and SLDC decompression, as both ingress and inbound transport bytes. This includes WS-Management SOAP envelopes and control exchanges such as heartbeats.
* **Network packet capture ([`from_nic`](../reference/operators/from_nic.md)):** Hands captured packets to [`read_pcap`](../reference/operators/read_pcap.md) in PCAP format. Both inbound transport bytes and ingress bytes cover the captured packet bytes (`caplen`, up to `snaplen`) plus the PCAP file and per-packet headers that Tenzir writes around them. Packets dropped by a kernel BPF `filter` never enter Tenzir and do not count.
* **Syslog over TCP and RELP ([`accept_tcp`](../reference/operators/accept_tcp.md) with [`read_syslog`](../reference/operators/read_syslog.md), and [`accept_relp`](../reference/operators/accept_relp.md)):** Over TCP, [`accept_tcp`](../reference/operators/accept_tcp.md) reports the inbound transport bytes of each connection labelled by the peer’s IP address, and [`read_syslog`](../reference/operators/read_syslog.md) reports the ingress bytes after any `decompress_*` operator in the subpipeline, excluding TCP and TLS framing. Over RELP, [`accept_relp`](../reference/operators/accept_relp.md) parses messages itself and counts the bytes it reads from each connection as both ingress and inbound transport bytes.
* **Databases and query APIs:** [`from_mysql`](../reference/operators/from_mysql.md), [`from_microsoft_sql`](../reference/operators/from_microsoft_sql.md), and [`from_splunk`](../reference/operators/from_splunk.md) count the size of the results they receive. Where a client library does not tell how many bytes it moved, as for [`from_clickhouse`](../reference/operators/from_clickhouse.md), [`from_hydrolix`](../reference/operators/from_hydrolix.md), and [`from_duckdb`](../reference/operators/from_duckdb.md), the bytes are an [estimate of the events](metering.md#known-limitations).

## Egress

Egress shows how much data each pipeline delivers to external destinations, measured on the same uncompressed basis as ingress so you can compare input and output volume directly. It is an operational pipeline metric and never billed.

Printers and direct sinks report the events they receive as egress events and the bytes they produce **before any compression** as egress bytes (points **(2)** and **(2a)**). Transports report what they write to the destination, after any compression, as outbound transport bytes (point **(2b)**). Protocol framing on the wire is not measured:

* **Before and after compression:** Sinks with built-in compression, such as [`to_splunk`](../reference/operators/to_splunk.md), [`to_opensearch`](../reference/operators/to_opensearch.md), and [`to_hydrolix`](../reference/operators/to_hydrolix.md), report the payload before compressing it as egress bytes and the compressed request body as outbound transport bytes. Byte sinks with an explicit `compress_*` operator in their subpipeline, such as `to_s3 ... {write_json | compress_gzip} `, report the bytes leaving the printer as egress bytes and the compressed bytes they write as outbound transport bytes.
* **Once per successful delivery:** Direct sinks that wait for an acknowledgment count a delivery once it succeeds, so retries do not inflate egress, and failed requests do not count. For example, [`to_kafka`](../reference/operators/to_kafka.md) counts a message once brokers acknowledge it, and [`to_splunk`](../reference/operators/to_splunk.md) counts a request once Splunk accepts it.
* **Ad-hoc results:** The events an [ad-hoc pipeline](pipeline.md#ad-hoc-on-a-deployment) returns to its caller, such as the Explorer or `tenzir run -r`, leave the deployment and count as egress, with the bytes of the frames that carry them.
* **Estimated bytes:** Where a client library does not tell how many bytes it sent, as for [`to_clickhouse`](../reference/operators/to_clickhouse.md), [`to_snowflake`](../reference/operators/to_snowflake.md), and [`to_duckdb`](../reference/operators/to_duckdb.md), the bytes are an [estimate of the events](metering.md#known-limitations).

### Egress billing and Fair Use

Egress carries no separate per-GB Tenzir charge, with the following networking and Fair Use rules:

* **Self-hosted egress:** Free and never billed on any edition, and never counts toward Community’s daily self-hosted ingress allowance.
* **Tenzir-hosted egress:** Carries no separate Tenzir charge under our [Fair Use Policy](https://tenzir.com/legal/terms-and-conditions.md). Traffic from Tenzir-hosted deployments to Google Cloud APIs in the same region bypasses Cloud NAT and is excluded from hosted internet egress accounting. Any third-party cloud provider or destination ingress, storage, or transfer fees remain separate.
* **Outbound IPs:** Base Tenzir-hosted deployments use dynamic outbound IP addresses; dedicated static egress IPs are a planned paid add-on.

## Credits and rates

Billed usage is priced in **credits**, listed at `€1` or `$1` per credit (billed in EUR for organizations in EU member states and USD elsewhere, net of applicable taxes). Credits pay for two things: billed ingress per decimal gigabyte (`1 GB = 1,000,000,000 bytes`) and Tenzir-hosted deployment runtime. Usage settles in a daily UTC usage ledger that closes 24 hours after the end of each UTC calendar day.

### Ingress rates

Ingress rates depend on whether data enters through a self-hosted deployment or through Tenzir-hosted infrastructure:

| Ingress source                                 | Rate                |
| ---------------------------------------------- | ------------------- |
| Self-hosted deployments                        | `0.22` credits / GB |
| Tenzir-hosted deployments and ingest endpoints | `0.28` credits / GB |

Tenzir-hosted ingest endpoints always bill at the Tenzir-hosted ingress rate (`0.28` credits/GB) to the endpoint-owning organization, even if every reading pipeline runs on a self-hosted deployment or no pipeline reads the data.

### Hosted deployment runtime

Tenzir-hosted deployments accrue compute credits per second while running, including idle periods with no active pipelines. Suspended or stopped deployments accrue zero runtime credits, and self-hosted deployments incur no runtime charge from Tenzir.

| Deployment type | vCPUs | Memory | Rate (credits / hour) | Availability          |
| --------------- | ----- | ------ | --------------------- | --------------------- |
| Tiny            | 1     | 2 GiB  | `0.12`                | Community, Enterprise |
| Small           | 2     | 8 GiB  | `0.30`                | Community, Enterprise |
| Medium          | 4     | 16 GiB | `0.60`                | Community, Enterprise |
| Large           | 8     | 32 GiB | `1.20`                | Enterprise only       |
| X-Large         | 16    | 64 GiB | `2.40`                | Enterprise only       |

### Enterprise billing, minimum spend, and credit packs

Enterprise organizations have no workspace, deployment, ingest endpoint, or volume limits and access all Tenzir-hosted deployment sizes (Tiny through X-Large). Billing and spending controls follow these rules:

* **Monthly minimum spend:** Enterprise carries a `€99` / `$99` monthly minimum spend (net of taxes), billed monthly in arrears, prorated in the first billing month, with no rollover. Qualifying usage in the UTC calendar month applies toward the minimum: pay-as-you-go (PAYG) usage at list price, consumed purchased or contracted credits valued at the actual price paid, and consumed free credits valued at list price. If qualifying monthly usage is below `€99` / `$99`, only the shortfall is billed; once it reaches `€99` / `$99` or more (at least `99` credits at list price, or the equivalent paid value in discounted prepaid or contracted credits), no shortfall applies, so active prepaid or contracted organizations meeting the monthly spend incur no extra monthly charge. Free credits never pay or waive applicable taxes.

* **Credit consumption order:** Tenzir deducts eligible unexpired credits earliest-expiration-first, then bills remaining usage as PAYG at list price (`€1` / `$1` per credit). Prepaid credits purchased during an open billing month can cover unfinalized PAYG usage in that month before invoice finalization, without reopening finalized invoices.

* **Self-serve 12-month credit packs:** Organizations on Enterprise Self-Serve can pre-purchase 12-month credit packs in whole credits (`100`-credit minimum; presets of `5,000`, `25,000`, `50,000`, and `150,000` credits, or any custom quantity). Every credit in a single purchase receives that tier’s whole-order volume discount. Separate purchases do not combine, monthly minimum-spend shortfalls do not count toward volume tiers, credits expire after 12 months with no rollover, and Tenzir never triggers automatic top-ups:

  | Single-order quantity          | Whole-order discount | Price per credit  |
  | ------------------------------ | -------------------- | ----------------- |
  | `100` to `24,999` credits      | `0%` (list price)    | `€1.00` / `$1.00` |
  | `25,000` to `49,999` credits   | `5%`                 | `€0.95` / `$0.95` |
  | `50,000` to `149,999` credits  | `8%`                 | `€0.92` / `$0.92` |
  | `150,000` to `499,999` credits | `12%`                | `€0.88` / `$0.88` |
  | `500,000+` credits             | `15%`                | `€0.85` / `$0.85` |

* **Enterprise Contracts:** Committed annual and multi-year Enterprise Contracts (including for workloads from `€1,500` / `$1,500` per month, or when you need PO/invoice billing, custom MSA/DPA, or a contractual SLA) are available through [authorized Tenzir Partners](https://tenzir.com/company/partners.md) or [Tenzir Sales](https://tenzir.com/contact.md).

* **Optional PAYG budgets:** You can configure an optional monthly spending budget in your organization’s currency. A budget tracks PAYG usage only (excluding any monthly minimum-spend shortfall, taxes, and prepaid credit purchases) and is not a hard invoice cap: usage arriving before enforcement completes or during a grace period remains billable. A warning fires at 90%. At 100%, Tenzir-hosted deployments and ingest endpoints enter a 24-hour grace period (continuing to run and accept billable traffic) before sticky suspension (`403` on ingest endpoints), while self-hosted deployments enter a 7-day grace period before configuration updates lock. Suspended resources stay suspended until you raise or remove the budget or add credits and trigger an explicit resume. When no budget is set, deployments and ingest endpoints keep operating normally on PAYG.

### Community limits and allowances

Community is free with no credit card and enforces the following resource limits, allowances, and downgrade rules:

* **Self-hosted ingress allowance:** `100 GB` per UTC calendar day (decimal units). This is an allowance, not a hard cap: self-hosted ingress beyond `100 GB` in a UTC day draws available credits at `0.22` credits/GB. Once over `100 GB` in a UTC day with no remaining credits, self-hosted deployments stop ingesting and automatically resume at `00:00 UTC` the next day without charging you. Self-hosted egress is free and never billed.
* **Resource scope:** One free Community organization per verified owner, one workspace, one deployment in total (self-hosted or Tenzir-hosted up to **Medium**; Large and X-Large require Enterprise), and one ingest endpoint (creating a second fails with `402`). The [`shell`](../reference/operators/shell.md) and [`python`](../reference/operators/python.md) operators are disabled on Community Tenzir-hosted deployments and remain unaffected on self-hosted deployments. Community may not be used to provide commercial managed services (MSP/MSSP) or multi-tenant hosting or resale for third parties.
* **Starting credits and hosted egress guardrail:** Each verified owner receives a one-time grant of `50` free starting credits valid for `30` days from activation, usable for Tenzir-hosted runtime, Tenzir-hosted ingress (including ingest endpoints from the first byte), and over-allowance self-hosted ingress. Community Tenzir-hosted deployments carry an internet egress guardrail of `4 GB` per granted credit (`200 GB` for the 50-credit starting grant), evaluated every minute via Cloud NAT with no daily sub-limit; traffic to Google Cloud services in the same region does not count.
* **Suspension:** When a Community organization reaches zero credits or exceeds the hosted internet egress guardrail, its Tenzir-hosted deployment suspends immediately (0-hour grace) and its ingest endpoint refuses new HTTP requests immediately with `403`. Both stay suspended until you upgrade to Enterprise or receive new credits and explicitly resume them.
* **Downgrading from Enterprise to Community:** Moving an Enterprise organization to Community takes effect at the end of the current UTC calendar month, regardless of resource counts. Resources that exceed Community limits (at most one workspace, at most one deployment in total, at most one ingest endpoint, and no Large or X-Large Tenzir-hosted deployment) are then restricted until the organization is back within those limits or upgrades back to Enterprise; you can still export and delete them. Downgrading does not pause credit expiration.

Our [pricing page](https://tenzir.com/pricing.md) lists the full plan comparison and includes a cost calculator for your workload.

## Internal traffic does not count

Data that stays within a deployment is **internal**: pipelines report it so you can inspect internal flows, but it never counts as ingress or egress and costs nothing. The following connectors are internal:

* **Topics ([`publish`](../reference/operators/publish.md) and [`subscribe`](../reference/operators/subscribe.md)):** Moving events between pipelines through topics is internal, and each flow carries its topic as a label. Data counts once when a parser or direct source reads it from an external source, regardless of how many pipelines subscribe to the topic.
* **Ingest endpoint reads ([`ingest`](../reference/operators/ingest.md), point (3)):** Events posted to a platform ingest endpoint already count as ingress once upon `202 Accepted` (point **(1)**), so pulling them into pipelines is internal, regardless of how many pipelines read the endpoint.
* **Discarded events ([`discard`](../reference/operators/discard.md)):** What a pipeline discards goes nowhere, so it does not leave the deployment.
* **Literal events (`from { ... }`):** Events written into the pipeline itself, such as sample data in the editor, come from nowhere outside.

Parsers and printers inside a subpipeline of an internal connector count as internal too. Pipelines report internal connectors separately from external ones, so you still see what they move in the pipeline’s metrics.

Some data is not measured by pipeline meters at all:

* **Rejected ingest endpoint requests:** Requests that fail with `401`, `403`, `413`, or `415` are not measured.
* **Storage operators:** The `import` and `export` operators move events into and out of the deployment’s own storage and are not measured.
* **Local runs on your machine:** Pipelines run locally with `tenzir run` do not run on a deployment and report no telemetry to the platform.

By contrast, an ad-hoc pipeline running on a deployment that reads from an external source (such as [`from_s3`](../reference/operators/from_s3.md) or [`from_http`](../reference/operators/from_http.md) in the Explorer) reads external data and counts as ingress, and the results it returns count as egress.

## Known limitations

Tenzir reports what each operator can measure directly and estimates only where a client library hides the size. If the metering pipeline fails to capture usage, Tenzir waives the uncaptured period rather than estimating upward. The following limitations apply today:

* **Estimated bytes:** Where a client library does not tell how many bytes it moved, the bytes are an estimate of the events: the sum of the sizes of their values, without field names. Strings and blobs count their length, and numbers, timestamps, and durations count 8 bytes each. The same events always yield the same estimate, regardless of how Tenzir stores them.

* **Labels per connector:** Tenzir labels flows of [`publish`](../reference/operators/publish.md) and [`subscribe`](../reference/operators/subscribe.md) by topic and connections of [`accept_tcp`](../reference/operators/accept_tcp.md) by peer IP address. A pipeline run tracks at most 64 label sets per connector at a time, and what further ones move counts under the connector without labels.

* **Protocol framing inside parsed formats:** When a sender frames Syslog over TCP using RFC 6587 octet counting (`<length> <message>`), the length prefix is part of the byte stream fed to [`read_syslog`](../reference/operators/read_syslog.md) and counts with the message. Kafka messages with a Confluent Schema Registry header include the 5-to-17-byte schema-ID prefix in the counted message payload.

* **Transport bytes of streaming and fan-out sinks:** Some sinks report outbound transport bytes as they write rather than after final confirmation:

  * Streaming sinks ([`to_http`](../reference/operators/to_http.md) without `buffer_all=true`, and [`to_ftp`](../reference/operators/to_ftp.md)) count chunks as they are written to the stream, so a transfer that fails midway can still include chunks already written.
  * Multipart uploads to object storage ([`to_s3`](../reference/operators/to_s3.md), [`to_google_cloud_storage`](../reference/operators/to_google_cloud_storage.md), and [`to_azure_blob_storage`](../reference/operators/to_azure_blob_storage.md)) count parts as they are written; if a later part or final commit fails, earlier parts remain counted.
  * The [`serve_http`](../reference/operators/serve_http.md) and [`serve_tcp`](../reference/operators/serve_tcp.md) sinks count each connected client’s delivery separately to reflect fan-out, whereas [`to_zmq`](../reference/operators/to_zmq.md) counts each published message once because ZeroMQ does not report how many subscribers matched a filter.

## See also

* [Platform](platform.md)
* [Deployment](deployment.md)
* [Pipeline](pipeline.md)
* [Transpilation](transpilation.md)
* [Receive events with ingest endpoints](../guides/collect/receive-events-with-ingest-endpoints.md)
* [CLI](../reference/cli.md)
* [API](../reference/api.md)
* [MCP](../reference/mcp.md)
