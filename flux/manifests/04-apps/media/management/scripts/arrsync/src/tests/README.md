# arrsync tests

Pytest suite for arrSync. `test_failure_threshold.py` covers the
failure-threshold behavior of `arrsync.sync_all` using fake clients;
`test_lidarr_rename.py` covers the Lidarr pass against a fake Lidarr HTTP
API: one bulk RefreshArtist (no artistId) polled to completion ahead of the
rename loop, the timeout fallback to rename-only, preview-based RenameFiles,
timeout command removal, busy-queue pass start, and Sonarr/Radarr staying on
per-item refresh; `test_lidarr_retag.py` covers the Lidarr metadata-update
pass against the same fake API shape: one bulk RetagArtist with every artist
ID after the last rename (no previews, no per-artist commands), timeout
command removal with `retag_status` degradation instead of item failures,
the aborted-loop tail still getting its retag, dry-run posting nothing, and
Sonarr/Radarr staying out of the retag phase.

> **Navigation**: [← Back to arrSync source README](../README.md)
