#!/usr/bin/env python3
"""test artistextras lastfm plugin"""

import logging
import os
import urllib.parse

import httpx
import pytest
import respx
from utils_artistextras import (
    configuresettings,
    datacache_has_pending,
    skip_no_lastfm_key,
)

import nowplaying.artistextras.lastfm
import nowplaying.config
import nowplaying.datacache
from tests.utils_images import jpeg_bytes

LASTFM_BASE_URL = "https://ws.audioscrobbler.com/2.0/"
TEST_APIKEY = "testapikey123"  # pragma: allowlist secret


def _artist_url(artist: str, lang: str = "en") -> str:
    return (
        f"{LASTFM_BASE_URL}?method=artist.getinfo"
        f"&artist={urllib.parse.quote(artist)}"
        f"&api_key={TEST_APIKEY}"
        f"&format=json&autocorrect=1"
        f"&lang={lang}"
    )


def _album_url(artist: str, album: str) -> str:
    return (
        f"{LASTFM_BASE_URL}?method=album.getinfo"
        f"&artist={urllib.parse.quote(artist)}"
        f"&album={urllib.parse.quote(album)}"
        f"&api_key={TEST_APIKEY}"
        f"&format=json&autocorrect=1"
    )


def _album_mbid_url(mbid: str) -> str:
    return (
        f"{LASTFM_BASE_URL}?method=album.getinfo"
        f"&mbid={urllib.parse.quote(mbid)}"
        f"&api_key={TEST_APIKEY}"
        f"&format=json&autocorrect=1"
    )


WNP_MOCK_URL = _artist_url("WNP Mock Artist")
XYZ_URL = _artist_url("XYZ Nonexistent Artist XYZ")
WNP_MOCK_ALBUM_URL = _album_url("WNP Mock Artist", "WNP Mock Album")
COVER_IMAGE_URL = "https://lastfm.freetls.fastly.net/i/u/300x300/cover.jpg"

# datacache refuses bytes it cannot parse under an image data_type, so a fixture
# standing in for downloaded cover art has to be a real image.
MINIMAL_JPEG = jpeg_bytes()

WNP_MOCK_ALBUM_RESPONSE = {
    "album": {
        "name": "WNP Mock Album",
        "artist": "WNP Mock Artist",
        "url": "https://www.last.fm/music/WNP+Mock+Artist/WNP+Mock+Album",
        "image": [
            {"#text": "https://lastfm.freetls.fastly.net/i/u/34s/cover.jpg", "size": "small"},
            {"#text": "https://lastfm.freetls.fastly.net/i/u/64s/cover.jpg", "size": "medium"},
            {"#text": "https://lastfm.freetls.fastly.net/i/u/174s/cover.jpg", "size": "large"},
            {"#text": COVER_IMAGE_URL, "size": "extralarge"},
            {"#text": COVER_IMAGE_URL, "size": "mega"},
        ],
    }
}

WNP_MOCK_RESPONSE = {
    "artist": {
        "name": "WNP Mock Artist",
        "url": "https://www.last.fm/music/WNP+Mock+Artist",
        "bio": {
            "summary": "WNP Mock Artist is a fictional band used for testing.",
            "content": (
                "WNP Mock Artist is a fictional band created for unit testing purposes. "
                "It has no real discography or members. "
                '<a href="https://www.last.fm/music/WNP+Mock+Artist">Read more on Last.fm</a>'
            ),
        },
        "tags": {
            "tag": [
                {"name": "industrial", "url": "https://www.last.fm/tag/industrial"},
                {"name": "rock", "url": "https://www.last.fm/tag/rock"},
                {"name": "electronic", "url": "https://www.last.fm/tag/electronic"},
            ]
        },
        "stats": {"listeners": "1234567", "playcount": "98765432"},
    }
}


def _setup_plugin(bootstrap, lang: str = "en", en_fallback: bool = True):
    config = bootstrap
    configuresettings("lastfm", config.cparser)
    config.cparser.setValue("lastfm/apikey", TEST_APIKEY)
    config.cparser.setValue("lastfm/bio_lang", lang)
    config.cparser.setValue("lastfm/bio_lang_en_fallback", en_fallback)
    return nowplaying.artistextras.lastfm.Plugin(config=config)


@pytest.mark.live("lastfm")
@pytest.mark.asyncio
async def test_lastfm_disabled(bootstrap):
    """disabled plugin returns None"""
    plugin = _setup_plugin(bootstrap)
    bootstrap.cparser.setValue("lastfm/enabled", False)
    result = await plugin.download_async(
        {"artist": "Nine Inch Nails", "imagecacheartist": "nineinchnails"},
    )
    assert result is None


