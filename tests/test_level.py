"""Tests for pellets and the level."""

import dataclasses
import random

from pacman.config import GameConfig, LevelConfig
from pacman.level import Level, Pellet, Pellets
from pacman.maze import Grid, generate_grid
from pacman.player import PLAYER_SPEED, Direction, Player

TILE = 1 / PLAYER_SPEED
CONFIG = GameConfig(
    highscore_filename="highscores.json",
    levels=(LevelConfig(21, 15),) * 10,
    lives=3,
    pacgum=500,
    points_per_pacgum=10,
    points_per_super_pacgum=50,
    points_per_ghost=200,
    seed=42,
    level_max_time=90,
)


def make_level(grid: Grid, pacgum: int = 500) -> Level:
    """Build a level with the test configuration and a pacgum limit."""
    config = dataclasses.replace(CONFIG, pacgum=pacgum)
    return Level(grid, Player(config.lives, grid.spawn), config, 7)


def test_super_pacgums_fill_the_corners(wide_grid: Grid) -> None:
    """There is one super-pacgum in each of the four corners."""
    pellets = Pellets(wide_grid, 500, 1)
    assert pellets.super_pacgums == set(wide_grid.corners)
    assert len(pellets.super_pacgums) == 4


def test_fewer_corridors_than_the_limit_are_all_filled(
    wide_grid: Grid,
) -> None:
    """Every free corridor tile gets a pacgum when below the limit."""
    pellets = Pellets(wide_grid, 500, 1)
    free = wide_grid.floor - set(wide_grid.corners) - {wide_grid.spawn}
    assert pellets.pacgums == free


def test_more_corridors_than_the_limit_are_sampled(wide_grid: Grid) -> None:
    """Exactly limit pacgums are placed on free corridor tiles."""
    pellets = Pellets(wide_grid, 5, 1)
    free = wide_grid.floor - set(wide_grid.corners) - {wide_grid.spawn}
    assert len(pellets.pacgums) == 5 and pellets.pacgums <= free


def test_same_seed_gives_the_same_pacgums(wide_grid: Grid) -> None:
    """The sample depends only on the seed, not on the global random."""
    first = Pellets(wide_grid, 5, 1).pacgums
    random.seed(99)
    second = Pellets(wide_grid, 5, 1).pacgums
    assert first == second


def test_pellets_do_not_touch_the_global_random(wide_grid: Grid) -> None:
    """Placing pellets leaves the global generator untouched."""
    random.seed(5)
    expected = random.random()
    random.seed(5)
    Pellets(wide_grid, 5, 1)
    assert random.random() == expected


def test_spawn_has_no_pellet(wide_grid: Grid) -> None:
    """Neither kind of pellet starts on the spawn."""
    pellets = Pellets(wide_grid, 500, 1)
    assert wide_grid.spawn not in pellets.pacgums | pellets.super_pacgums


def test_eating_a_pacgum_gives_points(wide_grid: Grid) -> None:
    """Reaching a pacgum removes it and adds its points."""
    level = make_level(wide_grid)
    level.steer(Direction.LEFT)
    assert level.update(TILE) == [Pellet.PACGUM]
    assert level.player.score == 10
    assert (4, 1) not in level.pellets.pacgums


def test_eating_a_super_pacgum_reports_the_power_up(
    wide_grid: Grid,
) -> None:
    """A long update eats every pellet on the way, super-pacgum last."""
    level = make_level(wide_grid)
    level.steer(Direction.LEFT)
    eaten = level.update(TILE * 4)
    assert eaten == [Pellet.PACGUM] * 3 + [Pellet.SUPER_PACGUM]
    assert level.player.score == 3 * 10 + 50


def test_empty_tile_gives_nothing(wide_grid: Grid) -> None:
    """Crossing an already eaten tile does not change the score."""
    level = make_level(wide_grid)
    level.steer(Direction.LEFT)
    level.update(TILE)
    level.steer(Direction.RIGHT)
    level.update(TILE)
    assert level.player.score == 10


def test_last_pellet_clears_the_level(wide_grid: Grid) -> None:
    """Eating the last pellet clears the level."""
    level = make_level(wide_grid)
    level.pellets.pacgums = {(4, 1)}
    level.pellets.super_pacgums = set()
    assert not level.cleared
    level.steer(Direction.LEFT)
    level.update(TILE)
    assert level.cleared


def test_super_pacgum_left_keeps_the_level_open(wide_grid: Grid) -> None:
    """A single remaining super-pacgum means the level is not cleared."""
    level = make_level(wide_grid)
    level.pellets.pacgums = set()
    assert not level.cleared


def test_losing_a_life_sends_the_player_to_the_spawn(
    wide_grid: Grid,
) -> None:
    """The level respawns the player, keeping score and pellets."""
    level = make_level(wide_grid)
    level.steer(Direction.LEFT)
    level.update(TILE * 2)
    left = level.pellets.remaining
    level.lose_life()
    assert level.player.position == (5.0, 1.0)
    assert (level.player.lives, level.player.score) == (2, 20)
    assert level.pellets.remaining == left


def test_str_draws_the_real_first_level() -> None:
    """The 21x15 seed 42 level shows 42 pacgums and four super-pacgums."""
    grid = generate_grid(LevelConfig(21, 15), 42)
    text = str(make_level(grid, pacgum=42))
    assert len(text.splitlines()) == 31
    assert text.count("P") == 1 and text.count("o") == 4
    assert text.count(".") == 42


def test_level_steers_its_player(wide_grid: Grid) -> None:
    """Steering through the level moves its player."""
    level = make_level(wide_grid)
    level.steer(Direction.RIGHT)
    level.update(TILE)
    assert level.player.tile == (6, 1)


def test_elapsed_time_counts_updates(wide_grid: Grid) -> None:
    """The level adds up the time it is updated for."""
    level = make_level(wide_grid)
    level.update(0.5)
    level.update(0.25)
    assert level.elapsed == 0.75
    assert level.remaining_time(90) == 89.25


def test_remaining_time_stops_at_zero(wide_grid: Grid) -> None:
    """Time left never goes negative."""
    level = make_level(wide_grid)
    level.update(100)
    assert level.remaining_time(90) == 0.0
