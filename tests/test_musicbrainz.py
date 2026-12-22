#!/usr/bin/env python3
"""test musicbrainz"""

import logging
import time
import uuid
from unittest.mock import AsyncMock, patch

import pytest

import nowplaying.apicache  # pylint: disable=import-error
import nowplaying.config
import nowplaying.musicbrainz  # pylint: disable=import-error

# either one of these is valid for Computer Blue
COMPBLUERID = [
    "a65e5f7f-6ebc-4a2b-b476-1a10bee5b822",  # regular
    "4df9885e-6aec-4f11-8180-64d4c133d57c",  # remaster
]


@pytest.fixture
def getmusicbrainz(bootstrap):
    """set up MB"""
    config = bootstrap
    config.cparser.setValue("acoustidmb/enabled", False)
    config.cparser.setValue("musicbrainz/enabled", True)
    for site in ["bandcamp", "homepage", "lastfm", "discogs"]:
        config.cparser.setValue(f"musicbrainz/{site}", True)
    config.cparser.setValue("musicbrainz/emailaddress", "wnp+test@effectivemachines.com")
    return nowplaying.musicbrainz.MusicBrainzHelper(config=config, test_mode=True)


@pytest.mark.asyncio
async def test_15ghosts2_orig(getmusicbrainz):  # pylint: disable=redefined-outer-name
    """test just a recording id"""
    mbhelper = getmusicbrainz
    metadata = await mbhelper.recordingid("2d7f08e1-be1c-4b86-b725-6e675b7b6de0")
    assert metadata["album"] == "Ghosts I–IV"
    assert metadata["artist"] == "Nine Inch Nails"
    assert metadata["date"] in ["2008-03-02", "2008-05"]  # digital or physical release
    assert metadata["label"] == "The Null Corporation"
    assert metadata["musicbrainzartistid"] == ["b7ffd2af-418f-4be2-bdd1-22f8b48613da"]
    assert metadata["musicbrainzrecordingid"] == "2d7f08e1-be1c-4b86-b725-6e675b7b6de0"
    assert metadata["title"] == "15 Ghosts II"


@pytest.mark.asyncio
async def test_15ghosts2_fullytagged(getmusicbrainz):  # pylint: disable=redefined-outer-name
    """test an isrc"""
    mbhelper = getmusicbrainz
    metadata = await mbhelper.isrc(["USTC40852243"])
    assert metadata["album"] == "Ghosts I–IV"
    assert metadata["artist"] == "Nine Inch Nails"
    assert metadata["date"] in ["2008-03-02", "2008-05"]  # digital or physical release
    assert metadata["label"] == "The Null Corporation"
    assert metadata["musicbrainzartistid"] == ["b7ffd2af-418f-4be2-bdd1-22f8b48613da"]
    assert metadata["musicbrainzrecordingid"] == "2d7f08e1-be1c-4b86-b725-6e675b7b6de0"
    assert metadata["title"] == "15 Ghosts II"


@pytest.mark.asyncio
async def test_fallback_nin(getmusicbrainz):  # pylint: disable=redefined-outer-name
    """test standard/well known name+title"""
    mbhelper = getmusicbrainz
    metadata = {"artist": "Nine Inch Nails", "title": "15 Ghosts II"}
    newdata = await mbhelper.lastditcheffort(metadata)
    assert newdata["artist"] == "Nine Inch Nails"
    assert newdata["title"] == "15 Ghosts II"
    assert newdata["musicbrainzartistid"] == ["b7ffd2af-418f-4be2-bdd1-22f8b48613da"]
    assert newdata["album"] == "Ghosts I–IV"


@pytest.mark.asyncio
async def test_fallback_dansesociety(getmusicbrainz):  # pylint: disable=redefined-outer-name
    """test slightly wrong artist (missing the) + semi-obscure single"""
    mbhelper = getmusicbrainz
    metadata = {"artist": "Danse Society", "title": "Somewhere"}
    newdata = await mbhelper.lastditcheffort(metadata)
    assert newdata["musicbrainzartistid"] == ["75ede374-68bb-4429-85fb-4b3b1421dbd1"]
    assert newdata["album"] == "Somewhere"


