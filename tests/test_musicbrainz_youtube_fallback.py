"""Regression tests for replacing a rejected MusicBrainz artist lookup."""

from unittest.mock import AsyncMock, Mock, patch

import pytest

from nowplaying.metadata.processors import MetadataProcessors


@pytest.mark.parametrize("tagged", [None, ["https://example.org/tag"]])
@pytest.mark.asyncio
async def test_youtube_fallback_discards_rejected_artist_links(tagged):
    processor = MetadataProcessors.__new__(MetadataProcessors)
    processor.config = Mock()
    processor.config.cparser.value.side_effect = (
        lambda key, **_kwargs: key in ("musicbrainz/enabled", "musicbrainz/fallback")
    )
    processor.test_mode = True
    processor._tagged_websites = bool(tagged)
    processor.metadata = {
        "artist": "Uploader",
        "title": "Correct Artist - Song",
        "comments": "https://www.youtube.com/watch?v=example",
    }
    if tagged:
        processor.metadata["artistwebsites"] = tagged.copy()
    helper = Mock()
    helper.lastditcheffort = AsyncMock(side_effect=[
        {"musicbrainzartistid": ["wrong"], "artistwebsites": ["https://example.org/wrong"]},
        {"musicbrainzartistid": ["right"], "artistwebsites": ["https://example.org/right"]},
    ])
    with patch("nowplaying.musicbrainz.MusicBrainzHelper", return_value=helper):
        await processor._mb_fallback()

    assert processor.metadata["musicbrainzartistid"] == ["right"]
    expected = tagged if tagged else ["https://example.org/right"]
    assert processor.metadata["artistwebsites"] == expected
    lookup_input = helper.lastditcheffort.await_args_list[1].args[0]
    assert "musicbrainzartistid" not in lookup_input
    assert "https://example.org/wrong" not in lookup_input.get("artistwebsites", [])
