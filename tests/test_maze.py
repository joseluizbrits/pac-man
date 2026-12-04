"""Tests for maze generation."""

import logging
import random
from typing import Any

import pytest

from pacman import maze
from pacman.config import LevelConfig
from pacman.maze import Grid, MazeError, generate_grid

OPEN = 0
EAST, SOUTH, WEST, NORTH = 2, 4, 8, 1


def open_cells(width: int, height: int) -> list[list[int]]:
    """Build a maze with every inner wall removed and the border closed.

    Args:
        width: Width in cells.
        height: Height in cells.

    Returns:
        The wall bitmask of each cell.
    """
    cells = []
    for y in range(height):
        row = []
        for x in range(width):
            walls = 0
            walls |= NORTH if y == 0 else 0
            walls |= SOUTH if y == height - 1 else 0
            walls |= WEST if x == 0 else 0
            walls |= EAST if x == width - 1 else 0
            row.append(walls)
        cells.append(row)
    return cells


def grid_of(cells: list[list[int]]) -> Grid:
    """Convert hand-written cells into a grid through the adapter.

    Args:
        cells: Wall bitmask of each cell.

    Returns:
        The grid.
    """
    height, width = len(cells), len(cells[0])
    return Grid(maze._open_tiles(cells), 2 * width + 1, 2 * height + 1)


class FakeGenerator:
    """Stand-in for the package: returns prepared cells."""

    cells: Any = None
    calls: list[dict[str, Any]] = []
    output = ""
    error: Exception | None = None

    def __init__(self, **kwargs: Any) -> None:
        """Record the call, print the prepared text, maybe fail."""
        FakeGenerator.calls.append(kwargs)
        print(FakeGenerator.output, end="")
        random.seed(0)
        if FakeGenerator.error is not None:
            raise FakeGenerator.error
        self.maze = FakeGenerator.cells


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch) -> type[FakeGenerator]:
    """Replace the package generator with a controllable fake.

    Args:
        monkeypatch: Pytest helper that patches attributes for this test.

    Returns:
        The fake class, with no calls recorded yet.
    """
    FakeGenerator.calls = []
    FakeGenerator.output = ""
    FakeGenerator.error = None
    FakeGenerator.cells = open_cells(14, 10)
    monkeypatch.setattr(maze, "MazeGenerator", FakeGenerator)
    return FakeGenerator


def test_grid_size() -> None:
    """A 21x15 maze becomes a 43x31 grid."""
    grid = grid_of(open_cells(21, 15))
    assert (grid.width, grid.height) == (43, 31)


def test_open_passage_between_cells() -> None:
    """Two cells without walls between them open the tile between."""
    cells = open_cells(14, 10)
    grid = grid_of(cells)
    assert not any(grid.is_wall((x, 1)) for x in (1, 2, 3))


def test_wall_between_cells() -> None:
    """A wall marked on one side keeps the tile between closed."""
    cells = open_cells(14, 10)
    cells[0][0] |= SOUTH
    assert grid_of(cells).is_wall((1, 2))


def test_inconsistent_wall_on_one_face_stays_closed() -> None:
    """Both faces must be open for a passage."""
    cells = open_cells(14, 10)
    cells[0][1] |= WEST
    assert grid_of(cells).is_wall((2, 1))


def test_closed_cell_is_wall() -> None:
    """A cell with four walls is a wall."""
    cells = open_cells(14, 10)
    cells[0][0] = 15
    cells[0][1] |= WEST
    cells[1][0] |= NORTH
    assert grid_of(cells).is_wall((1, 1))


def test_border_is_closed() -> None:
    """The outer ring of the grid is wall."""
    grid = grid_of(open_cells(14, 10))
    for x in range(grid.width):
        assert grid.is_wall((x, 0)) and grid.is_wall((x, grid.height - 1))
    for y in range(grid.height):
        assert grid.is_wall((0, y)) and grid.is_wall((grid.width - 1, y))


def test_spawn_in_odd_width_center() -> None:
    """The spawn is the tile of cell (10, 7) in a 21x15 maze."""
    assert grid_of(open_cells(21, 15)).spawn == (21, 15)


def test_spawn_in_even_width_center() -> None:
    """The spawn is the tile of cell (6, 4) in a 14x10 maze."""
    assert grid_of(open_cells(14, 10)).spawn == (13, 9)


def test_closed_center_uses_nearest_floor() -> None:
    """A closed central cell moves the spawn to the nearest open tile."""
    cells = open_cells(21, 15)
    cells[7][10] = 15
    for dx, dy, bit in ((1, 0, WEST), (-1, 0, EAST), (0, 1, NORTH),
                        (0, -1, SOUTH)):
        cells[7 + dy][10 + dx] |= bit
    assert grid_of(cells).spawn == (21, 13)


def test_isolated_corridor_is_removed() -> None:
    """An open group not connected to the spawn becomes wall."""
    cells = open_cells(14, 10)
    cells[0][0] |= SOUTH
    cells[1][0] |= NORTH
    cells[0][1] |= SOUTH | EAST
    cells[1][1] |= NORTH
    cells[0][2] |= WEST
    grid = grid_of(cells)
    assert grid.is_wall((1, 1)) and grid.is_wall((3, 1))
    assert not grid.is_wall(grid.spawn)


def test_corners_of_open_maze() -> None:
    """Open corner cells give the four inner corner tiles."""
    assert grid_of(open_cells(21, 15)).corners == (
        (1, 1), (41, 1), (1, 29), (41, 29))


def test_corners_that_collapse_are_an_error() -> None:
    """A playable area too small for four corners fails."""
    with pytest.raises(MazeError, match="too small"):
        Grid({(1, 1), (2, 1), (3, 1)}, 5, 3)


