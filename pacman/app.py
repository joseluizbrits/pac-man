"""Game application: opens the window and runs the game loop."""

import time
from pathlib import Path

from pacman.config import load_config
from pacman.gfx import Window
from pacman.level import Level
from pacman.maze import generate_grid
from pacman.player import Direction, Player
from pacman.render import (
    WINDOW_HEIGHT,
    WINDOW_WIDTH,
    Hud,
    Renderer,
)

WINDOW_TITLE = "Pac-Man"
STEP = 1 / 120
MAX_FRAME = 0.25
FRAME_TIME = 1 / 60
FIRST_LEVEL = 1
KEY_DIRECTIONS = {
    "up": Direction.UP, "w": Direction.UP, "z": Direction.UP,
    "left": Direction.LEFT, "a": Direction.LEFT, "q": Direction.LEFT,
    "down": Direction.DOWN, "s": Direction.DOWN,
    "right": Direction.RIGHT, "d": Direction.RIGHT,
}


class FixedStep:
    """Turns real elapsed time into a whole number of fixed game steps."""

    def __init__(self, step: float, max_frame: float) -> None:
        """Set the step length and the longest frame time that counts."""
        self._step = step
        self._max_frame = max_frame
        self._pending = 0.0

    def advance(self, elapsed: float) -> int:
        """Add elapsed seconds and return how many steps are now due."""
        self._pending += min(elapsed, self._max_frame)
        count = int(self._pending / self._step)
        self._pending -= count * self._step
        return count


def run(config_path: Path) -> None:
    """Start the game using the given configuration file."""
    config = load_config(config_path)
    grid = generate_grid(config.levels[0], config.seed)
    level = Level(grid, Player(config.lives, grid.spawn), config, config.seed)
    with Window(WINDOW_WIDTH, WINDOW_HEIGHT, WINDOW_TITLE) as window:
        _play(window, level, config.level_max_time)


def _play(window: Window, level: Level, time_limit: float) -> None:
    """Run the frame loop until the window is closed or Esc is pressed."""
    renderer = Renderer(window, level.grid)
    hud = Hud(window)
    stepper = FixedStep(STEP, MAX_FRAME)
    last = time.monotonic()
    while not _quit_requested(window, level):
        now = time.monotonic()
        _step_level(level, stepper.advance(now - last))
        last = now
        window.clear()
        renderer.draw(level)
        hud.draw(level.player.score, level.player.lives, FIRST_LEVEL,
                 level.remaining_time(time_limit))
        if level.cleared:
            hud.draw_cleared()
        elif level.over:
            hud.draw_game_over()
        window.present()
        time.sleep(max(0.0, FRAME_TIME - (time.monotonic() - now)))


def _quit_requested(window: Window, level: Level) -> bool:
    """Read the keyboard, steering the level; tell whether to stop."""
    keys = window.poll()
    for key in keys:
        direction = KEY_DIRECTIONS.get(key)
        if direction is not None:
            level.steer(direction)
    return window.closed or "escape" in keys


def _step_level(level: Level, steps: int) -> None:
    """Advance the level by fixed steps, until it is cleared or lost."""
    for _ in range(steps):
        if level.cleared or level.over:
            return
        level.update(STEP)
