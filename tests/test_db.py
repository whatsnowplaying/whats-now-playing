#!/usr/bin/env python3
"""test metadata DB"""

import pytest

import nowplaying.db  # pylint: disable=import-error
import nowplaying.utils  # pylint: disable=import-error


def results(expected, metadata):
    """take a metadata result and compare to expected"""
    for expkey in expected:
        assert expkey in metadata
        assert expected[expkey] == metadata[expkey]
        del metadata[expkey]

    assert metadata == {}


@pytest.mark.asyncio
async def test_simple_check(bootstrap):
    """test writing false data"""
    metadb = nowplaying.db.MetadataDB(databasefile=bootstrap.dbtestfile, initialize=True)
    assert metadb


@pytest.mark.asyncio
async def test_empty_db(bootstrap):
    """test writing false data"""
    metadb = nowplaying.db.MetadataDB(databasefile=bootstrap.dbtestfile, initialize=True)
    await metadb.write_to_metadb(metadata=None)
    readdata = metadb.read_last_meta()

    assert readdata is None

    metadata = {"filename": "tests/audio/15_Ghosts_II_64kb_orig.mp3"}
    await metadb.write_to_metadb(metadata=metadata)
    readdata = metadb.read_last_meta()
    assert readdata is None


@pytest.mark.asyncio
async def test_empty_db_async(bootstrap):
    """test writing false data"""
    metadb = nowplaying.db.MetadataDB(databasefile=bootstrap.dbtestfile, initialize=True)
    await metadb.write_to_metadb(metadata=None)
    readdata = await metadb.read_last_meta_async()

    assert readdata is None

    metadata = {"filename": "tests/audio/15_Ghosts_II_64kb_orig.mp3"}
    await metadb.write_to_metadb(metadata=metadata)
    readdata = await metadb.read_last_meta_async()
    assert readdata is None


@pytest.mark.asyncio
async def test_data_db1(bootstrap):
    """simple data test"""
    metadb = nowplaying.db.MetadataDB(databasefile=bootstrap.dbtestfile, initialize=True)

    expected = {
        "acoustidid": None,
        "album": "Ghosts I - IV",
        "albumartist": None,
        "artist": "Nine Inch Nails",
        "artistlongbio": None,
        "artistshortbio": None,
        "artistwebsites": None,
        "bitrate": "64000",
        "bpm": None,
        "comments": None,
        "composer": None,
        "cover_palette": None,
        "cover_palette_lighting": None,
        "cover_palette_type": None,
        "coverimagetype": None,
        "coverurl": None,
        "date": None,
        "deck": None,
        "disc": None,
        "disc_total": None,
        "discsubtitle": None,
        "duration": None,
        "duration_hhmmss": None,
        "filename": "tests/audio/15_Ghosts_II_64kb_orig.mp3",
        "fpcalcduration": None,
        "fpcalcfingerprint": None,
        "genre": None,
        "genres": None,
        "grouping": None,
        "has_video": False,
        "hostfqdn": None,
        "hostip": None,
        "hostname": None,
        "httpport": None,
        "imagecacheartist": None,
        "imagecachealbum": None,
        "isrc": None,
        "key": None,
        "label": None,
        "lang": None,
        "musicbrainzalbumid": None,
        "musicbrainzartistid": None,
        "musicbrainzrecordingid": None,
        "musicbrainzreleasegroupid": None,
        "previoustrack": [{"artist": "Nine Inch Nails", "title": "15 Ghosts II"}],
        "requester": None,
        "requestdisplayname": None,
        "requestedfor": None,
        "remote_charts_submitted": None,
        "source_agent_name": None,
        "source_agent_version": None,
        "title": "15 Ghosts II",
        "track": "15",
        "track_total": None,
        "track_received": None,
    }

    await metadb.write_to_metadb(metadata=expected)
    readdata = metadb.read_last_meta()

    expected["dbid"] = 1
    results(expected, readdata)


