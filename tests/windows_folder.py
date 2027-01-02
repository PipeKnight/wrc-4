"""Windows only: where does the program of the package put its files? No game data.

The real packaging/Launcher.cs, GameFolder.cs and StartWindow.cs are compiled with a stand-in for the tool installer, which brings a made-up python.exe. That writes
down what it was given. The windows are read and used by messages, as a player would with the mouse. The folder has another name than the
game's own, so an installation on this computer is left alone."""
import ctypes
from ctypes import wintypes
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools")]
from test_tools import sectors  # noqa: E402

CSC = [os.environ.get("CSC") or str(Path(os.environ["SystemRoot"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe")]
PARTS = "first", "moving", "refusing"
PART = sys.argv[1] if sys.argv[1:] else ""
NAME, CARD, WINE = f"FolderTest{PART.title()}Recomp", "WRC4.ps2", bool(os.environ.get("WINEPREFIX"))
REPORT = r"""using System; using System.Diagnostics; using System.IO;
class Report {
    static void Main(string[] args) {
        if (args.Length > 0 && args[0] == "play") {  // stands in for the game
            File.WriteAllText(args[1], Process.GetCurrentProcess().Id.ToString());
            System.Threading.Thread.Sleep(120000);
            return;
        }
        string game = Environment.GetEnvironmentVariable("TEST_GAME");
        if (!String.IsNullOrEmpty(game)) {
            File.WriteAllText(game + ".python", Process.GetCurrentProcess().Id.ToString());
            using (var run = Process.Start(new ProcessStartInfo(game, "play \"" + game + ".pid\"") {UseShellExecute = false})) run.WaitForExit();
            return;
        }
        string temp = Path.GetTempPath().TrimEnd('\\'), data = Environment.GetEnvironmentVariable("WRC4_DATA"), cmake = "not asked";
        string project = Environment.GetEnvironmentVariable("TEST_PROJECT");
        if (!String.IsNullOrEmpty(project)) {
            var start = new ProcessStartInfo("cmd.exe", "/c cmake.exe -S \"" + project + "\" -B \"" + data + "\\cache\\configured\"") {UseShellExecute = false};
            using (var run = Process.Start(start)) { run.WaitForExit(); cmake = "exit " + run.ExitCode; }
        }
        File.WriteAllText(Path.Combine(temp, "left.txt"), "a temporary file");
        File.WriteAllLines(Environment.GetEnvironmentVariable("TEST_REPORT"), new[] {data, temp, cmake, String.Join("|", args)});
        string reason = Environment.GetEnvironmentVariable("TEST_REASON");
        if (!String.IsNullOrEmpty(reason)) {  // a setup that fails, as tools/failure.py ends its log
            Directory.CreateDirectory(data + "\\logs");
            File.WriteAllText(data + "\\logs\\setup-1.log", "Setup\nThe setup stopped: " + reason + "\n");
            Environment.Exit(1);
        }
    }
}"""
INSTALLER = """param($Dir)
New-Item -ItemType Directory -Force "$Dir/python", "$Dir/cmake/bin" | Out-Null
Copy-Item -LiteralPath $env:TEST_PYTHON "$Dir/python/python.exe"
exit 0
"""
user = ctypes.WinDLL("user32", use_last_error=True)
EACH = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
user.SendMessageTimeoutW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, ctypes.c_void_p, wintypes.UINT, wintypes.UINT, ctypes.c_void_p]
user.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user.GetParent.restype, user.GetParent.argtypes = wintypes.HWND, [wintypes.HWND]
user.GetDlgCtrlID.argtypes = [wintypes.HWND]
results, begin = [], time.monotonic()


def made_up_disc(path):
    path.write_bytes(b"".join(sectors()))
    return path


def check(name, good, seen=""):
    results.append(bool(good))
    print(f"{PART:8} {time.monotonic() - begin:4.0f} s  " + ("ok      " if good else "FAILED  ") + name + ("" if good else f": {seen}"), flush=True)


def text(window):
    value = ctypes.create_unicode_buffer(4000)
    user.SendMessageTimeoutW(window, 0x0D, 4000, value, 2, 5000, None)  # WM_GETTEXT
    return value.value


def kind(window):
    value = ctypes.create_unicode_buffer(200)
    user.GetClassNameW(wintypes.HWND(window), value, 200)
    return value.value


def windows(pid):
    found = []

    def each(window, _):
        owner = wintypes.DWORD()
        user.GetWindowThreadProcessId(wintypes.HWND(window), ctypes.byref(owner))
        if owner.value == pid and user.IsWindowVisible(wintypes.HWND(window)) and ("WindowsForms" in kind(window) or kind(window) == "#32770"):
            found.append(window)
        return True
    user.EnumWindows(EACH(each), 0)
    return found


def parts(window):
    found = []
    user.EnumChildWindows(wintypes.HWND(window), EACH(lambda part, _: found.append(part) or True), 0)
    return found


started = []


class Program:
    """The launcher, started as by a double-click, and what it does until it ends."""
    def __init__(self, program, report, *options, **more):
        self.report, self.options = report, options
        report.unlink(missing_ok=True)
        self.out = report.with_suffix(".out")
        with self.out.open("wb") as stream:
            self.process = subprocess.Popen([str(program), *map(str, options)], cwd=program.parent, stdin=subprocess.DEVNULL, stdout=stream,
                                            stderr=subprocess.STDOUT, env=dict(os.environ, TEST_REPORT=str(report), **more))
        started.append(self.process)

    def window(self, what, seconds=60):
        """The next window: 'start' has the disc image and the settings, 'folder' asks where the files go, 'message' is a message box."""
        end = time.monotonic() + seconds
        while time.monotonic() < end and self.process.poll() is None:
            for window in windows(self.process.pid):
                inner = [text(part) for part in parts(window)]
                if "WindowsForms" not in kind(window):
                    found = "message" if len(inner) > 1 else None
                elif "Start the game" in inner:
                    found = "start"
                else:  # the start window, half built or half gone, is none; nor is ours before all its parts are there
                    found = "folder" if {"Use this folder", "Move the files"} & set(inner) and "Cancel" in inner and any("EDIT" in kind(p).upper() for p in parts(window)) else None
                if what == found:
                    time.sleep(0.5)
                    return window
            time.sleep(0.1)
        said = self.out.read_text(errors="replace")
        raise SystemExit(f"No window '{what}'; exit {self.process.poll()}, windows {[(kind(w), text(w), [(kind(p), text(p)) for p in parts(w)]) for w in windows(self.process.pid)]}\n{said}")

    def controls(self):
        """The start window, its field for the image, its boxes with their texts, its buttons and its texts."""
        window = self.window("start")
        every = parts(window)
        return window, next(p for p in every if "EDIT" in kind(p).upper() and "COMBO" not in kind(user.GetParent(p)).upper()), [p for p in every if "COMBOBOX" in kind(p).upper()], \
            {text(p): p for p in every if "BUTTON" in kind(p).upper()}, lambda: "\n".join(text(p) for p in every if "STATIC" in kind(p).upper())

    def choose_disc(self, disc):
        window, field, _, buttons, _ = self.controls()
        self.write(field, disc)
        self.press(buttons["Start the game"])

    def go(self):
        """A later start: the window knows the image. Nothing to do when it is switched off."""
        end = time.monotonic() + 60
        while time.monotonic() < end and self.process.poll() is None and not self.report.exists():
            if any("Start the game" in map(text, parts(w)) for w in windows(self.process.pid)):
                self.press(self.controls()[3]["Start the game"])
                return
            time.sleep(0.1)

    def folder(self):
        """Our window: its field, its buttons and its texts."""
        window = self.window("folder")
        every = parts(window)
        field = next(p for p in every if "EDIT" in kind(p).upper())
        return field, {text(p): p for p in every if "BUTTON" in kind(p).upper()}, lambda: "\n".join(text(p) for p in every if "STATIC" in kind(p).upper())

    def write(self, field, value):
        user.SendMessageTimeoutW(field, 0x0C, 0, ctypes.create_unicode_buffer(str(value)), 2, 5000, None)
        time.sleep(0.3)

    def press(self, button):
        user.PostMessageW(button, 0xF5, 0, 0)  # BM_CLICK
        time.sleep(0.3)

    def dismiss(self):
        window = self.window("message")
        said = "\n".join(text(p) for p in parts(window))
        user.PostMessageW(window, 0x10, 0, 0)  # WM_CLOSE
        return said

    def end(self, later=True):
        if later and not self.options:
            self.go()
        try:
            code = self.process.wait(60)
        except subprocess.TimeoutExpired:
            shown = [[text(w), *(text(p) for p in parts(w))] for w in windows(self.process.pid)]
            raise SystemExit(f"The program waits. Its windows: {shown}\n{self.out.read_text(errors='replace')}")
        got = self.report.read_text(encoding="utf-8").splitlines() if self.report.is_file() else [None] * 4
        return code, *got, self.out.read_text(errors="replace")


def picture(window):
    """TEST_WINDOW=FILE.bmp keeps what the window looks like."""
    if not os.environ.get("TEST_WINDOW"):
        return
    script = ("Add-Type -AssemblyName System.Drawing; Add-Type 'using System; using System.Runtime.InteropServices; public class W { [DllImport(\"user32.dll\")] public static extern bool PrintWindow(IntPtr w, IntPtr d, uint f);"
              " [DllImport(\"user32.dll\")] public static extern bool GetWindowRect(IntPtr w, int[] r); }'; $r = New-Object int[] 4; [void][W]::GetWindowRect([IntPtr]" + str(window) + ", $r);"
              " $b = New-Object Drawing.Bitmap ($r[2]-$r[0]), ($r[3]-$r[1]); $g = [Drawing.Graphics]::FromImage($b); $d = $g.GetHdc(); [void][W]::PrintWindow([IntPtr]" + str(window) + ", $d, 2);"
              " $g.ReleaseHdc($d); $b.Save($env:TEST_WINDOW)")
    subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script], stdin=subprocess.DEVNULL, check=False)


def enabled(window):
    return bool(user.IsWindowEnabled(wintypes.HWND(window)))


def tree(folder):
    return {f.relative_to(folder).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest() for f in folder.rglob("*") if f.is_file()}


def player(folder):
    """Files of a player and a made-up setup."""
    for name, size in ((CARD, 300000), ("keys.ini", 900), ("switches.txt", 20), ("quick saves/one [1].state", 200000), ("logs/a.log", 100), ("cache/setup/build/ps2run.exe", 5000),
                       ("cache/portable/python/python.exe", 0)):
        file = folder / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(os.urandom(size))
    shutil.copy(os.environ["TEST_PYTHON"], folder / "cache/portable/python/python.exe")


def deny(folder, on):
    if not WINE:
        subprocess.run(["icacls", str(folder), *(["/deny", "*S-1-1-0:(WD,AD)"] if on else ["/remove:d", "*S-1-1-0"])], check=True, stdout=subprocess.DEVNULL)


def compiled(temp, output, *changes):
    if WINE:  # it has no PowerShell of its own that could run the installer
        changes += (r"WindowsPowerShell\v1.0\powershell.exe", os.environ["TEST_POWERSHELL"]),
    sources = []
    for name in ("Launcher.cs", "GameFolder.cs", "StartWindow.cs"):
        source = (ROOT / "packaging" / name).read_text(encoding="utf-8").replace("@NUMBER@", "1.0.0").replace("@VERSION@", "1.0.0").replace('"WRC4Recomp"', f'"{NAME}"')
        for old, new in changes:
            source = source.replace(old, new)
        sources.append(temp / f"{output.stem}-{name}")
        sources[-1].write_text(source, encoding="utf-8")
    if NAME not in sources[0].read_text(encoding="utf-8"):
        raise SystemExit("The name of the folder was not replaced")
    subprocess.run([*CSC, "/nologo", "/platform:x64", "/r:System.Windows.Forms.dll", "/r:System.Drawing.dll", "/r:System.IO.Compression.dll", "/r:System.IO.Compression.FileSystem.dll",
                    f"/resource:{temp / 'support.zip'},Support", f"/out:{output}", *map(str, sources)], check=True)


def first(temp, other, report, disc, note, usual, built):
    """The first start with its settings, the later ones, and the start from RecompLauncher."""
    home = other / "Spiele für mich & mehr [1]"
    home.mkdir(parents=True)
    program = home / "Game.exe"
    shutil.copy(built, program)
    beside = home / NAME

    run = Program(program, report)
    run.choose_disc(disc)
    field, buttons, said = run.folder()
    check("the first start suggests a folder beside the program", text(field) == str(beside), text(field))
    check("it says how much space is needed and free", "0.6 GB" in said() and "2.5 GB free" in said() and "Free on " + beside.drive in said(), said())
    if os.environ.get("TEST_PICTURE"):
        time.sleep(float(os.environ["TEST_PICTURE"]))
    run.press(buttons["Cancel"])
    code = run.process.wait(60)
    check("cancelled, it leaves nothing behind", code == 0 and not beside.exists() and not note.exists() and not usual.exists(), (code, os.listdir(home)))

    cmake = shutil.which("cmake")
    project = temp / "project"
    project.mkdir()
    (project / "CMakeLists.txt").write_text("cmake_minimum_required(VERSION 3.20)\nproject(none NONE)\ninclude(CheckCXXCompilerFlag)\n"
                                          "file(GLOB known \"${CMAKE_ROOT}/Modules/Compiler/*-DetermineCompiler.cmake\")\nif(NOT known)\nmessage(FATAL_ERROR \"CMake does not find its list of compilers\")\nendif()\n")
    run = Program(program, report)
    run.choose_disc(disc)
    field, buttons, said = run.folder()
    run.press(buttons["Use this folder"])
    code, data, used, _, options, out = run.end(False)
    check("the game is set up beside the program", code == 0 and data == str(beside), (code, data, out))
    check("temporary files lie in the same folder and are gone afterwards", used and Path(used).parent == beside / "cache/temp" and not os.listdir(beside / "cache/temp"), used)
    check("the program says where the files are", "The game's files are in " in out and NAME in out, out)
    check("the folder is noted", note.read_text(encoding="utf-8").strip() == str(beside) and not usual.exists())

    (beside / "cache/temp/dead").mkdir()
    (beside / "cache/temp/dead/running").write_text("")
    if cmake:  # CMake reads its own folder as a pattern, so brackets in it need care
        shutil.copytree(Path(cmake).resolve().parents[1], beside / "cache/portable/cmake", dirs_exist_ok=True, ignore=shutil.ignore_patterns("doc", "man", "Help"))
    code, data, _, configured, _, out = Program(program, report, **({"TEST_PROJECT": str(project)} if cmake else {})).end()
    check("the second start asks for no folder", code == 0 and data == str(beside), (code, data, out))
    check("a start that was ended by force leaves nothing for good", not os.listdir(beside / "cache/temp"), os.listdir(beside / "cache/temp"))
    check("CMake works from a folder with brackets", not cmake or configured == "exit 0", (configured, out)) if cmake else print("not tried: CMake is not on this computer")

    def pick(box, entry):
        user.SendMessageTimeoutW(box, 0x14E, entry, None, 2, 5000, None)  # CB_SETCURSEL
    run = Program(program, report, START_WINDOW_CHECK="100")
    window, field, boxes, buttons, said = run.controls()
    check("the start window knows the disc image", text(field) == str(disc), text(field))
    check("it has the seven settings and explains the wide race camera", len(boxes) == 7 and all(name in said() for name in ("Display", "Resolution", "Picture format", "VSync", "Controls", "Graphics", "Helper threads", "more of the road at the sides")), (len(boxes), said()))
    check("at first every setting is the one without an option", [text(box) for box in boxes] == ["Window", "As set in the F1 menu", "4:3", "As set in the F1 menu", "Controller or keyboard", "Automatic", "Off"], [text(box) for box in boxes])
    run.write(field, temp / "nothing.iso")
    run.press(buttons["Start the game"])
    check("an image that is not there is said, and the window stays", "no such file" in said() and run.process.poll() is None, said())
    run.write(field, temp / "support.zip")
    run.press(buttons["Start the game"])
    check("so is a file that is no disc image", "not a PlayStation 2 disc image" in said() and run.process.poll() is None, said())
    run.write(field, f'"{disc}"')  # as Explorer copies a path
    for box, entry in zip(boxes, (1, 3, 2, 2, 1, 2, 1)):
        pick(box, entry)
    picture(window)
    run.press(buttons["Show this window at every start"])
    run.press(buttons["Start the game"])
    chosen = "|--fullscreen|--scale|2|--vsync|off|--controls|racing-triggers|--api|vulkan|--helper-threads|on"
    code, data, _, _, options, out = run.end(False)
    check("every text of the start window fits into its place, messages included", "does not fit" not in out, out)
    check("the chosen settings reach the game", code == 0 and options.endswith(f"--disc|{disc}{chosen}|--wide-camera|--remember-picture"), (code, options, out))
    (beside / "keys.ini").write_text("# picture_format = 16:9\nlook = sharp\npicture_format = wide\n")  # as the game keeps it
    check("the program says how the window comes back", "hold Ctrl" in out and "--settings" in out, out)
    run = Program(program, report)
    code, data, _, _, options, out = run.end(False)
    check("switched off, the window stays away and the settings stay", code == 0 and options.endswith(f"--disc|{disc}{chosen}"), (code, options, out))
    run = Program(program, report, "--settings")
    window, field, boxes, buttons, said = run.controls()
    check("--settings shows it with the chosen settings", [text(box) for box in boxes] == ["Full screen", "2x", "Wide race camera: more road, nothing stretched", "Off: less delay", "Controller with the triggers as pedals", "Vulkan", "On: may be faster at 2x and more (new, on trial)"], [text(box) for box in boxes])
    pick(boxes[2], 0)
    run.press(buttons["Start the game"])
    code, data, _, _, options, out = run.end(False)
    check("back to 4:3 is handed on as well", code == 0 and options.endswith(f"--disc|{disc}{chosen}|--original-aspect|--remember-picture"), (code, options, out))
    (beside / "keys.ini").write_text("picture_format = 16:9\n")  # chosen in F1 since then
    run = Program(program, report, "--settings", START_WINDOW_CHECK="45")
    window, field, boxes, buttons, said = run.controls()
    check("the window shows what was chosen in F1", text(boxes[2]) == "16:9, stretched", text(boxes[2]))
    run.press(buttons["Quit"])
    run.process.wait(60)
    check("the test notices a text that is too long", "does not fit: " in run.out.read_text(errors="replace"), run.out.read_text(errors="replace"))
    before = (beside / "start.txt").read_bytes()
    check("closed without a start, nothing changes", run.process.wait(60) == 0 and (beside / "start.txt").read_bytes() == before)
    (beside / "start.txt").write_text("window = on\nresolution = --scale 64\nnothing known\nsounds = loud\n")
    code, data, _, _, options, out = Program(program, report).end()
    check("what a file of another version says and this one does not know is left out", code == 0 and options.endswith(f"--disc|{disc}"), (code, options, out))

    newer = temp / "Downloads"
    newer.mkdir()
    shutil.copy(built, newer / "Game-new.exe")
    code, data, _, _, _, out = Program(newer / "Game-new.exe", report).end()
    check("a newer program in another folder finds the files", code == 0 and data == str(beside), (code, data, out))
    moved = other / "Moved"
    home.rename(moved)
    code, data, _, _, _, out = Program(moved / "Game.exe", report).end()
    check("program and folder moved together still belong together", code == 0 and data == str(moved / NAME), (code, data, out))
    check("and the note follows", note.read_text(encoding="utf-8").strip() == str(moved / NAME))
    code, data, _, _, _, out = Program(newer / "Game-new.exe", report).end()
    check("so that the newer program finds them there", code == 0 and data == str(moved / NAME), (code, data, out))

    away = temp / ("launcher data" if WINE else "launcher's data")  # Mono, which Wine has for .NET, starts nothing from a folder with an apostrophe
    (away / "cache/portable/python").mkdir(parents=True)
    shutil.copy(os.environ["TEST_PYTHON"], away / "cache/portable/python/python.exe")
    for mode in ("--prepare", "--direct"):
        before = note.read_bytes()
        code, data, used, _, options, out = Program(program if program.exists() else moved / "Game.exe", report, "--disc", disc, "--data-dir", away, mode).end()
        check(f"--data-dir with {mode} works", code == 0 and data == str(away), (code, data, out))
        check(f"{mode} is passed on as it was", options and options.endswith(f"--data-dir|{away}|{mode}"), options)
        # the same folder, not the same text: TEMP may hold a short name such as RUNNER~1
        check(f"{mode} uses the usual temporary folder", used and os.path.samefile(used, tempfile.gettempdir()), (used, tempfile.gettempdir()))
        check(f"{mode} makes none of its own", not (away / "cache/temp").exists())
        check(f"{mode} leaves the note alone", note.read_bytes() == before, (before, note.read_bytes()))
        check(f"{mode} says nothing about the folder", "files are in" not in out, out)


def moving_parts(temp, other, report, disc, note, usual, built):
    """An installation of an older version, and moving it."""
    player(usual)
    old = tree(usual)
    (usual / "disc.txt").write_text(str(disc))
    alone = other / "Alone"
    alone.mkdir()
    shutil.copy(built, alone / "Game.exe")
    code, data, _, _, _, out = Program(alone / "Game.exe", report).end()
    now = tree(usual)
    check("an installation of an older version goes on without a question", code == 0 and data == str(usual) and all(now.get(k) == v for k, v in old.items()) and not note.exists(), (code, data, out))

    def moving(target, name, good=True, source=usual, message=None):
        before = tree(source)
        got = Program(alone / "Game.exe", report, "--move", target).end()
        check(name, (got[0] == 0) == good and (good or tree(source) == before) and (message is None or message in got[-1]), (got[0], got[-1]))
        return before
    full = other / "Full"
    full.mkdir()
    (full / "photo.jpg").write_text("not ours")
    moving(usual / "inner", "a folder inside the old one is refused", False, message="inside the other")
    moving(other / ("long" * 40), "a path that is too long is refused", False, message="too long")
    stranger, unplayed, loose = other / "Other game", other / "Only set up", other / "memcards"
    for file in (stranger / "OTHER.ps2", stranger / "keys.ini", unplayed / "cache/x", unplayed / "About this folder.txt", loose / "Mcd001.ps2"):
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text("Other Game Recomp\n\nEverything of the game" if file.suffix == ".txt" else "x")
    theirs = tree(stranger), tree(unplayed)
    for target, name in ((stranger, "the folder of another game"), (stranger / "states/deep", "a folder inside it"), (unplayed, "one of a game that was only set up")):
        moving(target, f"{name} is refused: deleted with it, this game's memory card would be gone", False, message="These are the files of another game")
    check("and nothing is left in them", (tree(stranger), tree(unplayed)) == theirs, (tree(stranger), tree(unplayed)))
    locked = temp / "locked"
    if not WINE:
        locked.mkdir()
        deny(locked, True)
        moving(locked / "x", "a folder that cannot be written to is refused", False, message="No files can be made")
        deny(locked, False)
        import msvcrt
        with (usual / "cache/setup/setup.lock").open("a+b") as handle:
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            got = Program(alone / "Game.exe", report, "--move", full).end()
            check("while the game runs nothing is moved", got[0] and "still running" in got[-1] and (usual / CARD).exists() and os.listdir(full) == ["photo.jpg"], (got[0], got[-1]))
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        (usual / "cache/setup/setup.lock").unlink()
    # Closing the start program takes the game along. But when Python in the middle ends, it lets go of the game, which goes on, and the lock is gone
    game = usual / "cache/setup/build/ps2run.exe"
    shutil.copy(os.environ["TEST_PYTHON"], game)
    before = tree(usual)
    run = Program(alone / "Game.exe", report, TEST_GAME=str(game))
    run.go()
    pids = [game.with_name("ps2run.exe.python"), game.with_name("ps2run.exe.pid")]
    end = time.monotonic() + 60
    while time.monotonic() < end and not (pids[1].is_file() and pids[1].read_text().strip()):
        time.sleep(0.1)
    ids = [int(f.read_text()) for f in pids]
    os.kill(ids[0], 9)
    run.dismiss()
    run.process.wait(60)
    time.sleep(0.5)
    got = Program(alone / "Game.exe", report, "--move", other / "During the game").end()
    check("while only the game itself still runs nothing is moved", got[0] and "still running" in got[-1] and (usual / CARD).exists() and not (other / "During the game").exists(), (got[0], got[-1]))
    os.kill(ids[1], 9)
    time.sleep(0.5)
    if not usual.exists():  # it was moved after all
        raise SystemExit("The running game was moved")
    for file in pids:
        file.unlink()
    check("and nothing is changed", all(tree(usual).get(k) == v for k, v in before.items() if k != "disc.txt"), set(tree(usual).items()) ^ set(before.items()))
    Program(alone / "Game.exe", report).end()
    for i in range(400 if WINE else 1500):
        (usual / "cache/setup" / f"{i}.o").write_bytes(bytes(9000))
    before = tree(usual)
    run = Program(alone / "Game.exe", report, "--move", alone / NAME)
    while run.process.poll() is None and "Moving the build tools" not in run.out.read_text(errors="replace"):
        time.sleep(0.01)
    run.process.kill()
    run.process.wait()
    check("a move is cut off in the middle", (alone / NAME / "unfinished move.txt").exists() and (alone / NAME / CARD).exists(), run.out.read_text(errors="replace"))
    check("the original is untouched", tree(usual) == before)
    code, data, _, _, _, out = Program(alone / "Game.exe", report).end()
    check("the next start uses the original, not the copy beside the program", code == 0 and data == str(usual), (code, data, out))
    moving(alone / NAME, "the same move then works")
    check("with everything in it", tree(alone / NAME) == before and not usual.exists(), set(tree(alone / NAME).items()) ^ set(before.items()))
    moving(usual, "and the way back too", source=alone / NAME)
    where = Program(alone / "Game.exe", report, "--where").end()[-1]
    check("--where lists the places", all(str(usual / name) in where for name in (CARD, "keys.ini", "states", "logs", "cache/portable", "cache/setup", "cache/temp")), where)
    before = moving(full, "the files move to another drive, into a folder of their own beside others")
    there = full / NAME
    check("all of them arrive unchanged", tree(there) == before, set(tree(there).items()) ^ set(before.items()))
    check("the old folder is gone, foreign files are not", not usual.exists() and (full / "photo.jpg").read_text() == "not ours", list(usual.parent.glob(NAME + "*")))
    code, data, _, _, _, out = Program(alone / "Game.exe", report).end()
    check("the next start uses the new folder", code == 0 and data == str(there), (code, data, out))
    before = moving(other / "Same drive", "the files move on the same drive", source=there)
    there = other / "Same drive"
    check("all of them arrive unchanged there too", tree(there) == before and not (full / NAME).exists(), set(tree(there).items()) ^ set(before.items()))

    run = Program(alone / "Game.exe", report, "--move")
    field, buttons, said = run.folder()
    check("the window for moving names both folders and suggests one beside the program", str(there) in said() and text(field) == str(alone / NAME), (text(field), said()))
    run.write(field, there)
    check("moving to the same place is refused", not enabled(buttons["Move the files"]) and "already there" in said(), said())
    run.write(field, stranger / "here")
    check("the window refuses another game's folder too", not enabled(buttons["Move the files"]) and "another game" in said(), said())
    run.write(field, loose)
    check("beside the loose memory cards of an emulator there is a place", enabled(buttons["Move the files"]) and str(loose / NAME) in said(), said())
    run.write(field, alone / NAME)
    before = tree(there)
    run.press(buttons["Move the files"])
    told = run.dismiss()
    code, *_, out = run.end()
    check("the files move with the window", code == 0 and tree(alone / NAME) == before and not there.exists() and str(alone / NAME) in told, (code, told, out))
    (alone / NAME / CARD).rename(alone / NAME / "old card.ps2")
    code, data, _, _, _, out = Program(alone / "Game.exe", report).end()
    check("a renamed memory card does not make the own folder a foreign one", code == 0 and data == str(alone / NAME), (code, data, out))
    (alone / NAME / CARD).unlink(missing_ok=True)
    about = alone / NAME / "About this folder.txt"
    ours = about.read_bytes()
    for content, own, name in ((None, True, "nor in a folder of a version that wrote no text yet: its name tells"), (b"Other Game Recomp\r\n", False, "but the title of another game counts before the name")):
        about.unlink() if content is None else about.write_bytes(content)
        code, *_, out = Program(alone / "Game.exe", report, "--where").end()
        place = alone / NAME if own else usual
        check(name, code == 0 and f"Everything       {place}" in out.splitlines() and ("Nothing is there yet" in out) != own, (code, out))
    about.write_bytes(ours)
    (alone / NAME / "old card.ps2").rename(alone / NAME / CARD)
    moving(usual, "and back to the usual place", source=alone / NAME)
    check("which needs no note", not note.exists() and (usual / CARD).exists())


def refusing(temp, other, report, disc, note, usual, built):
    """Folders in which the game cannot be set up."""
    alone = other / "Alone"
    alone.mkdir()
    shutil.copy(built, alone / "Game.exe")
    compiled(temp, alone / "Huge.exe", ("2560L << 20", "2560L << 40"))
    run = Program(alone / "Huge.exe", report)
    run.choose_disc(disc)
    field, buttons, said = run.folder()
    check("too little space: the usual place is suggested, but cannot be used", text(field) == str(usual) and not enabled(buttons["Use this folder"]) and "Too little space" in said(), (text(field), said()))
    run.press(buttons["Cancel"])
    run.process.wait(60)
    for reason, hint in (("The drive is full", True), ("The game could not be built", False)):
        away = alone / ("full" if hint else "broken")
        run = Program(alone / "Game.exe", report, TEST_REASON=reason)
        run.choose_disc(disc)
        field, buttons, said = run.folder()
        run.write(field, away)
        run.press(buttons["Use this folder"])
        told = run.dismiss()
        code, data, *_, out = run.end()
        check(f"a setup that fails says why: {reason}", code == 1 and data == str(away) and "The setup stopped: " + reason in told and str(away / "logs") in told, (code, data, told, out))
        check("and names the way to another drive" if hint else "and nothing about another drive", ("hold Shift" in told) == hint, told)
        shutil.rmtree(away)
        note.unlink()
    if not WINE:
        run = Program(alone / "Game.exe", report)
        run.choose_disc(disc)
        deny(alone, True)
        time.sleep(0.2)
        field, buttons, said = run.folder()
        shown = text(field)
        run.write(field, alone / "x")
        run.press(buttons["Use this folder"])
        check("a folder that cannot be written to is said and the window stays", "No files can be made" in said() and run.process.poll() is None, said())
        run.press(buttons["Cancel"])
        run.process.wait(60)
        run = Program(alone / "Game.exe", report)
        run.choose_disc(disc)
        field, buttons, said = run.folder()
        check("beside a program in such a folder the usual place is suggested", text(field) == str(usual), (text(field), shown))
        run.press(buttons["Use this folder"])
        code, data, _, _, _, out = run.end(False)
        check("and works", code == 0 and data == str(usual) and not note.exists(), (code, data, out))
        deny(alone, False)


def part():
    local = Path(os.environ["LOCALAPPDATA"])
    if list(local.glob(NAME + "*")):
        raise SystemExit(f"{local} already has files of this test")
    with tempfile.TemporaryDirectory(prefix="wrc", ignore_cleanup_errors=True) as temp:
        temp = Path(temp).resolve()
        (temp / "Report.cs").write_text(REPORT)
        os.environ["TEST_PYTHON"] = str(temp / "made-up.exe")
        subprocess.run([*CSC, "/nologo", f"/out:{temp / 'made-up.exe'}", str(temp / "Report.cs")], check=True)
        with zipfile.ZipFile(temp / "support.zip", "w") as archive:
            archive.writestr("portable.ps1", INSTALLER)
        compiled(temp, temp / "built.exe")
        other = Path(tempfile.mkdtemp(prefix="wrc", dir=os.environ["TEST_OTHER"]))
        print(f"{PART:8} temporary files on {temp.drive}, the other drive is {other.drive}", flush=True)
        try:
            {"first": first, "moving": moving_parts, "refusing": refusing}[PART](
                temp, other, temp / "report.txt", made_up_disc(temp / "my disc [USA].iso"), local / f"{NAME}.txt", local / NAME, temp / "built.exe")
        finally:
            for process in started:  # one that still waits for an answer
                if process.poll() is None:
                    process.kill()
                    process.wait()
            shutil.rmtree(other, ignore_errors=True)
            shutil.rmtree(local / NAME, ignore_errors=True)
            (local / f"{NAME}.txt").unlink(missing_ok=True)
    if not results or not all(results):
        sys.exit("The choice of the folder does not work as it should")


def main():
    if os.name != "nt":
        raise SystemExit("This test needs Windows")
    if PART:
        return part()
    drive, letter = None, None
    with tempfile.TemporaryDirectory(prefix="wrc", ignore_cleanup_errors=True) as temp:
        if not os.environ.get("TEST_OTHER"):
            # another drive: a real one if there is one, otherwise a letter for a folder; the program treats both the same
            letter = next((f"{c}:" for c in "DEZ" if Path(f"{c}:/").is_dir() and f"{c}:" != Path(temp).resolve().drive and os.access(f"{c}:/", os.W_OK)), None)
            if letter is None:
                letter = drive = next(f"{c}:" for c in "XYVW" if not Path(f"{c}:/").exists())
                subprocess.run(["subst", drive, temp], check=True)
            os.environ["TEST_OTHER"] = f"{letter}/"
        try:  # the parts have nothing in common, so they run at the same time
            runs = [(name, subprocess.Popen([sys.executable, "-B", __file__, name], stdin=subprocess.DEVNULL)) for name in PARTS]
            for name, run in runs:
                print(f"{name}: {'passed' if run.wait() == 0 else 'FAILED'}", flush=True)
        finally:
            if drive:
                subprocess.run(["subst", drive, "/d"], check=False)
    print(f"{time.monotonic() - begin:.0f} s")
    if any(run.returncode for _, run in runs):
        sys.exit("The choice of the folder does not work as it should")


if __name__ == "__main__":
    main()