@pytest.mark.live("lastfm")
@pytest.mark.asyncio
async def test_lastfm_no_apikey(bootstrap):
    """missing API key returns None"""
    plugin = _setup_plugin(bootstrap)
    bootstrap.cparser.setValue("lastfm/apikey", "")
    result = await plugin.download_async(
        {"artist": "Nine Inch Nails", "imagecacheartist": "nineinchnails"},
    )
    assert result is None


@pytest.mark.live("lastfm")
@pytest.mark.asyncio
async def test_lastfm_no_artist(bootstrap):
    """missing artist returns None"""
    plugin = _setup_plugin(bootstrap)
    result = await plugin.download_async({"title": "Hurt"})
    assert result is None


@pytest.mark.asyncio
async def test_lastfm_bio_and_website(bootstrap):
    """successful fetch returns bio and website"""
    plugin = _setup_plugin(bootstrap)

    with respx.mock(using="httpcore2", assert_all_called=False) as mock_http:
        mock_http.get(WNP_MOCK_URL).mock(return_value=httpx.Response(200, json=WNP_MOCK_RESPONSE))

        result = await plugin.download_async(
            {"artist": "WNP Mock Artist", "imagecacheartist": "wnpmockartist"},
        )

    assert result is not None
    assert result["artistlongbio"]
    assert "Read more on Last.fm" not in result["artistlongbio"]
    assert result["artistwebsites"] == ["https://www.last.fm/music/WNP+Mock+Artist"]


@pytest.mark.asyncio
async def test_lastfm_bio_stripped(bootstrap):
    """Last.fm attribution is stripped from bio"""
    plugin = _setup_plugin(bootstrap)

    with respx.mock(using="httpcore2", assert_all_called=False) as mock_http:
        mock_http.get(WNP_MOCK_URL).mock(return_value=httpx.Response(200, json=WNP_MOCK_RESPONSE))
        result = await plugin.download_async(
            {"artist": "WNP Mock Artist", "imagecacheartist": "wnpmockartist"},
        )

    assert result is not None
    assert "Read more on Last.fm" not in result["artistlongbio"]
    assert "WNP Mock Artist" in result["artistlongbio"]


@pytest.mark.asyncio
async def test_lastfm_bio_disabled(bootstrap):
    """bio disabled returns only website"""
    plugin = _setup_plugin(bootstrap)
    bootstrap.cparser.setValue("lastfm/bio", False)

    with respx.mock(using="httpcore2", assert_all_called=False) as mock_http:
        mock_http.get(WNP_MOCK_URL).mock(return_value=httpx.Response(200, json=WNP_MOCK_RESPONSE))
        result = await plugin.download_async(
            {"artist": "WNP Mock Artist", "imagecacheartist": "wnpmockartist"},
        )

    assert result is not None
    assert "artistlongbio" not in result
    assert result["artistwebsites"]


@pytest.mark.asyncio
async def test_lastfm_websites_disabled(bootstrap):
    """websites disabled returns only bio"""
    plugin = _setup_plugin(bootstrap)
    bootstrap.cparser.setValue("lastfm/websites", False)

    with respx.mock(using="httpcore2", assert_all_called=False) as mock_http:
        mock_http.get(WNP_MOCK_URL).mock(return_value=httpx.Response(200, json=WNP_MOCK_RESPONSE))
        result = await plugin.download_async(
            {"artist": "WNP Mock Artist", "imagecacheartist": "wnpmockartist"},
        )

    assert result is not None
    assert result["artistlongbio"]
    assert "artistwebsites" not in result


@pytest.mark.asyncio
async def test_lastfm_existing_bio_not_overwritten(bootstrap):
    """does not overwrite existing artistlongbio"""
    plugin = _setup_plugin(bootstrap)

    with respx.mock(using="httpcore2", assert_all_called=False) as mock_http:
        mock_http.get(WNP_MOCK_URL).mock(return_value=httpx.Response(200, json=WNP_MOCK_RESPONSE))
        result = await plugin.download_async(
            {
                "artist": "WNP Mock Artist",
                "imagecacheartist": "wnpmockartist",
                "artistlongbio": "already set",
            },
        )

    # Only websites should be returned; bio was already set
    assert result is not None
    assert "artistlongbio" not in result
    assert result["artistwebsites"]


