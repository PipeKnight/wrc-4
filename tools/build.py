"""Translate the boot program and build the runner. Everything private stays under local/.

The boot program is packed. This translates only its loader; the game itself is translated when the runner sees it unpacked in
memory (PS2_EE_LIVE, see tools/desktop.py). Programs of the first vector unit are compiled in once tools/vu0.py has found them."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))  # the portable Python does not add it
import backend

ROOT = Path(__file__).resolve().parents[1]
EXE = ".exe" if os.name == "nt" else ""
# Never without -ffp-contract=off: fused operations round differently from the console. The runner compiles vector programs with
# the instructions it was built for itself (runtime/src/live_build.cpp). As in the Enthusia project (f924e7e).
FLAGS = {"sse2": "-ffp-contract=off", "sse4.1": "-msse4.1 -ffp-contract=off", "avx2": "-mavx2 -ffp-contract=off"}


def best_cpu(compiler):
    """What the compiler reports for this computer; sse2 also stands for other processors. As in The Fast and the Furious (dd35095)."""
    macros = subprocess.run([compiler, "-march=native", "-dM", "-E", "-x", "c++", os.devnull], stdin=subprocess.DEVNULL, capture_output=True, text=True).stdout
    return next((name for name, macro in (("avx2", "__AVX2__"), ("sse4.1", "__SSE4_1__"))
                 if re.search(rf"^#define {macro} 1$", macros, re.M)), "sse2")


def run(*command):
    subprocess.run([str(c) for c in command], check=True)


def sync(source, target):
    """Make target equal to source, rewriting only files whose contents differ, so Ninja rebuilds exactly those."""
    wanted = {f.relative_to(source) for f in source.rglob("*") if f.is_file()}
    for name in wanted:
        old = target / name
        if not old.is_file() or old.read_bytes() != (source / name).read_bytes():
            old.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(source / name, old)  # new modification time
    for old in [f for f in target.rglob("*") if f.is_file()]:
        if old.relative_to(target) not in wanted:
            old.unlink()


def forget_old_places(build, source):
    """Go on with a build folder only if it was made from the same sources by the CMake that runs now, because its files name both. The CMake can be another
    one: with square brackets in the path every start of the Windows program runs a copy of its own, and a package manager moves CMake with every version.
    Finished objects stay where that is possible. (From my Rumble Racing port, 559d0dd.)"""
    cache, ninja = build / "CMakeCache.txt", build / "build.ninja"
    said = cache.read_text(encoding="utf-8", errors="replace") if cache.is_file() else ""
    if said and f"CMAKE_HOME_DIRECTORY:INTERNAL={source.as_posix()}\n" not in said:
        shutil.rmtree(build)  # made from other sources: CMake refuses to go on with it
        return
    used, now = re.search(r"^CMAKE_COMMAND:INTERNAL=(.+)$", said, re.M), shutil.which("cmake")
    try:
        same = not used or not now or os.path.samefile(used[1], now)
    except OSError:
        same = False  # it is gone
    if not same:  # also if it is still there: the copy of a start that was closed by force may lack files by now
        ninja.unlink(missing_ok=True)
    if said and not ninja.is_file():
        cache.unlink()  # also left by a failed compiler check


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path, default=ROOT / "local")
    p.add_argument("--downloads", type=Path, default=ROOT / "local/downloads")
    p.add_argument("--jobs", type=int, default=6)
    p.add_argument("--tools-only", action="store_true", help="stop after the translator; for tests/windows_first_setup.py")
    p.add_argument("--cpu", choices=[*FLAGS, "auto"], default="sse2",
                   help="instructions the runner may use; auto takes the best this computer has")
    args = p.parse_args()
    compiler = os.environ.get("CXX", "clang++")
    if args.cpu == "auto":
        args.cpu = best_cpu(compiler)
    print("Processor instructions:", args.cpu, flush=True)
    work, game = args.work.resolve(), args.work.resolve() / "game"
    prepared = work / ("src-" + backend.revision()[:12])
    backend.prepare(prepared, args.downloads.resolve())
    src = work / "src"
    sync(prepared, src)
    generated = work / "generated"
    build = work / "build"
    configure = ["cmake", "-S", src, "-B", build, "-G", "Ninja", "-DCMAKE_BUILD_TYPE=Release",
                 f"-DCMAKE_CXX_COMPILER={compiler}", f"-DCMAKE_CXX_FLAGS={FLAGS[args.cpu]}",
                 "-DCMAKE_REQUIRE_FIND_PACKAGE_SDL2=ON"]
    make = ["cmake", "--build", build, "-j", args.jobs, "--target"]
    forget_old_places(build, src)
    if not (build / "build.ninja").exists():
        run(*configure, "-DPS2_GENERATED=")
    run(*make, "eerecomp", "vurecomp")
    if args.tools_only:
        return
    info = json.loads((game / "disc.json").read_text())
    stage = work / "generated.new"
    shutil.rmtree(stage, ignore_errors=True)
    report = subprocess.run([build / ("eerecomp" + EXE), game / info["program"], "--out", stage], text=True, stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    (work / "translate.log").write_text(report.stdout)
    print(report.stdout[-1500:])
    report.check_returncode()
    print("The translator is done", flush=True)  # tools/desktop.py: the steps that follow belong to the runner
    if any((game / "vu0").glob("*.bin")):
        (game / "vu1").mkdir(exist_ok=True)
        run(build / ("vurecomp" + EXE), game / "vu1", stage, "--vu0-dir", game / "vu0")
    generated.mkdir(exist_ok=True)
    names = {f.name for f in stage.iterdir()}
    for old in list(generated.iterdir()):
        if old.name not in names:
            old.unlink()
    for item in stage.iterdir():  # keep unchanged objects reusable
        target = generated / item.name
        if not target.is_file() or target.read_bytes() != item.read_bytes():
            item.replace(target)
    shutil.rmtree(stage)
    run(*configure, f"-DPS2_GENERATED={generated}")
    run(*make, "ps2run")
    if os.name == "nt":  # the program starts from any folder
        for dll in (Path(shutil.which(compiler)).parent / "libwinpthread-1.dll", src / "third_party/sdl2/bin/SDL2.dll",
                    *sorted((src / "third_party/dxc").glob("*.dll"))):
            shutil.copyfile(dll, build / dll.name)
    print("runner sha256", hashlib.sha256((build / ("ps2run" + EXE)).read_bytes()).hexdigest())


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        raise SystemExit(f"Stopped: {Path(error.cmd[0]).name} ended with code {error.returncode}")
