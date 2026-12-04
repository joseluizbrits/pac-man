"""The screens of the program and the way from one to the next."""

import random
import string
from pathlib import Path
from typing import Protocol

from pacman.config import GameConfig
from pacman.game import Game, Phase
from pacman.gfx import Color, Image, Window
from pacman.highscore import MAX_NAME, HighscoreTable, clean_name
from pacman.level import Level
from pacman.player import Direction
from pacman.render import WINDOW_HEIGHT, WINDOW_WIDTH, Hud, Renderer

STEP = 1 / 120
MAX_FRAME = 0.25
END_DELAY = 2.0
KEY_DIRECTIONS = {
    "up": Direction.UP, "w": Direction.UP, "z": Direction.UP,
    "left": Direction.LEFT, "a": Direction.LEFT, "q": Direction.LEFT,
    "down": Direction.DOWN, "s": Direction.DOWN,
    "right": Direction.RIGHT, "d": Direction.RIGHT,
}
ENTER_KEYS = ("return", "enter")
PAUSE_KEYS = ("escape", "p")
BACK_KEYS = ("escape", *ENTER_KEYS)

START_GAME = "START GAME"
VIEW_HIGHSCORES = "VIEW HIGHSCORES"
INSTRUCTIONS = "INSTRUCTIONS"
EXIT = "EXIT"
RESUME = "RESUME"
MAIN_MENU = "MAIN MENU"

INSTRUCTION_LINES = (
    "MOVE: ARROWS, W A S D OR Z Q S D",
    "PAUSE: ESC OR P",
    "MENUS: UP, DOWN AND ENTER",
    "CHEATS: C TURNS THEM ON, THEN 1 INVINCIBLE, 2 FREEZE GHOSTS,",
    "3 DOUBLE SPEED, 4 EXTRA LIFE, 5 SKIP LEVEL",
    "",
    "EAT EVERY PELLET TO CLEAR A LEVEL.",
    "A SUPER-PACGUM MAKES THE GHOSTS EDIBLE FOR A WHILE.",
    "A GHOST TOUCH OR THE END OF THE TIME COSTS A LIFE.",
    "CLEAR ALL THE LEVELS TO WIN; NO LIVES LEFT ENDS THE GAME.",
)

_WHITE: Color = (255, 255, 255)
_YELLOW: Color = (255, 221, 0)
_GREY: Color = (150, 150, 150)
_BLACK: Color = (0, 0, 0)
# The graphics layer cannot measure text, so every screen writes its lines
# from one fixed column instead of centering them.
_LEFT = 260
_TOP = 150
_LINE = 36
_PANEL = (580, 200)
_WIDE_INDENT = -160
_NAME_KEYS = {
    "space": " ",
    **{key: key.upper() for key in string.ascii_lowercase + string.digits},
}


class Screen(Protocol):
    """One screen of the program: menus, the game or the end screen."""

    def press(self, key: str) -> "Screen | None":
        """Handle a key; return the next screen, or None to quit.

        Args:
            key: Name of the key pressed.

        Returns:
            The next screen, or None to quit the program.
        """

    def update(self, elapsed: float) -> "Screen":
        """Let real seconds pass; return the next screen.

        Args:
            elapsed: Real seconds since the last frame.

        Returns:
            The screen to show next, possibly this one.
        """

    def draw(self, window: Window) -> None:
        """Draw the whole screen on a cleared window.

        Args:
            window: Window to draw on.
        """


class Session:
    """What every screen shares: settings, seeds and the highscores."""

    def __init__(self, config: GameConfig, rng: random.Random,
                 table: HighscoreTable, path: Path) -> None:
        """Keep the shared state; the table is already loaded from path.

        Args:
            config: Game settings.
            rng: Source of the seeds of new games.
            table: Highscore table loaded at start.
            path: Highscore file the table is saved to.
        """
        self.config = config
        self.rng = rng
        self.table = table
        self.path = path

    def new_game(self) -> Game:
        """Start a game from level 1.

        Returns:
            The new game.
        """
        return Game(self.config, self.rng)

    def save_score(self, name: str, score: int) -> None:
        """Add a valid name and score to the table and write the file.

        Args:
            name: Valid player name.
            score: Final score of the game.
        """
        self.table.add(name, score)
        self.table.save(self.path)


