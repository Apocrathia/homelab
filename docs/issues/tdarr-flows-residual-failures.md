---
title: "Tdarr flows: residual failure modes after storage pass"
kind: feature
status: open
severity: medium
source: human
found_at: 2026-07-28
found_by: dogfood
area: apps
slice: hitl
---

# Tdarr flows: residual failure modes after storage pass

## Problem / desired state

Core storage-first flow work shipped in
`flux/manifests/04-apps/media/management/tdarr/flows/` (manual Tdarr UI
import; size 2-101%, SD CRF paths, disc skip, cover drops, Execute-before-CleanTitle).
Libraries are reprocessing; revisit after that settles (~months).

Residual failure classes still worth fixing when back:

1. **`mov_text` → MKV**: largest historical error class. `forceConform` alone
   does not convert; need explicit strip/convert before mux.
2. **Non-primary / HEVC `gbrp` covers**: codec-name drop misses some; keep
   tightening attached_pic / non-primary video removal if errors persist.
3. **Exotic audio**: rare (`adpcm_ima_qt`, `pcm_bluray`).
4. **0-byte source / unreadable probe**: size-check and disc short-circuit
   guards.

## Repro

N/A; park until library reprocess completes, then sample `Transcode error`
in Tdarr `jobsjsondb` / JobReports.

## Acceptance

- Dominant residual modes from a fresh error sample are handled or explicitly
  wontfix’d with rationale.
- Flow JSON under `flows/` and `flows/README.md` stay in sync with live import.

## Feedback loop

- Classify recent Transcode errors after reprocess wave.
- Spot-check JobReports for `mov_text` / cover / audio classes.
- `prettier --check` on changed markdown.

## Notes

- Supersedes open leftovers from `tdarr-flows-storage-multipass` (closed
  2026-07-28). Flow history lives in git under `flows/`.
- Revisit target: after bulk library reprocess (~2026-10); the target date
  passed 2026-11-18; re-triage before acting on this issue.
- 2026-09-08 audit (last 300 JobReports, 2.86.01): class 1 (`mov_text` → MKV) is
  at zero; `forceConform` on `vid006` already drops it. Remaining
  `transcodeError`s are exotic/corrupt sources only (rawvideo, svq3, one
  ffprobe-unscannable file), matching classes 3-4. Same change set fixes
  `-x265-params lookahead=64` (invalid option name; x265 silently used the
  `veryslow` default rc-lookahead=40) and adds a post-encode `checkVideoCodec`
  HEVC guard + `failFlow` between encode and size check.
- 2026-11-21 re-triage (fresh sample since 2026-09-08: 720 transcode success,
  350 not required, 97 transcode error, 85 cancelled; queue drained to 4
  staged files):
  - **Recorded classes 1-3 are dead.** Zero `mov_text`, zero `gbrp` cover,
    and zero exotic-audio errors across all 97 Transcode-error reports. The
    2026-09-08 audit claim holds on 3.06.00. Class 4 survives only as the
    small tails below.
  - **New dominant mode: size-guard requeue loop on grain-heavy content.**
    34 post-encode rejections at >101% growth, concentrated in Alone, How
    It's Made, The Magic School Bus, and Jackass — x265 CRF 20 veryslow
    grows grainy reality/documentary/2000s video 101-164%, `vid011` correctly
    rejects the output, and the thrown error requeues the file for a full
    re-encode. 867 CPU-hours burned across 36 size-guard failures since
    2026-09-08; 64 Alone h264 files were still queued. **Skip fix
    (2026-11-21):** `01-input.json` gained a whole-show path-skip gate
    (`inp_growers`, Community `checkFileNameIncludes` 2.0.0 matching the
    original library path against the four show folders) — proven growers
    exit at input, wontfix at CRF 20. Re-import per the flows README; the
    gate matches 624 library files.
  - **2026-10-19 burst was an upgrade window, not a residual class.** All 46
    plugin-not-exist + location-not-readable errors fall in one 90-minute
    window (14:12-15:35 UTC) where job versions flip 2.69.01 → 3.00.00;
    flow-plugin paths changed layout mid-transition and the mount blip rode
    along. Self-resolved; flows run clean on 3.04/3.06.
  - **SMB EAGAIN class — separate-issue candidate.** Both the scratch workdir
    PV and the library PVs are SMB (`smb.csi.k8s.io`, vers=3.0). EAGAIN /
    Host-is-down at final file close after a full 5-7h encode (~12 wasted
    encodes, 2026-09-10 .. 2026-10-27), plus healthcheck-error clusters in
    the same windows. Infra concern, not a tdarr-flow fix.
  - **NaN wontfix.** Two failures (`original file size: 0.000 MB` → `NaN%`)
    on LWT S13E28/S13E30: source replaced by Sonarr mid-encode, both files
    now gone from the DB, no retry loop possible. Wontfix.
  - **Corrupt-source tail.** Kidding S02E09/E10 (unidentifiable sub stream,
    codec 0, fails at remux in ~0s, monthly re-failures since 2026-04) —
    the same corrupt-source class the 2026-09-08 audit classified.
    Replace-source resolution, not a flow fix.
  - **Proper-fix follow-up (open):** replace `vid011`'s community size check
    with a custom flow plugin that discards the grown output and holds the
    file instead of throwing — the README's documented "Hold for review"
    intent. Blocked on a Tdarr 3.06 flow-plugin hold-capability check
    against the docs before implementing.
