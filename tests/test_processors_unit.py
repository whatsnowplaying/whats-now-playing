#!/usr/bin/env python3
"""Unit tests for nowplaying/metadata/processors.py targeting uncovered code paths."""

import logging
import unittest.mock

import pytest

import nowplaying.config
import nowplaying.metadata
import nowplaying.metadata.processors
import nowplaying.musicbrainz
import nowplaying.types


@pytest.mark.asyncio
async def test_filename_stem_as_title(bootstrap):
    """When filename has no title metadata, use the filename stem as title."""
    config = bootstrap
    config.cparser.setValue("acoustidmb/enabled", False)
    config.cparser.setValue("musicbrainz/enabled", False)
    metadatain = {"filename": "/some/path/my_cool_song.mp3"}
    metadataout = await nowplaying.metadata.MetadataProcessors(config=config).getmoremetadata(
        metadata=metadatain
    )
    assert metadataout["title"] == "my_cool_song"
    assert "artist" not in metadataout or not metadataout.get("artist")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "filename,expected_artist,expected_title",
    [
        ("/some/path/Pet Shop Boys - West End Girls.mp3", "Pet Shop Boys", "West End Girls"),
        ("/Volumes/Music/input5/sombr \u2013 Undressed.mp4", "sombr", "Undressed"),
    ],
)
async def test_filename_stem_artist_sep_title(
    bootstrap, filename, expected_artist, expected_title
):
    """When filename is 'Artist - Title' or 'Artist – Title' with no metadata, split correctly."""
    config = bootstrap
    config.cparser.setValue("acoustidmb/enabled", False)
    config.cparser.setValue("musicbrainz/enabled", False)
    metadatain = {"filename": filename}
    metadataout = await nowplaying.metadata.MetadataProcessors(config=config).getmoremetadata(
        metadata=metadatain
    )
    assert metadataout["artist"] == expected_artist
    assert metadataout["title"] == expected_title


@pytest.mark.asyncio
async def test_duplicate_artist_in_title_removed(bootstrap):
    """When artist name appears in title as 'Artist - Title', strip it."""
    config = bootstrap
    config.cparser.setValue("acoustidmb/enabled", False)
    config.cparser.setValue("musicbrainz/enabled", False)
    metadatain = {"artist": "Nine Inch Nails", "title": "Nine Inch Nails - Hurt"}
    metadataout = await nowplaying.metadata.MetadataProcessors(config=config).getmoremetadata(
        metadata=metadatain
    )
    assert metadataout["title"] == "Hurt"
    assert metadataout["artist"] == "Nine Inch Nails"


@pytest.mark.asyncio
async def test_shortbio_promoted_to_longbio(bootstrap):
    """When only artistshortbio is set, it gets copied to artistlongbio."""
    config = bootstrap
    config.cparser.setValue("acoustidmb/enabled", False)
    config.cparser.setValue("musicbrainz/enabled", False)
    metadatain = {
        "artist": "Test Artist",
        "title": "Test Song",
        "artistshortbio": "Short bio only.",
    }
    metadataout = await nowplaying.metadata.MetadataProcessors(config=config).getmoremetadata(
        metadata=metadatain
    )
    assert metadataout["artistlongbio"] == "Short bio only."


@pytest.mark.asyncio
async def test_url_normalize_keeps_bad_url(bootstrap):
    """Invalid URLs that fail normalization should be kept as-is."""
    config = bootstrap
    config.cparser.setValue("acoustidmb/enabled", False)
    config.cparser.setValue("musicbrainz/enabled", False)
    metadatain = {"artist": "Test", "artistwebsites": ["not://a/valid/url!@#$%"]}
    metadataout = await nowplaying.metadata.MetadataProcessors(config=config).getmoremetadata(
        metadata=metadatain
    )
    assert metadataout.get("artistwebsites")


