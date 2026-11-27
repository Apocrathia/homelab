#!/usr/bin/env python3
"""
arrSync - Sync *arr application file metadata and naming.

This script triggers refresh and rename operations across Sonarr, Radarr, and Lidarr
to ensure filenames reflect current codec information after transcoding operations
(e.g., when tdarr re-encodes media to x265/HEVC).

The script:
1. Lists all items (series/movies/artists) from each *arr service
2. Refreshes metadata so renames see current file state: Sonarr/Radarr refresh each
   item in the loop, Lidarr triggers ONE bulk RefreshArtist ahead of the loop and
   waits for it (see LidarrClient)
3. For each item, triggers a rename command to update filenames according to naming scheme
4. Updates the metadata stored inside the files themselves (Lidarr only: ONE
   library-wide RetagArtist command after the rename loop, the API behind the
   UI's "Write Metadata Tags"). Sonarr/Radarr have no such command - they never
   write metadata into video files, and their database view of each file
   (codec, size) is already refreshed by step 2

This ensures that after transcoding, the *arr applications recognize the new codec
and don't attempt unnecessary "upgrades" due to outdated filename information.

API Versions:
- Sonarr: v3
- Radarr: v3
- Lidarr: v1
"""

import argparse
import logging
import os
import re
import sys
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import requests
from dotenv import load_dotenv

# Load .env file if it exists (for local development)
# The .env file should be in the same directory as this script (src/)
env_file = Path(__file__).parent / ".env"
if env_file.exists():
    load_dotenv(env_file)

# Configure logging with timestamp and level
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


@dataclass
class ArrConfig:
    """
    Configuration for an *arr service.

    Attributes:
        name: Human-readable service name (e.g., "Sonarr", "Radarr", "Lidarr")
        url: Base URL for the service (e.g., "http://sonarr.sonarr.svc.cluster.local")
        api_key: API key for authentication (from environment or 1Password secret)
        api_version: API version string (e.g., "v3" for Sonarr/Radarr, "v1" for Lidarr)
    """

    name: str
    url: str
    api_key: str
    api_version: str


@dataclass
class SyncResult:
    """Summary of one service sync."""

    service: str
    total_items: int = 0
    success_count: int = 0
    failed_refresh: list[str] = field(default_factory=list)
    failed_rename: list[str] = field(default_factory=list)
    renames_needed: int = 0
    renamed_count: int = 0
    # Library-wide retag outcome for services that write file metadata
    # (Lidarr): "completed" | "dry-run" | "incomplete" | "failed"; None when
    # the service has no file-metadata writing (Sonarr/Radarr).
    retag_status: str | None = None
    codec_candidates: int = 0
    service_error: str | None = None
    aborted: bool = False

    @property
    def failure_count(self) -> int:
        """Return the number of failed items."""
        return len(self.failed_refresh) + len(self.failed_rename)

    @property
    def succeeded(self) -> bool:
        """Return whether the service completed without failures."""
        return self.service_error is None and self.failure_count == 0


CODEC_STALE_PATTERN = re.compile(r"h264|x264|H\.264", re.IGNORECASE)

# Per-service failure budget: once a service accumulates this many failed
# items, its remaining items are skipped (run marked aborted) and the whole
# job exits 1. Sub-threshold item failures are tolerated (exit 0).
FAILURE_THRESHOLD = int(os.environ.get("ARRSYNC_FAILURE_THRESHOLD", "10"))


