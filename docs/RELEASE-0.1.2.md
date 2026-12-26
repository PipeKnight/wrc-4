**The Windows versions 0.1.0 and 0.1.1 refused the right disc with the message "This is another disc". That is corrected here; I am sorry for the trouble.** The setup now also works on Linux systems that come without build tools, such as SteamOS. If 0.1.1 already works for you on Linux or a Mac, you do not need this version. My independent port of WRC 4 (Evolution Studios, 2004) needs your own **European PS2 disc image (SCES-52389)** as an `.iso` file. It has to be **version 1.00**: versions 1.01 and 2.00, which have the same number, are not accepted yet. No game files or BIOS are included.

I tested it with programs that press the buttons, on Linux. **I have not played it by hand.**

### Changes since 0.1.1

- **Windows accepts the right disc.** The program looked for the disc's start file in the wrong way and never found it, so nobody could start the game there. Linux and macOS use another check and were not affected.
- **SteamOS and other Linux systems without build tools:** the setup stopped at once because Clang was missing. It now downloads the build tools itself: 320 MB once, 1.5 GB in the game's data folder, nothing in the system. A broken download goes on where it stopped. Systems that have the tools use their own, as before.
- **When a setup fails:** the newest file in the folder `logs` now says why. On Linux, a start without RecompLauncher also shows a window with the error, on KDE too, and the disc image can be chosen in a KDE window.
- **Little memory:** the setup compiles fewer files at the same time when less than 3 GB of memory is free.
- **When a disc is refused:** the message now names what was found, the program and the version, instead of only "This is another disc".
- **Disc images in packed forms**, such as `.chd`, get a message that says what to do.

The game itself has not changed.

**Coming from 0.1.0 or 0.1.1:** the first start sets the game up once more, so keep the disc image at hand. Your memory card, keys and settings stay.

### Start here

- **Windows x64:** [Download the portable EXE](https://github.com/PipeKnight/wrc-4/releases/download/v0.1.2/WRC4-Windows-x64.exe), run it and select the disc image. The Easy Setup ZIP contains that same EXE and the RecompLauncher profile.
- **Linux x64:** run the [AppImage](https://github.com/PipeKnight/wrc-4/releases/download/v0.1.2/WRC4-Linux-x64.AppImage), or extract the tarball and run `WRC4/AppRun`.
- **Apple Silicon, macOS 15+:** open the DMG and copy WRC4 to Applications. The ZIP contains the same app and the RecompLauncher profile. The app is ad-hoc signed.

Windows downloads its build tools on first use, about 320 MB, and so does Linux if the system lacks them; Linux needs Python 3.10+ and curl. macOS needs [build tools](https://github.com/PipeKnight/wrc-4/blob/v0.1.2/README.md#download-and-play). Setup compiles the game on your computer and prepares the start of a stage. That took between 16 and 41 minutes on a test machine with slow cores that was busy with other work. Keep the disc image available for play.

### Controls

| | Keyboard | Controller |
| --- | --- | --- |
| Accelerate, confirm | Space | Cross |
| Brake | B | Square |
| Steer | A and D, or the arrow keys | left stick or D-pad |
| Start | Escape | Start |
| Quick menu | F1 | Select and Start together |

The quick menu holds quick saves, picture, resolution and keys, also for the buttons not listed here. For analog triggers, launch with `--controls racing-triggers`. If the game is slow, choose 1x in the quick menu, or start with `--scale low-spec`; [measured speeds](https://github.com/PipeKnight/wrc-4/blob/v0.1.2/README.md#what-works-and-what-nobody-has-tested).

### What I tested

- **The Windows check of the disc:** the program itself ran under Wine on Linux with my disc image. 0.1.1 refused it, this version accepts it, begins the setup and refuses another game.
- **The setup without build tools** comes from my port of Initial D: Special Stage. There the whole setup ran with only the programs that SteamOS has. For this game I had only tested it with made-up downloads when I wrote these notes.
- **With 0.1.1:** the update over 0.1.0 kept the memory card and the keys. A test program continued a saved championship, and started a quick race.
- **With earlier builds:** the first two stages of a championship on Novice with a save and a restart in between; a whole quick race in Greece with its replay. I have not repeated these drives.

The packages for all three systems are built and checked on GitHub's machines without game data.

### Known limits

- **A real SteamOS, its Gaming Mode and AMD Radeon cards are untested.** If it does not work for you there, please send me the newest file from the `logs` folder. The build tools cannot be installed if the data folder's path contains `[`, `]`, a comma or a colon.
- Not tested by hand: the picture on a real screen, sound and films, real controllers and wheels.
- Not tested: the whole setup and the game on a real Windows PC or a Mac. Starting the game through RecompLauncher is untested too.
- Not played: a whole rally or championship to its end, the other rallies, two players, higher difficulties, languages other than English.
- A stage I have not driven can stutter on first use while something new is compiled.

If something is wrong, please [open an issue](https://github.com/PipeKnight/wrc-4/issues) with your system, your graphics card and the newest file from the `logs` folder. Please do not post disc data.

The icon is the game's official cover art. It belongs to its owners and is not covered by the MIT licence.

I use AI coding tools to help implement and test the port.

[Setup and controls](https://github.com/PipeKnight/wrc-4/blob/v0.1.2/README.md) · [Tested routes](https://github.com/PipeKnight/wrc-4/blob/v0.1.2/docs/STATUS.md) · [Checks and limitations](https://github.com/PipeKnight/wrc-4/blob/v0.1.2/docs/ACCEPTANCE.md)
