#!/usr/bin/env python3
"""test serato3 (legacy plugin)"""
# pylint: disable=protected-access

import logging
import os
import pathlib
import time
import unittest.mock
from datetime import datetime

import lxml.html
import pytest
import pytest_asyncio  # pylint: disable=import-error
import pytest_httpserver

import nowplaying.inputs.serato3  # pylint: disable=import-error
import nowplaying.serato.remote
import nowplaying.serato3.base
import nowplaying.serato3.handler

MONEYSTRING = "Money Thats What I Want"  # codespell:ignore


@pytest.fixture
def serato3_bootstrap(bootstrap):
    """bootstrap test"""
    config = bootstrap
    config.cparser.setValue("serato/interval", 0.0)
    config.cparser.setValue("serato/deckskip", None)
    config.cparser.sync()
    yield config


def touchdir(directory):
    """serato requires current session files to process"""
    files = {
        "1": "2021-02-06 15:14:57",
        "12": "2021-02-06 19:13:23",
        "66": "2021-02-07 00:27:26",
        "74": "2021-02-07 12:59:41",
        "80": "2021-02-07 23:21:04",
        "84": "2021-02-08 00:15:07",
    }
    for key, value in files.items():
        filepath = pathlib.Path(directory).joinpath(f"{key}.session")
        if not filepath.exists():
            continue
        utc_dt = datetime.fromisoformat(value)
        epochtime = (utc_dt - datetime(1970, 1, 1)).total_seconds()
        logging.debug("changing %s to %s", filepath, epochtime)
        os.utime(filepath, times=(epochtime, epochtime))


@pytest_asyncio.fixture
async def getserato3plugin(serato3_bootstrap, getroot, request):  # pylint: disable=redefined-outer-name
    """automated integration test"""
    config = serato3_bootstrap
    mark = request.node.get_closest_marker("serato3settings")
    if "mode" in mark.kwargs and "remote" in mark.kwargs["mode"]:
        config.cparser.setValue("serato/local", False)
        config.cparser.setValue("serato/url", mark.kwargs["url"])
    else:
        datadir = mark.kwargs["datadir"]
        config.cparser.setValue("serato/local", True)
        config.cparser.setValue("serato/libpath", os.path.join(getroot, "tests", datadir))
        if "mixmode" in mark.kwargs:
            config.cparser.setValue("serato/mixmode", mark.kwargs["mixmode"])
        touchdir(os.path.join(getroot, "tests", datadir, "History", "Sessions"))
    config.cparser.sync()
    plugin = nowplaying.inputs.serato3.Plugin(config=config)
    await plugin.start(testmode=True)
    yield plugin
    await plugin.stop()


def results(expected, metadata):
    """take a metadata result and compare to expected"""
    for expkey in expected:
        assert expkey in metadata
        assert expected[expkey] == metadata[expkey]
        del metadata[expkey]
    assert metadata == {}


@pytest.mark.serato3settings(mode="remote", url="https://localhost")
@pytest.mark.asyncio
async def test_serato3_remote2(getserato3plugin, getroot, httpserver):  # pylint: disable=redefined-outer-name
    """test serato3 remote"""
    plugin = getserato3plugin
    with open(
        os.path.join(getroot, "tests", "seratolive", "2025_05_27_dj_marcus_mcbride.html"),
        encoding="utf8",
    ) as inputfh:
        content = inputfh.readlines()
    httpserver.expect_request("/index.html").respond_with_data("".join(content))
    plugin.config.cparser.setValue("serato/url", httpserver.url_for("/index.html"))
    plugin.config.cparser.sync()
    metadata = await plugin.getplayingtrack()

    assert metadata["artist"] == "Barrett Strong"
    assert metadata["title"] == f"{MONEYSTRING} (CLEAN) (MM Edit)"
    assert "filename" not in metadata


@pytest.mark.asyncio
@pytest.mark.serato3settings(datadir="serato-2.4-mac", mixmode="oldest")
async def test_serato3_24_mac_oldest(getserato3plugin):  # pylint: disable=redefined-outer-name
    """automated integration test"""
    plugin = getserato3plugin
    metadata = await plugin.getplayingtrack()
    expected = {
        "album": "Mental Jewelry",
        "artist": "LĪVE",
        "bpm": 109,
        "date": "1991",
        "deck": 2,
        "filename": "/Users/aw/Music/songs/LĪVE/Mental Jewelry/08 Take My Anthem.mp3",
        "genre": "Rock",
        "key": "G#m",
        "label": "Radioactive Records",
        "title": "Take My Anthem",
    }
    results(expected, metadata)


