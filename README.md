# WRC 4 Recomp

An independent port of WRC 4 (Evolution Studios, 2004) for PlayStation 2. It compiles the game on your computer from your own disc
and runs it in a window. It works with the European disc `SCES-52389` and was tested with version 1.00.

Files are on the [Releases](https://github.com/PipeKnight/wrc-4/releases) page; the newest version is 1.0.5. **Nobody has played the port by hand yet**;
the table below says what was tested and how.

No game data is included. You need an image of your own disc (`.iso`). A version 1.01
and a version 2.00 exist under the same number. Of these, only a modified copy of 1.01 was tried; [status](docs/STATUS.md) says how far.
The setup takes every version with this number and names an untested one in its log.

## What works, and what nobody has tested

Everything was tested with programs that press the buttons, on Linux and without a screen.

| | |
| --- | --- |
| Seen working | Two stages of the championship on Novice (Monte Carlo SS1 and SS2) with saving and a restart between them, and the standings after them. A whole quick race in Greece, its replay saved and played again after a restart |
| Setup | From the Linux AppImage with a real disc image, and a start with each setting for RecompLauncher |
| Speed | **Fast enough at normal resolution and at 2x with four weak cores. Too slow at 3x and 4x, and with two weak cores.** The game needs 50 frames per second. At the start of a stage, four efficiency cores of an i5-13500 with a strong graphics card average 88 at normal resolution, 59 at 2x, 44 at 3x and 37 at 4x. Two of these cores average 59 at normal resolution and drop to 42. Measured shortly before 0.1.1; 0.1.0 is slower, at 2x by about a seventh |
| Not tested by hand | Screen, sound and films, real controllers and wheels |
| Not tested with a disc | A real Windows PC and a Mac. There the packages were only built, and tested with a made-up program |
| Not played | A whole rally or championship to its end, the other rallies, two players, higher difficulties, other languages |

[Status](docs/STATUS.md) names the evidence, [acceptance](docs/ACCEPTANCE.md) what is open, and [launcher features](docs/LAUNCHER.md) what
the RecompLauncher profile covers.

## Download and play

| System | File | Needed first |
| --- | --- | --- |
| Windows x64 | `WRC4-Windows-x64.exe`, or `WRC4-Easy-Setup-Windows-x64.zip` for RecompLauncher | nothing; the first start downloads the build tools |
| Linux x64 | `WRC4-Linux-x64.AppImage` or `.tar.gz` | Python 3.9+ and curl; the first start downloads the build tools if the system lacks them |
| macOS 15 or later, Apple Silicon | `WRC4-macOS-arm64.dmg`, or the `.zip` for RecompLauncher | Python 3.9+ (Apple's own will do), Clang, CMake, Ninja, SDL2, for example `brew install cmake ninja sdl2` and Xcode's command line tools |

The game needs a graphics card with Direct3D 12 or Vulkan (on a Mac: Metal). On Windows, Intel graphics of the 4th Core generation (2013) and older have neither. The game starts there, but the processor has to draw the picture, and that is usually too slow to play.

Start it and choose your disc image. The first start builds the game, which took between 16 and 41 minutes on a test machine with slow cores that was busy with other work. It needs about 280 MB, on Windows
about 0.4 GB more for the compiler. A Linux system without Clang, CMake, Ninja and the SDL2 development files, such as SteamOS, downloads 320 MB
of build tools into the data folder; they take 1.5 GB there and change nothing in the system. If the data folder's path has characters such
as `:` `,` `[` in it, the tools go to `~/.local/share/game-build-tools` instead, because CMake cannot work from such a place. Later starts go straight to the game.
If something fails, the newest file in the folder `logs` says why.

**The data folder** holds everything of the game: memory card, keys, quick saves, logs, the compiler and the compiled game. On Windows it takes about 0.6 GB
after the setup, which needs 2.5 GB free while it runs. Deleting it removes the game. The program says at the start where it is.

- **Windows:** a window asks for the disc image and a few settings. Once it is switched off, it comes back with `--settings` or Ctrl held at the start.
  The first start also asks for the folder, shows the free space of the drive and suggests `WRC4Recomp` beside the program.
  If you have played an older version, its folder stays in use: `%LOCALAPPDATA%\WRC4Recomp`. To move it, hold Shift while you start the program,
  or start it with `--move`. A small file `WRC4Recomp.txt` in `%LOCALAPPDATA%` only notes the folder, so that a newer program finds it.
  `--where` lists where everything is.
- **Linux:** `~/.local/share/WRC4Recomp`.
- **macOS:** `~/Library/Application Support/WRC4Recomp`.
- **RecompLauncher** keeps it in `recompdata` inside the game's folder.

On Linux and macOS, `WRC4_DATA` or `--data-dir` names another folder. Graphics drivers keep their own stores of finished graphics programs elsewhere.

- On Windows the start window has full screen, the resolution, VSync, the kind of controls, the graphics interface and the helper threads. "As set in the F1 menu" leaves a choice
  to the game's own menu.
- **Helper threads** (start window, RecompLauncher, or `--helper-threads on`): two more threads share the work of drawing. On Linux they are on unless you choose `off`. On Windows they are new and off at first: with four
  processor cores or more they may make the game faster at 2x and higher, and they take more memory, about 250 MB in my WRC II Extreme port. With two cores leave them off: there they gained nothing. If the picture stops or looks wrong with them,
  switch them off again and tell me.
- **F1**, or Select and Start together, opens the menu: quick saves, picture, resolution, keys, quit. A note at the start says so.
- **Display settings in F1** has full screen, window size, VSync, less input lag and the pictures a second. A change counts at once and is kept in `keys.ini`. "Less input lag" lets no picture wait to be drawn, which can cost speed on a slow PC.
- The keyboard has new keys since 1.0.0, made for driving. A `keys.ini` with changed keys stays as it is; otherwise the new keys replace the
  old ones at the next start. F1, Change keys changes them. They expect the standard layout in the game's own controller menu.

  | Keys | In a race | In the menus |
  | --- | --- | --- |
  | Arrow keys or W A S D | Throttle, brake, steering | Move |
  | Space | Handbrake | |
  | Q, E | Gear down, gear up | |
  | C or Backspace | Change view | Back |
  | B | Look back | |
  | Enter | Throttle | Choose |
  | Esc | Pause and go on | |

- `--controls racing-triggers` puts accelerator and brake on the triggers and leaves the buttons free; `--controls wheel` is for wheels.
- 16:9: choose it in the game, Options, Game Options, Visual, Aspect Ratio. The window follows that choice: a window that you have
  not resized grows wider, and a full screen of that shape is filled.
- **Picture format** (F1, Display settings, or the start window): **4:3** is the picture as the game has it, also with its own 16:9. **16:9, stretched** pulls the
  whole picture wide. With the **wide race camera** a race fills a window or screen that is wider than 4:3, up to 32:9, and shows more of the road; the
  speedometer and the other displays keep their shape, and the menus stay as they are. It counts at once. `--wide-camera` and `--widescreen` do the same for one start.
- The game knows the layouts of many more controllers, from a list that players keep together. One that is not in it joins when you
  press a button on it. If its buttons are in the wrong places, F1, Change keys swaps them. If a pad has an X-input mode, that one is always known.
- A controller that drops out and comes back gets its old port. F1, Change keys, Gamepad buttons, Controllers changes the ports.
- `--scale 1` or `--scale low-spec` helps slow computers. `--help` lists every option.

## How it is built

The game's program is packed on the disc, so only its loader can be translated in advance. The setup builds the runner, starts the disc for a
second without a window, and translates the game when it lies unpacked in memory. It also takes the programs of the first vector unit from there
([vu0.py](tools/vu0.py)) and builds them in. Then it plays the start of a stage unseen, so that the programs of the second unit are compiled too.

## Developing

```sh
python3 tools/package.py                          # packages for this system, in local/packages
python3 tools/desktop.py --prepare --disc IMAGE   # what a player's first start does; without --prepare it also plays
python3 -m unittest discover -s tests

tools/build.sh wrc-4 IMAGE                        # the build that the test scripts use
python3 tools/probe.py local/backend wrc-4 IMAGE local/qa/boot --frames 2000 --press 1900:cross:12
```

The backend is [ps2-native-recomp](https://github.com/exoteric33/ps2-native-recomp), pinned in `tools/backend.py`, with the patches in
`patches/order.txt`. For the Windows package see [docs/WINDOWS-PACKAGE.md](docs/WINDOWS-PACKAGE.md). What carries over from my WRC: Rally Evolved
port is in [docs/CARRY-OVER.md](docs/CARRY-OVER.md).

Images, the boot program, generated code, saves and captures stay under `local/`, outside Git.

## Credits

- [ps2-native-recomp](https://github.com/exoteric33/ps2-native-recomp) by exoteric33, Samir Nuri and others (MIT up to 17 December 2026): the
  translator and the runtime, at a pinned revision. The `upstream-*.patch` files bring later MIT commits by ripsnort, exoteric33, Stilgear and
  AsuraSerph to it; each names its commits. The other patches are shared with my other PS2 ports;
  `auto-compiling.patch` is from my TOCA Race Driver 3 port by way of WRC II Extreme.
- [SDL_GameControllerDB](https://github.com/mdqinc/SDL_GameControllerDB) at commit `70f82c2cf9390c3f0add552eb36b60d360c4f91d`, unchanged: the button
  layouts of controllers that SDL itself does not know, under the [zlib licence](third_party/gamecontrollerdb/LICENSE).

The build tools for Linux systems without any come from [conda-forge](https://conda-forge.org) and are installed with
[micromamba](https://github.com/mamba-org/mamba). They are downloaded to the player's computer and are not part of this project's files; each
package keeps its own licence.

The icon is the game's official cover. It belongs to its owners and is not covered by the MIT licence ([details](packaging/ICON.md)).