@pytest.mark.asyncio
async def test_skipplugins_prevents_artist_extras(bootstrap):
    """skipplugins=True should prevent artist extras plugins from running."""
    config = bootstrap
    config.cparser.setValue("acoustidmb/enabled", False)
    config.cparser.setValue("musicbrainz/enabled", False)
    config.cparser.setValue("artistextras/enabled", True)
    metadatain = {"artist": "Test Artist", "title": "Test Song"}
    metadataout = await nowplaying.metadata.MetadataProcessors(config=config).getmoremetadata(
        metadata=metadatain, skipplugins=True
    )
    assert metadataout["artist"] == "Test Artist"
    assert metadataout["title"] == "Test Song"


@pytest.mark.asyncio
async def test_getmoremetadata_with_none_metadata(bootstrap):
    """getmoremetadata should handle None metadata gracefully."""
    config = bootstrap
    config.cparser.setValue("acoustidmb/enabled", False)
    config.cparser.setValue("musicbrainz/enabled", False)
    metadataout = await nowplaying.metadata.MetadataProcessors(config=config).getmoremetadata(
        metadata=None
    )
    assert isinstance(metadataout, dict)


@pytest.mark.asyncio
async def test_date_zero_removed(bootstrap):
    """A date of '0' should be removed from metadata."""
    config = bootstrap
    config.cparser.setValue("acoustidmb/enabled", False)
    config.cparser.setValue("musicbrainz/enabled", False)
    metadatain = {"date": "0"}
    metadataout = await nowplaying.metadata.MetadataProcessors(config=config).getmoremetadata(
        metadata=metadatain
    )
    assert "date" not in metadataout


@pytest.mark.asyncio
async def test_tinytag_exception_handled_gracefully(bootstrap):
    """If TinyTagRunner raises, the exception should be caught and processing continues."""
    config = bootstrap
    config.cparser.setValue("acoustidmb/enabled", False)
    config.cparser.setValue("musicbrainz/enabled", False)
    metadatain = {"artist": "Test Artist", "title": "Test Song"}

    with unittest.mock.patch(
        "nowplaying.metadata.tinytag_runner.TinyTagRunner.process",
        side_effect=RuntimeError("tinytag exploded"),
    ):
        metadataout = await nowplaying.metadata.MetadataProcessors(config=config).getmoremetadata(
            metadata=metadatain
        )
    assert metadataout["artist"] == "Test Artist"
    assert metadataout["title"] == "Test Song"


@pytest.mark.asyncio
@pytest.mark.parametrize("filegrouping,expected", [("Energy 7", "Energy 7"), (None, "7")])
async def test_tinytag_grouping_replaces_input(
    bootstrap: nowplaying.config.ConfigFile, filegrouping: str | None, expected: str
) -> None:
    """The file's grouping replaces the input's; other fields from the input still win."""
    config = bootstrap
    config.cparser.setValue("acoustidmb/enabled", False)
    config.cparser.setValue("musicbrainz/enabled", False)
    metadatain = {"artist": "Test Artist", "title": "Test Song", "genre": "Rock", "grouping": "7"}

    def fake_process(
        metadata: nowplaying.types.TrackMetadata,
    ) -> nowplaying.types.TrackMetadata:
        result = dict(metadata)
        result["genre"] = "Pop"
        if filegrouping:
            result["grouping"] = filegrouping
        return result

    with unittest.mock.patch(
        "nowplaying.metadata.tinytag_runner.TinyTagRunner.process", side_effect=fake_process
    ):
        metadataout = await nowplaying.metadata.MetadataProcessors(config=config).getmoremetadata(
            metadata=metadatain, skipplugins=True
        )
    assert metadataout["grouping"] == expected
    assert metadataout["genre"] == "Rock"


def test_recognition_replacement_no_addmeta(bootstrap):
    """recognition_replacement returns metadata unchanged when addmeta is None/empty."""
    config = bootstrap
    metadata = {"artist": "Test", "title": "Song"}
    result = nowplaying.metadata.processors.recognition_replacement(
        config=config, metadata=metadata, addmeta=None
    )
    assert result == metadata


