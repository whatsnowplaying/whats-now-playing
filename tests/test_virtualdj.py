#!/usr/bin/env python3
"""test virtualdj"""

import asyncio
import logging
import os
import pathlib
import sys
import tempfile

import pytest
import watchdog.events
import watchdog.observers.polling  # pylint: disable=import-error

import nowplaying.config
import nowplaying.inputs.m3u  # pylint: disable=import-error
import nowplaying.inputs.virtualdj  # pylint: disable=import-error
import nowplaying.utils  # pylint: disable=import-error
import nowplaying.utils.sqlite


@pytest.fixture
def virtualdj_bootstrap(bootstrap):  # pylint: disable=redefined-outer-name
    """bootstrap test"""
    with tempfile.TemporaryDirectory() as newpath:
        config = bootstrap
        config.cparser.setValue("virtualdj/history", newpath)
        config.cparser.sync()
        yield config


def results(expected, metadata):
    """take a metadata result and compare to expected"""
    for expkey in expected:
        assert expkey in metadata
        assert expected[expkey] == metadata[expkey]
        del metadata[expkey]

    assert metadata == {}


def write_virtualdj(virtualdj, filename):
    """create virtualdj file with content"""
    with open(virtualdj, "w") as virtualdjfn:  # pylint: disable=unspecified-encoding
        virtualdjfn.write(f"#EXTM3U{os.linesep}")
        virtualdjfn.write(f"{filename}{os.linesep}")


def write_virtualdj8(virtualdj, filename):
    """create virtualdj file with content"""
    with open(virtualdj, "w", encoding="utf-8") as virtualdjfn:
        virtualdjfn.write(f"#EXTM3U{os.linesep}")
        virtualdjfn.write(f"{filename}{os.linesep}")


def write_extvdj_remix(virtualdj):
    """create virtualdj file with VDJ"""
    with open(virtualdj, "w", encoding="utf-8") as virtualdjfn:
        virtualdjfn.write("#EXTVDJ:<time>21:39</time><lastplaytime>1674884385</lastplaytime>")
        virtualdjfn.write(
            "<artist>j. period</artist><title>Buddy [Remix]</title><remix>feat. De La Soul"
        )
        virtualdjfn.write(f", Jungle Brothers, Q-Tip & Queen Latifah</remix>{os.linesep}")
        virtualdjfn.write(f"netsearch://dz715352532{os.linesep}")


def write_extvdj_virtualdj8(virtualdj):
    """create virtualdj file with VDJ"""
    with open(virtualdj, "w", encoding="utf-8") as virtualdjfn:
        virtualdjfn.write("#EXTVDJ:<time>21:39</time><lastplaytime>1674884385</lastplaytime>")
        virtualdjfn.write(
            "<artist>j. period</artist><title>Buddy [Remix]</title><remix>feat. De La Soul"
        )
        virtualdjfn.write(f", Jungle Brothers, Q-Tip & Queen Latifah</remix>{os.linesep}")
        virtualdjfn.write(f"netsearch://dz715352532{os.linesep}")
        virtualdjfn.write("#EXTVDJ:<time>21:41</time><lastplaytime>1674884510</lastplaytime>")
        virtualdjfn.write(
            f"<artist>Kid 'N Play</artist><title>Can You Dig That</title>{os.linesep}"
        )
        virtualdjfn.write(f"netsearch://dz85144450{os.linesep}")
        virtualdjfn.write("#EXTVDJ:<time>21:45</time><lastplaytime>1674884707</lastplaytime>")
        virtualdjfn.write("<artist>Lords Of The Underground</artist>")
        virtualdjfn.write(f"<title>Chief Rocka</title>{os.linesep}")
        virtualdjfn.write(f"netsearch://dz3130706{os.linesep}")


def write_extvdj_ampersand(virtualdj):
    """create virtualdj file with VDJ"""
    with open(virtualdj, "w", encoding="utf-8") as virtualdjfn:
        virtualdjfn.write("#EXTVDJ:<time>08:43</time><lastplaytime>1675701805</lastplaytime>")
        virtualdjfn.write("<artist>Nick Cave & The Bad Seeds</artist>")
        virtualdjfn.write(f"<title>Hollywood</title>{os.linesep}")
        virtualdjfn.write(f"netsearch://dz1873796677{os.linesep}")


