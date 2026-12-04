"""The persistent top ten: validation, ordering and safe file handling."""

import json
import logging
import os
import re
import tempfile
from pathlib import Path
from typing import Any, NamedTuple, TypeGuard

logger = logging.getLogger(__name__)

MAX_ENTRIES = 10
MAX_NAME = 10
_NAME = re.compile(rf"[A-Za-z0-9 ]{{1,{MAX_NAME}}}")


class Entry(NamedTuple):
    """One line of the table."""

    name: str
    score: int


def clean_name(text: str) -> str | None:
    """Return the name without outer spaces, or None if it is not valid."""
    name = text.strip(" ")
    return name if _NAME.fullmatch(name) else None


def valid_score(value: object) -> TypeGuard[int]:
    """Tell whether a value is a non-negative integer (not a boolean)."""
    return isinstance(value, int) and not isinstance(value, bool) \
        and value >= 0


def highscore_path(config_path: Path, filename: str) -> Path:
    """Place a relative file name next to the configuration file."""
    return config_path.parent / filename


class HighscoreTable:
    """The best scores, highest first, at most MAX_ENTRIES of them."""

    def __init__(self, entries: list[Entry] | None = None) -> None:
        """Start from entries already valid, keeping the best ones."""
        ranked = sorted(entries or [], key=lambda e: -e.score)
        self._entries = ranked[:MAX_ENTRIES]

    @property
    def entries(self) -> tuple[Entry, ...]:
        """Return the entries, highest score first."""
        return tuple(self._entries)

    def qualifies(self, score: int) -> bool:
        """Tell whether a score would enter the table."""
        return (len(self._entries) < MAX_ENTRIES
                or score > self._entries[-1].score)

    def add(self, name: str, score: int) -> bool:
        """Insert a score below equal ones; tell whether it got in.

        Raises ValueError for an invalid name or score.
        """
        cleaned = clean_name(name)
        if cleaned is None or not valid_score(score):
            raise ValueError(f"invalid highscore: {name!r}, {score!r}")
        if not self.qualifies(score):
            return False
        spot = sum(1 for entry in self._entries if entry.score >= score)
        self._entries.insert(spot, Entry(cleaned, score))
        del self._entries[MAX_ENTRIES:]
        return True

    @classmethod
    def load(cls, path: Path) -> "HighscoreTable":
        """Read a table, falling back to an empty or trimmed one."""
        try:
            with path.open(encoding="utf-8") as file:
                data = json.load(file)
        except FileNotFoundError:
            return cls()
        except (OSError, ValueError) as exc:
            logger.warning("%s: cannot read highscores (%s), starting empty",
                           path, exc)
            return cls()
        items = data.get("highscores") if isinstance(data, dict) else None
        if not isinstance(items, list):
            logger.warning("%s: expected an object with a 'highscores' list,"
                           " starting empty", path)
            return cls()
        entries = [e for i, item in enumerate(items)
                   if (e := _read_entry(path, i, item)) is not None]
        return cls(entries)

    def save(self, path: Path) -> None:
        """Replace the file in one step; warn instead of failing."""
        text = json.dumps(
            {"highscores": [e._asdict() for e in self._entries]}, indent=2)
        temp: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                "w", encoding="utf-8", dir=path.parent, delete=False,
                prefix=path.name, suffix=".tmp",
            ) as file:
                temp = Path(file.name)
                file.write(text)
                file.flush()
                os.fsync(file.fileno())
            os.replace(temp, path)
        except OSError as exc:
            logger.warning("%s: cannot save highscores (%s)", path, exc)
            if temp is not None:
                temp.unlink(missing_ok=True)


def _read_entry(path: Path, index: int, item: Any) -> Entry | None:
    """Turn one stored item into an Entry, or warn and return None."""
    name = item.get("name") if isinstance(item, dict) else None
    score = item.get("score") if isinstance(item, dict) else None
    cleaned = clean_name(name) if isinstance(name, str) else None
    if cleaned is None or not valid_score(score):
        logger.warning("%s: entry %d: invalid name or score, ignored",
                       path, index)
        return None
    return Entry(cleaned, score)
