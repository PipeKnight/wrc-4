"""Play RecompLauncher's part with a package of this system: run the profile's setup step and start the game with every setting.

Needs the player's disc image. Uses SDL's dummy screen and the software renderer; says nothing about picture, sound or controllers."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))  # the portable Python does not add it
from package import PROFILE


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("program", type=Path, help="AppRun, the AppImage, the EXE or the app's program")
    p.add_argument("disc", type=Path)
    p.add_argument("data", type=Path, help="data folder of the test")
    p.add_argument("--schema", type=Path, help="recomplauncher.json schema; needs the jsonschema module")
    p.add_argument("--frames", type=int, default=150)
    args = p.parse_args()
    profile = json.loads(PROFILE.read_text(encoding="utf-8"))
    if args.schema:
        import jsonschema
        jsonschema.validate(profile, json.loads(args.schema.read_text(encoding="utf-8")))
        print("schema: valid")
    data = args.data.resolve()
    data.mkdir(parents=True, exist_ok=True)

    def fill(values, disc=args.disc.resolve()):
        return [v.replace("{input:game}", str(disc)).replace("{data}", str(data)) for v in values]

    def call(arguments):
        env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
        return subprocess.run([args.program.resolve(), *arguments], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")

    wrong = data / "wrong.iso"
    wrong.write_bytes(bytes(100000))
    refused = call(fill(profile["prepare"]["args"], wrong))
    wrong.unlink()
    assert refused.returncode and re.search(r"^wrong-input game \S", refused.stdout, re.M), refused.stdout[-2000:]
    print("setup step: refuses a wrong file and names the input")
    done = call(fill(profile["prepare"]["args"]))
    steps = [float(x) for x in re.findall(r"^progress ([01]\.\d+) \S", done.stdout, re.M)]
    assert not done.returncode, done.stdout[-3000:]
    assert steps == sorted(steps), steps
    print(f"setup step: finished, {len(steps)} progress lines")
    cards = set()
    for setting in [{"id": "none", "choices": [{"label": "defaults", "args": []}]}, *profile["settings"]]:
        for choice in setting["choices"]:
            before = set((data / "logs").glob("*.log")) if (data / "logs").exists() else set()
            result = call([*fill(profile["start"]["args"]), *choice["args"], "--api", "software", "--frames", str(args.frames)])
            log, = set((data / "logs").glob("*.log")) - before
            text = log.read_text(errors="replace")
            assert not result.returncode and f"stopped after {args.frames} frames" in text, (choice, result.stdout[-1500:], text[-1500:])
            cards.update(re.findall(r"card in slot 1: (.+\.ps2)", text))
            print(f"start: {setting['id']} = {choice['label']}: ok", flush=True)
    saves = [Path(s) for s in fill(profile["saves"])]
    assert cards == {str(saves[0])}, cards
    assert (data / "keys.ini") in saves and (data / "keys.ini").is_file()
    print("saves: the card and keys.ini are where the profile says")


if __name__ == "__main__":
    main()
