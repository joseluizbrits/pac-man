"""Tests for pellets and the level."""

import dataclasses
import random

from pacman.cheats import Cheats
from pacman.config import GameConfig, LevelConfig
from pacman.ghost import RESPAWN_DELAY, GhostMode
from pacman.level import EDIBLE_TIME, Level, Pellet, Pellets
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


def make_level(
    grid: Grid, pacgum: int = 500, ghosts: bool = False
) -> Level:
    """Build a level with the test configuration, without ghosts by default.

    Args:
        grid: Grid of the level.
        pacgum: Most pacgums to place.
        ghosts: Whether to keep the four ghosts.

    Returns:
        The level.
    """
    config = dataclasses.replace(CONFIG, pacgum=pacgum)
    level = Level(grid, Player(config.lives, grid.spawn), config, 7, Cheats())
    if not ghosts:
        level.ghosts.clear()
    return level


def test_super_pacgums_fill_the_corners(wide_grid: Grid) -> None:
    """There is one super-pacgum in each of the four corners.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    pellets = Pellets(wide_grid, 500, 1)
    assert pellets.super_pacgums == set(wide_grid.corners)
    assert len(pellets.super_pacgums) == 4


def test_fewer_corridors_than_the_limit_are_all_filled(
    wide_grid: Grid,
) -> None:
    """Every free corridor tile gets a pacgum when below the limit.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    pellets = Pellets(wide_grid, 500, 1)
    free = wide_grid.floor - set(wide_grid.corners) - {wide_grid.spawn}
    assert pellets.pacgums == free


def test_more_corridors_than_the_limit_are_sampled(wide_grid: Grid) -> None:
    """Exactly limit pacgums are placed on free corridor tiles.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    pellets = Pellets(wide_grid, 5, 1)
    free = wide_grid.floor - set(wide_grid.corners) - {wide_grid.spawn}
    assert len(pellets.pacgums) == 5 and pellets.pacgums <= free


def test_same_seed_gives_the_same_pacgums(wide_grid: Grid) -> None:
    """The sample depends only on the seed, not on the global random.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    first = Pellets(wide_grid, 5, 1).pacgums
    random.seed(99)
    second = Pellets(wide_grid, 5, 1).pacgums
    assert first == second


def test_pellets_do_not_touch_the_global_random(wide_grid: Grid) -> None:
    """Placing pellets leaves the global generator untouched.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    random.seed(5)
    expected = random.random()
    random.seed(5)
    Pellets(wide_grid, 5, 1)
    assert random.random() == expected


def test_spawn_has_no_pellet(wide_grid: Grid) -> None:
    """Neither kind of pellet starts on the spawn.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    pellets = Pellets(wide_grid, 500, 1)
    assert wide_grid.spawn not in pellets.pacgums | pellets.super_pacgums


def test_eating_a_pacgum_gives_points(wide_grid: Grid) -> None:
    """Reaching a pacgum removes it and adds its points.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    level = make_level(wide_grid)
    level.steer(Direction.LEFT)
    assert level.update(TILE) == [Pellet.PACGUM]
    assert level.player.score == 10
    assert (4, 1) not in level.pellets.pacgums


def test_eating_a_super_pacgum_reports_the_power_up(
    wide_grid: Grid,
) -> None:
    """A long update eats every pellet on the way, super-pacgum last.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    level = make_level(wide_grid)
    level.steer(Direction.LEFT)
    eaten = level.update(TILE * 4)
    assert eaten == [Pellet.PACGUM] * 3 + [Pellet.SUPER_PACGUM]
    assert level.player.score == 3 * 10 + 50


def test_empty_tile_gives_nothing(wide_grid: Grid) -> None:
    """Crossing an already eaten tile does not change the score.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    level = make_level(wide_grid)
    level.steer(Direction.LEFT)
    level.update(TILE)
    level.steer(Direction.RIGHT)
    level.update(TILE)
    assert level.player.score == 10


def test_last_pellet_clears_the_level(wide_grid: Grid) -> None:
    """Eating the last pellet clears the level.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    level = make_level(wide_grid)
    level.pellets.pacgums = {(4, 1)}
    level.pellets.super_pacgums = set()
    assert not level.cleared
    level.steer(Direction.LEFT)
    level.update(TILE)
    assert level.cleared


