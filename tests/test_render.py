"""Tests for level and HUD drawing (SDL dummy video driver)."""

import dataclasses
from collections.abc import Iterator

import pytest

from pacman.cheats import Cheats
from pacman.config import GameConfig, LevelConfig
from pacman.gfx import Window
from pacman.level import Level
from pacman.maze import Grid, generate_grid
from pacman.player import PLAYER_SPEED, Direction, Player
from pacman.render import (
    HUD_HEIGHT,
    WINDOW_HEIGHT,
    WINDOW_WIDTH,
    Hud,
    Layout,
    Renderer,
    format_time,
)

TILE_TIME = 1 / PLAYER_SPEED
BLACK = (0, 0, 0)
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


@pytest.fixture
def window() -> Iterator[Window]:
    """Open a dummy-driver window the size of the game window.

    Yields:
        The open window, closed after the test.
    """
    with Window(WINDOW_WIDTH, WINDOW_HEIGHT, "test") as opened:
        yield opened


def pixel(window: Window, x: int, y: int) -> tuple[int, int, int]:
    """Read one pixel of the window screen.

    Args:
        window: Open test window.
        x: Window column.
        y: Window row.

    Returns:
        The RGB color of the pixel.
    """
    assert window._screen is not None
    color = window._screen.get_at((x, y))
    return color.r, color.g, color.b


def centre(layout: Layout, x: float, y: float) -> tuple[int, int]:
    """Return the window pixel at the middle of a tile-space point's tile.

    Args:
        layout: Layout of the drawn level.
        x: Column in fractional tiles.
        y: Row in fractional tiles.

    Returns:
        The window pixel at the middle of the tile.
    """
    left, top = layout.pixel(x, y)
    return left + layout.tile // 2, top + layout.tile // 2


def make_level(grid: Grid, ghosts: bool = False) -> Level:
    """Build a level on a grid, without ghosts unless asked.

    Args:
        grid: Grid of the level.
        ghosts: Whether to keep the four ghosts.

    Returns:
        The level.
    """
    config = dataclasses.replace(CONFIG)
    level = Level(grid, Player(config.lives, grid.spawn), config, 7, Cheats())
    if not ghosts:
        level.ghosts.clear()
    return level


def drawn(window: Window, level: Level) -> Layout:
    """Draw one frame of a level and return its layout.

    Args:
        window: Open test window.
        level: Level to act on.

    Returns:
        The layout used to draw it.
    """
    renderer = Renderer(window, level.grid)
    window.clear()
    renderer.draw(level)
    return Layout(level.grid.width, level.grid.height)


def test_default_level_fits_and_is_centered() -> None:
    """A 43x31 grid gets 23 px tiles, centered below the HUD."""
    layout = Layout(43, 31)
    assert layout.tile == 23
    assert layout.left == (WINDOW_WIDTH - 43 * 23) // 2
    area = WINDOW_HEIGHT - HUD_HEIGHT
    assert layout.top == HUD_HEIGHT + (area - 31 * 23) // 2
    assert layout.left + 43 * 23 <= WINDOW_WIDTH
    assert layout.top + 31 * 23 <= WINDOW_HEIGHT


def test_largest_level_fits_with_readable_tiles() -> None:
    """An 81x61 grid still fits, with tiles of at least 8 px."""
    layout = Layout(81, 61)
    assert layout.tile >= 8
    assert layout.left >= 0 and layout.top >= HUD_HEIGHT
    assert layout.left + 81 * layout.tile <= WINDOW_WIDTH
    assert layout.top + 61 * layout.tile <= WINDOW_HEIGHT


def test_pellets_and_walls_are_drawn(window: Window, wide_grid: Grid) -> None:
    """Pacgums and bigger super-pacgums sit in the middle of their tiles.

    Args:
        window: Open test window.
        wide_grid: 11x5 test grid with two linked corridors.
    """
    level = make_level(wide_grid)
    layout = drawn(window, level)
    wall = pixel(window, *centre(layout, 0, 0))
    pacgum = pixel(window, *centre(layout, 4, 1))
    super_pacgum = pixel(window, *centre(layout, 1, 1))
    assert wall != BLACK and pacgum != BLACK and super_pacgum != BLACK
    assert pixel(window, *centre(layout, 3, 1)) == pacgum
    for tile, lit in (((1, 1), True), ((4, 1), False)):
        x, y = centre(layout, *tile)
        assert (pixel(window, x + 20, y) != BLACK) is lit


