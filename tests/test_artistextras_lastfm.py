#!/usr/bin/env python3
"""test artistextras lastfm plugin"""

import logging
import os
import urllib.parse

import aiointercept
import pytest
from utils_artistextras import FakeImageCache, configuresettings, skip_no_lastfm_key

import nowplaying.apicache
import nowplaying.artistextras.lastfm
import nowplaying.config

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


NIN_URL = _artist_url("Nine Inch Nails")
XYZ_URL = _artist_url("XYZ Nonexistent Artist XYZ")
NIN_ALBUM_URL = _album_url("Nine Inch Nails", "The Downward Spiral")
COVER_IMAGE_URL = "https://lastfm.freetls.fastly.net/i/u/300x300/cover.jpg"

NIN_ALBUM_RESPONSE = {
    "album": {
        "name": "The Downward Spiral",
        "artist": "Nine Inch Nails",
        "url": "https://www.last.fm/music/Nine+Inch+Nails/The+Downward+Spiral",
        "image": [
            {"#text": "https://lastfm.freetls.fastly.net/i/u/34s/cover.jpg", "size": "small"},
            {"#text": "https://lastfm.freetls.fastly.net/i/u/64s/cover.jpg", "size": "medium"},
            {"#text": "https://lastfm.freetls.fastly.net/i/u/174s/cover.jpg", "size": "large"},
            {"#text": COVER_IMAGE_URL, "size": "extralarge"},
            {"#text": COVER_IMAGE_URL, "size": "mega"},
        ],
    }
}

