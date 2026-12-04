"""Tests for configuration loading."""

import json
import logging
from pathlib import Path

import pytest

from pacman.config import (
    ConfigError,
    GameConfig,
    LevelConfig,
    load_config,
    read_object,
    strip_comments,
)


def parse(text: str) -> object:
    """Parse text as JSON after removing its comments.

    Args:
        text: JSON text with comments.

    Returns:
        The decoded value.
    """
    return json.loads(strip_comments(text))


def test_full_line_hash_comment_is_ignored() -> None:
    """A line starting with # is ignored."""
    assert parse('# header\n{"lives": 5}') == {"lives": 5}


def test_trailing_and_block_comments_are_ignored() -> None:
    """// to the end of the line and multi-line /* */ blocks are ignored."""
    text = '{\n"lives": 5, // lives\n/* a\nmultiline\nblock */ "seed": 7\n}'
    assert parse(text) == {"lives": 5, "seed": 7}


def test_comment_markers_inside_strings_are_kept() -> None:
    """#, // and /* */ inside a string are part of the value."""
    text = '{"a": "x#1", "b": "http://x", "c": "a*/b", "d": "/* y */"}'
    assert parse(text) == {
        "a": "x#1", "b": "http://x", "c": "a*/b", "d": "/* y */",
    }


def test_escaped_quote_does_not_end_the_string() -> None:
    """A backslash-escaped quote keeps the string open."""
    assert parse(r'{"a": "q\" # not a comment"}') == {
        "a": 'q" # not a comment',
    }


def test_line_breaks_are_preserved() -> None:
    """Comment removal keeps line numbers unchanged."""
    text = "# one\n/* two\nthree */\n{}"
    assert strip_comments(text).count("\n") == text.count("\n")


def test_unterminated_block_comment_is_an_error() -> None:
    """A /* without a closing */ names its line."""
    with pytest.raises(ConfigError, match="line 2"):
        strip_comments("{}\n/* never closed")


def write(tmp_path: Path, content: bytes) -> Path:
    """Write content to a configuration file and return its path.

    Args:
        tmp_path: Temporary directory for this test.
        content: Raw bytes of the file.

    Returns:
        Path of the file.
    """
    path = tmp_path / "config.json"
    path.write_bytes(content)
    return path


def test_read_object_returns_the_top_level_object(tmp_path: Path) -> None:
    """A valid file with comments gives its object.

    Args:
        tmp_path: Temporary directory for this test.
    """
    path = write(tmp_path, b'# c\n{"lives": 5}')
    assert read_object(path) == {"lives": 5}


def test_read_object_accepts_a_bom(tmp_path: Path) -> None:
    """A UTF-8 byte order mark is skipped.

    Args:
        tmp_path: Temporary directory for this test.
    """
    path = write(tmp_path, b'\xef\xbb\xbf{"lives": 5}')
    assert read_object(path) == {"lives": 5}


def test_syntax_error_names_file_and_line(tmp_path: Path) -> None:
    """A bad value on line 4 is reported with file and line.

    Args:
        tmp_path: Temporary directory for this test.
    """
    path = write(tmp_path, b'# c\n{\n"a": 1,\n"b": x\n}')
    with pytest.raises(ConfigError) as error:
        read_object(path)
    assert str(path) in str(error.value)
    assert "line 4" in str(error.value)


def test_top_level_array_is_rejected(tmp_path: Path) -> None:
    """A top-level array is not a configuration.

    Args:
        tmp_path: Temporary directory for this test.
    """
    path = write(tmp_path, b"[1, 2, 3]")
    with pytest.raises(ConfigError, match="must be a JSON object"):
        read_object(path)


def test_invalid_utf8_is_rejected(tmp_path: Path) -> None:
    """Bytes that are not UTF-8 cannot be read.

    Args:
        tmp_path: Temporary directory for this test.
    """
    path = write(tmp_path, b"\xff\xfe{}")
    with pytest.raises(ConfigError, match="cannot read"):
        read_object(path)


def test_unreadable_path_is_rejected(tmp_path: Path) -> None:
    """A path that cannot be read is a configuration error.

    Args:
        tmp_path: Temporary directory for this test.
    """
    with pytest.raises(ConfigError, match="cannot read"):
        read_object(tmp_path)