class ArrClient(ABC):
    """
    Base client for *arr applications.

    Provides common functionality for interacting with Sonarr, Radarr, and Lidarr APIs.
    Each service has slight differences in API endpoints and command formats, which are
    handled by concrete implementations.

    The client:
    - Manages HTTP session with API key authentication
    - Provides methods for listing items, refreshing, and renaming
    - Handles command execution and status polling
    - Supports dry-run mode for testing without making changes
    """

    # Whether sync_all() refreshes each item before renaming it (and waits
    # out the command-queue churn that refresh triggers). Services that
    # refresh in bulk instead of per item set this to False; see
    # LidarrClient for the why.
    refresh_before_rename: bool = True

    def __init__(self, config: ArrConfig, dry_run: bool = False):
        """
        Initialize the *arr client.

        Args:
            config: Service configuration (URL, API key, version)
            dry_run: If True, log actions without executing API calls
        """
        self.config = config
        self.dry_run = dry_run
        # Create persistent session for connection pooling
        self.session = requests.Session()
        # All *arr APIs use X-Api-Key header for authentication
        self.session.headers.update({"X-Api-Key": config.api_key})

    def _get(self, endpoint: str) -> Any:
        """
        Make a GET request to the API.

        Args:
            endpoint: API endpoint path (e.g., "series", "movie", "artist")
                    The base URL and API version are prepended automatically.

        Returns:
            Parsed JSON response from the API

        Raises:
            requests.HTTPError: If the API request fails
            ValueError: If response is not valid JSON
        """
        url = f"{self.config.url}/api/{self.config.api_version}/{endpoint}"
        logger.debug(f"GET {url}")
        response = self.session.get(url, timeout=30)
        response.raise_for_status()
        return response.json()

    def _post_command(self, command: dict[str, Any]) -> dict[str, Any] | None:
        """
        Post a command to the API.

        *arr applications use a command-based API where operations like refresh/rename
        are submitted as commands that execute asynchronously. This method submits
        the command and returns the command status object.

        Args:
            command: Command dictionary with "name" and service-specific parameters
                    (e.g., {"name": "RefreshSeries", "seriesIds": [123]})

        Returns:
            Command status object with "id" and other metadata, None in dry-run mode,
            or None if the API request fails (error is logged)
        """
        if self.dry_run:
            logger.info(f"[DRY-RUN] Would send command: {command}")
            return None

        url = f"{self.config.url}/api/{self.config.api_version}/command"
        logger.debug(f"POST {url}: {command}")
        try:
            response = self.session.post(url, json=command, timeout=30)
            response.raise_for_status()
            return response.json()
        except requests.HTTPError as e:
            logger.error(f"[{self.config.name}] API request failed: {e}")
            if e.response is not None:
                logger.error(f"[{self.config.name}] Response status: {e.response.status_code}")
                try:
                    logger.error(f"[{self.config.name}] Response body: {e.response.text}")
                except Exception:
                    pass
            return None
        except requests.RequestException as e:
            logger.error(f"[{self.config.name}] Request error: {e}")
            return None

    def _wait_for_command(self, command_id: int, timeout: int = 300) -> bool:
        """
        Wait for an asynchronous command to complete.

        *arr commands execute asynchronously. This method polls the command status
        until it completes, fails, or times out.

        Args:
            command_id: ID of the command to monitor (from _post_command response)
            timeout: Maximum time to wait in seconds (default: 5 minutes)

        Returns:
            True if command completed successfully, False if it failed or timed out
        """
        if self.dry_run:
            return True

        start_time = time.time()
        # Poll every 2 seconds until command completes or timeout
        while time.time() - start_time < timeout:
            status = self._get(f"command/{command_id}")
            state = status.get("status", "unknown")

            if state == "completed":
                return True
            elif state in ("failed", "aborted"):
                error_msg = status.get("message", "Unknown error")
                exception = status.get("exception", "")
                if exception:
                    # Extract the main error message from exception (first line)
                    exception_lines = exception.split("\n")
                    if exception_lines:
                        error_msg = f"{error_msg}: {exception_lines[0]}"
                logger.error(f"Command {command_id} {state}: {error_msg}")
                return False

            time.sleep(2)

        logger.error(f"Command {command_id} timed out after {timeout}s")
        # The timeout only stops arrsync from waiting; the command stays
        # queued server-side and would execute hours later, on file IDs
        # that library churn has since invalidated. Remove it from the queue.
        if self._cancel_command(command_id):
            logger.info(f"Command {command_id} removed from the queue after timeout")
        else:
            logger.warning(f"Command {command_id} could not be removed; it may still execute later")
        return False

    def _cancel_command(self, command_id: int) -> bool:
        """
        Remove a command from the *arr command queue (DELETE /command/{id}).

        Used after a client-side wait timeout: the command may still sit in
        the server's queue (queued or started). A queued rename left behind
        executes hours later, after library churn has invalidated the file
        IDs it carries, and fails server-side. Best effort: a command that
        already completed cannot be removed and a failed DELETE is logged,
        not raised; the caller has already counted the item as failed.

        Args:
            command_id: ID of the command to remove

        Returns:
            True if the queue accepted the removal, False otherwise
        """
        if self.dry_run:
            return True

        url = f"{self.config.url}/api/{self.config.api_version}/command/{command_id}"
        logger.debug(f"DELETE {url}")
        try:
            response = self.session.delete(url, timeout=30)
            response.raise_for_status()
            return True
        except requests.RequestException as e:
            logger.warning(f"[{self.config.name}] Failed to cancel command {command_id}: {e}")
            return False

    def _wait_for_idle(self, timeout: int = 60) -> bool:
        """
        Wait for the command queue to be idle (no running/queued commands).

        Some *arr applications (particularly Lidarr) may have background tasks
        that continue after a command reports as complete. This method polls
        the command queue until all commands have finished processing.

        Args:
            timeout: Maximum time to wait in seconds (default: 60 seconds)

        Returns:
            True if queue is idle, False if timeout reached
        """
        if self.dry_run:
            return True

        start_time = time.time()
        while time.time() - start_time < timeout:
            try:
                commands = self._get("command")
                active = [c for c in commands if c.get("status") in ("started", "queued")]
                if not active:
                    return True
                logger.debug(f"[{self.config.name}] Waiting for {len(active)} commands to complete")
            except Exception as e:
                logger.warning(f"[{self.config.name}] Error checking command queue: {e}")

            time.sleep(2)

        logger.warning(f"[{self.config.name}] Timed out waiting for command queue to idle")
        return False

    def _bulk_refresh_library(self) -> bool:
        """
        Refresh the whole library once, ahead of the rename pass.

        sync_all() calls this before the per-item loop. The base implementation is a
        no-op: services that refresh per item (Sonarr/Radarr, via refresh_before_rename)
        don't bulk refresh. Lidarr overrides it - its per-artist refresh starves
        renames, so it refreshes everything with ONE bulk command instead.

        Returns:
            True if the library is ready for the rename pass (refresh completed, or
            nothing to do), False if the refresh failed or timed out (the command is
            cancelled inside the wait; the caller degrades the pass to rename-only)
        """
        return True

    def _retag_library(self, item_ids: list[int]) -> str | None:
        """
        Rewrite the metadata stored inside every file of the library.

        Base no-op returning None: services whose API cannot write metadata
        into the files themselves (Sonarr/Radarr - no such command exists).
        Lidarr overrides this with one library-wide RetagArtist.
        """
        return None

    @abstractmethod
    def list_items(self) -> list[dict[str, Any]]:
        """
        List all items from the service.

        Returns:
            List of item dictionaries, each containing at least an "id" field
        """
        pass

    @abstractmethod
    def refresh_item(self, item_id: int) -> bool:
        """
        Refresh a single item's metadata and rescan files.

        This triggers the service to:
        - Fetch updated metadata from the source (TVDB/TMDB/MusicBrainz)
        - Rescan the item's directory to detect file changes
        - Update internal database with current file information

        Args:
            item_id: ID of the item to refresh

        Returns:
            True if refresh completed successfully, False otherwise
        """
        pass

    @abstractmethod
    def rename_item(self, item_id: int, previews: list[dict[str, Any]]) -> bool:
        """
        Rename files for a single item according to the configured naming scheme.

        This ensures filenames reflect current metadata and codec information.
        After transcoding, this is critical to prevent the service from thinking
        files need to be "upgraded" when they already have the desired codec.

        Args:
            item_id: ID of the item whose files should be renamed
            previews: Rename preview entries for the item (from get_rename_previews);
                    services whose rename command needs explicit file IDs take
                    them from here

        Returns:
            True if rename completed successfully, False otherwise
        """
        pass

    @abstractmethod
    def get_rename_previews(self, item_id: int) -> list[dict[str, Any]]:
        """List files that need renaming for an item."""
        pass

    def sync_all(self) -> SyncResult:
        """
        Refresh and rename all items in the service.

        This is the main sync operation. It:
        1. Lists all items
        2. For each item, refreshes metadata and rescans files
           (rename-only services skip this - see refresh_before_rename)
        3. For each item, renames files to match current naming scheme
        4. Rewrites the metadata stored inside the files, library-wide, after
           the rename loop (Lidarr only - see _retag_library)

        The operation continues on failure - if any item fails to refresh or rename,
        the failure is logged and processing continues with the next item. This ensures
        the entire library is processed even when individual items have issues (e.g.,
        database/filesystem mismatches in Lidarr). Once a service's failure count
        reaches FAILURE_THRESHOLD, its remaining items are skipped and the
        run is marked aborted.

        Returns:
            Counts and failures for the completed service run
        """
        items = self.list_items()
        logger.info(f"[{self.config.name}] Found {len(items)} items to process")

        result = SyncResult(service=self.config.name, total_items=len(items))

        # One bounded wait for the queue to settle before the pass starts.
        # A busy queue must not skip the pass: overnight background load
        # (Lidarr RSS syncs, download refreshes, import churn) can keep the
        # queue busy for hours, and skipping would silently stop renames
        # for the whole churn window. Proceed loudly; each rename is still
        # awaited (and cancelled on timeout) individually.
        if not self._wait_for_idle(timeout=120):
            logger.warning(
                f"[{self.config.name}] Command queue still busy after 120s; "
                "starting the pass anyway (renames may time out and be cancelled)"
            )

        # One library-wide refresh ahead of the rename pass, so renames run against
        # fresh metadata. Lidarr refreshes the whole library here with a single bulk
        # command (one full-root scan) instead of the per-artist refreshes that
        # starved renames; services that refresh per item (Sonarr/Radarr) skip the
        # bulk phase entirely. A failed or timed-out bulk refresh is a logged
        # degradation, not an abort: the stuck command is cancelled inside the wait
        # and the rename pass still runs, on existing metadata.
        if not self._bulk_refresh_library():
            logger.error(
                f"[{self.config.name}] Bulk refresh failed or timed out; "
                "falling back to rename-only (renames run on existing metadata)"
            )

        for item in items:
            if result.failure_count >= FAILURE_THRESHOLD:
                logger.error(
                    f"[{self.config.name}] Failure threshold ({FAILURE_THRESHOLD}) reached; "
                    f"aborting the remaining items"
                )
                result.aborted = True
                break
            item_id = item["id"]
            item_name = self._get_item_name(item)
            logger.info(f"[{self.config.name}] Processing: {item_name} (ID: {item_id})")

            # Refresh first to ensure metadata is up-to-date, then let the
            # queue settle before renaming. Bulk-refresh services
            # (refresh_before_rename=False, currently Lidarr) skip this whole
            # phase: their library-wide refresh already ran in
            # _bulk_refresh_library above.
            if self.refresh_before_rename:
                try:
                    refreshed = self.refresh_item(item_id)
                except Exception as e:
                    logger.error(f"[{self.config.name}] Refresh error for {item_name}: {e}")
                    refreshed = False
                if not refreshed:
                    logger.error(f"[{self.config.name}] Failed to refresh: {item_name}")
                    result.failed_refresh.append(item_name)
                    continue

                # Wait for command queue to be idle before renaming
                # This ensures any background tasks triggered by refresh have completed.
                # Non-fatal on timeout: background commands (RSS syncs, release
                # searches) can keep the queue permanently busy, so a busy queue must
                # not fail the item. Proceed with a warning; the rename command itself
                # is still awaited via _wait_for_command.
                if not self._wait_for_idle():
                    logger.warning(
                        f"[{self.config.name}] Command queue not idle; proceeding to rename anyway: {item_name}"
                    )

            try:
                previews = self.get_rename_previews(item_id)
            except Exception as e:
                logger.error(f"[{self.config.name}] Rename preview failed for {item_name}: {e}")
                result.failed_rename.append(item_name)
                continue

            result.renames_needed += len(previews)
            for preview in previews:
                existing_path = preview.get("existingPath", "unknown")
                new_path = preview.get("newPath", "unknown")
                if self.dry_run:
                    logger.info(f"[{self.config.name}] [DRY-RUN] Would rename: {existing_path} -> {new_path}")
                if CODEC_STALE_PATTERN.search(existing_path):
                    result.codec_candidates += 1
                    if self.dry_run:
                        logger.info(
                            f"[{self.config.name}] [DRY-RUN] Codec rename candidate: {existing_path} -> {new_path}"
                        )

            if previews:
                # Then rename to reflect current state
                try:
                    renamed = self.rename_item(item_id, previews)
                except Exception as e:
                    logger.error(f"[{self.config.name}] Rename error for {item_name}: {e}")
                    renamed = False
                if not renamed:
                    logger.error(f"[{self.config.name}] Failed to rename: {item_name}")
                    result.failed_rename.append(item_name)
                    continue

                if not self.dry_run:
                    result.renamed_count += len(previews)

            result.success_count += 1

        # Rewrite the metadata stored inside the files themselves, library-wide,
        # as ONE command after the rename loop (Lidarr only - Sonarr/Radarr have
        # no command that writes metadata into media files). Bulk, not per
        # artist: the per-artist /retag preview re-reads every file's tags over
        # SMB just to count diffs (2026-11-25 run: the ten biggest catalogs alone
        # blew the 30s HTTP read timeout, and those item failures tripped the
        # threshold abort at artist 93, leaving half the library untouched),
        # while RetagArtist diffs server-side and writes only files whose tags
        # changed. Fired after the renames so tag writes hit settled paths, and
        # also when the loop aborted early: artist IDs are stable, so the one
        # command covers the skipped tail too.
        retag_status = self._retag_library([item["id"] for item in items])
        if retag_status is not None:
            result.retag_status = retag_status
            if retag_status not in ("completed", "dry-run"):
                logger.error(
                    f"[{self.config.name}] Library retag {retag_status}; files with stale tags will be retried next run"
                )

        return result

    @abstractmethod
    def _get_item_name(self, item: dict[str, Any]) -> str:
        """
        Extract the display name from an item dictionary.

        Used for logging and error messages. Each service uses different field names
        for the item title/name.

        Args:
            item: Item dictionary from the API

        Returns:
            Human-readable name of the item
        """
        pass