@pytest.mark.asyncio
async def test_novirtualdj(virtualdj_bootstrap):  # pylint: disable=redefined-outer-name
    """automated integration test"""
    config = virtualdj_bootstrap
    mydir = config.cparser.value("virtualdj/history")
    if not os.path.exists(mydir):
        logging.error("mydir does not exist!")
    plugin = nowplaying.inputs.virtualdj.Plugin(config=config)
    await plugin.start()
    await asyncio.sleep(5)
    metadata = await plugin.getplayingtrack()
    await plugin.stop()
    await asyncio.sleep(5)
    assert not metadata.get("artist")
    assert not metadata.get("title")
    assert not metadata.get("filename")


@pytest.mark.asyncio
async def test_emptyvirtualdj(virtualdj_bootstrap):  # pylint: disable=redefined-outer-name
    """automated integration test"""
    config = virtualdj_bootstrap
    mydir = config.cparser.value("virtualdj/history")
    if not os.path.exists(mydir):
        logging.error("mydir does not exist!")
    pathlib.Path(os.path.join(mydir, "fake.m3u")).touch()
    plugin = nowplaying.inputs.virtualdj.Plugin(config=config)
    await plugin.start()
    await asyncio.sleep(5)
    metadata = await plugin.getplayingtrack()
    await plugin.stop()
    await asyncio.sleep(5)
    assert not metadata.get("artist")
    assert not metadata.get("title")
    assert not metadata.get("filename")


@pytest.mark.asyncio
async def test_emptyvirtualdj2(virtualdj_bootstrap):  # pylint: disable=redefined-outer-name
    """automated integration test"""
    config = virtualdj_bootstrap
    mydir = config.cparser.value("virtualdj/history")
    if not os.path.exists(mydir):
        logging.error("mydir does not exist!")
    with open(os.path.join(mydir, "fake.m3u"), "w") as virtualdjfh:  # pylint: disable=unspecified-encoding
        virtualdjfh.write(os.linesep)
        virtualdjfh.write(os.linesep)
    plugin = nowplaying.inputs.virtualdj.Plugin(config=config)
    await plugin.start()
    await asyncio.sleep(5)
    metadata = await plugin.getplayingtrack()
    await plugin.stop()
    await asyncio.sleep(5)
    assert not metadata.get("artist")
    assert not metadata.get("title")
    assert not metadata.get("filename")


@pytest.mark.macos
@pytest.mark.asyncio
async def test_no2newvirtualdj(virtualdj_bootstrap, getroot):  # pylint: disable=redefined-outer-name
    """automated integration test"""
    config = virtualdj_bootstrap
    myvirtualdjdir = config.cparser.value("virtualdj/history")
    plugin = nowplaying.inputs.virtualdj.Plugin(config=config, m3udir=myvirtualdjdir)
    metadata = await plugin.getplayingtrack()
    await plugin.start()
    await asyncio.sleep(5)
    metadata = await plugin.getplayingtrack()
    assert not metadata.get("artist")
    assert not metadata.get("title")
    assert not metadata.get("filename")

    testmp3 = os.path.join(getroot, "tests", "audio", "15_Ghosts_II_64kb_orig.mp3")
    virtualdjfile = os.path.join(myvirtualdjdir, "test.m3u")
    write_virtualdj(virtualdjfile, testmp3)
    await asyncio.sleep(1)
    metadata = await plugin.getplayingtrack()
    assert not metadata.get("artist")
    assert not metadata.get("title")
    assert metadata["filename"] == testmp3
    await plugin.stop()
    await asyncio.sleep(5)


@pytest.mark.asyncio
async def test_no2newvirtualdjpolltest(virtualdj_bootstrap, getroot):  # pylint: disable=redefined-outer-name
    """automated integration test"""
    config = virtualdj_bootstrap
    myvirtualdjdir = config.cparser.value("virtualdj/history")
    config.cparser.setValue("quirks/pollingobserver", True)
    config.cparser.setValue("quirks/pollinginterval", 0.1)  # Fast polling for tests
    plugin = nowplaying.inputs.virtualdj.Plugin(config=config, m3udir=myvirtualdjdir)
    metadata = await plugin.getplayingtrack()
    await plugin.start()
    await asyncio.sleep(1)
    assert not metadata.get("artist")
    assert not metadata.get("title")
    assert not metadata.get("filename")
    assert isinstance(plugin.observer, watchdog.observers.polling.PollingObserver)

    testmp3 = os.path.join(getroot, "tests", "audio", "15_Ghosts_II_64kb_orig.mp3")
    virtualdjfile = os.path.join(myvirtualdjdir, "test.m3u")
    write_virtualdj(virtualdjfile, testmp3)
    await asyncio.sleep(1)  # Much faster with 0.1s polling interval
    metadata = await plugin.getplayingtrack()
    assert not metadata.get("artist")
    assert not metadata.get("title")
    assert metadata["filename"] == testmp3
    await plugin.stop()
    await asyncio.sleep(1)