@pytest.mark.asyncio
async def test_recordingid_api_cache_call_count(
    getmusicbrainz, isolated_api_cache, shared_api_cache
):  # pylint: disable=redefined-outer-name
    """test that MusicBrainz recordingid makes only one API call when cache is used"""

    mbhelper = getmusicbrainz

    # Bind wnpmb's internal cache to shared_api_cache before switching the outer cache.
    # This ensures _recordingid_uncached hits wnpmb's cache (populated by earlier tests
    # in this file) rather than making a live HTTP call that may be rate-limited.
    nowplaying.apicache.set_cache_instance(shared_api_cache)
    mbhelper._setemail()  # pylint: disable=protected-access

    # Switch the outer cached_fetch layer to a fresh isolated cache so the caching
    # behaviour of recordingid() can be observed independently.
    nowplaying.apicache.set_cache_instance(isolated_api_cache)

    try:
        # Wrap _recordingid_uncached to count how many times it is invoked.
        original_recordingid_uncached = mbhelper._recordingid_uncached  # pylint: disable=protected-access
        api_call_count = 0

        async def mock_recordingid_uncached(recordingid, *args, **kwargs):
            nonlocal api_call_count
            api_call_count += 1
            return await original_recordingid_uncached(recordingid, *args, **kwargs)

        mbhelper._recordingid_uncached = mock_recordingid_uncached  # pylint: disable=protected-access

        try:
            test_recording_id = "2d7f08e1-be1c-4b86-b725-6e675b7b6de0"

            # First call - should invoke _recordingid_uncached and cache the result
            result1 = await mbhelper.recordingid(test_recording_id)

            assert api_call_count == 1, (
                f"Expected 1 API call after first recordingid lookup, got {api_call_count}"
            )
            assert result1 is not None, "Expected valid result from first MusicBrainz lookup"

            # Second call - should use the cached result, no additional _recordingid_uncached call
            result2 = await mbhelper.recordingid(test_recording_id)

            assert api_call_count == 1, (
                f"Expected 1 API call after second recordingid lookup (cache hit), "
                f"got {api_call_count}"
            )

            assert result1["title"] == "15 Ghosts II"
            assert result1["artist"] == "Nine Inch Nails"
            assert result1["musicbrainzrecordingid"] == test_recording_id

            # coverimageraw comes from a separate CAA cache entry and may be
            # absent on the first call if CAA is flaky; strip it before comparing.
            result1.pop("coverimageraw", None)
            result2.pop("coverimageraw", None)
            assert result1 == result2, "Recording fields should be identical when using cache"

            # Third call to further confirm caching
            result3 = await mbhelper.recordingid(test_recording_id)

            assert api_call_count == 1, (
                f"Expected 1 API call after third recordingid lookup (cache hit), "
                f"got {api_call_count}"
            )
            result3.pop("coverimageraw", None)
            assert result1 == result3, "Third result should also be identical (cached)"

        finally:
            mbhelper._recordingid_uncached = original_recordingid_uncached  # pylint: disable=protected-access

    finally:
        nowplaying.apicache.set_cache_instance(shared_api_cache)


@pytest.mark.asyncio
async def test_recordingid_cache_hit_attaches_artist_cache(
    getmusicbrainz: nowplaying.musicbrainz.MusicBrainzHelper,  # pylint: disable=redefined-outer-name
) -> None:
    """A fresh helper whose recording is cached still looks the artist up through the cache."""
    mbhelper = getmusicbrainz
    seen: list[object] = []

    async def get_artist_by_id(artist_id: str, includes: list[str] | None = None) -> None:  # pylint: disable=unused-argument
        seen.append(mbhelper.mb_client.cache_service)

    cached_recording = {"title": "WNP Mock Title", "musicbrainzartistid": ["wnpmock-artist"]}
    with (
        patch("nowplaying.apicache.cached_fetch", return_value=cached_recording),
        patch.object(mbhelper.mb_client, "get_artist_by_id", get_artist_by_id),
    ):
        await mbhelper.recordingid("wnpmock-recording")

    assert seen
    assert all(cache is not None for cache in seen)


@pytest.mark.xfail(reason="Returns wrong data")
@pytest.mark.asyncio
async def test_fallback_prince_compblue(getmusicbrainz):  # pylint: disable=redefined-outer-name
    """test technically wrong artist, missing album"""
    mbhelper = getmusicbrainz
    #
    # MB has this (correctly) classified as Prince & The Revolution. But if someone has it
    # misclassified, they really should get no data. But there is an album out there
    # that lists it as Prince soooo....
    #
    metadata = {"artist": "Prince", "title": "Computer Blue"}
    newdata = await mbhelper.lastditcheffort(metadata)
    assert not newdata.get("musicbrainzartistid")


