"""Maze generation: adapts the assigned A-Maze-ing package to a tile grid."""

import contextlib
import io
import logging
import random
from collections import deque

from mazegenerator import MazeGenerator

from pacman.config import LevelConfig

Position = tuple[int, int]

_EAST = 2
_SOUTH = 4
_WEST = 8
_NORTH = 1
_CLOSED = 15
_NEIGHBORS = ((0, -1), (1, 0), (0, 1), (-1, 0))
_LOGGER = logging.getLogger(__name__)


class MazeError(Exception):
    """A maze that could not be generated or cannot be played."""


def _distance(a: Position, b: Position) -> int:
    """Return the Manhattan distance between two tiles.

    Args:
        a: First tile.
        b: Second tile.

    Returns:
        The number of steps between them, ignoring walls.
    """
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def _nearest(tiles: set[Position] | frozenset[Position],
             target: Position) -> Position:
    """Return the tile closest to target, breaking ties by row then column.

    Args:
        tiles: Tiles to choose from; must not be empty.
        target: Position to get close to.

    Returns:
        The chosen tile.
    """
    return min(tiles, key=lambda t: (_distance(t, target), t[1], t[0]))


def _open_tiles(cells: list[list[int]]) -> set[Position]:
    """Convert wall bitmasks into corridor tiles of the (2w+1)x(2h+1) grid.

    Each cell becomes the tile at (2x+1, 2y+1); the tile between two
    neighbor cells is open when neither side has a wall there.

    Args:
        cells: Wall bitmask of each cell (north 1, east 2, south 4, west 8).

    Returns:
        The open tiles of the grid.
    """
    tiles: set[Position] = set()
    for y, row in enumerate(cells):
        for x, value in enumerate(row):
            if value == _CLOSED:
                continue
            tiles.add((2 * x + 1, 2 * y + 1))
            if x + 1 < len(row) and not (value & _EAST | row[x + 1] & _WEST):
                tiles.add((2 * x + 2, 2 * y + 1))
            if y + 1 < len(cells) and not (
                value & _SOUTH | cells[y + 1][x] & _NORTH
            ):
                tiles.add((2 * x + 1, 2 * y + 2))
    return tiles


