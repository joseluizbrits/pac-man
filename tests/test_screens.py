"""Tests for the screens and the way between them (SDL dummy driver)."""

import logging
import random
from collections.abc import Iterator
from pathlib import Path

import pytest

from pacman import screens
from pacman.cheats import Cheats
from pacman.config import GameConfig, LevelConfig
from pacman.game import CLEAR_DELAY, Game, Phase
from pacman.gfx import Color, Window
from pacman.highscore import Entry, HighscoreTable
from pacman.level import Level
from pacman.maze import Grid
from pacman.player import Direction
from pacman.render import WINDOW_HEIGHT, WINDOW_WIDTH, Renderer
from pacman.screens import (
    EndScreen,
    HighscoresScreen,
    InstructionsScreen,
    MainMenu,
    Menu,
    PauseScreen,
    PlayScreen,
    Screen,
    Session,
)

CONFIG = GameConfig(
    highscore_filename="highscores.json",
    levels=(LevelConfig(14, 10),) * 10,
    lives=3,
    pacgum=500,
    points_per_pacgum=10,
    points_per_super_pacgum=50,
    points_per_ghost=200,
    seed=42,
    level_max_time=90,
)


class TextWindow(Window):
    """A dummy-driver window that also records the text written on it."""

    def __init__(self) -> None:
        """Open nothing yet and start with no text."""
        super().__init__(WINDOW_WIDTH, WINDOW_HEIGHT, "test")
        self.texts: list[str] = []

    def put_text(self, text: str, x: int, y: int, color: Color) -> None:
        """Record the text, then write it.

        Args:
            text: Text to write.
            x: Window column where the text starts.
            y: Window row of the top of the text.
            color: Color of the text.
        """
        self.texts.append(text)
        super().put_text(text, x, y, color)


@pytest.fixture
def window() -> Iterator[TextWindow]:
    """Open a recording window the size of the game window.

    Yields:
        The open window, closed after the test.
    """
    recording = TextWindow()
    with recording:
        yield recording


@pytest.fixture
def session(tmp_path: Path) -> Session:
    """Return a session with an empty table saved under tmp_path.

    Args:
        tmp_path: Temporary directory for this test.

    Returns:
        The session.
    """
    return Session(CONFIG, random.Random(0), HighscoreTable(),
                   tmp_path / "highscores.json")


def make_play(session: Session, grid: Grid,
              ghosts: bool = False) -> PlayScreen:
    """Build a game screen whose first level is played on a test grid.

    Args:
        session: Session with an empty highscore table.
        grid: Grid of the level.
        ghosts: Whether to keep the four ghosts.

    Returns:
        The game screen.
    """
    game = Game(CONFIG, random.Random(0))
    game.level = Level(grid, game.player, CONFIG, 7, Cheats())
    if not ghosts:
        game.level.ghosts.clear()
    return PlayScreen(session, game)


def press_all(screen: Screen, *keys: str) -> Screen | None:
    """Press keys one after the other, following the screens.

    Args:
        screen: Screen to start from.
        *keys: Names of the keys to press, in order.

    Returns:
        The screen reached, or None if the program quit.
    """
    current: Screen | None = screen
    for key in keys:
        assert current is not None
        current = current.press(key)
    return current


def drawn(screen: Screen, window: TextWindow) -> str:
    """Draw a screen and return all its text as one string.

    Args:
        screen: Screen to start from.
        window: Recording window that keeps the text written.

    Returns:
        The lines written, joined by line breaks.
    """
    window.texts.clear()
    screen.draw(window)
    return "\n".join(window.texts)


# Fixed step


def test_same_real_time_gives_the_same_steps() -> None:
    """One second of real time gives the same steps at 30 and 120 fps."""
    counts = []
    for fps in (30, 120):
        stepper = screens.FixedStep(screens.STEP, screens.MAX_FRAME)
        counts.append(sum(stepper.advance(1 / fps) for _ in range(fps)))
    assert abs(counts[0] - counts[1]) <= 1
    assert abs(counts[0] - 120) <= 1


