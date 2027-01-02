# WRC 4 — status

## Since 1.0.4, not released yet

- **The game's files never go into the folder of another game.** Somebody who chose the folder of another of my ports got this game's folder inside it, and deleting the other game then took this memory card along. Such a folder and everything in it are
  refused now, in the window and with `--move`. A game that was only set up is known by the first line of "About this folder.txt". Found by my Wangan Midnight port; `packaging/GameFolder.cs` has the repair of my engine ps2nr (b0b2f75). One thing is new here:
  that line also keeps the game's own folder its own when somebody renamed the memory card in it, and a folder from before that text is known by its usual name (ps2nr ec45b92, found by my Battle Gear 3 port). `tests/windows_folder.py` has all cases. **Open:** its first run, which needs Windows.
- **After 1.0.5: the log of a setup with Python 3.9 names a fault of the setup itself.** `traceback.format_exception` with the error alone needs 3.10, so the log would have shown that mistake instead of the real one. Found by Rumble Racing. `tests/test_python39.py` looks for such calls in
  all packaged scripts, and GitHub now checks the Mac package with Apple's Python. **Open:** the first run there.
- **The setup works with Python 3.9**, the version that Apple delivers. Only the folder for the time being needed 3.10. `tools/scratch.py` and its test are from my engine ps2nr (5befb5e), unchanged. GitHub runs that test and loads the player's scripts with Apple's Python. **Open:** a whole setup with it.
- **No Windows start looks through all PowerShell modules.** The script that runs at every start loads the two modules it needs by name, as my engine ps2nr does (f8e0c26).
  Here the start program already names Windows' own modules only, and on one Windows 11 PC the line made no difference (half a second with and without it).
- **The long translation goes on where the setup was interrupted.** It compiles a few very big libraries, ten minutes to an hour, and began again from nothing each time. `patches/ee-live-resume.patch` names the files after what they are made from and no longer after
  the time of day, so that a compiler cache can know them, and notes a checksum with every finished file and library. `tools/desktop.py` keeps the folder; only what agrees with its checksum is used again. In the game itself nothing of an interrupted
  translation is kept, as before. The bar now moves with every big library; it stood still after the first. `ps2resumetest` needs no game and no compiler, and the check of the packages runs it on all three systems. On Windows it works in a folder whose letters the
  system's code page lacks, and is itself started from one, as on GitHub: there the first form of the test did not find its own program. The resuming was right.
  Seen with the real disc on Linux, without a compiler cache: ended by force after 1,050 seconds and again after as long, it was ready in the third part; 3 libraries and 171 of 180 files were
  kept the first time, 27 libraries and 99 of 164 files the second, a file that I had cut short on purpose was made again, no program went on alone, and nothing unfinished was left. Before, five parts of this length always began at the first file.
  A saved game then gave the same 66 pictures as in 1.0.4, and nothing was translated again.
  **Open:** sound, and the same on Windows.
- **A slow computer no longer loses a step of the setup to a time limit.** The long translation ended after 90 minutes in all and the setup with it. The unseen race ended after an hour, and the game then compiled all its vector programs while playing. Now only
  an hour without a new picture, program, file or log line ends them. Looks are counted, not the clock, which also runs while the computer sleeps. The limit for preparing the graphics card (ten minutes) counts from the last log line, too; a stop there only makes
  the first start longer. Found in Tourist Trophy. Tried with a made-up game and a made-up clock (`tests/test_tools.py`); the old code fails these tests. **Open:** a setup on a computer that really is this slow. The engine itself still gives up when one batch of
  vector programs takes ten minutes.
- **A start window on Windows.** It asks for the disc image and offers full screen, resolution, VSync, controls and the graphics interface, all options that `tools/desktop.py` already had. The choices are kept in `start.txt` in the data folder. It can be
  switched off and comes back with Ctrl or `--settings`. `packaging/StartWindow.cs` is the file of my WRC II Extreme port, unchanged (e14a55c); what it offers was first in WRC: Rally Evolved. An option on the command line, as RecompLauncher gives them, never opens it.
  Tried on Windows 11 with the program built from the sources and stand-ins for the build tools and the game (`tests/windows_folder.py`, `tests/windows_launcher.py`): every choice reaches the game, a wrong image is refused, and choosing and moving the
  folder work as before. **Open:** the window of a finished package with the real game, and other display scalings.
- **Auto waits for the compiler.** While vector programs are still being compiled, the game runs slowly, and Auto took that for a slow graphics card: it went to 1x and stayed there. Pictures with many programs still in the slow way no longer count, for a
  minute at most. `patches/auto-compiling.patch`, from my TOCA Race Driver 3 port (61414bf) by way of WRC II Extreme. `ps2autoscaletest` needs no game, and the check of the packages runs it on all three systems. **Open:** the limit of 200 slow calls a picture was measured in TOCA Race Driver 3, not here.
- **A page "Display settings" in F1**: full screen, window size, VSync on or off, less input lag, and the pictures a second in a corner. Kept in `keys.ini`; what the launcher or a variable sets wins and locks its line; without a choice nothing changes.
  `patches/f1-display-settings.patch` is Rumble Racing's, `patches/window-size-format.patch` Kaido Racer's, both unchanged; `patches/window-size-game-wide.patch` is new.
  The window sizes follow the picture: when the game's own option switches to 16:9, a window of one of the offered sizes gets wider, also at the next start; one pulled by hand stays. `ps2displaysettingstest` needs no game, and the check of the packages runs it on all three systems; `ps2padtest` passes as before.
  **Tried in windows of the real game** with real keys, on Linux, drawn by the processor and by a software card with Vulkan: one size larger, VSync, less input lag and the speed go into `keys.ini` and are there at the next start; a size given at the start stays and locks its line;
  the window follows the game's own 16:9. **Open:** full screen from this page, Windows and macOS, and a real graphics card.
- **The disc image is read beside the game**, by a thread of its own, so a slow or sleeping disk holds picture and sound less often. On by itself when somebody plays in a window; `PS2_DISC_BESIDE=0` turns it off. `patches/disc-beside.patch` is from my engine ps2nr (dfd8b2b5), fitted.
  Against 1.0.4 with the real disc, without a window and with the reader switched on: the start through the menus into a race (8,000 fields, 160 pictures) and a saved drive (600 fields, 12 pictures): pictures, sound and length are the same, also with a disk made to take 120 ms longer at every fifth read. `ps2discbesidetest` needs no game, and the check of the packages runs it on all three systems.
  **Open:** a disk that really sleeps or is slow, Windows and macOS.
- **Picture format: 4:3, 16:9 stretched, or a wide race camera** (F1, Display settings; the start window; RecompLauncher). With the wide camera a race fills a window wider than 4:3 and shows more of the road, the menus keep their shape, and the displays are moved
  together so that they keep theirs. `patches/wide-while-driving.patch` is WRC II Extreme's (2aa5a16), fitted, with `patches/game-format-wrc2.patch` below it. The game goes by one value for the shape of its picture; the patch writes the window's shape there
  while a race is drawn. New is how a stage is known: a byte that the game sets with the start of a stage and clears after it. That code occurs once in this game and not in WRC 3, and the byte agrees with 17 kept states (menus, service area, races, replays). `ps2formattest` has both, with made-up memory.
  **Tried in windows of the real game**, on Linux, drawn by the processor: chosen in F1 while driving the window gets wide, the car keeps its shape and there is more road, also at 21:9; menus and the car menu stay 4:3, races, replays and their pause menu are wide; the start takes the choice and keeps it.
  After a change the view follows about a tenth of a second later: for that moment the picture is stretched or squeezed. **Open:** a real graphics card, Windows and macOS, split screen, and a whole stage.