@pytest.mark.asyncio
@pytest.mark.serato3settings(datadir="serato-2.4-mac", mixmode="newest")
async def test_serato3_24_mac_newest(getserato3plugin):  # pylint: disable=redefined-outer-name
    """automated integration test"""
    plugin = getserato3plugin
    metadata = await plugin.getplayingtrack()
    expected = {
        "album": "Secret Samadhi",
        "artist": "LĪVE",
        "bpm": 91,
        "date": "1997",
        "deck": 1,
        "filename": "/Users/aw/Music/songs/LĪVE/Secret Samadhi/02 Lakini's Juice.mp3",
        "genre": "Rock",
        "key": "C#m",
        "label": "Radioactive Records",
        "title": "Lakini's Juice",
    }
    results(expected, metadata)


@pytest.mark.asyncio
@pytest.mark.serato3settings(datadir="serato-2.5-win", mixmode="oldest")
async def test_serato3_25_win_oldest(getserato3plugin):  # pylint: disable=redefined-outer-name
    """automated integration test"""
    plugin = getserato3plugin
    metadata = await plugin.getplayingtrack()
    expected = {
        "album": "Directionless EP",
        "artist": "Broke For Free",
        "comments": "URL: http://freemusicarchive.org/music/Broke_For_Free/"
        "Directionless_EP/Broke_For_Free_-_Directionless_EP_-_01_Night_Owl\r\n"
        "Comments: http://freemusicarchive.org/\r\nCurator: WFMU\r\n"
        "Copyright: Creative Commons Attribution: http://creativecommons.org/licenses/by/3.0/",
        "date": "2011-01-18T11:15:40",
        "deck": 2,
        "filename": "C:\\Users\\aw\\Music\\Broke For Free - Night Owl.mp3",
        "genre": "Electronic",
        "title": "Night Owl",
    }
    results(expected, metadata)


@pytest.mark.asyncio
@pytest.mark.serato3settings(datadir="serato-2.5-win", mixmode="newest")
async def test_serato3_25_win_newest(getserato3plugin):  # pylint: disable=redefined-outer-name
    """automated integration test"""
    plugin = getserato3plugin
    metadata = await plugin.getplayingtrack()
    expected = {
        "album": "Ampex",
        "artist": "Bio Unit",
        "date": "2020",
        "deck": 1,
        "filename": "C:\\Users\\aw\\Music\\Bio Unit - Heaven.mp3",
        "genre": "Electronica",
        "title": "Heaven",
    }
    results(expected, metadata)


@pytest.mark.asyncio
@pytest.mark.serato3settings(datadir="seratotidal-win", mixmode="newest")
async def test_serato3_tidal_win_newest(getserato3plugin):  # pylint: disable=redefined-outer-name
    """automated integration test"""
    plugin = getserato3plugin
    metadata = await plugin.getplayingtrack()
    assert metadata["coverimageraw"] is not None
    del metadata["coverimageraw"]
    expected = {
        "album": "City of Gold",
        "artist": "Doomroar",
        "date": "2018",
        "deck": 2,
        "filename": "_85474382.tdl",
        "title": "Laser Evolution",
    }
    results(expected, metadata)


@pytest.mark.asyncio
@pytest.mark.serato3settings(datadir="serato-2.5-win")
async def test_serato3_nomixmode(getserato3plugin):  # pylint: disable=redefined-outer-name
    """test default mixmode"""
    plugin = getserato3plugin
    assert plugin.getmixmode() == "newest"


@pytest.mark.asyncio
@pytest.mark.serato3settings(datadir="serato-2.5-win")
async def test_serato3_localmixmodes(getserato3plugin):  # pylint: disable=redefined-outer-name
    """test local mixmodes"""
    plugin = getserato3plugin
    validmodes = plugin.validmixmodes()
    assert "newest" in validmodes
    assert "oldest" in validmodes
    mode = plugin.setmixmode("oldest")
    assert mode == "oldest"
    mode = plugin.setmixmode("fred")
    assert mode == "oldest"
    mode = plugin.setmixmode("newest")
    mode = plugin.getmixmode()
    assert mode == "newest"


@pytest.mark.asyncio
@pytest.mark.serato3settings(mode="remote", url="https://localhost.example.com")
async def test_serato3_remote1(getserato3plugin):  # pylint: disable=redefined-outer-name
    """test local mixmodes"""
    plugin = getserato3plugin
    validmodes = plugin.validmixmodes()
    assert "newest" in validmodes
    assert "oldest" not in validmodes
    mode = plugin.setmixmode("oldest")
    assert mode == "newest"
    mode = plugin.setmixmode("fred")
    assert mode == "newest"
    mode = plugin.getmixmode()
    assert mode == "newest"