class SonarrClient(ArrClient):
    """
    Client for Sonarr API (TV show management).

    Sonarr uses API v3. Endpoints:
    - GET /api/v3/series - List all series
    - POST /api/v3/command - Execute commands (RefreshSeries, RenameSeries)
    """

    def __init__(self, url: str, api_key: str, dry_run: bool = False):
        """
        Initialize Sonarr client.

        Args:
            url: Sonarr base URL (defaults to cluster internal service)
            api_key: Sonarr API key from Settings → General → Security
            dry_run: Enable dry-run mode
        """
        config = ArrConfig(name="Sonarr", url=url, api_key=api_key, api_version="v3")
        super().__init__(config, dry_run)

    def list_items(self) -> list[dict[str, Any]]:
        """List all TV series in Sonarr."""
        return self._get("series")

    def refresh_item(self, item_id: int) -> bool:
        """
        Refresh a TV series.

        Command: RefreshSeries
        - Updates series metadata from TVDB
        - Rescans series directory for file changes
        - Updates episode file information
        """
        command = {"name": "RefreshSeries", "seriesIds": [item_id]}
        result = self._post_command(command)
        if result is None:
            return self.dry_run  # True if dry-run, False if API error
        return self._wait_for_command(result["id"])

    def rename_item(self, item_id: int, previews: list[dict[str, Any]]) -> bool:
        """
        Rename all episode files for a series.

        Command: RenameSeries
        - Renames all episode files according to configured naming scheme
        - Updates paths if necessary

        Note: previews is unused; RenameSeries takes series IDs and the
        server renames only the files that need it.
        """
        command = {"name": "RenameSeries", "seriesIds": [item_id]}
        result = self._post_command(command)
        if result is None:
            return self.dry_run  # True if dry-run, False if API error
        return self._wait_for_command(result["id"])

    def get_rename_previews(self, item_id: int) -> list[dict[str, Any]]:
        """List episode files that Sonarr would rename."""
        return self._get(f"rename?seriesId={item_id}")

    def _get_item_name(self, item: dict[str, Any]) -> str:
        """Extract series title from Sonarr series object."""
        return item.get("title", "Unknown")


