#!/usr/bin/env python3
"""handle frozen entry points"""

import os
import ssl
import sys

import nltk


def restore_system_library_path() -> None:
    """Give child processes the system's library path, not the bundle's.

    PyInstaller's Linux bootloader prepends the bundle's _internal directory
    to LD_LIBRARY_PATH and saves the caller's value in LD_LIBRARY_PATH_ORIG.
    Everything we launch inherits that: xdg-open/kde-open (webbrowser and
    QDesktopServices), fpcalc, and so on. A desktop newer than the build
    machine then loads our older libstdc++ and Qt and fails with
    "GLIBCXX_3.4.32 not found" / "Qt_6.10 not found", so the browser never
    opens.

    Undoing it is safe for this process: the dynamic loader reads
    LD_LIBRARY_PATH once at startup, and a relaunch of our own binary goes
    back through the bootloader, which sets it again.
    """
    # An empty original is treated as unset rather than restored, so there is
    # no path for the loader to read as "search the current directory".
    if original := os.environ.get("LD_LIBRARY_PATH_ORIG"):
        os.environ["LD_LIBRARY_PATH"] = original
    else:
        os.environ.pop("LD_LIBRARY_PATH", None)


def frozen_init(bundledir: str | None) -> str:
    """do some frozen handling"""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        if not bundledir:
            bundledir = getattr(sys, "_MEIPASS", os.path.abspath(os.path.dirname(__file__)))
        #
        # Under PyInstaller, always use our CA File
        #
        # See https://github.com/pyinstaller/pyinstaller/issues/7229 and related issues
        #
        if ssl.get_default_verify_paths().cafile is None:
            os.environ["SSL_CERT_FILE"] = os.path.join(
                sys._MEIPASS,  # pylint: disable=protected-access
                "certifi",
                "cacert.pem",
            )
        nltk.data.path.insert(0, os.path.join(bundledir, "nltk_data"))
        if sys.platform.startswith("linux"):
            restore_system_library_path()
    elif not bundledir:
        bundledir = os.path.abspath(os.path.dirname(__file__))
    return bundledir
