"""Tests for the graphics layer (SDL dummy video driver, no real window)."""

import subprocess
import sys
from pathlib import Path

import pygame
import pytest

from pacman.gfx import Image, Window

ROOT = Path(__file__).resolve().parent.parent
RED = (200, 0, 0)
BLUE = (0, 0, 200)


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


def test_filled_image_appears_in_the_window() -> None:
    """Pixels written to an image show where the image is put."""
    image = Image(4, 4)
    image.fill(0, 0, 4, 4, RED)
    image.put_pixel(1, 1, BLUE)
    with Window(40, 30, "test") as window:
        window.clear()
        window.put_image(image, 10, 5)
        assert pixel(window, 10, 5) == RED
        assert pixel(window, 11, 6) == BLUE
        assert pixel(window, 14, 5) == (0, 0, 0)


def test_new_image_is_transparent() -> None:
    """Untouched image pixels leave the window background visible."""
    image = Image(4, 4)
    image.put_pixel(0, 0, RED)
    with Window(40, 30, "test") as window:
        window.clear()
        window.put_image(image, 0, 0)
        assert pixel(window, 0, 0) == RED
        assert pixel(window, 3, 3) == (0, 0, 0)


def test_text_draws_pixels() -> None:
    """Text puts lit pixels where it is written."""
    with Window(200, 50, "test") as window:
        window.clear()
        window.put_text("SCORE", 5, 5, (255, 255, 255))
        lit = [pixel(window, x, y) for x in range(5, 80) for y in range(5, 30)]
        assert any(color != (0, 0, 0) for color in lit)


def test_clear_erases_the_window() -> None:
    """Clearing paints everything black again."""
    image = Image(2, 2)
    image.fill(0, 0, 2, 2, RED)
    with Window(10, 10, "test") as window:
        window.put_image(image, 0, 0)
        window.clear()
        assert pixel(window, 0, 0) == (0, 0, 0)


def test_poll_returns_key_names() -> None:
    """Pressed keys come back by name, in order."""
    with Window(10, 10, "test") as window:
        for key in (pygame.K_LEFT, pygame.K_w, pygame.K_ESCAPE):
            pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=key))
        assert window.poll() == ["left", "w", "escape"]
        assert window.poll() == []
        assert not window.closed


def test_close_request_sets_closed() -> None:
    """The close event marks the window as closed."""
    with Window(10, 10, "test") as window:
        pygame.event.post(pygame.event.Event(pygame.QUIT))
        window.poll()
        assert window.closed


def test_unavailable_video_driver_raises(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A video driver that does not exist fails when the window opens.

    Args:
        monkeypatch: Pytest helper that patches attributes for this test.
    """
    monkeypatch.setenv("SDL_VIDEODRIVER", "no-such-driver")
    with pytest.raises(pygame.error):
        with Window(10, 10, "test"):
            pass


def test_importing_the_layer_prints_nothing() -> None:
    """The pygame banner is hidden, so stdout stays clean."""
    result = subprocess.run(
        [sys.executable, "-c", "import pacman.gfx"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0 and result.stdout == ""