class RadarrClient(ArrClient):
    """
    Client for Radarr API (movie management).

    Radarr uses API v3. Endpoints:
    - GET /api/v3/movie - List all movies
    - POST /api/v3/command - Execute commands (RefreshMovie, RenameMovie)
    """

    def __init__(self, url: str, api_key: str, dry_run: bool = False):
        """
        Initialize Radarr client.

        Args:
            url: Radarr base URL (defaults to cluster internal service)
            api_key: Radarr API key from Settings → General → Security
            dry_run: Enable dry-run mode
        """
        config = ArrConfig(name="Radarr", url=url, api_key=api_key, api_version="v3")
        super().__init__(config, dry_run)

    def list_items(self) -> list[dict[str, Any]]:
        """List all movies in Radarr."""
        return self._get("movie")

    def refresh_item(self, item_id: int) -> bool:
        """
        Refresh a movie.

        Command: RefreshMovie
        - Updates movie metadata from TMDB
        - Rescans movie directory for file changes
        - Updates file information
        """
        command = {"name": "RefreshMovie", "movieIds": [item_id]}
        result = self._post_command(command)
        if result is None:
            return self.dry_run  # True if dry-run, False if API error
        return self._wait_for_command(result["id"])

    def rename_item(self, item_id: int, previews: list[dict[str, Any]]) -> bool:
        """
        Rename all files for a movie.

        Command: RenameMovie
        - Renames movie files according to configured naming scheme
        - Updates paths if necessary

        Note: previews is unused; RenameMovie takes movie IDs and the
        server renames only the files that need it.
        """
        command = {"name": "RenameMovie", "movieIds": [item_id]}
        result = self._post_command(command)
        if result is None:
            return self.dry_run  # True if dry-run, False if API error
        return self._wait_for_command(result["id"])

    def get_rename_previews(self, item_id: int) -> list[dict[str, Any]]:
        """List movie files that Radarr would rename."""
        return self._get(f"rename?movieId={item_id}")

    def _get_item_name(self, item: dict[str, Any]) -> str:
        """Extract movie title from Radarr movie object."""
        return item.get("title", "Unknown")