@pytest.mark.asyncio
async def test_lastfm_api_error(bootstrap):
    """Last.fm API error response returns None"""
    plugin = _setup_plugin(bootstrap)

    with respx.mock(using="httpcore2", assert_all_called=False) as mock_http:
        mock_http.get(XYZ_URL).mock(
            return_value=httpx.Response(200, json={"error": 6, "message": "Artist not found"})
        )
        result = await plugin.download_async(
            {"artist": "XYZ Nonexistent Artist XYZ", "imagecacheartist": "xyz"},
        )

    assert result is None


@pytest.mark.asyncio
async def test_lastfm_http_error(bootstrap):
    """HTTP error returns None without raising"""
    plugin = _setup_plugin(bootstrap)

    with respx.mock(using="httpcore2", assert_all_called=False) as mock_http:
        mock_http.get(WNP_MOCK_URL).mock(side_effect=lambda _r: httpx.Response(503))
        result = await plugin.download_async(
            {"artist": "WNP Mock Artist", "imagecacheartist": "wnpmockartist"},
        )

    assert result is None


PRO_REQUIRED_BODY = {
    "message": (
        "Pro Required - The owner of this API key must have an active Pro subscription"
        " to call this method"
    ),
    "error": 33,
}


@pytest.mark.asyncio
async def test_lastfm_pro_required_warns_and_not_cached(
    bootstrap: nowplaying.config.ConfigFile, caplog: pytest.LogCaptureFixture
) -> None:
    """403 error 33 logs the Pro warning every time and is not cached"""
    plugin = _setup_plugin(bootstrap)
    metadata = {"artist": "WNP Mock Artist", "imagecacheartist": "wnpmockartist"}

    with (
        caplog.at_level(logging.WARNING),
        respx.mock(using="httpcore2", assert_all_called=False) as mock_http,
    ):
        route = mock_http.get(WNP_MOCK_URL).mock(
            return_value=httpx.Response(403, json=PRO_REQUIRED_BODY)
        )
        assert await plugin.download_async(dict(metadata)) is None
        assert await plugin.download_async(dict(metadata)) is None

    assert route.call_count == 2
    warnings = [rec.getMessage() for rec in caplog.records if rec.levelno == logging.WARNING]
    assert len(warnings) == 2
    assert all("Last.fm Pro" in msg for msg in warnings)
    assert "HTTP 403" not in caplog.text

    # once the key is upgraded the next lookup succeeds without a restart
    with respx.mock(using="httpcore2", assert_all_called=False) as mock_http:
        mock_http.get(WNP_MOCK_URL).mock(return_value=httpx.Response(200, json=WNP_MOCK_RESPONSE))
        result = await plugin.download_async(dict(metadata))

    assert result is not None
    assert result["artistlongbio"]


@pytest.mark.parametrize(
    "body",
    [
        b'{"error": 10, "message": "Invalid API key"}',
        b"<html>Forbidden</html>",
        b"",
    ],
    ids=["other-error", "html", "empty"],
)
@pytest.mark.asyncio
async def test_lastfm_403_not_pro_required(
    bootstrap: nowplaying.config.ConfigFile,
    caplog: pytest.LogCaptureFixture,
    body: bytes,
) -> None:
    """403 without error 33 keeps the generic HTTP warning"""
    plugin = _setup_plugin(bootstrap)

    with (
        caplog.at_level(logging.WARNING),
        respx.mock(using="httpcore2", assert_all_called=False) as mock_http,
    ):
        mock_http.get(WNP_MOCK_URL).mock(return_value=httpx.Response(403, content=body))
        result = await plugin.download_async(
            {"artist": "WNP Mock Artist", "imagecacheartist": "wnpmockartist"},
        )

    assert result is None
    assert "Last.fm HTTP 403" in caplog.text
    assert "Last.fm Pro" not in caplog.text


