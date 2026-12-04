"""A whole game: the sequence of levels, with score and lives carried over."""

import random
from enum import Enum

from pacman.config import SEED, GameConfig
from pacman.level import Level
from pacman.maze import generate_grid
from pacman.player import Direction, Player

CLEAR_DELAY = 2.0


class Phase(Enum):
    """Where the game is: playing, between levels, or finished."""

    PLAYING = "playing"
    CLEARED = "cleared"
    WON = "won"
    LOST = "lost"


class Game:
    """The levels of one game, played in order by a single player."""

    def __init__(self, config: GameConfig, rng: random.Random) -> None:
        """Start level 1 with the configured seed."""
        self._config = config
        self._rng = rng
        self.player = Player(config.lives, (0, 0))
        self.phase = Phase.PLAYING
        self.number = 0
        self.seed = config.seed
        self._wait = 0.0
        self._start(config.seed)

    @property
    def finished(self) -> bool:
        """Tell whether the game is won or lost."""
        return self.phase in (Phase.WON, Phase.LOST)

    def steer(self, direction: Direction) -> None:
        """Pass a requested direction to the level, only while playing."""
        if self.phase is Phase.PLAYING:
            self.level.steer(direction)

    def update(self, dt: float) -> None:
        """Advance the level, or count down to the next one."""
        if self.phase is Phase.PLAYING:
            self.level.update(dt)
            self._check_level()
        elif self.phase is Phase.CLEARED:
            self._wait -= dt
            if self._wait <= 0:
                self._start(self._rng.randint(SEED.low, SEED.high))

    def _check_level(self) -> None:
        """Move to the phase the level has led to, if any."""
        if self.level.over:
            self.phase = Phase.LOST
        elif self.level.cleared:
            last = self.number == len(self._config.levels)
            self.phase = Phase.WON if last else Phase.CLEARED
            self._wait = CLEAR_DELAY

    def _start(self, seed: int) -> None:
        """Build the next level's maze and begin playing it."""
        self.number += 1
        self.seed = seed
        grid = generate_grid(self._config.levels[self.number - 1], seed)
        self.level = Level(grid, self.player, self._config, seed)
        self.phase = Phase.PLAYING
