"""Tests for the game: level sequence, seeds and phases."""

import dataclasses
import random

import pytest

from pacman.config import GameConfig, LevelConfig
from pacman.game import CLEAR_DELAY, Game, Phase
from pacman.level import Level
from pacman.maze import Grid
from pacman.player import PLAYER_SPEED, Direction

CONFIG = GameConfig(
    highscore_filename="highscores.json",
    levels=(LevelConfig(14, 10),) * 10,
    lives=3,
    pacgum=500,
    points_per_pacgum=10,
    points_per_super_pacgum=50,
    points_per_ghost=200,
    seed=42,
    level_max_time=90,
)


def clear(game: Game) -> None:
    """Eat every pellet of the current level and update once.

    Args:
        game: Game to act on.
    """
    game.level.pellets.pacgums.clear()
    game.level.pellets.super_pacgums.clear()
    game.update(0.01)


def next_level(game: Game) -> None:
    """Clear the level and wait out the pause.

    Args:
        game: Game to act on.
    """
    clear(game)
    game.update(CLEAR_DELAY)


def test_game_starts_on_level_one() -> None:
    """The game starts playing level 1 with the configured lives."""
    game = Game(CONFIG, random.Random(1))
    assert (game.number, game.phase) == (1, Phase.PLAYING)
    assert game.player.lives == 3


def test_sizes_follow_the_configuration() -> None:
    """Each level uses the size of its own entry."""
    levels = (LevelConfig(14, 10), LevelConfig(20, 12)) + (
        LevelConfig(14, 10),) * 8
    game = Game(dataclasses.replace(CONFIG, levels=levels), random.Random(1))
    assert game.level.grid.width == 29
    next_level(game)
    assert (game.level.grid.width, game.level.grid.height) == (41, 25)


def test_first_level_is_fixed() -> None:
    """Two games have the same first maze, whatever their rng."""
    first = Game(CONFIG, random.Random(1))
    second = Game(CONFIG, random.Random(2))
    assert first.seed == second.seed == CONFIG.seed
    assert str(first.level.grid) == str(second.level.grid)


def test_later_levels_come_from_the_rng() -> None:
    """Level 2 seeds follow the game rng and differ between rngs."""
    seeds = []
    for number in (1, 2):
        game = Game(CONFIG, random.Random(number))
        next_level(game)
        seeds.append(game.seed)
    assert seeds[0] != seeds[1]
    again = Game(CONFIG, random.Random(1))
    next_level(again)
    assert again.seed == seeds[0]


def test_clearing_a_level_pauses_then_starts_the_next() -> None:
    """After the pause the next level begins with full time."""
    game = Game(CONFIG, random.Random(1))
    game.level.update(30)
    clear(game)
    assert game.phase is Phase.CLEARED and game.number == 1
    game.update(CLEAR_DELAY / 2)
    assert game.phase is Phase.CLEARED
    game.update(CLEAR_DELAY)
    assert (game.number, game.phase) == (2, Phase.PLAYING)
    assert game.level.remaining_time == CONFIG.level_max_time


def test_keys_are_ignored_during_the_pause() -> None:
    """A direction pressed between levels does not move the next start."""
    game = Game(CONFIG, random.Random(1))
    clear(game)
    game.steer(Direction.LEFT)
    game.update(CLEAR_DELAY)
    game.update(0.5)
    assert game.level.player.tile == game.level.grid.spawn


def test_score_and_lives_carry_over() -> None:
    """The next level starts with the same score and lives."""
    game = Game(CONFIG, random.Random(1))
    game.player.score = 3000
    game.player.lives = 2
    next_level(game)
    assert (game.player.score, game.player.lives) == (3000, 2)
    assert game.level.player is game.player


def test_clearing_the_last_level_wins() -> None:
    """The last level cleared ends the game with a win and stops it."""
    game = Game(CONFIG, random.Random(1))
    for _ in range(9):
        next_level(game)
    assert game.number == 10
    clear(game)
    assert (game.phase, game.finished) == (Phase.WON, True)
    elapsed = game.level.elapsed
    game.update(5)
    assert game.level.elapsed == elapsed and game.number == 10


