#!/usr/bin/env python3
"""Tests for nowplaying.upgrades.tufup_client.

None of these tests use qtbot — they live in tests/ (not tests-qt/).
QStandardPaths works because the root conftest.py calls set_qt_names()
which creates a QCoreApplication before any test runs.
"""

import pathlib
import subprocess
import sys
from unittest import mock

# pylint: disable=protected-access

import pytest

from nowplaying.upgrades import tufup_client


# ---------------------------------------------------------------------------
# _seed_trust_anchor
# ---------------------------------------------------------------------------


def test_seed_trust_anchor_copies_root_json(tmp_path):
    """Copies bundled root.json into metadata_dir on first launch."""
    bundle = tmp_path / "bundle"
    src = bundle / "resources" / "tufup"
    src.mkdir(parents=True)
    (src / "root.json").write_text('{"signed": {}}')

    metadata_dir = tmp_path / "metadata"
    metadata_dir.mkdir()

    with mock.patch("nowplaying.frozen.frozen_init", return_value=str(bundle)):
        tufup_client._seed_trust_anchor(metadata_dir)

    assert (metadata_dir / "root.json").exists()
    assert (metadata_dir / "root.json").read_text() == '{"signed": {}}'


def test_seed_trust_anchor_skips_if_already_present(tmp_path):
    """Does not overwrite an existing root.json."""
    bundle = tmp_path / "bundle"
    src = bundle / "resources" / "tufup"
    src.mkdir(parents=True)
    (src / "root.json").write_text("new")

    metadata_dir = tmp_path / "metadata"
    metadata_dir.mkdir()
    existing = metadata_dir / "root.json"
    existing.write_text("original")

    with mock.patch("nowplaying.frozen.frozen_init", return_value=str(bundle)):
        tufup_client._seed_trust_anchor(metadata_dir)

    assert existing.read_text() == "original"


def test_seed_trust_anchor_silent_when_source_missing(tmp_path):
    """Does not raise if the bundled root.json is absent."""
    bundle = tmp_path / "empty-bundle"
    bundle.mkdir()
    metadata_dir = tmp_path / "metadata"
    metadata_dir.mkdir()

    with mock.patch("nowplaying.frozen.frozen_init", return_value=str(bundle)):
        tufup_client._seed_trust_anchor(metadata_dir)

    assert not (metadata_dir / "root.json").exists()


# ---------------------------------------------------------------------------
# _default_state_dir
# ---------------------------------------------------------------------------


def test_default_state_dir_ends_with_tufup():
    """Returns a path whose final component is 'tufup'."""
    result = tufup_client._default_state_dir()
    assert isinstance(result, pathlib.Path)
    assert result.name == "tufup"


def test_default_state_dir_fallback_on_empty_locations():
    """Falls back to ~/.local/share/WhatsNowPlaying/tufup when Qt returns nothing."""
    with mock.patch(
        "nowplaying.upgrades.tufup_client.QStandardPaths.standardLocations",
        return_value=[],
    ):
        result = tufup_client._default_state_dir()
    assert result.name == "tufup"
    assert "WhatsNowPlaying" in str(result)


# ---------------------------------------------------------------------------
# _WIN_BATCH_TEMPLATE
# ---------------------------------------------------------------------------


def test_win_batch_template_uses_wait_process():
    """Batch script uses Wait-Process (not sleep) to wait for parent exit."""
    template = tufup_client._WIN_BATCH_TEMPLATE
    assert "Wait-Process" in template
    assert "timeout /t" not in template


def test_win_batch_template_format_substitution():
    """Template .format() produces the expected key substrings."""
    result = tufup_client._WIN_BATCH_TEMPLATE.format(
        pid=1234,
        src_dir=r"C:\staging",
        dst_dir=r"C:\install",
        version="5.1.0",
        exe=r"C:\install\WhatsNowPlaying.exe",
    )
    assert "1234" in result
    assert r"C:\staging" in result
    assert r"C:\install" in result
    assert "WhatsNowPlaying-5.1.0.exe" in result
    assert r"C:\install\WhatsNowPlaying.exe" in result
    assert "robocopy" in result


