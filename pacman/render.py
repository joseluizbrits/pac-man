"""Drawing of the level and the heads-up display on a window."""

import math

from pacman.gfx import Color, Image, Window
from pacman.ghost import GhostMode
from pacman.level import Level
from pacman.maze import Grid, Position
from pacman.player import Direction

WINDOW_WIDTH = 1024
WINDOW_HEIGHT = 768
HUD_HEIGHT = 48

_BLACK: Color = (0, 0, 0)
_WALL: Color = (33, 33, 222)
_PELLET: Color = (255, 184, 174)
_PLAYER: Color = (255, 221, 0)
_TEXT: Color = (255, 255, 255)
_CHEAT: Color = (255, 60, 60)
_CHEAT_LEFT = 600
_GHOSTS: tuple[Color, ...] = (
    (230, 30, 30), (40, 200, 80), (255, 150, 30), (170, 70, 220),
)
_EDIBLE: Color = (20, 20, 140)
_BLINK: Color = (220, 220, 220)
_EYES: Color = (255, 255, 255)
_BLINK_TIME = 2.0
_BLINK_PERIOD = 0.25
_MOUTH_COS = math.cos(math.radians(38))
# Measured widths of the messages in the window font, to center them by hand
# because the graphics layer has no text measuring (MLX has none either).
_CLEARED_TEXT_WIDTH = 136
_GAME_OVER_TEXT_WIDTH = 119
_VICTORY_TEXT_WIDTH = 85
_MESSAGE_BOX = (260, 70)