class FixedStep:
    """Turns real elapsed time into a whole number of fixed game steps."""

    def __init__(self, step: float, max_frame: float) -> None:
        """Set the step length and the longest frame time that counts.

        Args:
            step: Length of one game step, in seconds.
            max_frame: Most seconds a single frame may add, so a stall does not
                make the game jump ahead.
        """
        self._step = step
        self._max_frame = max_frame
        self._pending = 0.0

    def advance(self, elapsed: float) -> int:
        """Add elapsed seconds and return how many steps are now due.

        Args:
            elapsed: Real seconds since the last frame.

        Returns:
            The number of whole steps to run; the remainder waits for later.
        """
        self._pending += min(elapsed, self._max_frame)
        count = int(self._pending / self._step)
        self._pending -= count * self._step
        return count


class Menu:
    """A list of options, one of them active."""

    def __init__(self, options: tuple[str, ...]) -> None:
        """Make the first option active.

        Args:
            options: Text of the options, top to bottom.
        """
        self.options = options
        self.active = 0

    def press(self, key: str) -> str | None:
        """Move with up and down; return the option chosen with Enter.

        Args:
            key: Name of the key pressed.

        Returns:
            The active option when Enter was pressed, None otherwise.
        """
        if key in ENTER_KEYS:
            return self.options[self.active]
        direction = KEY_DIRECTIONS.get(key)
        if direction is Direction.UP:
            self.active = (self.active - 1) % len(self.options)
        elif direction is Direction.DOWN:
            self.active = (self.active + 1) % len(self.options)
        return None

    def draw(self, window: Window, row: int) -> None:
        """Write the options from a row, the active one marked.

        Args:
            window: Window to draw on.
            row: Screen row of the first option.
        """
        for index, option in enumerate(self.options):
            color = _YELLOW if index == self.active else _WHITE
            if index == self.active:
                _write(window, ">", row + index, color, -24)
            _write(window, option, row + index, color)


class MainMenu:
    """The first screen: start, highscores, instructions or exit."""

    def __init__(self, session: Session) -> None:
        """Show the four options with Start Game active.

        Args:
            session: State shared by all the screens.
        """
        self._session = session
        self.menu = Menu((START_GAME, VIEW_HIGHSCORES, INSTRUCTIONS, EXIT))

    def press(self, key: str) -> Screen | None:
        """Open the chosen screen; Exit or Esc quits.

        Args:
            key: Name of the key pressed.

        Returns:
            The next screen, or None to quit the program.
        """
        if key == "escape":
            return None
        choice = self.menu.press(key)
        if choice == START_GAME:
            return PlayScreen(self._session, self._session.new_game())
        if choice == VIEW_HIGHSCORES:
            return HighscoresScreen(self._session)
        if choice == INSTRUCTIONS:
            return InstructionsScreen(self._session)
        if choice == EXIT:
            return None
        return self

    def update(self, elapsed: float) -> Screen:
        """Stay: nothing moves on the menu.

        Args:
            elapsed: Real seconds since the last frame.

        Returns:
            This same screen.
        """
        return self

    def draw(self, window: Window) -> None:
        """Write the title and the options.

        Args:
            window: Window to draw on.
        """
        _write(window, "PAC-MAN", 0, _YELLOW)
        self.menu.draw(window, 2)
        _write(window, "UP, DOWN: CHOOSE   ENTER: SELECT", 8, _GREY)


class HighscoresScreen:
    """The top ten, until Esc or Enter goes back."""

    def __init__(self, session: Session) -> None:
        """Keep the session for its table and the way back.

        Args:
            session: State shared by all the screens.
        """
        self._session = session

    def press(self, key: str) -> Screen | None:
        """Go back to the main menu on Esc or Enter.

        Args:
            key: Name of the key pressed.

        Returns:
            The main menu, or this screen for any other key.
        """
        return MainMenu(self._session) if key in BACK_KEYS else self

    def update(self, elapsed: float) -> Screen:
        """Stay: nothing moves here.

        Args:
            elapsed: Real seconds since the last frame.

        Returns:
            This same screen.
        """
        return self

    def draw(self, window: Window) -> None:
        """Write rank, name and score in columns, or that none exist.

        Args:
            window: Window to draw on.
        """
        _write(window, "HIGHSCORES", 0, _YELLOW)
        entries = self._session.table.entries
        if not entries:
            _write(window, "NO SCORES YET", 2)
        for rank, entry in enumerate(entries, start=1):
            _write(window, f"{rank}.", rank + 1)
            _write(window, entry.name, rank + 1, _WHITE, 60)
            _write(window, f"{entry.score:06d}", rank + 1, _WHITE, 300)
        _write(window, "ENTER OR ESC: BACK", 13, _GREY)


