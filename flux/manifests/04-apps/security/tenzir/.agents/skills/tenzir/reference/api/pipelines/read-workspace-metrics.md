---
title: "Read workspace metrics"
description: "Throughput of every pipeline in a workspace over a range: totals, the range before for trends, the current rate, a sparkline and diagnostic counts."
canonical: https://tenzir.com/docs/reference/api/pipelines/read-workspace-metrics
source: https://tenzir.com/docs/reference/api/pipelines/read-workspace-metrics.md
section: "Docs"
---

# Read workspace metrics

> Throughput of every pipeline in a workspace over a range: totals, the range before for trends, the current rate, a sparkline and diagnostic counts.

`GET /api/organizations/{org}/workspaces/{workspace}/metrics`

Throughput of every pipeline in a workspace over a range: totals, the range before for trends, the current rate, a sparkline and diagnostic counts. Refused unless the caller may read the pipeline metrics of every deployment it covers. Totals, rates and sparklines have all ten kinds of traffic: what came in from outside the deployment and what left it, the bytes their transports took in or handed on, and what moved within the deployment, as with `publish` and `subscribe`. `connectors` lists every connector of a pipeline, internal ones too, per label set

Authentication: `bearer` + `session` + `apiKey`.

## Path parameters

* `org` (`Id / Slug`, required): An organization identified by its ID or slug

  Any of:

  * **Id** (`string`)
  * **Slug** (`string`)

* `workspace` (`Id / Slug`, required): A workspace identified by its ID or slug within an organization

  Any of:

  * **Id** (`string`)
  * **Slug** (`string`)

## Query parameters

* `from` (`string`, required)
* `to` (`string`, optional)
* `deployment` (`string`, optional): Only this deployment of the workspace; all by default
* `diagnostics` (`enum`, optional): Include counts per pipeline run: with run, over all that is retained of each run; with runInRange, over the part of each run within the range. Range-based counts are always included. Allowed values: `range`, `run`, `runInRange`.
* `runs` (`string<json>`, optional)
* `points` (`string`, optional)

## Responses

### `200`: Tenzir.Telemetry.WorkspaceMetrics

Media type: `application/json`

* `from` (`string`, required)

* `to` (`string`, required)

* `step` (`integer`, required): The step the server used, in seconds. Range: `>= 0, <= 9007199254740991`.

* `settled` (`string`, required)

