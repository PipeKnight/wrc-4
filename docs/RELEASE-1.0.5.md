More of the road in races, a page for the display settings in F1, and a setup that goes on where it was interrupted.

- **A wide race camera.** With it a race fills a wide window or screen, up to 32:9, and shows more of the road. Nothing is stretched, and the menus keep their shape. Choose it in F1 under **Display settings → Picture format**, in the start window or in RecompLauncher. Without a choice the picture stays 4:3, as before.
- **F1 has a page "Display settings".** Picture format, full screen, window size, VSync, less input lag and the pictures a second in a corner, all while you play. What you set in RecompLauncher or the start window still wins, and its line is then locked.
- **Windows: a start window.** It asks for your disc image and offers full screen, resolution, VSync, controls and the graphics interface. You can switch it off; hold Ctrl while you start the program to see it again.
- **An interrupted setup goes on where it stopped.** If the long step of the setup is closed or the PC restarts, the finished parts stay. Before, that step began again from nothing, and on slow computers it takes up to an hour.
- **Slow computers get the time they need.** Steps of the setup were ended after an hour or an hour and a half, even if they were still working. Now they go on as long as something moves.
- **"Auto" resolution no longer drops to 1x at the start.** While the game still prepared parts of itself, Auto took the slow pictures for a slow graphics card and stayed at 1x.
- **A slow disk holds the game up less.** The disc image is read beside the game.
- **For trying out on Windows: "Helper threads".** Two more threads share the work of drawing. I have not measured how much they bring in this game. On Windows they are off, and nothing changes unless you switch them on in the start window, in RecompLauncher or with `--helper-threads on`. I'd like to hear what they do on your PC.
- **Windows: the files never go into another game's folder.** If you chose the folder of another of my ports, this game went inside it, and deleting the other game would have taken your memory card along. Now the program refuses such a folder.
- **macOS: Apple's own Python is enough.** The setup used something that came with Python 3.10 and stopped with the 3.9 that Apple delivers. I have not tried a whole setup on a Mac.
- **The setup log says more.** It has the times and names the processor and the graphics card, which helps me with reports.

### Start here

You need an image of your own disc as an `.iso` file: the European disc `SCES-52389`. I tested version 1.00. The setup now also takes 1.01 and 2.00. Of these I only tried a modified copy of 1.01, up to two minutes of a quick race. If you have another version, please tell me how it goes.

- **Windows x64:** [download the portable EXE](https://github.com/PipeKnight/wrc-4/releases/download/v1.0.5/WRC4-Windows-x64.exe), run it and choose the disc image. The Easy Setup ZIP contains the same EXE and the RecompLauncher profile.
- **Linux x64:** run the [AppImage](https://github.com/PipeKnight/wrc-4/releases/download/v1.0.5/WRC4-Linux-x64.AppImage), or extract the tarball and run `WRC4/AppRun`.
- **Apple Silicon, macOS 15+:** open the DMG and copy WRC4 to Applications. The app is signed ad hoc, without Apple's notarization.

Windows downloads its build tools on first use, about 320 MB, and so does Linux if the system lacks them; Linux needs Python 3.9+ and curl. macOS needs [build tools](https://github.com/PipeKnight/wrc-4/blob/v1.0.5/README.md#download-and-play). The first start builds the game on your computer. That took between 16 and 41 minutes on a test machine with slow cores that was busy with other work. Later starts go straight to the game.

**Coming from an older version:** the first start sets the game up once more, so keep the disc image at hand. Your memory card, keys and settings stay. On Windows it downloads about 115 MB of build tools for that.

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

In the menus, Enter chooses and C or Backspace goes back. This is the standard layout of the game's own controller menu. For analog triggers, start with `--controls racing-triggers`. If the game is slow, choose 1x under F1, or start with `--scale low-spec`; [measured speeds](https://github.com/PipeKnight/wrc-4/blob/v1.0.5/README.md#what-works-and-what-nobody-has-tested).

### Known limits

- After a change of the picture format the view follows about a tenth of a second later. For that moment the picture looks stretched or squeezed.
- I tried the wide camera and the new page with the real game on Linux only, and not with two players or over a whole stage.
- Not tried: the game on a real Windows PC with this version, a Mac, a Steam Deck, AMD and Intel graphics cards.
- The other limits are those of [1.0.1](https://github.com/PipeKnight/wrc-4/releases/tag/v1.0.1).

If something is wrong, please [open an issue](https://github.com/PipeKnight/wrc-4/issues) with your system, your graphics card and the newest file from the `logs` folder. Please do not post disc data.

The icon is the game's official cover art. It belongs to its owners and is not covered by the MIT licence.

I use AI coding tools to help implement and test the port.

[Setup and controls](https://github.com/PipeKnight/wrc-4/blob/v1.0.5/README.md) · [Tested routes](https://github.com/PipeKnight/wrc-4/blob/v1.0.5/docs/STATUS.md) · [Checks and limitations](https://github.com/PipeKnight/wrc-4/blob/v1.0.5/docs/ACCEPTANCE.md)