# ---------------------------------------------------------------------------
# mark_prefetch_complete / has_cached_update
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("version", ["5.2.1", "5.3.0-rc1", "6.0.0"])
def test_has_cached_update_false_when_no_sentinel(tmp_path, version):
    """Returns False when no sentinel file has been written."""
    state_dir = tmp_path / "tufup"
    assert not tufup_client.has_cached_update(version, state_dir)


def test_has_cached_update_false_after_wrong_version_prefetched(tmp_path):
    """Returns False when the sentinel records a different version."""
    state_dir = tmp_path / "tufup"
    tufup_client.mark_prefetch_complete("5.2.0", "WhatsNowPlaying_test-5.2.0.tar.gz", state_dir)
    assert not tufup_client.has_cached_update("5.2.1", state_dir)


def test_has_cached_update_true_after_correct_version_prefetched(tmp_path):
    """Returns True when the sentinel matches and the named archive is on disk."""
    state_dir = tmp_path / "tufup"
    archive = "WhatsNowPlaying_test-5.2.1.tar.gz"
    tufup_client.mark_prefetch_complete("5.2.1", archive, state_dir)
    (state_dir / "targets" / archive).write_bytes(b"archive")
    assert tufup_client.has_cached_update("5.2.1", state_dir)


def test_has_cached_update_false_when_archive_evicted(tmp_path):
    """Returns False when the sentinel is present but the named archive is gone."""
    state_dir = tmp_path / "tufup"
    tufup_client.mark_prefetch_complete("5.2.1", "WhatsNowPlaying_test-5.2.1.tar.gz", state_dir)
    assert not tufup_client.has_cached_update("5.2.1", state_dir)


def test_mark_prefetch_complete_creates_sentinel_file(tmp_path):
    """Sentinel JSON records version and filename."""
    import json  # pylint: disable=import-outside-toplevel

    state_dir = tmp_path / "tufup"
    tufup_client.mark_prefetch_complete("9.9.9", "WhatsNowPlaying_test-9.9.9.tar.gz", state_dir)
    sentinel = state_dir / "targets" / tufup_client._PREFETCH_SENTINEL
    assert sentinel.exists()
    data = json.loads(sentinel.read_text(encoding="utf-8"))
    assert data["version"] == "9.9.9"
    assert data["filename"] == "WhatsNowPlaying_test-9.9.9.tar.gz"


def test_mark_prefetch_complete_overwrites_stale_sentinel(tmp_path):
    """A second prefetch for a new version updates the sentinel."""
    state_dir = tmp_path / "tufup"
    archive = "WhatsNowPlaying_test-5.2.1.tar.gz"
    tufup_client.mark_prefetch_complete("5.2.0", "WhatsNowPlaying_test-5.2.0.tar.gz", state_dir)
    tufup_client.mark_prefetch_complete("5.2.1", archive, state_dir)
    (state_dir / "targets" / archive).write_bytes(b"archive")
    assert tufup_client.has_cached_update("5.2.1", state_dir)
    assert not tufup_client.has_cached_update("5.2.0", state_dir)


# ---------------------------------------------------------------------------
# cleanup_stale_targets
# ---------------------------------------------------------------------------


def test_cleanup_removes_stale_archives(tmp_path):
    """Deletes archives that are not the current sentinel filename."""
    state_dir = tmp_path / "tufup"
    targets = state_dir / "targets"
    targets.mkdir(parents=True)
    stale = targets / "WhatsNowPlaying_test-5.2.0.tar.gz"
    current = targets / "WhatsNowPlaying_test-5.2.1.tar.gz"
    stale.write_bytes(b"old")
    current.write_bytes(b"new")
    tufup_client.mark_prefetch_complete("5.2.1", current.name, state_dir)
    tufup_client.cleanup_stale_targets(state_dir)
    assert not stale.exists()
    assert current.exists()
    assert (targets / tufup_client._PREFETCH_SENTINEL).exists()


