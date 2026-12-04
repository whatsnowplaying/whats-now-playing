#!/usr/bin/env python3
"""support for Wikimedia (Wikidata, Wikipedia, Commons) artist metadata"""

import logging
import urllib.parse

import aiohttp

import nowplaying.apicache
import nowplaying.wikiclient
from nowplaying.artistextras import ArtistExtrasPlugin

# Wikidata stores P3192 partly unencoded (Björk, AC/DC, some with literal
# spaces) and partly already escaped (Florence+%2B+the+Machine); last.fm and
# MusicBrainz write a space as '+', percent-encode the rest, and leave '+',
# quotes and parens alone, so keep RFC 3986 path characters.
_LASTFM_SAFE = "!$&'()*+,;=:@%"


class Plugin(ArtistExtrasPlugin):
    """handler for Wikimedia"""

    def __init__(self, config=None, qsettings=None):
        super().__init__(config=config, qsettings=qsettings)
        self.displayname = "Wikimedia"
        self.priority = 1000

    def _check_missing(self, metadata):
        """check for missing required data"""
        if not self.config or not self.config.cparser.value("wikimedia/enabled", type=bool):
            logging.debug("not configured")
            return True

        if not metadata:
            logging.debug("no metadata?")
            return True

        if not metadata.get("artistwebsites"):
            logging.debug("No artistwebsites.")
            return True
        return False

    async def _get_page_cached(self, entity, lang, artist_name):
        """Cached version of _get_page_async for better performance."""
        # Check what features are enabled to optimize API calls
        need_bio = self.config.cparser.value("wikimedia/bio", type=bool)
        need_images = self.config.cparser.value(
            "wikimedia/fanart", type=bool
        ) or self.config.cparser.value("wikimedia/thumbnails", type=bool)

        async def fetch_func():
            try:
                page = await nowplaying.wikiclient.get_page_async(
                    entity=entity,
                    lang=lang,
                    timeout=5,
                    need_bio=need_bio,
                    need_images=need_images,
                    max_images=5,  # Limit for performance during live shows
                )
            except (aiohttp.ClientError, TimeoutError) as err:
                # Returning None tells apicache to skip caching, so a transient
                # wikidata failure (e.g. 429) does not poison the entry.  Only
                # network/HTTP errors are caught here so genuine bugs in our
                # own parsing logic still surface instead of being treated as
                # transient.
                logging.debug("wikimedia fetch failed for %s/%s: %s", entity, lang, err)
                return None
            # Convert to JSON-serializable format for caching
            if page:
                return {
                    "entity": page.entity,
                    "lang": page.lang,
                    "data": page.data,
                    "images": page._images,  # pylint: disable=protected-access
                    "type": "wikipage",
                }
            return None

        cached_result = await nowplaying.apicache.cached_fetch(
            provider="wikimedia",
            artist_name=artist_name,
            endpoint=f"{entity}_{lang}",  # Unique per entity + language combination
            fetch_func=fetch_func,
            ttl_seconds=None,  # Use provider default from apicache.py
        )

        # Reconstruct WikiPage object from cached JSON data if needed
        if isinstance(cached_result, dict) and cached_result.get("type") == "wikipage":
            # Create a mock WikiPage with the cached data
            class MockWikiPage:  # pylint: disable=too-few-public-methods
                """Mock WikiPage with cached data."""

                def __init__(self, entity, lang, data, images):
                    self.entity = entity
                    self.lang = lang
                    self.data = data
                    self._images = images

                def images(self, fields=None):
                    """Return images with specified fields."""
                    if fields is None:
                        return self._images
                    return [{k: img.get(k) for k in fields if k in img} for img in self._images]

            return MockWikiPage(
                cached_result["entity"],
                cached_result["lang"],
                cached_result["data"],
                cached_result["images"],
            )

        return cached_result

    async def _get_page_async(self, entity, lang):
        logging.debug("Processing async %s", entity)

        # Check what features are enabled to optimize API calls
        need_bio = self.config.cparser.value("wikimedia/bio", type=bool)
        need_images = self.config.cparser.value(
            "wikimedia/fanart", type=bool
        ) or self.config.cparser.value("wikimedia/thumbnails", type=bool)

        try:
            page = await nowplaying.wikiclient.get_page_async(
                entity=entity,
                lang=lang,
                timeout=5,
                need_bio=need_bio,
                need_images=need_images,
                max_images=5,  # Limit for performance during live shows
            )
        except Exception:  # pylint: disable=broad-except
            page = None
            if (
                self.config.cparser.value("wikimedia/bio_iso_en_fallback", type=bool)
                and lang != "en"
            ):
                try:
                    page = await nowplaying.wikiclient.get_page_async(
                        entity=entity,
                        lang="en",
                        timeout=5,
                        need_bio=need_bio,
                        need_images=need_images,
                        max_images=5,
                    )
                except Exception as err:  # pylint: disable=broad-except
                    page = None
                    logging.exception("wikimedia async page failure (%s): %s", err, entity)

        return page

    async def download_async(  # pylint: disable=too-many-branches,too-many-locals
        self, metadata=None, imagecache: "nowplaying.imagecache.ImageCache" = None
    ):
        """async download content"""

        async def _get_bio_async():
            if page.data.get("extext"):
                mymeta["artistlongbio"] = page.data["extext"]
            elif lang != "en" and self.config.cparser.value(
                "wikimedia/bio_iso_en_fallback", type=bool
            ):
                temppage = await self._get_page_cached(entity, "en", artist_name)
                if temppage and temppage.data.get("extext"):
                    mymeta["artistlongbio"] = temppage.data["extext"]

            if not mymeta.get("artistlongbio") and page.data.get("description"):
                mymeta["artistshortbio"] = page.data["description"]

        if not metadata or self._check_missing(metadata):
            return {}

        mymeta = {}
        processed_any_page = False
        try:  # pylint: disable=too-many-nested-blocks
            # Safely handle artistwebsites - filter out None/empty values
            artist_websites = metadata.get("artistwebsites", [])
            wikidata_websites = [
                url
                for url in artist_websites
                if url and isinstance(url, str) and "wikidata" in url
            ]
            if not wikidata_websites:
                logging.debug("no wikidata entity")
                return {}

            lang = self.config.cparser.value("wikimedia/bio_iso", type=str) or "en"
            for website in wikidata_websites:
                entity = website.split("/")[-1]
                artist_name = metadata.get(
                    "artist", entity
                )  # Use entity as fallback for cache key
                page = await self._get_page_cached(entity, lang, artist_name)
                if not page or not page.data:
                    continue

                processed_any_page = True

                if self.config.cparser.value("wikimedia/bio", type=bool):
                    await _get_bio_async()

                if page.data["claims"].get("P434"):
                    mymeta["musicbrainzartistid"] = page.data["claims"].get("P434")
                mymeta.setdefault("artistwebsites", [])
                if page.data["claims"].get("P1953"):
                    mymeta["artistwebsites"].append(
                        f"https://discogs.com/artist/{page.data['claims'].get('P1953')[0]}"
                    )
                # several IDs come in no useful order (AC/DC lists ACDC first),
                # so any one of them may not be the name the others link
                lastfm_ids = page.data["claims"].get("P3192") or []
                if len(lastfm_ids) == 1:
                    lastfm_id = urllib.parse.quote(
                        lastfm_ids[0].replace(" ", "+"), safe=_LASTFM_SAFE
                    )
                    mymeta["artistwebsites"].append(f"https://www.last.fm/music/{lastfm_id}")
                mymeta["artistfanarturls"] = []
                thumbs = []
                if page.images():
                    gotonefanart = False
                    for image in page.images(["kind", "url"]):
                        if (
                            image.get("url")
                            and image["kind"] in ["wikidata-image", "parse-image"]
                            and self.config.cparser.value("wikimedia/fanart", type=bool)
                        ):
                            mymeta["artistfanarturls"].append(image["url"])
                            if not gotonefanart and imagecache:
                                gotonefanart = True
                                self.queue_artist_image(
                                    metadata["imagecacheartist"],
                                    "artistfanart",
                                    [image["url"]],
                                    imagecache,
                                )
                        elif image["kind"] == "query-thumbnail":
                            thumbs.append(image["url"])

                if (
                    imagecache
                    and thumbs
                    and self.config.cparser.value("wikimedia/thumbnails", type=bool)
                ):
                    self.queue_artist_image(
                        metadata["imagecacheartist"],
                        "artistthumbnail",
                        thumbs,
                        imagecache,
                    )
        except Exception as err:  # pylint: disable=broad-except
            logging.exception("Async metadata breaks wikimedia (%s): %s", err, metadata)
            return {}

        # Always return a dictionary, even if empty
        return mymeta if processed_any_page else {}

    def providerinfo(self):  # pylint: disable=no-self-use
        """return list of what is provided by this plug-in"""
        return ["artistlongbio", "wikimedia-artistfanarturls", "artistwebsites"]

    def load_settingsui(self, qwidget):
        """draw the plugin's settings page"""
        if self.config.cparser.value("wikimedia/enabled", type=bool):
            qwidget.wikimedia_checkbox.setChecked(True)
        else:
            qwidget.wikimedia_checkbox.setChecked(False)

        for field in ["bio", "fanart", "thumbnails", "websites"]:
            func = getattr(qwidget, f"{field}_checkbox")
            func.setChecked(self.config.cparser.value(f"wikimedia/{field}", type=bool))
        qwidget.bio_iso_lineedit.setText(self.config.cparser.value("wikimedia/bio_iso"))
        if self.config.cparser.value("wikimedia/bio_iso_en_fallback", type=bool):
            qwidget.bio_iso_en_checkbox.setChecked(True)
        else:
            qwidget.bio_iso_en_checkbox.setChecked(False)

    def save_settingsui(self, qwidget):
        """take the settings page and save it"""

        self.config.cparser.setValue("wikimedia/enabled", qwidget.wikimedia_checkbox.isChecked())

        for field in ["bio", "fanart", "thumbnails", "websites"]:
            func = getattr(qwidget, f"{field}_checkbox")
            self.config.cparser.setValue(f"wikimedia/{field}", func.isChecked())
        self.config.cparser.setValue(
            "wikimedia/bio_iso", str(qwidget.bio_iso_lineedit.text()).lower()
        )
        self.config.cparser.setValue(
            "wikimedia/bio_iso_en_fallback", qwidget.bio_iso_en_checkbox.isChecked()
        )

    def defaults(self, qsettings):
        for field in ["bio", "fanart", "thumbnails", "websites"]:
            qsettings.setValue(f"wikimedia/{field}", True)

        qsettings.setValue("wikimedia/enabled", True)
        qsettings.setValue("wikimedia/bio_iso", "en")
        qsettings.setValue("wikimedia/bio_iso_en_fallback", True)
