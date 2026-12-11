#!/usr/bin/env python3
"""Start the user's own programs from a PyInstaller build.

PyInstaller's Linux bootloader re-executes itself with the bundle's private
library directory prepended to LD_LIBRARY_PATH, and every process WNP starts
inherits that. That is what WNP's own children need (multiprocessing workers,
QtWebEngineProcess), so the process environment is left alone.

The user's programs are a different matter. xdg-open, kde-open and fpcalc
then load the bundle's older libstdc++ and Qt instead of the system's and die
("GLIBCXX_3.4.32 not found", "Qt_6.10 not found"), so a browser never opens.
Anything that launches one of the user's programs, or a different WNP build
after an upgrade, takes its environment from child_environment() instead,
and web links from both Python's webbrowser module and Qt are routed
through open_url(), which does exactly that.
"""

import logging
import os
import pathlib
import subprocess
import sys
import webbrowser

from PySide6.QtCore import QObject, QUrl, Slot  # pylint: disable=no-name-in-module
from PySide6.QtGui import QDesktopServices  # pylint: disable=no-name-in-module

URL_SCHEMES = ("http", "https")

# QDesktopServices holds only a weak reference to its handler object, so
# this keeps it alive for the life of the process.
_QT_HANDLERS: list["_QtUrlHandler"] = []


def is_frozen_linux() -> bool:
    """True inside a PyInstaller build running on Linux."""
    return (
        sys.platform.startswith("linux")
        and getattr(sys, "frozen", False)
        and hasattr(sys, "_MEIPASS")
    )


def _inside_bundle(entry: str, bundle: pathlib.Path) -> bool:
    """Whether a library-path entry points into the running bundle."""
    try:
        return pathlib.Path(entry).resolve().is_relative_to(bundle)
    # RuntimeError: a symlink loop, before Python 3.13
    except (OSError, RuntimeError, ValueError):
        return False


def child_environment() -> dict[str, str]:
    """An environment for starting the user's programs or another WNP build.

    Outside a frozen Linux build this is a plain copy of os.environ. Inside
    one, the bundle's own entries are taken out of LD_LIBRARY_PATH and
    whatever the user had stays. That is decided from the path itself rather
    than from LD_LIBRARY_PATH_ORIG, which can be inherited from some other
    PyInstaller program. PyInstaller's own bookkeeping variables are dropped
    too, since they describe this bundle and not the program being started.
    """
    env = dict(os.environ)
    if not is_frozen_linux():
        return env

    bundle = pathlib.Path(sys._MEIPASS).resolve()  # pylint: disable=no-member,protected-access
    kept = [
        entry
        for entry in env.get("LD_LIBRARY_PATH", "").split(os.pathsep)
        # An empty entry means the current directory to the loader.
        if entry and not _inside_bundle(entry, bundle)
    ]
    if kept:
        env["LD_LIBRARY_PATH"] = os.pathsep.join(kept)
    else:
        env.pop("LD_LIBRARY_PATH", None)

    for key in list(env):
        if key == "LD_LIBRARY_PATH_ORIG" or key.startswith("_PYI_"):
            del env[key]
    return env


def open_url(url: str) -> bool:
    """Open a URL in the user's browser; False if it could not be started.

    xdg-open is what Qt itself uses on Linux, and it hands off to the
    desktop's own opener (kde-open, gio, ...), so the choice of browser is
    still the user's.
    """
    if not is_frozen_linux():
        return webbrowser.open(url)

    try:
        subprocess.Popen(  # pylint: disable=consider-using-with
            ["xdg-open", url],
            env=child_environment(),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError as error:
        logging.error("Could not start xdg-open for %s: %s", url, error)
        return False
    return True


class _SystemBrowser(webbrowser.BaseBrowser):
    """webbrowser entry that opens through open_url()."""

    # new/autoraise are part of webbrowser's interface; the desktop decides.
    def open(self, url: str, new: int = 0, autoraise: bool = True) -> bool:  # noqa: ARG002
        return open_url(url)


class _QtUrlHandler(QObject):  # pylint: disable=too-few-public-methods
    """QDesktopServices handler that opens through open_url()."""

    @Slot(QUrl)
    def open_url(self, url: QUrl) -> None:  # pylint: disable=no-self-use
        """Qt calls this for every handled URL, links in labels included."""
        open_url(url.toString())


def install_url_handlers() -> None:
    """Send webbrowser.open() and QDesktopServices.openUrl() through open_url().

    Only a frozen Linux build needs this. Call it after QApplication exists.
    """
    if not is_frozen_linux():
        return

    webbrowser.register("wnp-xdg-open", None, _SystemBrowser("xdg-open"), preferred=True)

    handler = _QtUrlHandler()
    _QT_HANDLERS.append(handler)
    for scheme in URL_SCHEMES:
        QDesktopServices.setUrlHandler(scheme, handler, "open_url")
