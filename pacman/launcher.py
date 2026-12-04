"""Entry point of the packaged executable."""

import sys
from pathlib import Path

from pacman import cli

CONFIG_NAME = "config.json"


def config_args(argv: list[str], executable: Path) -> list[str]:
    """Fall back to the configuration beside the executable when none given.

    A double click passes no argument; any arguments are checked by the
    command line as usual.
    """
    if argv:
        return argv
    return [str(executable.parent / CONFIG_NAME)]


def main() -> int:
    """Run the game with the chosen configuration and return the exit code."""
    # In a one-file build sys.executable is the executable itself, not the
    # temporary folder it unpacks to, so its folder holds the shipped config.
    return cli.main(config_args(sys.argv[1:], Path(sys.executable)))


if __name__ == "__main__":
    sys.exit(main())
