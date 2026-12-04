"""Tests for the packaged executable entry point."""

import sys
from dataclasses import fields
from pathlib import Path

import pytest

from pacman import app, launcher
from pacman.config import GameConfig
from pacman.screens import EXIT, INSTRUCTIONS, START_GAME, VIEW_HIGHSCORES

ROOT = Path(__file__).resolve().parent.parent
PACKAGE_README = ROOT / "packaging" / "README.txt"


def test_packaging_files_are_in_the_repository() -> None:
    """The spec sits at the root and the instructions are there to ship."""
    assert (ROOT / "pac-man.spec").is_file()
    assert PACKAGE_README.is_file()


def test_instructions_name_every_setting_and_menu_item() -> None:
    """Each config key and main menu item appears in the instructions."""
    text = PACKAGE_README.read_text(encoding="utf-8").lower()
    names = [field.name for field in fields(GameConfig)]
    names += [START_GAME, VIEW_HIGHSCORES, INSTRUCTIONS, EXIT]
    assert [name for name in names if name.lower() not in text] == []


def test_no_argument_uses_the_config_beside_the_executable(
    tmp_path: Path,
) -> None:
    """Double click: the config.json in the executable's folder.

    Args:
        tmp_path: Temporary directory for this test.
    """
    executable = tmp_path / "pac-man.exe"
    assert launcher.config_args([], executable) == [
        str(tmp_path / "config.json")]


def test_explicit_configuration_is_kept(tmp_path: Path) -> None:
    """An argument is passed through untouched.

    Args:
        tmp_path: Temporary directory for this test.
    """
    assert launcher.config_args(["other.json"], tmp_path / "pac-man") == [
        "other.json"]


def test_working_directory_does_not_matter(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Started from another folder, the executable's config is loaded.

    Args:
        tmp_path: Temporary directory for this test.
        monkeypatch: Pytest helper that patches attributes for this test.
    """
    package = tmp_path / "package"
    package.mkdir()
    (package / "config.json").write_text("{}")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (elsewhere / "config.json").write_text("{}")
    monkeypatch.chdir(elsewhere)
    monkeypatch.setattr(sys, "argv", ["pac-man"])
    monkeypatch.setattr(sys, "executable", str(package / "pac-man"))
    received: list[Path] = []
    monkeypatch.setattr(app, "run", received.append)
    assert launcher.main() == 0
    assert received == [package / "config.json"]


def test_missing_config_beside_the_executable(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """No config.json next to the executable: not found, exit code 1.

    Args:
        tmp_path: Temporary directory for this test.
        monkeypatch: Pytest helper that patches attributes for this test.
        capsys: Captured standard output and error.
    """
    monkeypatch.setattr(sys, "argv", ["pac-man"])
    monkeypatch.setattr(sys, "executable", str(tmp_path / "pac-man"))
    assert launcher.main() == 1
    err = capsys.readouterr().err
    assert "not found" in err and str(tmp_path / "config.json") in err


def test_too_many_arguments(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Two arguments give the usage message and a failure code.

    Args:
        monkeypatch: Pytest helper that patches attributes for this test.
        capsys: Captured standard output and error.
    """
    monkeypatch.setattr(sys, "argv", ["pac-man", "a.json", "b.json"])
    assert launcher.main() == 1
    assert "Usage" in capsys.readouterr().err