@pytest.mark.asyncio
async def test_lastfm_429_sets_cooldown(bootstrap, isolated_datacache_client):  # pylint: disable=redefined-outer-name,unused-argument,undefined-variable
    """429 response sets provider cooldown; second call skips network"""
    plugin = _setup_plugin(bootstrap)

    with respx.mock(using="httpcore2", assert_all_called=False) as mock_http:
        mock_http.get(WNP_MOCK_URL).mock(
            side_effect=lambda _r: httpx.Response(429, headers={"Retry-After": "60"})
        )
        result = await plugin.download_async(
            {"artist": "WNP Mock Artist", "imagecacheartist": "wnpmockartist"},
        )

    assert result is None
    assert isolated_datacache_client.in_cooldown("lastfm")

    # Second call during cooldown must not touch the network
    with respx.mock(using="httpcore2", assert_all_called=False) as mock_http2:
        mock_http2.get(WNP_MOCK_URL).mock(return_value=httpx.Response(200, json=WNP_MOCK_RESPONSE))
        result2 = await plugin.download_async(
            {"artist": "WNP Mock Artist", "imagecacheartist": "wnpmockartist"},
        )
    assert result2 is None
    assert not mock_http2.calls  # network was not hit


@pytest.mark.asyncio
async def test_lastfm_429_cooldown_expires_allows_retry(bootstrap, isolated_datacache_client):  # pylint: disable=redefined-outer-name,unused-argument,undefined-variable
    """After cooldown expires the next call hits the network again"""
    plugin = _setup_plugin(bootstrap)

    with respx.mock(using="httpcore2", assert_all_called=False) as mock_http:
        mock_http.get(WNP_MOCK_URL).mock(
            side_effect=lambda _r: httpx.Response(429, headers={"Retry-After": "60"})
        )
        await plugin.download_async(
            {"artist": "WNP Mock Artist", "imagecacheartist": "wnpmockartist"},
        )

    assert isolated_datacache_client.in_cooldown("lastfm")

    # Force cooldown to expire
    isolated_datacache_client.clear_retry_after("lastfm")

    # After clearing, cooldown should be gone
    assert not isolated_datacache_client.in_cooldown("lastfm")

    with respx.mock(using="httpcore2", assert_all_called=False) as mock_http2:
        mock_http2.get(WNP_MOCK_URL).mock(return_value=httpx.Response(200, json=WNP_MOCK_RESPONSE))
        result = await plugin.download_async(
            {"artist": "WNP Mock Artist", "imagecacheartist": "wnpmockartist"},
        )

    assert result is not None


@pytest.mark.asyncio
async def test_lastfm_both_disabled_returns_none(bootstrap):
    """both bio and websites disabled returns None"""
    plugin = _setup_plugin(bootstrap)
    bootstrap.cparser.setValue("lastfm/bio", False)
    bootstrap.cparser.setValue("lastfm/websites", False)

    with respx.mock(using="httpcore2", assert_all_called=False) as mock_http:
        mock_http.get(WNP_MOCK_URL).mock(return_value=httpx.Response(200, json=WNP_MOCK_RESPONSE))
        result = await plugin.download_async(
            {"artist": "WNP Mock Artist", "imagecacheartist": "wnpmockartist"},
        )

    assert result is None


def test_lastfm_providerinfo(bootstrap):
    """providerinfo returns expected fields"""
    plugin = _setup_plugin(bootstrap)
    info = plugin.providerinfo()
    assert "artistlongbio" in info
    assert "artistwebsites" in info


@pytest.mark.asyncio
async def test_lastfm_lang_returned(bootstrap):
    """non-English lang is requested and bio uses that language"""
    plugin = _setup_plugin(bootstrap, lang="de")
    de_url = _artist_url("WNP Mock Artist", lang="de")

    de_response = {
        "artist": {
            "name": "WNP Mock Artist",
            "url": "https://www.last.fm/music/WNP+Mock+Artist",
            "bio": {
                "content": "WNP Mock Artist"
                " ist eine fiktive Industrialrock-Band."  # codespell:ignore
            },
        }
    }

    with respx.mock(using="httpcore2", assert_all_called=False) as mock_http:
        mock_http.get(de_url).mock(return_value=httpx.Response(200, json=de_response))
        result = await plugin.download_async(
            {"artist": "WNP Mock Artist", "imagecacheartist": "wnpmockartist"},
        )

    assert result is not None
    assert "Industrialrock" in result["artistlongbio"]


@pytest.mark.asyncio
async def test_lastfm_lang_fallback_to_en(bootstrap):
    """empty bio in requested lang falls back to English when enabled"""
    plugin = _setup_plugin(bootstrap, lang="ko", en_fallback=True)
    ko_url = _artist_url("WNP Mock Artist", lang="ko")
    en_url = _artist_url("WNP Mock Artist", lang="en")

    ko_response = {
        "artist": {
            "name": "WNP Mock Artist",
            "url": "https://www.last.fm/music/WNP+Mock+Artist",
            "bio": {"content": ""},  # no Korean bio
        }
    }

    with respx.mock(using="httpcore2", assert_all_called=False) as mock_http:
        mock_http.get(ko_url).mock(return_value=httpx.Response(200, json=ko_response))
        mock_http.get(en_url).mock(return_value=httpx.Response(200, json=WNP_MOCK_RESPONSE))
        result = await plugin.download_async(
            {"artist": "WNP Mock Artist", "imagecacheartist": "wnpmockartist"},
        )

    assert result is not None
    assert result["artistlongbio"]
    assert "WNP Mock Artist" in result["artistlongbio"]