DEFAULT_LEVELS = (LevelConfig(21, 15),) * 10


def load(tmp_path: Path, text: str) -> GameConfig:
    """Write text as a configuration file and load it.

    Args:
        tmp_path: Temporary directory for this test.
        text: Configuration text.

    Returns:
        The loaded settings.
    """
    return load_config(write(tmp_path, text.encode()))


def warnings(caplog: pytest.LogCaptureFixture) -> list[str]:
    """Return the warning messages captured so far.

    Args:
        caplog: Captured log records.

    Returns:
        The messages, in order.
    """
    return [r.getMessage() for r in caplog.records
            if r.levelno == logging.WARNING]


@pytest.fixture(autouse=True)
def capture_warnings(caplog: pytest.LogCaptureFixture) -> None:
    """Capture warnings from the configuration logger in every test.

    Args:
        caplog: Captured log records.
    """
    caplog.set_level(logging.WARNING, logger="pacman.config")


def test_empty_configuration_gives_the_defaults(tmp_path: Path) -> None:
    """An empty object produces exactly the defaults.

    Args:
        tmp_path: Temporary directory for this test.
    """
    assert load(tmp_path, "{}") == GameConfig(
        highscore_filename="highscores.json",
        levels=DEFAULT_LEVELS,
        lives=3,
        pacgum=500,
        points_per_pacgum=10,
        points_per_super_pacgum=50,
        points_per_ghost=200,
        seed=42,
        level_max_time=90,
    )


