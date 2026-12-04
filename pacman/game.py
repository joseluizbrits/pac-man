"""A whole game: the sequence of levels, with score and lives carried over."""

import random
from enum import Enum

from pacman.cheats import Cheats
from pacman.config import LIVES, SEED, GameConfig
from pacman.level import Level
from pacman.maze import generate_grid
from pacman.player import PLAYER_SPEED, Direction, Player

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
        """Start level 1 with the configured seed.

        Args:
            config: Validated game settings.
            rng: Source of the seeds of the levels after the first.
        """
        self._config = config
        self._rng = rng
        self.player = Player(config.lives, (0, 0))
        self.cheats = Cheats()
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
        """Pass a requested direction to the level, only while playing.

        Args:
            direction: Direction the player asked for.
        """
        if self.phase is Phase.PLAYING:
            self.level.steer(direction)

    def toggle_cheats(self) -> None:
        """Turn cheat mode on, or off with every effect."""
        self.cheats.toggle()
        self._apply_speed()

    def toggle_invincible(self) -> None:
        """Turn invincibility on or off."""
        self.cheats.invincible = not self.cheats.invincible

    def toggle_frozen(self) -> None:
        """Turn the ghost freeze on or off."""
        self.cheats.frozen = not self.cheats.frozen

    def toggle_fast(self) -> None:
        """Turn the double player speed on or off."""
        self.cheats.fast = not self.cheats.fast
        self._apply_speed()

    def add_life(self) -> None:
        """Give the player a life, up to the most the settings allow."""
        self.player.lives = min(self.player.lives + 1, LIVES.high)

    def skip_level(self) -> None:
        """Clear the level at once, with no points for what is left."""
        if self.phase is Phase.PLAYING:
            self.level.pellets.pacgums.clear()
            self.level.pellets.super_pacgums.clear()
            self._check_level()

    def update(self, dt: float) -> None:
        """Advance the level, or count down to the next one.

        Args:
            dt: Time elapsed since the last update, in seconds.
        """
        if self.phase is Phase.PLAYING:
            self.level.update(dt)
            self._check_level()
        elif self.phase is Phase.CLEARED:
            self._wait -= dt
            if self._wait <= 0:
                self._start(self._rng.randint(SEED.low, SEED.high))

    def _apply_speed(self) -> None:
        """Give the player normal or double speed to match the cheats."""
        self.player.speed = PLAYER_SPEED * (2 if self.cheats.fast else 1)

    def _check_level(self) -> None:
        """Move to the phase the level has led to, if any."""
        if self.level.over:
            self.phase = Phase.LOST
        elif self.level.cleared:
            last = self.number == len(self._config.levels)
            self.phase = Phase.WON if last else Phase.CLEARED
            self._wait = CLEAR_DELAY

    def _start(self, seed: int) -> None:
        """Build the next level's maze and begin playing it.

        Args:
            seed: Seed of the new level's maze.
        """
        self.number += 1
        self.seed = seed
        grid = generate_grid(self._config.levels[self.number - 1], seed)
        self.level = Level(grid, self.player, self._config, seed,
                           self.cheats)
        self.phase = Phase.PLAYING
