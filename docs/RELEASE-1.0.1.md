This version fixes a long black window at the start, above all on Windows.

- **The first picture comes sooner.** 1.0.0 prepared the graphics for all four resolutions before it showed anything, and on Windows a part of that came back at every start. On a slow computer that could take minutes. Now the game waits only for the resolution you chose and prepares the others in the background.
- **No silent black window.** If preparing the graphics card takes a moment, the window says so and keeps answering. The same goes for a change of resolution in the F1 menu.
- **Windows:** if Direct3D 12 does not start with Microsoft's newer shader compiler, the game now uses Vulkan. Before, it took an old compiler that can need minutes at every start.
- **For your reports:** a report from RecompLauncher now also holds the game's log.

### Start here

You need an image of your own disc as an `.iso` file: the European disc `SCES-52389`. I tested version 1.00. The setup now also takes 1.01 and 2.00. Of these I only tried a modified copy of 1.01, up to two minutes of a quick race. If you have another version, please tell me how it goes.

- **Windows x64:** [download the portable EXE](https://github.com/PipeKnight/wrc-4/releases/download/v1.0.1/WRC4-Windows-x64.exe), run it and choose the disc image. The Easy Setup ZIP contains the same EXE and the RecompLauncher profile.
- **Linux x64:** run the [AppImage](https://github.com/PipeKnight/wrc-4/releases/download/v1.0.1/WRC4-Linux-x64.AppImage), or extract the tarball and run `WRC4/AppRun`.
- **Apple Silicon, macOS 15+:** open the DMG and copy WRC4 to Applications. The app is signed ad hoc, without Apple's notarization.

Windows downloads its build tools on first use, about 320 MB, and so does Linux if the system lacks them; Linux needs Python 3.10+ and curl. macOS needs [build tools](https://github.com/PipeKnight/wrc-4/blob/v1.0.1/README.md#download-and-play). The first start builds the game on your computer. That took between 16 and 41 minutes on a test machine with slow cores that was busy with other work. Later starts go straight to the game.

**Coming from an older version:** the first start sets the game up once more, so keep the disc image at hand. Your memory card, keys and settings stay.

### Driving

| | Keyboard | Controller |
| --- | --- | --- |
| Throttle, brake | Up and Down, or W and S | Cross and Square, or the right stick |
| Steer | Left and Right, or A and D | Left stick or D-pad |
| Handbrake | Space | Circle or R2 |
| Gear down, gear up | Q, E | L1, R1 |
| Change view | C | Triangle |
| Look back | B | L2 |
| Pause | Esc | Start |
| Menu of this program: picture, quick saves, keys, quit | F1 | Hold Select, then press Start |

In the menus, Enter chooses and C or Backspace goes back. This is the standard layout of the game's own controller menu. For analog triggers, start with `--controls racing-triggers`. If the game is slow, choose 1x under F1, or start with `--scale low-spec`; [measured speeds](https://github.com/PipeKnight/wrc-4/blob/v1.0.1/README.md#what-works-and-what-nobody-has-tested).

### What I tested

I tested with programs that press the buttons, on Linux. **I have not played it by hand.**

- **Start:** with an NVIDIA card on a busy test machine and nothing prepared, the first picture came after 14 seconds; in 1.0.0 it took 48. The next starts took about 2.0 seconds.
- **Picture:** a paused stage looks exactly the same as in 1.0.0, at 1x and at 3x, also after changing the resolution while the others are still being prepared.
- **Setup:** a whole setup with the real disc.
- **Windows:** I measured the start with my Rally Evolved port, which has the same graphics part, in Wine, a program that runs Windows software on Linux. In 1.0.0 Direct3D 12 needed 23 seconds for its shaders even at the second start; now it needs 5.

### Known limits

- Not tried: the game on a real Windows PC with this version, a Mac, a Steam Deck, AMD and Intel graphics cards.
- The other limits are those of [1.0.0](https://github.com/PipeKnight/wrc-4/releases/tag/v1.0.0).

If something is wrong, please [open an issue](https://github.com/PipeKnight/wrc-4/issues) with your system, your graphics card and the newest file from the `logs` folder. Please do not post disc data.

The icon is the game's official cover art. It belongs to its owners and is not covered by the MIT licence.

I use AI coding tools to help implement and test the port.

[Setup and controls](https://github.com/PipeKnight/wrc-4/blob/v1.0.1/README.md) · [Tested routes](https://github.com/PipeKnight/wrc-4/blob/v1.0.1/docs/STATUS.md) · [Checks and limitations](https://github.com/PipeKnight/wrc-4/blob/v1.0.1/docs/ACCEPTANCE.md)
