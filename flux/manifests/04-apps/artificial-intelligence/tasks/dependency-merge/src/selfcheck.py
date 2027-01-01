# ruff: noqa: S101
import invoke as inv

note_body = """## \N{ROBOT FACE} Agent dependency review
**Verdict: PASS** \N{EM DASH} Digest refresh (same tag, rebuilt image) - CVE-rebuild class, no cooldown.

| package | `docker/library/alpine` 5b02b42 \N{RIGHTWARDS ARROW} **294b683** (digest) |

reviewed-sha: cf91dd1b59873c8421708d974232874d588fbc8b
"""
verdict = inv._VERDICT_RE.search(note_body)
sha = inv._SHA_RE.search(note_body)
utype = inv._UTYPE_RE.search(note_body)
assert verdict and verdict.group(1) == "PASS", verdict
assert sha and sha.group(1) == "cf91dd1b59873c8421708d974232874d588fbc8b", sha
assert utype and utype.group(1) == "digest", utype
dec = inv.parse_agent_json('noise\n```json\n[{"iid": 4790, "action": "merge", "reason": "ok"}]\n```')
assert dec and dec[0]["action"] == "merge", dec
# major note must not match the digest gate
note_major = note_body.replace("(digest)", "(major)")
assert inv._UTYPE_RE.search(note_major).group(1) == "major"
print("ALL PATH CHECKS PASS:", verdict.group(1), utype.group(1), dec[0]["action"])

# infra hard-block: talos-class deps must never be merge candidates
assert inv._infra_class(
    "renovate/siderolabs-talos-1.x", "chore(deps): Update dependency siderolabs/talos to v1.14.1"
), "talos branch must block"
assert inv._infra_class(
    "renovate/ghcr.io-siderolabs-installer-1.x", "chore(deps): Update ghcr.io/siderolabs/installer Docker tag"
), "installer must block"
assert inv._infra_class(
    "renovate/ghcr.io-siderolabs-kubelet-1.x", "chore(deps): Update ghcr.io/siderolabs/kubelet Docker tag"
), "kubelet must block"
assert not inv._infra_class("renovate/ghcr.io-unpoller-unpoller-5.x", "chore(deps): Update unpoller Docker tag"), (
    "unpoller must not block"
)
assert inv._infra_class("renovate/renovate-talosctl-1.x", "chore(deps): talosctl"), "talosctl contains talos"
print("INFRA BLOCK CHECKS PASS")

# --- decision-parse robustness (ported from the 2026-11-23 19:11Z fire lessons,
# --- landed for self-improvement in 2a0134d5 and ported here: same joined-reply
# --- shape, same failure classes) -----------------------------------------------
import json as _json

final_decisions = [
    {"iid": 6309, "action": "merge", "reason": "green pipeline, sha match"},
    {"iid": 6348, "action": "skip", "reason": "major chart bump held for operator"},
]
final_block = "```json\n" + _json.dumps(final_decisions, indent=1) + "\n```"
stale_draft = "```json\n" + _json.dumps([{"iid": 1, "action": "merge", "reason": "draft from turn 3"}]) + "\n```"

# an earlier turn's fenced draft — invalid json — must not shadow the final block
draft_shadow = (
    "Candidates queued; draft so far:\n\n```json\n"
    '[{"iid": 6309, "action": ..., "reason": "wip",}]\n```\n\n'
    "Turn 6, final:\n\n" + final_block + "\n"
)
assert inv.parse_agent_json(draft_shadow) == final_decisions
# a VALID but stale earlier draft loses to the final block too
assert inv.parse_agent_json(stale_draft + "\n" + final_block + "\n") == final_decisions
# fence info tag case/variance tolerated (```JSON, ```jsonc)
assert inv.parse_agent_json("```JSON\n" + _json.dumps(final_decisions) + "\n```") == final_decisions
# a fence inside a json string value must not truncate the array
tricky = _json.dumps([{"iid": 4790, "action": "skip", "reason": "example:\n```bash\nls\n``` done"}])
assert inv.parse_agent_json("```json\n" + tricky + "\n```") == [
    {"iid": 4790, "action": "skip", "reason": "example:\n```bash\nls\n``` done"}
]
# trailing commas tolerated by the lenient retry
sloppy = '```json\n[{"iid": 4790, "action": "merge", "reason": "r",},]\n```'
assert inv.parse_agent_json(sloppy) == [{"iid": 4790, "action": "merge", "reason": "r"}]
# non-list payloads still rejected
assert inv.parse_agent_json("```json\n{\"iid\": 4790}\n```") == []
assert inv.parse_agent_json("```json\n42\n```") == []
assert inv.parse_agent_json("") == []
assert inv.parse_agent_json("no json here") == []
print("DECISION-PARSE ROBUSTNESS CHECKS PASS")