def test_super_pacgum_left_keeps_the_level_open(wide_grid: Grid) -> None:
    """A single remaining super-pacgum means the level is not cleared.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    level = make_level(wide_grid)
    level.pellets.pacgums = set()
    assert not level.cleared


def test_losing_a_life_sends_the_player_to_the_spawn(
    wide_grid: Grid,
) -> None:
    """The level respawns the player, keeping score and pellets.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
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
    """Steering through the level moves its player.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    level = make_level(wide_grid)
    level.steer(Direction.RIGHT)
    level.update(TILE)
    assert level.player.tile == (6, 1)


def test_elapsed_time_counts_updates(wide_grid: Grid) -> None:
    """The level adds up the time it is updated for.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    level = make_level(wide_grid)
    level.update(0.5)
    level.update(0.25)
    assert level.elapsed == 0.75
    assert level.remaining_time == 89.25


def test_remaining_time_stops_at_zero(wide_grid: Grid) -> None:
    """Time left never goes negative.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    level = make_level(wide_grid)
    level.elapsed = 100
    assert level.remaining_time == 0.0


def test_each_corner_holds_a_chasing_ghost(wide_grid: Grid) -> None:
    """A level starts with four ghosts, one per corner, none edible.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    level = make_level(wide_grid, ghosts=True)
    assert {g.tile for g in level.ghosts} == set(wide_grid.corners)
    assert len(level.ghosts) == 4
    assert all(g.mode is GhostMode.CHASE for g in level.ghosts)


def test_same_seed_gives_the_same_ghost_walk() -> None:
    """Two levels with the same seed and keys end in the same state."""
    grid = generate_grid(LevelConfig(21, 15), 42)
    ends = []
    for _ in range(2):
        level = make_level(grid, ghosts=True)
        level.steer(Direction.LEFT)
        for _ in range(600):
            level.update(1 / 120)
        ends.append(([(g.tile, g.progress) for g in level.ghosts],
                     level.player.lives, level.player.position))
    assert ends[0] == ends[1]


def test_str_marks_the_ghosts() -> None:
    """The ASCII drawing shows four ghosts and the player."""
    grid = generate_grid(LevelConfig(21, 15), 42)
    text = str(make_level(grid, ghosts=True))
    assert text.count("G") == 4 and text.count("P") == 1


def eat_super_pacgum(level: Level) -> None:
    """Put a super-pacgum next to the spawn and walk the player onto it.

    Args:
        level: Level to act on.
    """
    level.pellets.pacgums.clear()
    level.pellets.super_pacgums = {(4, 1)}
    level.steer(Direction.LEFT)
    level.update(TILE)


def test_super_pacgum_makes_every_ghost_edible(wide_grid: Grid) -> None:
    """Eating a super-pacgum frightens all ghosts for the effect time.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    level = make_level(wide_grid, ghosts=True)
    eat_super_pacgum(level)
    assert all(g.mode is GhostMode.EDIBLE for g in level.ghosts)
    assert level.edible_time == EDIBLE_TIME


def test_edible_effect_ends(wide_grid: Grid) -> None:
    """When the time runs out the ghosts chase again.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    level = make_level(wide_grid, ghosts=True)
    eat_super_pacgum(level)
    level.update(EDIBLE_TIME)
    assert level.edible_time == 0
    assert all(g.mode is GhostMode.CHASE for g in level.ghosts)


def test_second_super_pacgum_restarts_the_effect(wide_grid: Grid) -> None:
    """Eating another one while edible resets the timer.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    level = make_level(wide_grid, ghosts=True)
    eat_super_pacgum(level)
    level.edible_time = 3.0
    level.pellets.super_pacgums.add((3, 1))
    level.update(TILE)
    assert level.edible_time == EDIBLE_TIME


def test_eating_an_edible_ghost_scores(wide_grid: Grid) -> None:
    """Touching an edible ghost gives points and removes it.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    level = make_level(wide_grid, ghosts=True)
    ghost = level.ghosts[0]
    ghost.frighten()
    ghost.tile = level.player.tile
    level.update(1 / 120)
    assert level.player.score == 200
    assert not ghost.in_play
    assert level.player.lives == 3


def test_touching_a_chasing_ghost_costs_a_life(wide_grid: Grid) -> None:
    """The player loses a life; everyone goes back to their start.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    level = make_level(wide_grid, ghosts=True)
    level.player.score = 120
    level.ghosts[0].tile = level.player.tile
    level.update(1 / 120)
    assert (level.player.lives, level.player.score) == (2, 120)
    assert level.player.position == (5.0, 1.0)
    assert [g.tile for g in level.ghosts] == list(wide_grid.corners)
    assert level.edible_time == 0 and not level.over


def test_last_life_ends_the_level(wide_grid: Grid) -> None:
    """A touch on the last life leaves the player without lives.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    level = make_level(wide_grid, ghosts=True)
    level.player.lives = 1
    level.ghosts[0].tile = level.player.tile
    level.update(1 / 120)
    assert level.over