@pytest.mark.asyncio
async def test_noencodingvirtualdj8(virtualdj_bootstrap, getroot):  # pylint: disable=redefined-outer-name
    """automated integration test"""
    config = virtualdj_bootstrap
    myvirtualdjdir = config.cparser.value("virtualdj/history")
    plugin = nowplaying.inputs.virtualdj.Plugin(config=config, m3udir=myvirtualdjdir)
    await plugin.start()
    await asyncio.sleep(5)
    metadata = await plugin.getplayingtrack()

    testmp3 = os.path.join(getroot, "tests", "audio", "15_Ghosts_II_64kb_orig.mp3")
    virtualdjfile = os.path.join(myvirtualdjdir, "test.m3u")
    write_virtualdj8(virtualdjfile, testmp3)
    await asyncio.sleep(1)
    metadata = await plugin.getplayingtrack()
    assert not metadata.get("artist")
    assert not metadata.get("title")
    assert metadata["filename"] == testmp3
    await plugin.stop()
    await asyncio.sleep(5)


@pytest.mark.macos
@pytest.mark.asyncio
async def test_encodingvirtualdj(virtualdj_bootstrap, getroot):  # pylint: disable=redefined-outer-name
    """automated integration test"""
    config = virtualdj_bootstrap
    myvirtualdjdir = config.cparser.value("virtualdj/history")
    plugin = nowplaying.inputs.virtualdj.Plugin(config=config, m3udir=myvirtualdjdir)
    await plugin.start()
    await asyncio.sleep(5)
    testmp3 = os.path.join(getroot, "tests", "audio", "15_Ghosts_II_64kb_füllytâgged.mp3")
    virtualdjfile = os.path.join(myvirtualdjdir, "test.m3u")
    write_virtualdj(virtualdjfile, testmp3)
    await asyncio.sleep(1)
    metadata = await plugin.getplayingtrack()
    assert not metadata.get("artist")
    assert not metadata.get("title")
    assert metadata["filename"] == testmp3
    await plugin.stop()
    await asyncio.sleep(5)


@pytest.mark.asyncio
async def test_vdjvirtualdj_normal(virtualdj_bootstrap):  # pylint: disable=redefined-outer-name
    """automated integration test"""
    config = virtualdj_bootstrap
    myvirtualdjdir = config.cparser.value("virtualdj/history")
    plugin = nowplaying.inputs.virtualdj.Plugin(config=config, m3udir=myvirtualdjdir)
    await plugin.start()
    await asyncio.sleep(5)
    virtualdjfile = os.path.join(myvirtualdjdir, "test.m3u")
    write_extvdj_virtualdj8(virtualdjfile)
    await asyncio.sleep(1)
    metadata = await plugin.getplayingtrack()
    assert metadata.get("artist") == "Lords Of The Underground"
    assert metadata.get("title") == "Chief Rocka"
    assert not metadata.get("filename")
    await plugin.stop()
    await asyncio.sleep(5)


@pytest.mark.asyncio
async def test_vdjvirtualdj_remix(virtualdj_bootstrap):  # pylint: disable=redefined-outer-name
    """automated integration test"""
    config = virtualdj_bootstrap
    myvirtualdjdir = config.cparser.value("virtualdj/history")
    config.cparser.setValue("virtualdj/useremix", True)
    config.cparser.sync()
    plugin = nowplaying.inputs.virtualdj.Plugin(config=config, m3udir=myvirtualdjdir)
    await plugin.start()
    await asyncio.sleep(5)
    virtualdjfile = os.path.join(myvirtualdjdir, "test.m3u")
    write_extvdj_remix(virtualdjfile)
    await asyncio.sleep(1)
    metadata = await plugin.getplayingtrack()
    assert metadata.get("artist") == "j. period"
    assert (
        metadata.get("title")
        == "Buddy [Remix] (feat. De La Soul, Jungle Brothers, Q-Tip & Queen Latifah)"
    )
    assert not metadata.get("filename")
    await plugin.stop()
    await asyncio.sleep(5)


