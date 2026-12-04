#!/usr/bin/env python3
"""test artistextras wikimedia plugin"""

import contextlib
import logging
from collections.abc import Iterator
from unittest.mock import AsyncMock, patch

import pytest
from utils_artistextras import configureplugins, configuresettings

import nowplaying.apicache  # pylint: disable=import-error
import nowplaying.wikiclient  # pylint: disable=import-error


@pytest.mark.asyncio
async def test_wikimedia_langfallback_zh_to_en(bootstrap):
    """test wikimedia language fallback from zh to en"""

    config = bootstrap
    configuresettings("wikimedia", config.cparser)
    config.cparser.setValue("wikimedia/bio_iso", "zh")
    config.cparser.setValue("wikimedia/bio_iso_en_fallback", True)
    _, plugins = configureplugins(config)
    data = await plugins["wikimedia"].download_async(
        {
            "artistwebsites": [
                "https://www.wikidata.org/wiki/Q7766138",
            ]
        },
        imagecache=None,
    )
    assert "video" in data.get("artistlongbio")


@pytest.mark.asyncio
async def test_wikimedia_langfallback_zh_to_none(bootstrap):
    """test wikimedia language fallback disabled"""

    config = bootstrap
    configuresettings("wikimedia", config.cparser)
    config.cparser.setValue("wikimedia/bio_iso", "zh")
    config.cparser.setValue("wikimedia/bio_iso_en_fallback", False)
    _, plugins = configureplugins(config)
    data = await plugins["wikimedia"].download_async(
        {
            "artistwebsites": [
                "https://www.wikidata.org/wiki/Q7766138",
            ]
        },
        imagecache=None,
    )
    assert "artistwebsites" in data  # the page was fetched and processed
    assert not data.get("artistlongbio")


@pytest.mark.asyncio
async def test_wikimedia_humantetris_en(bootstrap):
    """test wikimedia english content"""

    config = bootstrap
    configuresettings("wikimedia", config.cparser)
    config.cparser.setValue("wikimedia/bio_iso", "en")
    config.cparser.setValue("wikimedia/bio_iso_en_fallback", False)
    _, plugins = configureplugins(config)
    data = await plugins["wikimedia"].download_async(
        {
            "artistwebsites": [
                "https://www.wikidata.org/wiki/Q60845849",
            ]
        },
        imagecache=None,
    )
    assert data.get("artistshortbio") == "Russian post-punk band from Moscow"
    assert not data.get("artistlongbio")


@pytest.mark.asyncio
async def test_wikimedia_humantetris_de(bootstrap):
    """test wikimedia german content"""

    config = bootstrap
    configuresettings("wikimedia", config.cparser)
    config.cparser.setValue("wikimedia/bio_iso", "de")
    config.cparser.setValue("wikimedia/bio_iso_en_fallback", True)
    _, plugins = configureplugins(config)
    data = await plugins["wikimedia"].download_async(
        {
            "artistwebsites": [
                "https://www.wikidata.org/wiki/Q60845849",
            ]
        },
        imagecache=None,
    )
    expected = "Human Tetris ist eine Band aus Moskau"  # codespell:ignore
    assert expected in data.get("artistlongbio", "")


@pytest.mark.asyncio
async def test_wikimedia_api_call_count(bootstrap, isolated_api_cache):  # pylint: disable=redefined-outer-name
    """test that wikimedia plugin makes only one API call when cache is used"""

    # Use isolated cache for this test to ensure clean state
    original_cache = nowplaying.apicache._global_cache_instance  # pylint: disable=protected-access
    nowplaying.apicache.set_cache_instance(isolated_api_cache)

    try:
        config = bootstrap
        configuresettings("wikimedia", config.cparser)
        imagecaches, plugins = configureplugins(config)

        plugin = plugins["wikimedia"]

        # Test with a known entity (Nine Inch Nails)
        metadata = {
            "artist": "Nine Inch Nails",
            "imagecacheartist": "nineinchnails",
            "artistwebsites": ["https://www.wikidata.org/wiki/Q11647"],
        }

        # Mock the actual Wikipedia API call to count calls.  This test
        # verifies that the apicache layer short-circuits the second
        # download_async; it is not testing Wikipedia's response.  Using a
        # synthetic WikiPage (instead of delegating to the real network call)
        # keeps the test deterministic when Wikipedia is rate-limiting CI.
        original_get_page = nowplaying.wikiclient.get_page_async
        api_call_count = 0

        async def mock_get_page_async(*args, **kwargs):  # pylint: disable=unused-argument
            nonlocal api_call_count
            api_call_count += 1
            logging.debug("Mock Wikipedia API call #%d", api_call_count)
            page = nowplaying.wikiclient.WikiPage(entity="Q11647", lang="en")
            page.data = {
                "claims": {},
                "description": "American industrial rock band",
            }
            return page

        # Replace the method with our mock
        nowplaying.wikiclient.get_page_async = mock_get_page_async

        try:
            # First call - should hit API and cache result
            result1 = await plugin.download_async(
                metadata.copy(), imagecache=imagecaches["wikimedia"]
            )

            # Verify one API call was made
            assert api_call_count == 1, (
                f"Expected 1 API call after first download, got {api_call_count}"
            )

            # Second call - should use cached result, no additional API call
            result2 = await plugin.download_async(
                metadata.copy(), imagecache=imagecaches["wikimedia"]
            )

            # Verify still only one API call was made (cache hit)
            assert api_call_count == 1, (
                f"Expected 1 API call after second download (cache hit), got {api_call_count}"
            )

            assert result1 == {
                "artistshortbio": "American industrial rock band",
                "artistwebsites": [],
                "artistfanarturls": [],
            }
            assert result2 == result1

        finally:
            # Restore the original method
            nowplaying.wikiclient.get_page_async = original_get_page
    finally:
        # Restore original cache
        nowplaying.apicache.set_cache_instance(original_cache)


