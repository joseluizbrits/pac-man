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


def run_script(config: Path) -> subprocess.CompletedProcess[str]:
    """Run the real script with the given configuration file."""
    return subprocess.run(
        [sys.executable, str(ROOT / "pac-man.py"), str(config)],
        capture_output=True,
        text=True,
        check=False,
    )


def test_script_warns_about_a_clamped_value(tmp_path: Path) -> None:
    """An out-of-range value is corrected with a warning and exit code 0."""
    config = tmp_path / "config.json"
    config.write_text('# comment\n{"lives": 50}')
    result = run_script(config)
    assert result.returncode == 0
    expected = "Warning: lives: 50 is above the maximum 9, using 9"
    assert expected in result.stderr
    assert "Traceback" not in result.stderr


def test_script_reports_invalid_json_without_traceback(tmp_path: Path) -> None:
    """A syntax error exits with code 1 and a single Error line."""
    config = tmp_path / "config.json"
    config.write_text('{\n"lives": 5,\n}')
    result = run_script(config)
    assert result.returncode == 1
    assert result.stderr.startswith("Error: ")
    assert "line 2" in result.stderr
    assert "Traceback" not in result.stderr


def test_script_prints_the_first_level(tmp_path: Path) -> None:
    """The default configuration prints a 31-line maze and no stderr."""
    config = tmp_path / "config.json"
    config.write_text(
        '{"highscore_filename": "h.json", "lives": 3, "pacgum": 500,'
        ' "points_per_pacgum": 10, "points_per_super_pacgum": 50,'
        ' "points_per_ghost": 200, "seed": 42, "level_max_time": 90,'
        ' "levels": [' + ",".join(['{"width": 21, "height": 15}'] * 10) + "]}"
    )
    result = run_script(config)
    assert result.returncode == 0
    assert result.stderr == ""
    maze_lines = result.stdout.splitlines()[1:]
    assert len(maze_lines) == 31
    text = "".join(maze_lines)
    assert text.count("P") == 1 and text.count("o") == 4


def test_maze_failure_is_one_error_line(
    config: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A generator failure gives one Error line naming size and seed."""

    def broken(*_: object, **__: object) -> None:
        """Fail like the package does on a bad size."""
        raise IndexError("list assignment index out of range")

    monkeypatch.setattr("pacman.maze.MazeGenerator", broken)
    assert cli.main([str(config)]) == 1
    err = capsys.readouterr().err.splitlines()
    error_lines = [line for line in err if line.startswith("Error:")]
    assert len(error_lines) == 1
    assert "21x15" in error_lines[0] and "seed 42" in error_lines[0]
    assert "Traceback" not in "".join(err)
