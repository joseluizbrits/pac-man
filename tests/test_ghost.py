"""Tests for ghost movement, personalities and modes."""

import random
from collections.abc import Callable

import pytest

from pacman.config import LevelConfig
from pacman.ghost import (
    AMBUSH_AHEAD,
    EDIBLE_SPEED,
    GHOST_SPEED,
    RESPAWN_DELAY,
    Ambusher,
    Ghost,
    GhostMode,
    Hunter,
    Personality,
    Shy,
    Wanderer,
)
from pacman.maze import Grid, Position, generate_grid
from pacman.player import PLAYER_SPEED, Direction, Player, neighbor

STEP = 1 / 120
UP, DOWN, LEFT, RIGHT = (
    Direction.UP, Direction.DOWN, Direction.LEFT, Direction.RIGHT)


def ghost_at(
    tile: Position,
    personality: Personality | None = None,
    direction: Direction | None = None,
) -> Ghost:
    """Build a ghost standing on a tile, heading in a direction.

    Args:
        tile: Tile to stand on.
        personality: How the ghost chases; Hunter when None.
        direction: Direction it is heading; None to stand still.

    Returns:
        The ghost.
    """
    ghost = Ghost(tile, personality or Hunter())
    ghost.direction = direction
    return ghost


def player_at(tile: Position, facing: Direction = RIGHT) -> Player:
    """Build a player standing on a tile.

    Args:
        tile: Tile to stand on.
        facing: Direction the player faces.

    Returns:
        The player, with three lives.
    """
    player = Player(3, tile)
    player.facing = facing
    return player


def walk(ghost: Ghost, grid: Grid, player: Player, seconds: float,
         seed: int = 1) -> None:
    """Move a ghost for some seconds in fixed steps.

    Args:
        ghost: Ghost to move.
        grid: Grid of the level.
        player: Player being chased.
        seconds: Time to walk for.
        seed: Seed of the ghost's random choices.
    """
    rng = random.Random(seed)
    for _ in range(round(seconds / STEP)):
        ghost.update(STEP, grid, player, rng)


@pytest.fixture
def dead_end_grid(grid_from: Callable[[list[str]], Grid]) -> Grid:
    """Return a grid whose tile (3, 4) is a dead end.

    Args:
        grid_from: Builder of grids from text rows.

    Returns:
        The grid.
    """
    return grid_from([
        "#########",
        "#.......#",
        "#.#####.#",
        "#.......#",
        "###.#####",
        "#########",
    ])


def test_ghost_starts_at_home_chasing() -> None:
    """A new ghost stands at home, in play and not edible."""
    ghost = ghost_at((1, 1))
    assert ghost.tile == (1, 1) and ghost.position == (1.0, 1.0)
    assert ghost.in_play and ghost.mode is GhostMode.CHASE


def test_ghosts_never_enter_walls() -> None:
    """Four ghosts roam a real maze for a minute without touching a wall."""
    grid = generate_grid(LevelConfig(21, 15), 42)
    player = player_at(grid.spawn)
    personalities: list[Personality] = [
        Hunter(), Ambusher(), Wanderer(), Shy()]
    ghosts = [Ghost(corner, personality) for corner, personality in
              zip(grid.corners, personalities)]
    rng = random.Random(3)
    for _ in range(round(60 / STEP)):
        for ghost in ghosts:
            ghost.update(STEP, grid, player, rng)
            assert not grid.is_wall(ghost.tile)
            if ghost.direction is not None and ghost.progress > 0:
                assert not grid.is_wall(neighbor(ghost.tile, ghost.direction))


def test_ghost_does_not_turn_back_at_a_crossing(wide_grid: Grid) -> None:
    """At a crossing the way it came from is not taken.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    ghost = ghost_at((5, 1), Hunter(), RIGHT)
    ghost.update(STEP, wide_grid, player_at((1, 1)), random.Random(1))
    assert ghost.direction is not LEFT


def test_ghost_turns_back_in_a_dead_end(dead_end_grid: Grid) -> None:
    """When the only exit is the way it came, it takes it.

    Args:
        dead_end_grid: Grid whose tile (3, 4) is a dead end.
    """
    ghost = ghost_at((3, 4), Hunter(), DOWN)
    ghost.update(STEP, dead_end_grid, player_at((1, 1)), random.Random(1))
    assert ghost.direction is UP


def test_ghost_is_slower_than_the_player(wide_grid: Grid) -> None:
    """Over one second the ghost covers less ground than the player.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    assert GHOST_SPEED < PLAYER_SPEED
    ghost = ghost_at((1, 1), Hunter())
    walk(ghost, wide_grid, player_at((9, 1)), 1)
    player = player_at((1, 1))
    player.steer(RIGHT)
    for _ in range(round(1 / STEP)):
        player.update(STEP, wide_grid)
    assert ghost.position[0] < player.position[0]
    assert ghost.position[0] == pytest.approx(1 + GHOST_SPEED)


