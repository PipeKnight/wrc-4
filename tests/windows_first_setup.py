"""Windows only: the finished EXE as a browser saves it, set up as players do it. windows_first_setup.py EXE DATA; loads the real build tools into DATA.

Windows marks such a file, and in other ports of mine the first setup stopped at that. Both ways: --prepare, as RecompLauncher starts it, and the start of
the game with a chosen disc, as after a double-click. The disc is a made-up one without a game: the setup installs the tools and compiles the
translator with them, which then finds nothing to translate. The setup has to end there, and its last lines and
the newest log have to say why. The same for a setup that cannot install its tools.

Then what tools/tidy.py does after a finished setup: the compiler that it leaves still has to compile a library, a start for playing fetches nothing, and a
setup brings the rest back from the internet. And a build that is broken off twice in a folder with square brackets, where every start of the EXE runs a
copy of CMake of its own: it has to go on. No game data. (From my Rumble Racing port, 559d0dd, and WRC: Rally Evolved.)"""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1] / "tools")]
import failure  # noqa: E402
from launcher_zip import open_zip  # noqa: E402
from test_tools import sectors  # noqa: E402
import tidy  # noqa: E402

TOOLS = "llvm-mingw/bin/clang++.exe", "cmake/bin/cmake.exe", "ninja/ninja.exe", "python/python.exe"


# In the place of python.exe: with the folder of the EXE's tools it starts the real Python on BUILD. The installer asks it for its version.
STAND_IN = r"""using System; using System.Diagnostics; using System.IO;
class StandIn {
    static int Main(string[] args) {
        if (args[args.Length - 1] == "--version") { Console.WriteLine("Python, a stand-in"); return 0; }
        string tools = Path.GetDirectoryName(Array.Find(args, a => a.EndsWith("desktop.py"))), here = AppDomain.CurrentDomain.BaseDirectory;
        var start = new ProcessStartInfo(Path.Combine(here, "real.exe"), "-I -X utf8 -B \"" + Path.Combine(here, "broken off.py") + "\" \"" + tools + "\" " + Environment.GetEnvironmentVariable("TEST_OBJECTS"));
        start.UseShellExecute = false;
        using (var run = Process.Start(start)) { run.WaitForExit(); return run.ExitCode; }
    }
}"""
# Compiles the translator as the setup does, and breaks off once so many objects are there (0: goes on to the end).
BUILD = """import os, sys, time
from pathlib import Path
tools, objects, setup = Path(sys.argv[1]), int(sys.argv[2]), Path(os.environ["WRC4_DATA"]) / "cache/setup"
sys.path.insert(0, str(tools))
import together
with together.started([sys.executable, "-I", "-X", "utf8", "-B", tools / "build.py", "--tools-only", "--work", setup / "broken off", "--downloads", setup / "downloads", "--jobs", "2"]) as part:
    while part.poll() is None:
        if objects and len(list((setup / "broken off/build/CMakeFiles").glob("*recomp.dir/**/*.obj"))) >= objects:
            sys.exit(77)
        time.sleep(0.05)
sys.exit(part.returncode)
"""