def test_recognition_replacement_no_metadata_no_addmeta(bootstrap):
    """recognition_replacement returns empty dict when both are None."""
    config = bootstrap
    result = nowplaying.metadata.processors.recognition_replacement(
        config=config, metadata=None, addmeta=None
    )
    assert result == {}


def test_recognition_replacement_fills_missing(bootstrap):
    """recognition_replacement fills in metadata fields not already present."""
    config = bootstrap
    config.cparser.setValue("recognition/replaceartist", False)
    metadata = {"artist": "Original Artist"}
    addmeta = {"artist": "New Artist", "album": "New Album"}
    result = nowplaying.metadata.processors.recognition_replacement(
        config=config, metadata=metadata, addmeta=addmeta
    )
    assert result["artist"] == "Original Artist"
    assert result["album"] == "New Album"


def test_recognition_replacement_replaces_when_configured(bootstrap):
    """recognition_replacement replaces artist/title/websites when configured."""
    config = bootstrap
    config.cparser.setValue("recognition/replaceartist", True)
    metadata = {"artist": "Original Artist", "title": "Original Title"}
    addmeta = {"artist": "New Artist"}
    result = nowplaying.metadata.processors.recognition_replacement(
        config=config, metadata=metadata, addmeta=addmeta
    )
    assert result["artist"] == "New Artist"


@pytest.mark.asyncio
async def test_bio_dedup_disabled_no_biohistory(bootstrap):
    """When bio_dedup is disabled, _biohistory should be None."""
    config = bootstrap
    config.cparser.setValue("acoustidmb/enabled", False)
    config.cparser.setValue("musicbrainz/enabled", False)
    config.cparser.setValue("artistextras/bio_dedup", False)
    processor = nowplaying.metadata.MetadataProcessors(config=config)
    assert processor._biohistory is None  # pylint: disable=protected-access


@pytest.mark.asyncio
async def test_bio_dedup_enabled_creates_biohistory(bootstrap):
    """When bio_dedup is enabled, _biohistory should be created."""
    config = bootstrap
    config.cparser.setValue("acoustidmb/enabled", False)
    config.cparser.setValue("musicbrainz/enabled", False)
    config.cparser.setValue("artistextras/bio_dedup", True)
    processor = nowplaying.metadata.MetadataProcessors(config=config)
    assert processor._biohistory is not None  # pylint: disable=protected-access


@pytest.mark.asyncio
async def test_filename_with_title_not_overridden(bootstrap):
    """When title already present, filename stem should NOT override it."""
    config = bootstrap
    config.cparser.setValue("acoustidmb/enabled", False)
    config.cparser.setValue("musicbrainz/enabled", False)
    metadatain = {
        "filename": "/some/path/Actual Filename.mp3",
        "title": "Real Title From Tags",
    }
    metadataout = await nowplaying.metadata.MetadataProcessors(config=config).getmoremetadata(
        metadata=metadatain
    )
    assert metadataout["title"] == "Real Title From Tags"


@pytest.mark.asyncio
async def test_duplicate_artist_no_strip_when_no_dash(bootstrap):
    """Artist name in title without ' - ' separator should NOT be stripped."""
    config = bootstrap
    config.cparser.setValue("acoustidmb/enabled", False)
    config.cparser.setValue("musicbrainz/enabled", False)
    metadatain = {"artist": "Madonna", "title": "Madonna Song Title"}
    metadataout = await nowplaying.metadata.MetadataProcessors(config=config).getmoremetadata(
        metadata=metadatain
    )
    assert metadataout["title"] == "Madonna Song Title"


