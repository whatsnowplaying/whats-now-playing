#!/usr/bin/env python3
"""test the MusicBrainz recognition settings page"""

import pytest
from PySide6.QtWidgets import QCheckBox, QWidget  # pylint: disable=no-name-in-module

import nowplaying.config
import nowplaying.musicbrainz.plugin
import nowplaying.settingsui

SITES = ["bandcamp", "homepage", "lastfm", "musicbrainz", "discogs"]


def _site_boxes(qwidget: QWidget) -> dict[str, QCheckBox]:
    return {site: qwidget.findChild(QCheckBox, f"ws_{site}_checkbox") for site in SITES}


def _load_page(
    config: nowplaying.config.ConfigFile,
) -> tuple[nowplaying.musicbrainz.plugin.Plugin, QWidget]:
    qwidget = nowplaying.settingsui.load_widget_ui(config, "recognition_musicbrainz")
    plugin = nowplaying.musicbrainz.plugin.Plugin(config=config)
    # same order as SettingsUI.load_qtui
    plugin.load_settingsui(qwidget)
    plugin.connect_settingsui(qwidget, None)
    return plugin, qwidget


def test_musicbrainz_page_has_no_websites_master_box(bootstrap, qtbot) -> None:
    """the per-site boxes alone choose MusicBrainz's links"""
    _, qwidget = _load_page(bootstrap)
    qtbot.addWidget(qwidget)
    assert qwidget.findChild(QCheckBox, "websites_checkbox") is None


@pytest.mark.parametrize("enabled", [True, False])
def test_musicbrainz_site_boxes_follow_enable(bootstrap, qtbot, enabled: bool) -> None:
    """per-site boxes are usable exactly when MusicBrainz is enabled, on open and on toggle"""
    bootstrap.cparser.setValue("musicbrainz/enabled", enabled)
    _, qwidget = _load_page(bootstrap)
    qtbot.addWidget(qwidget)
    boxes = _site_boxes(qwidget)

    assert {site: box.isEnabled() for site, box in boxes.items()} == dict.fromkeys(SITES, enabled)

    qwidget.musicbrainz_checkbox.setChecked(not enabled)
    assert {site: box.isEnabled() for site, box in boxes.items()} == dict.fromkeys(
        SITES, not enabled
    )


@pytest.mark.parametrize("onsite", SITES)
def test_musicbrainz_site_keys_round_trip(bootstrap, qtbot, onsite: str) -> None:
    """each musicbrainz/<site> key loads into its own box and saves back from it"""
    # one site on at a time, so a box wired to any other site's key shows up
    saved = {site: site == onsite for site in SITES}
    for site, value in saved.items():
        bootstrap.cparser.setValue(f"musicbrainz/{site}", value)
    plugin, qwidget = _load_page(bootstrap)
    qtbot.addWidget(qwidget)
    boxes = _site_boxes(qwidget)

    assert {site: box.isChecked() for site, box in boxes.items()} == saved

    for site, box in boxes.items():
        box.setChecked(not saved[site])
    plugin.save_settingsui(qwidget)

    assert {site: bootstrap.cparser.value(f"musicbrainz/{site}", type=bool) for site in SITES} == {
        site: not value for site, value in saved.items()
    }
    assert not bootstrap.cparser.contains("musicbrainz/websites")
