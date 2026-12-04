"""Shared test fixtures."""

import os
from collections.abc import Callable

import pytest

from pacman.maze import Grid

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

GridFactory = Callable[[list[str]], Grid]


@pytest.fixture
def grid_from() -> GridFactory:
    """Build a Grid from text rows where '.' marks a corridor tile."""

    def build(rows: list[str]) -> Grid:
        """Convert the rows into a Grid."""
        tiles = {(x, y) for y, row in enumerate(rows)
                 for x, char in enumerate(row) if char == "."}
        return Grid(tiles, len(rows[0]), len(rows))

    return build


@pytest.fixture
def wide_grid(grid_from: GridFactory) -> Grid:
    """Return an 11x5 grid: rows 1 and 3 linked at x = 1, 5 and 9."""
    return grid_from([
        "###########",
        "#.........#",
        "#.###.###.#",
        "#.........#",
        "###########",
    ])