@pytest.mark.asyncio
async def test_lastfm_lang_fallback_null_bio(bootstrap: nowplaying.config.ConfigFile) -> None:
    """an English reply with a null bio leaves no bio but keeps the website"""
    plugin = _setup_plugin(bootstrap, lang="ko", en_fallback=True)
    ko_response = {"artist": {**WNP_MOCK_RESPONSE["artist"], "bio": {"content": ""}}}
    en_response = {"artist": {**WNP_MOCK_RESPONSE["artist"], "bio": None}}

    with respx.mock(using="httpcore2", assert_all_called=False) as mock_http:
        mock_http.get(_artist_url("WNP Mock Artist", lang="ko")).mock(
            return_value=httpx.Response(200, json=ko_response)
        )
        mock_http.get(_artist_url("WNP Mock Artist", lang="en")).mock(
            return_value=httpx.Response(200, json=en_response)
        )
        result = await plugin.download_async(
            {"artist": "WNP Mock Artist", "imagecacheartist": "wnpmockartist"},
        )

    assert result == {"artistwebsites": ["https://www.last.fm/music/WNP+Mock+Artist"]}


@pytest.mark.asyncio
async def test_lastfm_lang_no_fallback(bootstrap):
    """empty bio in requested lang returns no bio when fallback is disabled"""
    plugin = _setup_plugin(bootstrap, lang="ko", en_fallback=False)
    ko_url = _artist_url("WNP Mock Artist", lang="ko")

    ko_response = {
        "artist": {
            "name": "WNP Mock Artist",
            "url": "https://www.last.fm/music/WNP+Mock+Artist",
            "bio": {"content": ""},
        }
    }

    with respx.mock(using="httpcore2", assert_all_called=False) as mock_http:
        mock_http.get(ko_url).mock(return_value=httpx.Response(200, json=ko_response))
        result = await plugin.download_async(
            {"artist": "WNP Mock Artist", "imagecacheartist": "wnpmockartist"},
        )

    # website should still be returned even with no bio
    assert result is not None
    assert "artistlongbio" not in result
    assert result["artistwebsites"]


def _setup_live_plugin(bootstrap, lang: str = "en", en_fallback: bool = True):
    """Set up plugin with real API key from environment"""
    config = bootstrap
    configuresettings("lastfm", config.cparser)
    config.cparser.setValue("lastfm/apikey", os.environ["LASTFM_API_KEY"])
    config.cparser.setValue("lastfm/bio_lang", lang)
    config.cparser.setValue("lastfm/bio_lang_en_fallback", en_fallback)
    return nowplaying.artistextras.lastfm.Plugin(config=config)


@pytest.mark.live("lastfm")
@pytest.mark.asyncio
@skip_no_lastfm_key
async def test_lastfm_live_bio_and_website(bootstrap):
    """live: successful fetch returns bio and website for Nine Inch Nails"""
    plugin = _setup_live_plugin(bootstrap)

    result = await plugin.download_async(
        {"artist": "Nine Inch Nails", "imagecacheartist": "nineinchnails"},
    )

    assert result is not None
    assert result.get("artistlongbio")
    assert "Read more on Last.fm" not in result["artistlongbio"]
    assert result.get("artistwebsites")
    assert any("last.fm" in url for url in result["artistwebsites"])


@pytest.mark.live("lastfm")
@pytest.mark.asyncio
@skip_no_lastfm_key
async def test_lastfm_live_cache_consistency(bootstrap):
    """live: two calls return identical data (cache hit on second)"""
    plugin = _setup_live_plugin(bootstrap)
    metadata = {"artist": "Nine Inch Nails", "imagecacheartist": "nineinchnails"}

    result1 = await plugin.download_async(metadata.copy())
    result2 = await plugin.download_async(metadata.copy())

    assert result1 == result2


