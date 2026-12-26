This update corrects three faults in the picture, draws a little faster and shortens the black window at the first start. My independent port of WRC 4 (Evolution Studios, 2004) needs your own **European PS2 disc image (SCES-52389)** as an `.iso` file. Other editions are not accepted. No game files or BIOS are included.

I tested it with programs that press the buttons, on Linux. **I have not played it by hand.**

### Picture faults that are gone

| | 0.1.0 | 0.1.1 |
| --- | --- | --- |
| Cockpit view | The inside of the car's roof could be bright green, over about a fifth of the picture | It is dark, as it should be |
| Rear wing | A thin turquoise line could run along the upper edge | The wing has only its own colour |
| Headlamps on the road, as in Monte Carlo SS2 | A pattern of small dots beside the car | Even light |

### What is new

- **Faster drawing.** On eight slow processor cores the start of a stage went from 83 to 88 pictures a second at 1x, and from 50 to 58 at 2x. The game needs 50.
- **A shorter black window at the first start.** The setup now also prepares the graphics card. On my busy Linux test computer with an NVIDIA card the second picture was there after less than 1 second instead of 20 to 31. The setup takes about half a minute longer there. I have not tried other cards and systems.
- **Slow uploads to the graphics card.** On Linux with an NVIDIA card some starts of my ports sent pictures to the card very slowly. The game now notices this and takes another way.
- **No sound driver:** the game now also starts on a computer without a usable sound driver, without sound, and keeps its speed.
- **Full screen on Linux without a window manager** shows the whole picture instead of a cut-off part.
- **A setup that is closed early really ends.** Before, a hidden part of it could go on working for some minutes.

**Coming from 0.1.0:** the first start sets the game up once more, which takes as long as the first time, so keep the disc image at hand. Your memory card, keys and settings stay.

### Start here

- **Windows x64:** [Download the portable EXE](https://github.com/PipeKnight/wrc-4/releases/download/v0.1.1/WRC4-Windows-x64.exe), run it and select the disc image. The Easy Setup ZIP contains that same EXE and the RecompLauncher profile.
- **Linux x64:** run the AppImage, or extract the tarball and run `WRC4/AppRun`.
- **Apple Silicon, macOS 15+:** open the DMG and copy WRC4 to Applications. The ZIP contains the same app and the RecompLauncher profile. The app is ad-hoc signed.

Linux and macOS need [build tools](https://github.com/PipeKnight/wrc-4/blob/v0.1.1/README.md#download-and-play). Windows downloads its tools on first use, about 320 MB. Setup compiles the game on your computer and prepares the start of a stage. That took between 27 and 41 minutes on a test machine with slow cores that was busy with other work; later starts are quick. Keep the disc image available for play.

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

The game needs 50 pictures a second. Start of a stage on slow processor cores (the efficiency cores of an i5-13500) with a strong graphics card, average and in brackets the slowest 5 %:

| Cores | 1x | 2x |
| --- | --- | --- |
| 2 | 59 (42) | 46 (35) |
| 4 | 88 (76) | 59 (52) |
| 8 | 88 (77) | 58 (52) |

At 3x and 4x such cores are too slow (at best 44 and 37 on average). I have not measured weak graphics cards. If the game is slow, choose 1x in the quick menu, or start with `--scale low-spec`. I took these figures shortly before the last corrections.

### What I tested

- **Pictures against 0.1.0:** ten scenes at 1x and 2x, among them menus, starts, drives, replays and results. Apart from the three corrections only single pixels at edges differ. At 1x I also compared the arithmetic with my exact reference: no visible difference, except for a few pixels in one picture.
- **The long drives were made with earlier builds:** the first two stages of a championship on Novice, Monte Carlo SS1 and SS2, with a save and a full restart in between; a whole quick race in Greece with its replay. I have not repeated them with this version.
- **Setup:** I set the game up from the disc image with the AppImage of 0.1.0, and started it with every setting that the RecompLauncher profile offers.

The packages for all three systems are built and checked on GitHub's machines without game data.

### Known limits

- Not tested by hand: the picture on a real screen, sound and films, real controllers and wheels.
- Not tested with a disc: a real Windows PC and a Mac. Starting the game through RecompLauncher is untested too.
- Not played: a whole rally or championship to its end, the other rallies, two players, higher difficulties, languages other than English.
- A stage I have not driven can stutter on first use while something new is compiled.

If something is wrong, please [open an issue](https://github.com/PipeKnight/wrc-4/issues) with your system, your graphics card and the newest file from the `logs` folder. Please do not post disc data.

The icon is the game's official cover art. It belongs to its owners and is not covered by the MIT licence.

I use AI coding tools to help implement and test the port.

[Setup and controls](https://github.com/PipeKnight/wrc-4/blob/v0.1.1/README.md) · [Tested routes](https://github.com/PipeKnight/wrc-4/blob/v0.1.1/docs/STATUS.md) · [Checks and limitations](https://github.com/PipeKnight/wrc-4/blob/v0.1.1/docs/ACCEPTANCE.md)