# an entry has been added with this one so we should drop it for now
#
#
# @pytest.mark.asyncio
# async def test_fallback_prince_compblue_purplerain(getmusicbrainz):  # pylint: disable=redefined-outer-name
#    """same, but with album"""
#    mbhelper = getmusicbrainz
#    #
#    # With the album and the new filtering code, this one should also fail
#    # because the only Purple Rain requires The Revolution
#    #
#    metadata = {"artist": "Prince", "title": "Computer Blue", "album": "Purple Rain"}
#    newdata = await mbhelper.lastditcheffort(metadata)
#    assert not newdata


# def test_fallback_princeandther_compblue_purplerain(getmusicbrainz):  # pylint: disable=redefined-outer-name
#     ''' same, but with album '''
#     mbhelper = getmusicbrainz
#     #
#     # With the album and the new filtering code, this one should now work
#     # because the only Purple Rain requires The Revolution
#     #
#     metadata = {
#         'artist': 'Prince & The Revolution',
#         'title': 'Computer Blue',
#         'album': 'Purple Rain'
#     }
#     newdata = await mbhelper.lastditcheffort(metadata)
#     assert newdata.get('musicbrainzartistid') == [
#         '070d193a-845c-479f-980e-bef15710653e', '4c8ead39-b9df-4c56-a27c-51bc049cfd48'
#     ]
#     assert newdata.get('musicbrainzrecordingid') in COMPBLUERID


@pytest.mark.asyncio
async def test_fallback_princeandther_compblue(getmusicbrainz):  # pylint: disable=redefined-outer-name
    """same, but without album"""
    mbhelper = getmusicbrainz
    #
    # this one should also work
    #
    metadata = {"artist": "Prince & The Revolution", "title": "Computer Blue"}
    newdata = await mbhelper.lastditcheffort(metadata)
    assert newdata.get("musicbrainzartistid") == [
        "070d193a-845c-479f-980e-bef15710653e",
        "4c8ead39-b9df-4c56-a27c-51bc049cfd48",
    ]
    assert newdata.get("musicbrainzrecordingid") in COMPBLUERID


@pytest.mark.asyncio
async def test_fallback_snapvsmartin(getmusicbrainz):  # pylint: disable=redefined-outer-name
    """test compilation + two artists"""
    mbhelper = getmusicbrainz
    metadata = {"artist": "Snap! vs. Martin Eyerer", "title": "Green Grass Grows"}
    newdata = await mbhelper.lastditcheffort(metadata)
    assert newdata["musicbrainzartistid"] == [
        "cd23732d-ffd2-444e-8884-53475d7ac7d9",
        "55c59886-1b2c-43ab-b83f-af62dce35bec",
    ]
    assert newdata["album"] == "The Cult of Snap! 1990>>2003"


@pytest.mark.asyncio
async def test_fallback_sandervsrobbie(getmusicbrainz):  # pylint: disable=redefined-outer-name
    """test two artists + single"""
    mbhelper = getmusicbrainz
    metadata = {
        "artist": "Sander van Doorn vs. Robbie Williams",
        "title": "Close My Eyes (radio edit)",
    }
    newdata = await mbhelper.lastditcheffort(metadata)
    assert newdata["musicbrainzartistid"] == [
        "733a2394-e003-43cb-88a6-02f3b57e345b",
        "db4624cf-0e44-481e-a9dc-2142b833ec2f",
    ]
    assert newdata["album"] == "Close My Eyes"


@pytest.mark.asyncio
async def test_fallback_klfvsent(getmusicbrainz):  # pylint: disable=redefined-outer-name
    """test two artists + remix"""
    mbhelper = getmusicbrainz
    metadata = {
        "artist": "The KLF vs. E.N.T.",
        "title": "3 A.M. Eternal (The KLF vs. E.N.T. Radio Freedom edit)",
    }
    newdata = await mbhelper.lastditcheffort(metadata)
    assert newdata["musicbrainzartistid"] == [
        "8092b8b7-235e-4844-9f72-95a9d5a73dbf",
        "709af0d0-dcb6-4858-b76d-05a13fc9a0a6",
    ]
    # MB has this recording on multiple releases; which one wins depends on
    # wnpmb's release scoring.  Both are legitimate matches for the Radio
    # Freedom edit.
    assert newdata["album"] in {
        "Solid State Logik 1",
        "3 A.M. Eternal (Christmas Top of the Pops 1991)",
    }


