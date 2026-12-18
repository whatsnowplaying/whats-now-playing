#!/usr/bin/env python3
"""test the real-time setlist notification plugin"""

import pathlib
import unittest.mock

import pytest

import nowplaying.config
import nowplaying.notifications.realtimesetlist

PATTERN = "setlist-test.txt"


def _stage_and_save(
    config: nowplaying.config.ConfigFile, tmp_path: pathlib.Path, checked: bool
) -> nowplaying.notifications.realtimesetlist.Plugin:
    """save the settings page with a real template and pattern"""
    template = tmp_path / "setlist-test.txt"
    template.write_text("{{ artist }} - {{ title }}", encoding="utf-8")
    config.setlistdir = str(tmp_path / "setlists")

    qwidget = unittest.mock.MagicMock()
    qwidget.enable_checkbox.isChecked.return_value = checked
    qwidget.template_lineedit.text.return_value = str(template)
    qwidget.filepattern_lineedit.text.return_value = PATTERN

    plugin = nowplaying.notifications.realtimesetlist.Plugin(config=config)
    plugin.save_settingsui(qwidget)
    return plugin


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "at_start,later",
    [(True, True), (False, False), (False, True), (True, False)],
)
async def test_realtimesetlist_enable_checkbox(
    bootstrap: nowplaying.config.ConfigFile,
    tmp_path: pathlib.Path,
    at_start: bool,
    later: bool,
) -> None:
    """the saved Enable checkbox decides the next track, even after start"""
    plugin = _stage_and_save(bootstrap, tmp_path, at_start)
    await plugin.start()
    assert plugin.enabled is at_start

    # The settings dialog saves through its own plugin instance.
    _stage_and_save(bootstrap, tmp_path, later)
    await plugin.notify_track_change({"artist": "WNP Mock Artist", "title": "Mock Title"})
    await plugin.stop()

    setlist = tmp_path / "setlists" / PATTERN
    assert plugin.enabled is later
    assert setlist.exists() is later
    if later:
        assert setlist.read_text(encoding="utf-8") == "WNP Mock Artist - Mock Title\n"


@pytest.mark.asyncio
@pytest.mark.parametrize("content", [b"{% if %}", b"\xff\xfe not utf-8"])
async def test_realtimesetlist_broken_template_stops_writing(
    bootstrap: nowplaying.config.ConfigFile, tmp_path: pathlib.Path, content: bytes
) -> None:
    """switching to a template that fails to load does not reuse the old one"""
    plugin = _stage_and_save(bootstrap, tmp_path, True)
    await plugin.start()
    await plugin.notify_track_change({"artist": "WNP Mock Artist", "title": "Track 1"})

    broken = tmp_path / "broken.txt"
    broken.write_bytes(content)
    bootstrap.cparser.setValue("realtimesetlist/template", str(broken))
    for title in ("Track 2", "Track 3"):
        await plugin.notify_track_change({"artist": "WNP Mock Artist", "title": title})
    await plugin.stop()

    setlist = tmp_path / "setlists" / PATTERN
    assert setlist.read_text(encoding="utf-8") == "WNP Mock Artist - Track 1\n"


@pytest.mark.parametrize("checked", [True, False])
def test_realtimesetlist_disable_keeps_template(
    bootstrap: nowplaying.config.ConfigFile, tmp_path: pathlib.Path, checked: bool
) -> None:
    """saving with Enable unchecked keeps template and pattern, and reloads unchecked"""
    plugin = _stage_and_save(bootstrap, tmp_path, checked)

    assert bootstrap.cparser.value("realtimesetlist/template") == str(
        tmp_path / "setlist-test.txt"
    )
    assert bootstrap.cparser.value("realtimesetlist/filepattern") == PATTERN

    qwidget = unittest.mock.MagicMock()
    plugin.load_settingsui(qwidget)
    qwidget.enable_checkbox.setChecked.assert_called_once_with(checked)
