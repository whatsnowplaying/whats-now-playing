#!/usr/bin/env python3
"""support for last.fm artist metadata"""

import asyncio
import json
import logging
import re
import urllib.parse
from typing import TYPE_CHECKING, Any

import aiohttp

import nowplaying.apicache
import nowplaying.artistextras
import nowplaying.config
import nowplaying.utils
from nowplaying.types import TrackMetadata

if TYPE_CHECKING:
    from PySide6.QtCore import QSettings  # pylint: disable=no-name-in-module
    from PySide6.QtWidgets import QWidget


def _well_formed(data: Any) -> bool:
    """True if every field this plugin reads has the type it expects"""
    if not isinstance(data, dict):
        return False
    if (artist := data.get("artist")) is not None:
        if not isinstance(artist, dict) or not isinstance(artist.get("url") or "", str):
            return False
        bio = artist.get("bio")
        if bio is not None and (
            not isinstance(bio, dict) or not isinstance(bio.get("content") or "", str)
        ):
            return False
    if (album := data.get("album")) is not None:
        if not isinstance(album, dict) or not isinstance(images := album.get("image") or [], list):
            return False
        if not all(isinstance(i, dict) and isinstance(i.get("#text") or "", str) for i in images):
            return False
    return True


class Plugin(nowplaying.artistextras.ArtistExtrasPlugin):
    """handler for Last.fm"""

    API_URL = "https://ws.audioscrobbler.com/2.0/"
    # Last.fm error 33: key owner lacks a Pro subscription (enforced from 2026-12-01)
    PRO_REQUIRED_ERROR = 33

    def __init__(
        self, config: nowplaying.config.ConfigFile | None = None, qsettings: "QSettings" = None
    ):
        super().__init__(config=config, qsettings=qsettings)
        self.displayname: str = "Last.fm"
        self.priority: int = 60

    @classmethod
    def _is_pro_required(cls, content: bytes) -> bool:
        """True if a Last.fm error body is the Pro-subscription rejection."""
        try:
            data = json.loads(content)
        except (ValueError, RecursionError):
            return False
        return isinstance(data, dict) and data.get("error") == cls.PRO_REQUIRED_ERROR

    @classmethod
    async def _log_if_pro_required(cls, response: aiohttp.ClientResponse) -> bool:
        """Log the Pro warning and return True if the response is that rejection."""
        if response.status != 403 or not cls._is_pro_required(await response.read()):
            return False
        logging.warning(
            "Last.fm rejected the API key: its owner needs an active Last.fm Pro"
            " subscription. New Last.fm lookups fail until it has one."
        )
        return True

    async def _fetch_album_async(  # pylint: disable=too-many-return-statements
        self, apikey: str, artist: str, album: str, album_mbid: str | None = None
    ) -> dict | None:
        """Fetch album.getinfo from Last.fm API"""
        if album_mbid:
            url = (
                f"{self.API_URL}?method=album.getinfo"
                f"&mbid={urllib.parse.quote(album_mbid)}"
                f"&api_key={apikey}"
                f"&format=json&autocorrect=1"
            )
        else:
            url = (
                f"{self.API_URL}?method=album.getinfo"
                f"&artist={urllib.parse.quote(artist)}"
                f"&album={urllib.parse.quote(album)}"
                f"&api_key={apikey}"
                f"&format=json&autocorrect=1"
            )
        delay = self.calculate_delay()
        try:
            connector = nowplaying.utils.create_http_connector()
            async with aiohttp.ClientSession(connector=connector) as session:
                async with session.get(
                    url,
                    timeout=aiohttp.ClientTimeout(total=delay),
                ) as response:
                    # not cached, so an upgraded key works from the next track
                    if await self._log_if_pro_required(response):
                        return None
                    if response.status != 200:
                        logging.warning(
                            "Last.fm album HTTP error %s for %s/%s", response.status, artist, album
                        )
                        return None
                    data = await response.json()
                    if not _well_formed(data):
                        # None, not {}, so the bad reply is not cached
                        logging.warning("Last.fm sent a malformed reply for %s/%s", artist, album)
                        return None
                    if "error" in data:
                        logging.debug(
                            "Last.fm album: %s for %s/%s", data.get("message"), artist, album
                        )
                        return None
                    return data
        except (asyncio.TimeoutError, aiohttp.ClientError):
            logging.error("Last.fm album fetch hit timeout for %s/%s", artist, album)
            return None
        except Exception:  # pragma: no cover pylint: disable=broad-except
            logging.exception("Last.fm album fetch hit unexpected error for %s/%s", artist, album)
            return None

    async def _fetch_async(  # pylint: disable=too-many-return-statements
        self, apikey: str, artist: str, mbid: str | None = None, lang: str = "en"
    ) -> dict | None:
        """Fetch artist.getinfo from Last.fm API"""
        if mbid:
            url = (
                f"{self.API_URL}?method=artist.getinfo"
                f"&mbid={urllib.parse.quote(mbid)}"
                f"&api_key={apikey}"
                f"&format=json&autocorrect=1"
                f"&lang={lang}"
            )
        else:
            url = (
                f"{self.API_URL}?method=artist.getinfo"
                f"&artist={urllib.parse.quote(artist)}"
                f"&api_key={apikey}"
                f"&format=json&autocorrect=1"
                f"&lang={lang}"
            )
        delay = self.calculate_delay()
        try:
            connector = nowplaying.utils.create_http_connector()
            async with aiohttp.ClientSession(connector=connector) as session:
                async with session.get(
                    url,
                    timeout=aiohttp.ClientTimeout(total=delay),
                ) as response:
                    # not cached, so an upgraded key works from the next track
                    if await self._log_if_pro_required(response):
                        return None
                    if response.status != 200:
                        logging.error("Last.fm HTTP error %s for %s", response.status, artist)
                        return None
                    data = await response.json()
                    if not _well_formed(data):
                        # None, not {}, so the bad reply is not cached
                        logging.warning("Last.fm sent a malformed reply for %s", artist)
                        return None
                    if "error" in data:
                        logging.info("Last.fm: %s for %s", data.get("message"), artist)
                        return None
                    return data
        except (asyncio.TimeoutError, aiohttp.ClientError):
            logging.error("Last.fm _fetch_async hit timeout for %s", artist)
            return None
        except Exception:  # pragma: no cover pylint: disable=broad-except
            logging.exception("Last.fm async hit unexpected error for %s", artist)
            return None

    @staticmethod
    def _clean_bio(raw: str) -> str:
        """Strip HTML and Last.fm trailing attribution from bio text"""
        # Remove the Last.fm attribution link before parsing — the link text may be
        # localized (e.g. "Mehr bei Last.fm"), so match on the URL rather than the text
        raw = re.sub(
            r'<a\s[^>]*href="[^"]*last\.fm[^"]*"[^>]*>.*?</a>',
            "",
            raw,
            flags=re.IGNORECASE | re.DOTALL,
        )
        htmlfilter = nowplaying.utils.HTMLFilter()
        htmlfilter.feed(raw)
        return htmlfilter.text.strip()

    async def _queue_coverart(self, apikey: str, metadata: TrackMetadata, imagecache: Any) -> None:
        """Fetch album cover art from Last.fm and queue for download"""
        if not self.config.cparser.value("lastfm/coverart", type=bool):
            return
        if metadata.get("coverimageraw") or not imagecache:
            return
        artist = metadata.get("artist")
        album = metadata.get("album")
        if not artist or not album:
            return
        album_mbid = metadata.get("musicbrainzalbumid") or None
        cache_id = (
            album_mbid
            if album_mbid
            else (f"{urllib.parse.quote(artist)}/{urllib.parse.quote(album)}")
        )
        album_data = await nowplaying.apicache.cached_fetch(
            provider="lastfm",
            artist_name=artist,
            endpoint=f"album.getinfo/{cache_id}",
            fetch_func=lambda: self._fetch_album_async(
                apikey, artist, album, album_mbid=album_mbid
            ),
            ttl_seconds=None,
        )
        images = ((album_data or {}).get("album") or {}).get("image") or []
        cover_url = next(
            (img["#text"] for img in reversed(images) if img.get("#text")),
            None,
        )
        if cover_url:
            self.queue_front_cover(artist, album, cover_url, imagecache)

    async def download_async(
        self, metadata: TrackMetadata | None = None, imagecache: Any = None
    ) -> TrackMetadata | None:
        """async do data lookup"""
        if not self.config.cparser.value("lastfm/enabled", type=bool):
            return None

        if not metadata or not metadata.get("artist"):
            return None

        apikey = self.config.cparser.value("lastfm/apikey")
        if not apikey:
            logging.debug("No Last.fm API key.")
            return None

        artist = metadata["artist"]
        mbid = (metadata.get("musicbrainzartistid") or [None])[0]
        lang = (self.config.cparser.value("lastfm/bio_lang") or "en").lower()

        async def fetch_func():
            return await self._fetch_async(apikey, artist, mbid=mbid, lang=lang)

        cache_id = mbid if mbid else urllib.parse.quote(artist)
        data = await nowplaying.apicache.cached_fetch(
            provider="lastfm",
            artist_name=artist,
            endpoint=f"artist.getinfo/{lang}/{cache_id}",
            fetch_func=fetch_func,
            ttl_seconds=None,
        )
        if not data:
            return None

        artist_info = data.get("artist")
        if not artist_info:
            return None

        result: TrackMetadata = {}

        if not metadata.get("artistlongbio") and self.config.cparser.value(
            "lastfm/bio", type=bool
        ):
            raw_bio = (artist_info.get("bio") or {}).get("content") or ""
            if (
                not raw_bio
                and lang != "en"
                and self.config.cparser.value("lastfm/bio_lang_en_fallback", type=bool)
            ):
                data = await nowplaying.apicache.cached_fetch(
                    provider="lastfm",
                    artist_name=artist,
                    endpoint=f"artist.getinfo/en/{cache_id}",
                    fetch_func=lambda: self._fetch_async(apikey, artist, mbid=mbid, lang="en"),
                    ttl_seconds=None,
                )
                raw_bio = (((data or {}).get("artist") or {}).get("bio") or {}).get(
                    "content"
                ) or ""
            if bio := self._clean_bio(raw_bio):
                result["artistlongbio"] = bio

        # Offered whatever else was found: _artist_extras() merges the lists
        # and drops duplicates, so a link another provider also has costs
        # nothing, while staying quiet can lose it.
        if self.config.cparser.value("lastfm/websites", type=bool):
            # a reply cached before _well_formed existed may hold a non-string url
            if isinstance(url := artist_info.get("url"), str) and url:
                # /+noredirect/ pins the exact name asked for; the plain page lets
                # last.fm forward to the artist's real page and dedupes with others.
                result["artistwebsites"] = [url.replace("/+noredirect/", "/", 1)]

        await self._queue_coverart(apikey, metadata, imagecache)

        return result or None

    def providerinfo(self) -> list[str]:  # pylint: disable=no-self-use
        """return list of what is provided by this plug-in"""
        return [
            "artistlongbio",
            "artistwebsites",
            "coverimageraw",
        ]

    def connect_settingsui(self, qwidget: "QWidget", uihelp: Any) -> None:
        """pass"""

    def load_settingsui(self, qwidget: "QWidget") -> None:
        """draw the plugin's settings page"""
        qwidget.lastfm_checkbox.setChecked(self.config.cparser.value("lastfm/enabled", type=bool))
        qwidget.apikey_lineedit.setText(self.config.cparser.value("lastfm/apikey"))
        for field in ["bio", "coverart", "websites"]:
            getattr(qwidget, f"{field}_checkbox").setChecked(
                self.config.cparser.value(f"lastfm/{field}", type=bool)
            )
        qwidget.bio_lang_lineedit.setText(self.config.cparser.value("lastfm/bio_lang") or "en")
        qwidget.bio_lang_en_checkbox.setChecked(
            self.config.cparser.value("lastfm/bio_lang_en_fallback", type=bool)
        )

    def verify_settingsui(self, qwidget: "QWidget") -> bool:
        """pass"""
        return True

    def save_settingsui(self, qwidget: "QWidget") -> None:
        """take the settings page and save it"""
        self.config.cparser.setValue("lastfm/enabled", qwidget.lastfm_checkbox.isChecked())
        self.config.cparser.setValue("lastfm/apikey", qwidget.apikey_lineedit.text())
        for field in ["bio", "coverart", "websites"]:
            self.config.cparser.setValue(
                f"lastfm/{field}", getattr(qwidget, f"{field}_checkbox").isChecked()
            )
        self.config.cparser.setValue("lastfm/bio_lang", qwidget.bio_lang_lineedit.text())
        self.config.cparser.setValue(
            "lastfm/bio_lang_en_fallback", qwidget.bio_lang_en_checkbox.isChecked()
        )

    def defaults(self, qsettings: "QSettings") -> None:
        for field in ["bio", "coverart", "websites"]:
            qsettings.setValue(f"lastfm/{field}", True)
        qsettings.setValue("lastfm/enabled", False)
        qsettings.setValue("lastfm/apikey", "")
        qsettings.setValue("lastfm/bio_lang", "en")
        qsettings.setValue("lastfm/bio_lang_en_fallback", True)