@pytest.mark.asyncio
async def test_wikimedia_failure_cache(bootstrap, isolated_api_cache):  # pylint: disable=redefined-outer-name
    """test that wikimedia plugin handles cache failures gracefully"""

    # Use isolated cache for this test to ensure clean state
    original_cache = nowplaying.apicache._global_cache_instance  # pylint: disable=protected-access
    nowplaying.apicache.set_cache_instance(isolated_api_cache)

    try:
        config = bootstrap
        configuresettings("wikimedia", config.cparser)
        imagecaches, plugins = configureplugins(config)

        plugin = plugins["wikimedia"]

        # Test with a known entity
        metadata = {
            "artist": "Nine Inch Nails",
            "imagecacheartist": "nineinchnails",
            "artistwebsites": ["https://www.wikidata.org/wiki/Q11647"],
        }

        # Mock the Wikipedia API to simulate failures then success
        original_get_page = nowplaying.wikiclient.get_page_async
        api_call_count = 0

        async def mock_get_page_with_failure(*args, **kwargs):  # pylint: disable=unused-argument
            nonlocal api_call_count
            api_call_count += 1
            logging.debug("Mock Wikipedia API call #%d", api_call_count)

            if api_call_count == 1:
                # First call: simulate API failure
                logging.debug("Simulating Wikipedia API failure on first call")
                return None
            # Second call: simulate successful response
            logging.debug("Simulating successful Wikipedia API response on second call")

            # Return a minimal WikiPage-like object
            class MockWikiPage:  # pylint: disable=too-few-public-methods
                """Mock WikiPage for testing."""

                def __init__(self):
                    """Initialize mock WikiPage."""
                    self.entity = "Q11647"
                    self.lang = "en"
                    self.data = {
                        "extext": "Nine Inch Nails is an American industrial rock band.",
                        "claims": {},  # Add claims field expected by the plugin
                    }
                    self._images = []

                def images(self, fields=None):  # pylint: disable=unused-argument
                    """Return images for compatibility."""
                    return self._images

                @staticmethod
                def some_method():
                    """Add method to meet pylint requirement."""
                    return True

            return MockWikiPage()

        # Replace the method with our mock
        nowplaying.wikiclient.get_page_async = mock_get_page_with_failure

        try:
            # First call - API fails, should return None and NOT cache the failure
            result1 = await plugin.download_async(
                metadata.copy(), imagecache=imagecaches["wikimedia"]
            )

            # Verify one API call was made and result is empty dict (failure)
            assert api_call_count == 1, (
                f"Expected 1 API call after first download, got {api_call_count}"
            )
            assert result1 == {}, "Expected empty dict result from failed Wikipedia API call"

            # Second call - should retry (not use cached failure) and succeed
            result2 = await plugin.download_async(
                metadata.copy(), imagecache=imagecaches["wikimedia"]
            )

            # Verify second API call was made (failure wasn't cached)
            assert api_call_count == 2, (
                f"Expected 2 API calls after second download (retry after failure), "
                f"got {api_call_count}"
            )

            assert result2 == {
                "artistlongbio": "Nine Inch Nails is an American industrial rock band.",
                "artistwebsites": [],
                "artistfanarturls": [],
            }

            # Third call - should use cached success result, no additional API call
            result3 = await plugin.download_async(
                metadata.copy(), imagecache=imagecaches["wikimedia"]
            )

            # Verify still only two API calls (third used cached success)
            assert api_call_count == 2, (
                f"Expected 2 API calls after third download (cache hit), got {api_call_count}"
            )
            # Results should be consistent for successful calls
            assert result2 == result3
            logging.info(
                "Wikimedia cache failure test passed - failures not cached, successes are"
            )

        finally:
            # Restore the original method
            nowplaying.wikiclient.get_page_async = original_get_page
    finally:
        # Restore original cache
        nowplaying.apicache.set_cache_instance(original_cache)


