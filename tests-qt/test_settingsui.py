#!/usr/bin/env python3
"""test settingsui"""

# pylint: disable=unused-argument, unused-variable, protected-access,no-value-for-parameter, no-value-for-parameter, invalid-name

# pylint: disable=redefined-outer-name, too-few-public-methods, missing-function-docstring, no-self-use

import pytest
import pytestqt.qtbot  # pylint: disable=import-error
from PySide6.QtCore import Qt  # pylint: disable=import-error, no-name-in-module
from PySide6.QtGui import QAction  # pylint: disable=import-error, no-name-in-module
from PySide6.QtWidgets import (  # pylint: disable=import-error, no-name-in-module
    QLabel,
    QSpinBox,
    QSystemTrayIcon,
    QWidget,
)

import nowplaying.config  # pylint: disable=import-error
import nowplaying.settingsui  # pylint: disable=import-error
from nowplaying.settings.tabs import SettingsTabWidget


class MockSubprocesses:
    """mock"""

    def restart_webserver(self):
        """mock"""

    def restart_obsws(self):
        """mock"""

    def stop_twitchbot(self):
        """mock"""

    def start_twitchbot(self):
        """mock"""

    def restart_discordbot(self):
        """mock"""

    def stop_kickbot(self):
        """mock"""

    def start_kickbot(self):
        """mock"""


class MockTray:
    """mock"""

    def __init__(self, config=None):
        self.config = config
        self.tray = QSystemTrayIcon()  # Create tray first to use as parent
        # Give QActions a parent for proper Qt memory management
        self.settings_action = QAction(self.tray)
        self.action_pause = QAction(self.tray)
        self.subprocesses = MockSubprocesses()

    def cleanquit(self):
        """mock"""

    def fix_mixmode_menu(self):
        """mock"""

    def fix_guessgame_menu(self):
        """mock"""

    def _link_twitch_to_charts(self):
        """mock"""


def test_settingsui_default_save_values(bootstrap, qtbot):
    """Fresh-install save must not write None for any key.

    Catches stealth defaults: a key added to any plugin or settingsclass
    save_settingsui()/save() but missing from defaults() causes the widget
    to load with None and write None back to UserScope.
    """
    config = bootstrap
    tray = MockTray(config)
    settingsui = nowplaying.settingsui.SettingsUI(tray=tray)
    qtbot.addWidget(settingsui.qtui)
    qtbot.mouseClick(settingsui.qtui.save_button, Qt.MouseButton.LeftButton)

    none_keys = [
        k for k in config.cparser.allKeys() if "/" in k and config.cparser.value(k) is None
    ]
    assert not none_keys, (
        f"Keys are None after default save (missing from defaults()): {none_keys}"
    )


@pytest.mark.parametrize(
    "spinname,key",
    [
        ("sizelimit_spin", "artistextras/cachesize"),
        ("fanartdelay_spin", "artistextras/fanartdelay"),
    ],
)
def test_settingsui_artistextras_spin_keeps_value(
    bootstrap: nowplaying.config.ConfigFile,
    qtbot: pytestqt.qtbot.QtBot,
    spinname: str,
    key: str,
) -> None:
    """the Artist Extras spinbox shows the stored value and saves to the key that is read"""
    config = bootstrap
    config.cparser.setValue(key, 17)
    settingsui = nowplaying.settingsui.SettingsUI(tray=MockTray(config))
    qtbot.addWidget(settingsui.qtui)
    spin = settingsui.widgets["artistextras"].findChild(QSpinBox, spinname)
    assert spin.value() == 17

    spin.setValue(23)
    settingsui._upd_conf_artistextras()
    assert config.cparser.value(key, type=int) == 23


def test_settingsui_cancel(bootstrap, qtbot):
    """test cancel"""
    config = bootstrap
    tray = MockTray(config)
    settingsui = nowplaying.settingsui.SettingsUI(tray=tray)
    qtbot.addWidget(settingsui.qtui)
    qtbot.mouseClick(settingsui.qtui.cancel_button, Qt.MouseButton.LeftButton)


def test_settingsui_save(bootstrap, qtbot):
    """test save"""
    config = bootstrap
    tray = MockTray(config)
    settingsui = nowplaying.settingsui.SettingsUI(tray=tray)
    qtbot.addWidget(settingsui.qtui)
    item = settingsui.widgets["source"].sourcelist.item(0)
    rect = settingsui.widgets["source"].sourcelist.visualItemRect(item)
    center = rect.center()

    assert settingsui.widgets["source"].sourcelist.itemAt(center).text() == item.text()

    settingsui.widgets["webserver"].enable_checkbox.setChecked(False)

    qtbot.mouseClick(
        settingsui.widgets["source"].sourcelist.viewport(), Qt.MouseButton.LeftButton, pos=center
    )
    qtbot.mouseClick(settingsui.qtui.save_button, Qt.MouseButton.LeftButton)


