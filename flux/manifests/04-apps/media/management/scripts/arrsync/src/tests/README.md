# arrsync tests

Pytest suite for arrSync. `test_failure_threshold.py` covers the
failure-threshold behavior of `arrsync.sync_all` using fake clients;
`test_lidarr_rename.py` covers the Lidarr pass against a fake Lidarr HTTP
API: one bulk RefreshArtist (no artistId) polled to completion ahead of the
rename loop, the timeout fallback to rename-only, preview-based RenameFiles,
timeout command removal, busy-queue pass start, and Sonarr/Radarr staying on
per-item refresh; `test_lidarr_retag.py` covers the Lidarr metadata-update
pass against the same fake API shape: preview-based RetagFiles after each
artist's rename, no-preview no-commands, timeout command removal with
`failed_retag` accounting, rename-failure skipping the retag, dry-run
preview logging, and Sonarr/Radarr staying out of the retag phase.

> **Navigation**: [← Back to arrSync source README](../README.md)