@pytest.mark.asyncio
async def test_m3u_remix(virtualdj_bootstrap):  # pylint: disable=redefined-outer-name
    """automated integration test"""
    config = virtualdj_bootstrap
    myvirtualdjdir = config.cparser.value("virtualdj/history")
    config.cparser.setValue("virtualdj/useremix", True)
    config.cparser.sync()
    virtualdjfile = os.path.join(myvirtualdjdir, "test.m3u")
    write_extvdj_remix(virtualdjfile)

    plugin = nowplaying.inputs.m3u.Plugin(config=config, m3udir=myvirtualdjdir)
    myevent = watchdog.events.FileModifiedEvent(virtualdjfile)
    plugin._read_track(myevent)  # pylint: disable=protected-access
    assert plugin.metadata["artist"] == "j. period"
    assert (
        plugin.metadata["title"]
        == "Buddy [Remix] (feat. De La Soul, Jungle Brothers, Q-Tip & Queen Latifah)"
    )
    await plugin.stop()


@pytest.mark.asyncio
async def test_vdjvirtualdj_noremix(virtualdj_bootstrap):  # pylint: disable=redefined-outer-name
    """automated integration test"""
    config = virtualdj_bootstrap
    myvirtualdjdir = config.cparser.value("virtualdj/history")
    config.cparser.setValue("virtualdj/useremix", False)
    config.cparser.sync()
    plugin = nowplaying.inputs.virtualdj.Plugin(config=config, m3udir=myvirtualdjdir)
    await plugin.start()
    await asyncio.sleep(5)
    virtualdjfile = os.path.join(myvirtualdjdir, "test.m3u")
    write_extvdj_remix(virtualdjfile)
    await asyncio.sleep(1)
    metadata = await plugin.getplayingtrack()
    assert metadata.get("artist") == "j. period"
    assert metadata.get("title") == "Buddy [Remix]"
    assert not metadata.get("filename")
    await plugin.stop()
    await asyncio.sleep(5)


@pytest.mark.asyncio
async def test_vdjvirtualdj_ampersand(virtualdj_bootstrap):  # pylint: disable=redefined-outer-name
    """automated integration test"""
    config = virtualdj_bootstrap
    myvirtualdjdir = config.cparser.value("virtualdj/history")
    plugin = nowplaying.inputs.virtualdj.Plugin(config=config, m3udir=myvirtualdjdir)
    await plugin.start()
    await asyncio.sleep(5)
    virtualdjfile = os.path.join(myvirtualdjdir, "test.m3u")
    write_extvdj_ampersand(virtualdjfile)
    await asyncio.sleep(1)
    metadata = await plugin.getplayingtrack()
    assert metadata.get("artist") == "Nick Cave & The Bad Seeds"
    assert metadata.get("title") == "Hollywood"
    assert not metadata.get("filename")
    await plugin.stop()
    await asyncio.sleep(5)


@pytest.mark.macos
@pytest.mark.asyncio
async def test_no2newvirtualdj8(virtualdj_bootstrap, getroot):  # pylint: disable=redefined-outer-name
    """automated integration test"""
    config = virtualdj_bootstrap
    myvirtualdjdir = config.cparser.value("virtualdj/history")
    plugin = nowplaying.inputs.virtualdj.Plugin(config=config, m3udir=myvirtualdjdir)
    await plugin.start()
    await asyncio.sleep(5)
    metadata = await plugin.getplayingtrack()
    assert not metadata.get("artist")
    assert not metadata.get("title")
    assert not metadata.get("filename")

    testmp3 = os.path.join(getroot, "tests", "audio", "15_Ghosts_II_64kb_füllytâgged.mp3")
    virtualdjfile = os.path.join(myvirtualdjdir, "test.m3u")
    write_virtualdj8(virtualdjfile, testmp3)
    await asyncio.sleep(1)
    metadata = await plugin.getplayingtrack()
    assert not metadata.get("artist")
    assert not metadata.get("title")
    assert metadata["filename"] == testmp3
    await plugin.stop()
    await asyncio.sleep(5)


