"""Test the tools inside an unpacked player package without any game data.

A tiny made-up PlayStation 2 program is translated, compiled with the complete runner and run: headless at 50 Hz, then twice in a
window on SDL's dummy screen, where the second start must reuse the vector programs the first one compiled."""
import argparse
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile


def fixture():
    """Store 0x5AA5 at 0x101000, send a small vector program to VIF1 and wait. From the Tourist Trophy port's check_runtime.py."""
    words = [0x3C080010, 0x34095AA5, 0xAD091000, 0x3C0B1000]
    for offset in range(0x100, 0x150, 16):
        words.extend((0x790A0000 | offset, 0x7D6A5000))
    words.extend((0x1000FFFF, 0))
    nop = (0x8000033C, 0x000002FF)
    vif = (0, 0, 0, 0x4A070000, 0x42010003, nop[1], *nop, nop[0], 0x400002FF,
           *nop, 0x1002002A, nop[1], 0x48000800, nop[1], *nop, 0x14000000, 0)
    code = struct.pack("<16I", *words).ljust(0x100, b"\0") + struct.pack("<20I", *vif)
    entry = 0x100000
    header = struct.pack("<16sHHIIIIIHHHHHH", b"\x7fELF\x01\x01\x01", 2, 8, 1, entry, 52, 0, 0, 52, 32, 1, 0, 0, 0)
    return (header + struct.pack("<8I", 1, 0x100, entry, entry, len(code), len(code), 5, 0x100)).ljust(0x100, b"\0") + code


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("support", type=Path, help="the support folder of an unpacked package")
    p.add_argument("--jobs", type=int, default=3)
    args = p.parse_args()
    support = args.support.resolve()
    if not (support / "runtime.zip").is_file():
        raise SystemExit("The package has no runtime.zip")
    subprocess.run([sys.executable, "-B", Path(__file__).with_name("check_artifacts.py"), support / "runtime.zip"], check=True)
    sys.path.insert(0, str(support / "tools"))
    import backend
    import desktop
    assert backend.ROOT == support
    name = "no disc [test] \u0141 \u0418 "
    if os.name == "nt":  # the longest path of a build that packaging/GameFolder.cs lets a player choose: 110 characters, then 33 for the folders of the build
        name += "x" * (110 + 33 - len(str(support.parent)) - 1 - len(name) - 8)
    with tempfile.TemporaryDirectory(prefix=name, dir=support.parent) as temp:
        print(f"Building in a folder with a path of {len(temp)} characters", flush=True)
        work = Path(temp)
        (work / "game").mkdir()
        program = work / "game/TEST.ELF"
        program.write_bytes(fixture())
        (work / "game/disc.json").write_text('{"program": "TEST.ELF"}')
        subprocess.run([sys.executable, "-I", "-X", "utf8", "-B", support / "tools/build.py", "--work", work, "--downloads", support.parent / "downloads",
                        "--jobs", str(args.jobs), "--cpu", "auto"], check=True)
        compiler = shutil.which(os.environ.get("CXX", "clang++"))
        env = desktop.environment(work, compiler, "software")
        env.update(PS2_PEEK="101000,4", SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", PS2_SDL_RENDERER="1", PS2_VU_LIVE_DELAY_MS="300")
        (work / "vu").mkdir()
        logs = {}
        for name, frames, options in (("headless", 50, []), ("window", 2, ["--window"]), ("window again", 2, ["--window"])):
            if name == "window":
                shutil.rmtree(work / "vu")
            log = work / f"{name}.log"
            with log.open("wb") as stream:
                code = subprocess.run([work / desktop.RUNNER, program, "--pal", "--frames", str(frames), "--no-record", "--game-dir", work,
                                       "--quick-dir", work, *options], env=env, cwd=work, stdout=stream, stderr=subprocess.STDOUT,
                                      timeout=300).returncode
            logs[name] = log.read_text(errors="replace")
            if code or "[peek] 00101000: 00005AA5" not in logs[name] or f"stopped after {frames} frames" not in logs[name]:
                raise SystemExit(f"{name}: exit {code}\n{logs[name][-4000:]}")
        built = sum(int(n) for n in re.findall(r"\] (\d+) new vector programs compiled in ", logs["window"]))
        loaded = re.search(r"\] loaded (\d+) compiled vector programs from ", logs["window again"])
        if not built or not loaded or int(loaded[1]) != built or "new vector programs compiled" in logs["window again"]:
            raise SystemExit(f"Vector programs were not reused:\n{logs['window again'][-4000:]}")
        print(f"Package: runner built and run at 50 Hz and in a window; {built} vector programs compiled once and reused")
        # The start of a player, who chooses nothing. The machines that build the packages have no graphics card, those with Windows only Microsoft's
        # Basic Render Driver: there the software renderer has to draw. The second round takes that driver all the same, to see what it does; its result is only shown.
        card = desktop.environment(work, compiler, "auto")
        card.update(PS2_PEEK="101000,4", SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", PS2_NO_SDL_PICTURE="1")
        if sys.platform == "darwin":
            card["PS2_SDL_RENDERER"] = "1"  # SDL has no Metal window without a screen
        for name, extra in (("own choice", {}), *((("software adapter", {"PS2_GPU_SOFTWARE_ADAPTER": "1"}),) if os.name == "nt" else ())):
            log = work / f"{name}.log"
            try:
                with log.open("wb") as stream:
                    code = subprocess.run([work / desktop.RUNNER, program, "--pal", "--frames", "2", "--no-record", "--game-dir", work, "--quick-dir", work, "--window"],
                                          env=dict(card, **extra), cwd=work, stdout=stream, stderr=subprocess.STDOUT, timeout=600).returncode
            except subprocess.TimeoutExpired:
                code = "none, stopped after 600 s"
            text = log.read_text(errors="replace")
            seen = [line for line in text.splitlines() if line.startswith(("[gpu]", "[gs]", "[crash]"))]
            print(f"Package: {name}: exit {code}", *(seen if extra else [line for line in seen if "adapter" in line or " on " in line or "software renderer" in line]), sep="\n  ")
            if not extra and (code or "[peek] 00101000: 00005AA5" not in text):
                raise SystemExit(f"{name}: exit {code}\n{text[-4000:]}")
        tests = ("ps2tilelisttest", "ps2uploadtest", "ps2startsdltest", "ps2frameclocktest", "ps2vusumtest", "ps2formattest", "ps2vuroundtest", "ps2vucleanuptest", "ps2vifquicktest",
                 "ps2vifunpacktest", "ps2iopheldtest", "ps2reciprocaltest", "ps2exitcompilerstest", "ps2resumetest", "ps2autoscaletest")
        subprocess.run(["cmake", "--build", work / "build", "-j", str(args.jobs), "--target", "ps2padtest", "ps2frameplacetest", *tests], check=True)
        for test in tests:
            subprocess.run([work / ("build/" + test + desktop.EXE)], cwd=work, check=True, timeout=900)  # ps2vucleanuptest tries every number
        # Can a frame's data be written where the graphics chip fetches it? The software adapters of the build machines count.
        api = {"win32": "dx12", "darwin": "metal"}.get(sys.platform, "vulkan")
        tried = subprocess.run([work / ("build/ps2frameplacetest" + desktop.EXE), api], cwd=work, timeout=600, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                               errors="replace", env={k: v for k, v in os.environ.items() if k != "DISPLAY"})
        print(f"Package: a frame's data written in place, {api}: exit {tried.returncode}", *(tried.stdout + tried.stderr).splitlines()[-12:], sep="\n  ")
        if tried.returncode not in (0, 77):  # 77: no such device here
            raise SystemExit("The graphics API did not take a frame's data from mapped memory")
        for layout, pedals in (("classic", ""), ("racing-triggers", ""), ("wheel", ""), ("racing-triggers", desktop.PEDALS), ("wheel", desktop.PEDALS)):
            subprocess.run([work / ("build/ps2padtest" + desktop.EXE)], cwd=work, check=True, timeout=120, stdout=subprocess.DEVNULL,
                           env=dict(env, PS2_PAD_PROFILE=layout, **({"PS2_PAD_PEDAL_RANGE": pedals} if pedals else {})))
        listed = args.support.resolve() / "third_party/gamecontrollerdb/gamecontrollerdb.txt"  # every 8BitDo entry of the list
        subprocess.run([work / ("build/ps2padtest" + desktop.EXE)], cwd=work, check=True, timeout=240, stdout=subprocess.DEVNULL,
                       env=dict(env, PS2_PAD_LIST=str(listed), PS2_PAD_LIST_PLATFORM="Windows"))
        print("Package: controller tests passed for the classic, racing trigger and wheel layouts, and for the list of controllers")


if __name__ == "__main__":
    main()
