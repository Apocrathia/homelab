# arrSync

Sync \*arr application file metadata and naming across Sonarr, Radarr, and Lidarr.

> **Navigation**: [← Back to Media README](../../../README.md)

## Purpose

After tdarr re-encodes media to x265/HEVC, the original filenames may not reflect the new codec. This causes Sonarr/Radarr to potentially attempt unnecessary "upgrades" since they don't recognize the file as HEVC. Lidarr is not affected by this issue, but we still want to run the script to ensure the filenames are correct.

arrSync triggers refresh, rename, and metadata-update operations across all \*arr services to:

1. Rescan files to detect current codec information
2. Rename files according to the configured naming scheme
3. Update the metadata stored inside the files (Lidarr only - `RetagFiles`,
   the API behind the UI's "Write Metadata Tags"; Sonarr/Radarr have no such
   command, and their database view of each file is already refreshed by step 1)

Lidarr runs one bulk refresh, then renames, then retags: each per-artist RefreshArtist queues
a full-library disk rescan of the SMB-mounted music root, and Lidarr blocks all
disk commands (including renames) while any disk command runs, so per-artist
refresh starves the renames. Instead, the Lidarr pass triggers a single bulk
RefreshArtist (one full-root scan, ~25-35 min under load, waited out with a
45-minute budget) ahead of the rename loop. If the bulk refresh times out, it is
cancelled and the pass falls back to rename-only.

After each artist's rename, the pass also updates the metadata written inside
the audio files themselves: it fetches the retag preview
(`/api/v1/retag?artistId=`), and when Lidarr reports tag differences it submits
one `RetagFiles` command with exactly the preview's track file IDs. Files whose
tags already match Lidarr's metadata are untouched.

## Local Development

Set up the project using [uv](https://docs.astral.sh/uv/) for dependency management:

```bash
cd src

# Create virtual environment (creates .venv in src/)
uv venv

# Activate the virtual environment
source .venv/bin/activate

# Sync dependencies
uv sync

# Create .env file with API keys (auto-loaded by script)
cat > .env << 'EOF'
SONARR_API_KEY=your-sonarr-key
RADARR_API_KEY=your-radarr-key
LIDARR_API_KEY=your-lidarr-key
SONARR_URL=http://sonarr.example.com
RADARR_URL=http://radarr.example.com
LIDARR_URL=http://lidarr.example.com
EOF

# Run the dry-run smoke
python arrsync.py all --dry-run
```

The dry run queries each service's rename preview without issuing rename commands. Check the final summary for:

- `items: success=... failed=...` for each service
- `renames: needed=... renamed=0` and `retags: needed=... retagged=0`
- any `Failed refresh items`, `Failed rename items`, `Failed metadata-update items`, or `Service failure` lines
- `Would update metadata` lines for files whose embedded tags differ from Lidarr's metadata
- `Codec rename candidate` lines for existing paths containing `h264`, `x264`, or `H.264`; the proposed path should use the configured HEVC naming

The command exits non-zero after printing the summary if any service fails, a service aborts (its failed items reached `ARRSYNC_FAILURE_THRESHOLD`, default 10), or total item failures exceed the threshold. Sub-threshold item failures are tolerated (exit 0).

### Code Formatting

Format and lint code using [ruff](https://docs.astral.sh/ruff/):

```bash
cd src

# Format all Python files
uv run ruff format .

# Check formatting without making changes
uv run ruff format --check .

# Lint code
uv run ruff check .
```

## Usage

```bash
# Sync all services
arrsync all

# Sync individual services
arrsync sonarr
arrsync radarr
arrsync lidarr

# Preview mode
arrsync all --dry-run

# Verbose logging
arrsync all -v
```

## 1Password Setup

Create a 1Password item at `vaults/Secrets/items/arrsync-secrets` with the following fields:

| Field            | Description    |
| ---------------- | -------------- |
| `sonarr-api-key` | Sonarr API key |
| `radarr-api-key` | Radarr API key |
| `lidarr-api-key` | Lidarr API key |

API keys can be found in each application's Settings → General → Security.

## Schedule

Runs daily at 2 AM via CronJob.

## References

- **[Servarr Wiki](https://wiki.servarr.com/)** - \*arr application documentation
- **[uv](https://docs.astral.sh/uv/)** - Python dependency management