@pytest.mark.macos
@pytest.mark.asyncio
async def test_virtualdjrelative(virtualdj_bootstrap):  # pylint: disable=redefined-outer-name
    """automated integration test"""
    config = virtualdj_bootstrap
    myvirtualdjdir = config.cparser.value("virtualdj/history")
    myvirtualdjpath = pathlib.Path(myvirtualdjdir)
    plugin = nowplaying.inputs.virtualdj.Plugin(config=config, m3udir=myvirtualdjdir)
    await plugin.start()
    await asyncio.sleep(5)
    metadata = await plugin.getplayingtrack()
    assert not metadata.get("artist")
    assert not metadata.get("title")
    assert not metadata.get("filename")

    testmp3 = os.path.join("fakedir", "15_Ghosts_II_64kb_orig.mp3")
    myvirtualdjpath.joinpath("fakedir").mkdir(parents=True, exist_ok=True)
    myvirtualdjpath.joinpath(testmp3).touch()
    virtualdjfile = myvirtualdjpath.joinpath("test.m3u")
    write_virtualdj(virtualdjfile, testmp3)
    fullpath = myvirtualdjpath.joinpath("fakedir", "15_Ghosts_II_64kb_orig.mp3")
    await asyncio.sleep(1)
    metadata = await plugin.getplayingtrack()
    assert not metadata.get("artist")
    assert not metadata.get("title")
    assert fullpath.resolve() == pathlib.Path(metadata["filename"]).resolve()

    await plugin.stop()
    await asyncio.sleep(5)


@pytest.mark.macos
@pytest.mark.asyncio
async def test_virtualdjrelativesubst(virtualdj_bootstrap, getroot):  # pylint: disable=redefined-outer-name
    """automated integration test"""
    config = virtualdj_bootstrap
    audiodir = getroot.joinpath("tests", "audio")
    myvirtualdjdir = pathlib.Path(config.cparser.value("virtualdj/history"))
    if sys.platform == "darwin":
        myvirtualdjdir = myvirtualdjdir.resolve()
    config.cparser.setValue("quirks/filesubst", True)
    config.cparser.setValue("quirks/filesubstin", str(myvirtualdjdir.joinpath("fakedir")))
    config.cparser.setValue("quirks/filesubstout", str(audiodir))
    plugin = nowplaying.inputs.virtualdj.Plugin(config=config, m3udir=str(myvirtualdjdir))
    await plugin.start()
    await asyncio.sleep(5)
    metadata = await plugin.getplayingtrack()
    assert not metadata.get("artist")
    assert not metadata.get("title")
    assert not metadata.get("filename")

    testmp3 = str(pathlib.Path("fakedir").joinpath("15_Ghosts_II_64kb_orig.mp3"))
    myvirtualdjdir.joinpath("fakedir").mkdir(parents=True, exist_ok=True)
    myvirtualdjdir.joinpath(testmp3).touch()
    virtualdjfile = str(myvirtualdjdir.joinpath("test.m3u"))
    write_virtualdj(virtualdjfile, testmp3)
    await asyncio.sleep(5)
    metadata = await plugin.getplayingtrack()
    assert metadata["filename"] == str(audiodir.joinpath("15_Ghosts_II_64kb_orig.mp3"))
    await plugin.stop()
    await asyncio.sleep(5)


@pytest.mark.asyncio
async def test_virtualdjstream(virtualdj_bootstrap):  # pylint: disable=redefined-outer-name
    """automated integration test"""
    config = virtualdj_bootstrap
    myvirtualdjdir = config.cparser.value("virtualdj/history")
    plugin = nowplaying.inputs.virtualdj.Plugin(config=config, m3udir=myvirtualdjdir)
    await plugin.start()
    await asyncio.sleep(5)
    metadata = await plugin.getplayingtrack()
    assert not metadata.get("artist")
    assert not metadata.get("title")
    assert not metadata.get("filename")

    virtualdjfile = os.path.join(myvirtualdjdir, "test.m3u")
    write_virtualdj(virtualdjfile, "http://somecooltrack")
    await asyncio.sleep(1)
    metadata = await plugin.getplayingtrack()
    assert not metadata.get("artist")
    assert not metadata.get("title")
    assert not metadata.get("filename")

    await plugin.stop()
    await asyncio.sleep(5)


@pytest.mark.asyncio
async def test_virtualdjmixmode(virtualdj_bootstrap):  # pylint: disable=redefined-outer-name
    """make sure mix mode is always newest"""
    config = virtualdj_bootstrap
    plugin = nowplaying.inputs.virtualdj.Plugin(config=config)
    await plugin.start()
    await asyncio.sleep(5)
    assert plugin.validmixmodes()[0] == "newest"
    assert plugin.setmixmode("fred") == "newest"
    assert plugin.getmixmode() == "newest"
    await plugin.stop()
    await asyncio.sleep(5)


