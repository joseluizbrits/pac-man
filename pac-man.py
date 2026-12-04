"""Launch the Pac-Man game."""

import sys

from pacman.cli import main

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
