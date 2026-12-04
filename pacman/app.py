"""Game application."""

from pathlib import Path

from pacman.config import load_config
from pacman.level import Level
from pacman.maze import generate_grid
from pacman.player import Player


def run(config_path: Path) -> None:
    """Start the game using the given configuration file."""
    config = load_config(config_path)
    print(
        f"Loaded {len(config.levels)} levels, {config.lives} lives, "
        f"{config.level_max_time}s per level"
    )
    grid = generate_grid(config.levels[0], config.seed)
    player = Player(config.lives, grid.spawn)
    print(Level(grid, player, config, config.seed))