def test_valid_values_are_kept(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Valid values are used as given, without warnings.

    Args:
        tmp_path: Temporary directory for this test.
        caplog: Captured log records.
    """
    config = load(tmp_path, '{"lives": 5, "level_max_time": 120,'
                  ' "highscore_filename": "s.json"}')
    assert (config.lives, config.level_max_time) == (5, 120)
    assert config.highscore_filename == "s.json"
    assert not any("lives" in w for w in warnings(caplog))


def test_missing_key_uses_the_default_and_warns(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A missing key falls back and the warning names key and value.

    Args:
        tmp_path: Temporary directory for this test.
        caplog: Captured log records.
    """
    assert load(tmp_path, "{}").lives == 3
    assert "lives: missing, using 3" in warnings(caplog)


@pytest.mark.parametrize("value", ['"three"', "true", "2.5", "null", "[3]"])
def test_wrong_type_uses_the_default_and_warns(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, value: str
) -> None:
    """Strings, booleans, decimals, null and lists are not integers.

    Args:
        tmp_path: Temporary directory for this test.
        caplog: Captured log records.
        value: Invalid value placed in the configuration.
    """
    assert load(tmp_path, '{"lives": %s}' % value).lives == 3
    assert any(w.startswith("lives: expected an integer") and "using 3" in w
               for w in warnings(caplog))


def test_value_above_the_maximum_is_clamped(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A value above the limit becomes the limit.

    Args:
        tmp_path: Temporary directory for this test.
        caplog: Captured log records.
    """
    assert load(tmp_path, '{"lives": 50}').lives == 9
    assert "lives: 50 is above the maximum 9, using 9" in warnings(caplog)


def test_value_below_the_minimum_is_clamped(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A negative score value becomes zero.

    Args:
        tmp_path: Temporary directory for this test.
        caplog: Captured log records.
    """
    assert load(tmp_path, '{"points_per_ghost": -5}').points_per_ghost == 0
    assert ("points_per_ghost: -5 is below the minimum 0, using 0"
            in warnings(caplog))


def test_seed_zero_is_clamped_to_one(tmp_path: Path) -> None:
    """Seed 0 would mean a random maze, so it is raised to 1.

    Args:
        tmp_path: Temporary directory for this test.
    """
    assert load(tmp_path, '{"seed": 0}').seed == 1


@pytest.mark.parametrize("value", ['""', '"   "', "5", "null"])
def test_bad_highscore_filename_uses_the_default(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, value: str
) -> None:
    """An empty or non-string file name falls back to the default.

    Args:
        tmp_path: Temporary directory for this test.
        caplog: Captured log records.
        value: Invalid value placed in the configuration.
    """
    config = load(tmp_path, '{"highscore_filename": %s}' % value)
    assert config.highscore_filename == "highscores.json"
    assert any(w.startswith("highscore_filename:") for w in warnings(caplog))


def test_small_level_is_clamped_and_names_its_index(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A level below the minimum size is raised, citing the level index.

    Args:
        tmp_path: Temporary directory for this test.
        caplog: Captured log records.
    """
    levels = [{"width": 30, "height": 20}, {"width": 5, "height": 5}]
    config = load(tmp_path, json.dumps({"levels": levels}))
    assert config.levels[:2] == (LevelConfig(30, 20), LevelConfig(14, 10))
    assert "levels[1].width: 5 is below the minimum 14, using 14" in warnings(
        caplog)
    assert "levels[1].height: 5 is below the minimum 10, using 10" in warnings(
        caplog)


def test_level_missing_a_size_uses_the_default(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A level without a height gets the default height.

    Args:
        tmp_path: Temporary directory for this test.
        caplog: Captured log records.
    """
    config = load(tmp_path, '{"levels": [{"width": 30}]}')
    assert config.levels[0] == LevelConfig(30, 15)
    assert "levels[0].height: missing, using 15" in warnings(caplog)


def test_level_that_is_not_an_object_becomes_the_default(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A number in place of a level becomes a default level.

    Args:
        tmp_path: Temporary directory for this test.
        caplog: Captured log records.
    """
    config = load(tmp_path, '{"levels": [7]}')
    assert config.levels[0] == LevelConfig(21, 15)
    assert any(w.startswith("levels[0]: expected an object") for w in
               warnings(caplog))


@pytest.mark.parametrize("value", ["5", '"x"', "null", "{}"])
def test_levels_that_is_not_a_list_becomes_the_default(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, value: str
) -> None:
    """A non-list `levels` becomes ten default levels.

    Args:
        tmp_path: Temporary directory for this test.
        caplog: Captured log records.
        value: Invalid value placed in the configuration.
    """
    assert load(tmp_path, '{"levels": %s}' % value).levels == DEFAULT_LEVELS
    assert any(w.startswith("levels: expected a list") for w in
               warnings(caplog))


def test_fewer_than_ten_levels_are_completed(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Given levels are kept in order and the list is completed to ten.

    Args:
        tmp_path: Temporary directory for this test.
        caplog: Captured log records.
    """
    text = '{"levels": [{"width": 30, "height": 20}, {}, {"width": 14}]}'
    levels = load(tmp_path, text).levels
    assert len(levels) == 10
    assert levels[:3] == (
        LevelConfig(30, 20), LevelConfig(21, 15), LevelConfig(14, 15))
    assert levels[3:] == (LevelConfig(21, 15),) * 7
    assert ("levels: only 3 levels given, adding 7 default levels (21x15)"
            in warnings(caplog))


def test_empty_level_list_is_completed(tmp_path: Path) -> None:
    """An empty list is completed with ten default levels.

    Args:
        tmp_path: Temporary directory for this test.
    """
    assert load(tmp_path, '{"levels": []}').levels == DEFAULT_LEVELS


def test_ten_or_more_levels_are_kept_whole(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Twelve valid levels are used as given.

    Args:
        tmp_path: Temporary directory for this test.
        caplog: Captured log records.
    """
    levels = [{"width": 14 + i, "height": 10} for i in range(12)]
    config = load(tmp_path, json.dumps({"levels": levels}))
    assert config.levels == tuple(LevelConfig(14 + i, 10) for i in range(12))
    assert not any(w.startswith("levels") for w in warnings(caplog))


def test_unknown_key_is_ignored_with_a_warning(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """An unknown key changes nothing and is named in a warning.

    Args:
        tmp_path: Temporary directory for this test.
        caplog: Captured log records.
    """
    config = load(tmp_path, '{"difficulty": "hard", "lives": 5}')
    assert config.lives == 5
    assert "difficulty: unknown key, ignored" in warnings(caplog)
