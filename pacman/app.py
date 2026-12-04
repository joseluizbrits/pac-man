"""Game application."""

from pathlib import Path

from pacman.config import load_config


def run(config_path: Path) -> None:
    """Start the game using the given configuration file."""
    config = load_config(config_path)
    print(
        f"Loaded {len(config.levels)} levels, {config.lives} lives, "
        f"{config.level_max_time}s per level"
    )
