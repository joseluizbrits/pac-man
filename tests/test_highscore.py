"""Tests for the highscore table and its file."""

import json
import logging
from pathlib import Path

import pytest

from pacman.highscore import (
    MAX_ENTRIES,
    Entry,
    HighscoreTable,
    clean_name,
    highscore_path,
    valid_score,
)


@pytest.fixture(autouse=True)
def capture_warnings(caplog: pytest.LogCaptureFixture) -> None:
    """Capture warnings from the highscore logger in every test.

    Args:
        caplog: Captured log records.
    """
    caplog.set_level(logging.WARNING, logger="pacman.highscore")


def warnings(caplog: pytest.LogCaptureFixture) -> list[str]:
    """Return the warning messages captured so far.

    Args:
        caplog: Captured log records.

    Returns:
        The messages, in order.
    """
    return [r.getMessage() for r in caplog.records]


def table_of(*scores: int) -> HighscoreTable:
    """Build a table by adding scores for players named P<score>.

    Args:
        *scores: Scores to add.

    Returns:
        The table.
    """
    table = HighscoreTable()
    for score in scores:
        table.add(f"P{score}", score)
    return table


def test_name_with_letters_digits_and_a_space() -> None:
    """Letters, digits and inner spaces are kept."""
    assert clean_name("Ana 42") == "Ana 42"


def test_outer_spaces_are_removed() -> None:
    """Spaces around the name are dropped."""
    assert clean_name("  Ana  ") == "Ana"


@pytest.mark.parametrize(
    "name", ["", "   ", "Ana-Maria", "Zoë", "A" * 11, "Ana\n"])
def test_invalid_names_are_rejected(name: str) -> None:
    """Empty, symbols, non-ASCII and too long names are refused.

    Args:
        name: Invalid name.
    """
    assert clean_name(name) is None


def test_ten_character_name_is_accepted() -> None:
    """The limit is inclusive."""
    assert clean_name("A" * 10) == "A" * 10


def test_zero_is_a_score() -> None:
    """Zero counts as a valid score."""
    assert valid_score(0)


@pytest.mark.parametrize("value", [-5, 2.5, True, "3", None])
def test_invalid_scores_are_rejected(value: object) -> None:
    """Negative, decimal, boolean and non-number scores are refused.

    Args:
        value: Invalid score.
    """
    assert not valid_score(value)


def test_entries_are_ordered_by_score() -> None:
    """The table lists the highest score first."""
    assert [e.score for e in table_of(300, 900, 500).entries] == [
        900, 500, 300]


def test_tie_keeps_the_older_entry_above() -> None:
    """Equal scores keep their arrival order."""
    table = HighscoreTable()
    table.add("ANA", 500)
    table.add("BIA", 500)
    assert [e.name for e in table.entries] == ["ANA", "BIA"]


def test_any_score_enters_a_table_that_is_not_full() -> None:
    """Even zero gets in while there is room."""
    table = table_of(10, 20, 30)
    assert table.qualifies(0) and table.add("ZED", 0)


def test_better_score_pushes_the_lowest_out() -> None:
    """A full table drops its last entry for a better score."""
    table = table_of(*range(100, 200, 10))
    assert table.add("NEW", 150)
    assert len(table.entries) == MAX_ENTRIES
    assert 100 not in [e.score for e in table.entries]


def test_score_equal_to_the_lowest_does_not_enter() -> None:
    """A tie with the last place leaves the table unchanged."""
    table = table_of(*range(100, 200, 10))
    before = table.entries
    assert not table.qualifies(100) and not table.add("NEW", 100)
    assert table.entries == before


def test_adding_invalid_values_raises() -> None:
    """A bad name or score is a programming error."""
    with pytest.raises(ValueError):
        HighscoreTable().add("a-b", 1)
    with pytest.raises(ValueError):
        HighscoreTable().add("ana", -1)


def test_relative_name_is_next_to_the_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The current folder does not matter for a relative file name.

    Args:
        tmp_path: Temporary directory for this test.
        monkeypatch: Pytest helper that patches attributes for this test.
    """
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    config = tmp_path / "games" / "config.json"
    assert highscore_path(config, "scores.json") == (
        tmp_path / "games" / "scores.json")


def test_absolute_name_is_used_as_is(tmp_path: Path) -> None:
    """An absolute file name ignores the config folder.

    Args:
        tmp_path: Temporary directory for this test.
    """
    target = tmp_path / "abs.json"
    assert highscore_path(tmp_path / "x" / "config.json", str(target)) == (
        target)


def test_missing_file_gives_an_empty_table_without_warning(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A first run has no file and nothing to say about it.

    Args:
        tmp_path: Temporary directory for this test.
        caplog: Captured log records.
    """
    assert HighscoreTable.load(tmp_path / "none.json").entries == ()
    assert warnings(caplog) == []


