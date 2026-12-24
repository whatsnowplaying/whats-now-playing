#!/usr/bin/env python3
"""Configuration upgrade logic"""

import contextlib
import logging
import pathlib
import shutil
import sys
import time

from PySide6.QtCore import (  # pylint: disable=no-name-in-module
    QCoreApplication,
    QSettings,
    QStandardPaths,
)
from PySide6.QtWidgets import QMessageBox  # pylint: disable=no-name-in-module

import nowplaying.artistextras.theaudiodb
import nowplaying.trackrequests
import nowplaying.utils.config_json
import nowplaying.utils.qt
import nowplaying.version  # pylint: disable=import-error, no-name-in-module

from . import Version


def get_user_settings() -> QSettings:
    """Return the user-scope QSettings store for the current app identity.

    Single home for the backend/format selection so every upgrade-time
    settings consumer (UpgradeConfig, TemplateDirMigration, the update
    check) agrees with what ConfigFile uses at runtime.
    """
    fmt = QSettings.IniFormat if sys.platform == "win32" else QSettings.NativeFormat
    return QSettings(
        fmt,
        QSettings.UserScope,
        QCoreApplication.organizationName(),
        QCoreApplication.applicationName(),
    )


class UpgradeConfig:
    """methods to upgrade from old configs to new configs"""

    def __init__(self, testdir: str | pathlib.Path | None = None):
        if sys.platform == "win32":
            self.qsettingsformat = QSettings.IniFormat
        else:
            self.qsettingsformat = QSettings.NativeFormat

        self.testdir = testdir
        self.upgrade()

    def _getoldconfig(self) -> QSettings:
        """Get QSettings for old app name for migration purposes"""
        return QSettings(
            self.qsettingsformat,
            QSettings.UserScope,
            "whatsnowplaying",  # Same organization name
            "NowPlaying",  # Old app name
        )

    def _migrate_documents_directory(self, config: QSettings) -> None:
        """Migrate Documents/NowPlaying to Documents/WhatsNowPlaying"""
        docspath = QStandardPaths.standardLocations(QStandardPaths.DocumentsLocation)[0]
        old_dir = pathlib.Path(docspath) / "NowPlaying"
        new_dir = pathlib.Path(docspath) / "WhatsNowPlaying"
        old_templates = old_dir / "templates"
        new_templates = new_dir / "templates"

        # Only migrate if old templates exists and new templates doesn't
        # (new_dir/logs may already exist from logging setup)
        if old_templates.exists() and not new_templates.exists():
            logging.info("Migrating Documents directory: %s -> %s", old_dir, new_dir)

            # Show user notification about migration
            msgbox = QMessageBox()
            msgbox.setIcon(QMessageBox.Information)
            msgbox.setWindowTitle("Directory Migration")
            msgbox.setText(
                "What's Now Playing is migrating your templates and settings.\n\n"
                f"Copying: {old_dir}\n"
                f"To: {new_dir}\n\n"
                "Your old directory will remain as a backup."
            )
            msgbox.setStandardButtons(QMessageBox.Ok)
            nowplaying.utils.qt.focus_window(msgbox)
            msgbox.exec()

            try:
                # Copy directory, excluding logs and .new files
                def ignore_files(directory, files):  # pylint: disable=unused-argument
                    """Ignore logs and .new files during copy"""
                    ignored = []
                    for filename in files:
                        if filename.endswith(".log") or filename.endswith(".new"):
                            ignored.append(filename)
                            logging.debug("Skipping file during migration: %s", filename)
                    return ignored

                shutil.copytree(old_dir, new_dir, ignore=ignore_files, dirs_exist_ok=True)
                logging.info("Successfully migrated Documents directory")

                # Rewrite config paths from old to new directory
                self._rewrite_documents_paths(config, str(old_dir), str(new_dir))
            except Exception as error:  # pylint: disable=broad-except
                logging.error("Failed to migrate Documents directory: %s", error)
                # Don't fail the upgrade, just log the error
        elif new_templates.exists():
            logging.debug("WhatsNowPlaying templates already exist, skipping migration")

    @staticmethod
    def _rewrite_documents_paths(config: QSettings, old_path: str, new_path: str) -> None:
        """Rewrite config values that contain old Documents path"""
        # Config keys that may contain template/file paths
        path_keys = [
            "acoustidmb/fpcalcexe",
            "discord/template",
            "kick/announce",
            "obsws/template",
            "realtimesetlist/template",
            "textoutput/file",
            "textoutput/txttemplate",
            "twitchbot/announce",
            "weboutput/artistbannertemplate",
            "weboutput/artistfanarttemplate",
            "weboutput/artistlogotemplate",
            "weboutput/artistthumbnailtemplate",
            "weboutput/gifwordstemplate",
            "weboutput/htmltemplate",
            "weboutput/requestertemplate",
        ]

        rewritten_count = 0
        for key in path_keys:
            value = config.value(key)
            if value and isinstance(value, str) and old_path in value:
                new_value = value.replace(old_path, new_path)
                config.setValue(key, new_value)
                rewritten_count += 1
                logging.debug("Rewrote path for %s: %s -> %s", key, value, new_value)

        if rewritten_count > 0:
            config.sync()
            logging.info("Rewrote %d config paths to new Documents directory", rewritten_count)

    def backup_config(self) -> None:
        """back up the old config"""
        config = get_user_settings()
        datestr = time.strftime("%Y%m%d-%H%M%S")
        if self.testdir:
            docpath = self.testdir
        else:  # pragma: no cover
            docpath = QStandardPaths.standardLocations(QStandardPaths.DocumentsLocation)[0]
        backupdir = pathlib.Path(docpath).joinpath(
            QCoreApplication.applicationName(), "configbackup"
        )

        logging.info("Making a backup of config prior to upgrade: %s", backupdir)
        try:
            pathlib.Path(backupdir).mkdir(parents=True, exist_ok=True)
            backup = backupdir.joinpath(f"{datestr}-config.json")
            nowplaying.utils.config_json.export_config(export_path=backup, settings=config)
        except Exception as error:  # pylint: disable=broad-except
            logging.error("Failed to make a backup: %s", error)
            sys.exit(0)

    def upgrade(self) -> None:  # pylint: disable=too-many-statements,too-many-locals,too-many-branches
        """variable re-mapping"""
        # First, check if we need to migrate from old app name
        oldconfig = self._getoldconfig()
        oldpath = pathlib.Path(oldconfig.fileName())

        config = get_user_settings()
        newpath = pathlib.Path(config.fileName())

        # Migrate from NowPlaying to WhatsNowPlaying if old exists and new doesn't
        if oldpath.exists() and not newpath.exists():
            logging.info(
                "Migrating config from NowPlaying to WhatsNowPlaying: %s -> %s",
                oldpath,
                newpath,
            )
            # Copy app-specific keys from old config to new config
            # Use childGroups() to avoid copying macOS system preferences
            copied_count = 0

            # Copy root-level keys (skip system preferences)
            system_prefixes = ("Apple", "NS", "Web", "AK", "PK", "Nav")
            for key in oldconfig.childKeys():
                if not key.startswith(system_prefixes):
                    config.setValue(key, oldconfig.value(key))
                    copied_count += 1

            # Copy each group's keys (skip 'com' which has system stuff)
            for group in oldconfig.childGroups():
                if group == "com":  # Skip com.apple.* system preferences
                    continue
                oldconfig.beginGroup(group)
                config.beginGroup(group)
                for key in oldconfig.allKeys():
                    config.setValue(key, oldconfig.value(key))
                    copied_count += 1
                config.endGroup()
                oldconfig.endGroup()

            config.sync()
            logging.info(
                "Config migration completed successfully: copied %d keys",
                copied_count,
            )

        # Migrate Documents directory from NowPlaying to WhatsNowPlaying
        self._migrate_documents_directory(config)

        mapping = {
            "acoustidmb/emailaddress": "musicbrainz/emailaddress",
            "acoustidmb/enabled": "musicbrainz/enabled",
            "acoustidmb/bandcamp": "musicbrainz/bandcamp",
            "acoustidmb/homepage": "musicbrainz/homepage",
            "acoustidmb/lastfm": "musicbrainz/lastfm",
            "acoustidmb/musicbrainz": "musicbrainz/musicbrainz",
            "acoustidmb/discogs": "musicbrainz/discogs",
            "twitchbot/enabled": "twitchbot/chat",
            "twitchbot/token": "twitchbot/chattoken",
        }
        sourcepath = pathlib.Path(config.fileName())

        if not sourcepath.exists():
            logging.debug("new install!")
            return

        config.setValue("twitchbot/oldscopes", "")
        config.remove("twitchbot/oldscopes")
        config.sync()

        # these got moved in 3.1.0
        npsqldb = pathlib.Path(
            QStandardPaths.standardLocations(QStandardPaths.CacheLocation)[0]
        ).joinpath("npsql.db")
        npsqldb.unlink(missing_ok=True)
        webdb = pathlib.Path(
            QStandardPaths.standardLocations(QStandardPaths.CacheLocation)[0]
        ).joinpath("web.db")
        webdb.unlink(missing_ok=True)

        oldversstr: str = config.value("settings/configversion", defaultValue="3.0.0")

        thisverstr = nowplaying.version.__VERSION__  # pylint: disable=no-member
        oldversion = Version(oldversstr)
        thisversion = Version(thisverstr)

        if oldversion == thisversion:
            logging.debug("equivalent config file versions")
            return

        # only save requests if the versions are the same
        # otherwise nuke it
        nowplaying.trackrequests.Requests(upgrade=True)

        if oldversion > thisversion:
            logging.warning("Running an older version with a newer config...")
            return

        self.backup_config()

        logging.info("Upgrading config from %s to %s", oldversstr, thisverstr)

        rawconfig = QSettings(str(sourcepath), self.qsettingsformat)

        if int(oldversstr[0]) < 4 and config.value("settings/input") == "m3u":
            self._upgrade_m3u(rawconfig)

        if oldversion < Version("4.0.5"):
            self._upgrade_to_4_0_5(config, rawconfig)

        if oldversion < Version("4.1.0"):
            self._upgrade_to_4_1_0(config)

        if oldversion < Version("4.2.1"):
            self._upgrade_to_4_2_1(config)

        if oldversion < Version("4.3.0"):
            self._upgrade_to_4_3_0(config)

        if oldversstr == "5.0.0-preview1":
            self._upgrade_from_5_0_0_preview1(config)

        if oldversion < Version("5.0.0-preview3"):
            self._upgrade_to_5_0_0_preview3(config)

        if oldversion < Version("5.0.0-preview5"):
            self._upgrade_to_5_0_0_preview5(config)
            self._cleanup_old_backup_files()

        if oldversion < Version("5.1.0-preview4"):
            self._upgrade_to_5_1_0_preview4(config)

        if oldversion < Version("5.1.0-preview5"):
            self._upgrade_to_5_1_0_preview5(config)

        if oldversion < Version("5.2.0"):
            self._upgrade_to_5_2_0(config)

        if oldversion < Version("5.2.1"):
            self._upgrade_to_5_2_1()

        if oldversion < Version("5.2.3"):
            self._upgrade_to_5_2_3(config)

        if oldversion < Version("6.0.0-preview1"):
            self._upgrade_to_6_0_0_preview1(config)

        self._oldkey_to_newkey(rawconfig, config, mapping)

        config.setValue("settings/configversion", thisverstr)
        config.sync()

    @staticmethod
    def _upgrade_to_4_0_5(config: QSettings, rawconfig: QSettings) -> None:
        """Upgrade to version 4.0.5"""
        oldusereplies = rawconfig.value("twitchbot/usereplies")
        if not oldusereplies:
            logging.info("Setting twitchbot to use replies by default")
            config.setValue("twitchbot/usereplies", True)

    @staticmethod
    def _upgrade_to_4_1_0(config: QSettings) -> None:
        """Upgrade to version 4.1.0"""
        for key in [
            "acoustidmb/discogs",
            "artistextras/enabled",
            "musicbrainz/enabled",
            "musicbrainz/fallback",
        ]:
            if not config.value(key, type=bool):
                logging.info("Upgrade to 4.1.0 defaults: enabled %s ", key)
                config.setValue(key, True)

    @staticmethod
    def _upgrade_to_4_2_1(config: QSettings) -> None:
        """Upgrade to version 4.2.1 - Ensure backward compatibility for dual-token system"""
        access_token = config.value("twitchbot/accesstoken")
        chat_token = config.value("twitchbot/chattoken")

        # If we have OAuth2 tokens but no separate chat token, ensure compatibility
        if access_token and not chat_token:
            logging.info(
                "Upgrade to 4.2.1: OAuth2 tokens will be used for both "
                "broadcaster and chat functionality"
            )
            # No changes needed - the dual-token system automatically falls back
            # This is just for logging the compatibility behavior

    @staticmethod
    def _upgrade_to_4_3_0(config: QSettings) -> None:
        """Upgrade to version 4.3.0 - Migrate old setlist setting to new real-time setlist"""
        if config.value("setlist/enabled", type=bool):
            logging.info("Upgrade to 4.3.0: Converting old setlist to real-time setlist")
            # Enable real-time setlist with default file pattern
            config.setValue("realtimesetlist/filepattern", "setlist-%Y%m%d-%H%M%S.txt")
            # Set up template path - will be created by template upgrade system
            user_template_dir = pathlib.Path(
                QStandardPaths.standardLocations(QStandardPaths.DocumentsLocation)[0],
                QCoreApplication.applicationName(),
                "templates",
            )
            template_path = user_template_dir.joinpath("setlist-table.txt")
            config.setValue("realtimesetlist/template", str(template_path))
            # Disable old setlist
            config.setValue("setlist/enabled", False)

    @staticmethod
    def _upgrade_from_5_0_0_preview1(config: QSettings) -> None:
        """Upgrade from 5.0.0-preview1 - Force VirtualDJ database rebuild for schema changes"""

        # This code _only_ happens if they were running 5.0.0-preview1
        # so very limited exposure
        logging.info("Upgrade from 5.0.0-preview1: Cleaning VirtualDJ databases for schema update")

        # Get VirtualDJ database paths
        virtualdj_cache_dir = pathlib.Path(
            QStandardPaths.standardLocations(QStandardPaths.CacheLocation)[0]
        ).joinpath("virtualdj")

        if virtualdj_cache_dir.exists():
            # Delete VirtualDJ databases to force clean rebuild with new schema
            virtualdj_songs_db = virtualdj_cache_dir.joinpath("virtualdj-songs.db")
            virtualdj_playlists_db = virtualdj_cache_dir.joinpath("virtualdj-playlists.db")

            databases_removed = []
            for db_path in [virtualdj_songs_db, virtualdj_playlists_db]:
                if db_path.exists():
                    try:
                        db_path.unlink()
                        databases_removed.append(db_path.name)
                        logging.info("Removed VirtualDJ database: %s", db_path.name)
                    except OSError as err:
                        logging.warning(
                            "Failed to remove VirtualDJ database %s: %s", db_path.name, err
                        )

            if databases_removed:
                logging.info("VirtualDJ databases removed: %s", ", ".join(databases_removed))
                # Force rebuild flags
                config.setValue("virtualdj/rebuild_db", True)
                config.setValue("virtualdj/rebuild_playlists_db", True)
            else:
                logging.debug("No VirtualDJ databases found to remove")

    @staticmethod
    def _upgrade_to_5_0_0_preview3(config: QSettings) -> None:
        """Upgrade from 5.0.0-preview3 - Force enable charts"""
        logging.info("Upgrade from 5.0.0-preview3: force enable charts plugin")
        config.setValue("charts/enabled", True)

    @staticmethod
    def _upgrade_to_5_0_0_preview5(config: QSettings) -> None:
        """Upgrade to 5.0.0-preview5 - Migrate Serato config and reset filters"""
        logging.info("Upgrade to 5.0.0-preview5: migrating serato/* config to serato4/*")

        # Keys that should be copied to serato4 for new plugin
        # (serato3 continues using the original serato/ keys)
        serato4_keys = [
            "deckskip",
            "mixmode",
            "url",
            "local",
            "interval",
        ]

        # Only migrate if user currently has serato plugin selected
        current_input = config.value("settings/input")
        if current_input == "serato":
            logging.info(
                "Current input is serato - copying config to serato4 and switching to serato3"
            )

            # Copy keys to serato4 for new plugin (serato3 continues using serato/ keys)
            for key in serato4_keys:
                old_key = f"serato/{key}"
                serato4_key = f"serato4/{key}"

                old_value = config.value(old_key)
                existing_serato4_value = config.value(serato4_key)

                if old_value is not None and existing_serato4_value is None:
                    logging.debug("Copying %s to %s: %s", old_key, serato4_key, old_value)
                    config.setValue(serato4_key, old_value)
                elif old_value is not None:
                    logging.debug("Skipping %s - %s already exists", old_key, serato4_key)

            # Switch input plugin to serato3 (legacy, continues using serato/ keys)
            config.setValue("settings/input", "serato3")
            logging.info("Switched input plugin from serato to serato3")
        else:
            logging.debug("Current input is %s - no migration needed", current_input)

        # Reset filter system to new defaults
        logging.info("Upgrade to 5.0.0-preview5: resetting filter system to new defaults")

        # Remove existing regex filters (simple_filter is new in this release)
        for key in list(config.allKeys()):
            if key.startswith("regex_filter/"):
                logging.debug("Removing old filter key: %s", key)
                config.remove(key)

        # Turn filtering on by default
        config.setValue("settings/stripextras", True)
        logging.info("Enabled title filtering by default")

        # The FilterManager will automatically set up defaults when no simple filter config exists
        # This ensures the default-on phrases are properly enabled

        config.remove("artistextras/cachedir")
        config.remove("artistextras/cachedbfile")
        config.remove("beam/enabled")
        config.remove("beam/remote_key")
        config.remove("beam/remote_port")
        config.remove("beam/remote_server")
        config.remove("control/beam")

    @staticmethod
    def _upgrade_to_5_1_0_preview4(config: QSettings) -> None:
        """Upgrade to 5.1.0-preview4 - Remove legacy config keys"""
        for key in [
            "icecast/traktor-collections",
            "remote/remotedb",
            "serato/seratodir",
            "serato3/libpath",
        ]:
            if config.value(key) is not None:
                logging.info("Upgrade to 5.1.0-preview4: removing legacy key %s", key)
                config.remove(key)

    @staticmethod
    def _upgrade_to_5_1_0_preview5(config: QSettings) -> None:
        """Upgrade to 5.1.0 - Reset guessgame grace_period; migrate discord/enabled split"""
        grace_period = config.value("guessgame/grace_period")
        if grace_period is not None and int(grace_period) == 10:
            logging.info(
                "Upgrade to 5.1.0-preview5: resetting guessgame grace_period from 10 to 5"
            )
            config.setValue("guessgame/grace_period", 5)

        if not config.value("theaudiodb/apikey"):
            logging.info(
                "Upgrade to 5.1.0-preview5: setting theaudiodb/apikey to default free tier key"
            )
            config.setValue(
                "theaudiodb/apikey",
                nowplaying.artistextras.theaudiodb.DEFAULT_THEAUDIODB_API_KEY,
            )

        old_discord_enabled = config.value("discord/enabled")
        if old_discord_enabled is not None:
            enabled = config.value("discord/enabled", type=bool)
            logging.info(
                "Upgrade to 5.1.0-preview5: migrating discord/enabled=%s"
                " to bot_enabled and richpresence_enabled",
                old_discord_enabled,
            )
            config.setValue("discord/bot_enabled", enabled)
            config.setValue("discord/richpresence_enabled", enabled)
            config.remove("discord/enabled")

    @staticmethod
    def _upgrade_to_5_2_1() -> None:
        """Upgrade to 5.2.1 — purge MusicBrainz, Wikimedia, and Discogs apicache.

        wnpmb 0.3.0 changed release scoring (better handling of singles, reissues,
        and compilations with missing secondary-types).  Entries cached by older
        wnpmb versions can still return wrong albums even after the upgrade, so
        we invalidate them once on first 5.2.1 launch.  This also clears any
        MusicBrainz recording entries poisoned by a 5.2.0 rate-limit failure
        (the recording lookup used to cache an empty dict for 7 days).

        Wikimedia and Discogs entries are purged for the same shape of bug:
        5.2.0 silently cached empty results when the upstream API returned a
        transient error (HTTP 429, network failure), poisoning the entry for
        24 hours (Wikimedia) or 7 days (Discogs).  5.2.1 no longer caches
        transient failures, but existing 5.2.0 caches may still hold them.

        The vacuum pass that follows on startup reclaims the freed disk pages.
        """
        # apicache was replaced by datacache in 6.0.0; nothing to purge.
        # The apicache database file is deleted by _upgrade_to_6_0_0_preview1.

    @staticmethod
    def _upgrade_to_5_2_3(config: QSettings) -> None:
        """Upgrade to 5.2.3 - setlist enable flag, VirtualDJ grouping column"""
        # The VirtualDJ songs cache gained a grouping column
        config.setValue("virtualdj/rebuild_db", True)

        # Before 5.2.3 the setlist ran whenever template and pattern were both set.
        if config.value("realtimesetlist/template") and config.value(
            "realtimesetlist/filepattern"
        ):
            logging.info("Upgrade to 5.2.3: enabling real-time setlist")
            config.setValue("realtimesetlist/enabled", True)

    @staticmethod
    def _upgrade_to_6_0_0_preview1(config: QSettings) -> None:
        """Upgrade to 6.0.0-preview1 — reset artwork limits, drop old cache dirs.

        Both apicache and imagecache were replaced by datacache in 6.0.0.
        Remove the old directories to reclaim disk space.
        """
        # Overwrite rather than fill in a missing value.  None of these were read
        # by anything between the imagecache migration and now, so a stored number
        # is not a preference anyone ever experienced -- it is whatever the default
        # happened to be when they installed.  Carrying it forward would mean
        # honouring a choice that never took effect, at values chosen for a cache
        # that no longer exists.
        for key, value in (
            ("artistextras/cachesize", 20),  # gigabytes
            ("artistextras/artistbanner", 6),
            ("artistextras/artistlogo", 6),
            ("artistextras/artistthumbnail", 6),
            ("artistextras/artistfanart", 50),
        ):
            logging.info("Upgrade to 6.0.0-preview1: resetting %s to %s", key, value)
            config.setValue(key, value)

        # The counts moved to artistextras/<datacache data_type>, which is what the
        # rest of the app already calls these.  Nothing carries over: the values are
        # being reset anyway, so the old keys are just dropped.
        for key in (
            "artistextras/banners",
            "artistextras/logos",
            "artistextras/thumbnails",
            "artistextras/fanart",
        ):
            config.remove(key)

        try:
            cache_dir = pathlib.Path(
                QStandardPaths.standardLocations(QStandardPaths.StandardLocation.CacheLocation)[0]
            )
            api_cache_db = cache_dir / "api_cache" / "api_responses.db"
            if api_cache_db.exists():
                api_cache_db.unlink()
                logging.info(
                    "Upgrade to 6.0.0-preview1: removed old apicache database %s", api_cache_db
                )
            imagecache_dir = cache_dir / "imagecache"
            if imagecache_dir.exists():
                shutil.rmtree(imagecache_dir)
                logging.info(
                    "Upgrade to 6.0.0-preview1: removed old imagecache directory %s",
                    imagecache_dir,
                )
        except OSError as error:
            logging.warning(
                "Upgrade to 6.0.0-preview1: could not remove old cache files: %s", error
            )

    @staticmethod
    def _upgrade_to_5_2_0(config: QSettings) -> None:
        """Upgrade to 5.2.0 - Remove Tenor API key; fix missing basic-web.htm template"""
        if config.value("gifwords/tenorkey") is not None:
            logging.info("Upgrade to 5.2.0: removing gifwords/tenorkey (Tenor support removed)")
            config.remove("gifwords/tenorkey")

        htmltemplate = config.value("weboutput/htmltemplate")
        if htmltemplate and isinstance(htmltemplate, str):
            tmpl_path = pathlib.Path(htmltemplate)
            if tmpl_path.name == "basic-web.htm" and not tmpl_path.exists():
                new_path = tmpl_path.parent / "ws-frosted-glass.htm"
                logging.info(
                    "Upgrade to 5.2.0: replacing missing basic-web.htm with ws-frosted-glass.htm"
                )
                config.setValue("weboutput/htmltemplate", str(new_path))

    def _cleanup_old_backup_files(self) -> None:
        """Clean up old .bak backup files from pre-5.0.0-preview5"""
        if self.testdir:
            docpath = self.testdir
        else:  # pragma: no cover
            docpath = QStandardPaths.standardLocations(QStandardPaths.DocumentsLocation)[0]

        backupdir = pathlib.Path(docpath).joinpath(
            QCoreApplication.applicationName(), "configbackup"
        )

        if not backupdir.exists():
            return

        logging.info("Cleaning up old backup files from: %s", backupdir)

        removed_files = []
        try:
            for backup_file in backupdir.glob("*.bak"):
                try:
                    backup_file.unlink()
                    removed_files.append(backup_file.name)
                    logging.debug("Removed old backup file: %s", backup_file.name)
                except OSError as error:
                    logging.warning("Failed to remove backup file %s: %s", backup_file.name, error)
        except OSError as error:
            logging.error("Failed to scan backup directory: %s", error)
            return

        if removed_files:
            logging.info(
                "Removed %d old backup files: %s", len(removed_files), ", ".join(removed_files)
            )
        else:
            logging.debug("No old backup files found to clean up")

    def _upgrade_m3u(self, config: QSettings) -> None:
        """convert m3u to virtualdj and maybe other stuff in the future?"""
        if "VirtualDJ" in config.value("m3u/directory"):
            historypath = pathlib.Path(config.value("m3u/directory"))
            config.setValue("virtualdj/history", config.value("m3u/directory"))
            config.setValue("virtualdj/playlists", str(historypath.parent.joinpath("Playlists")))
            config.setValue("settings/input", "virtualdj")
            if not self.testdir:
                msgbox = QMessageBox()
                msgbox.setText("M3U has been converted to VirtualDJ.")
                nowplaying.utils.qt.focus_window(msgbox)
                msgbox.exec()

    @staticmethod
    def _oldkey_to_newkey(
        oldconfig: QSettings, newconfig: QSettings, mapping: dict[str, str]
    ) -> None:
        """remap keys"""
        for oldkey, newkey in mapping.items():
            logging.debug("processing %s - %s", oldkey, newkey)
            newval = None
            with contextlib.suppress(Exception):
                newval = oldconfig.value(newkey)
            if newval:
                logging.debug("%s already has value %s", newkey, newval)
                continue

            try:
                oldval = oldconfig.value(oldkey)
            except Exception:  # pylint: disable=broad-except
                logging.debug("%s vs %s: skipped, no new value", oldkey, newkey)
                continue

            if oldval:
                logging.debug("Setting %s from %s", newkey, oldkey)
                newconfig.setValue(newkey, oldval)
            else:
                logging.debug("%s does not exist", oldkey)