@pytest.mark.asyncio
async def test_data_db2(bootstrap):
    """more complex data test"""
    metadb = nowplaying.db.MetadataDB(databasefile=bootstrap.dbtestfile, initialize=True)

    expected = {
        "album": "Secret Samadhi",
        "artist": "LĪVE",
        "artistlogoraw": "Rawr! I'm an image!",
        "artistthumbnailraw": "Quack! Am I duck?",
        "bpm": 91,
        "coverimageraw": "Grr! I'm an image!",
        "date": "1997",
        "deck": 1,
        "filename": "/Users/aw/Music/songs/LĪVE/Secret Samadhi/02 Lakini's Juice.mp3",
        "genre": "Rock",
        "has_video": False,
        "key": "C#m",
        "label": "Radioactive Records",
        "musicbrainzalbumid": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
        "musicbrainzartistid": ["b7ffd2af-418f-4be2-bdd1-22f8b48613da"],
        "title": "Lakini's Juice",
        "genres": ["trip-hop", "electronic", "country"],
    }

    await metadb.write_to_metadb(metadata=expected)
    readdata = metadb.read_last_meta()

    expected = {
        "acoustidid": None,
        "album": "Secret Samadhi",
        "albumartist": None,
        "artist": "LĪVE",
        "artistlongbio": None,
        "artistshortbio": None,
        "artistlogoraw": "Rawr! I'm an image!",
        "artistthumbnailraw": "Quack! Am I duck?",
        "artistwebsites": None,
        "bitrate": None,
        "bpm": "91",
        "comments": None,
        "composer": None,
        "cover_palette": None,
        "cover_palette_lighting": None,
        "cover_palette_type": None,
        "coverimageraw": "Grr! I'm an image!",
        "coverimagetype": None,
        "coverurl": None,
        "date": "1997",
        "deck": "1",
        "disc": None,
        "disc_total": None,
        "discsubtitle": None,
        "duration": None,
        "duration_hhmmss": None,
        "filename": "/Users/aw/Music/songs/LĪVE/Secret Samadhi/02 Lakini's Juice.mp3",
        "fpcalcduration": None,
        "fpcalcfingerprint": None,
        "genre": "Rock",
        "genres": ["trip-hop", "electronic", "country"],
        "grouping": None,
        "has_video": False,
        "hostfqdn": None,
        "hostip": None,
        "hostname": None,
        "httpport": None,
        "imagecacheartist": None,
        "imagecachealbum": None,
        "isrc": None,
        "key": "C#m",
        "label": "Radioactive Records",
        "lang": None,
        "musicbrainzalbumid": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
        "musicbrainzartistid": ["b7ffd2af-418f-4be2-bdd1-22f8b48613da"],
        "musicbrainzrecordingid": None,
        "musicbrainzreleasegroupid": None,
        "previoustrack": [{"artist": "LĪVE", "title": "Lakini's Juice"}],
        "requester": None,
        "requestdisplayname": None,
        "requestedfor": None,
        "remote_charts_submitted": None,
        "source_agent_name": None,
        "source_agent_version": None,
        "title": "Lakini's Juice",
        "track": None,
        "track_total": None,
        "track_received": None,
        "dbid": 1,
    }

    results(expected, readdata)


@pytest.mark.asyncio
async def test_data_dbid(bootstrap):
    """make sure dbid increments"""
    metadb = nowplaying.db.MetadataDB(databasefile=bootstrap.dbtestfile, initialize=True)

    expected = {
        "artist": "Nine Inch Nails",
        "title": "15 Ghosts II",
    }

    await metadb.write_to_metadb(metadata=expected)
    readdata = metadb.read_last_meta()

    expected = {
        "artist": "Great Artist Here",
        "title": "Great Title Here",
    }

    await metadb.write_to_metadb(metadata=expected)
    readdata = metadb.read_last_meta()

    assert readdata["dbid"] == 2


@pytest.mark.asyncio
async def test_data_previoustrack(bootstrap):
    """test the previoustrack functionality"""
    metadb = nowplaying.db.MetadataDB(databasefile=bootstrap.dbtestfile, initialize=True)

    for counter in range(4):
        await metadb.write_to_metadb(metadata={"artist": f"a{counter}", "title": f"t{counter}"})

    readdata = metadb.read_last_meta()

    assert readdata["previoustrack"][0] == {"artist": "a3", "title": "t3"}
    assert readdata["previoustrack"][1] == {"artist": "a2", "title": "t2"}


## NOTE: these don't check content, just make sure
## there are no crashes


def test_empty_setlist(bootstrap):
    """test a simple empty db"""
    config = bootstrap
    config.cparser.setValue("setlist/enabled", True)
    nowplaying.db.create_setlist(config)


@pytest.mark.asyncio
async def test_simple_setlist(bootstrap):
    """test a single entry db"""
    config = bootstrap
    config.cparser.setValue("setlist/enabled", True)
    metadb = nowplaying.db.MetadataDB(databasefile=bootstrap.dbtestfile, initialize=True)

    expected = {
        "artist": "Great Artist Here",
        "title": "Great Title Here",
    }

    await metadb.write_to_metadb(metadata=expected)
    nowplaying.db.create_setlist(config, databasefile=metadb.databasefile)


@pytest.mark.asyncio
async def test_missingartist_setlist(bootstrap):
    """test a single entry db"""
    config = bootstrap
    config.cparser.setValue("setlist/enabled", True)
    metadb = nowplaying.db.MetadataDB(databasefile=bootstrap.dbtestfile, initialize=True)

    expected = {
        "artist": None,
        "title": "Great Title Here",
    }

    await metadb.write_to_metadb(metadata=expected)
    nowplaying.db.create_setlist(config, databasefile=metadb.databasefile)