- **Helper threads on Windows, on trial.** `--helper-threads on`, also in the start window and for RecompLauncher, lets two more threads share the work of drawing. They are on by default on Linux and stay off on Windows, so nothing changes for
  players who leave it alone. The setting and its test are from my WRC II Extreme port (6db64d9). How much they gain in this game is not measured; in WRC 3 on Linux it was about a fifth at 2x on four slow cores, and in WRC II Extreme nothing on two cores.
  `helper-wait.patch`, unchanged from my Rumble Racing port: showing a picture can send the window a message, and the window's thread was waiting for the helper, so the game could stand still for ever. Now it answers while it waits.
  A made-up program showed 300 pictures in a real window on Direct3D 12 (NVIDIA card) with a message before each; the sources of WRC: Rally Evolved 1.0.4, without the patch, stop there. The check of the packages on Windows does it with 100
  pictures on Microsoft's software device, helpers off and on, and runs `ps2tilelisttest` everywhere. That check has passed on GitHub. **Open:** the game itself with the helpers on Windows.
- **Every text of the start window has room**, and the test of the window names one that has not. Also from WRC II Extreme (b0f97b3).
- **The setup log says when and on what.** Each line begins with the minutes and seconds since the start, and the log says how long it all took. Before "Graphics card ready" it names the processor and the graphics card, as the game's own start
  reports them. From my WRC II Extreme port (f239df1); there the time of a failure stands last, here before the reason, because the start programs show a player everything that follows the reason.
- Esc presses Start and Triangle together. In WRC II Extreme that changed the view at every pause. Here Esc has been Start alone since the driving keys, so nothing changes.

## 2027-01-01 · Version 1.0.4, published

1.0.4 is out since 1 January 2027, built from `298afc0`. The published files were downloaded again and are the checked ones. Checked on Linux with the real disc: the update over the published 1.0.3 keeps card, changed keys and quick save, 66 of 66 pictures of a
saved game are the same, the sound of a drive of 26 seconds too. One of its 26 pictures differs in 10 of 783,360 colour values: 85 corners have a depth one step lower and a few lie a sixteenth of a pixel elsewhere, as the change of the vector unit's reciprocal makes
them. Ten starts with the settings of RecompLauncher, a setup that fails, a second start and another disc passed. The finished Windows program passed a whole setup, clean-up, move and starts under Wine. Not tested: real Windows, AMD or Intel cards, the Mac package
beyond its files, a start from RecompLauncher itself. What is new since 1.0.3:

**Choice of the folder on Windows.** The first start asks where the game's files go; before, they went to `%LOCALAPPDATA%` on drive C. `packaging/GameFolder.cs` and `tests/windows_folder.py` are those of my The Fast and the Furious port (7339adb, bfea995).
The program looks beside itself, then for the noted folder, then at the place of the older versions, which stays in use without a question. `--move` or Shift at the start moves everything, `--where` lists it. With `--data-dir`, as RecompLauncher starts the game,
nothing changes. The key of a finished build leaves out the compiler's own folder, so a moved installation needs no new setup. An installation of 1.0.3 is set up again once, as after every update.

**Clean-up after the setup.** `tools/tidy.py` with its exact list `tools/windows-tools.txt` is the one of my The Fast and the Furious port (3d87b95), which pins the same tools. When the game is ready, the setup sets the files of the build aside, starts the game once
unseen without them and deletes them, or puts them back. On Windows CMake, Ninja, the downloads and the parts of the compiler for other systems go too. Of a build made under Wine 167 MB of 434 stay. The compiler stays, because the game compiles code that turns up late.
If the game has to be compiled again, the Windows program says so and downloads about 115 MB.

**Square brackets.** In a data folder such as `New place [2]` the setup stopped with "needs clang++" under Wine, because CMake reads its own folder as a pattern. The fault has not been seen on Windows itself. CMake runs from a copy in such a case (from my Rumble Racing port, 56c21ec). The package run on
Windows sets the finished EXE up in such a folder, with the real build tools, as far as a made-up disc allows.

**An interrupted setup in a folder with square brackets.** That copy of CMake is deleted at the end of every start, but the build folder names it, so the next start stopped with "cmake ended with code 1" and never went on. Seen on GitHub's Windows in
the log of a test that passed. `tools/build.py` configures anew when another CMake runs than the last time, also if the old copy is still there but no longer whole (the common form, from my Rumble Racing port, 559d0dd). `tests/windows_first_setup.py`
asks the second start to get as far as the first, and breaks a build off twice.

**Checked with the finished Windows program and the real disc, under Wine,** in a folder with square brackets and letters of other alphabets (files of 83fc2b6): a whole setup (4,579 s on a busy machine), the clean-up (tools 920 to 375 MB,
the compiled game 160 MB, everything 534 MB), a second setup with nothing to do, two moves with the same memory card, keys and quick save, and starts before and after them without building or translating anything. The tools lay ready there, because
Wine does not run the PowerShell step; the package run on Windows downloads them. Not checked: a finished game on a real Windows PC, and pictures and sound after a move.

**Travel of triggers and pedals.** The car reacts from pressure 22 and has full throttle by 104 of 255; nothing was measured between 80 and 104, the brake in the same way (24 gives 5 %, 32 gives 15 %, 40 gives 25 %, 56 gives 46 %, 64 gives 56 %, 80 gives 75 %). It was measured with recorded pressures from a saved stage in the build of 1.0.2. Up to 1.0.3 more than half of the travel of an analog trigger or pedal
did nothing. `--controls racing-triggers` and `--controls wheel` now spread the travel over 22 to 104 (`patches/pad-pedal-range.patch`, from my Kaido Battle 2 port). The classic layout keeps its pressures. The controller tests pass in all three
layouts with and without the range (`ps2padtest`), now also the pedals of a wheel. Nobody has driven with it yet, neither with a real trigger nor with a wheel.

**A failed setup says why.** Its last lines name the reason, the first error of the build and, if so, a program that Windows or a virus scanner stopped, a drive without programs, a lack of memory or less than 500 MB of free space. The same lines end the newest `logs/setup-*.log`,
which RecompLauncher sends with a report. `tools/failure.py` and `tests/test_failure.py` are those of my Rumble Racing port (0406719), with the idea and the error codes of Windows from my WRC: Rally Evolved. A runner that is gone or may not start now ends the setup; before,
a virus scanner that removed it went unnoticed until later. GitHub's Windows runs the finished EXE into a build that fails and into tools that cannot be installed. The codes of Windows for blocked programs are only simulated; nobody has tried a real virus scanner.

**The packages.** The tools that make the AppImage come from releases that stay as they are; the files used before are replaced now and then, and then no package can be made. The finished AppImage has to hold exactly the files it was made from (both from my Rumble Racing port, 6940504).
A clean-up that was ended by force no longer leaves a temporary folder behind (from my WRC II Extreme port, 96eb32c).

**A disc image that was cut off is refused.** The setup compares the image with the end of the last file on the disc and names the file and both sizes. Before, such a copy started and the game waited for ever at the first file behind its end. The check is that of my Kaido Racer port;
empty sectors missing at the end of a copy are no fault.

**Five patches that save processor time** (`vu1-processor-cleanup`, `vif-quick-commands`, `page-shifts`, `masked-unpack`, `iop-held-blocks`), the same files as in my ports of WRC II Extreme (7273f17) and the first WRC.
`vu1-cleanup-test-madd` corrects the expectation of one test. The package check runs the tests that belong to them.

**A picture's data is written straight into memory that the graphics card fetches it from** (`frame-in-place`, from my WRC II Extreme port, 7273f17) instead of being copied there. `PS2_GPU_FRAME_IN_PLACE=0` turns it off; without such memory
the data is copied as before. `ps2frameplacetest` tries that memory in the package run on every system.

