**Happy New Year!** 🎄

This is version 1.0.0 of my independent port of WRC 4, one of the New Year releases of all my racing ports. Thank you to everyone who played, sent logs and told me what was broken. Many of the fixes in these games started with your reports.

1.0.0 doesn't mean finished. It's a new starting point, and I'll keep improving the games in the new year. Have a great 2027, and drive carefully, at least outside the game!

### What is new since 0.1.2

- **A keyboard made for driving.** The arrow keys or W A S D now drive in a race and move through the menus. The brake is no longer on B. If you have changed any keys, yours stay; otherwise the new ones replace the old ones at the next start. The table is below.
- **16:9.** Choose it in the game's own options, and the window follows: it shows more of the road at the sides instead of a squeezed picture. A window that you have not resized grows wider, and a full screen of that shape is filled.
- **Other versions of the disc.** The setup no longer refuses them; see below which ones I tried.
- **How to leave the game.** For five seconds at the start it says **F1: menu and quit**.
- **Controllers that the game does not know by their model** now work. Many get their layout from a list that players keep together. One that is not on it joins when you press a button. If its buttons are in the wrong places, swap them under **F1 → Change keys → Gamepad buttons**.
- **A controller that drops out** stops the race with the game's own message. When it comes back, it belongs to the same player as before.
- **No usable graphics card:** the game needs Direct3D 12 or Vulkan, on a Mac Metal. Without them it could crash at the start on Windows. Now it starts, says so, and lets the processor draw the picture, which is usually too slow to play. Intel graphics of the 4th Core generation (2013) and older are such a case on Windows.
- **Saving** no longer holds the game up while the memory card file is written.
- **RecompLauncher:** Play opens the game at once, and on Windows no empty console window stays beside it.
- **Setup:** if the last preparations fail, the setup now goes on, and the game does that work while you play.
- **Starting with an option,** such as `--scale 1`, uses the disc image that you chose before. It no longer has to be named again.
- **Linux:** the setup also works in folders with characters such as `:` `,` or `[` in their names.
- **For your reports:** when the game is too slow, the log now says how busy the processor was and how long the game waited for the graphics card.

### Start here

You need an image of your own disc as an `.iso` file: the European disc `SCES-52389`. I tested version 1.00. The setup now also takes 1.01 and 2.00. Of these I only tried a modified copy of 1.01, up to two minutes of a quick race. If you have another version, please tell me how it goes.

- **Windows x64:** [download the portable EXE](https://github.com/PipeKnight/wrc-4/releases/download/v1.0.0/WRC4-Windows-x64.exe), run it and choose the disc image. The Easy Setup ZIP contains the same EXE and the RecompLauncher profile.
- **Linux x64:** run the [AppImage](https://github.com/PipeKnight/wrc-4/releases/download/v1.0.0/WRC4-Linux-x64.AppImage), or extract the tarball and run `WRC4/AppRun`.
- **Apple Silicon, macOS 15+:** open the DMG and copy WRC4 to Applications. The app is signed ad hoc, without Apple's notarization.

Windows downloads its build tools on first use, about 320 MB, and so does Linux if the system lacks them; Linux needs Python 3.10+ and curl. macOS needs [build tools](https://github.com/PipeKnight/wrc-4/blob/v1.0.0/README.md#download-and-play). The first start builds the game on your computer. That took between 16 and 41 minutes on a test machine with slow cores that was busy with other work. Later starts go straight to the game.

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

In the menus, Enter chooses and C or Backspace goes back. This is the standard layout of the game's own controller menu. For analog triggers, start with `--controls racing-triggers`. If the game is slow, choose 1x under F1, or start with `--scale low-spec`; [measured speeds](https://github.com/PipeKnight/wrc-4/blob/v1.0.0/README.md#what-works-and-what-nobody-has-tested).

### What I tested

I tested with programs that press the buttons, on Linux. **I have not played it by hand.**

- **Driving:** Two stages of the championship on Novice, Monte Carlo SS1 and SS2, with saving and a restart between them; a whole quick race in Greece and its replay. That was with earlier builds; I have not repeated it.
- **New in this version:** throttle and brake on the right stick, pause and the menus with the buttons that the new keys press; 16:9 in a window and in full screen; a virtual controller that drops out in a stage and comes back; starts with an NVIDIA card, without any graphics driver and with one that only imitates a card.

### Known limits

- **Nobody has driven with the new keys by hand yet.** Please tell me how they feel. F1, Change keys changes them.
- Not tried: the whole setup and the game on a real Windows PC or a Mac, a Steam Deck, AMD and Intel graphics cards, real controllers and wheels, sound and films by ear and eye.
- Not played: a whole rally or championship to its end, the other rallies, two players, higher difficulties, languages other than English.
- Two weak processor cores are too few, and 3x and 4x need strong ones.
- A stage I have not driven can stutter on first use while something new is compiled.

If something is wrong, please [open an issue](https://github.com/PipeKnight/wrc-4/issues) with your system, your graphics card and the newest file from the `logs` folder. Please do not post disc data.

The icon is the game's official cover art. It belongs to its owners and is not covered by the MIT licence.

I use AI coding tools to help implement and test the port.

[Setup and controls](https://github.com/PipeKnight/wrc-4/blob/v1.0.0/README.md) · [Tested routes](https://github.com/PipeKnight/wrc-4/blob/v1.0.0/docs/STATUS.md) · [Checks and limitations](https://github.com/PipeKnight/wrc-4/blob/v1.0.0/docs/ACCEPTANCE.md)
