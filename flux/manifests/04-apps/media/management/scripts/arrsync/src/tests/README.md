# arrsync tests

Pytest suite for arrSync. `test_failure_threshold.py` covers the
failure-threshold behavior of `arrsync.sync_all` using fake clients;
`test_lidarr_rename.py` covers the Lidarr pass against a fake Lidarr HTTP
API: one bulk RefreshArtist (no artistId) polled to completion ahead of the
rename loop, the timeout fallback to rename-only, preview-based RenameFiles,
timeout command removal, busy-queue pass start, and Sonarr/Radarr staying on
per-item refresh.

> **Navigation**: [← Back to arrSync source README](../README.md)
