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


@pytest.mark.parametrize(
    ("saved", "expected"),
    [(True, True), (False, False), (None, False)],
    ids=["true", "false", "unset"],
)
def test_prefer_prerelease_reads_configfile_store(
    bootstrap: nowplaying.config.ConfigFile,
    bare_qsettings_elsewhere: None,  # pylint: disable=redefined-outer-name,unused-argument
    saved: bool | None,
    expected: bool,
) -> None:
    """The update check sees what ConfigFile saved, and stays stable when nothing was."""
    if saved is None:
        bootstrap.cparser.remove("upgrades/prefer_prerelease")
    else:
        bootstrap.cparser.setValue("upgrades/prefer_prerelease", saved)
    bootstrap.cparser.sync()
    assert nowplaying.upgrade._prefer_prerelease() is expected  # pylint: disable=protected-access
