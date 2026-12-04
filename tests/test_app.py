"""Tests for the game loop pieces (SDL dummy video driver)."""

import dataclasses
import time
from collections.abc import Iterator
from pathlib import Path

import pygame
import pytest

from pacman import app
from pacman.config import GameConfig, LevelConfig
from pacman.gfx import Window
from pacman.level import Level
from pacman.maze import Grid
from pacman.player import Direction, Player
from pacman.render import WINDOW_HEIGHT, WINDOW_WIDTH

CONFIG = GameConfig(
    highscore_filename="highscores.json",
    levels=(LevelConfig(21, 15),) * 10,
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
    """Open a dummy-driver window the size of the game window."""
    with Window(WINDOW_WIDTH, WINDOW_HEIGHT, "test") as opened:
        yield opened


def make_level(grid: Grid, ghosts: bool = False) -> Level:
    """Build a level on a grid, without ghosts unless asked."""
    config = dataclasses.replace(CONFIG)
    level = Level(grid, Player(config.lives, grid.spawn), config, 7)
    if not ghosts:
        level.ghosts.clear()
    return level


def press(key: int) -> None:
    """Queue a key press event."""
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=key))


def test_same_real_time_gives_the_same_steps() -> None:
    """One second of real time gives the same steps at 30 and 120 fps."""
    counts = []
    for fps in (30, 120):
        stepper = app.FixedStep(app.STEP, app.MAX_FRAME)
        counts.append(sum(stepper.advance(1 / fps) for _ in range(fps)))
    assert abs(counts[0] - counts[1]) <= 1
    assert abs(counts[0] - 120) <= 1


def test_long_stall_is_capped() -> None:
    """A three second stall advances at most a quarter of a second."""
    steps = app.FixedStep(app.STEP, app.MAX_FRAME).advance(3.0)
    assert steps * app.STEP <= 0.25 + 1e-9


@pytest.mark.parametrize(
    ("key", "direction"),
    [("left", Direction.LEFT), ("up", Direction.UP), ("w", Direction.UP),
     ("a", Direction.LEFT), ("s", Direction.DOWN), ("d", Direction.RIGHT),
     ("z", Direction.UP), ("q", Direction.LEFT)],
)
def test_keys_map_to_directions(key: str, direction: Direction) -> None:
    """Arrows, WASD and ZQSD all steer the player."""
    assert app.KEY_DIRECTIONS[key] is direction


def test_unmapped_key_changes_nothing(
    window: Window, wide_grid: Grid
) -> None:
    """A key outside the controls leaves the player alone."""
    level = make_level(wide_grid)
    press(pygame.K_x)
    assert not app._quit_requested(window, level)
    assert level.player.queued is None


def test_arrow_key_steers_the_player(window: Window, wide_grid: Grid) -> None:
    """The left arrow queues the left direction."""
    level = make_level(wide_grid)
    press(pygame.K_LEFT)
    assert not app._quit_requested(window, level)
    assert level.player.queued is Direction.LEFT


def test_escape_requests_quit(window: Window, wide_grid: Grid) -> None:
    """Esc asks the loop to stop."""
    press(pygame.K_ESCAPE)
    assert app._quit_requested(window, make_level(wide_grid))


def test_closing_the_window_requests_quit(
    window: Window, wide_grid: Grid
) -> None:
    """The close event asks the loop to stop."""
    pygame.event.post(pygame.event.Event(pygame.QUIT))
    assert app._quit_requested(window, make_level(wide_grid))


def test_play_returns_when_escape_is_pressed(
    window: Window, wide_grid: Grid
) -> None:
    """The loop runs a frame and ends on Esc."""
    press(pygame.K_ESCAPE)
    app._play(window, make_level(wide_grid), 90)


def test_play_returns_when_the_window_is_closed(
    window: Window, wide_grid: Grid
) -> None:
    """The loop ends on the close event."""
    pygame.event.post(pygame.event.Event(pygame.QUIT))
    app._play(window, make_level(wide_grid), 90)


def test_step_level_moves_the_player(wide_grid: Grid) -> None:
    """Steps advance time and the player."""
    level = make_level(wide_grid)
    level.steer(Direction.LEFT)
    app._step_level(level, 30)
    assert level.elapsed == pytest.approx(30 * app.STEP)
    assert level.player.tile != wide_grid.spawn


def test_cleared_level_stops_advancing(wide_grid: Grid) -> None:
    """Once cleared, further steps change nothing."""
    level = make_level(wide_grid)
    level.pellets.pacgums.clear()
    level.pellets.super_pacgums.clear()
    app._step_level(level, 50)
    assert level.cleared and level.elapsed == 0.0


def test_last_pellet_stops_player_and_time(wide_grid: Grid) -> None:
    """Eating the last pellet freezes the player and the clock."""
    level = make_level(wide_grid)
    level.pellets.pacgums = {(4, 1)}
    level.pellets.super_pacgums.clear()
    level.steer(Direction.LEFT)
    app._step_level(level, 200)
    assert level.cleared
    frozen = (level.elapsed, level.player.position)
    app._step_level(level, 200)
    assert (level.elapsed, level.player.position) == frozen


def test_run_stops_on_a_missing_display(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With no usable video driver, run raises pygame.error for the CLI."""
    config = tmp_path / "config.json"
    config.write_text("{}")
    monkeypatch.setenv("SDL_VIDEODRIVER", "no-such-driver")
    with pytest.raises(pygame.error):
        app.run(config)


def test_play_draws_a_frame_before_stopping(
    window: Window, wide_grid: Grid, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A frame with the maze and HUD is on screen when Esc ends the loop."""
    monkeypatch.setattr(time, "sleep", lambda _: press(pygame.K_ESCAPE))
    app._play(window, make_level(wide_grid), 90)
    assert window._screen is not None
    assert any(window._screen.get_at((x, 20)).r > 0 for x in range(16, 400))
    middle = window._screen.get_at((WINDOW_WIDTH // 2, 300))
    assert (middle.r, middle.g, middle.b) != (0, 0, 0)


def test_last_life_stops_everything(wide_grid: Grid) -> None:
    """Once the last life is lost, steps no longer change the level."""
    level = make_level(wide_grid, ghosts=True)
    level.player.lives = 1
    level.ghosts[0].tile = level.player.tile
    app._step_level(level, 10)
    assert level.over
    frozen = (level.elapsed, level.player.position,
              [g.position for g in level.ghosts])
    app._step_level(level, 200)
    assert (level.elapsed, level.player.position,
            [g.position for g in level.ghosts]) == frozen


def test_play_shows_the_game_over_message(
    window: Window, wide_grid: Grid, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A level without lives is drawn with the game over message."""
    level = make_level(wide_grid)
    level.player.lives = 0
    monkeypatch.setattr(time, "sleep", lambda _: press(pygame.K_ESCAPE))
    app._play(window, level, 90)
    assert window._screen is not None
    row = WINDOW_HEIGHT // 2
    assert any(window._screen.get_at((x, row)).r > 200
               for x in range(400, 620))
