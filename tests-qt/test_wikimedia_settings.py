#!/usr/bin/env python3
"""test the Wikimedia artist extras settings page"""

import pytest
import pytestqt.qtbot
from PySide6.QtWidgets import QWidget  # pylint: disable=no-name-in-module

import nowplaying.artistextras.wikimedia
import nowplaying.config
import nowplaying.settingsui

BIO_DEPENDENTS = ("bio_iso_label", "bio_iso_lineedit", "bio_iso_en_checkbox")


def _load_page(config: nowplaying.config.ConfigFile) -> QWidget:
    qwidget = nowplaying.settingsui.load_widget_ui(config, "artistextras_wikimedia")
    plugin = nowplaying.artistextras.wikimedia.Plugin(config=config)
    plugin.load_settingsui(qwidget)
    return qwidget


def _bio_dependents(qwidget: QWidget) -> dict[str, bool]:
    return {name: qwidget.findChild(QWidget, name).isEnabled() for name in BIO_DEPENDENTS}


@pytest.mark.parametrize("bio", [True, False])
def test_wikimedia_bio_language_follows_biography(
    bootstrap: nowplaying.config.ConfigFile, qtbot: pytestqt.qtbot.QtBot, bio: bool
) -> None:
    """language fields are usable exactly when Biography is ticked, on open and on toggle"""
    bootstrap.cparser.setValue("wikimedia/bio", bio)
    qwidget = _load_page(bootstrap)
    qtbot.addWidget(qwidget)

    assert _bio_dependents(qwidget) == dict.fromkeys(BIO_DEPENDENTS, bio)

    qwidget.bio_checkbox.setChecked(not bio)
    assert _bio_dependents(qwidget) == dict.fromkeys(BIO_DEPENDENTS, not bio)
