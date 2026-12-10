#!/usr/bin/env python3
"""tests for the PyInstaller entry-point handling"""

import os
import sys

import nltk
import pytest

import nowplaying.frozen

BUNDLE = "/opt/wnp/_internal"


@pytest.fixture(name="frozen_env")
def fixture_frozen_env(monkeypatch):
    """pretend to be a PyInstaller bundle without leaking into other tests"""
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", BUNDLE, raising=False)
    monkeypatch.setattr(nltk.data, "path", [])
    for key in ("LD_LIBRARY_PATH", "LD_LIBRARY_PATH_ORIG", "SSL_CERT_FILE"):
        monkeypatch.delenv(key, raising=False)
    return monkeypatch


@pytest.mark.parametrize(
    "platform,orig,expected",
    [
        ("linux", "/usr/local/lib", "/usr/local/lib"),
        ("linux", None, None),
        ("linux", "", None),
        ("darwin", "/usr/local/lib", BUNDLE),
        ("win32", None, BUNDLE),
    ],
)
def test_frozen_init_library_path(frozen_env, platform, orig, expected):
    """on Linux, children get the user's library path back; elsewhere it is left alone"""
    frozen_env.setattr(sys, "platform", platform)
    frozen_env.setenv("LD_LIBRARY_PATH", BUNDLE)
    if orig is not None:
        frozen_env.setenv("LD_LIBRARY_PATH_ORIG", orig)

    assert nowplaying.frozen.frozen_init(None) == BUNDLE
    assert os.environ.get("LD_LIBRARY_PATH") == expected


def test_unfrozen_leaves_library_path_alone(monkeypatch):
    """a source checkout's LD_LIBRARY_PATH belongs to the developer"""
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setenv("LD_LIBRARY_PATH", "/home/dev/lib")
    monkeypatch.delenv("LD_LIBRARY_PATH_ORIG", raising=False)

    nowplaying.frozen.frozen_init(None)
    assert os.environ["LD_LIBRARY_PATH"] == "/home/dev/lib"
