---
title: "LogQL"
canonical: https://tenzir.com/docs/reference/optimizations/logql
source: https://tenzir.com/docs/reference/optimizations/logql.md
section: "Docs"
---

# LogQL

> This page documents which operators fromloki transpiles into LogQL queries and Loki HTTP API parameters, and how Loki’s semantics differ from TQL. See our explanation of transpilation for shared planning rules and our optimizations overview for the source matrix.

This page documents which operators [`from_loki`](../operators/from_loki.md) transpiles into LogQL queries and Loki HTTP API parameters, and how Loki’s semantics differ from TQL. See our explanation of [transpilation](../../explanations/transpilation.md) for shared planning rules and our [optimizations overview](../optimizations.md) for the source matrix.

## When it applies

What `from_loki` pushes down depends on the `query` argument and execution mode:

* **No `query`**: builds the LogQL stream selector and line filters from downstream [`where`](../operators/where.md) predicates on `labels` and `line`, and pushes `timestamp` bounds, `tenant`, and [`head`](../operators/head.md). Loki requires at least one stream label matcher that does not match the empty string.
* **Plain stream selector** (for example `query=r#"{app="nginx"}"#`): composes downstream `labels` matchers and `line` filters into the selector alongside `timestamp` bounds, `tenant`, and `head`.
* **Log pipeline** (for example `query=r#"{app="nginx"} | json"#`): keeps the LogQL expression unchanged while still pushing `timestamp` bounds, `tenant`, and `head`.
* **Metric query** (for example `query=r#"sum(rate({app="nginx"}[5m])) by (level)"#`): executes verbatim with no pushdown.
* **Instant query (`time=`)**: does not push `timestamp` comparisons.
* **Live polling (`live=true`)**: pushes lower `timestamp` bounds (`start`) but declines upper `timestamp` bounds (`end`).
* **With `pushdown=false`**: disables all transpilation and runs every downstream operator in Tenzir with TQL semantics. Setting `pushdown=false` requires passing `query=`.

Independently of LogQL pushdown, downstream [`select`](../operators/select.md) and [`drop`](../operators/drop.md) projections narrow which top-level fields (`timestamp`, `labels`, `line`, `structured_metadata`, `tenant`, `value`) Tenzir materializes into event batches.

## Operators that Loki takes over