class LidarrClient(ArrClient):
    """
    Client for Lidarr API (music management).

    Lidarr uses API v1 (different from Sonarr/Radarr v3). Endpoints:
    - GET /api/v1/artist - List all artists
    - GET /api/v1/rename - Preview renames for an artist
    - POST /api/v1/command - Execute commands (RefreshArtist, RenameFiles, RetagArtist)

    Note: Lidarr command format differs - RefreshArtist uses "artistId" (singular)
    for one artist, or omits it to refresh every artist (the bulk form
    _bulk_refresh_library uses), RenameFiles takes explicit track file IDs
    ("files") sourced from the rename preview, and RetagArtist takes "artistIds"
    for the library-wide metadata write after the rename loop.
    """

    # No per-item refresh in the rename loop: every Lidarr RefreshArtist queues a
    # RescanFoldersCommand over ALL root folders (RefreshArtistService.RescanArtists),
    # and the single /music root sits on SMB (~25-35 min per scan under load).
    # Lidarr's CommandQueue blocks every RequiresDiskAccess command while any disk
    # command runs, so a per-artist refresh starves all renames behind a growing
    # rescan backlog (2026-11-22 run: 0 renames executed, 10/10 starved
    # (needed=64, renamed=0)). Instead, _bulk_refresh_library() runs ONE bulk
    # RefreshArtist (no artistId = every artist, one full-root scan) ahead of the
    # loop and waits it out; renames then run per artist with no refresh of their own.
    refresh_before_rename = False

    def __init__(self, url: str, api_key: str, dry_run: bool = False):
        """
        Initialize Lidarr client.

        Args:
            url: Lidarr base URL (defaults to cluster internal service)
            api_key: Lidarr API key from Settings → General → Security
            dry_run: Enable dry-run mode
        """
        config = ArrConfig(name="Lidarr", url=url, api_key=api_key, api_version="v1")
        super().__init__(config, dry_run)

    def list_items(self) -> list[dict[str, Any]]:
        """List all artists in Lidarr."""
        return self._get("artist")

    def refresh_item(self, item_id: int) -> bool:
        """
        Refresh an artist.

        Command: RefreshArtist
        - Updates artist metadata from MusicBrainz
        - Rescans artist directory for file changes
        - Updates album and track file information

        Note: Lidarr uses "artistId" (singular) unlike Sonarr/Radarr which use plural.
        """
        command = {"name": "RefreshArtist", "artistId": item_id}
        result = self._post_command(command)
        if result is None:
            return self.dry_run  # True if dry-run, False if API error
        return self._wait_for_command(result["id"])

    # Budget for the one bulk RefreshArtist ahead of the rename pass: a single
    # full-root SMB scan takes ~4-5 min unloaded, ~25-35 min under load, so 45 min
    # covers the loaded case with headroom. On timeout the refresh is cancelled
    # and the pass degrades to rename-only.
    BULK_REFRESH_TIMEOUT = 45 * 60

    def _bulk_refresh_library(self) -> bool:
        """
        Trigger ONE bulk RefreshArtist and wait it out.

        Command: RefreshArtist with no artistId refreshes EVERY artist (MusicBrainz
        metadata + folder rescan) as a single command - one full-root scan of the
        SMB-mounted /music root, instead of the per-artist refreshes that each
        queued their own full-root rescan and starved renames behind Lidarr's
        RequiresDiskAccess lock.

        Returns:
            True if the refresh completed, False if it failed or timed out (the
            timed-out command is cancelled by _wait_for_command; the caller falls
            back to rename-only)
        """
        command = {"name": "RefreshArtist"}
        result = self._post_command(command)
        if result is None:
            return self.dry_run  # True if dry-run, False if API error
        return self._wait_for_command(result["id"], timeout=self.BULK_REFRESH_TIMEOUT)

    def _submit_files_command(self, command_name: str, item_id: int, previews: list[dict[str, Any]]) -> bool:
        """
        Post a track-file command (RenameFiles) for one artist.

        The command requires files (track file IDs) and artistId. Only the
        preview's trackFileIds are submitted, not every track file for the
        artist: the payload covers exactly the files that need renaming, and
        the shorter ID list shrinks the window where library churn (imports,
        disk scans) can invalidate IDs before a starved queued command
        finally executes.
        """
        track_file_ids = [preview["trackFileId"] for preview in previews if "trackFileId" in preview]
        if not track_file_ids:
            logger.debug(f"[{self.config.name}] No track file IDs in {command_name} preview for artist {item_id}")
            return True  # Nothing the preview wants touched, consider it successful

        command = {"name": command_name, "files": track_file_ids, "artistId": item_id}
        result = self._post_command(command)
        if result is None:
            return self.dry_run  # True if dry-run, False if API error
        return self._wait_for_command(result["id"])

    def rename_item(self, item_id: int, previews: list[dict[str, Any]]) -> bool:
        """
        Rename the track files the rename preview marked as needing it.

        Command: RenameFiles
        - Renames track files according to configured naming scheme
        - Updates paths if necessary
        """
        return self._submit_files_command("RenameFiles", item_id, previews)

    # Budget for the one library-wide RetagArtist after the rename loop: the
    # 2026-11-26 manual remediation retagged 89 artists over the SMB root in
    # double-digit minutes (read + write per file); a cold full-library run is
    # slower, so 60 min covers it with headroom. Env-tunable for calibration
    # without a code change. On timeout the command is cancelled and the pass
    # degrades loudly (no item failures); the next run retries, since RetagArtist
    # only writes files whose tags differ.
    RETAG_TIMEOUT = int(os.environ.get("ARRSYNC_RETAG_TIMEOUT", "3600"))

    def _retag_library(self, item_ids: list[int]) -> str | None:
        """
        Trigger ONE library-wide RetagArtist and wait it out.

        Command: RetagArtist with every artist ID - Lidarr diffs each file's
        tags against its metadata server-side and writes only files that
        changed, so the command is idempotent across runs and needs no preview
        round-trip: the /retag preview re-reads every file's tags over SMB just
        to count diffs, which blew the 30s HTTP timeout on the biggest
        catalogs.

        Returns:
            "completed" if the retag finished, "dry-run" when nothing was sent,
            "failed" if the command could not be submitted, "incomplete" if it
            timed out (the timed-out command is cancelled inside the wait; the
            next run retries), or None when there is nothing to retag.
        """
        if not item_ids:
            return None
        command = {"name": "RetagArtist", "artistIds": item_ids}
        result = self._post_command(command)
        if result is None:
            return "dry-run" if self.dry_run else "failed"
        if self._wait_for_command(result["id"], timeout=self.RETAG_TIMEOUT):
            return "completed"
        return "incomplete"

    def get_rename_previews(self, item_id: int) -> list[dict[str, Any]]:
        """List track files that Lidarr would rename."""
        return self._get(f"rename?artistId={item_id}")

    def _get_item_name(self, item: dict[str, Any]) -> str:
        """Extract artist name from Lidarr artist object."""
        return item.get("artistName", "Unknown")