@pytest.mark.live("lastfm")
@pytest.mark.asyncio
@skip_no_lastfm_key
async def test_lastfm_live_unknown_artist(bootstrap):
    """live: unknown artist returns None gracefully"""
    plugin = _setup_live_plugin(bootstrap)

    try:
        result = await plugin.download_async(
            {"artist": "XYZ Nonexistent Artist XYZ 99999", "imagecacheartist": "xyz"},
        )
        assert result is None
    except Exception as exc:  # pylint: disable=broad-exception-caught
        pytest.fail(f"Plugin raised exception for unknown artist: {exc}")


@pytest.mark.live("lastfm")
@pytest.mark.asyncio
@skip_no_lastfm_key
async def test_lastfm_live_lang_fallback(bootstrap):
    """live: Korean lang with EN fallback returns English bio for NIN (no Korean bio exists)"""
    plugin = _setup_live_plugin(bootstrap, lang="ko", en_fallback=True)
    result = await plugin.download_async(
        {"artist": "Nine Inch Nails", "imagecacheartist": "nineinchnails"},
    )

    assert result is not None
    assert result.get("artistlongbio"), "Expected English fallback bio"


@pytest.mark.asyncio
async def test_lastfm_coverart_queued(bootstrap):  # pylint: disable=redefined-outer-name
    """album cover art URL is queued in datacache when album is present"""
    plugin = _setup_plugin(bootstrap)
    bootstrap.cparser.setValue("lastfm/coverart", True)

    with respx.mock(using="httpcore2", assert_all_called=False) as mock_http:
        mock_http.get(WNP_MOCK_URL).mock(return_value=httpx.Response(200, json=WNP_MOCK_RESPONSE))
        mock_http.get(WNP_MOCK_ALBUM_URL).mock(
            return_value=httpx.Response(200, json=WNP_MOCK_ALBUM_RESPONSE)
        )
        mock_http.get(COVER_IMAGE_URL).mock(return_value=httpx.Response(200, content=MINIMAL_JPEG))
        result = await plugin.download_async(
            {
                "artist": "WNP Mock Artist",
                "album": "WNP Mock Album",
                "imagecacheartist": "wnpmockartist",
            },
        )
        await nowplaying.datacache.get_client().process_queue(provider="cdn")

    assert result is not None
    keys = await nowplaying.datacache.get_client().storage.get_cache_keys_for_identifier(
        "wnpmockartist_wnpmockalbum", "front_cover"
    )
    assert keys, "Cover art should be stored after queue processing"


@pytest.mark.asyncio
async def test_lastfm_coverart_disabled(bootstrap):  # pylint: disable=redefined-outer-name
    """album cover art is not fetched when coverart setting is disabled"""
    plugin = _setup_plugin(bootstrap)
    bootstrap.cparser.setValue("lastfm/coverart", False)

    with respx.mock(using="httpcore2", assert_all_called=False) as mock_http:
        mock_http.get(WNP_MOCK_URL).mock(return_value=httpx.Response(200, json=WNP_MOCK_RESPONSE))
        result = await plugin.download_async(
            {
                "artist": "WNP Mock Artist",
                "album": "WNP Mock Album",
                "imagecacheartist": "wnpmockartist",
            },
        )

    assert result is not None
    assert not await datacache_has_pending(
        nowplaying.datacache.get_client(), "wnpmockartist_wnpmockalbum", "front_cover"
    )


@pytest.mark.asyncio
async def test_lastfm_coverart_skipped_when_coverimageraw_present(
    bootstrap,
):  # pylint: disable=redefined-outer-name
    """album cover art fetch is skipped when coverimageraw already in metadata"""
    plugin = _setup_plugin(bootstrap)
    bootstrap.cparser.setValue("lastfm/coverart", True)

    with respx.mock(using="httpcore2", assert_all_called=False) as mock_http:
        mock_http.get(WNP_MOCK_URL).mock(return_value=httpx.Response(200, json=WNP_MOCK_RESPONSE))
        result = await plugin.download_async(
            {
                "artist": "WNP Mock Artist",
                "album": "WNP Mock Album",
                "imagecacheartist": "wnpmockartist",
                "coverimageraw": b"\xff\xd8\xff",
            },
        )

    assert result is not None
    assert not await datacache_has_pending(
        nowplaying.datacache.get_client(), "wnpmockartist_wnpmockalbum", "front_cover"
    )


