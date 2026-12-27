# RecompLauncher features

[recomplauncher.json](../recomplauncher.json) lists what the port does for the launcher. The launcher's hub scored 4 features on 26 December 2026 and
showed 3 of 4 for release 0.1.2; "Straight to Game" was missing, and the profile names it from 1.0.0 on. "Tested" means what
`tools/check_profile.py` did with a package on Linux: it runs the profile's own commands with a real disc image, without
the launcher and without a real screen. The launcher itself has not been tried.

| Feature | Where in the profile | Evidence |
| --- | --- | --- |
| Easy Setup | `inputs`, `start` | The profile lies at the top of the Windows and macOS ZIPs, the AppImage and the tarball; `tools/check_artifacts.py` compares each with the source. The game starts with the profile's command. |
| Settings in the launcher | `settings` | The game started with every choice: display mode, internal resolution, controller layout. That a choice looks right on a screen is untested. |
| Save backups | `saves` | The game puts its memory card and `keys.ini` exactly where the profile says. A restored backup is untested; the card itself keeps profile and rally after a restart. |
| Straight to Game | `start.opens` | With `--direct` the only window that appears is the game's (AppImage on a virtual screen). The Windows EXE closes its console after 0.1 s (Wine, with a stand-in for the game). |
| Setup step | `prepare` | It builds the game from the disc without a window, prints rising progress and ends with code 0. A second start uses the finished build. |
| Checks the player's copy | `inputs.check` | The profile names the serial and the boot program. The setup refuses a wrong file with a `wrong-input game` line, and names an untested version of the game in its log (0.1.2 still refuses one). |
| Mods | - | Not claimed. The game has no mod support. |