# Unit tests for remote extraction methods
def test_remote_extract_by_js_id(getroot):  # pylint: disable=redefined-outer-name,protected-access
    """Test JavaScript track ID extraction method"""
    with open(
        os.path.join(getroot, "tests", "seratolive", "2025_05_27_dj_marcus_mcbride.html"),
        encoding="utf8",
    ) as inputfh:
        page_text = inputfh.read()

    tree = lxml.html.fromstring(page_text)

    handler = nowplaying.serato.remote.SeratoRemoteHandler("https://example.com")
    result = handler._extract_by_js_id(page_text, tree)
    assert result is not None
    assert "Barrett Strong" in result
    assert MONEYSTRING in result


def test_remote_extract_by_position(getroot):  # pylint: disable=redefined-outer-name,protected-access
    """Test positional XPath extraction method"""
    with open(
        os.path.join(getroot, "tests", "seratolive", "2025_05_27_dj_marcus_mcbride.html"),
        encoding="utf8",
    ) as inputfh:
        page_text = inputfh.read()

    tree = lxml.html.fromstring(page_text)

    result = nowplaying.serato.remote.SeratoRemoteHandler._extract_by_position(tree)
    assert result is not None
    assert "Barrett Strong" in result
    assert MONEYSTRING in result


def test_remote_extract_by_pattern(getroot):  # pylint: disable=redefined-outer-name,protected-access
    """Test pattern matching extraction method"""
    with open(
        os.path.join(getroot, "tests", "seratolive", "2025_05_27_dj_marcus_mcbride.html"),
        encoding="utf8",
    ) as inputfh:
        page_text = inputfh.read()

    tree = lxml.html.fromstring(page_text)

    result = nowplaying.serato.remote.SeratoRemoteHandler._extract_by_pattern(tree)
    assert result is not None
    assert "Barrett Strong" in result
    assert MONEYSTRING in result


def test_remote_extract_by_text_search(getroot):  # pylint: disable=redefined-outer-name,protected-access
    """Test text search extraction method"""
    with open(
        os.path.join(getroot, "tests", "seratolive", "2025_05_27_dj_marcus_mcbride.html"),
        encoding="utf8",
    ) as inputfh:
        page_text = inputfh.read()

    tree = lxml.html.fromstring(page_text)

    result = nowplaying.serato.remote.SeratoRemoteHandler._extract_by_text_search(tree)
    assert result is not None
    assert "Barrett Strong" in result
    assert MONEYSTRING in result


def test_remote_extract_fallback_order(getroot):  # pylint: disable=redefined-outer-name,protected-access
    """Test that extraction methods work in fallback order"""
    with open(
        os.path.join(getroot, "tests", "seratolive", "2025_05_27_dj_marcus_mcbride.html"),
        encoding="utf8",
    ) as inputfh:
        page_text = inputfh.read()

    tree = lxml.html.fromstring(page_text)

    # All methods should work with this test data
    handler = nowplaying.serato.remote.SeratoRemoteHandler("https://example.com")
    js_result = handler._extract_by_js_id(page_text, tree)
    pos_result = nowplaying.serato.remote.SeratoRemoteHandler._extract_by_position(tree)
    pattern_result = nowplaying.serato.remote.SeratoRemoteHandler._extract_by_pattern(tree)
    text_result = nowplaying.serato.remote.SeratoRemoteHandler._extract_by_text_search(tree)

    # All should find the same track
    assert js_result is not None
    assert pos_result is not None
    assert pattern_result is not None
    assert text_result is not None

    # They should all contain the expected content
    for result in [js_result, pos_result, pattern_result, text_result]:
        assert "Barrett Strong" in result
        assert MONEYSTRING in result


def test_remote_extract_edge_cases():  # pylint: disable=protected-access
    """Test edge cases for remote extraction methods"""
    # Test with empty/malformed data
    empty_tree = lxml.html.fromstring("<html></html>")

    # All methods should return None for empty content
    handler = nowplaying.serato.remote.SeratoRemoteHandler("https://example.com")
    assert handler._extract_by_js_id("no js data", empty_tree) is None
    assert nowplaying.serato.remote.SeratoRemoteHandler._extract_by_position(empty_tree) is None
    assert nowplaying.serato.remote.SeratoRemoteHandler._extract_by_pattern(empty_tree) is None
    assert nowplaying.serato.remote.SeratoRemoteHandler._extract_by_text_search(empty_tree) is None

    # Test with content that has tracks but malformed
    malformed_html = """<html><div class="playlist-track">
        <div class="playlist-trackname">Short</div>
    </div></html>"""
    malformed_tree = lxml.html.fromstring(malformed_html)

    # Pattern matching should fail on short content
    assert handler._extract_by_pattern(malformed_tree) is None