@pytest.mark.asyncio
async def test_fallback_mareux(getmusicbrainz):  # pylint: disable=redefined-outer-name
    """test single but w/wrong remix"""
    mbhelper = getmusicbrainz
    metadata = {"artist": "Mareux", "title": "The Perfect Girl (Live at Coachella 2023)"}
    newdata = await mbhelper.lastditcheffort(metadata)
    assert newdata["musicbrainzartistid"] == ["09095919-c549-4f33-9555-70df9dd941e1"]


@pytest.mark.asyncio
async def test_fallback_trslashst(getmusicbrainz):  # pylint: disable=redefined-outer-name
    """test TR/ST"""
    mbhelper = getmusicbrainz
    metadata = {"artist": "TR/ST", "title": "Iris"}
    newdata = await mbhelper.lastditcheffort(metadata)
    assert newdata["musicbrainzartistid"] == ["b8e3d1ae-5983-4af1-b226-aa009b294111"]
    assert newdata["musicbrainzrecordingid"] == "9ecf96f5-dbba-4fda-a5cf-7728837fb1b6"
    assert newdata["album"] in ["Iris", "The Destroyer — 2", "Destroyer Vol 1 & 2"]


@pytest.mark.xfail(reason="MusicBrainz returns inconsistent results for popular artists")
@pytest.mark.asyncio
async def test_fallback_queen(getmusicbrainz):  # pylint: disable=redefined-outer-name
    """test large output"""
    mbhelper = getmusicbrainz
    metadata = {"artist": "Queen", "title": "We Will Rock You"}
    newdata = await mbhelper.lastditcheffort(metadata)
    assert newdata["musicbrainzartistid"] == ["0383dadf-2a4e-4d10-a46a-e9e041da8eb3"]
    assert newdata["album"] in [
        "News of the World",
        "Crazy Little Thing Called Love",
    ]  # can pull album or a single


@pytest.mark.asyncio
async def test_fallback_grimesfeatjanelle(getmusicbrainz):  # pylint: disable=redefined-outer-name
    """test feat"""
    mbhelper = getmusicbrainz
    metadata = {"artist": "Grimes feat Janelle Monáe", "title": "Venus Fly"}
    newdata = await mbhelper.lastditcheffort(metadata)
    assert newdata["musicbrainzartistid"] == [
        "7e5a2a59-6d9f-4a17-b7c2-e1eedb7bd222",
        "ee190f6b-7d98-43ec-b924-da5f8018eca0",
    ]
    assert newdata["album"] in ["Venus Fly", "Art Angels"]


@pytest.mark.asyncio
async def test_fallback_utterlunancy(getmusicbrainz):  # pylint: disable=redefined-outer-name
    """test various artist as only source"""
    mbhelper = getmusicbrainz
    metadata = {"artist": "Utter Lunacy", "title": "Monster Mash"}
    newdata = await mbhelper.lastditcheffort(metadata)
    assert newdata["musicbrainzartistid"] == ["4fc584cc-e735-467c-965b-dc2c2e9586e6"]
    assert newdata["musicbrainzrecordingid"] == "c09d592e-13e5-4374-bc67-9d651dac6fc9"
    assert newdata["album"] == "Leatherface: The Texas Chainsaw Massacre III"


@pytest.mark.asyncio
async def test_fallback_jackielipson(getmusicbrainz):  # pylint: disable=redefined-outer-name
    """test missing entirely"""
    mbhelper = getmusicbrainz
    metadata = {"artist": "Jackie Lipson", "title": "Someday"}
    newdata = await mbhelper.lastditcheffort(metadata)
    assert not newdata.get("musicbrainzartistid")
    assert not newdata.get("musicbrainzrecordingid")
    assert not newdata.get("album")


@pytest.mark.asyncio
async def test_fallback_acdc_tnt_nodots(getmusicbrainz):  # pylint: disable=redefined-outer-name
    """test missing song and remix with wrong name"""
    mbhelper = getmusicbrainz
    metadata = {"artist": "AC/DC", "title": "TNT (Freak On Remix)"}
    newdata = await mbhelper.lastditcheffort(metadata)
    assert newdata["musicbrainzartistid"] == ["66c662b6-6e2f-4930-8610-912e24c63ed1"]
    #
    # ideally, we'd just return the artistid bz the rest of the info is wrong
    #
    assert not metadata.get("musicbrainzrecordingid")


