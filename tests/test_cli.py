"""Tests for the command-line entry point."""

import subprocess
import sys
from pathlib import Path

import pytest

from pacman import app, cli

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def config(tmp_path: Path) -> Path:
    """Create an empty configuration file."""
    path = tmp_path / "config.json"
    path.write_text("{}")
    return path


def test_no_argument_prints_usage(capsys: pytest.CaptureFixture[str]) -> None:
    """No argument gives the usage message and exit code 1."""
    assert cli.main([]) == 1
    assert "pac-man.py <config.json>" in capsys.readouterr().err


def test_too_many_arguments_prints_usage(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Two arguments give the usage message and exit code 1."""
    assert cli.main(["a.json", "b.json"]) == 1
    assert "pac-man.py <config.json>" in capsys.readouterr().err


def test_existing_file_is_passed_to_the_app(
    config: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A single existing file is handed to the application."""
    received: list[Path] = []
    monkeypatch.setattr(app, "run", received.append)
    assert cli.main([str(config)]) == 0
    assert received == [config]


def test_missing_file_is_reported(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A missing file is named in the message and gives exit code 1."""
    missing = tmp_path / "missing.json"
    assert cli.main([str(missing)]) == 1
    err = capsys.readouterr().err
    assert str(missing) in err
    assert "not found" in err


def test_directory_is_reported(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A directory is rejected as not being a file."""
    assert cli.main([str(tmp_path)]) == 1
    assert "not a file" in capsys.readouterr().err


def test_unexpected_error_is_one_line(
    config: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """An unexpected exception becomes a single 'Error:' line."""

    def boom(_: Path) -> None:
        """Raise an unexpected error."""
        raise RuntimeError("boom")

    monkeypatch.setattr(app, "run", boom)
    assert cli.main([str(config)]) == 1
    err = capsys.readouterr().err
    assert err == "Error: boom\n"
    assert "Traceback" not in err


def test_keyboard_interrupt_exits_130(
    config: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Ctrl+C exits with code 130 and prints nothing."""

    def interrupt(_: Path) -> None:
        """Simulate the user pressing Ctrl+C."""
        raise KeyboardInterrupt

    monkeypatch.setattr(app, "run", interrupt)
    assert cli.main([str(config)]) == 130
    assert capsys.readouterr().err == ""


def test_script_without_arguments_has_no_traceback() -> None:
    """The real script prints usage, no traceback, and exits with 1."""
    result = subprocess.run(
        [sys.executable, str(ROOT / "pac-man.py")],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 1
    assert "Traceback" not in result.stderr
    assert "pac-man.py <config.json>" in result.stderr
