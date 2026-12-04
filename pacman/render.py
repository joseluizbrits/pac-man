"""Drawing of the level and the heads-up display on a window."""

import math

from pacman.gfx import Color, Image, Window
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
_MOUTH_COS = math.cos(math.radians(38))
# Measured width of "LEVEL CLEAR" in the window font, to center it by hand
# because the graphics layer has no text measuring (MLX has none either).
_CLEARED_TEXT_WIDTH = 136
_CLEARED_BOX = (260, 70)


class Layout:
    """Where the grid goes on the window: biggest square tiles that fit."""

    def __init__(self, grid_width: int, grid_height: int) -> None:
        """Pick the tile size and center the grid below the HUD."""
        area_height = WINDOW_HEIGHT - HUD_HEIGHT
        self.tile = min(WINDOW_WIDTH // grid_width,
                        area_height // grid_height)
        self.left = (WINDOW_WIDTH - grid_width * self.tile) // 2
        self.top = HUD_HEIGHT + (area_height - grid_height * self.tile) // 2

    def pixel(self, x: float, y: float) -> tuple[int, int]:
        """Return the window pixel of a tile-space point's top-left."""
        return (self.left + round(x * self.tile),
                self.top + round(y * self.tile))


def format_time(seconds: float) -> str:
    """Format seconds as MM:SS, rounding partial seconds up."""
    whole = math.ceil(seconds)
    return f"{whole // 60:02d}:{whole % 60:02d}"


def _disc(size: int, radius: float, color: Color,
          facing: Direction | None = None) -> Image:
    """Draw a round sprite, with a mouth opening towards facing if given."""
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


class Renderer:
    """Draws a level's maze, pellets and player."""

    def __init__(self, window: Window, grid: Grid) -> None:
        """Prepare the maze image and the sprites once for a grid."""
        self._window = window
        self._layout = Layout(grid.width, grid.height)
        size = self._layout.tile
        self._maze = self._build_maze(grid)
        self._pacgum = _disc(size, max(1.0, size * 0.13), _PELLET)
        self._super_pacgum = _disc(size, size * 0.36, _PELLET)
        self._players = {
            d: _disc(size, size * 0.46, _PLAYER, d) for d in Direction
        }

    def _build_maze(self, grid: Grid) -> Image:
        """Return an image with the walls of the grid."""
        size = self._layout.tile
        maze = Image(grid.width * size, grid.height * size)
        for x in range(grid.width):
            for y in range(grid.height):
                if grid.is_wall((x, y)):
                    maze.fill(x * size, y * size, size, size, _WALL)
        return maze

    def draw(self, level: Level) -> None:
        """Draw one frame of the level on a cleared window."""
        layout = self._layout
        self._window.put_image(self._maze, layout.left, layout.top)
        for tile in level.pellets.pacgums:
            self._put(self._pacgum, tile)
        for tile in level.pellets.super_pacgums:
            self._put(self._super_pacgum, tile)
        x, y = level.player.position
        sprite = self._players[level.player.facing]
        self._window.put_image(sprite, *layout.pixel(x, y))

    def _put(self, sprite: Image, tile: Position) -> None:
        """Draw a sprite on a tile."""
        self._window.put_image(sprite, *self._layout.pixel(*tile))


class Hud:
    """Draws the status strip above the maze."""

    def __init__(self, window: Window) -> None:
        """Keep the window to draw on."""
        self._window = window

    def draw(
        self, score: int, lives: int, number: int, seconds: float
    ) -> None:
        """Write score, lives, level number and time left."""
        text = (f"SCORE {score:06d}   LIVES {lives}   LEVEL {number}"
                f"   TIME {format_time(seconds)}")
        self._window.put_text(text, 16, 14, _TEXT)

    def draw_cleared(self) -> None:
        """Write the level cleared message over the middle of the maze."""
        width, height = _CLEARED_BOX
        left = (WINDOW_WIDTH - width) // 2
        top = (WINDOW_HEIGHT - height) // 2
        box = Image(width, height)
        box.fill(0, 0, width, height, _BLACK)
        self._window.put_image(box, left, top)
        self._window.put_text(
            "LEVEL CLEAR",
            (WINDOW_WIDTH - _CLEARED_TEXT_WIDTH) // 2,
            top + (height - 19) // 2,
            _TEXT,
        )