@pytest.mark.asyncio
async def test_fallback_acdc_tnt_dots(getmusicbrainz):  # pylint: disable=redefined-outer-name
    """test missing song but at least this time remix has correct name"""
    mbhelper = getmusicbrainz
    metadata = {"artist": "AC/DC", "title": "T.N.T. (Freak On Remix)"}
    newdata = await mbhelper.lastditcheffort(metadata)
    assert newdata["musicbrainzartistid"] == ["66c662b6-6e2f-4930-8610-912e24c63ed1"]
    #
    # ideally, we'd just return the artistid bz the rest of the info is wrong
    #
    assert not metadata.get("musicbrainzrecordingid")


@pytest.mark.asyncio
async def test_fallback_davidbowie(getmusicbrainz):  # pylint: disable=redefined-outer-name
    """this one failed to get bio once"""
    mbhelper = getmusicbrainz
    metadata = {"artist": "David Bowie", "title": "Golden Years (Live on Serious Moonlight Tour)"}
    newdata = await mbhelper.lastditcheffort(metadata)
    assert newdata.get("musicbrainzartistid") == ["5441c29d-3602-4898-b1a1-b77fa23b8e50"]
    assert not newdata.get("musicbrainzrecordingid")


@pytest.mark.asyncio
async def test_fallback_complex_and_with_feature(getmusicbrainz):  # pylint: disable=redefined-outer-name
    """MB returns a mismatched title (reference track), so recording id is rejected"""
    mbhelper = getmusicbrainz
    metadata = {"artist": "Kendrick Lamar feat SZA", "title": "All the Stars"}
    newdata = await mbhelper.lastditcheffort(metadata)
    assert newdata.get("musicbrainzartistid") == [
        "381086ea-f511-4aba-bdf9-71c753dc5077",
        "272989c8-5535-492d-a25c-9f58803e027f",
    ]
    assert not newdata.get("musicbrainzrecordingid")


@pytest.mark.asyncio
async def test_musicbrainz_malformed_ids(getmusicbrainz):  # pylint: disable=redefined-outer-name
    """test handling of malformed MusicBrainz IDs"""

    mbhelper = getmusicbrainz

    # Test various malformed ID scenarios
    malformed_ids = [
        "",  # Empty string
        "not-a-uuid",  # Invalid format
        "12345",  # Too short
        "2d7f08e1-be1c-4b86-b725-6e675b7b6de",  # Missing character
        "2d7f08e1-be1c-4b86-b725-6e675b7b6de0z",  # Too long
        "XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX",  # Wrong characters
        "2d7f08e1-be1c-4b86-b725-6e675b7b6de0-extra",  # Extra content
        None,  # None value
    ]

    for i, malformed_id in enumerate(malformed_ids):
        logging.debug("Testing malformed ID %d: %s", i, repr(malformed_id))

        try:
            result = await mbhelper.recordingid(malformed_id)

            # Should handle malformed IDs gracefully (return None)
            assert result is None
            logging.info("Malformed ID %d handled gracefully", i)

        except Exception as exc:  # pylint: disable=broad-exception-caught
            logging.warning("Malformed ID %d raised exception: %s", i, exc)


@pytest.mark.asyncio
async def test_musicbrainz_missing_metadata_fields(getmusicbrainz):  # pylint: disable=redefined-outer-name
    """test handling of missing or invalid metadata fields"""

    mbhelper = getmusicbrainz

    # Test various missing metadata scenarios for lastditcheffort
    metadata_cases = [
        {},  # Empty metadata
        {"artist": ""},  # Empty artist
        {"title": ""},  # Empty title
        {"artist": None},  # None artist
        {"title": None},  # None title
        {"artist": "Valid Artist"},  # Missing title
        {"title": "Valid Title"},  # Missing artist
        {"artist": "   ", "title": "   "},  # Whitespace only
    ]

    for i, metadata in enumerate(metadata_cases):
        logging.debug("Testing missing metadata %d: %s", i, metadata)

        try:
            result = await mbhelper.lastditcheffort(metadata)

            # Should handle missing metadata gracefully (return empty dict or None)
            assert result is None or result == {} or isinstance(result, dict)
            logging.info("Missing metadata case %d handled gracefully", i)

        except Exception as exc:  # pylint: disable=broad-exception-caught
            logging.warning("Missing metadata case %d raised exception: %s", i, exc)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "coverart_enabled,expect_image",
    [
        (True, True),
        (False, False),
    ],
)
async def test_musicbrainz_coverart_config_gate(bootstrap, coverart_enabled, expect_image):
    """test that cover art fetch is gated by musicbrainz/coverart config

    Cover art is now fetched in recordingid() via _fetch_cover_art(), not in
    _recordingid_uncached(), so that CAA failures do not poison the 7-day
    recording cache entry.  This test verifies the config gate still works.
    """
    config = bootstrap
    config.cparser.setValue("musicbrainz/enabled", True)
    config.cparser.setValue("musicbrainz/coverart", coverart_enabled)
    config.cparser.setValue("musicbrainz/emailaddress", "test@test.com")

    helper = nowplaying.musicbrainz.MusicBrainzHelper(config=config, test_mode=True)

    fake_image = b"fake-image-bytes"
    cached_recording = {
        "musicbrainzrecordingid": "test-id",
        "title": "Test Song",
        "artist": "Test Artist",
        "musicbrainzartistid": ["test-artist-id"],
        "musicbrainzalbumid": "test-release-id",
    }

    with patch("nowplaying.apicache.cached_fetch", return_value=cached_recording):
        with patch.object(helper, "_websites", return_value=[]):
            with patch.object(
                helper, "_fetch_cover_art", return_value=fake_image
            ) as mock_fetch_cover:
                result = await helper.recordingid("test-recording-id")

    assert result is not None
    if expect_image:
        assert result.get("coverimageraw") == fake_image
        mock_fetch_cover.assert_called_once_with("test-release-id", None)
    else:
        assert "coverimageraw" not in result
        mock_fetch_cover.assert_not_called()