@pytest.mark.asyncio
async def test_playlist_read(virtualdj_bootstrap, getroot):  # pylint: disable=redefined-outer-name
    """test getting random tracks"""
    config = virtualdj_bootstrap
    config.cparser.setValue("quirks/filesubst", True)
    config.cparser.setValue("quirks/filesubstin", "/SRCROOT")
    config.cparser.setValue("quirks/filesubstout", str(getroot))
    playlistdir = getroot.joinpath("tests", "playlists", "virtualdj")
    myvirtualdjdir = config.cparser.value("virtualdj/history")
    config.cparser.setValue("virtualdj/playlists", playlistdir)
    plugin = nowplaying.inputs.virtualdj.Plugin(config=config, m3udir=myvirtualdjdir)
    plugin.initdb()
    filename = await plugin.getrandomtrack("videos")
    assert filename
    filename = await plugin.getrandomtrack("testplaylist")
    assert filename


def test_sax_handler_expanded_metadata():
    """Test VirtualDJSAXHandler extracts expanded metadata fields"""
    # Create temporary database - use delete=False for Windows compatibility
    with tempfile.NamedTemporaryFile(delete=False) as temp_db:
        temp_db_path = temp_db.name
    try:
        with nowplaying.utils.sqlite.sqlite_connection(temp_db_path) as conn:
            cursor = conn.cursor()

            # Create songs table with expanded metadata
            cursor.execute("""
                CREATE TABLE songs (
                    artist TEXT, title TEXT, album TEXT, filename TEXT,
                    genre TEXT, year TEXT, bpm TEXT, key TEXT, label TEXT, tracknumber TEXT,
                    grouping TEXT,
                    id INTEGER PRIMARY KEY AUTOINCREMENT
                )
            """)

            # Test SAX handler
            handler = nowplaying.inputs.virtualdj.VirtualDJSAXHandler(cursor)

            # Simulate Song element with expanded metadata
            handler.startElement("Song", {"FilePath": "/path/to/test.mp3"})
            handler.startElement(
                "Tags",
                {
                    "Author": "Test Artist",
                    "Title": "Test Song",
                    "Album": "Test Album",
                    "Genre": "Electronic",
                    "Year": "2023",
                    "Bpm": "0.458015",  # VDJ stores seconds-per-beat → 131.0 BPM
                    "Key": "Am",
                    "Label": "Test Records",
                    "TrackNumber": "5",
                    "Grouping": "Energy 7",
                },
            )
            handler.endElement("Song")

            # Verify data was inserted with all fields
            cursor.execute("SELECT * FROM songs")
            row = cursor.fetchone()

            assert row[0] == "Test Artist"  # artist
            assert row[1] == "Test Song"  # title
            assert row[2] == "Test Album"  # album
            assert row[3] == "/path/to/test.mp3"  # filename
            assert row[4] == "Electronic"  # genre
            assert row[5] == "2023"  # year
            assert row[6] == "131.0"  # bpm (converted from seconds-per-beat)
            assert row[7] == "Am"  # key
            assert row[8] == "Test Records"  # label
            assert row[9] == "5"  # tracknumber
            assert row[10] == "Energy 7"  # grouping
    finally:
        # Clean up temporary file
        if os.path.exists(temp_db_path):
            os.unlink(temp_db_path)


