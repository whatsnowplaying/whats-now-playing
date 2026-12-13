#!/usr/bin/env python3
"""The update check reads the pre-release opt-in from where the settings dialog saved it."""

import collections.abc
import sys

import pytest
from PySide6.QtCore import QSettings  # pylint: disable=no-name-in-module

import nowplaying.config
import nowplaying.upgrade


@pytest.fixture
def bare_qsettings_elsewhere() -> collections.abc.Iterator[None]:
    """Point a bare QSettings() at a different store from ConfigFile's.

    Windows already differs (registry vs .ini); elsewhere both would be native,
    so a regression to a bare QSettings() read would otherwise go unnoticed.
    """
    original = QSettings.defaultFormat()
    if sys.platform != "win32":
        QSettings.setDefaultFormat(QSettings.IniFormat)
    try:
        yield
    finally:
        QSettings.setDefaultFormat(original)


@pytest.mark.parametrize("saved", [True, False])
def test_prefer_prerelease_reads_configfile_store(
    bootstrap: nowplaying.config.ConfigFile,
    bare_qsettings_elsewhere: None,  # pylint: disable=redefined-outer-name,unused-argument
    saved: bool,
) -> None:
    """A value saved through ConfigFile is what the update check sees."""
    bootstrap.cparser.setValue("upgrades/prefer_prerelease", saved)
    bootstrap.cparser.sync()
    assert nowplaying.upgrade._prefer_prerelease() is saved  # pylint: disable=protected-access


def test_prefer_prerelease_unset_is_false(bootstrap: nowplaying.config.ConfigFile) -> None:
    """With no saved value the update check stays on the stable track."""
    bootstrap.cparser.remove("upgrades/prefer_prerelease")
    bootstrap.cparser.sync()
    assert nowplaying.upgrade._prefer_prerelease() is False  # pylint: disable=protected-access