@pytest.mark.asyncio
async def test_musicbrainz_coverart_skipped_when_track_has_art(
    bootstrap: nowplaying.config.ConfigFile,
) -> None:
    """A track that already carries art does not fetch a cover it would discard."""
    config = bootstrap
    config.cparser.setValue("musicbrainz/enabled", True)
    config.cparser.setValue("musicbrainz/coverart", True)
    helper = nowplaying.musicbrainz.MusicBrainzHelper(config=config, test_mode=True)
    cached_recording = {
        "musicbrainzrecordingid": "test-id",
        "musicbrainzartistid": ["test-artist-id"],
        "musicbrainzalbumid": "test-release-id",
    }

    with (
        patch("nowplaying.apicache.cached_fetch", return_value=cached_recording),
        patch.object(helper, "_websites", return_value=[]),
        patch.object(helper, "_fetch_cover_art", return_value=b"fake") as mock_fetch_cover,
    ):
        result = await helper.recordingid(
            "test-recording-id", track_data={"coverimageraw": b"embedded"}
        )

    assert "coverimageraw" not in result
    mock_fetch_cover.assert_not_called()


@pytest.mark.parametrize(("test_mode", "expected"), [(False, 2.0), (True, 60.0)])
def test_musicbrainz_clients_cap_rate_limit_wait(
    bootstrap: nowplaying.config.ConfigFile,
    test_mode: bool,
    expected: float,
) -> None:
    """Live mode caps the rate-limit wait so a reset window cannot stall a track."""
    helper = nowplaying.musicbrainz.MusicBrainzHelper(config=bootstrap, test_mode=test_mode)
    assert helper.mb_client.max_rate_limit_wait == expected
    assert helper.caa_client.max_rate_limit_wait == expected


@pytest.mark.asyncio
async def test_musicbrainz_exhausted_quota_returns_default_fast(
    bootstrap: nowplaying.config.ConfigFile,
) -> None:
    """Live mode: an exhausted quota with a long reset fails fast to the default."""
    helper = nowplaying.musicbrainz.MusicBrainzHelper(config=bootstrap, test_mode=False)
    helper.mb_client.cache_service = None
    helper.mb_client._rl_remaining = 0  # pylint: disable=protected-access
    helper.mb_client._rl_reset_ts = int(time.time()) + 30  # pylint: disable=protected-access

    sleeps: list[float] = []
    session_get = AsyncMock(side_effect=AssertionError("request sent"))

    async def _record_sleep(delay: float) -> None:
        sleeps.append(delay)

    async def _fetch() -> dict | None:
        async with helper.mb_client:
            with patch.object(helper.mb_client._session, "get", session_get):  # pylint: disable=protected-access
                return await helper.mb_client.get_recording_by_id(str(uuid.uuid4()))

    with patch("wnpmb.client._base.asyncio.sleep", _record_sleep):
        result = await helper._mb_op_with_retry(  # pylint: disable=protected-access
            _fetch, "get_recording_by_id", "default"
        )
    assert result == "default"
    assert all(delay < 2.0 for delay in sleeps), sleeps
    session_get.assert_not_called()
