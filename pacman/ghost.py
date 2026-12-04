"""Ghosts: autonomous tile movement and the four chase personalities."""

import math
import random
from enum import Enum
from typing import Protocol

from pacman.maze import Grid, Position
from pacman.player import Direction, Player, neighbor

GHOST_SPEED = 6.0
EDIBLE_SPEED = 4.0
RESPAWN_DELAY = 5.0
AMBUSH_AHEAD = 4
SHY_RADIUS = 8
TOUCH_DISTANCE = 0.5
_EPSILON = 1e-9
# Fixed order, so that ties never depend on set or dict ordering.
_ORDER = (Direction.UP, Direction.LEFT, Direction.DOWN, Direction.RIGHT)


class GhostMode(Enum):
    """What a ghost is doing: chasing, running away or waiting to respawn."""

    CHASE = "chase"
    EDIBLE = "edible"
    EATEN = "eaten"


class Personality(Protocol):
    """How a ghost picks the tile it heads for while chasing."""

    def target(
        self, ghost: "Ghost", player: Player, grid: Grid
    ) -> Position | None:
        """Return the tile to head for, or None to wander at random.

        Args:
            ghost: Ghost choosing its way.
            player: Player being chased.
            grid: Grid of the level.

        Returns:
            The tile to get closer to, or None to pick an exit at random.
        """


class Hunter:
    """Heads straight for the player's tile."""

    def target(
        self, ghost: "Ghost", player: Player, grid: Grid
    ) -> Position | None:
        """Return the player's tile.

        Args:
            ghost: Ghost choosing its way.
            player: Player being chased.
            grid: Grid of the level.

        Returns:
            The tile the player is on.
        """
        return player.tile


class Ambusher:
    """Heads for a tile ahead of the player, stopping short of a wall."""

    def target(
        self, ghost: "Ghost", player: Player, grid: Grid
    ) -> Position | None:
        """Return the last free tile within AMBUSH_AHEAD of the player.

        Args:
            ghost: Ghost choosing its way.
            player: Player being chased.
            grid: Grid of the level.

        Returns:
            The tile up to AMBUSH_AHEAD steps ahead of the player, before any
            wall.
        """
        tile = player.tile
        for _ in range(AMBUSH_AHEAD):
            ahead = neighbor(tile, player.facing)
            if grid.is_wall(ahead):
                break
            tile = ahead
        return tile


class Wanderer:
    """Picks any exit at random."""

    def target(
        self, ghost: "Ghost", player: Player, grid: Grid
    ) -> Position | None:
        """Return None: there is no target.

        Args:
            ghost: Ghost choosing its way.
            player: Player being chased.
            grid: Grid of the level.

        Returns:
            None, so the ghost picks exits at random.
        """
        return None


class Shy:
    """Chases from afar and falls back to its corner when close."""

    def target(
        self, ghost: "Ghost", player: Player, grid: Grid
    ) -> Position | None:
        """Return the player's tile when far, the ghost's home when near.

        Args:
            ghost: Ghost choosing its way.
            player: Player being chased.
            grid: Grid of the level.

        Returns:
            The player's tile beyond SHY_RADIUS steps, the ghost's home corner
            otherwise.
        """
        if grid.distances(player.tile)[ghost.tile] > SHY_RADIUS:
            return player.tile
        return ghost.home


