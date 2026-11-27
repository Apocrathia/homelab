# Coraza WAF tuning

How to tune the Coraza WAF that fronts `main-gateway`. The WAF currently runs
in log-only mode; this is the workflow for turning the noise floor down before
enforcement ever goes on.

## Where the WAF lives

Everything tunable sits in one place:
[`flux/manifests/03-services/gateway/envoyextensionpolicy.yaml`](../../flux/manifests/03-services/gateway/envoyextensionpolicy.yaml)
(`EnvoyExtensionPolicy/coraza-waf`). The filter is coraza-proxy-wasm loaded on
every `main-gateway` envoy pod, running the embedded OWASP CRS rule set at
paranoia level 1 under `SecRuleEngine DetectionOnly`: every rule match is
logged, nothing is blocked. Current values for body limits, `failOpen`, and
the directive list are in that manifest — it is the source of truth; this doc
does not repeat them.

The tuning surface is the `directives_map.recommended` list. Directive lines
appended after the `Include` lines take effect on the next Wasm reload; all
changes go through MR like any other manifest edit.

## Where the data is

- **Grafana**: the _Envoy WAF (Coraza)_ dashboard (Security folder) — rule hit
  rates with rule names, recent hits with client and URI, rule-by-endpoint and
  rule-by-client tables, and the interruption counters.
- **Loki**: `{namespace="envoy-system", container="envoy"} |= "Coraza:"` — the
  raw hit lines. Each carries `[client]`, `[id]`, `[msg]`, `[uri]`, and
  `[unique_id]` (the envoy request ID).

## The tuning ladder

Apply the first option that fits; stop there.

| Preference | Move                   | Directive                                     | When it fits                                                                 |
| ---------- | ---------------------- | --------------------------------------------- | ---------------------------------------------------------------------------- |
| 1          | Scoped field exclusion | `SecRuleUpdateTargetById <id> "!ARGS:<name>"` | One rule, one known-noisy field, everywhere else the rule still inspects     |
| 2          | Whole-rule removal     | `SecRuleRemoveById <id>`                      | The rule only ever fires on own traffic and no target scoping can express it |
| 3          | Paranoia level         | CRS setup directives (`tx.paranoia_level`)    | Deliberate posture change, not an FP fix                                     |
| 4          | Engine limits          | `SecRequestBodyLimit` family                  | Large legitimate bodies are being disrupted, not rules misfiring             |

Raising the paranoia level to chase false positives away is backwards: it adds
rules, it does not remove noise. Do not `SecRuleRemoveById` a rule that still
catches genuine external scans — check the client column in the dashboard
first; a rule firing from both the AI stack and outside is doing its job.

## Worked example: the LiteLLM prompt false positives

The known noise floor: prompt bodies POSTed to `/v1/chat/completions` from the
AI stack contain arbitrary user text, which trips the path-traversal rules
(930100/930110) and command-injection rules on nearly every large request.
These are false positives — the payload is conversation content, not an
attack, and the client is our own infrastructure.

The scoped fix excludes the noisy argument for those rules only. Add after the
`Include @owasp_crs/*.conf` line in the `directives_map.recommended` list:

```text
SecRuleUpdateTargetById 930100 "!ARGS:messages"
SecRuleUpdateTargetById 930110 "!ARGS:messages"
```

`messages` is the JSON body field carrying the prompt. The rules keep
inspecting every other argument, URI, and header; only that field is skipped
for those rule IDs. If a command-injection rule (92xxxx) follows the same
pattern, scope it the same way rather than removing it.

## The workflow loop

1. Watch the dashboard for a rule that fires continuously.
2. Open _Recent WAF hits_ and the rule-by-client table: is the client your own
   infrastructure, and only your infrastructure?
3. Yes — add a scoped exclusion for the exact field and rule via MR.
4. After merge, confirm the rule's hit count drops to zero in the dashboard.
5. Still firing — the exclusion target was wrong; re-check the matched data in
   the log line (`[data "Matched Data: ... found within ARGS_POST:..."]` names
   the field) and adjust.

## Flipping enforcement on

`SecRuleEngine DetectionOnly` → `On` is a one-line change in the same
manifest. It is defensible when the hit stream is dominated by genuine
external attack noise rather than self-inflicted false positives — i.e. every
rule left firing is one you would have wanted to block. What changes when it
flips: matched requests get the disruptive status (403 by default) instead of
a log line, and the envoy access log starts showing those response codes.

Keep `failOpen` in mind: on Wasm errors the filter lets traffic through rather
than failing closed. Enforcement adds risk of blocking legitimate traffic on
engine faults only if that flag flips to `false`.
