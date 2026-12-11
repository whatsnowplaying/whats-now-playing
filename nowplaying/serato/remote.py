#!/usr/bin/env python3
"""
Serato Remote Handler

Shared async remote functionality for scraping Serato Live Playlists from serato.com.
Used by both serato3 (legacy) and serato (4+) plugins.

Remote mode always returns "newest" track - no mixmode logic needed.
"""

import contextlib
import logging
import math
import re
import time
import typing as t

import aiohttp
import lxml.html

# serato.com rate-limits the playlist page; Serato asks for 10s or slower
MIN_POLL_INTERVAL = 10.0
# slower than this and the overlay is too stale to be worth showing
MAX_POLL_INTERVAL = 60.0
# a 429 without a usable Retry-After holds off this many polling intervals
RATE_LIMIT_INTERVALS = 3
# longest 429 hold-off, so one bad header cannot blank a set
MAX_RATE_LIMIT_DELAY = 300.0


class SeratoRemoteHandler:
    """Shared async handler for Serato Live Playlists web scraping"""

    def __init__(self, url: str, poll_interval: float = 30.0):
        """Initialize remote handler

        Args:
            url: Serato Live Playlist URL (serato.com/playlists/...)
            poll_interval: Seconds between fetches, MIN_POLL_INTERVAL to MAX_POLL_INTERVAL
        """
        self.url = url
        # below MIN_POLL_INTERVAL, so the first set_poll_interval always applies
        self.poll_interval = 0.0
        self.set_poll_interval(poll_interval)
        self.next_fetch = 0.0

        self.network_failure_count = 0

        # Track extraction state to reduce log spam
        self.last_extracted_track: str | None = None
        self.last_extraction_method: str | None = None

        # Current track data
        self.current_track: dict[str, t.Any] = {}

    def set_poll_interval(self, poll_interval: float) -> None:
        """Apply a configured interval, kept between MIN_POLL_INTERVAL and MAX_POLL_INTERVAL"""
        if math.isfinite(poll_interval):
            interval = min(max(poll_interval, MIN_POLL_INTERVAL), MAX_POLL_INTERVAL)
        else:
            interval = MIN_POLL_INTERVAL
        if interval == self.poll_interval:
            return
        if interval != poll_interval:
            logging.info(
                "Serato Live Playlists interval %s is outside %s-%ss; using %ss",
                poll_interval,
                MIN_POLL_INTERVAL,
                MAX_POLL_INTERVAL,
                interval,
            )
        self.poll_interval = interval

    @staticmethod
    def validate_url(url: str) -> bool:
        """Validate that URL is a valid Serato Live Playlist URL"""
        if not url:
            return False

        # Check for expected serato.com playlist patterns
        valid_patterns = ["https://serato.com/playlists", "http://serato.com/playlists"]

        return any(pattern in url for pattern in valid_patterns) and len(url) >= 30

    async def get_current_track(self) -> dict[str, t.Any] | None:
        """Get the currently playing track from Live Playlists

        Callers poll far more often than serato.com allows, so between fetches
        this returns the last track found.

        Returns:
            dict with 'artist' and 'title' keys, or None if no track found
        """
        now = time.monotonic()
        if now < self.next_fetch:
            return self.current_track.copy() if self.current_track else None
        self.next_fetch = now + self.poll_interval

        page_text = await self._fetch_page()
        if not page_text:
            return None

        if track_text := self._extract_track_from_page(page_text):
            # Parse and store the track data
            self._parse_track_text(track_text)
            return self.current_track.copy() if self.current_track else None

        return None

    async def _fetch_page(self) -> str | None:
        """Fetch the page with network error handling"""
        try:
            timeout = aiohttp.ClientTimeout(total=5)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.get(self.url) as response:
                    if response.status == 429:
                        self._handle_rate_limit(response.headers.get("Retry-After"))
                        return None
                    # an error page is not a playlist; parsing it could invent a track
                    response.raise_for_status()
                    page_text = await response.text()

            self.network_failure_count = 0
            return page_text
        except Exception as error:  # pylint: disable=broad-exception-caught
            self._handle_network_failure(error)
            return None

    def _handle_rate_limit(self, retry_after: str | None) -> None:
        """Hold off after serato.com answers 429"""
        delay = self.poll_interval * RATE_LIMIT_INTERVALS
        # Retry-After may also be an HTTP date; the default covers that
        with contextlib.suppress(TypeError, ValueError):
            if math.isfinite(requested := float(retry_after)):
                delay = max(delay, requested)
        delay = min(delay, MAX_RATE_LIMIT_DELAY)
        self.next_fetch = time.monotonic() + delay
        logging.warning(
            "serato.com is rate limiting %s (Retry-After: %s); next try in %ds",
            self.url,
            retry_after,
            delay,
        )

    def _handle_network_failure(self, error: Exception) -> None:
        """Log a failed fetch; the polling interval already spaces out retries"""
        self.network_failure_count += 1

        # Reduce log spam: only log every 10th error after first few
        should_log = self.network_failure_count <= 3 or self.network_failure_count % 10 == 0

        if should_log:
            if self.network_failure_count == 1:
                logging.error("Cannot process %s: %s", self.url, error)
            else:
                logging.error(
                    "Cannot process %s: %s (failure #%d)",
                    self.url,
                    error,
                    self.network_failure_count,
                )

    def _extract_track_from_page(self, page_text: str) -> str | None:
        """Extract track information from the page"""
        try:
            tree = lxml.html.fromstring(page_text)
            # Try methods in order of reliability
            extraction_methods = [
                ("JavaScript+XPath", lambda: self._extract_by_js_id(page_text, tree)),
                ("Positional XPath", lambda: self._extract_by_position(tree)),
                ("Pattern matching", lambda: self._extract_by_pattern(tree)),
                ("Text search", lambda: self._extract_by_text_search(tree)),
            ]

            for method_name, method_func in extraction_methods:
                try:
                    if track_text := method_func():
                        # Only log when track or method changes to reduce spam
                        if (
                            track_text != self.last_extracted_track
                            or method_name != self.last_extraction_method
                        ):
                            logging.debug("Successfully extracted track using: %s", method_name)
                            self.last_extracted_track = track_text
                            self.last_extraction_method = method_name
                        return track_text
                except Exception as method_error:  # pylint: disable=broad-exception-caught
                    logging.debug("Method %s failed: %s", method_name, method_error)
                    continue
            return None
        except Exception as error:  # pylint: disable=broad-exception-caught
            logging.error("Cannot process %s: %s", self.url, error)
            return None

    def _extract_by_js_id(self, page_text: str, tree) -> str | None:
        """Extract track using JavaScript track ID (most robust)"""
        if not (track_id_match := re.search(r"end_track_id:\s*(\d+)", page_text)):
            return None
        current_track_id = track_id_match[1]
        track_xpath = (
            f'//div[@id="track_{current_track_id}"]//div[@class="playlist-trackname"]/text()'
        )
        if result := tree.xpath(track_xpath):
            track_text = result[0]
            if track_text != self.last_extracted_track:
                logging.debug("Method 1 success: JavaScript+XPath (track_%s)", current_track_id)
                self.last_extracted_track = track_text
            return track_text
        return None

    @staticmethod
    def _extract_by_position(tree) -> str | None:
        """Extract track using positional XPath (fallback)"""
        if result := tree.xpath('(//div[@class="playlist-trackname"]/text())[1]'):
            logging.debug("Method 2 success: Positional XPath")
            return result[0]
        return None

    @staticmethod
    def _extract_by_pattern(tree) -> str | None:
        """Extract track using text pattern matching (regex fallback)"""
        track_divs = tree.xpath('//div[contains(@class, "playlist-track")]')
        for track_div in track_divs[:3]:  # Check first 3 tracks
            text_content = track_div.text_content()
            # Look for "Artist - Title" pattern
            if (match := re.search(r"([^-\n]+)\s*-\s*([^-\n]+)", text_content)) and len(
                match[0].strip()
            ) > 10:  # Reasonable length
                result = match[0].strip()
                logging.debug("Method 3 success: Text pattern matching")
                return result
        return None

    @staticmethod
    def _extract_by_text_search(tree) -> str | None:
        """Extract track using fallback text search (last resort)"""
        all_text = tree.xpath('//text()[contains(., " - ")]')
        for text in all_text:
            cleaned = text.strip()
            if len(cleaned) > 10 and all(
                skip not in cleaned.lower() for skip in ["copyright", "serato", "playlist"]
            ):
                logging.debug("Method 4 success: Text fallback search")
                return cleaned
        return None

    def _parse_track_text(self, track_text: str) -> None:
        """Parse track text and store in current_track"""
        # Clean up the text (copied from serato3 logic)
        tdat = str(track_text).strip()
        for char in ["['", "']", "[]", "\\n", "\\t", '["', '"]']:
            tdat = tdat.replace(char, "")
        tdat = tdat.strip()

        if not tdat:
            self.current_track = {}
            return

        # Parse artist and title
        if " - " not in tdat:
            artist = None
            title = tdat.strip()
        else:
            # Split on ' - ' and hope artist/title doesn't have similar split
            artist, title = tdat.split(" - ", 1)

        # Clean up artist
        if not artist or artist == ".":
            artist = None
        else:
            artist = artist.strip()

        # Clean up title
        if not title or title == ".":
            title = None
        else:
            title = title.strip()

        # Store the results
        if title or artist:
            self.current_track = {}
            if artist:
                self.current_track["artist"] = artist
            if title:
                self.current_track["title"] = title
        else:
            self.current_track = {}