@pytest.mark.asyncio
async def test_musicbrainz_runs_when_track_has_every_id(
    bootstrap: nowplaying.config.ConfigFile,
) -> None:
    """IDs in the tags are the cheap lookup, not a reason to skip it."""
    config = bootstrap
    config.cparser.setValue("musicbrainz/enabled", True)
    helper = unittest.mock.MagicMock()
    helper.recognize = unittest.mock.AsyncMock(
        return_value={"artistwebsites": ["https://musicbrainz.org/artist/wnpmock"]}
    )

    mdp = nowplaying.metadata.MetadataProcessors(config=config)
    mdp.metadata = {
        "artist": "WNP Mock Artist",
        "title": "WNP Mock Title",
        "isrc": ["USXXX0000000"],
        "musicbrainzartistid": ["wnpmock-artist"],
        "musicbrainzrecordingid": "wnpmock-recording",
    }
    with unittest.mock.patch.object(
        nowplaying.musicbrainz, "MusicBrainzHelper", return_value=helper
    ):
        await mdp._musicbrainz()  # pylint: disable=protected-access

    assert mdp.metadata["artistwebsites"] == ["https://musicbrainz.org/artist/wnpmock"]


def test_recognition_replacement_does_not_log_binary_fields(bootstrap, caplog):
    """coverimageraw is bytes; %r on it produced 359KB log lines."""
    config = bootstrap
    for field in ("artist", "title", "artistwebsites"):
        config.cparser.setValue(f"recognition/replace{field}", True)
    metadata = {
        "artist": "A",
        "coverimageraw": b"\x89PNG" + b"\x00" * 4096,
        "musicbrainzartistid": ["aaa"],
    }
    addmeta = {
        "artist": "B",
        "coverimageraw": b"\x89PNG" + b"\xff" * 4096,
        "musicbrainzartistid": ["bbb"],
    }

    with caplog.at_level(logging.DEBUG):
        nowplaying.metadata.processors.recognition_replacement(
            config=config, metadata=metadata, addmeta=addmeta
        )

    logged = [rec.getMessage() for rec in caplog.records if "recognition " in rec.getMessage()]
    assert not any("coverimageraw" in message for message in logged)
    assert max((len(message) for message in logged), default=0) < 500


@pytest.mark.parametrize("field", ["artist", "title", "artistwebsites"])
def test_recognition_replacement_logs_the_fields_it_governs(bootstrap, caplog, field):
    """The kept-existing branch has to cover the replace-list fields, not everything else."""
    config = bootstrap
    config.cparser.setValue(f"recognition/replace{field}", False)
    value, other = (["https://a/"], ["https://b/"]) if field == "artistwebsites" else ("A", "B")

    with caplog.at_level(logging.DEBUG):
        nowplaying.metadata.processors.recognition_replacement(
            config=config, metadata={field: value}, addmeta={field: other}
        )

    assert any(f"kept existing {field}" in rec.getMessage() for rec in caplog.records)


