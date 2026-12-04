"""Game application."""

from pathlib import Path


def run(config_path: Path) -> None:
    """Start the game using the given configuration file."""
    print(f"Using configuration: {config_path}")