@pytest.mark.parametrize(
    "content", ["not json", "[1, 2]", '{"highscores": 3}', "{}"])
def test_broken_file_gives_an_empty_table_with_a_warning(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, content: str
) -> None:
    """Bad JSON or the wrong shape is ignored, naming the file.

    Args:
        tmp_path: Temporary directory for this test.
        caplog: Captured log records.
        content: Invalid content of the file.
    """
    path = tmp_path / "scores.json"
    path.write_text(content, encoding="utf-8")
    assert HighscoreTable.load(path).entries == ()
    assert any(str(path) in w for w in warnings(caplog))


def test_unreadable_file_gives_an_empty_table(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A folder or non-UTF-8 file cannot be read, and that is not fatal.

    Args:
        tmp_path: Temporary directory for this test.
        caplog: Captured log records.
    """
    assert HighscoreTable.load(tmp_path).entries == ()
    binary = tmp_path / "bin.json"
    binary.write_bytes(b"\xff\xfe{}")
    assert HighscoreTable.load(binary).entries == ()
    assert len(warnings(caplog)) == 2


def test_bad_entries_are_dropped_one_by_one(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Valid entries survive; each bad one is named by index.

    Args:
        tmp_path: Temporary directory for this test.
        caplog: Captured log records.
    """
    items = [{"name": "ANA", "score": 5}, {"name": "BIA", "score": -1},
             {"name": "a-b", "score": 3}, {"name": "CAL", "score": True},
             {"name": "DEL", "score": 2.5}, 7, {"name": "EVA", "score": 9}]
    path = tmp_path / "scores.json"
    path.write_text(json.dumps({"highscores": items}), encoding="utf-8")
    table = HighscoreTable.load(path)
    assert table.entries == (Entry("EVA", 9), Entry("ANA", 5))
    assert len(warnings(caplog)) == 5
    assert "entry 1" in warnings(caplog)[0]


def test_only_the_ten_best_are_kept_on_load(tmp_path: Path) -> None:
    """Twelve valid entries are trimmed to the ten highest.

    Args:
        tmp_path: Temporary directory for this test.
    """
    items = [{"name": f"P{i}", "score": i} for i in range(12)]
    path = tmp_path / "scores.json"
    path.write_text(json.dumps({"highscores": items}), encoding="utf-8")
    scores = [e.score for e in HighscoreTable.load(path).entries]
    assert scores == list(range(11, 1, -1))


def test_save_then_load_gives_the_same_table(tmp_path: Path) -> None:
    """A saved table reads back equal and leaves no temporary file.

    Args:
        tmp_path: Temporary directory for this test.
    """
    table = table_of(400, 100, 300, 200)
    path = tmp_path / "scores.json"
    table.save(path)
    assert HighscoreTable.load(path).entries == table.entries
    assert list(tmp_path.iterdir()) == [path]


def test_save_replaces_the_previous_file(tmp_path: Path) -> None:
    """The new content wins over the old file.

    Args:
        tmp_path: Temporary directory for this test.
    """
    path = tmp_path / "scores.json"
    table_of(1).save(path)
    table_of(2, 3).save(path)
    assert [e.score for e in HighscoreTable.load(path).entries] == [3, 2]


def test_save_failure_is_a_warning(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A missing folder gives a warning, not an exception.

    Args:
        tmp_path: Temporary directory for this test.
        caplog: Captured log records.
    """
    path = tmp_path / "no-folder" / "scores.json"
    table_of(1).save(path)
    assert any(str(path) in w for w in warnings(caplog))


def test_failed_replace_keeps_the_old_file_and_cleans_up(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """If the swap fails the old file is intact and no temp file stays.

    Args:
        tmp_path: Temporary directory for this test.
        monkeypatch: Pytest helper that patches attributes for this test.
    """
    path = tmp_path / "scores.json"
    table_of(7).save(path)

    def broken(*_: object) -> None:
        """Fail like a locked file.

        Args:
            *_: Arguments of the replaced call, unused.
        """
        raise PermissionError("locked")

    monkeypatch.setattr("pacman.highscore.os.replace", broken)
    table_of(8).save(path)
    assert [e.score for e in HighscoreTable.load(path).entries] == [7]
    assert list(tmp_path.iterdir()) == [path]