class Grid:
    """Tile grid of one level: playable floor, player spawn and corners."""

    def __init__(
        self, open_tiles: set[Position], width: int, height: int
    ) -> None:
        """Keep only the floor reachable from the center of the grid.

        Args:
            open_tiles: Corridor tiles of the grid.
            width: Width of the grid in tiles.
            height: Height of the grid in tiles.

        Raises:
            MazeError: There are no open tiles, or no room for four distinct
                corners.
        """
        if not open_tiles:
            raise MazeError("the maze has no playable area")
        self.width = width
        self.height = height
        center = (2 * ((width - 3) // 4) + 1, 2 * ((height - 3) // 4) + 1)
        self.spawn = _nearest(open_tiles, center)
        self.floor = self._reachable(open_tiles)
        self.corners = self._find_corners()

    def _reachable(self, open_tiles: set[Position]) -> frozenset[Position]:
        """Return the open tiles connected to the spawn.

        Args:
            open_tiles: Corridor tiles of the grid.

        Returns:
            The tiles a walk from the spawn can reach.
        """
        seen = {self.spawn}
        queue = deque([self.spawn])
        while queue:
            x, y = queue.popleft()
            for dx, dy in _NEIGHBORS:
                tile = (x + dx, y + dy)
                if tile in open_tiles and tile not in seen:
                    seen.add(tile)
                    queue.append(tile)
        return frozenset(seen)

    def _find_corners(self) -> tuple[Position, Position, Position, Position]:
        """Return the floor tiles nearest to each corner, all distinct.

        Returns:
            The top-left, top-right, bottom-left and bottom-right corner tiles.

        Raises:
            MazeError: Two corners fall on the same tile or on the spawn.
        """
        right, bottom = self.width - 2, self.height - 2
        targets = ((1, 1), (right, 1), (1, bottom), (right, bottom))
        corners = tuple(_nearest(self.floor, t) for t in targets)
        if len(set(corners)) < 4 or self.spawn in corners:
            raise MazeError("the playable area is too small for four corners")
        return corners[0], corners[1], corners[2], corners[3]

    def distances(self, source: Position) -> dict[Position, int]:
        """Return the walking distance from a floor tile to all floor tiles.

        Args:
            source: Floor tile to start from.

        Returns:
            The number of steps to each floor tile reachable from source.
        """
        found = {source: 0}
        queue = deque([source])
        while queue:
            x, y = queue.popleft()
            for dx, dy in _NEIGHBORS:
                tile = (x + dx, y + dy)
                if tile in self.floor and tile not in found:
                    found[tile] = found[(x, y)] + 1
                    queue.append(tile)
        return found

    def is_wall(self, position: Position) -> bool:
        """Tell whether a tile is a wall; outside the grid counts as wall.

        Args:
            position: Tile to check.

        Returns:
            True when the tile is not floor.
        """
        return position not in self.floor

    def __str__(self) -> str:
        """Draw the grid: # wall, . floor, P player spawn, C corner.

        Returns:
            One line of text per row of tiles.
        """
        marks = {self.spawn: "P", **{c: "C" for c in self.corners}}
        return "\n".join(
            "".join(
                marks.get((x, y), "#" if self.is_wall((x, y)) else ".")
                for x in range(self.width)
            )
            for y in range(self.height)
        )


def _run_generator(width: int, height: int, seed: int) -> object:
    """Call the package, keeping its stdout and random state to itself.

    Anything the package prints is logged as warnings instead.

    Args:
        width: Maze width in cells.
        height: Maze height in cells.
        seed: Seed passed to the package.

    Returns:
        The package's maze attribute, not yet checked.
    """
    state = random.getstate()
    output = io.StringIO()
    try:
        with contextlib.redirect_stdout(output):
            generator = MazeGenerator(
                size=(width, height), perfect=False, seed=seed
            )
    finally:
        random.setstate(state)
    for line in output.getvalue().splitlines():
        if line.strip():
            _LOGGER.warning(line.strip())
    return generator.maze


def _read_cells(raw: object, width: int, height: int) -> list[list[int]]:
    """Check that the package returned a height x width matrix of 0 to 15.

    Args:
        raw: Maze returned by the package.
        width: Expected number of cells per row.
        height: Expected number of rows.

    Returns:
        The same matrix, now known to be valid.

    Raises:
        MazeError: The matrix has the wrong shape or an invalid value.
    """
    if not isinstance(raw, list) or len(raw) != height:
        raise MazeError(f"expected {height} rows of cells")
    for row in raw:
        if not isinstance(row, list) or len(row) != width:
            raise MazeError(f"expected {width} cells in every row")
        for value in row:
            if (isinstance(value, bool) or not isinstance(value, int)
                    or not 0 <= value <= _CLOSED):
                raise MazeError(f"invalid cell value: {value!r}")
    return raw


def generate_grid(level: LevelConfig, seed: int) -> Grid:
    """Generate the tile grid of a level, or raise MazeError.

    Args:
        level: Size of the level in cells.
        seed: Seed of the maze.

    Returns:
        The playable tile grid.

    Raises:
        MazeError: The package failed or its maze cannot be played.
    """
    try:
        cells = _read_cells(
            _run_generator(level.width, level.height, seed),
            level.width,
            level.height,
        )
        return Grid(
            _open_tiles(cells), 2 * level.width + 1, 2 * level.height + 1
        )
    except Exception as exc:
        raise MazeError(
            f"maze generation failed for {level.width}x{level.height} "
            f"(seed {seed}): {exc}"
        ) from exc
