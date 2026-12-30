"""Windows only: the finished EXE as a browser saves it, set up as players do it. windows_first_setup.py EXE DATA; loads the real build tools into DATA.

Windows marks such a file, and in other ports of mine the first setup stopped at that. Both ways: --prepare, as RecompLauncher starts it, and the start of
the game with a chosen disc, as after a double-click. The disc is a made-up one without a game: the setup installs the tools and compiles the
translator with them, which then finds nothing to translate. The setup has to end there, with a log that says so.

Then what tools/tidy.py does after a finished setup: the compiler that it leaves still has to compile a library, a start for playing fetches nothing, and a
setup brings the rest back from the internet. No game data. (From my Rumble Racing port, 56c21ec, and WRC: Rally Evolved.)"""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1] / "tools")]
from launcher_zip import open_zip  # noqa: E402
from test_tools import sectors  # noqa: E402
import tidy  # noqa: E402

TOOLS = "llvm-mingw/bin/clang++.exe", "cmake/bin/cmake.exe", "ninja/ninja.exe", "python/python.exe"


def size(folder):
    return sum(f.stat().st_size for f in folder.rglob("*") if f.is_file()) >> 20


def cleaned(exe, data, folder):
    """The clean-up with the real tools. Returns what is wrong."""
    portable, faults = data / "cache/portable", []
    there = [portable / name for name in TOOLS]
    system = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0"
    with open_zip(exe) as archive:
        archive.extract("portable.ps1", folder)

    def install(*more):  # as packaging/Launcher.cs does it; the modules of PowerShell 7 do not load in Windows PowerShell
        subprocess.run([system / "powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "RemoteSigned", "-File", folder / "portable.ps1", "-Dir", portable, *more],
                       env=dict(os.environ, PSModulePath=str(system / "Modules")), stdin=subprocess.DEVNULL, check=True, timeout=1200)
        return [file.is_file() for file in there]
    before = size(portable)
    tidy.tools(portable, data / "cache/setup/downloads")
    print(f"== the clean-up: the tools take {size(portable)} MB instead of {before}", flush=True)
    if [file.is_file() for file in there] != [True, False, False, True] or not (portable / "tidied.txt").is_file() or (portable / "llvm-mingw/python").exists():
        faults.append(f"the clean-up left something else: {[file.name for file in there if file.is_file()]}")
    (folder / "late.cpp").write_text("#include <immintrin.h>\n#include <cmath>\n#include <cstdint>\n#include <vector>\n"
                                     'extern "C" __declspec(dllexport) int late(int n) { std::vector<float> v(n, 4.0f); float s = 0; for (float x : v) s += std::sqrt(x); return int(s); }\n')
    subprocess.run([there[0], "-shared", "-O2", folder / "late.cpp", "-o", folder / "late.dll"], check=True, timeout=300, stdin=subprocess.DEVNULL)
    print(f"the compiler that stays made a library of {(folder / 'late.dll').stat().st_size} bytes", flush=True)
    if install("-Play") != [True, False, False, True]:
        faults.append("a start for playing brought tools back that only a setup needs")
    if install() != [True] * 4:
        faults.append("a setup did not bring all tools back")
    (portable / "tidied.txt").unlink()
    return faults


def main():
    exe, data = (Path(name).resolve() for name in sys.argv[1:])
    faults = []
    with tempfile.TemporaryDirectory(prefix="wrc marked ", ignore_cleanup_errors=True) as folder:
        folder = Path(folder)
        marked = folder / exe.name
        shutil.copyfile(exe, marked)
        with open(f"{marked}:Zone.Identifier", "w") as mark:
            mark.write("[ZoneTransfer]\nZoneId=3\n")
        (folder / "disc.iso").write_bytes(b"".join(sectors()))
        for name, options, launcher in (("marked, as RecompLauncher starts it", ["--prepare"], True), ("marked, a double-click with a chosen disc", [], False)):
            env = {k: v for k, v in os.environ.items() if not k.startswith(("RECOMPLAUNCHER", "PS2_"))}
            env.update({"RECOMPLAUNCHER": "1"} if launcher else {})
            done = subprocess.run([marked, *options, "--disc", folder / "disc.iso", "--data-dir", data], env=env, cwd=folder, stdin=subprocess.DEVNULL,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", timeout=1500)
            print(f"== {name}: exit {done.returncode}\n{done.stdout}", flush=True)
            logs = sorted((data / "logs").glob("*.log"), key=lambda file: file.stat().st_mtime)
            for where, text in (("its output", done.stdout), ("the newest log", logs[-1].read_text(encoding="utf-8", errors="replace") if logs else "")):
                if not done.returncode or "The game could not be built" not in text:
                    faults.append(f"{name}: {where} does not say that the game could not be built")
            # The second start goes on with the build folder of the first. It has to get as far.
            if "eerecomp: not a little endian ELF32 file" not in done.stdout:
                faults.append(f"{name}: the setup did not come to the translation of the disc's program")
            # a step that failed counts as well for Ninja, so look for the finished program
            if not list((data / "cache/setup").glob("*/build/eerecomp.exe")):
                faults.append(f"{name}: the translator was not compiled")
        if missing := [name for name in TOOLS if not (data / "cache/portable" / name).is_file()]:
            faults.append(f"tools missing: {missing}")
        if not faults:
            faults += cleaned(exe, data, folder)
    if faults:
        sys.exit("\n".join(faults))
    print("A marked EXE installs the build tools and compiles with them, and the tools that the clean-up takes away come back")


if __name__ == "__main__":
    main()
