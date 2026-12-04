"""Tests for the cheat mode state."""

from pacman.cheats import Cheats


def test_starts_off() -> None:
    """A new state has cheat mode and every effect off."""
    cheats = Cheats()
    assert not (cheats.enabled or cheats.invincible or cheats.frozen
                or cheats.fast)
    assert cheats.labels() == []


def test_turn_on() -> None:
    """Toggling turns cheat mode on."""
    cheats = Cheats()
    cheats.toggle()
    assert cheats.enabled


def test_turn_off_clears_the_effects() -> None:
    """Toggling off also turns every effect off."""
    cheats = Cheats()
    cheats.toggle()
    cheats.invincible = cheats.frozen = cheats.fast = True
    cheats.toggle()
    assert not (cheats.enabled or cheats.invincible or cheats.frozen
                or cheats.fast)


def test_labels_list_only_active_effects() -> None:
    """Only the effects that are on get a label, in a fixed order."""
    cheats = Cheats()
    cheats.fast = True
    cheats.invincible = True
    assert cheats.labels() == ["INVINCIBLE", "FAST"]
