"""Player: tile-based movement, lives and score."""

from enum import Enum

from pacman.maze import Grid, Position

PLAYER_SPEED = 8.0
_EPSILON = 1e-9


class Direction(Enum):
    """A movement direction on the tile grid, as a (dx, dy) step."""

    UP = (0, -1)
    DOWN = (0, 1)
    LEFT = (-1, 0)
    RIGHT = (1, 0)

    @property
    def dx(self) -> int:
        """Return the horizontal step."""
        return self.value[0]

    @property
    def dy(self) -> int:
        """Return the vertical step."""
        return self.value[1]

    @property
    def opposite(self) -> "Direction":
        """Return the direction pointing the other way."""
        return Direction((-self.dx, -self.dy))


def neighbor(tile: Position, direction: Direction) -> Position:
    """Return the tile next to the given one in a direction.

    Args:
        tile: Starting tile.
        direction: Direction of the step.

    Returns:
        The adjacent tile, which may be a wall.
    """
    return tile[0] + direction.dx, tile[1] + direction.dy


class Player:
    """The player: moves between tiles, keeps lives and score."""

    def __init__(self, lives: int, tile: Position) -> None:
        """Start standing still on a tile with a score of zero.

        Args:
            lives: Lives at the start of the game.
            tile: Starting tile.
        """
        self.lives = lives
        self.score = 0
        self.speed = PLAYER_SPEED
        self.tile = tile
        self.direction: Direction | None = None
        self.facing = Direction.RIGHT
        self.queued: Direction | None = None
        self.progress = 0.0

    @property
    def position(self) -> tuple[float, float]:
        """Return the position in fractional tiles."""
        if self.direction is None:
            return float(self.tile[0]), float(self.tile[1])
        return (self.tile[0] + self.direction.dx * self.progress,
                self.tile[1] + self.direction.dy * self.progress)

    @property
    def out_of_lives(self) -> bool:
        """Tell whether no lives are left."""
        return self.lives <= 0

    def steer(self, direction: Direction) -> None:
        """Ask for a direction: reverse at once, or keep it for a turn.

        Args:
            direction: Direction the player asked for.
        """
        if (self.direction is not None and self.progress > 0
                and direction is self.direction.opposite):
            self.tile = neighbor(self.tile, self.direction)
            self.direction = self.facing = direction
            self.progress = 1 - self.progress
            self.queued = None
        else:
            self.queued = direction

    def update(self, dt: float, grid: Grid) -> list[Position]:
        """Move for dt seconds and return the tiles reached, in order.

        Args:
            dt: Time to move for, in seconds.
            grid: Grid of the level, for the walls.

        Returns:
            Each tile center reached during the move, in order.
        """
        remaining = self.speed * dt
        reached: list[Position] = []
        while remaining > _EPSILON:
            if self.progress == 0:
                self._pick_direction(grid)
            direction = self.direction
            if direction is None:
                break
            step = min(remaining, 1 - self.progress)
            self.progress += step
            remaining -= step
            if self.progress >= 1 - _EPSILON:
                self.tile = neighbor(self.tile, direction)
                self.progress = 0.0
                reached.append(self.tile)
        return reached

    def _pick_direction(self, grid: Grid) -> None:
        """At a tile center, take the queued turn or stop at a wall.

        Args:
            grid: Grid of the level, for the walls.
        """
        queued = self.queued
        if queued is not None and self._is_open(queued, grid):
            self.direction = self.facing = queued
            self.queued = None
        if self.direction is not None and not self._is_open(
                self.direction, grid):
            self.direction = None

    def _is_open(self, direction: Direction, grid: Grid) -> bool:
        """Tell whether the tile ahead in a direction is a corridor.

        Args:
            direction: Direction to look in.
            grid: Grid of the level, for the walls.

        Returns:
            True when the next tile in that direction is floor.
        """
        return not grid.is_wall(neighbor(self.tile, direction))

    def respawn(self, tile: Position) -> None:
        """Stand still on a tile, forgetting any direction.

        Args:
            tile: Tile to stand on.
        """
        self.tile = tile
        self.direction = None
        self.queued = None
        self.progress = 0.0

    def lose_life(self, tile: Position) -> None:
        """Lose one life and go back to a tile.

        Args:
            tile: Tile to respawn on.
        """
        self.lives -= 1
        self.respawn(tile)
