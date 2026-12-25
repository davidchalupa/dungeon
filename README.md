# Dungeon Game

An upcoming 2D raycasting retro-RPG video game, so far with a codename only, with procedurally generated levels, combat, and RPG mechanics.

<div align="center"><img src="https://davidchalupa.github.io/dungeon_game.png" width="588" alt="Dungeon game" /></div>

## Usage

### Installation and running on Linux

To get `pygame` working on Linux, one has to first run:

```
sudo apt update
sudo apt install libsdl2-dev libsdl2-image-dev libsdl2-mixer-dev libsdl2-ttf-dev libfreetype6-dev
```

Only then `requirements.txt` can be used to install the dependencies.

To install the game, navigate to the main directory and run:

```
./install_game.sh
```

Then, to run the game:

```
./run_game.sh
```

### Installation and running on Windows

As a first step, install Python from here: https://www.python.org/downloads/windows/.

**Important**: as of late 2026, `pygame` framework on which this game is built seems to be supported on Windows
only by Python 3.13 or older. Please download and install Python 3.13 or older.

Support for newer versions of Python is in progress.

To install the game, navigate to the main directory and run:

```
install_game.bat
```

Then, to run the game:

```
run_game.bat
```
