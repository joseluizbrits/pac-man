"""Tests for the game loop pieces (SDL dummy video driver)."""

import random
import time
from collections.abc import Iterator
from pathlib import Path

import pygame
import pytest

from pacman import app
from pacman.config import GameConfig, LevelConfig
from pacman.gfx import Window
from pacman.game import CLEAR_DELAY, Game, Phase
from pacman.level import Level
from pacman.maze import Grid
from pacman.player import Direction
from pacman.render import WINDOW_HEIGHT, WINDOW_WIDTH, Renderer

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
    """Open a dummy-driver window the size of the game window."""
    with Window(WINDOW_WIDTH, WINDOW_HEIGHT, "test") as opened:
        yield opened


def make_game(grid: Grid, ghosts: bool = False) -> Game:
    """Build a game whose first level is played on a test grid."""
    game = Game(CONFIG, random.Random(0))
    game.level = Level(grid, game.player, CONFIG, 7)
    if not ghosts:
        game.level.ghosts.clear()
    return game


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
    game = make_game(wide_grid)
    press(pygame.K_x)
    assert not app._quit_requested(window, game)
    assert game.player.queued is None


def test_arrow_key_steers_the_player(window: Window, wide_grid: Grid) -> None:
    """The left arrow queues the left direction."""
    game = make_game(wide_grid)
    press(pygame.K_LEFT)
    assert not app._quit_requested(window, game)
    assert game.player.queued is Direction.LEFT


def test_escape_requests_quit(window: Window, wide_grid: Grid) -> None:
    """Esc asks the loop to stop."""
    press(pygame.K_ESCAPE)
    assert app._quit_requested(window, make_game(wide_grid))


def test_closing_the_window_requests_quit(
    window: Window, wide_grid: Grid
) -> None:
    """The close event asks the loop to stop."""
    pygame.event.post(pygame.event.Event(pygame.QUIT))
    assert app._quit_requested(window, make_game(wide_grid))


def test_play_returns_when_escape_is_pressed(
    window: Window, wide_grid: Grid
) -> None:
    """The loop runs a frame and ends on Esc."""
    press(pygame.K_ESCAPE)
    app._play(window, make_game(wide_grid))


def test_play_returns_when_the_window_is_closed(
    window: Window, wide_grid: Grid
) -> None:
    """The loop ends on the close event."""
    pygame.event.post(pygame.event.Event(pygame.QUIT))
    app._play(window, make_game(wide_grid))


def test_step_game_moves_the_player(wide_grid: Grid) -> None:
    """Steps advance time and the player."""
    game = make_game(wide_grid)
    game.steer(Direction.LEFT)
    app._step_game(game, 30)
    assert game.level.elapsed == pytest.approx(30 * app.STEP)
    assert game.player.tile != wide_grid.spawn


def test_won_game_stops_advancing(wide_grid: Grid) -> None:
    """Once the last level is cleared, further steps change nothing."""
    game = make_game(wide_grid)
    game.number = len(CONFIG.levels)
    game.level.pellets.pacgums = {(4, 1)}
    game.level.pellets.super_pacgums.clear()
    game.steer(Direction.LEFT)
    app._step_game(game, 200)
    assert game.phase is Phase.WON
    frozen = (game.level.elapsed, game.player.position)
    app._step_game(game, 200)
    assert (game.level.elapsed, game.player.position) == frozen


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
    app._play(window, make_game(wide_grid))
    assert window._screen is not None
    assert any(window._screen.get_at((x, 20)).r > 0 for x in range(16, 400))
    middle = window._screen.get_at((WINDOW_WIDTH // 2, 300))
    assert (middle.r, middle.g, middle.b) != (0, 0, 0)


def test_last_life_stops_everything(wide_grid: Grid) -> None:
    """Once the last life is lost, steps no longer change the level."""
    game = make_game(wide_grid, ghosts=True)
    game.player.lives = 1
    game.level.ghosts[0].tile = game.player.tile
    app._step_game(game, 10)
    assert game.phase is Phase.LOST
    ghosts = game.level.ghosts
    frozen = (game.level.elapsed, game.player.position,
              [g.position for g in ghosts])
    app._step_game(game, 200)
    assert (game.level.elapsed, game.player.position,
            [g.position for g in ghosts]) == frozen


def middle_is_lit(window: Window) -> bool:
    """Tell whether a message was drawn across the middle of the window."""
    assert window._screen is not None
    row = WINDOW_HEIGHT // 2
    return any(window._screen.get_at((x, row)).r > 200
               for x in range(400, 620))


def play_one_frame(
    window: Window, game: Game, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Run the loop for a single frame, ended by Esc."""
    monkeypatch.setattr(time, "sleep", lambda _: press(pygame.K_ESCAPE))
    app._play(window, game)


def test_play_shows_the_game_over_message(
    window: Window, wide_grid: Grid, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A lost game is drawn with the game over message."""
    game = make_game(wide_grid)
    game.player.lives = 0
    game.update(0.01)
    play_one_frame(window, game, monkeypatch)
    assert middle_is_lit(window)


def test_play_shows_the_victory_message(
    window: Window, wide_grid: Grid, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A won game is drawn with a message over the maze."""
    game = make_game(wide_grid)
    game.number = len(CONFIG.levels)
    game.phase = Phase.WON
    play_one_frame(window, game, monkeypatch)
    assert middle_is_lit(window)


def test_play_shows_the_level_cleared_message(
    window: Window, wide_grid: Grid, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The cleared message shows during the pause, then play resumes."""
    game = make_game(wide_grid)
    game.phase = Phase.CLEARED
    play_one_frame(window, game, monkeypatch)
    assert middle_is_lit(window)
    game.update(CLEAR_DELAY)
    assert game.number == 2 and game.phase is Phase.PLAYING


def test_play_redraws_the_maze_for_a_new_level(
    window: Window, wide_grid: Grid, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A level change during the loop builds a renderer for the new grid."""
    game = make_game(wide_grid)
    game.phase = Phase.CLEARED
    game._wait = 0.0
    seen: list[Grid] = []
    original = Renderer

    def spy(win: Window, grid: Grid) -> object:
        """Record each grid a renderer is built for."""
        seen.append(grid)
        return original(win, grid)

    monkeypatch.setattr(app, "Renderer", spy)
    monkeypatch.setattr(app, "_step_game",
                        lambda g, _: g.update(CLEAR_DELAY))
    play_one_frame(window, game, monkeypatch)
    assert len(seen) == 2 and seen[0] is wide_grid and seen[1] is not wide_grid
