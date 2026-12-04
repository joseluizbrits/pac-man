PAC-MAN - Ghosts! More ghosts!
==============================

A maze game for the 42 curriculum: eat every pellet, avoid the four ghosts,
clear all the levels.


STARTING THE GAME
-----------------

This folder holds three files:

    pac-man (pac-man.exe on Windows)   the game
    config.json                        the game settings
    README.txt                         this file

Double-click pac-man (or pac-man.exe) to play with the config.json of this
folder. On Linux, you may first need: chmod +x pac-man

To use another configuration file, start the game from a terminal:

    ./pac-man other-config.json          (Linux)
    pac-man.exe other-config.json        (Windows)

Error messages (missing or invalid configuration, for example) are printed
in the terminal. If the game closes right away after a double-click, start it
from a terminal in this folder to read the message.

The Linux build was made on Ubuntu 26.04 (glibc 2.43) and needs a system at
least that recent. On an older one it fails with "GLIBC_2.43 not found"; in
that case, build the game from the source (see the project README, "make
install" then "make package").


MAIN MENU
---------

    Start Game        play a new game
    View Highscores   the top 10 scores
    Instructions      the controls, in the game
    Exit              quit


CONTROLS
--------

    Menus         Up / Down (arrows, W/S, Z/S) and Enter
    Main menu     Esc quits
    Highscores,
    Instructions  Enter or Esc goes back to the main menu
    Game          Arrow keys, W A S D or Z Q S D to move
    Game          Esc or P pauses (Resume or Main Menu)
    Name entry    Letters, digits, Space, Backspace; Enter saves, Esc skips
    Anywhere      Closing the window quits


RULES
-----

Eat every pellet to clear a level. A super-pacgum (in the corners) makes the
ghosts edible for a few seconds. A ghost touch, or the end of the level
time, costs a life. Clear all the levels to win; with no lives left the game
is over. If your score makes the top 10, type your name (up to 10 letters,
digits or spaces).


CHEAT MODE
----------

During a game, press C to turn cheat mode on or off. While it is on:

    1   invincibility on/off (ghosts and the timer cost no life)
    2   freeze the ghosts on/off
    3   double speed on/off
    4   one extra life (up to 9)
    5   skip the level (no points for the pellets left)


CONFIGURATION (config.json)
---------------------------

The file is JSON with comments (# and // to the end of the line, /* ... */
blocks). A missing key uses its default and a value out of range is moved to
the nearest limit, each with a warning in the terminal.

    highscore_filename        file for the top 10, next to config.json
                              (default highscores.json)
    levels                    one {"width": W, "height": H} per level, in
                              maze cells: width 14-40, height 10-30; at least
                              10 levels are played (default 21x15)
    lives                     1-9 (default 3)
    pacgum                    maximum pellets per level, 1-10000
                              (default 500)
    points_per_pacgum         0-100000 (default 10)
    points_per_super_pacgum   0-100000 (default 50)
    points_per_ghost          0-100000 (default 200)
    seed                      seed of the first maze, 1-2147483647
                              (default 42)
    level_max_time            seconds per level, 10-3600 (default 90)


HIGHSCORES
----------

The top 10 is saved in highscores.json, in the same folder as the
configuration file used. Delete that file to reset the scores.