def test_sax_handler_partial_metadata():
    """Test VirtualDJSAXHandler handles missing metadata fields gracefully"""
    # Create temporary database - use delete=False for Windows compatibility
    with tempfile.NamedTemporaryFile(delete=False) as temp_db:
        temp_db_path = temp_db.name
    try:
        with nowplaying.utils.sqlite.sqlite_connection(temp_db_path) as conn:
            cursor = conn.cursor()

            cursor.execute("""
                CREATE TABLE songs (
                    artist TEXT, title TEXT, album TEXT, filename TEXT,
                    genre TEXT, year TEXT, bpm TEXT, key TEXT, label TEXT, tracknumber TEXT,
                    grouping TEXT,
                    id INTEGER PRIMARY KEY AUTOINCREMENT
                )
            """)

            handler = nowplaying.inputs.virtualdj.VirtualDJSAXHandler(cursor)

            # Simulate Song with only basic metadata
            handler.startElement("Song", {"FilePath": "/path/to/basic.mp3"})
            handler.startElement(
                "Tags",
                {
                    "Author": "Basic Artist",
                    "Title": "Basic Song",
                    # Missing album, genre, year, bpm, key, label, tracknumber
                },
            )
            handler.endElement("Song")

            # Verify data was inserted with None for missing fields
            cursor.execute("SELECT * FROM songs")
            row = cursor.fetchone()

            assert row[0] == "Basic Artist"  # artist
            assert row[1] == "Basic Song"  # title
            assert row[2] is None  # album (missing)
            assert row[3] == "/path/to/basic.mp3"  # filename
            assert row[4] is None  # genre (missing)
            assert row[5] is None  # year (missing)
            assert row[6] is None  # bmp (missing)
            assert row[7] is None  # key (missing)
            assert row[8] is None  # label (missing)
            assert row[9] is None  # tracknumber (missing)
            assert row[10] is None  # grouping (missing)
    finally:
        # Clean up temporary file
        if os.path.exists(temp_db_path):
            os.unlink(temp_db_path)


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("0.458015", "131.0"),  # seconds-per-beat → BPM
        ("0.5", "120.0"),  # seconds-per-beat → BPM
        ("10", "10.0"),  # boundary: exactly at BPM threshold
        ("128.0", "128.0"),  # already BPM (old format)
        ("133", "133.0"),  # already BPM (old format, no decimal)
        (None, None),  # missing
        ("0", None),  # zero
        ("-1", None),  # negative
        ("bad", None),  # non-numeric
    ],
)
def test_convert_bpm(raw, expected):
    """Test VirtualDJSAXHandler._convert_bpm handles both formats"""
    result = nowplaying.inputs.virtualdj.VirtualDJSAXHandler._convert_bpm(raw)  # pylint: disable=protected-access
    assert result == expected


def test_sax_handler_scan_key_fallback():
    """Test VirtualDJSAXHandler reads key from Scan element when Tags has none"""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_db = pathlib.Path(tmpdir) / "songs.db"
        with nowplaying.utils.sqlite.sqlite_connection(tmp_db) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE songs (
                    artist TEXT, title TEXT, album TEXT, filename TEXT,
                    genre TEXT, year TEXT, bpm TEXT, key TEXT, label TEXT, tracknumber TEXT,
                    grouping TEXT,
                    id INTEGER PRIMARY KEY AUTOINCREMENT
                )
            """)

            handler = nowplaying.inputs.virtualdj.VirtualDJSAXHandler(cursor)

            handler.startElement("Song", {"FilePath": "/path/to/track.mp3"})
            handler.startElement("Tags", {"Author": "Prince", "Title": "Dance With The Devil"})
            handler.startElement("Scan", {"Key": "Am", "Bpm": "0.729206"})
            handler.endElement("Song")

            cursor.execute("SELECT key, bpm FROM songs")
            row = cursor.fetchone()

            assert row[0] == "Am"
            assert row[1] == "82.3"  # converted from 0.729206 seconds-per-beat


def test_sax_handler_scan_does_not_override_tags_key():
    """Test VirtualDJSAXHandler does not overwrite key from Tags with Scan value"""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_db = pathlib.Path(tmpdir) / "songs.db"
        with nowplaying.utils.sqlite.sqlite_connection(tmp_db) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE songs (
                    artist TEXT, title TEXT, album TEXT, filename TEXT,
                    genre TEXT, year TEXT, bpm TEXT, key TEXT, label TEXT, tracknumber TEXT,
                    grouping TEXT,
                    id INTEGER PRIMARY KEY AUTOINCREMENT
                )
            """)

            handler = nowplaying.inputs.virtualdj.VirtualDJSAXHandler(cursor)

            handler.startElement("Song", {"FilePath": "/path/to/track.mp3"})
            handler.startElement("Tags", {"Author": "Artist", "Title": "Song", "Key": "Dm"})
            handler.startElement("Scan", {"Key": "Am"})
            handler.endElement("Song")

            cursor.execute("SELECT key FROM songs")
            row = cursor.fetchone()

            assert row[0] == "Dm"