class Ghost:
    """A ghost moving through the corridors from its home corner."""

    def __init__(self, home: Position, personality: Personality) -> None:
        """Stand still at home, ready to chase.

        Args:
            home: Corner tile the ghost starts from and respawns on.
            personality: How the ghost picks its target while chasing.
        """
        self.home = home
        self.personality = personality
        self.mode = GhostMode.CHASE
        self.tile = home
        self.direction: Direction | None = None
        self.progress = 0.0
        self._wait = 0.0

    @property
    def position(self) -> tuple[float, float]:
        """Return the position in fractional tiles."""
        if self.direction is None:
            return float(self.tile[0]), float(self.tile[1])
        return (self.tile[0] + self.direction.dx * self.progress,
                self.tile[1] + self.direction.dy * self.progress)

    @property
    def in_play(self) -> bool:
        """Tell whether the ghost is on the maze and can touch the player."""
        return self.mode is not GhostMode.EATEN

    @property
    def speed(self) -> float:
        """Return the current speed in tiles per second."""
        if self.mode is GhostMode.EDIBLE:
            return EDIBLE_SPEED
        return GHOST_SPEED

    def touches(self, position: tuple[float, float]) -> bool:
        """Tell whether the ghost is close enough to a point to touch it.

        Args:
            position: Point in fractional tiles, usually the player's.

        Returns:
            True when the ghost is in play and nearer than TOUCH_DISTANCE.
        """
        return self.in_play and (
            math.dist(self.position, position) < TOUCH_DISTANCE)

    def reset(self) -> None:
        """Go back home, standing still and chasing."""
        self.mode = GhostMode.CHASE
        self.tile = self.home
        self.direction = None
        self.progress = 0.0

    def frighten(self) -> None:
        """Become edible and turn around at once."""
        if self.mode is not GhostMode.CHASE:
            return
        self.mode = GhostMode.EDIBLE
        direction = self.direction
        if direction is None:
            return
        if self.progress > 0:
            self.tile = neighbor(self.tile, direction)
            self.progress = 1 - self.progress
        self.direction = direction.opposite

    def calm(self) -> None:
        """Stop being edible and chase again."""
        if self.mode is GhostMode.EDIBLE:
            self.mode = GhostMode.CHASE

    def eat(self) -> None:
        """Leave the maze until the respawn delay is over."""
        self.mode = GhostMode.EATEN
        self._wait = RESPAWN_DELAY

    def update(
        self, dt: float, grid: Grid, player: Player, rng: random.Random
    ) -> None:
        """Move for dt seconds, or wait to respawn if eaten.

        Args:
            dt: Time to move for, in seconds.
            grid: Grid of the level.
            player: Player being chased or fled.
            rng: Source of the random choices.
        """
        if self.mode is GhostMode.EATEN:
            self._wait -= dt
            if self._wait <= 0:
                self.reset()
            return
        remaining = self.speed * dt
        while remaining > _EPSILON:
            if self.progress == 0:
                self.direction = self._choose(grid, player, rng)
            direction = self.direction
            if direction is None:
                return
            step = min(remaining, 1 - self.progress)
            self.progress += step
            remaining -= step
            if self.progress >= 1 - _EPSILON:
                self.tile = neighbor(self.tile, direction)
                self.progress = 0.0

    def _choose(
        self, grid: Grid, player: Player, rng: random.Random
    ) -> Direction | None:
        """At a tile center, pick the exit that suits the current mode.

        Args:
            grid: Grid of the level.
            player: Player being chased or fled.
            rng: Source of the random choices.

        Returns:
            The direction to take, or None when there is no exit at all.
        """
        exits = self._exits(grid)
        if len(exits) <= 1:
            return exits[0] if exits else None
        if self.mode is GhostMode.EDIBLE:
            far = grid.distances(player.tile)
            return max(exits, key=lambda d: far[neighbor(self.tile, d)])
        target = self.personality.target(self, player, grid)
        if target is None:
            return rng.choice(exits)
        near = grid.distances(target)
        return min(exits, key=lambda d: near[neighbor(self.tile, d)])

    def _exits(self, grid: Grid) -> list[Direction]:
        """List the open directions, not back where it came from.

        Turning back is allowed only at a dead end.

        Args:
            grid: Grid of the level.

        Returns:
            The open directions, in a fixed order.
        """
        back = self.direction.opposite if self.direction else None
        exits = [d for d in _ORDER if d is not back
                 and not grid.is_wall(neighbor(self.tile, d))]
        if not exits and back is not None:
            exits.append(back)
        return exits