def test_long_stall_is_capped() -> None:
    """A three second stall advances at most a quarter of a second."""
    steps = screens.FixedStep(screens.STEP, screens.MAX_FRAME).advance(3.0)
    assert steps * screens.STEP <= 0.25 + 1e-9


# Menu and session


@pytest.mark.parametrize("key", ["down", "s"])
def test_down_moves_to_the_next_option(key: str) -> None:
    """Move down: the second option becomes active.

    Args:
        key: Name of the key pressed.
    """
    menu = Menu(("A", "B", "C"))
    assert menu.press(key) is None
    assert menu.active == 1


@pytest.mark.parametrize("key", ["up", "w", "z"])
def test_up_from_the_first_wraps_to_the_last(key: str) -> None:
    """Wrap around: up from the first option reaches the last one.

    Args:
        key: Name of the key pressed.
    """
    menu = Menu(("A", "B", "C"))
    menu.press(key)
    assert menu.active == 2
    menu.press("down")
    assert menu.active == 0


@pytest.mark.parametrize("key", ["return", "enter"])
def test_enter_chooses_the_active_option(key: str) -> None:
    """Enter, on either key, returns the active option.

    Args:
        key: Name of the key pressed.
    """
    menu = Menu(("A", "B"))
    menu.press("down")
    assert menu.press(key) == "B"


def test_unmapped_key_in_a_menu_does_nothing() -> None:
    """Unmapped key in a menu: nothing is chosen and nothing moves."""
    menu = Menu(("A", "B"))
    assert menu.press("x") is None
    assert menu.press("left") is None
    assert menu.active == 0


def test_save_score_adds_and_writes(session: Session) -> None:
    """A saved score is in the table and in the file.

    Args:
        session: Session with an empty highscore table.
    """
    session.save_score("BOB", 1300)
    assert session.table.entries == (Entry("BOB", 1300),)
    assert HighscoreTable.load(session.path).entries == session.table.entries