def test_touch_when_crossing_head_on(wide_grid: Grid) -> None:
    """Walking towards each other, the touch comes before they cross.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    ghost = ghost_at((9, 1), Hunter(), LEFT)
    player = player_at((1, 1))
    player.steer(RIGHT)
    rng = random.Random(1)
    for _ in range(round(2 / STEP)):
        player.update(STEP, wide_grid)
        ghost.update(STEP, wide_grid, player, rng)
        if ghost.touches(player.position):
            break
    assert ghost.touches(player.position)
    assert player.position[0] < ghost.position[0]


def test_no_touch_when_far_apart() -> None:
    """A full tile away is not a touch; a bit over a quarter tile is."""
    ghost = ghost_at((5, 1))
    assert not ghost.touches((6.0, 1.0))
    assert ghost.touches((5.3, 1.0))


def test_eaten_ghost_never_touches() -> None:
    """A ghost out of play cannot touch anyone."""
    ghost = ghost_at((5, 1))
    ghost.eat()
    assert not ghost.touches((5.0, 1.0))


def test_hunter_targets_the_player(wide_grid: Grid) -> None:
    """The hunter wants the player's tile and takes the short way.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    player = player_at((5, 3))
    ghost = ghost_at((5, 1), Hunter())
    assert Hunter().target(ghost, player, wide_grid) == (5, 3)
    ghost.update(STEP, wide_grid, player, random.Random(1))
    assert ghost.direction is DOWN


def test_ambusher_aims_ahead_of_the_player(wide_grid: Grid) -> None:
    """The target is four tiles ahead of where the player faces.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    player = player_at((1, 3), RIGHT)
    ghost = ghost_at((5, 1), Ambusher())
    assert Ambusher().target(ghost, player, wide_grid) == (1 + AMBUSH_AHEAD, 3)
    ghost.update(STEP, wide_grid, player, random.Random(1))
    assert ghost.direction is DOWN


def test_ambusher_stops_before_a_wall(wide_grid: Grid) -> None:
    """With a wall closer than four tiles, it aims at the last free tile.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    ambusher = Ambusher()
    ghost = ghost_at((5, 1), ambusher)
    assert ambusher.target(ghost, player_at((8, 1), RIGHT), wide_grid) == (
        9, 1)
    assert ambusher.target(ghost, player_at((1, 1), UP), wide_grid) == (1, 1)


def test_shy_ghost_retreats_when_close(wide_grid: Grid) -> None:
    """Eight tiles or less from the player, it heads for its home.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    ghost = Ghost((1, 3), Shy())
    ghost.tile = (9, 1)
    assert Shy().target(ghost, player_at((1, 1)), wide_grid) == (1, 3)


def test_shy_ghost_chases_when_far(wide_grid: Grid) -> None:
    """More than eight tiles away, it heads for the player.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    ghost = Ghost((1, 3), Shy())
    ghost.tile = (9, 3)
    assert Shy().target(ghost, player_at((1, 1)), wide_grid) == (1, 1)


def test_wanderer_repeats_with_the_same_random(wide_grid: Grid) -> None:
    """Two wanderers fed the same random numbers end on the same tile.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    player = player_at((1, 1))
    ends = []
    for _ in range(2):
        ghost = ghost_at((5, 1), Wanderer())
        walk(ghost, wide_grid, player, 10, seed=5)
        ends.append((ghost.tile, ghost.progress))
    assert ends[0] == ends[1]


def test_edible_ghost_is_slower(wide_grid: Grid) -> None:
    """Becoming edible lowers the speed.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    ghost = ghost_at((5, 1))
    ghost.frighten()
    assert ghost.mode is GhostMode.EDIBLE
    assert ghost.speed == EDIBLE_SPEED < GHOST_SPEED


def test_frighten_turns_around_between_tiles() -> None:
    """Halfway along a corridor the ghost reverses without jumping."""
    ghost = ghost_at((3, 1), Hunter(), RIGHT)
    ghost.progress = 0.25
    before = ghost.position
    ghost.frighten()
    assert ghost.direction is LEFT
    assert ghost.position == pytest.approx(before)


def test_edible_ghost_runs_away(wide_grid: Grid) -> None:
    """At a crossing it takes the exit farthest from the player.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    ghost = ghost_at((5, 1))
    ghost.frighten()
    player = player_at((2, 1))
    ghost.update(STEP, wide_grid, player, random.Random(1))
    far = wide_grid.distances(player.tile)
    assert ghost.direction is not None
    best = max(far[neighbor((5, 1), d)] for d in (LEFT, DOWN, RIGHT))
    assert far[neighbor((5, 1), ghost.direction)] == best


def test_calm_makes_a_ghost_chase_again() -> None:
    """An edible ghost goes back to chasing."""
    ghost = ghost_at((5, 1))
    ghost.frighten()
    ghost.calm()
    assert ghost.mode is GhostMode.CHASE


def test_eaten_ghost_waits_then_respawns(wide_grid: Grid) -> None:
    """Out of play for the delay, then back home, chasing.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    ghost = ghost_at((1, 1))
    ghost.tile = (5, 1)
    ghost.frighten()
    ghost.eat()
    player = player_at((9, 3))
    rng = random.Random(1)
    ghost.update(RESPAWN_DELAY - 0.5, wide_grid, player, rng)
    assert not ghost.in_play and ghost.tile == (5, 1)
    ghost.update(0.6, wide_grid, player, rng)
    assert ghost.in_play and ghost.tile == (1, 1)
    assert ghost.mode is GhostMode.CHASE