@contextlib.contextmanager
def _use_cache(cache: nowplaying.apicache.APIResponseCache) -> Iterator[None]:
    original = nowplaying.apicache._global_cache_instance  # pylint: disable=protected-access
    nowplaying.apicache.set_cache_instance(cache)
    try:
        yield
    finally:
        nowplaying.apicache.set_cache_instance(original)


def _claims_page(claims: dict[str, list[str]]) -> nowplaying.wikiclient.WikiPage:
    page = nowplaying.wikiclient.WikiPage("Q42455")
    page.data = {"claims": claims}
    return page


@pytest.mark.parametrize(
    "claims,expected",
    [
        (
            {"P1953": ["1373"], "P3192": ["Björk"]},
            ["https://discogs.com/artist/1373", "https://www.last.fm/music/Bj%C3%B6rk"],
        ),
        (
            {"P1953": ["3857"], "P3192": ["Nine+Inch+Nails"]},
            ["https://discogs.com/artist/3857", "https://www.last.fm/music/Nine+Inch+Nails"],
        ),
        ({"P3192": ["Sigur+Rós"]}, ["https://www.last.fm/music/Sigur+R%C3%B3s"]),
        ({"P3192": ["AC/DC"]}, ["https://www.last.fm/music/AC%2FDC"]),
        ({"P3192": ["Joan Osborne"]}, ["https://www.last.fm/music/Joan+Osborne"]),
        ({"P3192": ["Guns+N'+Roses"]}, ["https://www.last.fm/music/Guns+N'+Roses"]),
        ({"P3192": ["Sunn+O)))"]}, ["https://www.last.fm/music/Sunn+O)))"]),
        (
            {"P3192": ["Florence+%2B+the+Machine"]},
            ["https://www.last.fm/music/Florence+%2B+the+Machine"],
        ),
        ({"P1953": ["1373"]}, ["https://discogs.com/artist/1373"]),
        ({"P1953": ["84752"], "P3192": ["ACDC", "AC/DC"]}, ["https://discogs.com/artist/84752"]),
        ({}, []),
    ],
)
@pytest.mark.asyncio
async def test_wikimedia_lastfm_website_from_wikidata(
    bootstrap, isolated_api_cache, claims: dict[str, list[str]], expected: list[str]
) -> None:
    """A single P3192 becomes a last.fm link next to the Discogs one, spelled as MusicBrainz does"""
    config = bootstrap
    configuresettings("wikimedia", config.cparser)
    for key in ("bio", "fanart", "thumbnails"):
        config.cparser.setValue(f"wikimedia/{key}", False)
    _, plugins = configureplugins(config)

    with (
        _use_cache(isolated_api_cache),
        patch(
            "nowplaying.wikiclient.get_page_async", AsyncMock(return_value=_claims_page(claims))
        ),
    ):
        result = await plugins["wikimedia"].download_async(
            {
                "artist": "WNP Mock Artist",
                "imagecacheartist": "wnpmockartist",
                "artistwebsites": ["https://www.wikidata.org/wiki/Q42455"],
            },
        )

    assert result["artistwebsites"] == expected


@pytest.mark.asyncio
async def test_wikimedia_websites_from_every_entity(bootstrap, isolated_api_cache) -> None:
    """Each Wikidata entity's links are kept, not just the last one's"""
    config = bootstrap
    configuresettings("wikimedia", config.cparser)
    for key in ("bio", "fanart", "thumbnails"):
        config.cparser.setValue(f"wikimedia/{key}", False)
    _, plugins = configureplugins(config)
    pages = {
        "Q1": {"P1953": ["111"], "P3192": ["WNP+Mock+One"]},
        "Q2": {"P1953": ["222"]},
    }

    async def fake_page(entity: str, **_kwargs) -> nowplaying.wikiclient.WikiPage:
        page = nowplaying.wikiclient.WikiPage(entity)
        page.data = {"claims": pages[entity]}
        return page

    with (
        _use_cache(isolated_api_cache),
        patch("nowplaying.wikiclient.get_page_async", AsyncMock(side_effect=fake_page)),
    ):
        result = await plugins["wikimedia"].download_async(
            {
                "artist": "WNP Mock Artist",
                "imagecacheartist": "wnpmockartist",
                "artistwebsites": [
                    "https://www.wikidata.org/wiki/Q1",
                    "https://www.wikidata.org/wiki/Q2",
                ],
            },
        )

    assert result["artistwebsites"] == [
        "https://discogs.com/artist/111",
        "https://www.last.fm/music/WNP+Mock+One",
        "https://discogs.com/artist/222",
    ]
