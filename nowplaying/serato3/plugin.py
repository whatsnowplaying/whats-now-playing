#!/usr/bin/env python3
"""
Serato 3 Legacy Plugin

This module contains the legacy plugin class for Serato DJ ≤3.
It handles the plugin lifecycle, UI integration, and track polling for both local
Serato libraries and Serato Live playlists using the file-based architecture.
"""

import asyncio
import logging
import os
import pathlib
import random
import struct
from typing import TYPE_CHECKING

from PySide6.QtCore import QStandardPaths  # pylint: disable=no-name-in-module
from PySide6.QtWidgets import (  # pylint: disable=no-name-in-module
    QButtonGroup,
    QLabel,
    QLineEdit,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

import nowplaying.serato.plugin
import nowplaying.uihelp
import nowplaying.wizard
from nowplaying.exceptions import PluginVerifyError
from nowplaying.inputs import Detected, InputPlugin

from .crate import SeratoCrateReader
from .database import SeratoDatabaseV2Reader
from .handler import SeratoHandler
from .smart_crate import SeratoSmartCrateReader

if TYPE_CHECKING:
    from PySide6.QtCore import QSettings

    import nowplaying.config


class _SeratoLegacyWizardPage(nowplaying.wizard.WizardPage):  # pylint: disable=too-few-public-methods,too-many-instance-attributes
    """First-run wizard page for Serato Legacy (≤3) local/remote mode configuration."""

    def __init__(
        self, config: "nowplaying.config.ConfigFile", parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.config = config
        self.setTitle("Serato DJ Setup")
        self.setSubTitle(
            "Choose whether What's Now Playing reads from Serato on this "
            "computer or from a remote Serato Live Playlists URL."
        )

        self._local_radio = QRadioButton("Local — read from this computer's Serato library")
        self._remote_radio = QRadioButton("Remote — use Serato Live Playlists URL")

        self._button_group = QButtonGroup(self)
        self._button_group.addButton(self._local_radio)
        self._button_group.addButton(self._remote_radio)

        music_dir = pathlib.Path(
            QStandardPaths.standardLocations(QStandardPaths.StandardLocation.MusicLocation)[0]
        )
        self._dir_label = QLabel("Serato library directory:")
        self._dir_edit = nowplaying.wizard.WizardPage.PathEdit(
            "Select Serato Library Folder",
            placeholder="_Serato_ directory…",
            startdir=music_dir,
        )

        self._url_label = QLabel("Live Playlists URL:")
        self._url_edit = QLineEdit()
        self._url_edit.setPlaceholderText("https://serato.com/playlists/…")

        self._local_radio.toggled.connect(self._on_mode_changed)

        local_mode = config.cparser.value("serato/local", type=bool, defaultValue=True)
        if local_mode:
            self._local_radio.setChecked(True)
        else:
            self._remote_radio.setChecked(True)
        self._dir_edit.setText(str(config.cparser.value("serato/libpath", defaultValue="")))
        self._url_edit.setText(str(config.cparser.value("serato/url", defaultValue="")))

        layout = QVBoxLayout()
        layout.addWidget(self._local_radio)
        layout.addWidget(self._remote_radio)
        layout.addSpacing(8)
        layout.addWidget(self._dir_label)
        layout.addWidget(self._dir_edit)
        layout.addWidget(self._url_label)
        layout.addWidget(self._url_edit)
        layout.addStretch()
        self.setLayout(layout)
        self._on_mode_changed()

    def _on_mode_changed(self) -> None:
        local = self._local_radio.isChecked()
        self._dir_label.setVisible(local)
        self._dir_edit.setVisible(local)
        self._url_label.setVisible(not local)
        self._url_edit.setVisible(not local)

    def collected(self) -> dict[str, object]:
        """Whether to read locally, plus the library path and Live Playlist URL."""
        return {
            "serato/local": self._local_radio.isChecked(),
            "serato/libpath": self._dir_edit.text().strip(),
            "serato/url": self._url_edit.text().strip(),
        }


class Plugin(InputPlugin):  # pylint: disable=too-many-instance-attributes,too-many-public-methods
    """handler for NowPlaying"""

    def __init__(
        self,
        config: "nowplaying.config.ConfigFile | None" = None,
        qsettings: "QWidget | None" = None,
    ):
        super().__init__(config=config, qsettings=qsettings)
        self.displayname = "Serato (Legacy)"
        self.wizardpage = _SeratoLegacyWizardPage
        self.url: str | None = None
        self.libpath = None
        self.local = True
        self.serato = None
        self.mixmode = "newest"
        self.testmode = False
        # Network failure tracking for circuit breaker pattern
        self.network_failure_count = 0
        self.last_network_failure_time = 0
        self.backoff_until: int = 0
        # Track last extracted track to reduce success log spam
        self.last_extracted_track = None
        self.last_extraction_method = None
        # Cache crate file counts to avoid re-parsing
        self._crate_count_cache: dict[str, int] = {}

    def clear_crate_cache(self) -> None:
        """Clear the crate count cache (useful if crates are modified)"""
        self._crate_count_cache.clear()
        logging.debug("Cleared crate count cache")

    @classmethod
    def get_path_keys(cls) -> frozenset[str]:
        return frozenset({"serato/libpath"})

    def _find_serato3_dir(self) -> pathlib.Path | None:
        """Return the _Serato_ directory if it exists and serato4 would not claim it."""
        seratodir = pathlib.Path(
            QStandardPaths.standardLocations(QStandardPaths.MusicLocation)[0]
        ).joinpath("_Serato_")
        if not seratodir.exists():
            return None
        try:
            serato_plugin = nowplaying.serato.plugin.Plugin(config=self.config)
            if serato_plugin.detect():
                return None
        except Exception:  # pylint: disable=broad-exception-caught
            logging.exception("serato3: serato4 detect() raised; treating as absent")
        return seratodir

    def detect(self) -> Detected:
        """Report the legacy Serato 3 library, when serato4 would not claim it."""
        seratodir = self._find_serato3_dir()
        if seratodir is None:
            return Detected()
        return Detected(True, {"serato/libpath": str(seratodir)})

    async def gethandler(self):
        """setup the SeratoHandler for this session"""

        stilllocal = self.config.cparser.value("serato/local", type=bool)
        usepoll = self.config.cparser.value("quirks/pollingobserver", type=bool)

        # now configured as remote!
        if not stilllocal:
            stillurl: str = self.config.cparser.value("serato/url")
            stillinterval: float = self.config.cparser.value(
                "serato/interval", type=float, defaultValue=10.0
            )

            # if previously remote and same URL, keep the handler and its hold-off
            if not self.local and self.url == stillurl:
                # a blank URL builds no remote handler
                if self.url:
                    self.serato.remote_handler.set_poll_interval(stillinterval)
                return

            logging.debug("new url = %s", stillurl)
            self.local = stilllocal
            self.url = stillurl
            if self.serato:
                await asyncio.to_thread(self.serato.stop)
            polling_interval = self.config.cparser.value(
                "quirks/pollinginterval", type=float, defaultValue=1.0
            )
            self.serato = SeratoHandler(
                pollingobserver=usepoll,
                seratourl=self.url,
                testmode=self.testmode,
                polling_interval=polling_interval,
                remote_interval=stillinterval,
            )
            return

        # configured as local!

        wasremote = not self.local
        self.local = stilllocal
        stilllibpath = self.config.cparser.value("serato/libpath")
        stillmixmode = self.config.cparser.value("serato/mixmode")

        # same path and same mixmode, do nothing, unless the remote handler is still in place
        if not wasremote and self.libpath == stilllibpath and self.mixmode == stillmixmode:
            return

        self.libpath = stilllibpath
        self.mixmode = stillmixmode

        self.serato = None

        # paths for session history
        hist_dir = os.path.abspath(os.path.join(self.libpath, "History"))
        sess_dir = os.path.abspath(os.path.join(hist_dir, "Sessions"))
        if os.path.isdir(sess_dir):
            logging.debug("new session path = %s", sess_dir)
            polling_interval = self.config.cparser.value(
                "quirks/pollinginterval", type=float, defaultValue=1.0
            )
            self.serato = SeratoHandler(
                seratodir=self.libpath,
                mixmode=self.mixmode,
                pollingobserver=usepoll,
                testmode=self.testmode,
                polling_interval=polling_interval,
            )
            # if self.serato:
            #    self.serato.process_sessions()
        else:
            logging.error("%s does not exist!", sess_dir)
            return
        await self.serato.start()

    async def start(self, testmode=False):
        """get a handler"""
        self.testmode = testmode
        await self.gethandler()

    async def getplayingtrack(self):
        """wrapper to call getplayingtrack"""
        await self.gethandler()

        # remote fetches are paced by SeratoRemoteHandler
        if self.local:
            await asyncio.sleep(1)

        if self.serato:
            deckskip = self.config.cparser.value("serato/deckskip")
            if deckskip and not isinstance(deckskip, list):
                deckskip = list(deckskip)
            return await self.serato.getplayingtrack(deckskiplist=deckskip)
        return {}

    async def getrandomtrack(  # pylint: disable=too-many-return-statements
        self, playlist: str
    ) -> str | None:
        """Get the files associated with a playlist, crate, whatever"""

        libpath = self.config.cparser.value("serato/libpath")
        logging.debug("libpath: %s", libpath)
        if not libpath:
            return None

        crate_path = pathlib.Path(libpath).joinpath("Subcrates")
        smartcrate_path = pathlib.Path(libpath).joinpath("SmartCrates")

        logging.debug("Determined: %s %s", crate_path, smartcrate_path)

        # Check for regular crate first
        if crate_path.joinpath(f"{playlist}.crate").exists():
            playlistfile = crate_path.joinpath(f"{playlist}.crate")
            logging.debug("Using regular crate: %s", playlistfile)

            try:
                crate = SeratoCrateReader(playlistfile)
                await crate.loadcrate()

                # Check plugin-level cache first
                cache_key = str(playlistfile)
                if cache_key in self._crate_count_cache:
                    file_count = self._crate_count_cache[cache_key]
                else:
                    # Two-pass approach: count first, then cache
                    file_count = crate.count_files()
                    self._crate_count_cache[cache_key] = file_count

                if file_count == 0:
                    return None

                random_index = random.randrange(file_count)
                return crate.get_file_at_index(random_index)

            except (OSError, struct.error, UnicodeDecodeError) as err:
                logging.error("Failed to load crate %s: %s", playlist, err)
                return None

        # Check for smart crate
        elif smartcrate_path.joinpath(f"{playlist}.scrate").exists():
            playlistfile = smartcrate_path.joinpath(f"{playlist}.scrate")
            logging.debug("Using smart crate: %s", playlistfile)

            smart_crate = SeratoSmartCrateReader(playlistfile, libpath)
            await smart_crate.loadsmartcrate()
            if filelist := await smart_crate.getfilenames():
                return filelist[random.randrange(len(filelist))] if filelist else None
        else:
            logging.error("Unknown crate: %s", playlist)
            return None

        return None

    def defaults(self, qsettings: "QSettings"):
        # Same finder detect() uses; see the note in virtualdj.defaults(). It
        # also declines when Serato 4 would claim the library, so an upgraded
        # machine no longer starts out pointed at its leftover _Serato_ dir.
        seratodir = self._find_serato3_dir()
        qsettings.setValue("serato/libpath", str(seratodir) if seratodir else "")
        qsettings.setValue("serato/interval", 10.0)
        qsettings.setValue("serato/local", True)
        qsettings.setValue("serato/mixmode", "newest")
        qsettings.setValue("serato/url", "")
        qsettings.setValue("serato/deckskip", "")
        qsettings.setValue("serato/artist_query_scope", "entire_library")
        qsettings.setValue("serato/selected_playlists", "")

    def validmixmodes(self):
        """let the UI know which modes are valid"""
        if self.config.cparser.value("serato/local", type=bool):
            return ["newest", "oldest"]

        return ["newest"]

    def setmixmode(self, mixmode: str):
        """set the mixmode"""
        if mixmode not in ["newest", "oldest"]:
            mixmode = self.config.cparser.value("serato/mixmode")

        if not self.config.cparser.value("serato/local", type=bool):
            mixmode = "newest"

        self.config.cparser.setValue("serato/mixmode", mixmode)
        return mixmode

    def getmixmode(self):
        """get the mixmode"""

        if self.config.cparser.value("serato/local", type=bool):
            return self.config.cparser.value("serato/mixmode")

        self.config.cparser.setValue("serato/mixmode", "newest")
        return "newest"

    async def stop(self):
        """stop the handler"""
        if self.serato:
            await asyncio.to_thread(self.serato.stop)
        # Clear crate cache on stop
        self._crate_count_cache.clear()

    def _get_all_database_paths(self) -> list[str]:
        """Get all configured Serato database paths (primary + additional)"""
        paths = []

        if primary_path := self.config.cparser.value("serato/libpath"):
            paths.append(primary_path)

        if additional_paths := self.config.cparser.value(
            "serato/additional_libpaths", defaultValue=""
        ):
            # Split by newlines or semicolons, strip whitespace, filter empty
            extra_paths = [
                path.strip()
                for path in additional_paths.replace(";", "\n").split("\n")
                if path.strip()
            ]
            paths.extend(extra_paths)

        return paths

    async def has_tracks_by_artist(self, artist_name: str) -> bool:
        """Check if DJ has any tracks by the specified artist"""
        try:
            scope = self.config.cparser.value(
                "serato/artist_query_scope", defaultValue="entire_library"
            )
            libpaths = self._get_all_database_paths()

            if not libpaths:
                logging.warning("No Serato library paths configured")
                return False

            if scope == "selected_playlists":
                # Check selected playlists across all database paths
                return await self._has_tracks_in_selected_playlists(artist_name)

            # Check entire library across all database paths
            for libpath in libpaths:
                if await self._has_tracks_in_entire_library(artist_name, libpath):
                    logging.debug("Found artist '%s' in database: %s", artist_name, libpath)
                    return True
            return False

        except Exception as err:  # pylint: disable=broad-exception-caught
            logging.exception(
                "Failed to query Serato database for artist %s: %s", artist_name, err
            )
            return False

    @staticmethod
    async def _find_artist_in_filelist(
        filelist: list[str], artist_name: str, libpath: str
    ) -> bool:
        """Check if artist exists in any of the provided files by looking up metadata in database"""
        artist_name_lower = artist_name.lower()

        try:  # pylint: disable=too-many-nested-blocks
            db_reader = SeratoDatabaseV2Reader(libpath)
            await db_reader.loaddatabase()
            logging.debug("Database %s loaded with %d tracks", libpath, len(db_reader.tracks))

            for crate_filename in filelist:
                logging.debug("Checking crate file: %s", crate_filename)

                # Normalize paths - crate has leading slash, database doesn't
                # Convert /washu/path -> washu/path for cross-platform compatibility
                normalized_crate_path = crate_filename.lstrip("/")

                # Find track in database by filepath (not just filename)
                track_found = False
                for track in db_reader.tracks:
                    db_filepath = track.get("filepath", "")
                    if db_filepath == normalized_crate_path:
                        track_found = True
                        track_artist = track.get("artist", "")
                        logging.debug(
                            "Found track in DB: %s, artist: '%s', searching for: '%s'",
                            normalized_crate_path,
                            track_artist,
                            artist_name,
                        )
                        if artist_name_lower in track_artist.lower():
                            logging.debug(
                                "Found artist '%s' in file: %s", artist_name, crate_filename
                            )
                            return True
                        break

                if not track_found:
                    logging.debug(
                        "Track not found in database: %s (normalized: %s)",
                        crate_filename,
                        normalized_crate_path,
                    )

            return False

        except Exception as err:  # pylint: disable=broad-exception-caught
            logging.error("Failed to check database %s: %s", libpath, err)
            return False
        finally:
            # Clean up memory
            if "db_reader" in locals():
                del db_reader

    async def _check_regular_crate_in_path(
        self, playlist_name: str, artist_name: str, libpath: str
    ) -> bool:
        """Check if artist exists in a regular crate at the given library path"""
        crate_path = pathlib.Path(libpath).joinpath("Subcrates", f"{playlist_name}.crate")

        if not crate_path.exists():
            return False

        try:
            logging.debug("Loading regular crate: %s", crate_path)
            crate = SeratoCrateReader(crate_path)
            await crate.loadcrate()

            if filelist := crate.getfilenames():
                logging.debug("Regular crate '%s' contains %d files", playlist_name, len(filelist))
                return await self._find_artist_in_filelist(filelist, artist_name, libpath)
            logging.debug("Regular crate '%s' contains no files", playlist_name)
            return False

        except (OSError, struct.error, UnicodeDecodeError) as err:
            logging.error("Failed to load crate %s: %s", playlist_name, err)
            return False

    async def _check_smart_crate_in_path(
        self, playlist_name: str, artist_name: str, libpath: str
    ) -> bool:
        """Check if artist exists in a smart crate at the given library path"""
        smartcrate_path = pathlib.Path(libpath).joinpath("SmartCrates", f"{playlist_name}.scrate")

        if not smartcrate_path.exists():
            logging.warning("Smart crate file not found: %s", smartcrate_path)
            return False

        try:
            logging.debug("Loading smart crate: %s", smartcrate_path)
            smart_crate = SeratoSmartCrateReader(smartcrate_path, libpath)
            await smart_crate.loadsmartcrate()

            # For smart crates, check across all configured library paths
            all_libpaths = self._get_all_database_paths()
            logging.debug(
                "Checking smart crate against %d library paths: %s",
                len(all_libpaths),
                all_libpaths,
            )

            if filelist := await smart_crate.getfilenames_from_multiple_paths(all_libpaths):
                logging.debug(
                    "Smart crate '%s' returned %d files across all libraries",
                    playlist_name,
                    len(filelist),
                )

                # Check each library path for artist matches
                for check_libpath in all_libpaths:
                    if await self._find_artist_in_filelist(filelist, artist_name, check_libpath):
                        return True
                return False
            logging.debug("Smart crate '%s' returned no files across all libraries", playlist_name)
            return False

        except (OSError, struct.error, UnicodeDecodeError) as err:
            logging.error("Failed to load smart crate %s: %s", playlist_name, err)
            return False

    async def _has_tracks_in_selected_playlists(  # pylint: disable=too-many-locals,too-many-branches
        self, artist_name: str
    ) -> bool:
        """Check for artist tracks in specific playlists/crates"""
        selected_playlists = self.config.cparser.value(
            "serato/selected_playlists", defaultValue=""
        )
        if not selected_playlists.strip():
            return False

        playlist_names = [name.strip() for name in selected_playlists.split(",") if name.strip()]
        if not playlist_names:
            return False

        # Check each specified playlist/crate across all library paths
        for playlist_name in playlist_names:
            # Check all library paths for this playlist
            for check_libpath in self._get_all_database_paths():
                # Check regular crate first
                if await self._check_regular_crate_in_path(
                    playlist_name, artist_name, check_libpath
                ):
                    return True

                # Check smart crate if regular crate not found
                if await self._check_smart_crate_in_path(
                    playlist_name, artist_name, check_libpath
                ):
                    return True

        return False

    @staticmethod
    async def _has_tracks_in_entire_library(artist_name: str, libpath: str) -> bool:
        """Check for artist tracks in entire library"""
        logging.debug(
            "Serato artist query: searching for '%s' in libpath: %s", artist_name, libpath
        )
        db_reader = SeratoDatabaseV2Reader(libpath)
        await db_reader.loaddatabase()

        logging.debug("Serato database loaded: %d tracks found", len(db_reader.tracks))
        if len(db_reader.tracks) > 0:
            # Log first few artists for debugging
            sample_artists = [track.get("artist", "") for track in db_reader.tracks[:5]]
            logging.debug("Sample artists in database: %s", sample_artists)

        artist_name_lower = artist_name.lower()

        # Check for exact matches and log some details
        matches = [
            track
            for track in db_reader.tracks
            if track.get("artist", "").lower() == artist_name_lower
        ]
        logging.debug("Found %d exact matches for artist '%s'", len(matches), artist_name)

        return len(matches) > 0

    def on_serato_lib_button(self):
        """lib button clicked action"""
        connection_widgets = self.uihelp.find_tab_by_identifier(self.qwidget, "local_button")
        self.uihelp.dir_picker_lineedit(
            connection_widgets.local_dir_lineedit,
            startdir=pathlib.Path.home(),
        )

    def on_add_additional_lib_button(self):
        """add additional library button clicked action"""
        library_widgets = self.uihelp.find_tab_by_identifier(
            self.qwidget, "serato_artist_scope_combo"
        )
        if libdir := nowplaying.uihelp.UIHelp.open_dir_dialog(
            self.qwidget, "Select additional Serato library directory", str(pathlib.Path.home())
        ):
            current_text = library_widgets.additional_libs_textedit.toPlainText().strip()
            new_text = current_text + "\n" + libdir if current_text else libdir
            library_widgets.additional_libs_textedit.setPlainText(new_text)

    def connect_settingsui(self, qwidget: "QWidget", uihelp: "nowplaying.uihelp.UIHelp"):
        """connect serato local dir button"""
        self.qwidget = qwidget
        self.uihelp = uihelp

        # Connect buttons from specific tabs
        connection_widgets = self.uihelp.find_tab_by_identifier(qwidget, "local_button")
        connection_widgets.local_dir_button.clicked.connect(self.on_serato_lib_button)

        library_widgets = self.uihelp.find_tab_by_identifier(qwidget, "serato_artist_scope_combo")
        library_widgets.add_additional_lib_button.clicked.connect(
            self.on_add_additional_lib_button
        )

    def load_settingsui(self, qwidget: "QWidget"):
        """draw the plugin's settings page"""
        # Load connection tab settings (including deck skip checkboxes)
        self._load_connection_settings(qwidget)

        # Load library tab settings (including query settings)
        self._load_library_settings(qwidget)

    def _load_connection_settings(self, qwidget: "QWidget"):
        """Load connection tab settings including deck skip checkboxes"""
        connection_widgets = self.uihelp.find_tab_by_identifier(qwidget, "local_button")

        # Set radio buttons based on local/remote mode
        if self.config.cparser.value("serato/local", type=bool):
            connection_widgets.local_button.setChecked(True)
            connection_widgets.remote_button.setChecked(False)
        else:
            connection_widgets.local_button.setChecked(False)
            connection_widgets.remote_button.setChecked(True)

        # Set connection values
        connection_widgets.local_dir_lineedit.setText(self.config.cparser.value("serato/libpath"))
        connection_widgets.remote_url_lineedit.setText(self.config.cparser.value("serato/url"))
        connection_widgets.remote_poll_lineedit.setText(
            str(self.config.cparser.value("serato/interval"))
        )

        # Handle deck skip checkboxes
        deckskip = self.config.cparser.value("serato/deckskip")

        # Reset all checkboxes
        connection_widgets.deck1_checkbox.setChecked(False)
        connection_widgets.deck2_checkbox.setChecked(False)
        connection_widgets.deck3_checkbox.setChecked(False)
        connection_widgets.deck4_checkbox.setChecked(False)

        if deckskip:
            if not isinstance(deckskip, list):
                deckskip = list(deckskip)

            if "1" in deckskip:
                connection_widgets.deck1_checkbox.setChecked(True)
            if "2" in deckskip:
                connection_widgets.deck2_checkbox.setChecked(True)
            if "3" in deckskip:
                connection_widgets.deck3_checkbox.setChecked(True)
            if "4" in deckskip:
                connection_widgets.deck4_checkbox.setChecked(True)

    def _load_library_settings(self, qwidget: "QWidget"):
        """Load library tab settings including query settings"""
        library_widgets = self.uihelp.find_tab_by_identifier(qwidget, "serato_artist_scope_combo")

        # Load additional library paths
        additional_paths = self.config.cparser.value("serato/additional_libpaths", defaultValue="")
        library_widgets.additional_libs_textedit.setPlainText(additional_paths)

        # Load query settings
        # Set artist query scope
        scope = self.config.cparser.value(
            "serato/artist_query_scope", defaultValue="entire_library"
        )
        if scope == "selected_playlists":
            library_widgets.serato_artist_scope_combo.setCurrentText("Selected Playlists")
        else:
            library_widgets.serato_artist_scope_combo.setCurrentText("Entire Library")

        # Load selected playlists
        library_widgets.serato_playlists_lineedit.setText(
            self.config.cparser.value("serato/selected_playlists", defaultValue="")
        )

    def verify_settingsui(self, qwidget: "QWidget"):
        """Verify settings are valid"""
        connection_widgets = self.uihelp.find_tab_by_identifier(qwidget, "local_button")
        library_widgets = self.uihelp.find_tab_by_identifier(qwidget, "serato_artist_scope_combo")

        # Validate remote URL if remote mode is selected
        if connection_widgets.remote_button.isChecked() and (
            "https://serato.com/playlists" not in connection_widgets.remote_url_lineedit.text()
            and "https://www.serato.com/playlists"
            not in connection_widgets.remote_url_lineedit.text()
            or len(connection_widgets.remote_url_lineedit.text()) < 30
        ):
            raise PluginVerifyError("Serato Live Playlist URL is invalid")

        # Validate local directory if local mode is selected
        if (
            connection_widgets.local_button.isChecked()
            and "_Serato_" not in connection_widgets.local_dir_lineedit.text()
        ):
            raise PluginVerifyError(
                r'Serato Library Path is required.  Should point to "\_Serato\_" folder'
            )

        if additional_paths := library_widgets.additional_libs_textedit.toPlainText().strip():
            for path in additional_paths.split("\n"):
                path = path.strip()
                if path and "_Serato_" not in path:
                    raise PluginVerifyError(
                        f'Additional library path "{path}" should point to a "_Serato_" folder'
                    )

    def save_settingsui(self, qwidget: "QWidget"):
        """Save settings from all tabs"""
        # Save connection tab settings (including deck skip checkboxes)
        self._save_connection_settings(qwidget)

        # Save library tab settings (including query settings)
        self._save_library_settings(qwidget)

    def _save_connection_settings(self, qwidget: "QWidget"):
        """Save connection tab settings including deck skip checkboxes"""
        connection_widgets = self.uihelp.find_tab_by_identifier(qwidget, "local_button")

        self.config.cparser.setValue(
            "serato/libpath", connection_widgets.local_dir_lineedit.text()
        )
        self.config.cparser.setValue("serato/local", connection_widgets.local_button.isChecked())
        self.config.cparser.setValue("serato/url", connection_widgets.remote_url_lineedit.text())
        self.config.cparser.setValue(
            "serato/interval", connection_widgets.remote_poll_lineedit.text()
        )

        # Save deck skip settings
        deckskip = []
        if connection_widgets.deck1_checkbox.isChecked():
            deckskip.append("1")
        if connection_widgets.deck2_checkbox.isChecked():
            deckskip.append("2")
        if connection_widgets.deck3_checkbox.isChecked():
            deckskip.append("3")
        if connection_widgets.deck4_checkbox.isChecked():
            deckskip.append("4")

        self.config.cparser.setValue("serato/deckskip", deckskip)

    def _save_library_settings(self, qwidget: "QWidget"):
        """Save library tab settings including query settings"""
        library_widgets = self.uihelp.find_tab_by_identifier(qwidget, "serato_artist_scope_combo")

        # Save additional library paths
        additional_paths = library_widgets.additional_libs_textedit.toPlainText().strip()
        self.config.cparser.setValue("serato/additional_libpaths", additional_paths)

        # Save query settings
        # Save artist query scope
        scope = (
            "selected_playlists"
            if library_widgets.serato_artist_scope_combo.currentText() == "Selected Playlists"
            else "entire_library"
        )
        self.config.cparser.setValue("serato/artist_query_scope", scope)

        # Save selected playlists
        self.config.cparser.setValue(
            "serato/selected_playlists", library_widgets.serato_playlists_lineedit.text()
        )

    def desc_settingsui(self, qwidget: "QWidget"):
        """description"""
        qwidget.setText(
            "This plugin provides support for Serato DJ ≤ 3  in both a local and remote capacity."
        )