def test_time_running_out_costs_a_life(wide_grid: Grid) -> None:
    """At zero the player loses a life, goes home and the clock restarts.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    level = make_level(wide_grid, ghosts=True)
    level.pellets.eat(next(iter(level.pellets.pacgums)))
    left = level.pellets.remaining
    level.player.tile = (6, 1)
    level.elapsed = level.time_limit - 0.01
    level.update(0.02)
    assert level.player.lives == CONFIG.lives - 1
    assert level.player.tile == wide_grid.spawn
    assert [g.tile for g in level.ghosts] == list(wide_grid.corners)
    assert level.pellets.remaining == left
    assert level.remaining_time == level.time_limit


def test_time_running_out_on_the_last_life_ends_the_level(
    wide_grid: Grid,
) -> None:
    """Running out of time with one life left leaves no lives.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    level = make_level(wide_grid)
    level.player.lives = 1
    level.update(level.time_limit)
    assert level.over


def test_ghost_touch_keeps_the_clock(wide_grid: Grid) -> None:
    """Losing a life to a ghost does not restart the time.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    level = make_level(wide_grid, ghosts=True)
    level.ghosts[0].tile = level.player.tile
    level.update(0.05)
    assert level.player.lives == CONFIG.lives - 1
    assert level.elapsed == 0.05


def test_invincible_player_survives_a_ghost_touch(wide_grid: Grid) -> None:
    """Invincible: a chasing ghost's touch changes nothing.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    level = make_level(wide_grid, ghosts=True)
    level.cheats.invincible = True
    level.ghosts[0].tile = level.player.tile
    level.update(1 / 120)
    assert level.player.lives == CONFIG.lives
    assert level.player.tile == wide_grid.spawn
    assert level.ghosts[0].tile != wide_grid.corners[0]


def test_invincible_player_survives_the_time_limit(wide_grid: Grid) -> None:
    """Invincible: at zero the clock restarts and no life is lost.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    level = make_level(wide_grid)
    level.cheats.invincible = True
    level.player.lives = 1
    level.update(level.time_limit)
    assert level.player.lives == 1 and not level.over
    assert level.remaining_time == level.time_limit


def test_invincible_player_still_eats_edible_ghosts(wide_grid: Grid) -> None:
    """Invincible: an edible ghost is eaten for points as usual.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    level = make_level(wide_grid, ghosts=True)
    level.cheats.invincible = True
    ghost = level.ghosts[0]
    ghost.frighten()
    ghost.tile = level.player.tile
    level.update(1 / 120)
    assert level.player.score == CONFIG.points_per_ghost
    assert not ghost.in_play


def test_frozen_ghosts_stay_put(wide_grid: Grid) -> None:
    """Frozen ghosts: no ghost moves in a second of play.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    level = make_level(wide_grid, ghosts=True)
    level.cheats.frozen = True
    before = [g.position for g in level.ghosts]
    for _ in range(120):
        level.update(1 / 120)
    assert [g.position for g in level.ghosts] == before


def test_frozen_ghosts_walk_again_when_unfrozen(wide_grid: Grid) -> None:
    """Unfreeze: ghosts resume from where they stopped.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    level = make_level(wide_grid, ghosts=True)
    level.cheats.frozen = True
    level.update(1.0)
    level.cheats.frozen = False
    level.update(0.2)
    assert any(g.position != (float(g.home[0]), float(g.home[1]))
               for g in level.ghosts)


def test_frozen_ghost_still_touches_the_player(wide_grid: Grid) -> None:
    """A frozen ghost on the player still costs a life.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    level = make_level(wide_grid, ghosts=True)
    level.cheats.frozen = True
    level.ghosts[0].tile = level.player.tile
    level.update(1 / 120)
    assert level.player.lives == CONFIG.lives - 1


def test_frozen_eaten_ghost_does_not_respawn(wide_grid: Grid) -> None:
    """Frozen: an eaten ghost's wait does not run down.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    level = make_level(wide_grid, ghosts=True)
    level.cheats.frozen = True
    ghost = level.ghosts[0]
    ghost.eat()
    level.update(RESPAWN_DELAY + 1)
    assert not ghost.in_play
