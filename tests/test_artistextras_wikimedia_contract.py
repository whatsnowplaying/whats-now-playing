#!/usr/bin/env python3
"""test what the rest of WNP expects of the wikimedia plugin: no exceptions, {} on bad input"""

import logging
import ssl
from unittest.mock import AsyncMock, patch

import pytest
from aiohttp import ClientResponseError
from utils_artistextras import configureplugins, configuresettings

import nowplaying.datacache  # pylint: disable=import-error
import nowplaying.wikiclient  # pylint: disable=import-error


@pytest.mark.asyncio
async def test_wikimedia_timeout_handling(bootstrap):
    """test handling of API timeouts (Wikipedia can be slow)"""

    config = bootstrap
    configuresettings("wikimedia", config.cparser)
    plugins = configureplugins(config)

    plugin = plugins["wikimedia"]

    # Mock the Wikipedia client to simulate timeout
    original_get_page = nowplaying.wikiclient.get_page_async

    async def mock_timeout(*args, **kwargs):
        raise TimeoutError("Simulated Wikipedia timeout")

    nowplaying.wikiclient.get_page_async = mock_timeout

    try:
        # Should handle timeout gracefully and return None
        result = await plugin.download_async(
            {
                "artist": "WNP Mock Artist",
                "imagecacheartist": "wnpmockartist",
                "artistwebsites": ["https://www.wikidata.org/wiki/Q12345"],
            },
        )

        # Should return an empty dict on timeout, not raise
        assert result == {}
        logging.info("Wikimedia timeout handled gracefully - result: %s", result)

    finally:
        # Restore original function
        nowplaying.wikiclient.get_page_async = original_get_page


@pytest.mark.asyncio
async def test_wikimedia_http_error_handling(bootstrap):
    """test handling of various HTTP error codes from Wikipedia"""

    config = bootstrap
    configuresettings("wikimedia", config.cparser)
    plugins = configureplugins(config)

    plugin = plugins["wikimedia"]

    # Test various HTTP error scenarios
    error_codes = [404, 429, 500, 503]

    for error_code in error_codes:
        logging.debug("Testing HTTP error code: %d", error_code)

        # Mock the Wikipedia client to simulate HTTP errors
        original_get_page = nowplaying.wikiclient.get_page_async

        def make_mock_http_error(status_code):
            async def mock_http_error(*args, **kwargs):  # pylint: disable=unused-argument
                # Create a mock request_info with real_url attribute
                class MockRequestInfo:  # pylint: disable=too-few-public-methods
                    """Mock request info for ClientResponseError"""

                    def __init__(self):
                        self.real_url = (
                            "https://en.wikipedia.org/api/rest_v1/page/summary/Test_Artist"
                        )

                raise ClientResponseError(
                    request_info=MockRequestInfo(),
                    history=(),
                    status=status_code,
                    message=f"HTTP {status_code}",
                )

            return mock_http_error

        nowplaying.wikiclient.get_page_async = make_mock_http_error(error_code)

        try:
            # Should handle HTTP errors gracefully and return None
            result = await plugin.download_async(
                {
                    "artist": "WNP Mock Artist",
                    "imagecacheartist": "wnpmockartist",
                    "artistwebsites": ["https://www.wikidata.org/wiki/Q12345"],
                },
            )

            # Should return an empty dict on HTTP error, not raise
            assert result == {}
            logging.info("Wikimedia HTTP %d error handled gracefully", error_code)

        finally:
            # Restore original function
            nowplaying.wikiclient.get_page_async = original_get_page


@pytest.mark.asyncio
async def test_wikimedia_ssl_error_handling(bootstrap):
    """test handling of SSL certificate errors"""

    config = bootstrap
    configuresettings("wikimedia", config.cparser)
    plugins = configureplugins(config)

    plugin = plugins["wikimedia"]

    # Mock SSL certificate error
    original_get_page = nowplaying.wikiclient.get_page_async

    async def mock_ssl_error(*args, **kwargs):
        raise ssl.SSLError("SSL certificate verification failed")

    nowplaying.wikiclient.get_page_async = mock_ssl_error

    try:
        # Should handle SSL errors gracefully
        result = await plugin.download_async(
            {
                "artist": "WNP Mock Artist",
                "imagecacheartist": "wnpmockartist",
                "artistwebsites": ["https://www.wikidata.org/wiki/Q12345"],
            },
        )

        # Should return an empty dict on SSL error, not raise
        assert result == {}
        logging.info("Wikimedia SSL error handled gracefully")

    finally:
        # Restore original function
        nowplaying.wikiclient.get_page_async = original_get_page


