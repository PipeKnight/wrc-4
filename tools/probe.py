"""Run the headless software renderer with scripted input and hash every capture.

usage: probe.py PORT ISO OUT --frames N [--every N] [--press F:BUTTON:LEN ...] [--card CARD]
PORT is the directory made by build.sh (contains runner, disc and game folder).
"""
import argparse
import hashlib
import os
import re
import shutil
import subprocess
from pathlib import Path


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("backend", type=Path)
    p.add_argument("name")
    p.add_argument("iso", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--frames", type=int, default=1500)
    p.add_argument("--every", type=int, default=100)
    p.add_argument("--press", action="append", default=[])
    p.add_argument("--card", type=Path, help="start from a copy of this card")
    p.add_argument("--save-state", type=int, metavar="FRAME", help="write OUT/checkpoint.state")
    p.add_argument("--load-state", type=Path)
    p.add_argument("--timeout", type=int, default=7200)
    p.add_argument("--reference", type=Path)
    a = p.parse_args()
    a.backend = a.backend.resolve()
    game = a.backend / "games" / a.name
    program = next(x for x in (game / "disc").iterdir() if re.fullmatch(r"S[A-Z]{3}_\d{3}\.\d\d", x.name))
    out = a.out.resolve()
    out.mkdir(parents=True)
    card = out / "card.ps2"
    if a.card:
        shutil.copyfile(a.card, card)
    # Loaded code compiles into this per-game cache. Drained at exit so a second run is warm.
    cache = game / "live"
    cache.mkdir(exist_ok=True)
    env = {k: v for k, v in os.environ.items() if not k.startswith("PS2_")}
    env.update(PS2_EE_LIVE=str(cache), PS2_EE_LIVE_REPEATED_INTERPRET="1", PS2_EE_LIVE_JOBS="2",
               PS2_VU_CXX="clang++", PS2_VU_INTERPRET="1", PS2_LANGUAGE="1",
               PS2_VU_DEFER_XGKICK="1")
    env.update({k[4:]: v for k, v in os.environ.items() if k.startswith("WRC_PS2_")})
    cmd = [a.backend / f"build/native-{a.name}/ps2run", program, "--disc", a.iso.resolve(), "--pal",
           "--frames", str(a.frames), "--frame-every", str(a.every), "--frames-dir", out,
           "--misses", out / "misses.txt", "--memcard", card]
    for press in a.press:
        cmd += ["--press", press]
    if a.save_state:
        cmd += ["--save-state", f"{a.save_state}:{out}/checkpoint.state"]
    if a.load_state:
        cmd += ["--load-state", a.load_state.resolve()]
    with (out / "run.log").open("wb") as log:
        code = subprocess.run(cmd, cwd=game, env=env, stdout=log, stderr=subprocess.STDOUT,
                              timeout=a.timeout).returncode
    text = (out / "run.log").read_text("utf-8", "replace")
    stop = re.search(r"\[ee\] stopped after (\d+) frames, (\d+) cycles: ([^\r\n]+)", text)
    print("exit", code, "|", stop[0] if stop else "NO STOP LINE")
    sums, looks = [], set()
    for f in sorted(out.glob("frame_*.ppm")):
        data = f.read_bytes()
        pixels = data[data.index(b"\n255\n") + 5:]
        flat = pixels == pixels[:3] * (len(pixels) // 3)
        digest = hashlib.sha256(data).hexdigest()
        looks.add(digest if not flat else "flat")
        sums.append(f"{digest}  {f.name}\n")
    (out / "SHA256SUMS").write_text("".join(sums))
    misses = (out / "misses.txt").read_text().split() if (out / "misses.txt").exists() else []
    print(f"{len(sums)} captures, {len(looks - {'flat'})} distinct non-flat, {len(misses)} misses")
    if a.reference:
        same = a.reference.read_text() == "".join(sums)
        print("reference", "MATCH" if same else "DIFFERENT")
        code = code or not same
    raise SystemExit(code or not stop or stop[3] != "frame limit reached")


if __name__ == "__main__":
    main()
