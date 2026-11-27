# arrsync source

Python source for arrSync. `arrsync.py` triggers refresh, rename, and
metadata-update operations across Sonarr, Radarr, and Lidarr (Lidarr: one
bulk refresh, then renames, then one library-wide `RetagArtist` metadata
write) so filenames reflect the current codec after transcoding (for
example, tdarr re-encodes to x265) and audio files carry Lidarr's current
metadata.

> **Navigation**: [← Back to arrSync README](../README.md)
