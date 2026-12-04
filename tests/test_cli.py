"""Tests for the command-line entry point."""

import subprocess
import sys
from pathlib import Path

import pytest

from pacman import app, cli

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def config(tmp_path: Path) -> Path:
    """Create an empty configuration file.

    Args:
        tmp_path: Temporary directory for this test.

    Returns:
        Path of the file.
    """
    path = tmp_path / "config.json"
    path.write_text("{}")
    return path


def test_no_argument_prints_usage(capsys: pytest.CaptureFixture[str]) -> None:
    """No argument gives the usage message and exit code 1.

    Args:
        capsys: Captured standard output and error.
    """
    assert cli.main([]) == 1
    assert "pac-man.py <config.json>" in capsys.readouterr().err


def test_too_many_arguments_prints_usage(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Two arguments give the usage message and exit code 1.

    Args:
        capsys: Captured standard output and error.
    """
    assert cli.main(["a.json", "b.json"]) == 1
    assert "pac-man.py <config.json>" in capsys.readouterr().err


def test_existing_file_is_passed_to_the_app(
    config: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A single existing file is handed to the application.

    Args:
        config: Empty configuration file.
        monkeypatch: Pytest helper that patches attributes for this test.
    """
    received: list[Path] = []
    monkeypatch.setattr(app, "run", received.append)
    assert cli.main([str(config)]) == 0
    assert received == [config]


def test_missing_file_is_reported(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A missing file is named in the message and gives exit code 1.

    Args:
        tmp_path: Temporary directory for this test.
        capsys: Captured standard output and error.
    """
    missing = tmp_path / "missing.json"
    assert cli.main([str(missing)]) == 1
    err = capsys.readouterr().err
    assert str(missing) in err
    assert "not found" in err


def test_directory_is_reported(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A directory is rejected as not being a file.

    Args:
        tmp_path: Temporary directory for this test.
        capsys: Captured standard output and error.
    """
    assert cli.main([str(tmp_path)]) == 1
    assert "not a file" in capsys.readouterr().err


def test_unexpected_error_is_one_line(
    config: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """An unexpected exception becomes a single 'Error:' line.

    Args:
        config: Empty configuration file.
        monkeypatch: Pytest helper that patches attributes for this test.
        capsys: Captured standard output and error.
    """

    def boom(_: Path) -> None:
        """Raise an unexpected error.

        Args:
            _: Configuration path, unused.
        """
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
    """Ctrl+C exits with code 130 and prints nothing.

    Args:
        config: Empty configuration file.
        monkeypatch: Pytest helper that patches attributes for this test.
        capsys: Captured standard output and error.
    """

    def interrupt(_: Path) -> None:
        """Simulate the user pressing Ctrl+C.

        Args:
            _: Configuration path, unused.
        """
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


def run_script(config: Path) -> subprocess.CompletedProcess[str]:
    """Run the real script with the given configuration file.

    Args:
        config: Empty configuration file.

    Returns:
        The finished process, with its output.
    """
    return subprocess.run(
        [sys.executable, str(ROOT / "pac-man.py"), str(config)],
        capture_output=True,
        text=True,
        check=False,
    )


def test_clamped_value_is_warned_and_the_game_starts(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """An out-of-range value is corrected with a warning and exit code 0.

    Args:
        tmp_path: Temporary directory for this test.
        monkeypatch: Pytest helper that patches attributes for this test.
        caplog: Captured log records.
    """
    config = tmp_path / "config.json"
    config.write_text('# comment\n{"lives": 50}')
    monkeypatch.setattr(app.App, "run", lambda _: None)
    assert cli.main([str(config)]) == 0
    expected = "lives: 50 is above the maximum 9, using 9"
    assert expected in [r.getMessage() for r in caplog.records]


def test_script_reports_invalid_json_without_traceback(tmp_path: Path) -> None:
    """A syntax error exits with code 1 and a single Error line.

    Args:
        tmp_path: Temporary directory for this test.
    """
    config = tmp_path / "config.json"
    config.write_text('{\n"lives": x\n}')
    result = run_script(config)
    assert result.returncode == 1
    assert result.stderr.startswith("Error: ")
    assert "line 2" in result.stderr
    assert "Traceback" not in result.stderr


def test_window_failure_is_one_error_line(
    config: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """No usable display gives one Error line, code 1 and no traceback.

    Args:
        config: Empty configuration file.
        monkeypatch: Pytest helper that patches attributes for this test.
        capsys: Captured standard output and error.
    """
    monkeypatch.setenv("SDL_VIDEODRIVER", "no-such-driver")
    assert cli.main([str(config)]) == 1
    err = capsys.readouterr().err
    assert err.startswith("Error: ") and len(err.splitlines()) == 1
    assert "Traceback" not in err


def test_maze_failure_is_one_error_line(
    config: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A generator failure on Start Game gives one Error line.

    Args:
        config: Empty configuration file.
        monkeypatch: Pytest helper that patches attributes for this test.
        capsys: Captured standard output and error.
    """

    def broken(*_: object, **__: object) -> None:
        """Fail like the package does on a bad size.

        Args:
            *_: Arguments of the replaced call, unused.
        """
        raise IndexError("list assignment index out of range")

    monkeypatch.setattr("pacman.maze.MazeGenerator", broken)
    monkeypatch.setattr(app.App, "run",
                        lambda self: self.screen.press("return"))
    assert cli.main([str(config)]) == 1
    err = capsys.readouterr().err.splitlines()
    error_lines = [line for line in err if line.startswith("Error:")]
    assert len(error_lines) == 1
    assert "21x15" in error_lines[0] and "seed 42" in error_lines[0]
    assert "Traceback" not in "".join(err)
