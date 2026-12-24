#!/usr/bin/env python3
"""routines to read/write the metadb"""

import copy
import logging
import os
import pathlib
import sqlite3
import sys
import time
from typing import TYPE_CHECKING, Any

import aiosqlite
import watchdog.observers.api  # pylint: disable=import-error, no-name-in-module
from PySide6.QtCore import QStandardPaths  # pylint: disable=import-error, no-name-in-module
from watchdog.events import PatternMatchingEventHandler  # pylint: disable=import-error
from watchdog.observers import Observer  # pylint: disable=import-error

import nowplaying.utils.sqlite

if TYPE_CHECKING:
    import nowplaying.config
    from nowplaying.types import TrackMetadata


SPLITSTR = "@@SPLITHERE@@"

METADATALIST = [
    "acoustidid",
    "cover_palette",
    "cover_palette_lighting",
    "cover_palette_type",
    "album",
    "albumartist",
    "artist",
    "artistwebsites",
    "artistlongbio",
    "artistshortbio",
    "bitrate",
    "bpm",
    "comments",
    "composer",
    "coverimagetype",
    "coverurl",
    "date",
    "deck",
    "disc",
    "disc_total",
    "discsubtitle",
    "duration",
    "duration_hhmmss",
    "filename",
    "fpcalcduration",
    "fpcalcfingerprint",
    "genre",
    "genres",
    "grouping",
    "has_video",
    "hostfqdn",
    "hostip",
    "hostname",
    "httpport",
    "isrc",
    "key",
    "label",
    "lang",
    "musicbrainzalbumid",
    "musicbrainzartistid",
    "musicbrainzrecordingid",
    "musicbrainzreleasegroupid",
    "imagecacheartist",
    "imagecachealbum",
    "requestdisplayname",
    "requestedfor",
    "requester",
    "remote_charts_submitted",
    "source_agent_name",
    "source_agent_version",
    "title",
    "track",
    "track_total",
    "track_received",
]

LISTFIELDS = [
    "artistwebsites",
    "genres",
    "isrc",
    "musicbrainzartistid",
]

BOOLFIELDS = [
    "has_video",
    "remote_charts_submitted",
]

# NOTE: artistfanartraw is never actually stored in this DB
# but putting it here triggers side-effects to force it to be
# treated as binary
METADATABLOBLIST = [
    "artistbannerraw",
    "artistfanartraw",
    "artistlogoraw",
    "artistthumbnailraw",
    "coverimageraw",
    "requesterimageraw",
]


class DBWatcher:
    """utility to watch for database changes"""

    def __init__(self, databasefile: str | pathlib.Path):
        self.observer: watchdog.observers.api.BaseObserver | None = None
        self.event_handler: PatternMatchingEventHandler | None = None
        self.updatetime: float = time.time()
        self.databasefile: str = str(databasefile)  # Convert to string for os.path functions
        self.callback: Any = None

    def start(self, customhandler=None):
        """fire up the watcher"""
        logging.debug("Asked for a DB watcher")
        directory = os.path.dirname(self.databasefile)
        filename = os.path.basename(self.databasefile)
        logging.info("Watching for changes on %s", self.databasefile)
        self.event_handler = PatternMatchingEventHandler(
            patterns=[filename],
            ignore_patterns=[".DS_Store"],
            ignore_directories=True,
            case_sensitive=False,
        )
        if not customhandler:
            self.event_handler.on_modified = self.update_time
            self.event_handler.on_created = self.update_time
        else:
            self.event_handler.on_modified = customhandler
            self.event_handler.on_created = customhandler
        self.observer = Observer()
        self.observer.schedule(self.event_handler, directory, recursive=False)
        self.observer.start()

    def is_alive(self) -> bool:
        """Whether the watch is actually delivering events.

        The emitter can die after start() returned without anything raising
        here -- scheduling a path another observer already holds kills it that
        way -- and it delivers nothing afterwards while looking exactly like a
        quiet directory.

        The observer's own thread is the wrong thing to ask: it is the event
        dispatcher, it loops on dispatch_events() swallowing queue.Empty, and it
        stays up whether or not any emitter is left feeding it. A dead emitter
        stays in the set, so each one has to be checked. An empty set is not
        alive rather than vacuously true; schedule() adds the emitter before
        start() returns, so empty means nothing is watching.
        """
        if not self.observer or not self.observer.is_alive():
            return False
        emitters = list(self.observer.emitters)
        return bool(emitters) and all(emitter.is_alive() for emitter in emitters)

    def update_time(self, event):  # pylint: disable=unused-argument
        """just need to update the time"""
        self.updatetime = time.time()

    def _set_callback(self, discardcallable):
        self.callback = discardcallable

    def stop(self):
        """stop the watcher"""
        logging.debug("watcher asked to stop")
        if self.observer:
            logging.debug("calling stop")
            self.observer.stop()
            logging.debug("calling join")
            self.observer.join()
            self.observer = None
        if self.callback:
            self.callback(self)


