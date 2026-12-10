#!/usr/bin/env python3
"""tests for routing web links through the system launcher"""

import sys
import webbrowser

import pytest
from PySide6.QtCore import QUrl  # pylint: disable=no-name-in-module
from PySide6.QtGui import QDesktopServices  # pylint: disable=no-name-in-module

import nowplaying.systemlaunch

URL = "https://whatsnowplaying.com/"


@pytest.fixture(name="installed")
# qtbot is requested only so a QApplication exists before the handler is made.
def fixture_installed(monkeypatch, qtbot):  # noqa: ARG001  # pylint: disable=unused-argument
    """install the handlers as a frozen Linux build would, then take them out"""
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", "/opt/wnp/_internal", raising=False)
    # webbrowser keeps module-level registries; give the test its own copies
    # register the standard browsers first; get() would raise without one
    if webbrowser._tryorder is None:  # pylint: disable=protected-access
        webbrowser.register_standard_browsers()
    monkeypatch.setattr(webbrowser, "_browsers", dict(webbrowser._browsers))  # pylint: disable=protected-access
    monkeypatch.setattr(webbrowser, "_tryorder", list(webbrowser._tryorder))  # pylint: disable=protected-access
    opened = []
    monkeypatch.setattr(
        nowplaying.systemlaunch, "open_url", lambda url: opened.append(url) or True
    )

    nowplaying.systemlaunch.install_url_handlers()
    yield opened
    for scheme in nowplaying.systemlaunch.URL_SCHEMES:
        QDesktopServices.unsetUrlHandler(scheme)


def test_qt_links_use_system_launcher(installed):
    """QDesktopServices.openUrl (menus, links in labels) reaches open_url"""
    assert QDesktopServices.openUrl(QUrl(URL))
    assert installed == [URL]


def test_webbrowser_uses_system_launcher(installed):
    """webbrowser.open (upgrade page, OAuth, Discord portal) reaches open_url"""
    assert webbrowser.open(URL)
    assert installed == [URL]
