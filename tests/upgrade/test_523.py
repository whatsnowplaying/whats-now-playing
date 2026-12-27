#!/usr/bin/env python3
"""test 5.2.3 config upgrade - setlist enable flag, VirtualDJ songs rebuild"""

import pathlib
import sys
import tempfile

import pytest
from PySide6.QtCore import (  # pylint: disable=no-name-in-module
    QCoreApplication,
    QSettings,
)
from upgradetools import reboot_macosx_prefs  # pylint: disable=import-error

import nowplaying.bootstrap  # pylint: disable=import-error
import nowplaying.upgrades.config  # pylint: disable=import-error
import nowplaying.version  # pylint: disable=import-error,no-name-in-module

pytestmark = pytest.mark.macos

TEMPLATE = "/nonexistent/templates/setlist-table.txt"
PATTERN = "setlist-%Y%m%d-%H%M%S.txt"


def _qsettingsformat() -> QSettings.Format:
    """platform settings format"""
    if sys.platform == "win32":
        return QSettings.IniFormat
    return QSettings.NativeFormat


def _make_config(version: str, extra_keys: dict | None = None) -> str:
    """Create a QSettings config at the given version with optional extra keys."""
    nowplaying.bootstrap.set_qt_names(appname="testsuite")

    settings = QSettings(
        _qsettingsformat(),
        QSettings.UserScope,
        QCoreApplication.organizationName(),
        QCoreApplication.applicationName(),
    )
    settings.clear()
    reboot_macosx_prefs()
    settings.setValue("settings/configversion", version)
    if extra_keys:
        for key, value in extra_keys.items():
            settings.setValue(key, value)
    settings.sync()
    filename = settings.fileName()
    del settings
    reboot_macosx_prefs()
    assert pathlib.Path(filename).exists()
    return filename


def _setlist_keys(template: str, pattern: str) -> dict[str, str]:
    """realtimesetlist keys as a pre-5.2.3 config stores them"""
    return {"realtimesetlist/template": template, "realtimesetlist/filepattern": pattern}


@pytest.mark.parametrize(
    "oldversion,extra_keys,expected",
    [
        ("5.2.2", _setlist_keys(TEMPLATE, PATTERN), True),
        ("5.2.2", _setlist_keys("", PATTERN), False),
        ("5.2.2", _setlist_keys(TEMPLATE, ""), False),
        ("5.2.3", _setlist_keys(TEMPLATE, PATTERN), False),
        # 4.3.0 step converts the old setlist earlier in the same chain
        ("4.2.0", {"setlist/enabled": True}, True),
    ],
)
def test_upgrade_523_realtimesetlist_enabled(
    monkeypatch: pytest.MonkeyPatch,
    oldversion: str,
    extra_keys: dict[str, str | bool],
    expected: bool,
) -> None:
    """pre-5.2.3 setlists with template and pattern set stay enabled"""
    monkeypatch.setattr(nowplaying.version, "__VERSION__", "5.2.4", raising=False)  # pylint: disable=no-member
    with tempfile.TemporaryDirectory() as newpath:
        _make_config(oldversion, extra_keys)

        reboot_macosx_prefs()
        nowplaying.bootstrap.set_qt_names(appname="testsuite")
        _upgrade = nowplaying.upgrades.config.UpgradeConfig(testdir=newpath)  # pylint: disable=unused-variable

        config = QSettings(
            _qsettingsformat(),
            QSettings.UserScope,
            QCoreApplication.organizationName(),
            QCoreApplication.applicationName(),
        )
        newfilename = config.fileName()
        config.sync()

        assert config.value("settings/configversion") == "5.2.4"
        assert config.value("realtimesetlist/enabled", type=bool) is expected
        for key, value in extra_keys.items():
            if key.startswith("realtimesetlist/"):
                assert config.value(key) == value

        config.clear()
        del config
        pathlib.Path(newfilename).unlink(missing_ok=True)
        reboot_macosx_prefs()


@pytest.mark.parametrize("oldversion,expected", [("5.2.2", True), ("5.2.3", False)])
def test_upgrade_523_rebuilds_virtualdj_songs(
    monkeypatch: pytest.MonkeyPatch, oldversion: str, expected: bool
) -> None:
    """The VirtualDJ songs cache is rebuilt so it gains the grouping column."""
    monkeypatch.setattr(nowplaying.version, "__VERSION__", "5.2.4", raising=False)  # pylint: disable=no-member
    with tempfile.TemporaryDirectory() as newpath:
        _make_config(oldversion, {"virtualdj/rebuild_db": False})

        nowplaying.bootstrap.set_qt_names(appname="testsuite")
        _upgrade = nowplaying.upgrades.config.UpgradeConfig(testdir=newpath)  # pylint: disable=unused-variable

        config = QSettings(
            _qsettingsformat(),
            QSettings.UserScope,
            QCoreApplication.organizationName(),
            QCoreApplication.applicationName(),
        )
        newfilename = config.fileName()
        config.sync()

        assert config.value("virtualdj/rebuild_db", type=bool) is expected

        config.clear()
        del config
        pathlib.Path(newfilename).unlink(missing_ok=True)
        reboot_macosx_prefs()