@pytest.mark.parametrize("passed", [0, 2])
def test_last_life_loses_on_any_level(passed: int) -> None:
    """Losing the last life ends the game on the current level.

    Args:
        passed: Number of levels cleared before losing.
    """
    game = Game(CONFIG, random.Random(1))
    for _ in range(passed):
        next_level(game)
    game.player.lives = 1
    game.level.lose_life()
    game.update(0.01)
    assert (game.phase, game.finished) == (Phase.LOST, True)
    assert game.number == passed + 1


def test_new_game_has_no_cheats() -> None:
    """New game: cheat mode and effects are off, speed is normal."""
    game = Game(CONFIG, random.Random(0))
    assert not game.cheats.enabled and game.cheats.labels() == []
    assert game.player.speed == PLAYER_SPEED


def test_turning_cheats_off_restores_the_speed() -> None:
    """Turn off clears the effects, including the speed boost."""
    game = Game(CONFIG, random.Random(0))
    game.toggle_cheats()
    game.toggle_fast()
    game.toggle_invincible()
    game.toggle_cheats()
    assert not game.cheats.enabled and game.cheats.labels() == []
    assert game.player.speed == PLAYER_SPEED


def test_speed_boost_doubles_the_distance(wide_grid: Grid) -> None:
    """Faster player: twice the tiles in the same time.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.
    """
    walked = []
    for fast in (False, True):
        game = Game(CONFIG, random.Random(0))
        game.level = Level(wide_grid, game.player, CONFIG, 7, game.cheats)
        game.level.ghosts.clear()
        if fast:
            game.toggle_fast()
        game.steer(Direction.RIGHT)
        game.player.update(0.25, wide_grid)
        walked.append(game.player.position[0] - 5.0)
    assert walked[1] == pytest.approx(2 * walked[0])


def test_toggles_flip_their_effects() -> None:
    """Invincibility and freeze switch on and off."""
    game = Game(CONFIG, random.Random(0))
    game.toggle_invincible()
    game.toggle_frozen()
    assert game.cheats.labels() == ["INVINCIBLE", "FROZEN"]
    game.toggle_invincible()
    game.toggle_frozen()
    assert game.cheats.labels() == []


def test_extra_life() -> None:
    """One more life: 3 becomes 4."""
    game = Game(CONFIG, random.Random(0))
    game.add_life()
    assert game.player.lives == 4


def test_extra_life_stops_at_the_maximum() -> None:
    """At the maximum: 9 lives stay 9."""
    game = Game(CONFIG, random.Random(0))
    game.player.lives = 9
    game.add_life()
    assert game.player.lives == 9


def test_skip_level_gives_no_points() -> None:
    """Skip a level: cleared message, same score, then level 3."""
    game = Game(CONFIG, random.Random(0))
    game.number = 2
    game.player.score = 300
    game.skip_level()
    assert game.phase is Phase.CLEARED
    assert game.player.score == 300
    game.update(CLEAR_DELAY)
    assert game.number == 3 and not game.finished


def test_skip_the_last_level_wins() -> None:
    """Skip the last level: the game is won."""
    game = Game(CONFIG, random.Random(0))
    game.number = len(CONFIG.levels)
    game.skip_level()
    assert game.phase is Phase.WON


def test_skip_during_the_wait_does_nothing_more() -> None:
    """Between levels, skip is ignored and the wait is not reset."""
    game = Game(CONFIG, random.Random(0))
    game.skip_level()
    game.update(CLEAR_DELAY / 2)
    game.skip_level()
    game.update(CLEAR_DELAY / 2)
    assert game.number == 2 and game.phase is Phase.PLAYING


def test_effects_last_into_the_next_level() -> None:
    """Next level: invincibility is still on."""
    game = Game(CONFIG, random.Random(0))
    game.toggle_cheats()
    game.toggle_invincible()
    game.skip_level()
    game.update(CLEAR_DELAY)
    assert game.number == 2 and game.level.cheats.invincible