class Layout:
    """Where the grid goes on the window: biggest square tiles that fit."""

    def __init__(self, grid_width: int, grid_height: int) -> None:
        """Pick the tile size and center the grid below the HUD.

        Args:
            grid_width: Width of the grid in tiles.
            grid_height: Height of the grid in tiles.
        """
        area_height = WINDOW_HEIGHT - HUD_HEIGHT
        self.tile = min(WINDOW_WIDTH // grid_width,
                        area_height // grid_height)
        self.left = (WINDOW_WIDTH - grid_width * self.tile) // 2
        self.top = HUD_HEIGHT + (area_height - grid_height * self.tile) // 2

    def pixel(self, x: float, y: float) -> tuple[int, int]:
        """Return the window pixel of a tile-space point's top-left.

        Args:
            x: Column in fractional tiles.
            y: Row in fractional tiles.

        Returns:
            The window column and row of that point.
        """
        return (self.left + round(x * self.tile),
                self.top + round(y * self.tile))


def format_time(seconds: float) -> str:
    """Format seconds as MM:SS, rounding partial seconds up.

    Args:
        seconds: Time left, never negative.

    Returns:
        The time as MM:SS.
    """
    whole = math.ceil(seconds)
    return f"{whole // 60:02d}:{whole % 60:02d}"


def _disc(size: int, radius: float, color: Color,
          facing: Direction | None = None) -> Image:
    """Draw a round sprite, with a mouth opening towards facing if given.

    Args:
        size: Side of the square image in pixels.
        radius: Radius of the disc in pixels.
        color: Color of the disc.
        facing: Direction of the mouth; None for a full disc.

    Returns:
        The sprite.
    """
    image = Image(size, size)
    center = size / 2
    for x in range(size):
        for y in range(size):
            dx, dy = x + 0.5 - center, y + 0.5 - center
            distance = math.hypot(dx, dy)
            if distance > radius:
                continue
            if facing is not None and distance > 0 and (
                dx * facing.dx + dy * facing.dy
            ) / distance > _MOUTH_COS:
                continue
            image.put_pixel(x, y, color)
    return image


def _ghost(size: int, color: Color) -> Image:
    """Draw a ghost: round head, wavy skirt and two eyes.

    Args:
        size: Side of the square image in pixels.
        color: Body color.

    Returns:
        The sprite.
    """
    image = Image(size, size)
    center, radius = size / 2, size * 0.46
    for x in range(size):
        for y in range(size):
            dx, dy = x + 0.5 - center, y + 0.5 - center
            head = dy < 0 and math.hypot(dx, dy) <= radius
            skirt_bottom = center + radius - (x * 3 // size % 2) * size * 0.1
            if head or (dy >= 0 and abs(dx) <= radius and y < skirt_bottom):
                image.put_pixel(x, y, color)
    eye = max(1, round(size * 0.1))
    for side in (-1, 1):
        left = round(center + side * size * 0.17 - eye / 2)
        image.fill(left, round(center - size * 0.15), eye, eye + 1, _EYES)
    return image


class Renderer:
    """Draws a level's maze, pellets, player and ghosts."""

    def __init__(self, window: Window, grid: Grid) -> None:
        """Prepare the maze image and the sprites once for a grid.

        Args:
            window: Window to draw on.
            grid: Grid of the level to draw.
        """
        self._window = window
        self._layout = Layout(grid.width, grid.height)
        size = self._layout.tile
        self._maze = self._build_maze(grid)
        self._pacgum = _disc(size, max(1.0, size * 0.13), _PELLET)
        self._super_pacgum = _disc(size, size * 0.36, _PELLET)
        self._players = {
            d: _disc(size, size * 0.46, _PLAYER, d) for d in Direction
        }
        self._ghosts = [_ghost(size, color) for color in _GHOSTS]
        self._edible = _ghost(size, _EDIBLE)
        self._blink = _ghost(size, _BLINK)

    def _build_maze(self, grid: Grid) -> Image:
        """Return an image with the walls of the grid.

        Args:
            grid: Grid of the level.

        Returns:
            The walls drawn at the layout's tile size.
        """
        size = self._layout.tile
        maze = Image(grid.width * size, grid.height * size)
        for x in range(grid.width):
            for y in range(grid.height):
                if grid.is_wall((x, y)):
                    maze.fill(x * size, y * size, size, size, _WALL)
        return maze

    def draw(self, level: Level) -> None:
        """Draw one frame of the level on a cleared window.

        Args:
            level: Level to draw.
        """
        layout = self._layout
        self._window.put_image(self._maze, layout.left, layout.top)
        for tile in level.pellets.pacgums:
            self._put(self._pacgum, tile)
        for tile in level.pellets.super_pacgums:
            self._put(self._super_pacgum, tile)
        x, y = level.player.position
        sprite = self._players[level.player.facing]
        self._window.put_image(sprite, *layout.pixel(x, y))
        for index, ghost in enumerate(level.ghosts):
            if ghost.in_play:
                sprite = self._ghost_sprite(level, index)
                self._window.put_image(sprite, *layout.pixel(*ghost.position))

    def _ghost_sprite(self, level: Level, index: int) -> Image:
        """Pick a ghost's sprite: its color, or the edible one.

        Args:
            level: Level the ghost is in, for the edible time left.
            index: Position of the ghost in the level's list.

        Returns:
            The sprite, blinking near the end of the edible time.
        """
        if level.ghosts[index].mode is not GhostMode.EDIBLE:
            return self._ghosts[index]
        ending = level.edible_time <= _BLINK_TIME
        if ending and int(level.edible_time / _BLINK_PERIOD) % 2:
            return self._blink
        return self._edible

    def _put(self, sprite: Image, tile: Position) -> None:
        """Draw a sprite on a tile.

        Args:
            sprite: Image to draw.
            tile: Tile to draw it on.
        """
        self._window.put_image(sprite, *self._layout.pixel(*tile))


class Hud:
    """Draws the status strip above the maze."""

    def __init__(self, window: Window) -> None:
        """Keep the window to draw on.

        Args:
            window: Window to draw on.
        """
        self._window = window

    def draw(
        self, score: int, lives: int, number: int, seconds: float
    ) -> None:
        """Write score, lives, level number and time left.

        Args:
            score: Current score.
            lives: Lives left.
            number: Number of the current level, from 1.
            seconds: Time left in the level.
        """
        text = (f"SCORE {score:06d}   LIVES {lives}   LEVEL {number}"
                f"   TIME {format_time(seconds)}")
        self._window.put_text(text, 16, 14, _TEXT)

    def draw_cheats(self, labels: list[str]) -> None:
        """Write CHEATS and the active effects on the right of the strip.

        Args:
            labels: Names of the active effects.
        """
        text = " ".join(["CHEATS", *labels])
        self._window.put_text(text, _CHEAT_LEFT, 14, _CHEAT)

    def draw_cleared(self) -> None:
        """Write the level cleared message over the middle of the maze."""
        self._message("LEVEL CLEAR", _CLEARED_TEXT_WIDTH)

    def draw_game_over(self) -> None:
        """Write the game over message over the middle of the maze."""
        self._message("GAME OVER", _GAME_OVER_TEXT_WIDTH)

    def draw_victory(self) -> None:
        """Write the victory message over the middle of the maze."""
        self._message("YOU WIN", _VICTORY_TEXT_WIDTH)

    def _message(self, text: str, text_width: int) -> None:
        """Write a text on a black box in the middle of the window.

        Args:
            text: Message to write.
            text_width: Measured width of the text in pixels, to center it.
        """
        width, height = _MESSAGE_BOX
        left = (WINDOW_WIDTH - width) // 2
        top = (WINDOW_HEIGHT - height) // 2
        box = Image(width, height)
        box.fill(0, 0, width, height, _BLACK)
        self._window.put_image(box, left, top)
        self._window.put_text(
            text,
            (WINDOW_WIDTH - text_width) // 2,
            top + (height - 19) // 2,
            _TEXT,
        )
