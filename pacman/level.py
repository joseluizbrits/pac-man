"""Level state: pellets on the maze and the player eating them."""

import random
from enum import Enum

from pacman.config import GameConfig
from pacman.maze import Grid, Position
from pacman.player import Direction, Player


class Pellet(Enum):
    """The kinds of pellet a tile can hold."""

    PACGUM = "pacgum"
    SUPER_PACGUM = "super_pacgum"


class Pellets:
    """The pacgums and super-pacgums still on the maze."""

    def __init__(self, grid: Grid, limit: int, seed: int) -> None:
        """Fill the corners and place up to limit pacgums elsewhere."""
        self.super_pacgums = set(grid.corners)
        candidates = sorted(
            grid.floor - self.super_pacgums - {grid.spawn},
            key=lambda tile: (tile[1], tile[0]),
        )
        if len(candidates) > limit:
            candidates = random.Random(seed).sample(candidates, limit)
        self.pacgums = set(candidates)

    @property
    def remaining(self) -> int:
        """Return how many pellets are left."""
        return len(self.pacgums) + len(self.super_pacgums)

    def eat(self, tile: Position) -> Pellet | None:
        """Remove the pellet on a tile and return its kind, if any."""
        if tile in self.pacgums:
            self.pacgums.remove(tile)
            return Pellet.PACGUM
        if tile in self.super_pacgums:
            self.super_pacgums.remove(tile)
            return Pellet.SUPER_PACGUM
        return None


class Level:
    """One level: the maze, its pellets and the player moving through it."""

    def __init__(
        self, grid: Grid, player: Player, config: GameConfig, seed: int
    ) -> None:
        """Place the player at the spawn and scatter the pellets."""
        self.grid = grid
        self.player = player
        self.pellets = Pellets(grid, config.pacgum, seed)
        self._points = {
            Pellet.PACGUM: config.points_per_pacgum,
            Pellet.SUPER_PACGUM: config.points_per_super_pacgum,
        }
        self.elapsed = 0.0
        player.respawn(grid.spawn)

    @property
    def cleared(self) -> bool:
        """Tell whether every pellet has been eaten."""
        return self.pellets.remaining == 0

    def remaining_time(self, limit: float) -> float:
        """Return the seconds left out of a limit, never below zero."""
        return max(0.0, limit - self.elapsed)

    def steer(self, direction: Direction) -> None:
        """Pass a requested direction to the player."""
        self.player.steer(direction)

    def update(self, dt: float) -> list[Pellet]:
        """Move the player and return the pellets eaten meanwhile."""
        self.elapsed += dt
        eaten: list[Pellet] = []
        for tile in self.player.update(dt, self.grid):
            pellet = self.pellets.eat(tile)
            if pellet is not None:
                self.player.score += self._points[pellet]
                eaten.append(pellet)
        return eaten

    def lose_life(self) -> None:
        """Take a life from the player and send it back to the spawn."""
        self.player.lose_life(self.grid.spawn)

    def __str__(self) -> str:
        """Draw the level: # wall, . pacgum, o super-pacgum, P player."""
        player = self.player.tile
        return "\n".join(
            "".join(self._mark((x, y), player) for x in range(self.grid.width))
            for y in range(self.grid.height)
        )

    def _mark(self, tile: Position, player: Position) -> str:
        """Return the character that draws one tile."""
        if tile == player:
            return "P"
        if tile in self.pellets.super_pacgums:
            return "o"
        if tile in self.pellets.pacgums:
            return "."
        return "#" if self.grid.is_wall(tile) else " "
