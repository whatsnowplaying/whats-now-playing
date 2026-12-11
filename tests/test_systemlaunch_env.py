#!/usr/bin/env python3
"""tests for launching the user's own programs from a frozen build"""

import os
import pathlib
import subprocess
import sys
import webbrowser

import pytest

import nowplaying.systemlaunch

# LD_LIBRARY_PATH handling is Linux-only; on Windows os.pathsep is ";".
pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="Linux library paths")


@pytest.fixture(name="frozen_linux")
def fixture_frozen_linux(monkeypatch, tmp_path):
    """pretend to be a PyInstaller build on Linux; returns the bundle dir"""
    bundle = tmp_path / "WhatsNowPlaying" / "_internal"
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(bundle), raising=False)
    for key in ("LD_LIBRARY_PATH", "LD_LIBRARY_PATH_ORIG"):
        monkeypatch.delenv(key, raising=False)
    return bundle


@pytest.mark.parametrize(
    "ldpath,orig,expected",
    [
        # what the bootloader produces from a user's own value
        ("{bundle}:/usr/local/lib", "/usr/local/lib", "/usr/local/lib"),
        # the user had none
        ("{bundle}", None, None),
        # an inherited ORIG from some other program is not trusted
        ("{bundle}", "/opt/other/_internal", None),
        # empty entries would mean "current directory"
        ("{bundle}::", "", None),
        # a subdirectory of the bundle is still the bundle
        ("{bundle}/PySide6/Qt/lib:/opt/mine", None, "/opt/mine"),
    ],
)
def test_child_environment_drops_bundle_paths(frozen_linux, monkeypatch, ldpath, orig, expected):
    """the user's programs get the user's library path, never the bundle's"""
    monkeypatch.setenv("LD_LIBRARY_PATH", ldpath.format(bundle=frozen_linux))
    if orig is not None:
        monkeypatch.setenv("LD_LIBRARY_PATH_ORIG", orig)
    monkeypatch.setenv("_PYI_ARCHIVE_FILE", str(frozen_linux.parent / "WhatsNowPlaying"))

    env = nowplaying.systemlaunch.child_environment()

    assert env.get("LD_LIBRARY_PATH") == expected
    assert "LD_LIBRARY_PATH_ORIG" not in env
    assert not [key for key in env if key.startswith("_PYI_")]


def test_child_environment_survives_symlink_loop(
    frozen_linux: pathlib.Path, monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
) -> None:
    """an unresolvable entry is kept, not allowed to stop the launch"""
    loop = tmp_path / "loop"
    loop.symlink_to(loop)
    monkeypatch.setenv("LD_LIBRARY_PATH", f"{frozen_linux}:{loop}")

    env = nowplaying.systemlaunch.child_environment()

    assert env["LD_LIBRARY_PATH"] == str(loop)


def test_child_environment_leaves_process_alone(frozen_linux, monkeypatch):
    """WNP's own children (workers, QtWebEngineProcess) still need the bundle path"""
    monkeypatch.setenv("LD_LIBRARY_PATH", str(frozen_linux))

    nowplaying.systemlaunch.child_environment()

    assert os.environ["LD_LIBRARY_PATH"] == str(frozen_linux)


@pytest.mark.parametrize("platform,frozen", [("linux", False), ("darwin", True), ("win32", True)])
def test_child_environment_untouched_elsewhere(monkeypatch, platform, frozen):
    """only a frozen Linux build has anything to undo"""
    monkeypatch.setattr(sys, "platform", platform)
    monkeypatch.setattr(sys, "frozen", frozen, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", "/opt/wnp/_internal", raising=False)
    monkeypatch.setenv("LD_LIBRARY_PATH", "/opt/wnp/_internal")

    assert nowplaying.systemlaunch.child_environment() == dict(os.environ)


def test_open_url_runs_xdg_open_with_clean_env(frozen_linux, monkeypatch):
    """frozen Linux opens links through xdg-open without the bundle's libraries"""
    monkeypatch.setenv("LD_LIBRARY_PATH", f"{frozen_linux}:/usr/local/lib")
    calls = []
    monkeypatch.setattr(subprocess, "Popen", lambda args, **kwargs: calls.append((args, kwargs)))

    assert nowplaying.systemlaunch.open_url("https://whatsnowplaying.com/")

    assert len(calls) == 1
    args, kwargs = calls[0]
    assert args == ["xdg-open", "https://whatsnowplaying.com/"]
    assert kwargs["env"]["LD_LIBRARY_PATH"] == "/usr/local/lib"


@pytest.mark.usefixtures("frozen_linux")
def test_open_url_reports_missing_xdg_open(monkeypatch):
    """no xdg-open is a False, not an exception"""

    def missing(*_args, **_kwargs):
        raise FileNotFoundError("xdg-open")

    monkeypatch.setattr(subprocess, "Popen", missing)

    assert not nowplaying.systemlaunch.open_url("https://whatsnowplaying.com/")


def test_open_url_uses_webbrowser_when_not_frozen(monkeypatch):
    """a source checkout keeps Python's normal browser handling"""
    monkeypatch.setattr(sys, "frozen", False, raising=False)
    opened = []
    monkeypatch.setattr(webbrowser, "open", lambda url: opened.append(url) or True)

    assert nowplaying.systemlaunch.open_url("https://whatsnowplaying.com/")
    assert opened == ["https://whatsnowplaying.com/"]