@pytest.mark.asyncio
async def test_getplayingtrack_enriches_from_songs_db(
    virtualdj_bootstrap,  # pylint: disable=redefined-outer-name
):
    """getplayingtrack should enrich M3U metadata with songs DB data via filename lookup"""
    config = virtualdj_bootstrap
    myvirtualdjdir = config.cparser.value("virtualdj/history")
    plugin = nowplaying.inputs.virtualdj.Plugin(config=config, m3udir=myvirtualdjdir)

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_db = pathlib.Path(tmpdir) / "songs.db"
        audio_file = pathlib.Path(tmpdir) / "test.mp3"
        audio_file.touch()

        plugin.songs_databasefile = tmp_db
        with nowplaying.utils.sqlite.sqlite_connection(tmp_db) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "CREATE TABLE songs ("
                "artist TEXT, title TEXT, album TEXT, filename TEXT, "
                "genre TEXT, year TEXT, bpm TEXT, key TEXT, label TEXT, tracknumber TEXT, "
                "id INTEGER PRIMARY KEY AUTOINCREMENT)"
            )
            cursor.execute(
                "INSERT INTO songs (artist, title, album, filename, genre, bpm, key) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    "Test Artist",
                    "Test Song",
                    "Test Album",
                    str(audio_file),
                    "Electronic",
                    "128",
                    "Am",
                ),
            )

        plugin.metadata = {
            "artist": "Test Artist",
            "title": "Test Song",
            "filename": str(audio_file),
        }
        metadata = await plugin.getplayingtrack()

        assert metadata.get("artist") == "Test Artist"
        assert metadata.get("title") == "Test Song"
        assert metadata.get("album") == "Test Album"
        assert metadata.get("genre") == "Electronic"
        assert metadata.get("bpm") == "128.0"
        assert metadata.get("key") == "Am"
        assert metadata.get("filename") == str(audio_file)
        # this songs table predates the grouping column
        assert metadata.get("grouping") is None


@pytest.mark.asyncio
async def test_getplayingtrack_grouping_from_songs_db(
    virtualdj_bootstrap: nowplaying.config.ConfigFile,  # pylint: disable=redefined-outer-name
) -> None:
    """Grouping from VirtualDJ's database reaches the metadata"""
    config = virtualdj_bootstrap
    myvirtualdjdir = config.cparser.value("virtualdj/history")
    plugin = nowplaying.inputs.virtualdj.Plugin(config=config, m3udir=myvirtualdjdir)

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_db = pathlib.Path(tmpdir) / "songs.db"
        plugin.songs_databasefile = tmp_db
        with nowplaying.utils.sqlite.sqlite_connection(tmp_db) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "CREATE TABLE songs ("
                "artist TEXT, title TEXT, album TEXT, filename TEXT, "
                "genre TEXT, grouping TEXT, year TEXT, bpm TEXT, key TEXT, label TEXT, "
                "tracknumber TEXT, id INTEGER PRIMARY KEY AUTOINCREMENT)"
            )
            cursor.execute(
                "INSERT INTO songs (artist, title, filename, grouping) VALUES (?, ?, ?, ?)",
                ("Test Artist", "Test Song", "netsearch://vj12345", "Peak Time"),
            )

        plugin.metadata = {
            "artist": "Test Artist",
            "title": "Test Song",
            "filename": "netsearch://vj12345",
        }
        metadata = await plugin.getplayingtrack()

        assert metadata.get("grouping") == "Peak Time"


@pytest.mark.asyncio
async def test_getplayingtrack_no_db_match_returns_raw(
    virtualdj_bootstrap,  # pylint: disable=redefined-outer-name
):
    """getplayingtrack falls back to raw M3U metadata when filename not in songs DB"""
    config = virtualdj_bootstrap
    myvirtualdjdir = config.cparser.value("virtualdj/history")
    plugin = nowplaying.inputs.virtualdj.Plugin(config=config, m3udir=myvirtualdjdir)

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_db = pathlib.Path(tmpdir) / "songs.db"

        plugin.songs_databasefile = tmp_db
        with nowplaying.utils.sqlite.sqlite_connection(tmp_db) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "CREATE TABLE songs ("
                "artist TEXT, title TEXT, album TEXT, filename TEXT, "
                "genre TEXT, year TEXT, bpm TEXT, key TEXT, label TEXT, tracknumber TEXT, "
                "id INTEGER PRIMARY KEY AUTOINCREMENT)"
            )

        plugin.metadata = {"artist": "Unknown", "title": "Streaming Track", "filename": None}
        metadata = await plugin.getplayingtrack()

        assert metadata.get("artist") == "Unknown"
        assert metadata.get("title") == "Streaming Track"
        assert metadata.get("album") is None