def get_env_or_fail(key: str) -> str:
    """
    Get an environment variable or exit with error.

    Used for required configuration like API keys. The script will not proceed
    without these values, so we fail fast with a clear error message.

    Args:
        key: Environment variable name

    Returns:
        Environment variable value

    Raises:
        ValueError: If the environment variable is not set
    """
    value = os.environ.get(key)
    if not value:
        raise ValueError(f"Required environment variable {key} is not set")
    return value


def run_sonarr(dry_run: bool) -> SyncResult:
    """
    Run sync operation for Sonarr.

    Args:
        dry_run: If True, preview actions without executing

    Returns:
        Sonarr sync result
    """
    # Default to cluster internal service URL if not specified
    url = os.environ.get("SONARR_URL", "http://sonarr.sonarr.svc.cluster.local")
    api_key = get_env_or_fail("SONARR_API_KEY")
    client = SonarrClient(url, api_key, dry_run)
    return client.sync_all()


def run_radarr(dry_run: bool) -> SyncResult:
    """
    Run sync operation for Radarr.

    Args:
        dry_run: If True, preview actions without executing

    Returns:
        Radarr sync result
    """
    # Default to cluster internal service URL if not specified
    url = os.environ.get("RADARR_URL", "http://radarr.radarr.svc.cluster.local")
    api_key = get_env_or_fail("RADARR_API_KEY")
    client = RadarrClient(url, api_key, dry_run)
    return client.sync_all()


