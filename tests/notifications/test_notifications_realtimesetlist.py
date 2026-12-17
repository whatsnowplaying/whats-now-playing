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
@pytest.mark.parametrize("checked", [True, False])
async def test_realtimesetlist_enable_checkbox(
    bootstrap: nowplaying.config.ConfigFile, tmp_path: pathlib.Path, checked: bool
) -> None:
    """the saved Enable checkbox decides whether the setlist runs"""
    plugin = _stage_and_save(bootstrap, tmp_path, checked)

    await plugin.start()
    await plugin.notify_track_change({"artist": "WNP Mock Artist", "title": "Mock Title"})
    await plugin.stop()

    setlist = tmp_path / "setlists" / PATTERN
    assert plugin.enabled is checked
    assert setlist.exists() is checked
    if checked:
        assert setlist.read_text(encoding="utf-8") == "WNP Mock Artist - Mock Title\n"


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