NIN_RESPONSE = {
    "artist": {
        "name": "Nine Inch Nails",
        "url": "https://www.last.fm/music/Nine+Inch+Nails",
        "bio": {
            "summary": "Nine Inch Nails is an American industrial rock band.",
            "content": (
                "Nine Inch Nails (abbreviated as NIN) is an American industrial rock band "
                "formed in Cleveland, Ohio in 1988. Trent Reznor is the primary member. "
                '<a href="https://www.last.fm/music/Nine+Inch+Nails">Read more on Last.fm</a>'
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
    plugin = nowplaying.artistextras.lastfm.Plugin(config=config)
    imagecache = FakeImageCache()
    return plugin, imagecache


@pytest.mark.asyncio
async def test_lastfm_disabled(bootstrap):
    """disabled plugin returns None"""
    plugin, imagecache = _setup_plugin(bootstrap)
    bootstrap.cparser.setValue("lastfm/enabled", False)
    result = await plugin.download_async(
        {"artist": "Nine Inch Nails", "imagecacheartist": "nineinchnails"},
        imagecache=imagecache,
    )
    assert result is None


@pytest.mark.asyncio
async def test_lastfm_no_apikey(bootstrap):
    """missing API key returns None"""
    plugin, imagecache = _setup_plugin(bootstrap)
    bootstrap.cparser.setValue("lastfm/apikey", "")
    result = await plugin.download_async(
        {"artist": "Nine Inch Nails", "imagecacheartist": "nineinchnails"},
        imagecache=imagecache,
    )
    assert result is None


@pytest.mark.asyncio
async def test_lastfm_no_artist(bootstrap):
    """missing artist returns None"""
    plugin, imagecache = _setup_plugin(bootstrap)
    result = await plugin.download_async({"title": "Hurt"}, imagecache=imagecache)
    assert result is None


@pytest.mark.asyncio
async def test_lastfm_bio_and_website(bootstrap, aiointercept_mock):
    """successful fetch returns bio and website"""
    plugin, imagecache = _setup_plugin(bootstrap)

    aiointercept_mock.get(NIN_URL, payload=NIN_RESPONSE)

    result = await plugin.download_async(
        {"artist": "Nine Inch Nails", "imagecacheartist": "nineinchnails"},
        imagecache=imagecache,
    )

    assert result is not None
    assert result["artistlongbio"]
    assert "Read more on Last.fm" not in result["artistlongbio"]
    assert result["artistwebsites"] == ["https://www.last.fm/music/Nine+Inch+Nails"]


@pytest.mark.asyncio
async def test_lastfm_bio_stripped(bootstrap, aiointercept_mock):
    """Last.fm attribution is stripped from bio"""
    plugin, _ = _setup_plugin(bootstrap)

    aiointercept_mock.get(NIN_URL, payload=NIN_RESPONSE)
    result = await plugin.download_async(
        {"artist": "Nine Inch Nails", "imagecacheartist": "nineinchnails"},
    )

    assert result is not None
    assert "Read more on Last.fm" not in result["artistlongbio"]
    assert "Nine Inch Nails" in result["artistlongbio"]


@pytest.mark.asyncio
async def test_lastfm_bio_disabled(bootstrap, aiointercept_mock):
    """bio disabled returns only website"""
    plugin, imagecache = _setup_plugin(bootstrap)
    bootstrap.cparser.setValue("lastfm/bio", False)

    aiointercept_mock.get(NIN_URL, payload=NIN_RESPONSE)
    result = await plugin.download_async(
        {"artist": "Nine Inch Nails", "imagecacheartist": "nineinchnails"},
        imagecache=imagecache,
    )

    assert result is not None
    assert "artistlongbio" not in result
    assert result["artistwebsites"]


@pytest.mark.asyncio
async def test_lastfm_websites_disabled(bootstrap, aiointercept_mock):
    """websites disabled returns only bio"""
    plugin, imagecache = _setup_plugin(bootstrap)
    bootstrap.cparser.setValue("lastfm/websites", False)

    aiointercept_mock.get(NIN_URL, payload=NIN_RESPONSE)
    result = await plugin.download_async(
        {"artist": "Nine Inch Nails", "imagecacheartist": "nineinchnails"},
        imagecache=imagecache,
    )

    assert result is not None
    assert result["artistlongbio"]
    assert "artistwebsites" not in result


@pytest.mark.asyncio
async def test_lastfm_existing_bio_not_overwritten(bootstrap, aiointercept_mock):
    """does not overwrite existing artistlongbio"""
    plugin, imagecache = _setup_plugin(bootstrap)

    aiointercept_mock.get(NIN_URL, payload=NIN_RESPONSE)
    result = await plugin.download_async(
        {
            "artist": "Nine Inch Nails",
            "imagecacheartist": "nineinchnails",
            "artistlongbio": "already set",
        },
        imagecache=imagecache,
    )

    # Only websites should be returned; bio was already set
    assert result is not None
    assert "artistlongbio" not in result
    assert result["artistwebsites"]


@pytest.mark.asyncio
async def test_lastfm_api_error(bootstrap, aiointercept_mock):
    """Last.fm API error response returns None"""
    plugin, imagecache = _setup_plugin(bootstrap)

    aiointercept_mock.get(
        XYZ_URL,
        payload={"error": 6, "message": "Artist not found"},
    )
    result = await plugin.download_async(
        {"artist": "XYZ Nonexistent Artist XYZ", "imagecacheartist": "xyz"},
        imagecache=imagecache,
    )

    assert result is None


@pytest.mark.asyncio
async def test_lastfm_http_error(bootstrap, isolated_api_cache, aiointercept_mock):  # pylint: disable=redefined-outer-name
    """HTTP error returns None without raising"""
    plugin, imagecache = _setup_plugin(bootstrap)

    original_cache = nowplaying.apicache._global_cache_instance  # pylint: disable=protected-access
    nowplaying.apicache.set_cache_instance(isolated_api_cache)

    try:
        aiointercept_mock.get(NIN_URL, status=503)
        result = await plugin.download_async(
            {"artist": "Nine Inch Nails", "imagecacheartist": "nineinchnails"},
            imagecache=imagecache,
        )

        assert result is None
    finally:
        nowplaying.apicache.set_cache_instance(original_cache)


PRO_REQUIRED_BODY = {
    "message": (
        "Pro Required - The owner of this API key must have an active Pro subscription"
        " to call this method"
    ),
    "error": 33,
}


@pytest.mark.asyncio
async def test_lastfm_pro_required_warns_and_not_cached(  # pylint: disable=redefined-outer-name
    bootstrap: nowplaying.config.ConfigFile,
    isolated_api_cache: nowplaying.apicache.APIResponseCache,
    aiointercept_mock: aiointercept.aiointercept,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """403 error 33 logs the Pro warning every time and is not cached"""
    plugin, imagecache = _setup_plugin(bootstrap)
    metadata = {"artist": "Nine Inch Nails", "imagecacheartist": "nineinchnails"}

    original_cache = nowplaying.apicache._global_cache_instance  # pylint: disable=protected-access
    nowplaying.apicache.set_cache_instance(isolated_api_cache)

    try:
        route = aiointercept_mock.get(NIN_URL, status=403, payload=PRO_REQUIRED_BODY, repeat=2)
        with caplog.at_level(logging.WARNING):
            assert await plugin.download_async(dict(metadata), imagecache=imagecache) is None
            assert await plugin.download_async(dict(metadata), imagecache=imagecache) is None

        assert route.call_count == 2
        warnings = [rec.getMessage() for rec in caplog.records if rec.levelno >= logging.WARNING]
        assert len(warnings) == 2
        assert all("Last.fm Pro" in msg for msg in warnings)
        assert "HTTP error" not in caplog.text

        # once the key is upgraded the next lookup succeeds without a restart
        aiointercept_mock.get(NIN_URL, payload=NIN_RESPONSE)
        result = await plugin.download_async(dict(metadata), imagecache=imagecache)

        assert result is not None
        assert result["artistlongbio"]
    finally:
        nowplaying.apicache.set_cache_instance(original_cache)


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
async def test_lastfm_403_not_pro_required(  # pylint: disable=redefined-outer-name
    bootstrap: nowplaying.config.ConfigFile,
    isolated_api_cache: nowplaying.apicache.APIResponseCache,
    aiointercept_mock: aiointercept.aiointercept,
    caplog: pytest.LogCaptureFixture,
    body: bytes,
) -> None:
    """403 without error 33 keeps the generic HTTP error"""
    plugin, imagecache = _setup_plugin(bootstrap)

    original_cache = nowplaying.apicache._global_cache_instance  # pylint: disable=protected-access
    nowplaying.apicache.set_cache_instance(isolated_api_cache)

    try:
        aiointercept_mock.get(NIN_URL, status=403, body=body)
        with caplog.at_level(logging.WARNING):
            result = await plugin.download_async(
                {"artist": "Nine Inch Nails", "imagecacheartist": "nineinchnails"},
                imagecache=imagecache,
            )

        assert result is None
        assert "Last.fm HTTP error 403" in caplog.text
        assert "Last.fm Pro" not in caplog.text
    finally:
        nowplaying.apicache.set_cache_instance(original_cache)


@pytest.mark.asyncio
async def test_lastfm_album_pro_required(
    bootstrap: nowplaying.config.ConfigFile,
    aiointercept_mock: aiointercept.aiointercept,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """album.getinfo 403 error 33 logs the Pro warning instead of the HTTP error"""
    plugin, _ = _setup_plugin(bootstrap)

    aiointercept_mock.get(NIN_ALBUM_URL, status=403, payload=PRO_REQUIRED_BODY)
    with caplog.at_level(logging.WARNING):
        result = await plugin._fetch_album_async(  # pylint: disable=protected-access
            TEST_APIKEY, "Nine Inch Nails", "The Downward Spiral"
        )

    assert result is None
    assert "Last.fm Pro" in caplog.text
    assert "album HTTP error" not in caplog.text


@pytest.mark.asyncio
async def test_lastfm_both_disabled_returns_none(bootstrap, aiointercept_mock):
    """both bio and websites disabled returns None"""
    plugin, imagecache = _setup_plugin(bootstrap)
    bootstrap.cparser.setValue("lastfm/bio", False)
    bootstrap.cparser.setValue("lastfm/websites", False)

    aiointercept_mock.get(NIN_URL, payload=NIN_RESPONSE)
    result = await plugin.download_async(
        {"artist": "Nine Inch Nails", "imagecacheartist": "nineinchnails"},
        imagecache=imagecache,
    )

    assert result is None


def test_lastfm_providerinfo(bootstrap):
    """providerinfo returns expected fields"""
    plugin, _ = _setup_plugin(bootstrap)
    info = plugin.providerinfo()
    assert "artistlongbio" in info
    assert "artistwebsites" in info


@pytest.mark.asyncio
async def test_lastfm_lang_returned(bootstrap, isolated_api_cache, aiointercept_mock):  # pylint: disable=redefined-outer-name
    """non-English lang is requested and bio uses that language"""
    original_cache = nowplaying.apicache._global_cache_instance  # pylint: disable=protected-access
    nowplaying.apicache.set_cache_instance(isolated_api_cache)

    try:
        plugin, imagecache = _setup_plugin(bootstrap, lang="de")
        de_url = _artist_url("Nine Inch Nails", lang="de")

        de_response = {
            "artist": {
                "name": "Nine Inch Nails",
                "url": "https://www.last.fm/music/Nine+Inch+Nails",
                "bio": {
                    "content": "Nine Inch Nails"
                    " ist eine US-amerikanische Industrialrock-Band."  # codespell:ignore
                },
            }
        }

        aiointercept_mock.get(de_url, payload=de_response)
        result = await plugin.download_async(
            {"artist": "Nine Inch Nails", "imagecacheartist": "nineinchnails"},
            imagecache=imagecache,
        )

        assert result is not None
        assert "Industrialrock" in result["artistlongbio"]
    finally:
        nowplaying.apicache.set_cache_instance(original_cache)


@pytest.mark.asyncio
async def test_lastfm_lang_fallback_to_en(bootstrap, isolated_api_cache, aiointercept_mock):  # pylint: disable=redefined-outer-name
    """empty bio in requested lang falls back to English when enabled"""
    original_cache = nowplaying.apicache._global_cache_instance  # pylint: disable=protected-access
    nowplaying.apicache.set_cache_instance(isolated_api_cache)

    try:
        plugin, imagecache = _setup_plugin(bootstrap, lang="ko", en_fallback=True)
        ko_url = _artist_url("Nine Inch Nails", lang="ko")
        en_url = _artist_url("Nine Inch Nails", lang="en")

        ko_response = {
            "artist": {
                "name": "Nine Inch Nails",
                "url": "https://www.last.fm/music/Nine+Inch+Nails",
                "bio": {"content": ""},  # no Korean bio
            }
        }

        aiointercept_mock.get(ko_url, payload=ko_response)
        aiointercept_mock.get(en_url, payload=NIN_RESPONSE)
        result = await plugin.download_async(
            {"artist": "Nine Inch Nails", "imagecacheartist": "nineinchnails"},
            imagecache=imagecache,
        )

        assert result is not None
        assert result["artistlongbio"]
        assert "Nine Inch Nails" in result["artistlongbio"]
    finally:
        nowplaying.apicache.set_cache_instance(original_cache)


@pytest.mark.asyncio
async def test_lastfm_lang_fallback_null_bio(  # pylint: disable=redefined-outer-name
    bootstrap: nowplaying.config.ConfigFile,
    isolated_api_cache: nowplaying.apicache.APIResponseCache,
    aiointercept_mock: aiointercept.aiointercept,
) -> None:
    """an English reply with a null bio leaves no bio but keeps the website"""
    original_cache = nowplaying.apicache._global_cache_instance  # pylint: disable=protected-access
    nowplaying.apicache.set_cache_instance(isolated_api_cache)

    try:
        plugin, imagecache = _setup_plugin(bootstrap, lang="ko", en_fallback=True)
        ko_response = {"artist": {**NIN_RESPONSE["artist"], "bio": {"content": ""}}}
        en_response = {"artist": {**NIN_RESPONSE["artist"], "bio": None}}

        aiointercept_mock.get(_artist_url("Nine Inch Nails", lang="ko"), payload=ko_response)
        aiointercept_mock.get(_artist_url("Nine Inch Nails", lang="en"), payload=en_response)
        result = await plugin.download_async(
            {"artist": "Nine Inch Nails", "imagecacheartist": "nineinchnails"},
            imagecache=imagecache,
        )

        assert result == {"artistwebsites": ["https://www.last.fm/music/Nine+Inch+Nails"]}
    finally:
        nowplaying.apicache.set_cache_instance(original_cache)


@pytest.mark.asyncio
async def test_lastfm_lang_no_fallback(bootstrap, isolated_api_cache, aiointercept_mock):  # pylint: disable=redefined-outer-name
    """empty bio in requested lang returns no bio when fallback is disabled"""
    original_cache = nowplaying.apicache._global_cache_instance  # pylint: disable=protected-access
    nowplaying.apicache.set_cache_instance(isolated_api_cache)

    try:
        plugin, imagecache = _setup_plugin(bootstrap, lang="ko", en_fallback=False)
        ko_url = _artist_url("Nine Inch Nails", lang="ko")

        ko_response = {
            "artist": {
                "name": "Nine Inch Nails",
                "url": "https://www.last.fm/music/Nine+Inch+Nails",
                "bio": {"content": ""},
            }
        }

        aiointercept_mock.get(ko_url, payload=ko_response)
        result = await plugin.download_async(
            {"artist": "Nine Inch Nails", "imagecacheartist": "nineinchnails"},
            imagecache=imagecache,
        )

        # website should still be returned even with no bio
        assert result is not None
        assert "artistlongbio" not in result
        assert result["artistwebsites"]
    finally:
        nowplaying.apicache.set_cache_instance(original_cache)


def _setup_live_plugin(bootstrap, lang: str = "en", en_fallback: bool = True):
    """Set up plugin with real API key from environment"""
    config = bootstrap
    configuresettings("lastfm", config.cparser)
    config.cparser.setValue("lastfm/apikey", os.environ["LASTFM_API_KEY"])
    config.cparser.setValue("lastfm/bio_lang", lang)
    config.cparser.setValue("lastfm/bio_lang_en_fallback", en_fallback)
    plugin = nowplaying.artistextras.lastfm.Plugin(config=config)
    imagecache = FakeImageCache()
    return plugin, imagecache


@pytest.mark.asyncio
@skip_no_lastfm_key
async def test_lastfm_live_bio_and_website(bootstrap):
    """live: successful fetch returns bio and website for Nine Inch Nails"""
    plugin, imagecache = _setup_live_plugin(bootstrap)

    result = await plugin.download_async(
        {"artist": "Nine Inch Nails", "imagecacheartist": "nineinchnails"},
        imagecache=imagecache,
    )

    assert result is not None
    assert result.get("artistlongbio")
    assert "Read more on Last.fm" not in result["artistlongbio"]
    assert result.get("artistwebsites")
    assert any("last.fm" in url for url in result["artistwebsites"])


@pytest.mark.asyncio
@skip_no_lastfm_key
async def test_lastfm_live_cache_consistency(bootstrap, isolated_api_cache):  # pylint: disable=redefined-outer-name
    """live: two calls return identical data (cache hit on second)"""
    original_cache = nowplaying.apicache._global_cache_instance  # pylint: disable=protected-access
    nowplaying.apicache.set_cache_instance(isolated_api_cache)

    try:
        plugin, imagecache = _setup_live_plugin(bootstrap)
        metadata = {"artist": "Nine Inch Nails", "imagecacheartist": "nineinchnails"}

        result1 = await plugin.download_async(metadata.copy(), imagecache=imagecache)
        result2 = await plugin.download_async(metadata.copy(), imagecache=imagecache)

        assert result1 == result2
    finally:
        nowplaying.apicache.set_cache_instance(original_cache)


@pytest.mark.asyncio
@skip_no_lastfm_key
async def test_lastfm_live_unknown_artist(bootstrap):
    """live: unknown artist returns None gracefully"""
    plugin, imagecache = _setup_live_plugin(bootstrap)

    try:
        result = await plugin.download_async(
            {"artist": "XYZ Nonexistent Artist XYZ 99999", "imagecacheartist": "xyz"},
            imagecache=imagecache,
        )
        assert result is None
    except Exception as exc:  # pylint: disable=broad-exception-caught
        pytest.fail(f"Plugin raised exception for unknown artist: {exc}")


@pytest.mark.asyncio
@skip_no_lastfm_key
async def test_lastfm_live_lang_fallback(bootstrap, isolated_api_cache):  # pylint: disable=redefined-outer-name
    """live: Korean lang with EN fallback returns English bio for NIN (no Korean bio exists)"""
    original_cache = nowplaying.apicache._global_cache_instance  # pylint: disable=protected-access
    nowplaying.apicache.set_cache_instance(isolated_api_cache)

    try:
        plugin, imagecache = _setup_live_plugin(bootstrap, lang="ko", en_fallback=True)
        result = await plugin.download_async(
            {"artist": "Nine Inch Nails", "imagecacheartist": "nineinchnails"},
            imagecache=imagecache,
        )

        assert result is not None
        assert result.get("artistlongbio"), "Expected English fallback bio"
    finally:
        nowplaying.apicache.set_cache_instance(original_cache)


@pytest.mark.asyncio
async def test_lastfm_coverart_queued(bootstrap, aiointercept_mock):
    """album cover art URL is queued in imagecache when album is present"""
    plugin, imagecache = _setup_plugin(bootstrap)
    bootstrap.cparser.setValue("lastfm/coverart", True)

    aiointercept_mock.get(NIN_URL, payload=NIN_RESPONSE)
    aiointercept_mock.get(NIN_ALBUM_URL, payload=NIN_ALBUM_RESPONSE)
    result = await plugin.download_async(
        {
            "artist": "Nine Inch Nails",
            "album": "The Downward Spiral",
            "imagecacheartist": "nineinchnails",
        },
        imagecache=imagecache,
    )

    assert result is not None
    identifier = "Nine Inch Nails_The Downward Spiral"
    assert identifier in imagecache.urls
    assert imagecache.urls[identifier]["front_cover"] == [COVER_IMAGE_URL]


@pytest.mark.asyncio
async def test_lastfm_coverart_disabled(bootstrap, aiointercept_mock):
    """album cover art is not fetched when coverart setting is disabled"""
    plugin, imagecache = _setup_plugin(bootstrap)
    bootstrap.cparser.setValue("lastfm/coverart", False)

    aiointercept_mock.get(NIN_URL, payload=NIN_RESPONSE)
    result = await plugin.download_async(
        {
            "artist": "Nine Inch Nails",
            "album": "The Downward Spiral",
            "imagecacheartist": "nineinchnails",
        },
        imagecache=imagecache,
    )

    assert result is not None
    assert "Nine Inch Nails_The Downward Spiral" not in imagecache.urls


@pytest.mark.asyncio
async def test_lastfm_coverart_skipped_when_coverimageraw_present(bootstrap, aiointercept_mock):
    """album cover art fetch is skipped when coverimageraw already in metadata"""
    plugin, imagecache = _setup_plugin(bootstrap)
    bootstrap.cparser.setValue("lastfm/coverart", True)

    aiointercept_mock.get(NIN_URL, payload=NIN_RESPONSE)
    result = await plugin.download_async(
        {
            "artist": "Nine Inch Nails",
            "album": "The Downward Spiral",
            "imagecacheartist": "nineinchnails",
            "coverimageraw": b"\xff\xd8\xff",
        },
        imagecache=imagecache,
    )

    assert result is not None
    # No album.getinfo call was made; imagecache should not have front_cover queued
    assert "Nine Inch Nails_The Downward Spiral" not in imagecache.urls


@pytest.mark.asyncio
async def test_lastfm_coverart_no_album(bootstrap, aiointercept_mock):
    """album cover art fetch is skipped when no album in metadata"""
    plugin, imagecache = _setup_plugin(bootstrap)
    bootstrap.cparser.setValue("lastfm/coverart", True)

    aiointercept_mock.get(NIN_URL, payload=NIN_RESPONSE)
    result = await plugin.download_async(
        {"artist": "Nine Inch Nails", "imagecacheartist": "nineinchnails"},
        imagecache=imagecache,
    )

    assert result is not None
    assert not imagecache.urls


@pytest.mark.asyncio
async def test_lastfm_coverart_album_api_error(bootstrap, isolated_api_cache, aiointercept_mock):  # pylint: disable=redefined-outer-name
    """album API error does not prevent artist data from being returned"""
    original_cache = nowplaying.apicache._global_cache_instance  # pylint: disable=protected-access
    nowplaying.apicache.set_cache_instance(isolated_api_cache)

    try:
        plugin, imagecache = _setup_plugin(bootstrap)
        bootstrap.cparser.setValue("lastfm/coverart", True)

        aiointercept_mock.get(NIN_URL, payload=NIN_RESPONSE)
        aiointercept_mock.get(NIN_ALBUM_URL, payload={"error": 6, "message": "Album not found"})
        result = await plugin.download_async(
            {
                "artist": "Nine Inch Nails",
                "album": "The Downward Spiral",
                "imagecacheartist": "nineinchnails",
            },
            imagecache=imagecache,
        )

        assert result is not None
        assert result.get("artistlongbio") or result.get("artistwebsites")
        assert "Nine Inch Nails_The Downward Spiral" not in imagecache.urls
    finally:
        nowplaying.apicache.set_cache_instance(original_cache)


@pytest.mark.asyncio
async def test_lastfm_coverart_with_album_mbid(bootstrap, aiointercept_mock):
    """album cover art uses MBID-based URL when musicbrainzalbumid is present"""
    plugin, imagecache = _setup_plugin(bootstrap)
    bootstrap.cparser.setValue("lastfm/coverart", True)
    album_mbid = "12345678-1234-1234-1234-123456789abc"
    mbid_url = _album_mbid_url(album_mbid)

    aiointercept_mock.get(NIN_URL, payload=NIN_RESPONSE)
    aiointercept_mock.get(mbid_url, payload=NIN_ALBUM_RESPONSE)
    result = await plugin.download_async(
        {
            "artist": "Nine Inch Nails",
            "album": "The Downward Spiral",
            "imagecacheartist": "nineinchnails",
            "musicbrainzalbumid": album_mbid,
        },
        imagecache=imagecache,
    )

    assert result is not None
    identifier = "Nine Inch Nails_The Downward Spiral"
    assert identifier in imagecache.urls
    assert imagecache.urls[identifier]["front_cover"] == [COVER_IMAGE_URL]


@pytest.mark.asyncio
@skip_no_lastfm_key
async def test_lastfm_live_coverart(bootstrap, isolated_api_cache):  # pylint: disable=redefined-outer-name
    """live: album cover art URL is queued for Nine Inch Nails - The Downward Spiral"""
    original_cache = nowplaying.apicache._global_cache_instance  # pylint: disable=protected-access
    nowplaying.apicache.set_cache_instance(isolated_api_cache)

    try:
        plugin, imagecache = _setup_live_plugin(bootstrap)
        bootstrap.cparser.setValue("lastfm/coverart", True)
        result = await plugin.download_async(
            {
                "artist": "Nine Inch Nails",
                "album": "The Downward Spiral",
                "imagecacheartist": "nineinchnails",
            },
            imagecache=imagecache,
        )

        identifier = "Nine Inch Nails_The Downward Spiral"
        assert result is not None
        assert identifier in imagecache.urls, "Expected cover art to be queued"
        assert imagecache.urls[identifier].get("front_cover"), "Expected front_cover URL list"
    finally:
        nowplaying.apicache.set_cache_instance(original_cache)


@pytest.mark.asyncio
async def test_lastfm_contributes_alongside_other_websites(bootstrap, aiointercept_mock):
    """Another provider's websites must not silence last.fm.

    _artist_extras() merges the lists rather than keeping one, so declining
    here could only lose the last.fm page.
    """
    plugin, imagecache = _setup_plugin(bootstrap)

    aiointercept_mock.get(NIN_URL, payload=NIN_RESPONSE)
    result = await plugin.download_async(
        {
            "artist": "Nine Inch Nails",
            "imagecacheartist": "nineinchnails",
            "artistwebsites": ["https://www.discogs.com/artist/1"],
        },
        imagecache=imagecache,
    )

    assert result is not None
    assert result["artistwebsites"] == ["https://www.last.fm/music/Nine+Inch+Nails"]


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
async def test_lastfm_website_drops_noredirect(  # pylint: disable=redefined-outer-name
    bootstrap: nowplaying.config.ConfigFile,
    isolated_api_cache: nowplaying.apicache.APIResponseCache,
    aiointercept_mock: aiointercept.aiointercept,
    given: str,
    expected: str,
) -> None:
    """last.fm's +noredirect link becomes the plain page URL other providers use"""
    original_cache = nowplaying.apicache._global_cache_instance  # pylint: disable=protected-access
    nowplaying.apicache.set_cache_instance(isolated_api_cache)

    try:
        plugin, imagecache = _setup_plugin(bootstrap)
        response = {"artist": {**NIN_RESPONSE["artist"], "url": given}}
        aiointercept_mock.get(NIN_URL, payload=response)
        result = await plugin.download_async(
            {"artist": "Nine Inch Nails", "imagecacheartist": "nineinchnails"},
            imagecache=imagecache,
        )

        assert result is not None
        assert result["artistwebsites"] == [expected]
    finally:
        nowplaying.apicache.set_cache_instance(original_cache)


_NIN_ARTIST = NIN_RESPONSE["artist"]


@pytest.mark.parametrize(
    "response",
    [
        pytest.param([_NIN_ARTIST], id="top-level-list"),
        pytest.param({"artist": [_NIN_ARTIST]}, id="artist-list"),
        pytest.param({"artist": {**_NIN_ARTIST, "url": ["x"]}}, id="url-list"),
        pytest.param({"artist": {**_NIN_ARTIST, "bio": "text"}}, id="bio-string"),
        pytest.param({"artist": {**_NIN_ARTIST, "bio": {"content": 1}}}, id="content-int"),
    ],
)
@pytest.mark.asyncio
async def test_lastfm_malformed_artist_reply_not_cached(  # pylint: disable=redefined-outer-name
    bootstrap: nowplaying.config.ConfigFile,
    isolated_api_cache: nowplaying.apicache.APIResponseCache,
    aiointercept_mock: aiointercept.aiointercept,
    response: object,
) -> None:
    """a malformed reply gives no result and is asked for again next time"""
    original_cache = nowplaying.apicache._global_cache_instance  # pylint: disable=protected-access
    nowplaying.apicache.set_cache_instance(isolated_api_cache)

    try:
        plugin, imagecache = _setup_plugin(bootstrap)
        metadata = {"artist": "Nine Inch Nails", "imagecacheartist": "nineinchnails"}
        route = aiointercept_mock.get(NIN_URL, payload=response, repeat=2)
        assert await plugin.download_async(dict(metadata), imagecache=imagecache) is None
        assert await plugin.download_async(dict(metadata), imagecache=imagecache) is None

        assert route.call_count == 2
    finally:
        nowplaying.apicache.set_cache_instance(original_cache)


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
async def test_lastfm_malformed_album_reply_not_cached(  # pylint: disable=redefined-outer-name
    bootstrap: nowplaying.config.ConfigFile,
    isolated_api_cache: nowplaying.apicache.APIResponseCache,
    aiointercept_mock: aiointercept.aiointercept,
    response: object,
) -> None:
    """a malformed album reply is not cached and is asked for again next time"""
    original_cache = nowplaying.apicache._global_cache_instance  # pylint: disable=protected-access
    nowplaying.apicache.set_cache_instance(isolated_api_cache)

    try:
        plugin, imagecache = _setup_plugin(bootstrap)
        bootstrap.cparser.setValue("lastfm/coverart", True)
        metadata = {
            "artist": "Nine Inch Nails",
            "album": "The Downward Spiral",
            "imagecacheartist": "nineinchnails",
        }
        aiointercept_mock.get(NIN_URL, payload=NIN_RESPONSE)
        route = aiointercept_mock.get(NIN_ALBUM_URL, payload=response, repeat=2)
        await plugin.download_async(dict(metadata), imagecache=imagecache)
        await plugin.download_async(dict(metadata), imagecache=imagecache)

        assert route.call_count == 2
    finally:
        nowplaying.apicache.set_cache_instance(original_cache)
