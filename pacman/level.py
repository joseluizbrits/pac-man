"""Level state: pellets on the maze and the player eating them."""

import random
from enum import Enum

from pacman.cheats import Cheats
from pacman.config import GameConfig
from pacman.ghost import (
    Ambusher,
    Ghost,
    GhostMode,
    Hunter,
    Personality,
    Shy,
    Wanderer,
)
from pacman.maze import Grid, Position
from pacman.player import Direction, Player


EDIBLE_TIME = 7.0


class Pellet(Enum):
    """The kinds of pellet a tile can hold."""

    PACGUM = "pacgum"
    SUPER_PACGUM = "super_pacgum"


class Pellets:
    """The pacgums and super-pacgums still on the maze."""

    def __init__(self, grid: Grid, limit: int, seed: int) -> None:
        """Fill the corners and place up to limit pacgums elsewhere.

        Args:
            grid: Grid of the level.
            limit: Most pacgums to place; extra floor tiles stay empty.
            seed: Seed of the choice of tiles when there are more than limit.
        """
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
        """Remove the pellet on a tile and return its kind, if any.

        Args:
            tile: Tile the player reached.

        Returns:
            The kind of pellet eaten, or None when the tile was empty.
        """
        if tile in self.pacgums:
            self.pacgums.remove(tile)
            return Pellet.PACGUM
        if tile in self.super_pacgums:
            self.super_pacgums.remove(tile)
            return Pellet.SUPER_PACGUM
        return None


class Level:
    """One level: the maze, its pellets, the player and the ghosts."""

    def __init__(
        self, grid: Grid, player: Player, config: GameConfig, seed: int,
        cheats: Cheats,
    ) -> None:
        """Place the player at the spawn, the ghosts in the corners.

        Args:
            grid: Grid of the level.
            player: Player, carried over from the previous level.
            config: Game settings, for the points, pellets and time limit.
            seed: Seed of the level, for the pellets and the ghosts' choices.
            cheats: Cheat state shared by the whole game.
        """
        self.grid = grid
        self.player = player
        self.cheats = cheats
        self.pellets = Pellets(grid, config.pacgum, seed)
        personalities: list[Personality] = [
            Hunter(), Ambusher(), Wanderer(), Shy()]
        self.ghosts = [Ghost(corner, personality) for corner, personality
                       in zip(grid.corners, personalities)]
        self._ghost_points = config.points_per_ghost
        self._rng = random.Random(f"ghosts:{seed}")
        self._points = {
            Pellet.PACGUM: config.points_per_pacgum,
            Pellet.SUPER_PACGUM: config.points_per_super_pacgum,
        }
        self.time_limit = config.level_max_time
        self.elapsed = 0.0
        self.edible_time = 0.0
        player.respawn(grid.spawn)

    @property
    def cleared(self) -> bool:
        """Tell whether every pellet has been eaten."""
        return self.pellets.remaining == 0

    @property
    def over(self) -> bool:
        """Tell whether the player has no lives left."""
        return self.player.out_of_lives

    @property
    def remaining_time(self) -> float:
        """Return the seconds left of the time limit, never below zero."""
        return max(0.0, self.time_limit - self.elapsed)

    def steer(self, direction: Direction) -> None:
        """Pass a requested direction to the player.

        Args:
            direction: Direction the player asked for.
        """
        self.player.steer(direction)

    def update(self, dt: float) -> list[Pellet]:
        """Advance the level and return the pellets eaten meanwhile.

        Args:
            dt: Time elapsed since the last update, in seconds.

        Returns:
            The pellets eaten during this update, in order.
        """
        self.elapsed += dt
        if self.remaining_time == 0:
            if not self.cheats.invincible:
                self.lose_life()
            self.elapsed = 0.0
            return []
        self._tick_edible(dt)
        eaten = self._move_player(dt)
        if not self.cheats.frozen:
            for ghost in self.ghosts:
                ghost.update(dt, self.grid, self.player, self._rng)
        self._resolve_touches()
        return eaten

    def lose_life(self) -> None:
        """Take a life, then send the player and the ghosts back."""
        self.player.lose_life(self.grid.spawn)
        for ghost in self.ghosts:
            ghost.reset()
        self.edible_time = 0.0

    def _move_player(self, dt: float) -> list[Pellet]:
        """Move the player, eating pellets; a super-pacgum frightens.

        Args:
            dt: Time to move for, in seconds.

        Returns:
            The pellets eaten, in order.
        """
        eaten: list[Pellet] = []
        for tile in self.player.update(dt, self.grid):
            pellet = self.pellets.eat(tile)
            if pellet is None:
                continue
            self.player.score += self._points[pellet]
            eaten.append(pellet)
            if pellet is Pellet.SUPER_PACGUM:
                self.edible_time = EDIBLE_TIME
                for ghost in self.ghosts:
                    ghost.frighten()
        return eaten

    def _tick_edible(self, dt: float) -> None:
        """Count the edible effect down and calm the ghosts at its end.

        Args:
            dt: Time elapsed, in seconds.
        """
        if self.edible_time <= 0:
            return
        self.edible_time = max(0.0, self.edible_time - dt)
        if self.edible_time == 0:
            for ghost in self.ghosts:
                ghost.calm()

    def _resolve_touches(self) -> None:
        """Eat edible ghosts the player touches; a chasing one kills."""
        for ghost in self.ghosts:
            if not ghost.touches(self.player.position):
                continue
            if ghost.mode is GhostMode.EDIBLE:
                ghost.eat()
                self.player.score += self._ghost_points
            elif not self.cheats.invincible:
                self.lose_life()
                return

    def __str__(self) -> str:
        """Draw the level: # wall, . pacgum, o super-pacgum, P, G ghost.

        Returns:
            One line of text per row of tiles.
        """
        player = self.player.tile
        ghosts = {g.tile for g in self.ghosts if g.in_play}
        return "\n".join(
            "".join(self._mark((x, y), player, ghosts)
                    for x in range(self.grid.width))
            for y in range(self.grid.height)
        )

    def _mark(
        self, tile: Position, player: Position, ghosts: set[Position]
    ) -> str:
        """Return the character that draws one tile.

        Args:
            tile: Tile to draw.
            player: Tile of the player.
            ghosts: Tiles of the ghosts in play.

        Returns:
            The character for the tile, the player and ghosts first.
        """
        if tile == player:
            return "P"
        if tile in ghosts:
            return "G"
        if tile in self.pellets.super_pacgums:
            return "o"
        if tile in self.pellets.pacgums:
            return "."
        return "#" if self.grid.is_wall(tile) else " "