**The exact sums of the vector unit without a choice for each number** (`vu1-madd-no-choice`, from my port of the first WRC, a2eb485).

**All of them together, measured** (31 December 2026, the build without them against the one with them, from two saved states: a start and a stretch with a crowd):

- Pictures: software renderer 20 of 20 the same. NVIDIA card with Vulkan at 1x, 2x and 3x: 120 of 120 the same, and 120 of 120 without the submit thread, as on Windows. The same processor cycles in every run.
- Processor time a picture, two slow cores of a busy server, median of three rounds in turn (fewer where the queue paused one: crowd at 2x without the patches: 2):

| Scene | 1x | 2x | 3x |
| --- | --- | --- | --- |
| Start | 79.0 to 64.3 ms | 80.3 to 68.8 ms | 95.3 to 79.8 ms |
| Crowd | 55.3 to 47.5 ms | 71.3 to 68.0 ms | 74.0 to 68.5 ms |
| Crowd, as on Windows | 56.9 to 49.0 ms | 75.0 to 63.4 ms | 82.4 to 67.2 ms |

  That is 5 to 19 % less. What each patch gives alone was not measured here. Whether the game holds 50 pictures a second on two slow cores is not shown.
- Not run: Direct3D 12 or Metal with a real graphics card, and a whole stage. After the update the setup compiles the game and its vector programs again, as after every change of the patches.

**Compilers after the end, Linux and macOS.** The compilers that translate code while the game plays went on after the game was closed or had crashed, and slowed the computer until they were done. Now they end with it (`exit-compilers`, from ps2-native-recomp ad607f9 and 1c886f8). Seen in my WRC 3 port, with the same sources of this part, with software Vulkan: closed while it compiled, three compilers were left before and none now, and the game was gone 0.2 s after its last line; killed, two before and none now.
`ps2exitcompilerstest` runs in the package check. Not tested: a real crash; macOS only by that test.

**The vector unit's reciprocal agrees with its divide** (`reciprocal-as-divide`, from my port of WRC: Rally Evolved, where parts of the road went dark for single pictures). This game uses both instructions too, but in 30 seconds of Greece, every picture, I saw
no such shape before the patch either. `ps2reciprocaltest` compares four million numbers in the package check.
That is not proof of what a console does: a recording made on one differs from the new number in the last digit of one result, so the words in the patch, that the two agree on the console, say too much. I keep the change because the visible fault in Rally Evolved is gone with it.

## 2026-12-31 · Version 1.0.3, published

1.0.3 is out since 31 December 2026, built from `f81a138`. The published files were downloaded again and are the checked ones, byte for byte. What was checked is below.

**Vector programs in the setup.** `tools/vu1.py` takes the programs of the second vector unit from the game's memory, one second after power-on, and the build compiles them in: the starts seen while driving WRC 3 and WRC 4, the ones the same programs have in
WRC: Rally Evolved, the head of every program and each place where the game goes on after a pause. For this game that makes 507 starts in 31 programs. So the unseen race of the setup has fewer left to compile. A start that is still missing is compiled while playing, as before. The search rule of my
WRC II Extreme port (e15b7bb) finds the same modules here.

**Second start.** The start tool holds the lock of the setup folder while the game runs, so a second start waited in silence. The holder now writes down whether it sets up or plays; a second start waits for a setup and says so, and ends with code 3 while the game runs
(after my Enthusia port, ce7df8e).

**Progress.** The translation of the unpacked game was meant to be counted since the first version, but the setup looked one folder too high and stayed silent, 280 seconds on the test machine. Now the setup counts its files, the steps of the translator and the runner, the pictures of the unseen race and the seconds of the graphics card, and speaks up after five seconds at the latest when something has moved (after my Enthusia and Bomberman Kart ports).