def _playlist_page(getroot: str) -> str:
    return pathlib.Path(
        getroot, "tests", "seratolive", "2025_05_27_dj_marcus_mcbride.html"
    ).read_text(encoding="utf8")


@pytest.mark.parametrize(
    "requested,expected",
    [
        (0.0, 10.0),
        (1.0, 10.0),
        (float("nan"), 10.0),
        (float("inf"), 10.0),
        (45.0, 45.0),
        (120.0, 60.0),
        (1e308, 60.0),
    ],
)
def test_remote_interval_bounds(requested: float, expected: float) -> None:
    """the interval stays between 10 seconds, as serato.com asks, and a minute"""
    handler = nowplaying.serato.remote.SeratoRemoteHandler("https://example.com", requested)
    assert handler.poll_interval == expected


@pytest.mark.asyncio
async def test_remote_fetches_once_per_interval(
    getroot: str, httpserver: pytest_httpserver.HTTPServer
) -> None:
    """polls inside the interval reuse the last track instead of fetching"""
    httpserver.expect_request("/playlist").respond_with_data(_playlist_page(getroot))
    handler = nowplaying.serato.remote.SeratoRemoteHandler(httpserver.url_for("/playlist"))

    first = await handler.get_current_track()
    second = await handler.get_current_track()

    assert len(httpserver.log) == 1
    assert first["artist"] == "Barrett Strong"
    assert second == first

    handler.next_fetch = 0.0  # the interval has passed
    await handler.get_current_track()
    assert len(httpserver.log) == 2


