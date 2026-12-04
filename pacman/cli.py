"""Command-line entry point."""

import logging
import sys
from pathlib import Path

from pacman import app

USAGE = "Usage: python3 pac-man.py <config.json>"
EXIT_FAILURE = 1
EXIT_INTERRUPTED = 130


def main(argv: list[str]) -> int:
    """Validate the arguments, run the game and return the exit code.

    Args:
        argv: Command-line arguments, without the program name.

    Returns:
        0 on success, 1 on any error, 130 when interrupted with Ctrl+C.
    """
    _configure_logging()
    if len(argv) != 1:
        return _fail(USAGE)
    config_path = Path(argv[0])
    if not config_path.exists():
        return _fail(f"Error: configuration file not found: {config_path}")
    if not config_path.is_file():
        return _fail(f"Error: configuration path is not a file: {config_path}")
    return _run(config_path)


def _configure_logging() -> None:
    """Send warnings to stderr as 'Warning: <message>' lines."""
    logging.addLevelName(logging.WARNING, "Warning")
    logging.basicConfig(format="%(levelname)s: %(message)s")


def _run(config_path: Path) -> int:
    """Run the game, mapping any failure to an exit code without traceback.

    Args:
        config_path: Existing configuration file.

    Returns:
        0 on success, 1 on any error, 130 when interrupted with Ctrl+C.
    """
    try:
        app.run(config_path)
    except KeyboardInterrupt:
        return EXIT_INTERRUPTED
    except Exception as exc:
        return _fail(f"Error: {exc}")
    return 0


def _fail(message: str) -> int:
    """Print the message to stderr and return the failure exit code.

    Args:
        message: Line to print.

    Returns:
        The failure exit code, 1.
    """
    print(message, file=sys.stderr)
    return EXIT_FAILURE
