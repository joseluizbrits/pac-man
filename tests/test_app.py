"""Tests for the frame loop and program start (SDL dummy video driver)."""

import json
import random
import time
from collections.abc import Callable, Iterator
from pathlib import Path

import pygame
import pytest

from pacman import app
from pacman.config import GameConfig, LevelConfig
from pacman.gfx import Window
from pacman.highscore import Entry, HighscoreTable
from pacman.render import WINDOW_HEIGHT, WINDOW_WIDTH
from pacman.screens import MainMenu, PauseScreen, PlayScreen, Session

CONFIG = GameConfig(
    highscore_filename="highscores.json",
    levels=(LevelConfig(14, 10),) * 10,
    lives=3,
    pacgum=500,
    points_per_pacgum=10,
    points_per_super_pacgum=50,
    points_per_ghost=200,
    seed=42,
    level_max_time=90,
)


@pytest.fixture
def window() -> Iterator[Window]:
    """Open a dummy-driver window the size of the game window.

    Yields:
        The open window, closed after the test.
    """
    with Window(WINDOW_WIDTH, WINDOW_HEIGHT, "test") as opened:
        yield opened


@pytest.fixture
def session(tmp_path: Path) -> Session:
    """Return a session with an empty table saved under tmp_path.

    Args:
        tmp_path: Temporary directory for this test.

    Returns:
        The session.
    """
    return Session(CONFIG, random.Random(0), HighscoreTable(),
                   tmp_path / "highscores.json")


def press(key: int) -> None:
    """Queue a key press event.

    Args:
        key: pygame key code.
    """
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=key))


def close() -> None:
    """Queue a request to close the window."""
    pygame.event.post(pygame.event.Event(pygame.QUIT))


def frames(monkeypatch: pytest.MonkeyPatch,
           *between: Callable[[], None]) -> None:
    """Run each action after one frame, then close the window.

    Args:
        monkeypatch: Pytest helper that patches attributes for this test.
        *between: Actions to run, one after each frame.
    """
    actions = [*between, close]
    monkeypatch.setattr(time, "sleep", lambda _: actions.pop(0)())


def test_start_shows_the_main_menu(
    window: Window, session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Start: the first frame is the main menu, title in yellow.

    Args:
        window: Open test window.
        session: Session with an empty highscore table.
        monkeypatch: Pytest helper that patches attributes for this test.
    """
    loop = app.App(window, MainMenu(session))
    frames(monkeypatch)
    loop.run()
    assert isinstance(loop.screen, MainMenu)
    assert window._screen is not None
    assert any(window._screen.get_at((x, y)).g > 200
               for x in range(260, 340) for y in range(150, 170))


def test_close_the_window_in_a_game(
    window: Window, session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Close the window: the loop ends in the middle of a game.

    Args:
        window: Open test window.
        session: Session with an empty highscore table.
        monkeypatch: Pytest helper that patches attributes for this test.
    """
    loop = app.App(window, MainMenu(session))
    frames(monkeypatch, lambda: press(pygame.K_RETURN))
    loop.run()
    assert isinstance(loop.screen, PlayScreen)
    assert not session.path.exists()


def test_escape_in_a_game_pauses(
    window: Window, session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Escape key in a game: the pause menu, and the loop goes on.

    Args:
        window: Open test window.
        session: Session with an empty highscore table.
        monkeypatch: Pytest helper that patches attributes for this test.
    """
    loop = app.App(window, MainMenu(session))
    frames(monkeypatch, lambda: press(pygame.K_RETURN),
           lambda: press(pygame.K_ESCAPE), lambda: None)
    loop.run()
    assert isinstance(loop.screen, PauseScreen)


def test_exit_from_the_menu_ends_the_loop(
    window: Window, session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Esc on the main menu ends the loop before the window closes.

    Args:
        window: Open test window.
        session: Session with an empty highscore table.
        monkeypatch: Pytest helper that patches attributes for this test.
    """
    loop = app.App(window, MainMenu(session))
    press(pygame.K_ESCAPE)
    monkeypatch.setattr(time, "sleep", lambda _: pytest.fail("no frame"))
    loop.run()


def test_run_reads_earlier_scores(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Scores from an earlier run: the menu's table holds them.

    Args:
        tmp_path: Temporary directory for this test.
        monkeypatch: Pytest helper that patches attributes for this test.
    """
    config = tmp_path / "config.json"
    config.write_text("{}")
    (tmp_path / "highscores.json").write_text(
        json.dumps({"highscores": [{"name": "ANA", "score": 4200}]}))
    seen: list[app.App] = []
    monkeypatch.setattr(app.App, "run", lambda self: seen.append(self))
    app.run(config)
    menu = seen[0].screen
    assert isinstance(menu, MainMenu)
    assert menu._session.table.entries == (Entry("ANA", 4200),)


def test_saved_at_the_end_of_a_game(
    window: Window, session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Saved at the end of a game: the file has the name after closing.

    Args:
        window: Open test window.
        session: Session with an empty highscore table.
        monkeypatch: Pytest helper that patches attributes for this test.
    """
    play = MainMenu(session).press("return")
    assert isinstance(play, PlayScreen)
    play.game.player.score = 1300
    play.game.player.lives = 0
    play.game.update(0.01)
    loop = app.App(window, play)

    def type_name() -> None:
        """Type BOB and confirm it."""
        for key in (pygame.K_b, pygame.K_o, pygame.K_b, pygame.K_RETURN):
            press(key)

    monkeypatch.setattr(time, "monotonic", iter(range(1000)).__next__)
    frames(monkeypatch, lambda: None, lambda: None, type_name, lambda: None)
    loop.run()
    assert isinstance(loop.screen, MainMenu)
    stored = HighscoreTable.load(session.path).entries
    assert stored == (Entry("BOB", 1300),)


def test_run_stops_on_a_missing_display(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With no usable video driver, run raises pygame.error for the CLI.

    Args:
        tmp_path: Temporary directory for this test.
        monkeypatch: Pytest helper that patches attributes for this test.
    """
    config = tmp_path / "config.json"
    config.write_text("{}")
    monkeypatch.setenv("SDL_VIDEODRIVER", "no-such-driver")
    with pytest.raises(pygame.error):
        app.run(config)
