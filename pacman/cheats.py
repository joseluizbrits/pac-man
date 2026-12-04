"""Cheat mode state, for reviewers to test the game quickly."""


class Cheats:
    """Whether cheat mode is on and which of its effects are active."""

    def __init__(self) -> None:
        """Start with cheat mode and every effect off."""
        self.enabled = False
        self.invincible = False
        self.frozen = False
        self.fast = False

    def toggle(self) -> None:
        """Turn cheat mode on, or off together with every effect."""
        self.enabled = not self.enabled
        if not self.enabled:
            self.invincible = self.frozen = self.fast = False

    def labels(self) -> list[str]:
        """Return the short names of the active effects.

        Returns:
            The names of the effects that are on (INVINCIBLE, FROZEN, FAST), in
            that order.
        """
        names = {"INVINCIBLE": self.invincible, "FROZEN": self.frozen,
                 "FAST": self.fast}
        return [name for name, active in names.items() if active]