def test_cleanup_noop_when_no_targets_dir(tmp_path):
    """Does not raise when the targets directory does not exist."""
    state_dir = tmp_path / "tufup"
    tufup_client.cleanup_stale_targets(state_dir)


def test_cleanup_noop_when_no_sentinel(tmp_path):
    """Deletes all archives when there is no sentinel (no known current version)."""
    state_dir = tmp_path / "tufup"
    targets = state_dir / "targets"
    targets.mkdir(parents=True)
    orphan = targets / "WhatsNowPlaying_test-5.2.0.tar.gz"
    orphan.write_bytes(b"old")
    tufup_client.cleanup_stale_targets(state_dir)
    assert not orphan.exists()


# ---------------------------------------------------------------------------
# check_for_update
# ---------------------------------------------------------------------------


def test_check_for_update_returns_none_on_exception(tmp_path):
    """Returns None when tufup raises (network error, bad metadata, etc.)."""
    with mock.patch(
        "nowplaying.upgrades.tufup_client.build_client",
        side_effect=Exception("network error"),
    ):
        result = tufup_client.check_for_update(
            tmp_path, channel="WhatsNowPlaying_test", prerelease=False
        )
    assert result is None


def test_check_for_update_returns_none_when_no_update(tmp_path):
    """Returns None when the client reports no update available."""
    fake_client = mock.MagicMock()
    fake_client.check_for_updates.return_value = False
    with mock.patch(
        "nowplaying.upgrades.tufup_client.build_client",
        return_value=fake_client,
    ):
        result = tufup_client.check_for_update(
            tmp_path, channel="WhatsNowPlaying_test", prerelease=False
        )
    assert result is None


def test_check_for_update_returns_client_when_update_available(tmp_path):
    """Returns the client when an update is found."""
    fake_client = mock.MagicMock()
    fake_client.check_for_updates.return_value = True
    with mock.patch(
        "nowplaying.upgrades.tufup_client.build_client",
        return_value=fake_client,
    ):
        result = tufup_client.check_for_update(
            tmp_path, channel="WhatsNowPlaying_test", prerelease=False
        )
    assert result is fake_client


# ---------------------------------------------------------------------------
# _install_without_sys_exit
# ---------------------------------------------------------------------------


@pytest.mark.skipif(sys.platform == "win32", reason="Linux library paths")
def test_linux_relaunch_drops_running_bundle_library_path(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """the new build must not inherit the old build's libraries for its own children"""
    old_bundle = tmp_path / "install" / "_internal-old"
    old_bundle.mkdir(parents=True)
    (tmp_path / "install" / "WhatsNowPlaying").write_text("old")
    staging = tmp_path / "staging"
    staging.mkdir()
    (staging / "WhatsNowPlaying").write_text("new")

    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(old_bundle), raising=False)
    monkeypatch.setenv("LD_LIBRARY_PATH", f"{old_bundle}:/usr/local/lib")
    # left set, the new build could start as a worker of the old one
    monkeypatch.setenv("_PYI_ARCHIVE_FILE", str(tmp_path / "install" / "WhatsNowPlaying"))
    calls: list[tuple[list[str], dict]] = []
    monkeypatch.setattr(subprocess, "Popen", lambda args, **kwargs: calls.append((args, kwargs)))

    tufup_client._install_without_sys_exit(staging, tmp_path / "install")

    assert len(calls) == 1
    args, kwargs = calls[0]
    assert args == [str(tmp_path / "install" / "WhatsNowPlaying")]
    assert kwargs["env"]["LD_LIBRARY_PATH"] == "/usr/local/lib"
    assert "_PYI_ARCHIVE_FILE" not in kwargs["env"]