class InstructionsScreen:
    """The controls and rules, until Esc or Enter goes back."""

    def __init__(self, session: Session) -> None:
        """Keep the session for the way back.

        Args:
            session: State shared by all the screens.
        """
        self._session = session

    def press(self, key: str) -> Screen | None:
        """Go back to the main menu on Esc or Enter.

        Args:
            key: Name of the key pressed.

        Returns:
            The main menu, or this screen for any other key.
        """
        return MainMenu(self._session) if key in BACK_KEYS else self

    def update(self, elapsed: float) -> Screen:
        """Stay: nothing moves here.

        Args:
            elapsed: Real seconds since the last frame.

        Returns:
            This same screen.
        """
        return self

    def draw(self, window: Window) -> None:
        """Write the controls and the rules.

        Args:
            window: Window to draw on.
        """
        _write(window, "INSTRUCTIONS", 0, _YELLOW, _WIDE_INDENT)
        for row, line in enumerate(INSTRUCTION_LINES, start=2):
            _write(window, line, row, _WHITE, _WIDE_INDENT)
        _write(window, "ENTER OR ESC: BACK", 13, _GREY, _WIDE_INDENT)


class PlayScreen:
    """A game being played, with the HUD and the phase messages."""

    def __init__(self, session: Session, game: Game) -> None:
        """Start the clock of a game; drawing waits for the window.

        Args:
            session: State shared by all the screens.
            game: Game to play.
        """
        self._session = session
        self.game = game
        self._stepper = FixedStep(STEP, MAX_FRAME)
        self._ending = END_DELAY
        self._renderer: Renderer | None = None
        self._drawn: Level | None = None

    def press(self, key: str) -> Screen | None:
        """Steer, or pause; keys do nothing once the game is over.

        Args:
            key: Name of the key pressed.

        Returns:
            The pause screen on Esc or P, this screen otherwise.
        """
        if self.game.finished:
            return self
        if key in PAUSE_KEYS:
            return PauseScreen(self._session, self)
        self._cheat(key)
        direction = KEY_DIRECTIONS.get(key)
        if direction is not None:
            self.game.steer(direction)
        return self

    def _cheat(self, key: str) -> None:
        """Turn cheat mode on or off with C; 1 to 5 act only while on.

        Args:
            key: Name of the key pressed.
        """
        game = self.game
        if key == "c":
            game.toggle_cheats()
            return
        actions = {
            "1": game.toggle_invincible, "2": game.toggle_frozen,
            "3": game.toggle_fast, "4": game.add_life,
            "5": game.skip_level,
        }
        if key in actions and game.cheats.enabled:
            actions[key]()

    def update(self, elapsed: float) -> Screen:
        """Advance the game in fixed steps; show the end screen after it.

        Args:
            elapsed: Real seconds since the last frame.

        Returns:
            The end screen once END_DELAY has passed after the game ended,
            this screen otherwise.
        """
        if self.game.finished:
            self._ending -= elapsed
            if self._ending > 0:
                return self
            return EndScreen(self._session, self.game.phase is Phase.WON,
                             self.game.player.score)
        for _ in range(self._stepper.advance(elapsed)):
            if self.game.finished:
                break
            self.game.update(STEP)
        return self

    def draw(self, window: Window) -> None:
        """Draw the level, the HUD and the message of the phase.

        Args:
            window: Window to draw on.
        """
        level = self.game.level
        if self._renderer is None or level is not self._drawn:
            self._renderer = Renderer(window, level.grid)
            self._drawn = level
        self._renderer.draw(level)
        hud = Hud(window)
        hud.draw(self.game.player.score, self.game.player.lives,
                 self.game.number, level.remaining_time)
        if self.game.cheats.enabled:
            hud.draw_cheats(self.game.cheats.labels())
        _draw_message(hud, self.game.phase)