def test_no_playable_area_is_an_error() -> None:
    """A maze made only of closed cells fails."""
    with pytest.raises(MazeError, match="no playable area"):
        Grid(maze._open_tiles([[15] * 14] * 10), 29, 21)


def test_str_marks_spawn_and_corners() -> None:
    """The ASCII drawing shows one P and four C."""
    text = str(grid_of(open_cells(14, 10)))
    assert text.count("P") == 1 and text.count("C") == 4
    assert len(text.splitlines()) == 21


def test_generator_receives_size_seed_and_not_perfect(
    fake: type[FakeGenerator],
) -> None:
    """The package is called with the level size, seed and perfect=False.

    Args:
        fake: Fake generator class standing in for the package.
    """
    generate_grid(LevelConfig(14, 10), 42)
    assert fake.calls == [{"size": (14, 10), "perfect": False, "seed": 42}]


def test_package_output_becomes_a_warning(
    fake: type[FakeGenerator],
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Text printed by the package is logged and kept off stdout.

    Args:
        fake: Fake generator class standing in for the package.
        caplog: Captured log records.
        capsys: Captured standard output and error.
    """
    fake.output = "maze is too small\n"
    caplog.set_level(logging.WARNING, logger="pacman.maze")
    generate_grid(LevelConfig(14, 10), 1)
    assert capsys.readouterr().out == ""
    assert "maze is too small" in [r.getMessage() for r in caplog.records]


def test_global_random_state_is_preserved(fake: type[FakeGenerator]) -> None:
    """The package seeding the global generator does not leak out.

    Args:
        fake: Fake generator class standing in for the package.
    """
    random.seed(123)
    expected = random.random()
    random.seed(123)
    generate_grid(LevelConfig(14, 10), 1)
    assert random.random() == expected


def test_random_state_is_restored_after_failure(
    fake: type[FakeGenerator],
) -> None:
    """The global state is restored even when the package raises.

    Args:
        fake: Fake generator class standing in for the package.
    """
    fake.error = RuntimeError("boom")
    random.seed(123)
    expected = random.random()
    random.seed(123)
    with pytest.raises(MazeError):
        generate_grid(LevelConfig(14, 10), 1)
    assert random.random() == expected


def test_package_exception_cites_size_and_seed(
    fake: type[FakeGenerator],
) -> None:
    """A failure in the package becomes a MazeError naming the level.

    Args:
        fake: Fake generator class standing in for the package.
    """
    fake.error = IndexError("list assignment index out of range")
    with pytest.raises(MazeError) as error:
        generate_grid(LevelConfig(21, 15), 42)
    assert "21x15" in str(error.value) and "seed 42" in str(error.value)


@pytest.mark.parametrize("cells", [
    open_cells(14, 9),
    [row[:13] for row in open_cells(14, 10)],
    [[16] * 14] * 10,
    [[True] * 14] * 10,
    [[1.5] * 14] * 10,
    "maze",
    None,
])
def test_malformed_maze_data_is_an_error(
    fake: type[FakeGenerator], cells: Any
) -> None:
    """Wrong shapes and values are rejected.

    Args:
        fake: Fake generator class standing in for the package.
        cells: Malformed maze returned by the fake.
    """
    fake.cells = cells
    with pytest.raises(MazeError, match="maze generation failed"):
        generate_grid(LevelConfig(14, 10), 1)


def test_all_closed_cells_are_an_error(fake: type[FakeGenerator]) -> None:
    """A package that returns only closed cells gives no playable area.

    Args:
        fake: Fake generator class standing in for the package.
    """
    fake.cells = [[15] * 14] * 10
    with pytest.raises(MazeError, match="no playable area"):
        generate_grid(LevelConfig(14, 10), 1)


def test_real_package_level_one() -> None:
    """The real package gives the expected 21x15 seed 42 grid."""
    grid = generate_grid(LevelConfig(21, 15), 42)
    assert (grid.width, grid.height) == (43, 31)
    assert grid.corners == ((1, 1), (41, 1), (1, 29), (41, 29))
    assert grid.spawn == (21, 15)
    assert all(grid.is_wall(p) for p in ((0, 0), (42, 30), (0, 15)))


def test_real_package_is_reproducible() -> None:
    """The same size and seed give the same grid."""
    first = generate_grid(LevelConfig(21, 15), 42)
    second = generate_grid(LevelConfig(21, 15), 42)
    assert str(first) == str(second)
    assert (first.spawn, first.corners) == (second.spawn, second.corners)


def test_real_package_sizes_give_valid_grids() -> None:
    """Sizes from the minimum to the maximum all give spawn and corners."""
    for width, height in ((14, 10), (15, 11), (30, 20), (40, 30)):
        grid = generate_grid(LevelConfig(width, height), 7)
        assert grid.spawn in grid.floor
        assert len(set(grid.corners)) == 4


def test_real_package_failure_is_clean() -> None:
    """The real package failing on size 0 is reported as a MazeError."""
    with pytest.raises(MazeError, match="maze generation failed"):
        generate_grid(LevelConfig(0, 5), 1)


def test_distances_follow_the_corridors(wide_grid: Grid) -> None:
    """Distance goes around walls, not through them.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    found = wide_grid.distances((1, 1))
    assert found[(1, 1)] == 0
    assert found[(1, 3)] == 2
    assert found[(3, 3)] == 4
    assert found[(9, 3)] == 10


def test_distances_leave_walls_out(wide_grid: Grid) -> None:
    """Only floor tiles appear in the result.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    found = wide_grid.distances((1, 1))
    assert set(found) == set(wide_grid.floor)
    assert (0, 0) not in found