@pytest.mark.asyncio
async def test_lastfm_coverart_no_album(bootstrap):  # pylint: disable=redefined-outer-name
    """album cover art fetch is skipped when no album in metadata"""
    plugin = _setup_plugin(bootstrap)
    bootstrap.cparser.setValue("lastfm/coverart", True)

    with respx.mock(using="httpcore2", assert_all_called=False) as mock_http:
        mock_http.get(WNP_MOCK_URL).mock(return_value=httpx.Response(200, json=WNP_MOCK_RESPONSE))
        result = await plugin.download_async(
            {"artist": "WNP Mock Artist", "imagecacheartist": "wnpmockartist"},
        )

    assert result is not None
    assert not await datacache_has_pending(
        nowplaying.datacache.get_client(), "wnpmockartist", "front_cover"
    )


@pytest.mark.asyncio
async def test_lastfm_coverart_album_api_error(bootstrap):  # pylint: disable=redefined-outer-name
    """album API error does not prevent artist data from being returned"""
    plugin = _setup_plugin(bootstrap)
    bootstrap.cparser.setValue("lastfm/coverart", True)

    with respx.mock(using="httpcore2", assert_all_called=False) as mock_http:
        mock_http.get(WNP_MOCK_URL).mock(return_value=httpx.Response(200, json=WNP_MOCK_RESPONSE))
        mock_http.get(WNP_MOCK_ALBUM_URL).mock(
            return_value=httpx.Response(200, json={"error": 6, "message": "Album not found"})
        )
        result = await plugin.download_async(
            {
                "artist": "WNP Mock Artist",
                "album": "WNP Mock Album",
                "imagecacheartist": "wnpmockartist",
            },
        )

    assert result is not None
    assert result.get("artistlongbio") or result.get("artistwebsites")
    assert not await datacache_has_pending(
        nowplaying.datacache.get_client(), "wnpmockartist_wnpmockalbum", "front_cover"
    )


@pytest.mark.asyncio
async def test_lastfm_coverart_with_album_mbid(bootstrap):  # pylint: disable=redefined-outer-name
    """album cover art uses MBID-based URL when musicbrainzalbumid is present"""
    plugin = _setup_plugin(bootstrap)
    bootstrap.cparser.setValue("lastfm/coverart", True)
    album_mbid = "00000000-0000-0000-0000-000000000002"
    mbid_url = _album_mbid_url(album_mbid)

    with respx.mock(using="httpcore2", assert_all_called=False) as mock_http:
        mock_http.get(WNP_MOCK_URL).mock(return_value=httpx.Response(200, json=WNP_MOCK_RESPONSE))
        mock_http.get(mbid_url).mock(
            return_value=httpx.Response(200, json=WNP_MOCK_ALBUM_RESPONSE)
        )
        mock_http.get(COVER_IMAGE_URL).mock(return_value=httpx.Response(200, content=MINIMAL_JPEG))
        result = await plugin.download_async(
            {
                "artist": "WNP Mock Artist",
                "album": "WNP Mock Album",
                "imagecacheartist": "wnpmockartist",
                "musicbrainzalbumid": album_mbid,
            },
        )
        await nowplaying.datacache.get_client().process_queue(provider="cdn")

    assert result is not None
    keys = await nowplaying.datacache.get_client().storage.get_cache_keys_for_identifier(
        "wnpmockartist_wnpmockalbum", "front_cover"
    )
    assert keys, "Cover art should be stored after queue processing"


@pytest.mark.live("lastfm")
@pytest.mark.asyncio
@skip_no_lastfm_key
async def test_lastfm_live_coverart(bootstrap):  # pylint: disable=redefined-outer-name
    """live: album cover art is downloaded for Nine Inch Nails - The Downward Spiral"""
    plugin = _setup_live_plugin(bootstrap)
    bootstrap.cparser.setValue("lastfm/coverart", True)
    result = await plugin.download_async(
        {
            "artist": "Nine Inch Nails",
            "album": "The Downward Spiral",
            "imagecacheartist": "nineinchnails",
        },
    )
    await nowplaying.datacache.get_client().process_queue(provider="cdn")

    assert result is not None
    keys = await nowplaying.datacache.get_client().storage.get_cache_keys_for_identifier(
        "nineinchnails_thedownwardspiral", "front_cover"
    )
    assert keys, "Cover art should be downloaded and stored"


