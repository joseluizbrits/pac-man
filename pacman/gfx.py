"""Graphics layer: the only module that talks to pygame.

Every operation has an MLX counterpart, named in its docstring.
"""

import os
from types import TracebackType

# The pygame banner would pollute stdout; the variable must be set first.
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
import pygame  # noqa: E402

Color = tuple[int, int, int]

_FONT_SIZE = 28


class Image:
    """An off-screen image whose pixels can be written (mlx_new_image)."""

    def __init__(self, width: int, height: int) -> None:
        """Create a fully transparent image.

        Args:
            width: Width in pixels.
            height: Height in pixels.
        """
        self.width = width
        self.height = height
        self._surface = pygame.Surface((width, height), pygame.SRCALPHA)

    def put_pixel(self, x: int, y: int, color: Color) -> None:
        """Write one pixel (mlx_pixel_put, or a write to the image data).

        Args:
            x: Column of the pixel.
            y: Row of the pixel.
            color: RGB color to write.
        """
        self._surface.set_at((x, y), color)

    def fill(self, x: int, y: int, width: int, height: int,
             color: Color) -> None:
        """Write the same color to a block of pixels (image data writes).

        Args:
            x: Left column of the block.
            y: Top row of the block.
            width: Width of the block in pixels.
            height: Height of the block in pixels.
            color: RGB color to write.
        """
        self._surface.fill(color, pygame.Rect(x, y, width, height))


class Window:
    """A window to draw on and read keys from, used as a context manager."""

    def __init__(self, width: int, height: int, title: str) -> None:
        """Remember the window settings; nothing opens until entered.

        Args:
            width: Width of the window in pixels.
            height: Height of the window in pixels.
            title: Text of the title bar.
        """
        self.width = width
        self.height = height
        self.closed = False
        self._title = title
        self._screen: pygame.Surface | None = None
        self._font: pygame.font.Font | None = None

    def __enter__(self) -> "Window":
        """Open the window (mlx_init and mlx_new_window).

        Returns:
            The open window itself.
        """
        pygame.display.init()
        pygame.font.init()
        self._screen = pygame.display.set_mode((self.width, self.height))
        pygame.display.set_caption(self._title)
        self._font = pygame.font.Font(None, _FONT_SIZE)
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Close the window (mlx_destroy_window).

        Args:
            exc_type: Type of the exception leaving the block, if any.
            exc: The exception leaving the block, if any.
            traceback: Traceback of that exception, if any.
        """
        pygame.quit()
        self._screen = None
        self._font = None

    def clear(self) -> None:
        """Paint the window black (mlx_clear_window)."""
        if self._screen is not None:
            self._screen.fill((0, 0, 0))

    def put_image(self, image: Image, x: int, y: int) -> None:
        """Draw an image at a position (mlx_put_image_to_window).

        Args:
            image: Image to draw.
            x: Window column of the image's left edge.
            y: Window row of the image's top edge.
        """
        if self._screen is not None:
            self._screen.blit(image._surface, (x, y))

    def put_text(self, text: str, x: int, y: int, color: Color) -> None:
        """Write text from its top-left corner (mlx_string_put).

        Args:
            text: Text to write.
            x: Window column where the text starts.
            y: Window row of the top of the text.
            color: RGB color of the text.
        """
        if self._screen is not None and self._font is not None:
            self._screen.blit(self._font.render(text, True, color), (x, y))

    def present(self) -> None:
        """Show everything drawn since the last call (end of a frame)."""
        pygame.display.flip()

    def poll(self) -> list[str]:
        """Return names of keys pressed since the last call (mlx_key_hook).

        A request to close the window sets `closed` (mlx_hook on destroy).

        Returns:
            The pygame names of the keys pressed, in order.
        """
        keys: list[str] = []
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.closed = True
            elif event.type == pygame.KEYDOWN:
                keys.append(pygame.key.name(event.key))
        return keys