**Letters in the folder's name.** On Windows, Python read the output of the translator in the old code page, and the translator writes in UTF-8. So some letters in the path of the data folder, such as a user's name, stopped the setup: every letter that the code page lacks, and some that it has. Now every part of the setup uses UTF-8 (from my Rumble Racing port, 0f781df, where GitHub's Windows showed the fault and the cure). The package check uses a folder with Ł and И.

**Everything ends together.** `tools/together.py` is the one of my first WRC port (e7a758f): it ends the whole tree of programs, also compilers that Ninja put into groups of their own. On Windows the EXE ties what it starts to itself (after my Battle Gear 3 port,
cef1aaa); `tests/windows_launcher.py` checks that and the input that it hands on. When the setup or the game ends by itself, the EXE lets go of the rest first (after my R: Racing Evolution port, be22391): an editor that the player opened with `keys.ini` from the F1 menu
belongs to the same group and would be closed with unsaved text. The setup's own group could do the same when the game was played right after the setup; up to 1.0.2 it still can, and `let_go()` (Battle Gear 3 port, 2947634) prevents it.

On Windows, if Direct3D 12 falls back to the older FXC shader compiler, startup now skips shaders for unused resolutions. The first manual switch to a different scale can take longer. Auto keeps its fast return to 1×. DXC, Vulkan and Metal keep their existing behavior.

## 2026-12-29 · 1.0.2 published, and the check of its files

1.0.2 is out since 29 December, built from `33c9031`. Before that, the finished files went through a check on Linux with the real disc. No fault was found. Only the tools for setup and start changed, so it was shorter than that of 1.0.1.

- **Files.** The Linux packages hold the same files as a build made separately from the same commit. Against 1.0.1 only the version, its description and three Python files differ. The EXE (under Wine) and the Linux package take the real disc and refuse the one of WRC 3. The Mac app holds
  the same files as the Linux package, and its DMG the same app as its ZIP.
- **Setup and starts.** A whole setup from an empty folder, two starts, every launcher setting and a stretch of a stage on an NVIDIA card passed.
- **Update over 1.0.1.** The new setup took 2,178 s on a busy machine and prepared 200 vector programs. Memory card, changed keys and quick save stay the same byte for byte, the old build is removed, and nothing is translated again at the start. A quick save made while driving with 1.0.1 loads in both
  versions with the same pictures. A saved replay loads: all 66 pictures are the same as in the check of 1.0.1.

Not covered: the game on a real Windows PC, the way from RecompLauncher through the EXE into the game, a start on a Mac, AMD and Intel graphics, and the test by hand.

## 2026-12-29 · Version 1.0.2

**"The request is not supported" on Windows.** A launcher without a console can leave an input handle that Windows refuses to duplicate. Python does that as soon as the output of a program is redirected and its input is not named, so the start of the game
could fail with error 50. A player reported it for two other ports. Every start of the setup and of the game names its input now. `tests/test_input_handle.py` starts a program through the port's own start function with such a handle, with and without the
correction; it needs Windows. All four tests of the file passed on Windows 11. Not tried: the whole way from
RecompLauncher through the EXE into the game.

The setup that is closed while it unpacks a download needed no repair here: it puts each part in place only when it is complete. The published 1.0.1 of WRC 3 went on after such an interruption. A start without a sound driver works since 0.1.1.

## 2026-12-28 · 1.0.1 published, and the check of its files

1.0.1 is out since 28 December, built from `6d884b9`. Before that, the finished files went through a full check on Linux with the real disc. No fault was found.

- **Files.** The Linux packages hold the same files as a build made separately from the same commit, and the EXE holds the same sources. The EXE (under Wine) and the Linux package take the real disc and refuse the one of WRC 3. In the Mac files the
  contents, version, icon and launcher profile were checked; the ZIP and the DMG hold the same app.
- **Setup and starts.** The whole setup from an empty folder passed (2,017 s on a busy machine, 200 vector programs prepared), then two starts, every launcher setting and a stretch of a stage on an NVIDIA card.
- **First start.** With an empty driver cache the shaders of the chosen resolution took 6.9 and 6.1 s, with "Preparing the graphics card" on the screen; under 0.2 s at the next start.
- **Sound.** 3,600 frames with the same presses, through the language screen and the title into the menu: what the sound chip puts out is the same as in 1.0.0, byte for byte. The sound device got it without a gap in both versions. Nobody listened to it.
- **Update over 1.0.0.** Memory card, changed keys and quick save stay the same byte for byte, the old build is removed, and nothing is translated again at the start. A quick save made while driving with 1.0.0 loads in both versions with the same
  pictures. The profile and the saved replay load from the card: all 66 compared pictures are the same as with 1.0.0.

Not covered: a real Windows PC, a start on a Mac, AMD and Intel graphics, and the test by hand.

## 2026-12-28 · Version 1.0.1

**The first picture comes sooner.** A player of my Rally Evolved port waited minutes behind a black window on Windows, and this port had the same fault: it built the shaders of 1x, 2x, 3x
and 4x before its first picture. Under Direct3D 12, the default on Windows, a part of that comes back at every start and cannot be prepared by the setup. `patches/programs-later.patch` from
the port of The Fast and the Furious builds only the chosen resolution first, says "Preparing the graphics card" in the window and builds the others in the background. For Intel graphics
it also prepares the shorter programs for 32-bit pictures at 1x. `patches/old-compiler-last.patch` from the Rally Evolved port takes Vulkan before the old shader compiler of Windows, which can need minutes.
Time to the first picture on Linux with an NVIDIA card on a busy test machine, median of five starts in turns with 1.0.0: 48 s before and 14 s now with an empty driver cache, 2.3 s and 2.0 s with a
filled one. A paused stage at 1x and at 3x looks the same in both versions to the last pixel, whether 3x was ready, chosen before it was ready, or left again for 1x. A whole setup with the real disc, unit tests and `ps2padtest` passed.
Measured with the Rally Evolved port, which has the same graphics part, on two slow cores under Wine with an NVIDIA card: shaders before the game runs, Direct3D 12 with DXC, 35 s before and 7 s now at
the first start, 23 s and 5 s at the second. Not tested: a real Windows PC, a Mac.

**The session log reaches RecompLauncher** also through the output of the program, so that every report holds it. A unit test covers it.

## 2026-12-27 · Version 1.0.0

**How to leave the game.** `patches/start-hint.patch` from the Rally Evolved port shows "F1: menu and quit" once per start, for five seconds after about a second of pictures. Seen at 1280x720 and at 640x480: it stands
above the logo text, also on the white picture that follows, and covers nothing. Without a usable graphics card it comes after the note about the card.
`PS2_START_HINT=0` leaves it out. `ps2padtest` covers the rules.

**Slow seconds in the log.** `patches/slow-seconds.patch`, made for the Enthusia port, in the form of Kaido Battle 2: one line for each second below 95 % of the speed, at most 600.

**The setup goes on without prepared vector programs.** From the Wangan Midnight port. The game is built by then, so a failure or a timeout there no longer ends the setup; the game
compiles these programs while it runs. A unit test covers a runner that is missing and one that fails.

**Options without `--disc`** take the disc image that the player chose at the first start, on every system. From the Kaido Battle 2 port. Before, a start with only an option stopped with an error.

**New default keys.** `patches/driving-keys.patch` from the Rally Evolved port. The game's page (pause menu, Options, Controls, Configurations) names throttle and brake on the right stick as well.
Tried from a saved stage start: right stick up drives, down brakes and reverses, neither moves the pause menu; L2 looks back; Triangle changes the view and goes back a page. Start pauses and goes on,
but Start and Triangle together did not pause in three tries, so Esc is Start alone, unlike in Rally Evolved and WRC 3. Select showed no clear effect, so no key is described for it. `ps2padtest`
presses the new keys. Nobody has driven with them by hand yet.

**No usable graphics card.** `patches/no-software-card.patch` from the Enthusia port, where a player's computer crashed at the start: Windows had only Microsoft's Basic Render Driver to offer. The
runner passes over a card that a program only plays. Its own software renderer draws, and a note over the picture and the setup name the cause. Five starts of 200 frames on Linux: without a driver,
with a software driver, the same asked for by name, with `PS2_GPU_SOFTWARE_ADAPTER=1`, and with an NVIDIA card. The note was seen on a screen and was gone after 12 seconds;
that is Wangan Midnight's correction, the first form of the patch never took it away. `tools/check_package.py` now also starts the runner as a player does, without choosing
an API. The setup step for the card does without a window on a Mac, where it could not work before. Not tried on Windows or a Mac with this game.

**Wide race camera.** `patches/wide-game-format.patch` from the Rally Evolved port: the camera also works when 16:9 is chosen in the game. This port does not offer that camera yet, so players
notice nothing. `ps2formattest` passed; the camera itself was only compared in Rally Evolved.

**Folders with unusual names on Linux.** The setup failed when the data folder's path had characters such as `:`, `,` or `[` in it.
`patches/any-folder.patch` quotes the paths in the runtime's build files, and downloaded build tools go to `~/.local/share/game-build-tools` in
that case. Both come from the owner's Initial D port. WRC 3 has the same files: its whole setup and a start of 600 frames passed on Linux in a folder named `WRC: Rally (SD) & [2], it's 1`. For WRC 4 only the unit tests and the package check ran.
A `#` in the path still fails with CMake 3.28, which refuses it itself; 3.31, the version that the setup downloads, accepts it.

**Memory card.** A save wrote the whole 8 MB card file on the game's own thread. Now a second thread writes it, and the end of the program waits
for it. In a test program the longest frame fell from 5.3 to 9.7 ms to 0.2 ms. Tried in WRC 3, which uses the same patch: the card and all 71 compared pictures after a save are the same as with the old code. In WRC 4 itself only the build ran.

**Other versions of the disc.** The setup refused every version but 1.00, because it cut the first vector unit's programs out of memory at a fixed
address. `tools/vu0.py` now finds that block by its form and checks its contents. A version without the known block is set up too; these
programs are then interpreted, which is slower; that path was only tested with made-up data.

Tried with a modified copy of 1.01 (Russian text, repacked; described under 2026-12-23): the whole setup (1,672 s on the busy test machine) found the block at
another address and compiled 213 vector programs. A run of 14,700 frames with the button route of 1.00, drawn in software, went through the
profile and the menus into a quick race on gravel and drove two minutes of it. The 35 pictures looked at show no fault. Not tried with 1.01: the
retail disc, saving, a finished stage, the graphics card and speed.

| Disc | Known from | State |
| --- | --- | --- |
| `SCES-52389` 1.00, Europe | own image, 2,892,953,600 bytes | tested |
| `SCES-52389` 1.01, Europe | public disc database, 2,912,321,536 bytes | accepted from 1.0.0 on; only a modified copy was tried, see above |
| `SCES-52389` 2.00, Europe | public disc database, 1,871,708,160 bytes | accepted from 1.0.0 on, never tried: no copy here |
| `SLPM-65975` 1.02 and 2.00, Japan | public disc database | another serial, refused |
| `SCED-52869`, `SCED-52945`, `SCED-52880`; `TCES-52389` | public lists | demos and a beta, refused |

**No empty console beside the game on Windows.** RecompLauncher starts the EXE without hiding its console, so an empty terminal window stood beside
the game. With `--direct` and a console that nobody else uses, the EXE now lets go of it and passes messages and exit code on. Taken from the
owner's Wangan Midnight and R: Racing Evolution ports. Tested under Wine with a stand-in for Python and the game, started as a launcher starts it: the console of the old
EXE stood there to the end (6 s), that of the new one was gone after 0.1 s; output, errors and exit code arrived with both. Started from a terminal,
the output and the exit code arrive as before. Not tested: a real Windows PC and RecompLauncher itself.

**Controllers without a known layout.** A pad that SDL does not know by its model was ignored. It now gets the usual layout for its shape and joins at
its first button press; a message on the picture says so (`patches/pad-layout.patch`, from the owner's Initial D port). WRC 3 has the same code; its build and the controller tests (`ps2padtest` in three layouts, with SDL's virtual pads) passed. No real pad was tested.

**Controllers that drop out, and the players' list of layouts.** `patches/pad-ports.patch` and `patches/pad-list.patch`, from the Initial D: Special Stage port.
A controller that comes back gets its old port, and the game sees an empty port for 30 frames when controller 1 is gone. Checked in a gravel stage in
software with a virtual controller: the race stops with the game's own message "There are no controllers inserted", then "A controller has been attached.
Press any button". After the controller is back and a button is pressed, the pause menu is there, and the race goes on at the time where it stopped. The list
is SDL_GameControllerDB, unchanged. A whole setup from the disc and a start of 600 frames passed with both patches. The
package check passed too: `ps2padtest` in three layouts and with every 8BitDo entry of the list. Two controllers of one model that only the
list knows, connected at once, both join (correction from the Bomberman Kart port). No real pad was tried.

**The window follows the game's own 16:9 choice** (`patches/game-format.patch`). With 16:9 chosen in the game, the game squeezed its picture for a wide
television and the window went on showing it at 4:3. The patch reads the value that the option sets; it finds it by the code that writes it, so no
address is needed. Tested on the finished setup in a window on a 1600x900 screen without a window manager, graphics card, switched to 16:9 and back in the menu:

| Window | 4:3 | 16:9 | 4:3 again |
| --- | --- | --- | --- |
| Not resized by the player | 960x720, filled | 1280x720, filled | 960x720, filled |
| Resized to 800x600 | filled | same size, picture 800x450 | filled |
| Drawn by SDL (`--presentation sdl`) | 960x720, filled | 1280x720, filled | 960x720, filled |
| Full screen | bars at the sides | 1600x900, filled | bars at the sides |
| `PS2_GAME_FORMAT=0` | 960x720 | nothing changes | 960x720 |

The start of a race at 16:9 in full screen shows round things round, and more at the sides than at 4:3. Not tested: Windows and a Mac.

**Straight to Game.** The profile says `"opens": "game"`. Started from the AppImage with `--direct`, the only window that ever appeared was the game's, after 0.8 s.

## 2026-12-26 · 0.1.2 published, and the trial of its files

[Run 51930798286](https://github.com/PipeKnight/wrc-4/actions/runs/51930798286). Linux with an NVIDIA card; the computer was busy.

- **Windows EXE** from GitHub, under Wine, with the real disc: accepted, the setup begins, another game is refused with its name and version. Wine does not run PowerShell, so the setup ends there at the
  build tools. A whole setup on Windows is still untested.
- **Update over 0.1.1** with the AppImage: 36 minutes; memory card and a changed `keys.ini` are the same bytes afterwards, the old build is gone. A saved championship on the old card goes on at SS2 Sigale. Pictures looked at.
- **Without build tools.** With the programs of SteamOS's package list only, without `ar`, Python 3.14, a package of the same source: the whole setup took 34 minutes, and a second start used the finished
  build. The tools came from a copy of the downloads on that computer; the download itself was tested with WRC 3. With the computer's own tools nothing was downloaded; 26 minutes.

## 2026-12-26 · 0.1.2: Windows accepts the disc, and Linux needs no build tools

Same patches as 0.1.1; only the launcher and the setup changed.

- **Windows refused the right disc** in 0.1.0 and 0.1.1 ([issue 1](https://github.com/PipeKnight/wrc-3/issues/1)). `packaging/Launcher.cs` divided the size of the root directory by 2048 and looked at
  that many sectors. The real disc gives 266 bytes, so it looked at none. The cause was found in my Battle Gear 3 port. The made-up test disc had a directory of one whole sector and hid it; now it has the
  real disc's form, and the Windows package is also tested with another game's disc.
- **Checked with the EXE itself** under Wine, compiled with the C# compiler of Wine-Mono, with the real disc image: 0.1.1 refuses it, the new one accepts it, begins the setup and refuses another game.
  The published EXE is compiled on GitHub with Microsoft's compiler. Linux and macOS use `tools/disc.py`, which reads the directory correctly.
- **Refused discs** are named with their program and version. PCSX2's disc database lists further versions under the same serial, which this port refuses: only version 1.00 is accepted.
- **Linux without build tools.** Without Clang the setup of 0.1.1 ended at once; the package list of SteamOS 3.9.10 has no Clang, CMake or Ninja. The common form comes from my Initial D: Special Stage port
  (`tools/linux_tools.py`, `tools/linux-sdk.explicit`), where the whole setup ran with SteamOS's programs only. Here its unit tests pass, also with Python 3.14.
- **Not checked:** a real Windows PC, a real SteamOS, an AMD card; the whole setup of this game without build tools.

## 2026-12-26 · 0.1.1 published, and the trial of its files

[Run 51905369361](https://github.com/PipeKnight/wrc-4/actions/runs/51905369361). The finished AppImage with the real disc, on Linux with an NVIDIA card; the computer was busy.

- **Update over 0.1.0:** the published 0.1.0 first started from its own folder. The new setup took 17 minutes; memory card and a changed `keys.ini` were the same bytes afterwards.
- **Setup in an empty home folder:** 26 minutes. Nothing of either setup was left running.
- **Starts on the graphics card:** the AppImage in a window from both folders, up to the language menu. The compiled game from power-on into a quick race in Greece, SS3. With a second saved card, *Continue Game* leads to SS2 Sigale; the card used for the update had no championship to continue. Pictures looked at.
- **Little driving:** the race run ends shortly after the car sets off.
- **Speed against 0.1.0** could not be judged: the other work on the computer changed it more than the version did.

## 2026-12-26 · What is new in 0.1.1, and how it was checked

Linux, graphics card (RTX 4000 SFF), test build with the patch list of this version. 0.1.0 was built again from its own list for comparison. The game's PAL version, 50 Hz.

- **Vector unit arithmetic** (`vu1-exact-madd`, from Rally Evolved). The console's adder drops all but one bit of the smaller number before it adds; compiled MADD and MSUB cut the
  exact sum instead. `ps2vusumtest`: 18 million sums, 0 wrong; the old way missed a third. Ten scenes (menu, starts, drives, replays and results), 100 pictures at 1x: the new build and the
  reference interpreter differ clearly (more than 24 of 255) in 10 pixels of one picture and nowhere else. The same scenes at 1x and 2x against 0.1.0: two faults of 0.1.0 are gone. In the cockpit view of a paused replay the car's roof was bright green, and it is black now (a fifth of the picture). A turquoise line ran
  along the rear wing in Greece. The rest are edges and the headlamps' light.
- **The headlamps' light** (`light-receiver-depth`, from Rally Evolved). New here. Two later passes over the same
  triangle of road failed the depth test by one unit, so the light beside the car was a pattern of dots, in 0.1.0 too. The two Monte Carlo starts are even now, at 1x and 2x.
  In a paused replay single pixels change by less than 24 of 255; the other seven scenes stay exactly the same.
- **Order of the vector programs** (`vu-program-order`). They are read by name and no longer in the order of the folder, so every setup gives the same program.
- **Slow uploads** (`host-uploads`, new form). The textures change over to ordinary memory too. Two scenes at 1x and 2x, textures slowed on purpose until the log showed the
  changeover, and always through ordinary memory: 60 of 60 pictures the same, each way. The fault itself has not been seen in this game.
- **Preparing the graphics card** at the end of the setup. First start with an empty shader cache until the second picture: 20 and 31 s without the step, 0.7 s after it; the step took 23 and 31 s. Busy computer, two runs each,
  NVIDIA on Linux only.
- **Sound driver, clock without sound, full screen** (`sound-driver`, `silent-clock`, `fullscreen-guard`). Their tests pass (`ps2startsdltest`, `ps2frameclocktest`, `ps2fullscreentest`).
  The game fills the height of a 1600x900 screen in full screen, without a window manager and with openbox.
- **The setup ends as a whole** (`tools/together.py`). When a launcher ended only the first process, the hidden game went on until its last picture. With a made-up program on Linux,
  twelve ways of ending the setup: two left something before, none now. Windows Python under Wine, setup killed: two programs left before, none now.
- **Packages.** The Linux packages were built and checked with a made-up program (`tools/check_package.py`): all tests pass.
- **Not checked:** a real Windows PC, a Mac, a player's screen and sound. The long drives below were not repeated. The speed below was measured shortly before these patches.

## 2026-12-25 · Speed at 1x to 4x on an idle machine

State for 0.1.1 with `strip-blocks.patch`, start of a stage, 300 pictures a run, no speed limit, efficiency cores of an i5-13500, strong graphics card. The picture goes
straight from the card into a small window. Pictures a second on average, and the slowest 5 % in brackets; 50 are needed:

| Resolution | 2 cores | 4 cores | 8 cores |
| --- | --- | --- | --- |
| 1x | 59 (42) | 88 (76) | 88 (77) |
| 2x | 46 (35) | 59 (52) | 58 (52) |
| 3x | 39 (31) | 44 (41) | 44 (41) |
| 4x | 35 (29) | 37 (34) | 37 (35) |

- **Gain of the strip blocks** (first version, without the four-corner pieces) on eight cores: 1x 83 to 88, 2x 50 to 58. One run each, off and on in the same session.
- **Graphics card:** 5, 9, 12 and 18 ms a picture at 1x to 4x, every command timed by itself. At 4x that alone is close to the 20 ms of a picture.
- **Two cores** are the limit by themselves: all threads together need more than the two have.

## 2026-12-25 · Triangle strips in blocks

`strip-blocks.patch`: the drawing thread takes many short strips together and sets up eight triangles at a time, instead of one triangle after the other.
Nothing in it is about this game. `PS2_STRIP_BLOCKS=0` turns it off.

- **Same results.** 18 million triangles (`ps2drawsetuptest`) equal the scalar arithmetic, compiled with AVX2, SSE4.1 and SSE2. On the graphics card, both timing scenes
  with the blocks off and on, 102 frames each at 1x and at 2x: every shape record and batch is the same, and so are all 20 pairs of pictures.
- **Coverage.** At 1x 85 % of the shapes drawn go through blocks at the start of a stage and 74 % in the crowd: long strips, and since the second version also four corners of one colour (leaves, particles).
- **Corrected on 26 December, before any release.** Above 1x a strip that reads a picture the game has just drawn could get the wrong kind of texture. It asked for the
  kind before the open batch was sent. Found by the Enthusia project; its test `ps2striporder` fails with the old order (3 of 12 cases, up to 167,029 samples) and passes now.
  Twelve scenes of this game at 2x (menus, starts, stages, replays or results), about 300 pictures each, with the blocks off and on: all batches and captures the same. None of
  them showed the fault with the old order either.
- **Not checked:** 3x and 4x with the game itself, Windows and macOS.

## 2026-12-25 · Release 0.1.0 checked from its published files

Version 0.1.0 is built from commit `b2c1ad9`. All six packages match `SHA256SUMS` and hold the same 249 runtime sources and 11 support files.

**The Linux AppImage with the real disc image,** on a server that was busy with other work:

- A wrong file is refused, and the message names it. Setup needed 41 minutes and 263 MB: 6 minutes to build the runner, 18 to unpack and translate the
  game's program, 17 to prepare the start of a stage. An earlier run of the same setup needed 27 minutes.
- The game starts with the defaults and with each of the seven choices of the RecompLauncher profile. The card and `keys.ini` are where the profile says.
- The finished runner went from power-on through a new profile and the menu into a quick race and drove there: 150 captures with the
  software renderer, all identical with the test build, 0 misses.

**Not run:** the Windows and macOS packages. Their contents, icons and version were inspected. The comparisons on a graphics card were made with the
test build.

## 2026-12-25 · Release 0.1.0: setup from the disc, 21 new patches

**Setup.** With the finished AppImage and the real disc image, on a busy server and eight efficiency cores: about 27 minutes, 280 MB. A wrong file is
refused, a second start reuses the build, and the game starts with every choice of the RecompLauncher profile. The packaged runner then went from
power-on through profile, card and menu into a stage and drove there: 150 captures, all identical with a build that started with an empty cache, 0 misses.

**Full stage.** With the 128 patches, software renderer: championship, Monte Carlo SS1 from the start line to the finish with pad input only, 14th and last in 08:21.02, 0 misses, at most
3.1 m off the path. Its five splits add up. On through result, standings and repair menu, where the game saves; a new start from power-on offered "Continue Game" and came back
before SS2 Sigale.

**Patches.** The list now has 128 entries. New since 24 December:

- 14 `upstream-*.patch` files bring later MIT commits of ps2-native-recomp to the pinned revision; each names its commits and authors.
- `vu1-add-immediate-guard`: with the new rounding toward zero, colours just below 0 turned to 255. Compiled code now keeps the one extra bit that the
  console's adder keeps. 2,000,005 cases equal the exact model with SSE2, SSE4.1 and AVX2.
- `setup-pixels`, `road-joins-index`, `draw-shortcuts`: less work for each shape on the graphics thread. Pictures from the graphics card at 1×, both timing scenes: 12 pairs without and with the first two, and 12 pairs of 48 and 50 patches, all identical. Not compared at 2×.
- `road-filter-off`: `PS2_ROAD_AF=0` works again.
- `host-uploads` (from Racing Battle): goes over to ordinary memory when uploads to an NVIDIA card become extremely slow on Linux. Both timing scenes at 1× with uploads as usual, changed over after a simulated slow upload, and always through ordinary memory: 5 captures each, all identical, and the log names the changeover.
- `build-simd` concerns only the development scripts.

VU0 programs, compiled against interpreted: 2,951,562 calls, 0 differences. VU1 the same way: both timing scenes, 15 captures, identical. Against the build
before, at most 0.3 % of the pixels differ by more than 16 of 255; the crops with the largest differences look the same.

**Software renderer and graphics card.** With the road filters off, the card comes much closer to the software renderer: pixels more than 16 of 255 off fall from
1.9 to 0.06 % at the start line and from 0.8 to 0.08 % in one of two forest pictures. In the other one 1.9 % stay (2.6 % with the filters), nearly all along the edge of
the car's shadow, where the shadow filter was still on. In the service area nothing changes much (0.5 %). So our road filters cause most of the difference
on the ground.

**Not taken.** `field-lines`: the game shows complete pictures of 510 lines, nothing is shifted by half a line. `achievements-bracket-path`: there are no
achievements here yet. `vu-xgkick-delay` and its upstream version: `vu-kick-store` covers them. `riding-input`: `focus-input` is in instead.

**Fixed in the development build.** `tools/build.sh` starts the game between its two passes. The addresses learned in that start belong to the unpacked game;
the second pass used them on the packed file and translated packed data, and a run with an empty cache jumped to 0 at frame 50. The list is now deleted
first; the same run then goes through. Players' setups never had it.

**Speed** was not measured again on an idle machine. The figures below are from before these patches.

## 2026-12-24 · Championship: save, full restart, second stage; the times add up

- **Save.** The game writes the championship to the card after the repair menu that follows a stage. Before that, "Continue Game" stays
  grey after a restart.
- **Restart.** Cold boot, Championship, Continue Game: back before Monte Carlo SS2 Sigale.
- **SS2 Sigale**, 10.4 km, start line to finish with pad input only: **09:11.72**, 14th and last ([368 captures](../tests/monte-carlo-ss2.sha256),
  0 misses, at most 3.2 m off the path). Splits 1:32.16, 1:41.10, 2:02.58, 1:54.48 and 2:01.40 add up; leader 5:15.05 + 3:56.67 too.
- **Rally standings: 17:32.74 = 8:21.02 + 9:11.72.** All ten rivals whose times of both stages were on screen add up to the hundredth.

Build before the shared fixes, software renderer. A third stage and the end of a rally were not played.

## 2026-12-24 · Speed with compiled VU0 programs

Otherwise idle machine, E-cores only, RTX 4000 SFF, without SDL's own picture, 494 frames per run (`tools/perf.py`). Full speed is
50 fps. Threads in ms of processor time per frame, eight cores.

| Scene, scale | Average fps, 8 / 2 cores | 1 % low, 8 / 2 cores | Graphics | Emulation | VU1 |
| --- | --- | --- | --- | --- | --- |
| Start, 1× | 34.8 / 31.6 | 29.3 / 22.6 | 23.1 | 15.0 | 14.4 |
| Start, 2× | 27.5 / 23.3 | 24.1 / 18.2 | 29.6 | 14.7 | 18.0 |
| Crowd, 1× | 48.5 / 40.5 | 37.3 / 26.7 | 14.9 | 13.0 | 10.3 |
| Crowd, 2× | 33.4 / 30.1 | 10.7 / 21.8 | 22.5 | 12.6 | 13.0 |

Not at full speed on these cores. Emulation and VU1 fit into the 20 ms of a frame, the graphics thread does not except in the crowd scene at 1×.
The 1 % low of 10.7 in the crowd scene at 2× comes with one
frame of 209 ms, cause not known. The older table below was measured with SDL's picture and does not compare directly.

## 2026-12-24 · Software renderer and graphics card side by side

Same frames of start line, forest stretch and service area at 1×: nothing missing or misplaced on either side. More than 16 of 255
off: 1.9 %, 0.9–2.9 % and at most 0.12 % of the pixels, mostly on distant ground and along the car's shadow. Our road and shadow filters
work there; that they are the cause is not confirmed yet.

## 2026-12-24 · VU0 programs compiled, taken from the player's disc

The runner compiles VU1 programs while playing but interpreted every VU0 program. The game keeps three of them in one 4 KiB block;
its code calls no other start address (VCALLMS). The block cannot be read from the disc because the boot program is packed.
`tools/build.sh` therefore builds once, starts the disc for 60 frames without a window, cuts the block out of main memory
([vu0.py](../tools/vu0.py), checked by SHA-256) and builds again with the programs in. Another edition of the game keeps the
interpreter and says so.

- `PS2_VU0_VERIFY=1`, both timing scenes: 2,951,562 calls, all compiled, 0 differences from the interpreter.
- Same pictures and cycle counts as interpreted in all 15 captures of both timing scenes; same pictures in power-on through the loaded replay (132 captures).
- Build from scratch in an empty folder: the same three programs, the same pictures.
- At the stage start the emulation thread needs 19 instead of 25 ms per frame (single runs, machine shared).

## 2026-12-24 · Deferred kicks stay on

`vu-kick-store.patch` delays a kick only when the next instruction pair stores to memory. With that rule alone
(`PS2_VU_DEFER_XGKICK=0`) streaks of torn geometry cross both timing scenes; with the game's setting `1` they are gone. The two
settings differ in all 9 captures; in the worst one 42 % of the pixels are off by more than 16 of 255. Compiled and interpreted
vector code agree bit for bit under the store rule, so the compiler is not the cause. Both patches stay, the setting stays `1`.

## 2026-12-24 · Speed on slow cores: over budget

Measured on an otherwise idle machine, E-cores only, RTX 4000 SFF, picture drawn to SDL's dummy screen, build before the shared fixes
(`tools/perf.py`, 494 frames per run). The budget is 20 ms at 50 Hz, so the game does not reach full speed there.

| Scene, scale | Cores | Median frame | 1 % low | Graphics thread |
| --- | --- | --- | --- | --- |
| Start, 1× | 8 / 2 | 31.5 / 35.6 ms | 27 / 21 fps | 26.2 / 24.8 ms |
| Start, 2× | 8 / 2 | 42.6 / 47.4 ms | 20 / 17 fps | 36.6 / 34.4 ms |
| Crowd, 1× | 8 / 2 | 25.6 / 28.7 ms | 31 / 23 fps | 19.5 / 18.4 ms |
| Crowd, 2× | 8 / 2 | 33.1 / 36.6 ms | 24 / 20 fps | 25.6 / 26.0 ms |

These figures (24 December, 11:08) include a cost no player has: without a screen SDL draws every picture again on the processor,
on the graphics thread. `tools/perf.py` now switches that off (`PS2_NO_SDL_PICTURE=1`), which works only in builds with
`no-sdl-picture.patch`. Later figures compare with this table only when taken with `--sdl-picture`.

Emulation takes 16–18 ms, VU1 8–17 ms.

Profile of the start scene, build with the shared fixes, other work on the machine, shares counted by samples. An earlier version of
this section said that VU1 spends most of its time copying memory; that was a reading error, the C library has 8–9 % there.

| Thread | Largest shares at 1× |
| --- | --- |
| Graphics | `draw` 27 %, kernel 12 %, `write_packed_run` 10 %, `plan_decodes` 9 %, `emit_all` 8 %, C library 7 % |
| Emulation | VU0 interpreter at least 19 %, C library 10 %, `module_entry` 7 % |
| VU1 | kernel 16 %, C library 9 %, largest single program 7 % |

Without SDL's picture the graphics thread needs 32.8 instead of 36.0 ms at 1× and 37.6 instead of 44.8 ms at 2× (one run each,
machine shared). At 2× `draw` has 30 %.

## 2026-12-24 · First championship stage with rivals

Championship, WRC Professional, Subaru Impreza, P. Solberg: Monte Carlo SS1 Prunières (11.5 km, tarmac with snow) from start line to
finish with pad input only, **08:21.02**, 14th and last ([349 captures](../tests/monte-carlo-ss1.sha256), 0 misses, at most
3.1 m off the path).

- Splits 1:39.90, 1:35.68, 1:45.56, 1:36.74 and 1:43.14 add up to 8:21.02; leader 4:46.14 + gap 3:34.88 gives the same.

## 2026-12-24 · Shared fixes of the sibling projects taken over

30 more patches at the end of [order.txt](../patches/order.txt): sound (reverb state, jitter, resume, quick menu), window and
first picture, pad (shoulders under trigger layout, load, focus), vector unit, state files, SSE4.1, held textures. Square and
Triangle had no key on the keyboard; they are now B and Z. `iop-start-args` copies the start arguments of an IOP thread to its stack, after
ps2-native-recomp 9b54f04f by ripsnort (MIT). `decode-index` is new: a table instead of a linear search for shared texture
decodes, 121,134 random look-ups equal the old search.

- **Pictures.** Stage start (10 captures) and cold boot with replay load (132 captures) repeat with a largest difference of 8 of
  255 at the start. In WRC 3, which has the same patches, `texel-rounding` alone explains such changes; not separated here.
- **Self-tests** (`tools/selftest.sh`): saved reverb step sample-exact, 108 IOP thread checks, pad 79 (classic), 90 (racing
  triggers) and 22 (wheel), 0 failed.
- Not taken: `pad-pedal-range` (taken after 1.0.3, see above) and multitap (not examined for this game). Achievements: the patch lies in the folder but was
  never applied, so there are none.

## 2026-12-24 · The refused 0xD1700-byte allocation is harmless

- **Who asks.** `IOP_SNDM.IRX`, in its sample loader (`0x3434` in the module). It first asks for one buffer of the sample's
  size. If that is refused it takes 0x8000 bytes and sends the sample to the sound chip in pieces; both ways return
  success. Rally Evolved shows the same fallback for other sizes.
- **Checked from power-on to frame 3550** with `PS2_IOP_PROBE`: 25 samples loaded, 25 finished, two refused (0xD1700 and
  0xD1670 bytes, one before each film after the logos). Both continued in 27 pieces, as many as their size needs, at
  consecutive addresses. The state at 3550 holds all 27 pieces of the second at the right place in sound memory (first
  64 bytes of each compared). The area of the first had been reused by then.
- Not known: whether a console has the memory free and takes the short way. The sound data would be the same.

## 2026-12-24 · Finishes an 11.4 km gravel stage

Quick Race, Greece SS3 Drosohori 2, start line to finish with pad input only (`tools/pilot.py`): **10:48.00**, target 06:46.49.
Two parts joined by a saved state (frames 12301–17300 and 17301–48000), software renderer, 0 misses; from 17301 on drawn
only around captures ([307 captures](../tests/drosohori-finish.sha256)). Not repeated yet. The clock had run about
79 s before the car moved, which is why the first sector is slow.

- **Splits agree with the result table.** Sectors 03:15.76, 01:53.16, 01:59.50, 01:53.40, 01:46.18 add up to the
  times shown on the road, 03:15.76, 05:08.92, 07:08.42, 09:01.82 and 10:48.00. The gap +04:01.51 is right too.
- **Steering.** The car stayed within 5.6 m of the stage path.
- **Pace notes.** Icons set beside the corners of the path (`tools/notes.py`), one picture every 100 frames: none contradicts
  the side or the severity of its corner. Bends that pass between two pictures are not covered.
- **Saved and loaded again.** Leaving the replay writes the profile to the card. 10:48.00 cannot show up under Stage High
  Scores, whose eighth place on SS3 is 06:46.50. The replay was therefore saved ("GRC SS3"); a new process from power-on
  lists it with profile aaaaa, SS3 Drosohori 2 and the Lancer, and plays it ([hashes](../tests/replay-reload.sha256)).
  Compared with the log of the original drive at a fixed shift of 2,970 frames, the car runs 0.6–0.9 m (median per 1,000
  frames) and at most 1.4 m apart over 10,500 frames, about 4 km, without growing. The reason for the offset is
  not known. The rest of the replay was not played.
- **Deferred kick and car models.** `PS2_VU_DEFER_XGKICK` 0 and 1 from the same states and input, software renderer,
  interpreted vector code; service area (frames 4300, 4500, 4700) and start line (12350) looked at. With 0 stretched
  polygons cover the scene; with 1 they are gone and no body panel is missing. The switch stays on. The shading of the
  bodywork differs a little between the two; reflections of the stray polygons would explain it, not proven.
- **Sound.** 614 s recorded: one gap of 16 ms, almost no clipping, both channels equal (correlation 1.00). Not listened to.

## 2026-12-24 · Profile survives a restart; stage path found

- **Reload.** A new process from power-on with the card written on 23 December opens the main menu with "Current Profile
  aaaaa" and does not ask for a new profile; Quick Race then starts ([26 captures](../tests/profile-reload.sha256),
  software renderer).
- **Stage path.** Same layout as WRC 3. Drosohori 2: 2,280 points, 11,362 m, descriptor `0x14755DC`; the body matrix lies at
  `0x1877410`. The shared `tools/pilot.py` follows it.
- The stage clock is correct here: 0.20 s per 10 frames.

## 2026-12-23 · v1.00 drives a gravel stage

**Reference disc.** `SCES-52389` v1.00 PAL, 24 files, ISO SHA-256
`ff51353150a0b8f8ef52104817a850d5d5a6d491264156b0e11141d8d533dc06`, boot ELF
`a160d05d8142d7a4b7955a664f6ce40f0671a2f915f22f8335da77cfdf8b1dbe` (1,288,880 bytes). The RAR passes
`unrar t`. The text is English and nothing looks modified, but there is no independent retail hash to compare with.
The Russian image below is v1.01 with a different, repacked boot program. Do not mix their caches or results.

**Code.** The boot program is packed (`0x00400000`, entry `0x00400008`), so the static pass covers the loader and
the game is translated while it runs. Coverage, rejected seeds and unsupported instructions of the unpacked
game are not measured. No dispatch misses in the runs below.

**Observed.** Headless, Vulkan renderer on the RTX 4000 at 1×, scripted pad, disposable card. Logos, language, title, intro film,
profile name, card format and profile save, main menu, Quick Race, Greece SS3 Drosohori 2 (gravel). Loading screen,
service area, start, running timer, pace-note icons, acceleration to third gear, then the unsteered car stops at the
roadside. 13,500 frames, 79,626,263,378 cycles. The same frames repeat after a clean rebuild:
[boot](../tests/boot.sha256) (30) and [Quick Race](../tests/quick-race-drosohori.sha256) (76, from a saved state at 5900).

**Fixed.**
- Quick Race stopped at `0x002D5BC0` with "unsupported delay slot": two `blez` in a row to one `jr ra`.
  [Patch](../patches/ee-dynamic-delay-slot.patch), [synthetic test](../tests/delay_chain.py). The `jr` case follows
  the recorded `beq` rule and is not confirmed by a console recording.
- A rebuild seeded with addresses of unpacked code jumped to 0 at frame 50 of a cold boot. `tools/build.sh`
  now clears `entries.txt`. Static translation of packed bytes can still collide with a real entry by chance.

**Open.** Not tested: a stage with
rivals in the classification, Junior WRC against the top class, championship resume, listening to the sound, software
against Vulkan pictures, speed, controllers.

**Next.** Two championship stages in a row with a save and restart in between; a tarmac stage.

## 2026-12-23 · First boot, Russian fan translation

**Disc.** `SCES-52389` v1.01 PAL, 24 files. ISO SHA-256
`fec6a81bd5b2fe3a452dad766a9329fdef6107d210a82e7262dac4716981e2bf`, boot ELF
`447ca41af0a62206979383f4aadfd2c3ee4d042ad72d683aad51b390c87a36cd` (2,262,744 bytes).
Identified by contents as a modified image: Russian text replaces English under the British flag.
It is not the reference. The second image, now the reference above, needed unrar:
7-Zip 23.01 crashes and bsdtar 3.7.2 stops after 229 MB.


**Code.** The ELF is one packed segment at `0x01300000`, entry `0x01300008`. The static pass sees
only the loader. The game itself is translated while it runs (`PS2_EE_LIVE`), as in Rally Evolved.

**Observed.** Headless, Vulkan renderer on the RTX 4000 at 1×, no input, 3,000 frames, 17,694,736,992 cycles, no dispatch
misses, 583,005 primitives. 30 captures: publisher texts, Evolution Studios logo, language selection
from about frame 1100, then from frame 2600 a sequence of a car on a gravel road with the WRC 4 logo.
Hashes: [boot-rus.sha256](../tests/boot-rus.sha256). One run only; repeatability is not checked.

**Not observed.** Main menu, stage, any input, saves, sound, software renderer.