Loki takes over the [longest run of operators](../../explanations/transpilation.md#the-run-of-operators-after-the-source) directly after `from_loki` that it can express:

* [`where`](../operators/where.md) predicates on `labels.<k>` (or `labels["<k>"]`), `line`, `timestamp`, and `tenant`.
* Trailing [`head`](../operators/head.md) limits (only additional `head` stages can follow an absorbed `head`, tightening the limit to the minimum count).

For example, this pipeline:

```tql
from_loki "https://loki.example.com"
where tenant == "team-a" and labels.app == "nginx" and "error" in line
where timestamp >= 2026-11-01T00:00:00Z and timestamp < 2026-11-01T01:00:00Z
head 100
```

sends a `GET /loki/api/v1/query_range` request with header `X-Scope-OrgID: team-a` and these query parameters:

```text
query={app="nginx"} |= "error"
start=1793491200000000000
end=1793494800000000000
limit=100
direction=forward
```

## Summaries and sorting

Loki computes no [`summarize`](../operators/summarize.md) or [`sort`](../operators/sort.md) stages during TQL transpilation. A `summarize`, `sort`, or any other downstream operator runs locally in Tenzir on the events returned by Loki. To run LogQL metric aggregations server-side, pass them directly in `query=`.

## Filters and functions

The optimizer splits top-level [`where`](../operators/where.md) predicates at `and`, translates each supported conjunct into LogQL or HTTP parameters, and stops at the first conjunct Loki cannot represent.

### Stream label matchers (`labels`)

Supported on `labels.<k>` and `labels["<k>"]` when `query` is omitted or a plain stream selector, and `<k>` is a valid Loki label name that does not start with `__` and is not a reserved LogQL keyword:

| TQL                                      | LogQL stream matcher                                                 |
| ---------------------------------------- | -------------------------------------------------------------------- |
| `labels.app == "nginx"`                  | `app="nginx"`                                                        |
| `labels.app != "nginx"`                  | `app!="nginx"`                                                       |
| `labels.app in ["a", "b"]`               | `app=~"a\|b"` (regex metacharacters escaped; `app="a"` for one item) |
| `not (labels.app in ["a", "b"])`         | `app!~"a\|b"` (`app!="a"` for one item)                              |
| `labels.app == "a" or labels.app == "b"` | `app=~"a\|b"` (same label key across all `or` branches)              |
| `labels.app.match_regex("ng.*")`         | `app=~".*(?-s:ng.*).*"` (only when the pattern does not match `""`)  |

An empty list in `labels.app in []` proves the query unsatisfiable and completes with zero events without sending an HTTP request.

### Line filters (`line`)

Supported when `query` is omitted or a plain stream selector:

| TQL                                                                       | LogQL line filter         |
| ------------------------------------------------------------------------- | ------------------------- |
| `"err" in line`                                                           | `\|= "err"`               |
| `not ("err" in line)`                                                     | `!= "err"`                |
| `"err" in line or "warn" in line`                                         | `\|~ "(?-s:err\|warn)"`   |
| `line == "exact"`                                                         | `\|~ "(?-s:\\Aexact\\z)"` |
| `line != "exact"`                                                         | `!~ "(?-s:\\Aexact\\z)"`  |
| `line.contains("err")` / `line.search("err")`                             | `\|= "err"`               |
| `line.contains("exact", exact=true)` / `line.search("exact", exact=true)` | `\|~ "(?-s:\\Aexact\\z)"` |
| `line.starts_with("GET ")`                                                | `\|~ "(?-s:\\AGET )"`     |
| `line.ends_with(" 500")`                                                  | `\|~ "(?-s: 500\\z)"`     |
| `line.match_regex("err[0-9]+")`                                           | `\|~ "(?-s:err[0-9]+)"`   |

Negating `contains`, `search`, `starts_with`, `ends_with`, or `match_regex` with `not` flips `|=` to `!=` and `|~` to `!~`.

### Time bounds (`timestamp`)

Comparisons of `timestamp` with a constant `time` literal (`==`, `<`, `<=`, `>`, `>=`, plus negated comparisons via `not`) narrow Loki’s half-open `[start, end)` query window in nanosecond precision:

* `>=` and `==` set the inclusive lower bound `start`.
* `>` sets `start` to one nanosecond after the literal.
* `<` sets the exclusive upper bound `end`.
* `<=` and `==` set `end` to one nanosecond after the literal.
* Multiple comparisons intersect; an empty intersection completes with zero events without sending an HTTP request.
* Inequality (`timestamp != <time>`) stays local.

When `start` and `end` are omitted on `from_loki`, the default 1-hour lookback window computes from the source’s explicit bounds (or the current time) before intersecting with pushed `where timestamp` bounds. For example, passing `end=2026-11-01T12:00:00Z` with `where timestamp < 2026-11-01T11:30:00Z` narrows `[11:00, 12:00)` to `[11:00, 11:30)` instead of shifting `start` back to `10:30`. When no explicit `start` or `end` is passed and downstream `where` provides a lower bound, `from_loki` queries `[pushed_start, pushed_end)` (with the current time as `end` if no upper bound is given).

### Tenant filters (`tenant`)

When neither `tenant=` nor a static `X-Scope-OrgID` header in `headers=` is set, `from_loki` pushes tenant filters into the `X-Scope-OrgID` request header:

| TQL                                        | `X-Scope-OrgID` header |
| ------------------------------------------ | ---------------------- |
| `tenant == "team-a"`                       | `team-a`               |
| `tenant in ["team-a", "team-b"]`           | `team-a\|team-b`       |
| `tenant == "team-a" or tenant == "team-b"` | `team-a\|team-b`       |

Multiple pushed tenant filters intersect. An empty intersection completes with zero events without sending an HTTP request. Negated tenant filters (`tenant != ...`, `not (tenant in ...)`) stay local.

## Loki semantics and local fallbacks

To avoid silent divergence between pushed and local execution, `from_loki` keeps several predicates local in Tenzir and documents where Loki’s native semantics apply:

* **Empty string vs. `null` on labels.** In Loki, a missing label equals the empty string `""`, whereas in TQL a missing field is `null` and does not equal `""`. To preserve TQL semantics, `labels.k == ""`, `labels.k != ""`, `labels.k == null`, `labels.k != null`, negated label `match_regex`, and any label `match_regex` pattern that matches `""` stay local in Tenzir. Reserved labels starting with `__` and LogQL keywords as label names also stay local.

* **Structured metadata stays local.** Loki’s unqualified LogQL filter `| key="value"` matches both structured metadata and stream labels sharing the same key name. Keeping `structured_metadata.<k>` predicates local in Tenzir prevents stream-label collisions.

* **Case-insensitive `search` and `contains` stay local.** TQL’s [`search`](../functions/search.md) and [`contains`](../functions/contains.md) with `ignore_case=true` perform full Unicode case folding (for example matching `"ß"` with `"ss"`), which Go RE2’s `(?i)` flag does not match. Case-insensitive searches run locally for exact parity.

* **Regex anchoring and Go RE2.** Loki stream label regexes are anchored and enable `DotNL=true`, whereas TQL’s [`match_regex`](../functions/match_regex.md) is unanchored with `DotNL=false`. Tenzir wraps label patterns as `.*(?-s:<pattern>).*` and line patterns as `(?-s:<pattern>)`, which Loki evaluates with Go’s RE2 engine.

* **Inline `now()` calls are not folded.** A filter such as `where timestamp >= now() - 1h` contains a runtime function call rather than a constant timestamp, so `from_loki` does not push it down. Bind the timestamp with `let` before `from_loki` so the optimizer sees a constant:

  ```tql
  let $since = now() - 1h
  from_loki "https://loki.example.com"
  where labels.app == "nginx" and timestamp >= $since
  ```

* **Prefix conjunct order.** Pushdown stops at the first operator or conjunct Loki cannot express. Place pushable `labels`, `line`, `timestamp`, and `tenant` predicates before local filters such as `structured_metadata.*` so Loki absorbs as many filters as possible and can also absorb a trailing `head`:

  ```tql
  from_loki "https://loki.example.com"
  where labels.app == "nginx" and "error" in line
  where structured_metadata.trace_id == "t1"
  head 10
  ```

  In this pipeline, `labels.app == "nginx"` and `"error" in line` push down into Loki, while `structured_metadata.trace_id == "t1"` and `head 10` run in Tenzir.

* **Effect of `direction` on `head`.** Pushing `head N` caps the entries Loki returns in the query’s `direction`: `"forward"` (the default) returns the earliest `N` matching entries, and `"backward"` returns the latest `N`.

* **Plan-time diagnostics.** If Loki rejects a query containing pushed stages, `from_loki` reports Loki’s error with a note that Loki evaluates pushed stages with its own semantics and a hint to pass `query=` with `pushdown=false` to run them in Tenzir.

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
