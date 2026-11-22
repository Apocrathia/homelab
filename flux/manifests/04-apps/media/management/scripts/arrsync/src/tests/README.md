# arrsync tests

Pytest suite for arrSync. `test_failure_threshold.py` covers the
failure-threshold behavior of `arrsync.sync_all` using fake clients;
`test_lidarr_rename.py` covers Lidarr rename queue handling (preview-based
RenameFiles, timeout command removal, busy-queue pass start, rename-only
pass with no RefreshArtist) against a fake Lidarr HTTP API.

> **Navigation**: [← Back to arrSync source README](../README.md)
