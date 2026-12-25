This is the first public build of my independent port of WRC 4 (Evolution Studios, 2004). It needs your own **European PS2 disc image (SCES-52389)** as an `.iso` file. Other editions are not accepted. No game files or BIOS are included.

I tested this build with programs that press the buttons, on Linux. **Nobody has played it by hand yet, and it is still slow:** see "Speed" below.

### Start here

- **Windows x64:** [Download the portable EXE](https://github.com/PipeKnight/wrc-4/releases/download/v0.1.0/WRC4-Windows-x64.exe), run it and select the disc image. The Easy Setup ZIP contains that same EXE and the RecompLauncher profile.
- **Linux x64:** run the AppImage, or extract the tarball and run `WRC4/AppRun`.
- **Apple Silicon, macOS 15+:** open the DMG and copy WRC4 to Applications. The ZIP contains the same app and the RecompLauncher profile. The app is ad-hoc signed.

Linux and macOS need [build tools](https://github.com/PipeKnight/wrc-4/blob/v0.1.0/README.md#download-and-play). Windows downloads its tools on first use, about 320 MB. Setup compiles the game on your computer and prepares the start of a stage. That took about 27 minutes on a busy test machine with slow cores; later starts are quick. Keep the disc image available for play.

### Controls

| | Keyboard | Controller |
| --- | --- | --- |
| Accelerate, confirm | Space | Cross |
| Brake | B | Square |
| Steer | A and D, or the arrow keys | left stick or D-pad |
| Start | Escape | Start |
| Quick menu | F1 | Select and Start together |

The quick menu holds quick saves, picture, resolution and keys, also for the buttons not listed here. For analog triggers, launch with `--controls racing-triggers`.

### Speed

The game needs 50 pictures a second. On eight weak processor cores (the efficiency cores of an i5-13500) with a strong graphics card, the start of a stage reached 35 at normal resolution and 28 at 2x; a quieter place with spectators reached 48 and 33. I measured this with a slightly earlier build. A faster processor helps. Try 1x first, or `--scale low-spec`.

### What I tested

- The first two stages of a championship on Novice, Monte Carlo SS1 and SS2, each driven from the start line to the finish, with a save and a full restart in between. The times of both stages add up to the standings exactly. This was a slightly earlier build.
- With the 128 patches, software renderer: championship, Monte Carlo SS1 from the start line to the finish with pad input only, 14th and last in 08:21.02, 0 misses, at most
3.1 m off the path. Its five splits add up. On through result, standings and repair menu, where the game saves; a new start from power-on offered "Continue Game" and came back
before SS2 Sigale.
- A whole quick race in Greece with an earlier build. Its replay was saved and played again after a restart.
- Setting the game up from this disc image with the AppImage, and a start with every setting that the RecompLauncher profile offers.

The packages for all three systems are built and checked on GitHub's machines without game data.

### Known limits

- Not tested by hand: the picture on a real screen, sound and films, real controllers and wheels.
- Not tested with a disc: a real Windows PC and a Mac. Starting the game through RecompLauncher is untested too.
- Not played: a whole rally or championship to its end, the other rallies, two players, higher difficulties, languages other than English.
- A stage I have not driven can stutter on first use while something new is compiled.

If something is wrong, please [open an issue](https://github.com/PipeKnight/wrc-4/issues) with your system, your graphics card and the newest file from the `logs` folder. Please do not post disc data.

The icon is the game's official cover art. It belongs to its owners and is not covered by the MIT licence.

I use AI coding tools to help implement and test the port.

[Setup and controls](https://github.com/PipeKnight/wrc-4/blob/v0.1.0/README.md) · [Tested routes](https://github.com/PipeKnight/wrc-4/blob/v0.1.0/docs/STATUS.md) · [Checks and limitations](https://github.com/PipeKnight/wrc-4/blob/v0.1.0/docs/ACCEPTANCE.md)
