"""Tests for the player."""

import pytest

from pacman.maze import Grid
from pacman.player import PLAYER_SPEED, Direction, Player

TILE = 1 / PLAYER_SPEED


def test_new_player_stands_still_with_lives_and_no_score() -> None:
    """A new player is at rest on its tile with its lives and score 0."""
    player = Player(3, (5, 1))
    assert (player.lives, player.score, player.tile) == (3, 0, (5, 1))
    assert player.direction is None and player.position == (5.0, 1.0)
    assert not player.out_of_lives


def test_life_lost_goes_back_to_spawn_keeping_score(wide_grid: Grid) -> None:
    """Losing a life respawns at rest without touching the score.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    player = Player(3, (3, 1))
    player.score = 120
    player.steer(Direction.RIGHT)
    player.update(TILE * 2.5, wide_grid)
    player.lose_life((5, 1))
    assert (player.lives, player.score) == (2, 120)
    assert player.position == (5.0, 1.0)
    assert player.direction is None and player.queued is None


def test_last_life_lost_reports_out_of_lives() -> None:
    """With one life, losing it leaves zero and out_of_lives."""
    player = Player(1, (5, 1))
    player.lose_life((5, 1))
    assert player.lives == 0 and player.out_of_lives


def test_moving_along_a_corridor(wide_grid: Grid) -> None:
    """The player advances one tile per tile-time.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    player = Player(3, (3, 1))
    player.steer(Direction.RIGHT)
    assert player.update(TILE * 2, wide_grid) == [(4, 1), (5, 1)]
    assert player.tile == (5, 1)


def test_wall_ahead_stops_the_player(wide_grid: Grid) -> None:
    """The player stops on the last corridor tile before a wall.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    player = Player(3, (8, 1))
    player.steer(Direction.RIGHT)
    assert player.update(TILE * 5, wide_grid) == [(9, 1)]
    assert player.position == (9.0, 1.0) and player.direction is None


def test_direction_into_a_wall_from_rest(wide_grid: Grid) -> None:
    """A blocked direction leaves the player where it is.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    player = Player(3, (3, 1))
    player.steer(Direction.UP)
    assert player.update(TILE * 3, wide_grid) == []
    assert player.position == (3.0, 1.0)


def test_turn_waits_for_the_next_opening(wide_grid: Grid) -> None:
    """A queued turn is taken at the first tile where it is possible.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    player = Player(3, (3, 1))
    player.steer(Direction.RIGHT)
    player.update(TILE / 2, wide_grid)
    player.steer(Direction.DOWN)
    player.update(TILE * 2, wide_grid)
    assert player.tile == (5, 1) and player.direction is Direction.DOWN
    assert player.position == pytest.approx((5.0, 1.5))


def test_new_request_replaces_the_queued_one(wide_grid: Grid) -> None:
    """Only the last blocked request stays queued.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    player = Player(3, (3, 1))
    player.steer(Direction.UP)
    player.steer(Direction.DOWN)
    assert player.queued is Direction.DOWN


def test_halfway_between_tiles(wide_grid: Grid) -> None:
    """Half a tile of travel gives a fractional position.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    player = Player(3, (5, 1))
    player.steer(Direction.RIGHT)
    player.update(TILE / 2, wide_grid)
    assert player.position == (5.5, 1.0)


def test_reversal_between_tiles_does_not_jump(wide_grid: Grid) -> None:
    """Reversing mid-tile keeps the position and turns around.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    player = Player(3, (3, 1))
    player.steer(Direction.RIGHT)
    player.update(TILE / 2, wide_grid)
    player.steer(Direction.LEFT)
    assert player.position == (3.5, 1.0)
    assert player.direction is Direction.LEFT
    player.update(TILE / 2, wide_grid)
    assert player.position == (3.0, 1.0)


def test_same_total_time_gives_the_same_place(wide_grid: Grid) -> None:
    """One big update and many small ones end in the same state.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    whole, sliced = Player(3, (1, 1)), Player(3, (1, 1))
    for player in (whole, sliced):
        player.steer(Direction.RIGHT)
        player.update(TILE / 10, wide_grid)
        player.steer(Direction.DOWN)
    whole.update(0.55, wide_grid)
    for _ in range(60):
        sliced.update(0.55 / 60, wide_grid)
    assert whole.tile == sliced.tile
    assert whole.direction is sliced.direction
    assert whole.position == pytest.approx(sliced.position)


def test_opposite_directions() -> None:
    """Each direction has its opposite."""
    assert Direction.UP.opposite is Direction.DOWN
    assert Direction.LEFT.opposite is Direction.RIGHT


def test_facing_follows_the_last_direction_walked(wide_grid: Grid) -> None:
    """Facing starts right, follows turns and survives stopping.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    player = Player(3, (3, 1))
    assert Player(3, (3, 1)).facing is Direction.RIGHT
    player.steer(Direction.LEFT)
    player.update(TILE, wide_grid)
    assert player.facing is Direction.LEFT
    player.steer(Direction.RIGHT)
    player.update(TILE / 2, wide_grid)
    player.steer(Direction.LEFT)
    assert player.facing is Direction.LEFT
    player.update(TILE * 20, wide_grid)
    assert player.direction is None and player.facing is Direction.LEFT
    player.respawn((5, 1))
    assert player.facing is Direction.LEFT