@pytest.mark.asyncio
async def test_artist_extras_keeps_every_plugin_url(bootstrap):
    """End to end through _artist_extras: both plugins' URLs reach the metadata.

    Driven through _artist_extras() rather than the helpers, because testing
    those directly still passes when nothing calls them.
    """
    config = bootstrap
    config.cparser.setValue("recognition/replaceartistwebsites", False)

    class _FakePlugin:  # pylint: disable=too-few-public-methods
        def __init__(self, url):
            self.url = url

        async def download_async(self, metadata, imagecache=None, **_kwargs):  # pylint: disable=unused-argument
            """Contribute this plugin's one URL, as the real plugins do."""
            return {"artistwebsites": [self.url]}

    # Construct first: __init__ runs _sortextras(), which looks up the real
    # plugin names in pluginobjs.
    processors = nowplaying.metadata.processors.MetadataProcessors(config=config)
    config.pluginobjs["artistextras"] = {
        "one": _FakePlugin("https://www.discogs.com/artist/1"),
        "two": _FakePlugin("https://last.fm/music/x"),
    }
    processors.extraslist = {0: ["one", "two"]}
    processors.metadata = {"artist": "WNP Mock Artist"}

    await processors._artist_extras()  # pylint: disable=protected-access

    assert processors.metadata["artistwebsites"] == [
        "https://last.fm/music/x",
        "https://www.discogs.com/artist/1",
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "tagged,replace,expected",
    [
        # Nothing in the file to protect, so the lookups are used either way.
        pytest.param(None, False, ["https://a.test/x", "https://b.test/y"], id="no-tags-fills"),
        pytest.param(None, True, ["https://a.test/x", "https://b.test/y"], id="no-tags-fills-on"),
        # The file said something and the DJ has not allowed lookups to overrule it.
        pytest.param(
            ["https://mine.test/"], False, ["https://mine.test/"], id="tags-win-when-off"
        ),
        # Permission given, so what the lookups found is used.
        pytest.param(
            ["https://mine.test/"],
            True,
            ["https://a.test/x", "https://b.test/y", "https://mine.test/"],
            id="tags-overruled-when-on",
        ),
    ],
)
async def test_artistwebsites_respects_the_setting(bootstrap, tagged, replace, expected):
    """The file's own links are what recognition/replaceartistwebsites protects."""
    config = bootstrap
    config.cparser.setValue("recognition/replaceartistwebsites", replace)

    class _FakePlugin:  # pylint: disable=too-few-public-methods
        def __init__(self, url):
            self.url = url

        async def download_async(self, metadata, imagecache=None, **_kwargs):  # pylint: disable=unused-argument
            """Contribute this plugin's one URL, as the real plugins do."""
            return {"artistwebsites": [self.url]}

    processors = nowplaying.metadata.processors.MetadataProcessors(config=config)
    config.pluginobjs["artistextras"] = {
        "one": _FakePlugin("https://a.test/x"),
        "two": _FakePlugin("https://b.test/y"),
    }
    processors.extraslist = {0: ["one", "two"]}
    processors.metadata = {"artist": "WNP Mock Artist"}
    if tagged:
        processors.metadata["artistwebsites"] = list(tagged)
    processors._tagged_websites = bool(tagged)  # pylint: disable=protected-access

    await processors._artist_extras()  # pylint: disable=protected-access

    assert processors.metadata.get("artistwebsites") == expected


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "tagged,replace,expected",
    [
        pytest.param(None, False, ["https://mb.test/x"], id="no-tags-fills"),
        pytest.param(None, True, ["https://mb.test/x"], id="no-tags-fills-on"),
        pytest.param(
            ["https://mine.test/"], False, ["https://mine.test/"], id="tags-win-when-off"
        ),
        # The gate alone replaced here, losing the file's link.
        pytest.param(
            ["https://mine.test/"],
            True,
            ["https://mb.test/x", "https://mine.test/"],
            id="tags-kept-when-on",
        ),
    ],
)
async def test_musicbrainz_artistwebsites_respects_the_setting(
    bootstrap, tagged, replace, expected
):
    """MusicBrainz links are settled like the artist extras ones, not gated."""
    config = bootstrap
    config.cparser.setValue("musicbrainz/enabled", True)
    config.cparser.setValue("musicbrainz/fallback", False)
    config.cparser.setValue("recognition/replaceartistwebsites", replace)
    config.plugins["recognition"] = []

    processors = nowplaying.metadata.processors.MetadataProcessors(config=config)
    processors.metadata = {"artist": "WNP Mock Artist", "title": "WNP Mock Title"}
    if tagged:
        processors.metadata["artistwebsites"] = list(tagged)

    with unittest.mock.patch("nowplaying.musicbrainz.MusicBrainzHelper") as helper:
        helper.return_value.recognize = unittest.mock.AsyncMock(
            return_value={"artistwebsites": ["https://mb.test/x"]}
        )
        await processors._process_plugins(skipplugins=True)  # pylint: disable=protected-access

    assert processors.metadata.get("artistwebsites") == expected