def test_save_fails_with_a_warning(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Save fails: a warning, and the table still has the new name.

    Args:
        tmp_path: Temporary directory for this test.
        caplog: Captured log records.
    """
    session = Session(CONFIG, random.Random(0), HighscoreTable(),
                      tmp_path / "missing" / "highscores.json")
    with caplog.at_level(logging.WARNING):
        session.save_score("ANA", 10)
    assert "cannot save highscores" in caplog.text
    assert session.table.entries == (Entry("ANA", 10),)


# Main menu


def test_program_starts_on_start_game(
    session: Session, window: TextWindow
) -> None:
    """Program starts: four options, Start Game active.

    Args:
        session: Session with an empty highscore table.
        window: Recording window that keeps the text written.
    """
    menu = MainMenu(session)
    assert menu.menu.options == (
        "START GAME", "VIEW HIGHSCORES", "INSTRUCTIONS", "EXIT")
    assert menu.menu.active == 0
    text = drawn(menu, window)
    assert all(option in text for option in menu.menu.options)


def test_exit_option_quits(session: Session) -> None:
    """Exit option: the screen asks the program to end.

    Args:
        session: Session with an empty highscore table.
    """
    assert press_all(MainMenu(session), "up", "return") is None


def test_escape_on_the_main_menu_quits(session: Session) -> None:
    """Escape on the main menu ends the program.

    Args:
        session: Session with an empty highscore table.
    """
    assert MainMenu(session).press("escape") is None


def test_main_menu_keys_that_choose_nothing_stay(session: Session) -> None:
    """Moving through the menu keeps the same screen.

    Args:
        session: Session with an empty highscore table.
    """
    menu = MainMenu(session)
    assert menu.press("down") is menu
    assert menu.update(1.0) is menu


def test_start_game_begins_at_level_one(session: Session) -> None:
    """First game: level 1, score 0, the configured lives.

    Args:
        session: Session with an empty highscore table.
    """
    play = MainMenu(session).press("return")
    assert isinstance(play, PlayScreen)
    assert play.game.number == 1
    assert play.game.player.score == 0
    assert play.game.player.lives == CONFIG.lives
    assert play.game.level.remaining_time == CONFIG.level_max_time


def test_second_game_starts_fresh(session: Session) -> None:
    """Second game: a new game from level 1 after leaving the first.

    Args:
        session: Session with an empty highscore table.
    """
    first = MainMenu(session).press("return")
    assert isinstance(first, PlayScreen)
    first.game.player.score = 500
    first.game.player.lives = 1
    menu = press_all(first, "p", "down", "return")
    assert isinstance(menu, MainMenu)
    second = menu.press("return")
    assert isinstance(second, PlayScreen)
    assert second.game is not first.game
    assert second.game.number == 1
    assert second.game.player.score == 0
    assert second.game.player.lives == CONFIG.lives


# Highscores and instructions


def test_table_with_entries(session: Session, window: TextWindow) -> None:
    """Table with entries: rank, name and score in order.

    Args:
        session: Session with an empty highscore table.
        window: Recording window that keeps the text written.
    """
    session.table.add("ANA", 4200)
    session.table.add("BOB", 1300)
    screen = press_all(MainMenu(session), "down", "return")
    assert isinstance(screen, HighscoresScreen)
    window.texts.clear()
    screen.draw(window)
    assert window.texts[1:7] == ["1.", "ANA", "004200", "2.", "BOB", "001300"]


def test_empty_table(session: Session, window: TextWindow) -> None:
    """Empty table: the screen says there are no scores yet.

    Args:
        session: Session with an empty highscore table.
        window: Recording window that keeps the text written.
    """
    assert "NO SCORES YET" in drawn(HighscoresScreen(session), window)


@pytest.mark.parametrize("key", ["escape", "return"])
def test_highscores_go_back_to_the_menu(session: Session, key: str) -> None:
    """Back to the menu: Esc or Enter shows the main menu.

    Args:
        session: Session with an empty highscore table.
        key: Name of the key pressed.
    """
    assert isinstance(HighscoresScreen(session).press(key), MainMenu)


def test_highscores_ignore_other_keys(session: Session) -> None:
    """Other keys leave the top ten on screen.

    Args:
        session: Session with an empty highscore table.
    """
    screen = HighscoresScreen(session)
    assert screen.press("down") is screen
    assert screen.update(1.0) is screen


def test_instructions_open_and_close(
    session: Session, window: TextWindow
) -> None:
    """Open and close: controls and rules, then the main menu again.

    Args:
        session: Session with an empty highscore table.
        window: Recording window that keeps the text written.
    """
    screen = press_all(MainMenu(session), "down", "down", "return")
    assert isinstance(screen, InstructionsScreen)
    text = drawn(screen, window)
    assert "PAUSE: ESC OR P" in text and "SUPER-PACGUM" in text
    assert screen.press("x") is screen
    assert screen.update(1.0) is screen
    assert isinstance(screen.press("return"), MainMenu)


# Game


@pytest.mark.parametrize(
    ("key", "direction"),
    [("left", Direction.LEFT), ("up", Direction.UP), ("w", Direction.UP),
     ("a", Direction.LEFT), ("s", Direction.DOWN), ("d", Direction.RIGHT),
     ("z", Direction.UP), ("q", Direction.LEFT)],
)
def test_keys_steer_the_player(
    session: Session, wide_grid: Grid, key: str, direction: Direction
) -> None:
    """Arrows, WASD and ZQSD all steer the player.

    Args:
        session: Session with an empty highscore table.
        wide_grid: 11x5 test grid with two linked corridors.
        key: Name of the key pressed.
        direction: Direction the key should request.
    """
    play = make_play(session, wide_grid)
    assert play.press(key) is play
    assert play.game.player.queued is direction


def test_unmapped_key_changes_nothing(
    session: Session, wide_grid: Grid
) -> None:
    """A key outside the controls leaves the game alone.

    Args:
        session: Session with an empty highscore table.
        wide_grid: 11x5 test grid with two linked corridors.
    """
    play = make_play(session, wide_grid)
    assert play.press("x") is play
    assert play.game.player.queued is None


@pytest.mark.parametrize("key", ["escape", "p"])
def test_pause_key_opens_the_pause_menu(
    session: Session, wide_grid: Grid, key: str
) -> None:
    """Pause key: Esc and P open the pause menu.

    Args:
        session: Session with an empty highscore table.
        wide_grid: 11x5 test grid with two linked corridors.
        key: Name of the key pressed.
    """
    assert isinstance(make_play(session, wide_grid).press(key), PauseScreen)


def test_update_moves_the_player(session: Session, wide_grid: Grid) -> None:
    """Real time is turned into steps that move the player.

    Args:
        session: Session with an empty highscore table.
        wide_grid: 11x5 test grid with two linked corridors.
    """
    play = make_play(session, wide_grid)
    play.press("left")
    for _ in range(15):
        assert play.update(1 / 60) is play
    assert play.game.level.elapsed == pytest.approx(0.25, abs=screens.STEP)
    assert play.game.player.tile != wide_grid.spawn


def test_won_game_stops_advancing(session: Session, wide_grid: Grid) -> None:
    """Once the last level is cleared, time no longer moves the level.

    Args:
        session: Session with an empty highscore table.
        wide_grid: 11x5 test grid with two linked corridors.
    """
    play = make_play(session, wide_grid)
    game = play.game
    game.number = len(CONFIG.levels)
    game.level.pellets.pacgums = {(4, 1)}
    game.level.pellets.super_pacgums.clear()
    play.press("left")
    for _ in range(10):
        play.update(0.2)
    assert game.phase is Phase.WON
    frozen = (game.level.elapsed, game.player.position)
    play.update(0.5)
    assert (game.level.elapsed, game.player.position) == frozen


def test_last_life_lost_then_end_screen(
    session: Session, wide_grid: Grid, window: TextWindow
) -> None:
    """Last life lost: the message, then the end screen 2 seconds later.

    Args:
        session: Session with an empty highscore table.
        wide_grid: 11x5 test grid with two linked corridors.
        window: Recording window that keeps the text written.
    """
    play = make_play(session, wide_grid, ghosts=True)
    play.game.player.lives = 1
    play.game.level.ghosts[0].tile = play.game.player.tile
    assert play.update(0.1) is play
    assert play.game.phase is Phase.LOST
    assert middle_is_lit(play, window)
    assert play.press("escape") is play
    assert play.update(screens.END_DELAY - 0.5) is play
    end = play.update(0.5)
    assert isinstance(end, EndScreen)
    assert not end.won and end.score == play.game.player.score


def test_victory_leads_to_a_winning_end_screen(
    session: Session, wide_grid: Grid, window: TextWindow
) -> None:
    """A won game shows its message, then a winning end screen.

    Args:
        session: Session with an empty highscore table.
        wide_grid: 11x5 test grid with two linked corridors.
        window: Recording window that keeps the text written.
    """
    play = make_play(session, wide_grid)
    play.game.phase = Phase.WON
    play.game.player.score = 5230
    assert middle_is_lit(play, window)
    end = play.update(screens.END_DELAY)
    assert isinstance(end, EndScreen)
    assert end.won and end.score == 5230


def test_cleared_level_shows_its_message(
    session: Session, wide_grid: Grid, window: TextWindow
) -> None:
    """The cleared message shows during the wait between levels.

    Args:
        session: Session with an empty highscore table.
        wide_grid: 11x5 test grid with two linked corridors.
        window: Recording window that keeps the text written.
    """
    play = make_play(session, wide_grid)
    play.game.phase = Phase.CLEARED
    assert middle_is_lit(play, window)


def middle_is_lit(play: PlayScreen, window: TextWindow) -> bool:
    """Draw the game and tell whether a message crosses the middle.

    Args:
        play: Game screen to draw.
        window: Recording window that keeps the text written.

    Returns:
        True when a message box was drawn.
    """
    window.clear()
    play.draw(window)
    assert window._screen is not None
    row = WINDOW_HEIGHT // 2
    return any(window._screen.get_at((x, row)).r > 200
               for x in range(400, 620))


def test_draw_shows_the_hud_and_the_maze(
    session: Session, wide_grid: Grid, window: TextWindow
) -> None:
    """A game frame has the HUD text and the maze.

    Args:
        session: Session with an empty highscore table.
        wide_grid: 11x5 test grid with two linked corridors.
        window: Recording window that keeps the text written.
    """
    play = make_play(session, wide_grid)
    assert "SCORE 000000" in drawn(play, window)
    assert window._screen is not None
    middle = window._screen.get_at((WINDOW_WIDTH // 2, 300))
    assert (middle.r, middle.g, middle.b) != (0, 0, 0)


def test_renderer_is_rebuilt_for_a_new_level(
    session: Session, wide_grid: Grid, window: TextWindow,
    monkeypatch: pytest.MonkeyPatch
) -> None:
    """A new level gets a renderer for its own grid.

    Args:
        session: Session with an empty highscore table.
        wide_grid: 11x5 test grid with two linked corridors.
        window: Recording window that keeps the text written.
        monkeypatch: Pytest helper that patches attributes for this test.
    """
    seen: list[Grid] = []
    original = Renderer

    def spy(win: Window, grid: Grid) -> object:
        """Record each grid a renderer is built for.

        Args:
            win: Window the renderer draws on.
            grid: Grid of the level.

        Returns:
            The renderer built by the real constructor.
        """
        seen.append(grid)
        return original(win, grid)

    monkeypatch.setattr(screens, "Renderer", spy)
    play = make_play(session, wide_grid)
    play.draw(window)
    play.draw(window)
    play.game.phase = Phase.CLEARED
    play.game.update(CLEAR_DELAY)
    play.draw(window)
    assert len(seen) == 2
    assert seen[0] is wide_grid and seen[1] is not wide_grid


# Cheats


def test_cheat_key_turns_cheat_mode_on(
    session: Session, wide_grid: Grid
) -> None:
    """Cheat key: C turns cheat mode on and, pressed again, off.

    Args:
        session: Session with an empty highscore table.
        wide_grid: 11x5 test grid with two linked corridors.
    """
    play = make_play(session, wide_grid)
    play.press("c")
    assert play.game.cheats.enabled
    play.press("c")
    assert not play.game.cheats.enabled


@pytest.mark.parametrize("key", ["1", "2", "3", "4", "5"])
def test_cheat_keys_need_cheat_mode(
    session: Session, wide_grid: Grid, key: str
) -> None:
    """Cheat mode off: the number keys change nothing.

    Args:
        session: Session with an empty highscore table.
        wide_grid: 11x5 test grid with two linked corridors.
        key: Name of the key pressed.
    """
    play = make_play(session, wide_grid)
    play.press(key)
    assert play.game.cheats.labels() == []
    assert play.game.player.lives == CONFIG.lives
    assert play.game.phase is Phase.PLAYING


def test_cheat_keys_act_with_cheat_mode_on(
    session: Session, wide_grid: Grid
) -> None:
    """Each number key runs its cheat once cheat mode is on.

    Args:
        session: Session with an empty highscore table.
        wide_grid: 11x5 test grid with two linked corridors.
    """
    play = make_play(session, wide_grid)
    for key in ("c", "1", "2", "3", "4"):
        play.press(key)
    assert play.game.cheats.labels() == ["INVINCIBLE", "FROZEN", "FAST"]
    assert play.game.player.lives == CONFIG.lives + 1
    play.press("5")
    assert play.game.phase is Phase.CLEARED


def test_cheat_indicator_shows_only_with_cheat_mode(
    session: Session, wide_grid: Grid, window: TextWindow
) -> None:
    """Indicator: CHEATS and the effects with cheat mode on, else nothing.

    Args:
        session: Session with an empty highscore table.
        wide_grid: 11x5 test grid with two linked corridors.
        window: Recording window that keeps the text written.
    """
    play = make_play(session, wide_grid)
    assert "CHEATS" not in drawn(play, window)
    play.press("c")
    play.press("1")
    assert "CHEATS INVINCIBLE" in drawn(play, window)
    play.press("c")
    assert "CHEATS" not in drawn(play, window)


def test_instructions_list_the_cheat_keys(
    session: Session, window: TextWindow
) -> None:
    """Instructions: the C key and the five cheats are listed.

    Args:
        session: Session with an empty highscore table.
        window: Recording window that keeps the text written.
    """
    text = drawn(InstructionsScreen(session), window)
    assert "CHEATS: C" in text
    assert all(word in text for word in
               ("INVINCIBLE", "FREEZE", "SPEED", "EXTRA LIFE", "SKIP LEVEL"))


# Pause


def test_pause_stops_the_clock(
    session: Session, wide_grid: Grid, window: TextWindow
) -> None:
    """Pause: the menu shows over the game and the time stops.

    Args:
        session: Session with an empty highscore table.
        wide_grid: 11x5 test grid with two linked corridors.
        window: Recording window that keeps the text written.
    """
    play = make_play(session, wide_grid)
    play.update(0.2)
    pause = play.press("p")
    assert isinstance(pause, PauseScreen)
    elapsed = play.game.level.elapsed
    assert pause.update(10.0) is pause
    assert play.game.level.elapsed == elapsed
    text = drawn(pause, window)
    assert "PAUSED" in text and "RESUME" in text and "MAIN MENU" in text
    assert "SCORE" in text


def test_pause_between_levels_stops_the_wait(
    session: Session, wide_grid: Grid
) -> None:
    """Pause between levels: the wait before the next level stops.

    Args:
        session: Session with an empty highscore table.
        wide_grid: 11x5 test grid with two linked corridors.
    """
    play = make_play(session, wide_grid)
    play.game.phase = Phase.CLEARED
    play.game._wait = CLEAR_DELAY
    pause = play.press("escape")
    assert isinstance(pause, PauseScreen)
    pause.update(CLEAR_DELAY * 5)
    assert play.game.phase is Phase.CLEARED and play.game.number == 1


@pytest.mark.parametrize("keys", [("return",), ("escape",), ("p",)])
def test_resume_continues_where_it_stopped(
    session: Session, wide_grid: Grid, keys: tuple[str, ...]
) -> None:
    """Resume: the same game, with the same time left, score and lives.

    Args:
        session: Session with an empty highscore table.
        wide_grid: 11x5 test grid with two linked corridors.
        keys: Keys that leave the pause menu.
    """
    play = make_play(session, wide_grid)
    play.update(0.2)
    before = (play.game.level.remaining_time, play.game.player.score,
              play.game.player.lives)
    pause = play.press("p")
    assert pause is not None
    pause.update(10.0)
    assert press_all(pause, *keys) is play
    assert (play.game.level.remaining_time, play.game.player.score,
            play.game.player.lives) == before


def test_pause_menu_moves_without_steering(
    session: Session, wide_grid: Grid
) -> None:
    """Direction keys only move the pause menu's active option.

    Args:
        session: Session with an empty highscore table.
        wide_grid: 11x5 test grid with two linked corridors.
    """
    play = make_play(session, wide_grid)
    pause = play.press("p")
    assert isinstance(pause, PauseScreen)
    assert pause.press("down") is pause
    assert pause.menu.active == 1
    assert play.game.player.queued is None


def test_back_to_the_main_menu_saves_nothing(
    session: Session, wide_grid: Grid
) -> None:
    """Back to the main menu: no end screen and the table is unchanged.

    Args:
        session: Session with an empty highscore table.
        wide_grid: 11x5 test grid with two linked corridors.
    """
    play = make_play(session, wide_grid)
    play.game.player.score = 900
    assert isinstance(press_all(play, "p", "down", "return"), MainMenu)
    assert session.table.entries == ()
    assert not session.path.exists()


# End screen


def test_victory_end_screen(session: Session, window: TextWindow) -> None:
    """Victory: congratulations and the final score.

    Args:
        session: Session with an empty highscore table.
        window: Recording window that keeps the text written.
    """
    text = drawn(EndScreen(session, True, 5230), window)
    assert "CONGRATULATIONS" in text and "005230" in text


def test_defeat_end_screen(session: Session, window: TextWindow) -> None:
    """Defeat: the game over title and the final score.

    Args:
        session: Session with an empty highscore table.
        window: Recording window that keeps the text written.
    """
    text = drawn(EndScreen(session, False, 870), window)
    assert "GAME OVER" in text and "000870" in text
    assert "ENTER YOUR NAME" in text


def test_typing_a_name(session: Session, window: TextWindow) -> None:
    """Typing a name: letters come out in upper case.

    Args:
        session: Session with an empty highscore table.
        window: Recording window that keeps the text written.
    """
    end = EndScreen(session, False, 10)
    press_all(end, "a", "n", "a")
    assert end.name == "ANA"
    assert "ANA_" in drawn(end, window)


def test_digits_and_space_are_typed(session: Session) -> None:
    """Digits and the space bar are typed as they are.

    Args:
        session: Session with an empty highscore table.
    """
    end = EndScreen(session, False, 10)
    press_all(end, "b", "o", "b", "space", "7")
    assert end.name == "BOB 7"


def test_backspace_erases(session: Session) -> None:
    """Backspace erases the last character.

    Args:
        session: Session with an empty highscore table.
    """
    end = EndScreen(session, False, 10)
    press_all(end, "a", "n", "a", "backspace")
    assert end.name == "AN"


def test_other_keys_are_not_typed(session: Session) -> None:
    """Keys that are not letters, digits or space write nothing.

    Args:
        session: Session with an empty highscore table.
    """
    end = EndScreen(session, False, 10)
    press_all(end, "up", "tab", "[1]", "-", "p")
    assert end.name == "P"


def test_name_at_full_length(session: Session) -> None:
    """Name at full length: an eleventh character is not added.

    Args:
        session: Session with an empty highscore table.
    """
    end = EndScreen(session, False, 10)
    press_all(end, *"abcdefghij")
    press_all(end, "b")
    assert end.name == "ABCDEFGHIJ"


def test_valid_name_is_saved(session: Session) -> None:
    """Valid name: saved in the table and the file, then the main menu.

    Args:
        session: Session with an empty highscore table.
    """
    end = EndScreen(session, False, 4200)
    assert isinstance(press_all(end, "a", "n", "a", "return"), MainMenu)
    assert session.table.entries == (Entry("ANA", 4200),)
    assert HighscoreTable.load(session.path).entries == session.table.entries


@pytest.mark.parametrize("keys", [(), ("space", "space")])
def test_empty_name_is_refused(
    session: Session, keys: tuple[str, ...]
) -> None:
    """Empty name: Enter keeps the end screen and the table unchanged.

    Args:
        session: Session with an empty highscore table.
        keys: Keys typed before Enter.
    """
    end = EndScreen(session, False, 4200)
    assert press_all(end, *keys, "return") is end
    assert session.table.entries == ()


def test_skip_saving(session: Session) -> None:
    """Skip saving: Esc goes to the menu without adding the score.

    Args:
        session: Session with an empty highscore table.
    """
    end = EndScreen(session, False, 4200)
    assert isinstance(press_all(end, "a", "escape"), MainMenu)
    assert session.table.entries == ()
    assert not session.path.exists()


def test_full_table_low_score(session: Session, window: TextWindow) -> None:
    """Full table, low score: a notice, no name field, Enter goes back.

    Args:
        session: Session with an empty highscore table.
        window: Recording window that keeps the text written.
    """
    for index in range(10):
        session.table.add(f"P{index}", 500 + index)
    end = EndScreen(session, False, 300)
    text = drawn(end, window)
    assert "000300" in text and "NOT IN THE TOP 10" in text
    assert "ENTER YOUR NAME" not in text
    press_all(end, "a")
    assert end.name == ""
    assert end.update(1.0) is end
    assert isinstance(end.press("return"), MainMenu)
    assert len(session.table.entries) == 10