class PauseScreen:
    """The pause menu over a stopped game."""

    def __init__(self, session: Session, play: PlayScreen) -> None:
        """Keep the paused game to go back to.

        Args:
            session: State shared by all the screens.
            play: Game screen that was paused.
        """
        self._session = session
        self._play = play
        self.menu = Menu((RESUME, MAIN_MENU))
        width, height = _PANEL
        self._panel = Image(width, height)
        self._panel.fill(0, 0, width, height, _BLACK)

    def press(self, key: str) -> Screen | None:
        """Resume on Resume, Esc or P; Main Menu drops the game.

        Args:
            key: Name of the key pressed.

        Returns:
            The paused game, the main menu, or this screen.
        """
        if key in PAUSE_KEYS:
            return self._play
        choice = self.menu.press(key)
        if choice == RESUME:
            return self._play
        if choice == MAIN_MENU:
            return MainMenu(self._session)
        return self

    def update(self, elapsed: float) -> Screen:
        """Stay, without passing the time to the game.

        Args:
            elapsed: Real seconds since the last frame.

        Returns:
            This same screen.
        """
        return self

    def draw(self, window: Window) -> None:
        """Draw the stopped game, then the menu on a panel over it.

        Args:
            window: Window to draw on.
        """
        self._play.draw(window)
        width, height = _PANEL
        window.put_image(self._panel, (WINDOW_WIDTH - width) // 2,
                         (WINDOW_HEIGHT - height) // 2)
        _write(window, "PAUSED", 5, _YELLOW)
        self.menu.draw(window, 7)


class EndScreen:
    """The final score and, if it made the top ten, the name entry."""

    def __init__(self, session: Session, won: bool, score: int) -> None:
        """Decide once whether the score enters the table.

        Args:
            session: State shared by all the screens.
            won: Whether the game was won.
            score: Final score of the game.
        """
        self._session = session
        self.won = won
        self.score = score
        self.qualifies = session.table.qualifies(score)
        self.name = ""

    def press(self, key: str) -> Screen | None:
        """Type the name; Enter saves a valid one, Esc skips.

        Args:
            key: Name of the key pressed.

        Returns:
            The main menu after Esc or a save, this screen otherwise.
        """
        if key == "escape":
            return MainMenu(self._session)
        if key in ENTER_KEYS:
            return self._confirm()
        if self.qualifies:
            self._type(key)
        return self

    def update(self, elapsed: float) -> Screen:
        """Stay: nothing moves here.

        Args:
            elapsed: Real seconds since the last frame.

        Returns:
            This same screen.
        """
        return self

    def draw(self, window: Window) -> None:
        """Write the title, the score and the name field or the notice.

        Args:
            window: Window to draw on.
        """
        if self.won:
            _write(window, "CONGRATULATIONS, YOU WIN!", 0, _YELLOW)
        else:
            _write(window, "GAME OVER", 0, _YELLOW)
        _write(window, f"FINAL SCORE {self.score:06d}", 2)
        if self.qualifies:
            _write(window, "NEW HIGHSCORE! ENTER YOUR NAME:", 4)
            _write(window, self.name + "_", 5, _YELLOW)
            _write(window, "ENTER: SAVE   ESC: SKIP", 7, _GREY)
        else:
            _write(window, "NOT IN THE TOP 10", 4)
            _write(window, "ENTER OR ESC: MAIN MENU", 6, _GREY)

    def _confirm(self) -> Screen:
        """Save a valid name and go to the menu; stay on an invalid one.

        Returns:
            The main menu, or this screen when the name is not valid yet.
        """
        if not self.qualifies:
            return MainMenu(self._session)
        name = clean_name(self.name)
        if name is None:
            return self
        self._session.save_score(name, self.score)
        return MainMenu(self._session)

    def _type(self, key: str) -> None:
        """Erase on Backspace; add a letter, digit or space if room.

        Args:
            key: Name of the key pressed.
        """
        if key == "backspace":
            self.name = self.name[:-1]
            return
        char = _NAME_KEYS.get(key)
        if char is not None and len(self.name) < MAX_NAME:
            self.name += char


def _write(window: Window, text: str, row: int,
           color: Color = _WHITE, indent: int = 0) -> None:
    """Write a line of a screen at a row of the fixed column.

    Args:
        window: Window to draw on.
        text: Line to write.
        row: Screen row, from the top of the text area.
        color: Color of the text.
        indent: Pixels to move the line from the fixed column.
    """
    window.put_text(text, _LEFT + indent, _TOP + row * _LINE, color)


def _draw_message(hud: Hud, phase: Phase) -> None:
    """Write the message of a phase over the maze, if it has one.

    Args:
        hud: HUD that writes the messages.
        phase: Current phase of the game.
    """
    if phase is Phase.CLEARED:
        hud.draw_cleared()
    elif phase is Phase.WON:
        hud.draw_victory()
    elif phase is Phase.LOST:
        hud.draw_game_over()