class MetadataDB:
    """Metadata DB module"""

    def __init__(self, databasefile: str | pathlib.Path | None = None, initialize: bool = False):
        self.watchers: set[DBWatcher] = set()

        self.databasefile: pathlib.Path = self.init_db_var(databasefile=databasefile)
        logging.debug("Metadata DB at %s", self.databasefile)
        if not self.databasefile.exists() or initialize:
            logging.debug("Setting up a new DB")
            self.setupsql()

    @staticmethod
    def init_db_var(databasefile: str | pathlib.Path | None) -> pathlib.Path:
        """split this out to make testing easier"""
        if databasefile:
            return pathlib.Path(databasefile)
        return pathlib.Path(
            QStandardPaths.standardLocations(QStandardPaths.CacheLocation)[0]
        ).joinpath("metadb", "npsql.db")

    def watcher(self):
        """get access to a watch on the database file"""
        watcher = DBWatcher(self.databasefile)
        self.watchers.add(watcher)
        watcher._set_callback(self.watchers.discard)  # pylint: disable=protected-access
        return watcher

    async def write_to_metadb(self, metadata: "TrackMetadata | None" = None) -> None:
        """update metadb"""

        def filterkeys(mydict: dict[str, Any]) -> dict[str, Any]:
            return {key: mydict[key] for key in METADATALIST + METADATABLOBLIST if key in mydict}

        logging.debug("Called (async) write_to_metadb")
        if metadata is None:
            logging.debug("metadata is None")
            return
        if not metadata or not METADATALIST or "title" not in metadata or "artist" not in metadata:
            logging.debug("metadata is either empty or too incomplete")
            return

        if not self.databasefile.exists():
            self.setupsql()

        # do not want to modify the original dictionary
        # otherwise Bad Things(tm) will happen
        mdcopy: dict[str, Any] = copy.deepcopy(dict(metadata))
        mdcopy["artistfanartraw"] = None

        # toss any keys we do not care about
        mdcopy = filterkeys(mdcopy)

        logging.debug("Adding record with %s/%s", mdcopy["artist"], mdcopy["title"])

        for key in METADATABLOBLIST:
            if key not in mdcopy:
                mdcopy[key] = None

        for data in mdcopy:
            if isinstance(mdcopy[data], list):
                mdcopy[data] = SPLITSTR.join(mdcopy[data])
            elif isinstance(mdcopy[data], bool):
                mdcopy[data] = "true" if mdcopy[data] else "false"
            elif isinstance(mdcopy[data], str) and len(mdcopy[data]) == 0:
                mdcopy[data] = None

        sql = "INSERT INTO currentmeta ("
        sql += ", ".join(mdcopy.keys()) + ") VALUES ("
        sql += "?," * (len(mdcopy.keys()) - 1) + "?)"
        datatuple = tuple(list(mdcopy.values()))

        async def _do_write() -> None:
            async with aiosqlite.connect(self.databasefile, timeout=10) as connection:
                cursor = await connection.cursor()
                await cursor.execute(sql, datatuple)
                await connection.commit()

        await nowplaying.utils.sqlite.retry_sqlite_operation_async(_do_write)

    def make_previoustracklist(self) -> list[dict[str, str]] | None:
        """create a reversed list of the tracks played"""

        if not self.databasefile.exists():
            logging.error("MetadataDB does not exist yet?")
            return None

        with nowplaying.utils.sqlite.sqlite_connection(
            self.databasefile, timeout=10, row_factory=sqlite3.Row
        ) as connection:
            cursor = connection.cursor()
            try:
                cursor.execute("""SELECT artist, title FROM currentmeta ORDER BY id DESC""")
            except sqlite3.OperationalError:
                return None

            records = cursor.fetchall()
            cursor.close()

        previouslist = []
        if records:
            previouslist.extend(
                {"artist": row["artist"], "title": row["title"]} for row in records
            )

        return previouslist

    async def make_previoustracklist_async(self) -> list[dict[str, str]] | None:
        """create a reversed list of the tracks played"""

        if not self.databasefile.exists():
            logging.error("MetadataDB does not exist yet?")
            return None

        records: list[sqlite3.Row] = []

        async def _do_read_list() -> None:
            async with aiosqlite.connect(self.databasefile, timeout=10) as connection:
                connection.row_factory = sqlite3.Row
                cursor = await connection.cursor()
                await cursor.execute("""SELECT artist, title FROM currentmeta ORDER BY id DESC""")
                rows = await cursor.fetchall()
                await connection.commit()
                records.extend(rows)

        try:
            await nowplaying.utils.sqlite.retry_sqlite_operation_async(_do_read_list)
        except sqlite3.OperationalError:
            return None

        previouslist = []
        if records:
            previouslist.extend(
                {"artist": row["artist"], "title": row["title"]} for row in records
            )

        return previouslist

    @staticmethod
    def _postprocess_read_last_meta(row: sqlite3.Row) -> "TrackMetadata":
        """common post-process of read_last_meta"""
        metadata: dict[str, Any] = {data: row[data] for data in METADATALIST}
        for key in METADATABLOBLIST:
            metadata[key] = row[key]
            if not metadata[key]:
                del metadata[key]

        for key in LISTFIELDS:
            metadata[key] = row[key]
            if metadata[key]:
                metadata[key] = metadata[key].split(SPLITSTR)

        for key in BOOLFIELDS:
            if key in row.keys():
                metadata[key] = row[key]
                if metadata[key] == "true":
                    metadata[key] = True
                elif metadata[key] == "false":
                    metadata[key] = False
                else:
                    metadata[key] = None  # Handle unexpected values
            else:
                metadata[key] = None  # Default for missing fields

        metadata["dbid"] = row["id"]
        return metadata  # type: ignore[return-value]

    async def read_last_meta_async(self) -> "TrackMetadata | None":
        """update metadb"""

        if not self.databasefile.exists():
            logging.error("MetadataDB does not exist yet?")
            return None

        row: sqlite3.Row | None = None

        async def _do_read() -> None:
            nonlocal row
            async with aiosqlite.connect(self.databasefile, timeout=10) as connection:
                connection.row_factory = sqlite3.Row
                cursor = await connection.cursor()
                await cursor.execute("""SELECT * FROM currentmeta ORDER BY id DESC LIMIT 1""")
                row = await cursor.fetchone()
                await cursor.close()
                await connection.commit()

        try:
            await nowplaying.utils.sqlite.retry_sqlite_operation_async(_do_read)
        except sqlite3.OperationalError as err:
            logging.exception("SQLite3 error: %s", err)
            return None

        if not row:
            return None

        metadata = self._postprocess_read_last_meta(row)
        metadata["previoustrack"] = await self.make_previoustracklist_async()  # type: ignore[misc]
        return metadata

    def read_last_meta(self) -> "TrackMetadata | None":
        """update metadb"""

        if not self.databasefile.exists():
            logging.error("MetadataDB does not exist yet?")
            return None

        with nowplaying.utils.sqlite.sqlite_connection(
            self.databasefile, timeout=10, row_factory=sqlite3.Row
        ) as connection:
            cursor = connection.cursor()
            try:
                cursor.execute("""SELECT * FROM currentmeta ORDER BY id DESC LIMIT 1""")
            except sqlite3.OperationalError as err:
                logging.exception("SQLite3 error: %s", err)
                return None

            row = cursor.fetchone()
            cursor.close()
            if not row:
                return None

        metadata = self._postprocess_read_last_meta(row)
        metadata["previoustrack"] = self.make_previoustracklist()  # type: ignore[misc]
        return metadata

    def setupsql(self):
        """setup the default database"""

        if not self.databasefile:
            logging.error("No dbfile")
            sys.exit(1)

        self.databasefile.parent.mkdir(parents=True, exist_ok=True)
        if self.databasefile.exists():
            logging.info("Clearing cache file %s", self.databasefile)
            nowplaying.utils.sqlite.retry_file_operation(self.databasefile.unlink)

        with nowplaying.utils.sqlite.sqlite_connection(
            self.databasefile, timeout=10
        ) as connection:
            cursor = connection.cursor()

            sql = "CREATE TABLE currentmeta (id INTEGER PRIMARY KEY AUTOINCREMENT, "
            sql += " TEXT, ".join(METADATALIST) + " TEXT, "
            sql += " BLOB, ".join(METADATABLOBLIST) + " BLOB)"

            cursor.execute(sql)
            cursor.close()
        logging.debug("Cache db file created")


