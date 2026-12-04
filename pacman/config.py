"""Loading and validation of the game configuration file."""

import json
import logging
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Any, NamedTuple

logger = logging.getLogger(__name__)

MIN_LEVELS = 10
DEFAULT_HIGHSCORE_FILENAME = "highscores.json"
_MISSING = object()


class ConfigError(Exception):
    """The configuration file cannot be used at all."""


class _IntRule(NamedTuple):
    """Name, default and inclusive limits of an integer setting."""

    key: str
    default: int
    low: int
    high: int


LIVES = _IntRule("lives", 3, 1, 9)
PACGUM = _IntRule("pacgum", 500, 1, 10000)
POINTS_PER_PACGUM = _IntRule("points_per_pacgum", 10, 0, 100000)
POINTS_PER_SUPER_PACGUM = _IntRule("points_per_super_pacgum", 50, 0, 100000)
POINTS_PER_GHOST = _IntRule("points_per_ghost", 200, 0, 100000)
SEED = _IntRule("seed", 42, 1, 2147483647)
LEVEL_MAX_TIME = _IntRule("level_max_time", 90, 10, 3600)
LEVEL_WIDTH = _IntRule("width", 21, 14, 40)
LEVEL_HEIGHT = _IntRule("height", 15, 10, 30)


@dataclass(frozen=True)
class LevelConfig:
    """Size of one level's maze, in maze cells."""

    width: int
    height: int


DEFAULT_LEVEL = LevelConfig(LEVEL_WIDTH.default, LEVEL_HEIGHT.default)


@dataclass(frozen=True)
class GameConfig:
    """Validated game settings."""

    highscore_filename: str
    levels: tuple[LevelConfig, ...]
    lives: int
    pacgum: int
    points_per_pacgum: int
    points_per_super_pacgum: int
    points_per_ghost: int
    seed: int
    level_max_time: int


def load_config(path: Path) -> GameConfig:
    """Load the configuration file, correcting invalid values with warnings."""
    data = read_object(path)
    _warn_unknown_keys(data)
    return GameConfig(
        highscore_filename=_read_filename(data),
        levels=_read_levels(data),
        lives=_read_int(data, LIVES),
        pacgum=_read_int(data, PACGUM),
        points_per_pacgum=_read_int(data, POINTS_PER_PACGUM),
        points_per_super_pacgum=_read_int(data, POINTS_PER_SUPER_PACGUM),
        points_per_ghost=_read_int(data, POINTS_PER_GHOST),
        seed=_read_int(data, SEED),
        level_max_time=_read_int(data, LEVEL_MAX_TIME),
    )


def read_object(path: Path) -> dict[str, Any]:
    """Read the file and return its top-level JSON object, comments removed."""
    try:
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as exc:
        raise ConfigError(f"cannot read {path}: {exc}") from exc
    try:
        data = json.loads(strip_comments(text))
    except json.JSONDecodeError as exc:
        raise ConfigError(f"{path}: invalid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigError(f"{path}: the configuration must be a JSON object")
    return data


def strip_comments(text: str) -> str:
    """Blank out comments outside strings, keeping every line break."""
    out: list[str] = []
    in_string = False
    i = 0
    while i < len(text):
        char = text[i]
        if in_string and char == "\\":
            out.append(text[i:i + 2])
            i += 2
            continue
        if char == '"':
            in_string = not in_string
        elif not in_string and _starts_comment(text, i):
            end = _comment_end(text, i)
            out.append(_blank(text[i:end]))
            i = end
            continue
        out.append(char)
        i += 1
    return "".join(out)


def _starts_comment(text: str, index: int) -> bool:
    """Tell whether a comment opens at index."""
    return text[index] == "#" or text.startswith(("//", "/*"), index)


def _comment_end(text: str, start: int) -> int:
    """Return the index just past the comment that opens at start."""
    if text.startswith("/*", start):
        close = text.find("*/", start + 2)
        if close < 0:
            line = text.count("\n", 0, start) + 1
            raise ConfigError(f"unterminated /* comment opened on line {line}")
        return close + 2
    newline = text.find("\n", start)
    return len(text) if newline < 0 else newline


def _blank(chunk: str) -> str:
    """Replace every character of chunk with a space, except line breaks."""
    return "".join(c if c in "\r\n" else " " for c in chunk)


def _warn_unknown_keys(data: dict[str, Any]) -> None:
    """Warn about every top-level key the game does not use."""
    known = {field.name for field in fields(GameConfig)}
    for key in data:
        if key not in known:
            logger.warning("%s: unknown key, ignored", key)


def _warn_unusable(
    name: str, value: object, expected: str, using: str
) -> None:
    """Warn that a setting is missing or has the wrong type."""
    if value is _MISSING:
        logger.warning("%s: missing, using %s", name, using)
    else:
        logger.warning(
            "%s: expected %s, got %r, using %s", name, expected, value, using
        )


def _read_int(data: dict[str, Any], rule: _IntRule, where: str = "") -> int:
    """Read an integer setting, falling back or clamping with a warning."""
    name = f"{where}{rule.key}"
    value = data.get(rule.key, _MISSING)
    if not isinstance(value, int) or isinstance(value, bool):
        _warn_unusable(name, value, "an integer", str(rule.default))
        return rule.default
    clamped = min(max(value, rule.low), rule.high)
    if clamped != value:
        side = "above" if value > rule.high else "below"
        limit = "maximum" if value > rule.high else "minimum"
        logger.warning(
            "%s: %d is %s the %s %d, using %d",
            name, value, side, limit, clamped, clamped,
        )
    return clamped


def _read_filename(data: dict[str, Any]) -> str:
    """Read the highscore file name, falling back to the default."""
    value = data.get("highscore_filename", _MISSING)
    if not isinstance(value, str) or not value.strip():
        _warn_unusable(
            "highscore_filename", value, "a non-empty string",
            DEFAULT_HIGHSCORE_FILENAME,
        )
        return DEFAULT_HIGHSCORE_FILENAME
    return value


def _read_levels(data: dict[str, Any]) -> tuple[LevelConfig, ...]:
    """Read the level list and complete it up to the minimum level count."""
    raw = data.get("levels", _MISSING)
    if not isinstance(raw, list):
        _warn_unusable(
            "levels", raw, "a list", f"{MIN_LEVELS} default levels"
        )
        return (DEFAULT_LEVEL,) * MIN_LEVELS
    levels = tuple(_read_level(item, i) for i, item in enumerate(raw))
    missing = MIN_LEVELS - len(levels)
    if missing > 0:
        logger.warning(
            "levels: only %d levels given, adding %d default levels (%dx%d)",
            len(levels), missing, DEFAULT_LEVEL.width, DEFAULT_LEVEL.height,
        )
        levels += (DEFAULT_LEVEL,) * missing
    return levels


def _read_level(item: object, index: int) -> LevelConfig:
    """Read one level, falling back to the default size where invalid."""
    where = f"levels[{index}]"
    if not isinstance(item, dict):
        size = f"{DEFAULT_LEVEL.width}x{DEFAULT_LEVEL.height}"
        _warn_unusable(where, item, "an object", size)
        return DEFAULT_LEVEL
    return LevelConfig(
        width=_read_int(item, LEVEL_WIDTH, f"{where}."),
        height=_read_int(item, LEVEL_HEIGHT, f"{where}."),
    )
