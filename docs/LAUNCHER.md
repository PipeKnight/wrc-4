# RecompLauncher features

[recomplauncher.json](../recomplauncher.json) claims five of the launcher's six features. **None has been tried with a real disc yet**, and the
launcher itself has not been used. `tools/check_profile.py` runs the profile's own commands with a disc image; its result will be recorded here.

| Feature | Where in the profile | Checked so far |
| --- | --- | --- |
| Easy Setup | `inputs`, `start` | The profile lies in every package; `tools/check_artifacts.py` compares each with the source. |
| Settings in the launcher | `settings` | Both entry points know every option the profile uses (`tests/test_tools.py`). |
| Save backups | `saves` | Open. |
| Setup step | `prepare` | A wrong file is refused. The setup itself is open. |
| Checks the player's copy | `inputs.check` | The serial and the boot program are named as they are on the disc. |
| Mods | - | Not claimed. The game has no mod support. |