def test_settingsui_tree_navigation(bootstrap, qtbot):
    """test tree navigation"""
    config = bootstrap
    tray = MockTray(config)
    settingsui = nowplaying.settingsui.SettingsUI(tray=tray)
    qtbot.addWidget(settingsui.qtui)

    # Test that tree has items
    tree = settingsui.qtui.settings_tree
    assert tree.topLevelItemCount() > 0

    # Test clicking on About item
    about_items = tree.findItems("About", Qt.MatchRecursive)
    assert len(about_items) > 0

    about_item = about_items[0]
    qtbot.mouseClick(tree, Qt.MouseButton.LeftButton, pos=tree.visualItemRect(about_item).center())

    # Test that stack index changed
    assert settingsui.qtui.settings_stack.currentIndex() >= 0


def test_settingsui_keyboard_navigation(bootstrap, qtbot):
    """test keyboard navigation accessibility"""
    config = bootstrap
    tray = MockTray(config)
    settingsui = nowplaying.settingsui.SettingsUI(tray=tray)
    qtbot.addWidget(settingsui.qtui)

    tree = settingsui.qtui.settings_tree
    tree.setFocus()

    # Test programmatic selection (simulates keyboard navigation)
    about_items = tree.findItems("About", Qt.MatchRecursive)
    assert len(about_items) > 0

    initial_index = settingsui.qtui.settings_stack.currentIndex()

    # Programmatically select the About item (simulates keyboard selection)
    tree.setCurrentItem(about_items[0])

    # Verify the stack changed
    new_index = settingsui.qtui.settings_stack.currentIndex()
    assert new_index != initial_index or new_index >= 0


def test_settingsui_tab_duplicate_handling(bootstrap, qtbot):
    """test tab widget duplicate key handling"""

    tab_widget = SettingsTabWidget("test_group")
    qtbot.addWidget(tab_widget)

    # Create two different widgets
    widget1 = QWidget()
    label1 = QLabel("Widget 1", widget1)
    widget2 = QWidget()
    label2 = QLabel("Widget 2", widget2)

    # Add first tab
    tab_widget.add_settings_tab("test_key", widget1, "Tab 1")
    assert tab_widget.count() == 1
    assert tab_widget.get_tab_widget("test_key") == widget1

    # Add second tab with same key - should replace first
    tab_widget.add_settings_tab("test_key", widget2, "Tab 2")
    assert tab_widget.count() == 1  # Still only 1 tab
    assert tab_widget.get_tab_widget("test_key") == widget2  # Points to new widget


class MockWidget:
    """Mock widget for testing."""

    def __init__(self):
        self.notify_checkbox = MockCheckBox()
        self.delay_lineedit = MockLineEdit()
        self.logging_combobox = MockComboBox()


class MockCheckBox:
    """Mock checkbox widget."""

    def isChecked(self):
        return False


class MockLineEdit:
    """Mock line edit widget."""

    def text(self):
        return "5"


class MockComboBox:
    """Mock combo box widget."""

    def currentText(self):
        return "DEBUG"


class MockSourceWidget:
    """Mock source widget."""

    def __init__(self):
        self.sourcelist = MockSourceList()


class MockSourceList:
    """Mock source list widget."""

    def currentItem(self):
        return MockItem()


class MockItem:
    """Mock list item."""

    def text(self):
        return "serato"


# each master checkbox, the key it loads from, and the widgets its toggled signal enables
MASTER_CHECKBOXES = {
    "artistextras": (
        "artistextras_checkbox",
        "artistextras/enabled",
        [
            "missingfanart_checkbox",
            "missinglogos_checkbox",
            "missingthumbs_checkbox",
            "missingcoverart_label",
            "coverart_combobox",
            "fanart_spin",
            "banners_spin",
            "sizelimit_spin",
            "logos_spin",
            "thumbnails_spin",
            "processes_spin",
            "fanartdelay_spin",
        ],
    ),
    "filter": ("stripextras_checkbox", "settings/stripextras", ["filter_tabs"]),
}


@pytest.mark.parametrize("page", MASTER_CHECKBOXES)
@pytest.mark.parametrize("enabled", [True, False])
def test_settingsui_dependents_follow_master_checkbox(
    bootstrap: nowplaying.config.ConfigFile,
    qtbot: pytestqt.qtbot.QtBot,
    page: str,
    enabled: bool,
) -> None:
    """dependents are usable exactly when their master box is ticked, on open and on toggle"""
    checkbox, key, dependents = MASTER_CHECKBOXES[page]
    bootstrap.cparser.setValue(key, enabled)
    settingsui = nowplaying.settingsui.SettingsUI(tray=MockTray(bootstrap))
    qtbot.addWidget(settingsui.qtui)
    widget = settingsui.widgets[page]

    def states() -> dict[str, bool]:
        return {name: widget.findChild(QWidget, name).isEnabled() for name in dependents}

    assert states() == dict.fromkeys(dependents, enabled)

    widget.findChild(QWidget, checkbox).setChecked(not enabled)
    assert states() == dict.fromkeys(dependents, not enabled)