@pytest.mark.parametrize(
    "interval,headers,expected_delay",
    [
        (10.0, {"Retry-After": "60"}, 60.0),  # what serato.com sends
        (30.0, {"Retry-After": "120"}, 120.0),
        (30.0, {"Retry-After": "5"}, 90.0),
        (30.0, {"Retry-After": "7200"}, 300.0),
        (30.0, {"Retry-After": "-5"}, 90.0),
        (30.0, {"Retry-After": "inf"}, 90.0),
        (30.0, {"Retry-After": "nan"}, 90.0),
        (30.0, {"Retry-After": "Wed, 21 Oct 2026 07:28:00 GMT"}, 90.0),
        (30.0, {}, 90.0),
        (60.0, {}, 180.0),
    ],
)
@pytest.mark.asyncio
async def test_remote_rate_limited(
    httpserver: pytest_httpserver.HTTPServer,
    interval: float,
    headers: dict[str, str],
    expected_delay: float,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """a 429 holds off for Retry-After or three intervals, whichever is longer, up to 5 minutes"""
    httpserver.expect_request("/playlist").respond_with_data(
        "Too Many Requests - slow down please", status=429, headers=headers
    )
    handler = nowplaying.serato.remote.SeratoRemoteHandler(
        httpserver.url_for("/playlist"), interval
    )

    before = time.monotonic()
    assert await handler.get_current_track() is None
    after = time.monotonic()
    assert before + expected_delay <= handler.next_fetch <= after + expected_delay
    assert f"(Retry-After: {headers.get('Retry-After')})" in caplog.text


@pytest.mark.asyncio
async def test_remote_error_page_is_not_a_track(
    httpserver: pytest_httpserver.HTTPServer,
) -> None:
    """an error page with an 'artist - title' shaped line yields no track"""
    httpserver.expect_request("/playlist").respond_with_data(
        "<html><body><p>Page Not Found - try again later</p></body></html>", status=404
    )
    handler = nowplaying.serato.remote.SeratoRemoteHandler(httpserver.url_for("/playlist"))

    assert await handler.get_current_track() is None
    assert handler.network_failure_count == 1


@pytest.mark.serato3settings(mode="remote", url="https://localhost.example.com")
@pytest.mark.asyncio
async def test_serato3_remote_uses_configured_interval(
    getserato3plugin: nowplaying.inputs.serato3.Plugin,  # pylint: disable=redefined-outer-name
) -> None:
    """the legacy plugin hands serato/interval to the remote handler, and follows changes"""
    plugin = getserato3plugin
    plugin.config.cparser.setValue("serato/interval", 45.0)
    plugin.url = None
    await plugin.gethandler()
    assert plugin.serato.remote_handler.poll_interval == 45.0

    handler = plugin.serato.remote_handler
    handler.next_fetch = time.monotonic() + 60
    hold_off = handler.next_fetch

    for setting, expected in [(45.0, 45.0), (20.0, 20.0), ("nan", 10.0), ("nan", 10.0)]:
        plugin.config.cparser.setValue("serato/interval", setting)
        await plugin.gethandler()
        # the same handler, so a 429 hold-off and the last track survive
        assert plugin.serato.remote_handler is handler
        assert handler.next_fetch == hold_off
        assert handler.poll_interval == expected


@pytest.mark.serato3settings(mode="remote", url="")
@pytest.mark.asyncio
async def test_serato3_remote_blank_url(
    getserato3plugin: nowplaying.inputs.serato3.Plugin,  # pylint: disable=redefined-outer-name
) -> None:
    """remote mode with no URL set yet keeps polling without a remote handler"""
    plugin = getserato3plugin
    plugin.url = None
    await plugin.gethandler()
    await plugin.gethandler()
    assert plugin.serato.mode is None


@pytest.mark.serato3settings(datadir="serato-2.4-mac", mixmode="newest")
@pytest.mark.asyncio
async def test_serato3_remote_then_back_to_local(
    getserato3plugin: nowplaying.inputs.serato3.Plugin,  # pylint: disable=redefined-outer-name
) -> None:
    """switching back from remote to the same local library stops using serato.com"""
    plugin = getserato3plugin
    await plugin.gethandler()
    assert plugin.serato.mode == "local"

    plugin.config.cparser.setValue("serato/local", False)
    plugin.config.cparser.setValue("serato/url", "https://localhost.example.com")
    await plugin.gethandler()
    assert plugin.serato.mode == "remote"

    plugin.config.cparser.setValue("serato/local", True)
    await plugin.gethandler()
    assert plugin.serato.mode == "local"


# --- Unit tests for serato3/base.py UTF-16-BE decoder null-stripping ---


def _utf16be(text: str) -> bytes:
    """Encode text as UTF-16-BE with a null terminator, as Serato stores it."""
    return text.encode("utf-16-be") + b"\x00\x00"


@pytest.mark.parametrize(
    "text",
    [
        "Daft Punk",
        "Björk",
        "t.A.T.u.",
        "µ-Ziq",
        "DJ ¥£$",
        "Røyksopp",
        "寺田 創一",
        "Daft Punk 🎵",
        "DJ 🎧 Mix",
    ],
)
def test_t_handler_strips_null(text):
    """'t'-type fields (title, artist, album, etc.) must not have trailing null chars"""
    raw = _utf16be(text)
    handler = nowplaying.serato3.base.SeratoBaseReader("/dev/null")
    decode_t = handler.decode_func_first["t"]
    result = decode_t(raw)
    assert result == text
    assert "\x00" not in result


@pytest.mark.parametrize(
    "text",
    [
        "/Music/Daft Punk/Discovery/01 One More Time.mp3",
        "/Music/Björk/Homogenic/01 Jóga.flac",
        "/Music/DJ 🎧/Set.mp3",
    ],
)
def test_p_handler_strips_null(text):
    """'p'-type fields (file paths) must not have trailing null chars"""
    raw = _utf16be(text)
    handler = nowplaying.serato3.base.SeratoBaseReader("/dev/null")
    decode_p = handler.decode_func_first["p"]
    result = decode_p(raw)
    assert result == text
    assert "\x00" not in result


@pytest.mark.parametrize(
    "text",
    [
        "1.0",
        "2.5.0",
        "Version 1.0 🎵",
    ],
)
def test_decode_unicode_strips_null(text):
    """_decode_unicode (used for 'vrsn' version tag) must strip trailing null correctly"""
    raw = _utf16be(text)
    result = nowplaying.serato3.base.SeratoBaseReader._decode_unicode(raw)
    assert result == text
    assert "\x00" not in result


def test_t_handler_no_double_strip():
    """Strings without a null terminator should pass through unchanged"""
    text = "No Null Here"
    raw = text.encode("utf-16-be")  # No null terminator
    handler = nowplaying.serato3.base.SeratoBaseReader("/dev/null")
    decode_t = handler.decode_func_first["t"]
    result = decode_t(raw)
    assert result == text


@pytest.mark.asyncio
async def test_serato3_local_grouping() -> None:
    """Grouping from the Serato session reaches the playing track"""
    handler = nowplaying.serato3.handler.SeratoHandler(testmode=True)
    handler.playingadat = {"artist": "A", "title": "T", "grouping": "Peak Time"}
    with unittest.mock.patch.object(handler, "getlocalplayingtrack"):
        track = await handler.getplayingtrack()
    assert track["grouping"] == "Peak Time"