def broken_off(exe, data, folder):
    """The EXE and its own tools/build.py in "New place [2]", with a made-up step in the place of the setup. Returns what is wrong."""
    place, faults, seen = data.with_name("New place [2]"), [], {}

    def moved(source, target):
        for left in range(100, -1, -1):  # Windows may still hold a file of a program that has just ended
            try:
                return source.rename(target)
            except OSError:
                if not left:
                    raise
                time.sleep(0.2)
    if place != data:
        moved(data, place)
    python, build = place / "cache/portable/python", place / "cache/setup/broken off/build"
    try:
        (folder / "StandIn.cs").write_text(STAND_IN)
        moved(python / "python.exe", python / "real.exe")
        csc = os.environ.get("CSC") or Path(os.environ["SystemRoot"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
        subprocess.run([csc, "/nologo", f"/out:{python / 'python.exe'}", folder / "StandIn.cs"], check=True)
        (python / "broken off.py").write_text(BUILD)
        for name, objects, expected in (("broken off", 2, 77), ("broken off again, its CMake is gone", 5, 77), ("to the end, its CMake is only half there", 0, 0)):
            done = subprocess.run([exe, "--prepare", "--disc", folder / "disc.iso", "--data-dir", place], env=dict(os.environ, TEST_OBJECTS=str(objects)), cwd=folder,
                                  stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", timeout=1200)
            kept = [file for file, when in seen.items() if file.is_file() and file.stat().st_mtime_ns == when]
            used = Path(re.search(r"^CMAKE_COMMAND:INTERNAL=(.+)$", (build / "CMakeCache.txt").read_text(encoding="utf-8"), re.M)[1])
            print(f"== {name}: exit {done.returncode}, {len(kept)} of {len(seen)} finished objects kept, CMake was {used}\n" + "\n".join(done.stdout.splitlines()[-12:]), flush=True)
            if done.returncode != expected:
                faults.append(f"{name}: exit {done.returncode} instead of {expected}")
                break
            if len(kept) < len(seen):
                faults.append(f"{name}: finished objects were compiled again")
            if "[" in str(used) or used.exists():
                faults.append(f"{name}: this test needs a CMake that is gone after the start: {used}")
                break
            log = (build / ".ninja_log").read_text(encoding="utf-8").splitlines()[1:]  # only what Ninja has finished
            seen = {file: file.stat().st_mtime_ns for file in (build / line.split("\t")[3] for line in log) if file.suffix == ".obj" and file.is_file()}
            if objects == 5:  # as after a start that was closed by force, when something has cleared up the temporary files since
                used.parent.mkdir(parents=True)
                shutil.copyfile(place / "cache/portable/cmake/bin/cmake.exe", used)
                half = used.parents[2]
        shutil.rmtree(half if "half" in locals() else folder / "nothing", ignore_errors=True)
        shutil.rmtree(build.parent, ignore_errors=True)
    finally:
        if (python / "real.exe").is_file():
            (python / "python.exe").unlink(missing_ok=True)
            moved(python / "real.exe", python / "python.exe")
        (python / "broken off.py").unlink(missing_ok=True)
        if place != data:
            moved(place, data)
    return faults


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

        def run(name, options, place, launcher, *expected):
            env = {k: v for k, v in os.environ.items() if not k.startswith(("RECOMPLAUNCHER", "PS2_"))}
            env.update({"RECOMPLAUNCHER": "1"} if launcher else {})
            done = subprocess.run([marked, *options, "--disc", folder / "disc.iso", "--data-dir", place], env=env, cwd=folder, stdin=subprocess.DEVNULL,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", timeout=1500)
            print(f"== {name}: exit {done.returncode}\n{done.stdout}", flush=True)
            logs = sorted((place / "logs").glob("*.log"), key=lambda file: file.stat().st_mtime)
            log = logs[-1].read_text(encoding="utf-8", errors="replace") if logs else ""
            for where, lines in (("the output", done.stdout), ("the newest log", log)):
                end = "\n".join([line for line in lines.splitlines() if line.strip()][-3:])
                if not done.returncode or not all(text in end for text in expected):
                    faults.append(f"{name}: the last lines of {where} do not say {expected}")

        # The second start goes on with the build folder of the first. It has to get as far.
        for name, options, launcher in (("marked, as RecompLauncher starts it", ["--prepare"], True), ("marked, a double-click with a chosen disc", [], False)):
            run(name, options, data, launcher, failure.BEGIN + "The game could not be built", "The first error of the build: ", "eerecomp: not a little endian ELF32 file")
            # a step that failed counts as well for Ninja, so look for the finished program
            if not list((data / "cache/setup").glob("*/build/eerecomp.exe")):
                faults.append(f"{name}: the translator was not compiled")
        if missing := [name for name in TOOLS if not (data / "cache/portable" / name).is_file()]:
            faults.append(f"tools missing: {missing}")
        taken = folder / "taken"
        (taken / "cache").mkdir(parents=True)
        (taken / "cache/portable").write_text("a file where the tools should go")
        run("a setup that cannot work", ["--prepare"], taken, True, failure.BEGIN + "The build tools could not be installed: ")
        if not faults:
            faults += cleaned(exe, data, folder)
        if not faults:
            faults += broken_off(exe, data, folder)
    if faults:
        sys.exit("\n".join(faults))
    print("A marked EXE installs the build tools and compiles with them, a failed setup says why, the tools that the clean-up takes away come back, and a build that was broken off goes on")


if __name__ == "__main__":
    main()