def run_lidarr(dry_run: bool) -> SyncResult:
    """
    Run sync operation for Lidarr.

    Args:
        dry_run: If True, preview actions without executing

    Returns:
        Lidarr sync result
    """
    # Default to cluster internal service URL if not specified
    url = os.environ.get("LIDARR_URL", "http://lidarr.lidarr.svc.cluster.local")
    api_key = get_env_or_fail("LIDARR_API_KEY")
    client = LidarrClient(url, api_key, dry_run)
    return client.sync_all()


def print_summary(results: list[SyncResult]) -> None:
    """Log one end-of-run summary for all attempted services."""
    logger.info("=== arrSync end summary ===")
    for result in results:
        logger.info(
            f"[{result.service}] items: success={result.success_count} failed={result.failure_count}; "
            f"renames: needed={result.renames_needed} renamed={result.renamed_count}; "
            f"codec rename candidates={result.codec_candidates}"
        )
        if result.retag_status:
            logger.info(f"[{result.service}] retag: {result.retag_status}")
        if result.failed_refresh:
            logger.warning(f"[{result.service}] Failed refresh items: {', '.join(result.failed_refresh)}")
        if result.failed_rename:
            logger.warning(f"[{result.service}] Failed rename items: {', '.join(result.failed_rename)}")
        if result.service_error:
            logger.error(f"[{result.service}] Service failure: {result.service_error}")
        if result.aborted:
            logger.error(f"[{result.service}] Aborted: failure threshold ({FAILURE_THRESHOLD}) exceeded")