* `pipelines` (`array<Workspace Pipeline>`, required)

  Array items:

  * `deploymentId` (`string`, required): A UUID

  * `pipelineId` (`string`, required): An identifier that may be a path

  * `connectors` (`array<Connector Meters>`, required): Totals over the range, per connector type and label set, by events from most to least. Of a connector with many label sets only the largest have an entry, and the rest count towards its entry without labels

    Array items:

    * `connector` (`string`, required): The operator the traffic counts under, such as `from_kafka`

    * `labels` (`array<Label>`, required): What sets this entry apart from the others of its connector, each key once. Empty for what the connector moved without labels

      Array items:

      * `key` (`string`, required) Length: `<= 32`.
      * `value` (`string`, required) Length: `<= 32`.

    * `transportBytesIn` (`integer`, required): Bytes a source took in, before it decompressed or parsed them, such as a compressed object fetched from S3. Range: `>= 0, <= 9007199254740991`.

    * `transportBytesOut` (`integer`, required): Bytes a sink handed on, after it printed and compressed them. Range: `>= 0, <= 9007199254740991`.

    * `ingressBytes` (`integer`, required): Bytes that events from outside the deployment were parsed from, such as after decompression. Range: `>= 0, <= 9007199254740991`.

    * `ingressEvents` (`integer`, required): Events that came from outside the deployment. Range: `>= 0, <= 9007199254740991`.

    * `egressBytes` (`integer`, required): Bytes that events leaving the deployment were printed as. Range: `>= 0, <= 9007199254740991`.

    * `egressEvents` (`integer`, required): Events that left the deployment. Range: `>= 0, <= 9007199254740991`.

    * `internalBytesIn` (`integer`, required): Bytes of the events that came from within the deployment, such as with `subscribe`. Range: `>= 0, <= 9007199254740991`.

    * `internalEventsIn` (`integer`, required): Events that came from within the deployment, such as with `subscribe`. Range: `>= 0, <= 9007199254740991`.

    * `internalBytesOut` (`integer`, required): Bytes of the events that stay within the deployment, such as with `publish` or `discard`. Range: `>= 0, <= 9007199254740991`.

    * `internalEventsOut` (`integer`, required): Events that stay within the deployment, such as with `publish` or `discard`. Range: `>= 0, <= 9007199254740991`.

  * `total` (`Meters`, required): Over the range

    * `transportBytesIn` (`integer`, required): Bytes a source took in, before it decompressed or parsed them, such as a compressed object fetched from S3. Range: `>= 0, <= 9007199254740991`.
    * `transportBytesOut` (`integer`, required): Bytes a sink handed on, after it printed and compressed them. Range: `>= 0, <= 9007199254740991`.
    * `ingressBytes` (`integer`, required): Bytes that events from outside the deployment were parsed from, such as after decompression. Range: `>= 0, <= 9007199254740991`.
    * `ingressEvents` (`integer`, required): Events that came from outside the deployment. Range: `>= 0, <= 9007199254740991`.
    * `egressBytes` (`integer`, required): Bytes that events leaving the deployment were printed as. Range: `>= 0, <= 9007199254740991`.
    * `egressEvents` (`integer`, required): Events that left the deployment. Range: `>= 0, <= 9007199254740991`.
    * `internalBytesIn` (`integer`, required): Bytes of the events that came from within the deployment, such as with `subscribe`. Range: `>= 0, <= 9007199254740991`.
    * `internalEventsIn` (`integer`, required): Events that came from within the deployment, such as with `subscribe`. Range: `>= 0, <= 9007199254740991`.
    * `internalBytesOut` (`integer`, required): Bytes of the events that stay within the deployment, such as with `publish` or `discard`. Range: `>= 0, <= 9007199254740991`.
    * `internalEventsOut` (`integer`, required): Events that stay within the deployment, such as with `publish` or `discard`. Range: `>= 0, <= 9007199254740991`.

  * `ingestEndpointTotal` (`Ingest Endpoint Input`, optional): What pipelines read from ingest endpoints, which came from outside the deployment, although the meters count it as internal input. For showing throughput only, not what ingest endpoints are billed for

    * `ingestEndpointBytesIn` (`integer`, optional) Range: `>= 0, <= 9007199254740991`.
    * `ingestEndpointEventsIn` (`integer`, optional) Range: `>= 0, <= 9007199254740991`.

  * `previous` (`Meters`, required): Over the range of the same length before it

    * `transportBytesIn` (`integer`, required): Bytes a source took in, before it decompressed or parsed them, such as a compressed object fetched from S3. Range: `>= 0, <= 9007199254740991`.
    * `transportBytesOut` (`integer`, required): Bytes a sink handed on, after it printed and compressed them. Range: `>= 0, <= 9007199254740991`.
    * `ingressBytes` (`integer`, required): Bytes that events from outside the deployment were parsed from, such as after decompression. Range: `>= 0, <= 9007199254740991`.
    * `ingressEvents` (`integer`, required): Events that came from outside the deployment. Range: `>= 0, <= 9007199254740991`.
    * `egressBytes` (`integer`, required): Bytes that events leaving the deployment were printed as. Range: `>= 0, <= 9007199254740991`.
    * `egressEvents` (`integer`, required): Events that left the deployment. Range: `>= 0, <= 9007199254740991`.
    * `internalBytesIn` (`integer`, required): Bytes of the events that came from within the deployment, such as with `subscribe`. Range: `>= 0, <= 9007199254740991`.
    * `internalEventsIn` (`integer`, required): Events that came from within the deployment, such as with `subscribe`. Range: `>= 0, <= 9007199254740991`.
    * `internalBytesOut` (`integer`, required): Bytes of the events that stay within the deployment, such as with `publish` or `discard`. Range: `>= 0, <= 9007199254740991`.
    * `internalEventsOut` (`integer`, required): Events that stay within the deployment, such as with `publish` or `discard`. Range: `>= 0, <= 9007199254740991`.

  * `rate` (`Meter Rates`, required): Per second over the last settled minute

    * `transportBytesIn` (`number / enum`, required)

      Any of:

      * **Option 1** (`number`)
      * **Option 2** (`enum`)

    * `transportBytesOut` (`number / enum`, required)

      Any of:

      * **Option 1** (`number`)
      * **Option 2** (`enum`)

    * `ingressBytes` (`number / enum`, required)

      Any of:

      * **Option 1** (`number`)
      * **Option 2** (`enum`)

    * `ingressEvents` (`number / enum`, required)

      Any of:

      * **Option 1** (`number`)
      * **Option 2** (`enum`)

    * `egressBytes` (`number / enum`, required)

      Any of:

      * **Option 1** (`number`)
      * **Option 2** (`enum`)

    * `egressEvents` (`number / enum`, required)

      Any of:

      * **Option 1** (`number`)
      * **Option 2** (`enum`)

    * `internalBytesIn` (`number / enum`, required)

      Any of:

      * **Option 1** (`number`)
      * **Option 2** (`enum`)

    * `internalEventsIn` (`number / enum`, required)

      Any of:

      * **Option 1** (`number`)
      * **Option 2** (`enum`)

    * `internalBytesOut` (`number / enum`, required)

      Any of:

      * **Option 1** (`number`)
      * **Option 2** (`enum`)

    * `internalEventsOut` (`number / enum`, required)

      Any of:

      * **Option 1** (`number`)
      * **Option 2** (`enum`)

  * `points` (`array<Spark Point>`, required)

    Array items:

    * `at` (`string`, required)
    * `transportBytesIn` (`integer`, required): Bytes a source took in, before it decompressed or parsed them, such as a compressed object fetched from S3. Range: `>= 0, <= 9007199254740991`.
    * `transportBytesOut` (`integer`, required): Bytes a sink handed on, after it printed and compressed them. Range: `>= 0, <= 9007199254740991`.
    * `ingressBytes` (`integer`, required): Bytes that events from outside the deployment were parsed from, such as after decompression. Range: `>= 0, <= 9007199254740991`.
    * `ingressEvents` (`integer`, required): Events that came from outside the deployment. Range: `>= 0, <= 9007199254740991`.
    * `egressBytes` (`integer`, required): Bytes that events leaving the deployment were printed as. Range: `>= 0, <= 9007199254740991`.
    * `egressEvents` (`integer`, required): Events that left the deployment. Range: `>= 0, <= 9007199254740991`.
    * `internalBytesIn` (`integer`, required): Bytes of the events that came from within the deployment, such as with `subscribe`. Range: `>= 0, <= 9007199254740991`.
    * `internalEventsIn` (`integer`, required): Events that came from within the deployment, such as with `subscribe`. Range: `>= 0, <= 9007199254740991`.
    * `internalBytesOut` (`integer`, required): Bytes of the events that stay within the deployment, such as with `publish` or `discard`. Range: `>= 0, <= 9007199254740991`.
    * `internalEventsOut` (`integer`, required): Events that stay within the deployment, such as with `publish` or `discard`. Range: `>= 0, <= 9007199254740991`.
    * `ingestEndpointBytesIn` (`integer`, optional) Range: `>= 0, <= 9007199254740991`.
    * `ingestEndpointEventsIn` (`integer`, optional) Range: `>= 0, <= 9007199254740991`.
    * `activity` (`integer`, required): Events all its sources read and all its sinks wrote in the step, external and internal alike. Zero where the deployment does not measure it. Range: `>= 0, <= 9007199254740991`.

  * `warnings` (`integer`, required): Over the part of the range within the last 30 days. Range: `>= 0, <= 9007199254740991`.

  * `errors` (`integer`, required): Over the part of the range within the last 30 days. Range: `>= 0, <= 9007199254740991`.