@pytest.mark.asyncio
async def test_lastfm_contributes_alongside_other_websites(bootstrap):
    """Another provider's websites must not silence last.fm.

    _artist_extras() merges the lists rather than keeping one, so declining
    here could only lose the last.fm page.
    """
    plugin = _setup_plugin(bootstrap)

    with respx.mock(using="httpcore2", assert_all_called=False) as mock_http:
        mock_http.get(WNP_MOCK_URL).mock(return_value=httpx.Response(200, json=WNP_MOCK_RESPONSE))
        result = await plugin.download_async(
            {
                "artist": "WNP Mock Artist",
                "imagecacheartist": "wnpmockartist",
                "artistwebsites": ["https://www.discogs.com/artist/1"],
            },
        )

    assert result is not None
    assert result["artistwebsites"] == ["https://www.last.fm/music/WNP+Mock+Artist"]


@pytest.mark.parametrize(
    "given,expected",
    [
        (
            "https://www.last.fm/music/+noredirect/Bj%C3%B6rk",
            "https://www.last.fm/music/Bj%C3%B6rk",
        ),
        ("https://www.last.fm/music/Blondie", "https://www.last.fm/music/Blondie"),
    ],
)
@pytest.mark.asyncio
async def test_lastfm_website_drops_noredirect(
    bootstrap: nowplaying.config.ConfigFile, given: str, expected: str
) -> None:
    """last.fm's +noredirect link becomes the plain page URL other providers use"""
    plugin = _setup_plugin(bootstrap)
    response = {"artist": {**WNP_MOCK_RESPONSE["artist"], "url": given}}

    with respx.mock(using="httpcore2", assert_all_called=False) as mock_http:
        mock_http.get(WNP_MOCK_URL).mock(return_value=httpx.Response(200, json=response))
        result = await plugin.download_async(
            {"artist": "WNP Mock Artist", "imagecacheartist": "wnpmockartist"},
        )

    assert result is not None
    assert result["artistwebsites"] == [expected]


_MOCK_ARTIST = WNP_MOCK_RESPONSE["artist"]


@pytest.mark.parametrize(
    "response",
    [
        pytest.param([_MOCK_ARTIST], id="top-level-list"),
        pytest.param({"artist": [_MOCK_ARTIST]}, id="artist-list"),
        pytest.param({"artist": {**_MOCK_ARTIST, "url": ["x"]}}, id="url-list"),
        pytest.param({"artist": {**_MOCK_ARTIST, "bio": "text"}}, id="bio-string"),
        pytest.param({"artist": {**_MOCK_ARTIST, "bio": {"content": 1}}}, id="content-int"),
    ],
)
@pytest.mark.asyncio
async def test_lastfm_malformed_artist_reply_not_cached(
    bootstrap: nowplaying.config.ConfigFile, response: object
) -> None:
    """a malformed reply gives no result and is asked for again next time"""
    plugin = _setup_plugin(bootstrap)
    metadata = {"artist": "WNP Mock Artist", "imagecacheartist": "wnpmockartist"}

    with respx.mock(using="httpcore2", assert_all_called=False) as mock_http:
        route = mock_http.get(WNP_MOCK_URL).mock(return_value=httpx.Response(200, json=response))
        assert await plugin.download_async(dict(metadata)) is None
        assert await plugin.download_async(dict(metadata)) is None

    assert route.call_count == 2


@pytest.mark.parametrize(
    "response",
    [
        pytest.param({"album": ["x"]}, id="album-list"),
        pytest.param({"album": {"image": "x"}}, id="image-string"),
        pytest.param({"album": {"image": ["x"]}}, id="image-entry-string"),
        pytest.param({"album": {"image": [{"#text": 1}]}}, id="text-int"),
    ],
)
@pytest.mark.asyncio
async def test_lastfm_malformed_album_reply_not_cached(
    bootstrap: nowplaying.config.ConfigFile, response: object
) -> None:
    """a malformed album reply is not cached and is asked for again next time"""
    plugin = _setup_plugin(bootstrap)
    bootstrap.cparser.setValue("lastfm/coverart", True)
    metadata = {
        "artist": "WNP Mock Artist",
        "album": "WNP Mock Album",
        "imagecacheartist": "wnpmockartist",
    }

    with respx.mock(using="httpcore2", assert_all_called=False) as mock_http:
        mock_http.get(WNP_MOCK_URL).mock(return_value=httpx.Response(200, json=WNP_MOCK_RESPONSE))
        route = mock_http.get(WNP_MOCK_ALBUM_URL).mock(
            return_value=httpx.Response(200, json=response)
        )
        await plugin.download_async(dict(metadata))
        await plugin.download_async(dict(metadata))

    assert route.call_count == 2