def main() -> int:
    """
    Main entry point for the script.

    Parses command-line arguments and executes the appropriate sync operations.
    Supports syncing individual services or all services at once.

    Returns:
        0 on success, 1 on failure (for use as exit code)
    """
    parser = argparse.ArgumentParser(
        description="Sync *arr application file metadata and naming",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    arrsync sonarr           Sync all Sonarr series
    arrsync radarr           Sync all Radarr movies
    arrsync lidarr           Sync all Lidarr artists
    arrsync all              Sync all services
    arrsync all --dry-run    Preview what would be synced

Environment Variables:
    SONARR_URL       Sonarr base URL (default: http://sonarr.example.com)
    SONARR_API_KEY   Sonarr API key (required for sonarr/all)
    RADARR_URL       Radarr base URL (default: http://radarr.example.com)
    RADARR_API_KEY   Radarr API key (required for radarr/all)
    LIDARR_URL       Lidarr base URL (default: http://lidarr.example.com)
    LIDARR_API_KEY   Lidarr API key (required for lidarr/all)
    ARRSYNC_FAILURE_THRESHOLD  Per-service failure budget before the run aborts (default: 10)
    ARRSYNC_RETAG_TIMEOUT      Seconds to wait for the Lidarr library-wide RetagArtist (default: 3600)
        """,
    )
    parser.add_argument(
        "service",
        choices=["sonarr", "radarr", "lidarr", "all"],
        help="Service to sync (or 'all' for all services)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview actions without making changes",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Enable verbose (DEBUG) logging",
    )

    args = parser.parse_args()

    # Enable debug logging if requested
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    if args.dry_run:
        logger.info("Running in dry-run mode - no changes will be made")

    # Map service names to their runner functions
    services = {
        "sonarr": run_sonarr,
        "radarr": run_radarr,
        "lidarr": run_lidarr,
    }

    selected_services = services.items() if args.service == "all" else [(args.service, services[args.service])]
    results: list[SyncResult] = []
    for name, runner in selected_services:
        logger.info(f"Starting sync for {name}")
        try:
            results.append(runner(args.dry_run))
        except Exception as e:
            logger.error(f"Sync failed for {name}: {e}")
            results.append(SyncResult(service=name.title(), service_error=str(e)))

    print_summary(results)
    total_failures = sum(result.failure_count for result in results)
    hard_fail = any(result.service_error or result.aborted for result in results)
    if hard_fail or total_failures > FAILURE_THRESHOLD:
        logger.error("Sync completed with failures")
        return 1
    if total_failures:
        logger.info(f"Tolerating {total_failures} item failures (threshold: {FAILURE_THRESHOLD})")

    logger.info("Sync completed successfully")
    return 0


if __name__ == "__main__":
    sys.exit(main())