* `runDiagnostics` (`array<Run Diagnostic Counts>`, optional)

  Array items:

  * `deploymentId` (`string`, required): A UUID
  * `pipelineId` (`string`, required): An identifier that may be a path
  * `run` (`integer`, required) Range: `>= 0, <= 9007199254740991`.
  * `errors` (`integer`, required) Range: `>= 0, <= 9007199254740991`.
  * `warnings` (`integer`, required) Range: `>= 0, <= 9007199254740991`.

### `400`: InvalidRange | CredentialConflict | Validation

Media type: `application/json`

Any of:

* **InvalidRange** (`InvalidRange`)

  * `_tag` (`"InvalidRange"`, required)
  * `message` (`string`, required)

* **CredentialConflict** (`CredentialConflict`)

  * `_tag` (`"CredentialConflict"`, required)
  * `message` (`string`, required)

* **Validation** (`Validation`)

  * `_tag` (`"Validation"`, required)
  * `message` (`string`, required)

### `401`: Unauthenticated

Media type: `application/json`

* `_tag` (`"Unauthenticated"`, required)
* `message` (`string`, required)

### `403`: Unauthorized

Media type: `application/json`

* `_tag` (`"Unauthorized"`, required)
* `message` (`string`, required)

### `404`: NotFound

Media type: `application/json`

* `_tag` (`"NotFound"`, required)

### `500`: InternalServerError

Media type: `application/json`

* `_tag` (`"InternalServerError"`, required)

### `503`: ServiceUnavailable

Media type: `application/json`

* `_tag` (`"ServiceUnavailable"`, required)

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
