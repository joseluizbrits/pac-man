"""Game application: opens the window and runs the game loop."""

import random
import time
from pathlib import Path

from pacman.config import load_config
from pacman.gfx import Window
from pacman.game import Game, Phase
from pacman.player import Direction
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
    game = Game(load_config(config_path), random.Random())
    with Window(WINDOW_WIDTH, WINDOW_HEIGHT, WINDOW_TITLE) as window:
        _play(window, game)


def _play(window: Window, game: Game) -> None:
    """Run the frame loop until the window is closed or Esc is pressed."""
    hud = Hud(window)
    stepper = FixedStep(STEP, MAX_FRAME)
    drawn = game.level
    renderer = Renderer(window, drawn.grid)
    last = time.monotonic()
    while not _quit_requested(window, game):
        now = time.monotonic()
        _step_game(game, stepper.advance(now - last))
        last = now
        if game.level is not drawn:
            drawn = game.level
            renderer = Renderer(window, drawn.grid)
        window.clear()
        renderer.draw(drawn)
        hud.draw(game.player.score, game.player.lives, game.number,
                 drawn.remaining_time)
        _draw_message(hud, game.phase)
        window.present()
        time.sleep(max(0.0, FRAME_TIME - (time.monotonic() - now)))


def _draw_message(hud: Hud, phase: Phase) -> None:
    """Write the message of a phase over the maze, if it has one."""
    if phase is Phase.CLEARED:
        hud.draw_cleared()
    elif phase is Phase.WON:
        hud.draw_victory()
    elif phase is Phase.LOST:
        hud.draw_game_over()


def _quit_requested(window: Window, game: Game) -> bool:
    """Read the keyboard, steering the game; tell whether to stop."""
    keys = window.poll()
    for key in keys:
        direction = KEY_DIRECTIONS.get(key)
        if direction is not None:
            game.steer(direction)
    return window.closed or "escape" in keys


def _step_game(game: Game, steps: int) -> None:
    """Advance the game by fixed steps, until it is won or lost."""
    for _ in range(steps):
        if game.finished:
            return
        game.update(STEP)
