"""Windows only: does the program of the package hand on a usable standard input, however it is started itself? And does everything that it started end
with it, when somebody ends only this program? No game data.

The real packaging/Launcher.cs is compiled with an empty support archive and finds a made-up python.exe, which writes down whether its input can be
copied for another program, as Python's subprocess does it. From my Kaido Battle 2 (1a6b027) and Battle Gear 3 (cef1aaa) ports. For the second question it starts another program
and waits, as the setup does with a compiler."""
import ctypes
import msvcrt
import os
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools")]
from test_tools import sectors  # noqa: E402

CSC = Path(os.environ["SystemRoot"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
REPORT = """using System; using System.IO; using System.Runtime.InteropServices;
class Report {
    [DllImport("kernel32.dll")] static extern IntPtr GetStdHandle(int which);
    [DllImport("kernel32.dll")] static extern IntPtr GetCurrentProcess();
    [DllImport("kernel32.dll", SetLastError = true)] static extern bool DuplicateHandle(IntPtr from, IntPtr handle, IntPtr to, out IntPtr copy, uint access, bool inherit, uint options);
    static void Main(string[] args) {
        string calls = Environment.GetEnvironmentVariable("CALLS"), tools = Environment.GetEnvironmentVariable("WRC4_TOOLS") ?? "all";
        if (!String.IsNullOrEmpty(calls)) {
            File.AppendAllText(calls, "game " + tools + "\\n");
            Environment.Exit(tools == "tidied" && Environment.GetEnvironmentVariable("READY") != "1" ? 8 : 0);
        }
        string hold = Environment.GetEnvironmentVariable("HOLD_REPORT");
        if (hold != null) {
            bool second = args.Length == 1 && args[0] == "second", editor = Environment.GetEnvironmentVariable("HOLD_EDITOR") != null;
            if (!second) System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo(System.Reflection.Assembly.GetExecutingAssembly().Location, "second") {UseShellExecute = editor});
            File.WriteAllText(hold + (second ? ".2" : ".1"), System.Diagnostics.Process.GetCurrentProcess().Id + "\\n");
            for (int i = 0; editor && !second && i < 200; i++) { if (File.Exists(hold + ".2")) return; System.Threading.Thread.Sleep(50); }  // the game ends, its editor stays
            System.Threading.Thread.Sleep(60000);
            return;
        }
        IntPtr me = GetCurrentProcess(), input = GetStdHandle(-10), copy;
        string result = input == IntPtr.Zero ? "none" : DuplicateHandle(me, input, me, out copy, 0, true, 2) ? "usable" : "error " + Marshal.GetLastWin32Error();
        File.WriteAllText(Environment.GetEnvironmentVariable("INPUT_REPORT"), result + ", handle " + input);
    }
}"""


def closed(launcher, temp, mode, variable, count, editor=False):
    """End only the program itself while COUNT others work for it. Returns how many of them are still there five seconds later.
    With editor the game opens another program and ends, and so does the program itself, by itself."""
    kernel = ctypes.WinDLL("kernel32")
    kernel.OpenProcess.restype, kernel.WaitForSingleObject.argtypes, kernel.TerminateProcess.argtypes = ctypes.c_void_p, [ctypes.c_void_p, ctypes.c_uint], [ctypes.c_void_p, ctypes.c_uint]
    report = temp / f"hold-{mode[2:]}-{variable}-{editor}"
    program = subprocess.Popen([str(launcher), "--disc", str(temp / "disc.iso"), "--data-dir", str(temp / "data"), mode], stdin=subprocess.DEVNULL,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW, env={**os.environ, variable: str(report), **({"HOLD_EDITOR": "1"} if editor else {})})
    others, end = {}, time.monotonic() + 60
    while len(others) < count:
        for n in range(1, count + 1):
            file = Path(f"{report}.{n}")
            if n not in others and file.is_file() and file.read_text().endswith("\n"):
                others[n] = kernel.OpenProcess(0x100001, False, int(file.read_text()))  # to wait for it and to end it
        if time.monotonic() > end or program.poll() is not None and not editor:
            program.kill()
            raise SystemExit(f"{mode}, {variable}: only {len(others)} of {count} programs were started")
        time.sleep(0.1)
    if editor and program.wait(60):
        raise SystemExit(f"The game with an editor ended with {program.returncode}")
    program.kill()
    program.wait()
    left, end = 0, time.monotonic() + 5
    for other in others.values():
        if other and kernel.WaitForSingleObject(other, max(0, int(1000 * (end - time.monotonic())))):
            left += 1
            kernel.TerminateProcess(other, 1)
    return left


def main():
    results, rest = {}, {}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp:
        temp = Path(temp)
        (temp / "Launcher.cs").write_bytes((ROOT / "packaging/Launcher.cs").read_bytes().replace(b"@NUMBER@", b"1.0.0").replace(b"@VERSION@", b"1.0.0"))
        for name in ("GameFolder.cs", "StartWindow.cs"):
            (temp / name).write_bytes((ROOT / "packaging" / name).read_bytes())
        (temp / "Report.cs").write_text(REPORT)
        with zipfile.ZipFile(temp / "support.zip", "w") as archive:
            archive.writestr("portable.ps1", "param($Dir, [switch]$Play)\nif ($env:CALLS) { Add-Content -LiteralPath $env:CALLS \"tools $Play\" }\nif ($env:OFFLINE -and -not $Play) { exit 1 }\nif ($env:HOLD_INSTALLER) { Set-Content -LiteralPath \"$env:HOLD_INSTALLER.1\" $PID; Start-Sleep 60 }\nexit 0\n")
        python, launcher = temp / "data/cache/portable/python/python.exe", temp / "launcher.exe"
        python.parent.mkdir(parents=True)
        (temp / "data/cache/portable/cmake/bin").mkdir(parents=True)
        subprocess.run([CSC, "/nologo", f"/out:{python}", temp / "Report.cs"], check=True)
        subprocess.run([CSC, "/nologo", "/r:System.Windows.Forms.dll", "/r:System.Drawing.dll", "/r:System.IO.Compression.dll", "/r:System.IO.Compression.FileSystem.dll",
                        f"/resource:{temp / 'support.zip'},Support", f"/out:{launcher}", temp / "Launcher.cs", temp / "GameFolder.cs", temp / "StartWindow.cs"], check=True)
        (temp / "disc.iso").write_bytes(b"".join(sectors()))
        with (temp / "said.txt").open("wb") as said:
            out = msvcrt.get_osfhandle(said.fileno())
            os.set_handle_inheritable(out, True)
            for name, mode, unusable, flags in (("a number that belongs to nothing, start of the game", "--direct", True, subprocess.CREATE_NO_WINDOW),
                                                ("a number that belongs to nothing, setup", "--prepare", True, subprocess.CREATE_NO_WINDOW),
                                                ("nothing redirected, a console of its own, start of the game", "--direct", False, subprocess.CREATE_NEW_CONSOLE),
                                                ("nothing redirected, a console of its own, setup", "--prepare", False, subprocess.CREATE_NEW_CONSOLE)):
                report = temp / "report.txt"
                report.unlink(missing_ok=True)
                info = subprocess.STARTUPINFO()
                if unusable:
                    info.dwFlags, info.hStdInput, info.hStdOutput, info.hStdError = subprocess.STARTF_USESTDHANDLES, 0x7FF0, out, out
                code = subprocess.Popen([str(launcher), "--disc", str(temp / "disc.iso"), "--data-dir", str(temp / "data"), mode], startupinfo=info,
                                        close_fds=not unusable, creationflags=flags, env=dict(os.environ, INPUT_REPORT=str(report))).wait(120)
                results[name] = report.read_text() if report.is_file() else f"python was not started, exit {code}"
        # After a finished setup only the tools for playing are looked after. When the game has to be compiled again, all of them come back. If
        # that fails, the note about the missing ones stays, so that a version which is still finished starts without a connection.
        tidied, calls = temp / "data/cache/portable/tidied.txt", temp / "calls.txt"
        for name, more, mode, wanted, stays in (("a finished game", {"READY": "1"}, "--prepare", "tools True, game tidied", True),
                                                 ("an update", {}, "--prepare", "tools True, game tidied, tools False, game all", False),
                                                 ("an update without a connection", {"OFFLINE": "1"}, "--prepare", "tools True, game tidied, tools False", True),
                                                 ("a direct start without a finished game", {}, "--direct", "game tidied", True)):
            tidied.write_text("test")
            calls.unlink(missing_ok=True)
            done = subprocess.run([str(launcher), "--disc", str(temp / "disc.iso"), "--data-dir", str(temp / "data"), mode], stdin=subprocess.DEVNULL, timeout=120,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=dict(os.environ, CALLS=str(calls), **more))
            seen = ", ".join(calls.read_text(encoding="utf-8-sig").splitlines()) if calls.is_file() else "nothing was started"
            right = seen == wanted and tidied.exists() == stays and (b"The build tools could not be installed" in done.stdout) == ("OFFLINE" in more)
            results[name] = ("usable, " if right else "wrong, ") + seen + f", exit {done.returncode}"
        for name, mode, variable, count in (("the tools are installed", "--prepare", "HOLD_INSTALLER", 1), ("the setup works", "--prepare", "HOLD_REPORT", 2),
                                            ("the game runs", "--direct", "HOLD_REPORT", 2)):
            rest[name] = f"{closed(launcher, temp, mode, variable, count)} of {count} programs left"
        editors = closed(launcher, temp, "--direct", "HOLD_REPORT", 2, editor=True)
        print((temp / "said.txt").read_text(errors="replace"))
    for name, result in results.items():
        print(f"{name}: {result}")
    for name, result in rest.items():
        print(f"only the program itself ended while {name}: {result}")
    print(f"the game ended by itself: {editors} of 1 editor still open")
    if editors != 1:
        sys.exit("The editor of the player was closed together with the game")
    if not all(result.startswith("0 ") for result in rest.values()):
        sys.exit("Something went on after the Windows program was ended")
    if not all(result.startswith("usable") for result in results.values()):
        sys.exit("The Windows program handed on an input that cannot be used")


if __name__ == "__main__":
    main()
