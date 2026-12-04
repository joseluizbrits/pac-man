"""Program application: opens the window and runs the active screen."""

import random
import time
from pathlib import Path

from pacman.config import load_config
from pacman.gfx import Window
from pacman.highscore import HighscoreTable, highscore_path
from pacman.render import WINDOW_HEIGHT, WINDOW_WIDTH
from pacman.screens import MainMenu, Screen, Session

WINDOW_TITLE = "Pac-Man"
FRAME_TIME = 1 / 60


class App:
    """The frame loop: keys, time and drawing go to the active screen."""

    def __init__(self, window: Window, screen: Screen) -> None:
        """Start on a screen of an open window.

        Args:
            window: Open window to draw on and read keys from.
            screen: First screen to show.
        """
        self._window = window
        self.screen = screen

    def run(self) -> None:
        """Run frames until a screen quits or the window is closed."""
        last = time.monotonic()
        while self._read_keys():
            now = time.monotonic()
            self.screen = self.screen.update(now - last)
            last = now
            self._window.clear()
            self.screen.draw(self._window)
            self._window.present()
            time.sleep(max(0.0, FRAME_TIME - (time.monotonic() - now)))

    def _read_keys(self) -> bool:
        """Pass each key to the active screen; tell whether to go on.

        Returns:
            False when a screen quits or the window was closed, True otherwise.
        """
        for key in self._window.poll():
            screen = self.screen.press(key)
            if screen is None:
                return False
            self.screen = screen
        return not self._window.closed


def run(config_path: Path) -> None:
    """Load the settings and highscores, then open the main menu.

    Args:
        config_path: Configuration file given on the command line.

    Raises:
        ConfigError: The configuration file cannot be read or parsed.
    """
    config = load_config(config_path)
    path = highscore_path(config_path, config.highscore_filename)
    session = Session(config, random.Random(), HighscoreTable.load(path),
                      path)
    with Window(WINDOW_WIDTH, WINDOW_HEIGHT, WINDOW_TITLE) as window:
        App(window, MainMenu(session)).run()