@pytest.mark.parametrize(
    "malformed_urls,test_id",
    [
        (["https://en.wikipedia.org/wiki/Madonna"], "non-wikidata-url"),
        (["https://www.discogs.com/artist/123"], "discogs-url"),
        (["https://musicbrainz.org/artist/123"], "musicbrainz-url"),
        (["not-a-url"], "invalid-url-format"),
    ],
)
@pytest.mark.asyncio
async def test_wikimedia_malformed_urls(bootstrap, malformed_urls, test_id):
    """test that non-Wikidata URLs are skipped"""

    config = bootstrap
    configuresettings("wikimedia", config.cparser)
    plugins = configureplugins(config)

    plugin = plugins["wikimedia"]

    logging.debug("Testing malformed URLs (%s): %s", test_id, malformed_urls)

    # a page that would produce output, so only skipping the URL gives {}
    page = nowplaying.wikiclient.WikiPage(entity="Q1", lang="en")
    page.data = {"claims": {"P1953": ["1"]}, "description": "WNP Mock Artist"}
    fetch = AsyncMock(return_value=page)
    try:
        with patch("nowplaying.wikiclient.get_page_async", fetch):
            result = await plugin.download_async(
                {
                    "artist": "WNP Mock Artist",
                    "imagecacheartist": "wnpmockartist",
                    "artistwebsites": malformed_urls,
                },
            )

        assert result == {}
        fetch.assert_not_awaited()
        logging.info("Malformed URL case (%s) handled gracefully", test_id)

    except Exception as exc:  # pylint: disable=broad-exception-caught
        pytest.fail(
            f"Wikimedia plugin raised exception for malformed URL case ({test_id}): {exc}. "
            f"Plugins must handle all errors gracefully for live performance."
        )


@pytest.mark.parametrize(
    "metadata,test_id",
    [
        ({}, "empty-metadata"),
        ({"artist": "WNP Mock Artist"}, "missing-artistwebsites"),
        ({"artistwebsites": None}, "none-artistwebsites"),
        ({"artistwebsites": []}, "empty-artistwebsites-list"),
        ({"artistwebsites": [""]}, "empty-string-in-list"),
        ({"artistwebsites": [None]}, "none-in-list"),
    ],
)
@pytest.mark.asyncio
async def test_wikimedia_missing_metadata_fields(bootstrap, metadata, test_id):
    """test handling of missing or invalid metadata fields"""

    config = bootstrap
    configuresettings("wikimedia", config.cparser)
    plugins = configureplugins(config)

    plugin = plugins["wikimedia"]

    logging.debug("Testing missing metadata (%s): %s", test_id, metadata)

    try:
        result = await plugin.download_async(metadata)

        # Should handle missing metadata gracefully (return empty dict)
        assert result == {}
        logging.info("Missing metadata case (%s) handled gracefully", test_id)

    except Exception as exc:  # pylint: disable=broad-exception-caught
        pytest.fail(
            f"Wikimedia plugin raised exception for missing metadata case ({test_id}): {exc}. "
            f"Plugins must handle all errors gracefully for live performance."
        )


@pytest.mark.asyncio
async def test_wikimedia_malformed_content_handling(bootstrap):
    """test handling of malformed content from Wikipedia"""

    config = bootstrap
    configuresettings("wikimedia", config.cparser)
    plugins = configureplugins(config)

    plugin = plugins["wikimedia"]

    # Mock malformed Wikipedia responses
    malformed_responses = [
        None,  # No page returned
        "string instead of object",  # Wrong type
        {"invalid": "structure"},  # Missing expected fields
    ]

    for i, malformed_response in enumerate(malformed_responses):
        logging.debug("Testing malformed response %d: %s", i, type(malformed_response).__name__)

        original_get_page = nowplaying.wikiclient.get_page_async

        def create_mock_response(response_data):
            async def mock_malformed_response(*args, **kwargs):  # pylint: disable=unused-argument
                """Return mock malformed response."""
                return response_data

            return mock_malformed_response

        mock_func = create_mock_response(malformed_response)

        nowplaying.wikiclient.get_page_async = mock_func

        try:
            # Should handle malformed responses gracefully
            result = await plugin.download_async(
                {
                    "artist": "WNP Mock Artist",
                    "imagecacheartist": "wnpmockartist",
                    "artistwebsites": ["https://www.wikidata.org/wiki/Q12345"],
                },
            )

            # Should return empty dict on malformed response, not crash
            assert result == {}
            logging.info("Malformed response %d handled gracefully", i)

        except Exception as exc:  # pylint: disable=broad-exception-caught
            pytest.fail(
                f"Wikimedia plugin raised exception for malformed response {i}: {exc}. "
                f"Plugins must handle all errors gracefully for live performance."
            )

        finally:
            # Restore original function
            nowplaying.wikiclient.get_page_async = original_get_page


@pytest.mark.asyncio
async def test_wikimedia_cache_corruption_handling(bootstrap):
    """test handling of corrupted cache data"""

    config = bootstrap
    configuresettings("wikimedia", config.cparser)
    plugins = configureplugins(config)

    plugin = plugins["wikimedia"]

    # Mock the cache to return corrupted data
    original_cached_fetch = nowplaying.datacache.cached_fetch

    async def mock_corrupted_cache(*args, **kwargs):  # pylint: disable=unused-argument
        # Return corrupted data that would break normal processing
        return {"corrupted": "data", "invalid": True, "type": "wikipage"}

    # Test with corrupted cache
    nowplaying.datacache.cached_fetch = mock_corrupted_cache

    try:
        # Should handle corrupted cache gracefully
        result = await plugin.download_async(
            {
                "artist": "WNP Mock Artist",
                "imagecacheartist": "wnpmockartist",
                "artistwebsites": ["https://www.wikidata.org/wiki/Q12345"],
            },
        )

        assert result == {}
        logging.info("Wikimedia corrupted cache handled gracefully")

    finally:
        # Restore original cache function
        nowplaying.datacache.cached_fetch = original_cached_fetch