def test_eaten_pellet_disappears(window: Window, wide_grid: Grid) -> None:
    """After the player eats a pacgum, its tile draws empty.

    Args:
        window: Open test window.
        wide_grid: 11x5 test grid with two linked corridors.
    """
    level = make_level(wide_grid)
    level.steer(Direction.LEFT)
    level.update(TILE_TIME)
    level.steer(Direction.RIGHT)
    level.update(TILE_TIME * 4)
    layout = drawn(window, level)
    assert pixel(window, *centre(layout, 4, 1)) == BLACK


def test_player_is_drawn_between_tiles(
    window: Window, wide_grid: Grid
) -> None:
    """Half a tile of walking moves the sprite half a tile.

    Args:
        window: Open test window.
        wide_grid: 11x5 test grid with two linked corridors.
    """
    level = make_level(wide_grid)
    level.pellets.pacgums.clear()
    level.steer(Direction.RIGHT)
    level.update(TILE_TIME / 2)
    layout = drawn(window, level)
    middle = centre(layout, 5.5, 1)
    assert pixel(window, *middle) != BLACK
    assert pixel(window, layout.pixel(5, 1)[0] + 2, middle[1]) == BLACK


def test_mouth_opens_towards_the_walking_direction(
    window: Window, wide_grid: Grid
) -> None:
    """Walking left leaves the left side of the sprite open.

    Args:
        window: Open test window.
        wide_grid: 11x5 test grid with two linked corridors.
    """
    level = make_level(wide_grid)
    level.pellets.pacgums.clear()
    level.steer(Direction.LEFT)
    level.update(TILE_TIME / 4)
    layout = drawn(window, level)
    x, y = layout.pixel(*level.player.position)
    middle = y + layout.tile // 2
    assert pixel(window, x + layout.tile // 2 - 6, middle) == BLACK
    assert pixel(window, x + layout.tile // 2 + 6, middle) != BLACK


def test_real_maze_is_drawn_without_cuts(window: Window) -> None:
    """The 21x15 level fills its area: border wall pixels are lit.

    Args:
        window: Open test window.
    """
    grid = generate_grid(LevelConfig(21, 15), 42)
    layout = drawn(window, make_level(grid))
    assert pixel(window, layout.left, layout.top) != BLACK
    last_x = layout.left + 43 * layout.tile - 1
    last_y = layout.top + 31 * layout.tile - 1
    assert pixel(window, last_x, last_y) != BLACK


@pytest.mark.parametrize(
    ("seconds", "text"),
    [(90, "01:30"), (89.2, "01:30"), (0.4, "00:01"), (0, "00:00"),
     (3599, "59:59")],
)
def test_time_format(seconds: float, text: str) -> None:
    """Time shows as MM:SS, partial seconds rounded up.

    Args:
        seconds: Time left to format.
        text: Expected MM:SS text.
    """
    assert format_time(seconds) == text


def strip_is_lit(window: Window) -> bool:
    """Tell whether any pixel of the HUD strip is not black.

    Args:
        window: Open test window.

    Returns:
        True when the HUD was drawn.
    """
    return any(pixel(window, x, y) != BLACK
               for x in range(0, 500, 2) for y in range(0, HUD_HEIGHT, 2))


def test_hud_draws_in_the_top_strip(window: Window) -> None:
    """Drawing the HUD lights pixels in the strip above the maze.

    Args:
        window: Open test window.
    """
    window.clear()
    assert not strip_is_lit(window)
    Hud(window).draw(120, 3, 1, 90)
    assert strip_is_lit(window)


def test_cleared_message_covers_the_middle(window: Window) -> None:
    """The cleared message lights pixels near the window center.

    Args:
        window: Open test window.
    """
    window.clear()
    Hud(window).draw_cleared()
    middle_y = WINDOW_HEIGHT // 2
    assert any(pixel(window, x, y) != BLACK
               for x in range(400, 620) for y in range(middle_y - 10,
                                                       middle_y + 10))


def ghost_colors(window: Window, level: Level) -> list[tuple[int, int, int]]:
    """Draw a frame and read one body pixel of each ghost.

    Args:
        window: Open test window.
        level: Level to act on.

    Returns:
        The RGB color of each ghost, in order.
    """
    layout = drawn(window, level)
    colors = []
    for ghost in level.ghosts:
        left, top = layout.pixel(*ghost.position)
        probe = (left + layout.tile // 2, top + layout.tile * 65 // 100)
        colors.append(pixel(window, *probe))
    return colors


def ghost_level(wide_grid: Grid) -> Level:
    """Return a level with four ghosts and no super-pacgums in the way.

    Args:
        wide_grid: 11x5 test grid with two linked corridors.

    Returns:
        The level.
    """
    level = make_level(wide_grid, ghosts=True)
    level.pellets.super_pacgums.clear()
    return level


def test_each_ghost_has_its_own_color(window: Window, wide_grid: Grid) -> None:
    """The four corner ghosts are drawn in four different colors.

    Args:
        window: Open test window.
        wide_grid: 11x5 test grid with two linked corridors.
    """
    colors = ghost_colors(window, ghost_level(wide_grid))
    assert BLACK not in colors and len(set(colors)) == 4


def test_edible_ghosts_share_one_color(
    window: Window, wide_grid: Grid
) -> None:
    """Frightened ghosts all use the same color, unlike the normal ones.

    Args:
        window: Open test window.
        wide_grid: 11x5 test grid with two linked corridors.
    """
    level = ghost_level(wide_grid)
    normal = ghost_colors(window, level)
    for ghost in level.ghosts:
        ghost.frighten()
    level.edible_time = 5.0
    edible = ghost_colors(window, level)
    assert len(set(edible)) == 1 and edible[0] not in normal


def test_edible_ghosts_blink_near_the_end(
    window: Window, wide_grid: Grid
) -> None:
    """In the last seconds the edible color alternates with another.

    Args:
        window: Open test window.
        wide_grid: 11x5 test grid with two linked corridors.
    """
    level = ghost_level(wide_grid)
    for ghost in level.ghosts:
        ghost.frighten()
    seen = set()
    for time_left in (1.9, 1.6, 1.4, 1.1):
        level.edible_time = time_left
        seen.add(ghost_colors(window, level)[0])
    assert len(seen) == 2


def test_eaten_ghost_is_not_drawn(window: Window, wide_grid: Grid) -> None:
    """A ghost out of play leaves its tile empty.

    Args:
        window: Open test window.
        wide_grid: 11x5 test grid with two linked corridors.
    """
    level = ghost_level(wide_grid)
    level.pellets.pacgums.clear()
    level.ghosts[0].eat()
    colors = ghost_colors(window, level)
    assert colors[0] == BLACK and BLACK not in colors[1:]


def test_game_over_message_covers_the_middle(window: Window) -> None:
    """The game over message lights pixels near the window center.

    Args:
        window: Open test window.
    """
    window.clear()
    Hud(window).draw_game_over()
    middle_y = WINDOW_HEIGHT // 2
    assert any(pixel(window, x, y) != BLACK
               for x in range(400, 620) for y in range(middle_y - 10,
                                                       middle_y + 10))


def test_victory_message_covers_the_middle(window: Window) -> None:
    """The victory message lights pixels near the window center.

    Args:
        window: Open test window.
    """
    window.clear()
    Hud(window).draw_victory()
    middle_y = WINDOW_HEIGHT // 2
    assert any(pixel(window, x, y) != BLACK
               for x in range(400, 620) for y in range(middle_y - 10,
                                                       middle_y + 10))


def test_cheat_indicator_is_on_the_right_of_the_strip(window: Window) -> None:
    """The cheat label lights pixels right of the normal HUD text.

    Args:
        window: Open test window.
    """
    window.clear()
    Hud(window).draw_cheats(["INVINCIBLE", "FAST"])
    assert any(pixel(window, x, y)[0] > 200 and pixel(window, x, y)[1] < 100
               for x in range(600, 900) for y in range(HUD_HEIGHT))
    assert not any(pixel(window, x, y) != BLACK
                   for x in range(0, 590) for y in range(HUD_HEIGHT))