def create_setlist(
    config: "nowplaying.config.ConfigFile | None" = None, databasefile: str | None = None
) -> None:
    """create the setlist"""

    if not config:
        logging.debug("config=%s / databasefile=%s", config is None, databasefile)
        return

    datestr = time.strftime("%Y%m%d-%H%M%S")
    setlistpath = pathlib.Path(config.getsetlistdir())
    logging.debug("setlistpath = %s", setlistpath)
    metadb = MetadataDB(databasefile=databasefile, initialize=False)
    metadata = metadb.read_last_meta()
    if not metadata:
        logging.info("No tracks were played; not saving setlist")
        return

    previoustrack = metadata["previoustrack"]  # type: ignore[misc]
    if not previoustrack:
        logging.info("No previoustracks were played; not saving setlist")
        return

    for track in previoustrack:
        if not track.get("artist"):
            track["artist"] = ""

    for track in previoustrack:
        if not track.get("title"):
            track["title"] = ""

    previoustrack.reverse()

    setlistfn = setlistpath.joinpath(f"{datestr}.md")
    max_artist_size = max(len(trk.get("artist", "")) for trk in previoustrack)
    max_title_size = max(len(trk.get("title", "")) for trk in previoustrack)

    max_artist_size = max(max_artist_size, len("ARTIST"))
    max_title_size = max(max_title_size, len("TITLE"))

    setlistpath.mkdir(parents=True, exist_ok=True)
    logging.info("Creating %s", setlistfn)
    with open(setlistfn, "w", encoding="utf-8") as fileh:
        fileh.writelines(f"| {'ARTIST':{max_artist_size}} | {'TITLE':{max_title_size}} |\n")
        fileh.writelines(f"|:{'-':-<{max_artist_size}} |:{'-':-<{max_title_size}} |\n")

        for track in previoustrack:
            fileh.writelines(
                f"| {track['artist']:{max_artist_size}} | {track['title']:{max_title_size}} |\n"
            )
