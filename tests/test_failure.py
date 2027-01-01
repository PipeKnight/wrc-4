"""The end of a failed setup: the reason, the first error of the build and a program that was stopped, on the screen and in the log. No game data."""
import contextlib
import errno
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]
import desktop
import failure
from test_tools import sectors

NINJA = """-- Configuring done
FAILED: [code=1] CMakeFiles/ps2run.dir/host/window.cpp.o
/usr/bin/clang++ -Werror=return-type -c /src/host/window.cpp
/src/host/window.cpp:12:3: warning: unused
/src/host/window.cpp:20:7: error: no member named 'x' in 'Window'
/src/host/window.cpp:31:7: error: another one
ninja: build stopped: subcommand failed.
Stopped: cmake ended with code 1
""".splitlines(True)


class Failure(unittest.TestCase):
    def test_the_first_error_of_a_build(self):
        for said, first in ((NINJA, "/src/host/window.cpp:20:7: error: no member named 'x' in 'Window'"),
                            (["CMake Error at CMakeLists.txt:7 (message):\n", "\n", "  SDL2 is missing\n", "Stopped: cmake ended with code 1\n"], "CMake Error at CMakeLists.txt:7 (message): SDL2 is missing"),
                            (["Traceback (most recent call last):\n", "  File \"a.py\", line 1\n", "KeyError: 'entry'\n", "Stopped: python ended with code 1\n"], "KeyError: 'entry'"),
                            (["ninja: fatal: CreateProcess: Access is denied.\n"], "ninja: fatal: CreateProcess: Access is denied."),
                            (["progress 0.05 Compiling\n", "Stopped: cmake ended with code 1\n"], None), ([], None)):
            with self.subTest(first):
                self.assertEqual(failure.first_error(said), first)

    def test_the_last_lines(self):
        said = failure.lines(failure.BuildError("The game could not be built", NINJA))
        self.assertEqual(said, ["The setup stopped: The game could not be built", "The first error of the build: /src/host/window.cpp:20:7: error: no member named 'x' in 'Window'"])
        self.assertIn("memory runs out", failure.lines(failure.BuildError("x", ["Killed\n"]))[-1])
        self.assertEqual(failure.lines(KeyError("entry")), ["The setup stopped: KeyError 'entry'"])
        self.assertEqual(failure.lines(OSError(errno.ENOSPC, "No space left on device"))[-1], "The drive is full")
        long = failure.lines(RuntimeError(f"see {Path.home() / 'a'}\nand more" + "x" * 900))[0]
        self.assertTrue("~" in long and str(Path.home()) not in long and "\n" not in long and len(long) == 400)
        with mock.patch.object(failure.shutil, "disk_usage", return_value=types.SimpleNamespace(free=7 << 20)):
            self.assertIn("Only 7 MB are free", failure.lines(RuntimeError("x"), folder=ROOT)[-1])
            self.assertEqual(len(failure.lines(ValueError("a wrong disc"), folder=ROOT)), 1)

    def test_codes_of_windows(self):
        for code, words in ((5, "Windows refused"), (225, "virus scanner"), (4551, "Smart App Control"), (112, "drive is full"), (2, None)):
            error = OSError("x")
            with mock.patch.object(failure, "getattr", lambda e, name, default=None, code=code: code if name == "winerror" else default, create=True):
                said = failure.explain(error, "ps2run.exe")
            self.assertTrue(words in said if words else said is None, said)

    def test_a_program_that_may_not_start(self):
        with tempfile.TemporaryDirectory() as temp:
            file = Path(temp) / "ps2run"
            self.assertIsNone(failure.refused(file))  # not there
            self.assertIsNone(failure.refused(sys.executable))
            file.write_text("no program")
            self.assertIn("ps2run", failure.refused(file))
            if hasattr(os, "ST_NOEXEC"):
                with mock.patch.object(failure.os, "statvfs", return_value=types.SimpleNamespace(f_flag=os.ST_NOEXEC)):
                    self.assertIn("noexec", failure.refused(sys.executable))

    def failed(self, build, *more):
        """The whole setup, with a made-up disc and this script in the place of tools/build.py."""
        with tempfile.TemporaryDirectory(prefix="Jos\u00e9 \u0141 \u0416 ") as temp:
            temp = Path(temp)
            (temp / "disc.iso").write_bytes(b"".join(sectors()))
            code = ("import sys; from pathlib import Path; sys.path[:0] = [sys.argv.pop(1)]; import desktop, together\n"
                    "desktop.linux_tools.use = desktop.linux_tools.provide = lambda *a: None\n"
                    "slot = Path(sys.argv.pop(1)); desktop.slot_for = lambda *a: (slot, sys.executable)\nreal = together.started\n"
                    f"together.started = lambda command, **o: real([sys.executable, '-X', 'utf8', '-c', {build!r}, str(slot)], **o)\ndesktop.shutil.which = lambda name: None if name == 'nothing' else sys.executable\n"
                    "sys.argv[0] = 'desktop.py'\n" + "".join(more) + "\ntry: desktop.main()\nexcept Exception as error: pass\n")
            main = (ROOT / "tools/desktop.py").read_text(encoding="utf-8").split('if __name__ == "__main__":\n')[1]
            code = code.replace("\ntry: desktop.main()\nexcept Exception as error: pass\n", "\nfrom desktop import *\nimport failure\n" + "\n".join(line[4:] for line in main.splitlines()) + "\n")
            done = subprocess.run([sys.executable, "-X", "utf8", "-B", "-c", code, ROOT / "tools", temp / "setup/slot", "--prepare", "--disc", temp / "disc.iso", "--data-dir", temp, "--setup-dir", temp / "setup"],
                                  stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8")
            log, = (temp / "logs").glob("setup-*.log")
            return done.returncode, done.stdout.splitlines(), log.read_text(encoding="utf-8").splitlines()

    def test_the_setup_ends_with_the_first_compiler_error(self):
        code, said, log = self.failed(f"import sys; print({''.join(NINJA)!r}); sys.exit(1)")
        end = ["The setup stopped: The game could not be built", "The first error of the build: /src/host/window.cpp:20:7: error: no member named 'x' in 'Window'"]
        self.assertEqual((code, said[-2:], log[-2:]), (1, end, end))
        self.assertTrue(any(line.endswith(" ninja: build stopped: subcommand failed.") for line in log), log)  # behind its time

    def test_the_setup_says_that_the_game_is_gone_or_may_not_start(self):
        code, said, log = self.failed("pass")
        self.assertEqual(code, 1)
        self.assertIn("is gone. A virus scanner may have removed it", said[-1])
        self.assertEqual(said[-1], log[-1])
        code, said, log = self.failed(f"import sys; from pathlib import Path; f = Path(sys.argv[1]) / {desktop.RUNNER!r}; f.parent.mkdir(parents=True); f.write_text('no program')")
        self.assertEqual((code, said[-1]), (1, log[-1]))
        self.assertTrue(said[-1].startswith(failure.BEGIN) and Path(desktop.RUNNER).name in said[-1], said[-1])

    def test_a_fault_of_the_setup_itself_is_in_the_log(self):
        code, said, log = self.failed("pass", "def broken(*a): raise KeyError('entry')\ndesktop.failure.refused = broken; desktop.failure.lines = (lambda old: lambda e, *a: old(e))(desktop.failure.lines)\n"
                                      "together.started = lambda command, **o: real([sys.executable, '-c', 'import sys; from pathlib import Path; f = Path(sys.argv[1]); f.parent.mkdir(parents=True, exist_ok=True); f.write_text(\"x\")', str(slot / desktop.RUNNER)], **o)\n")
        self.assertEqual((code, said[-1], log[-1]), (1, "The setup stopped: KeyError 'entry'", "The setup stopped: KeyError 'entry'"))
        self.assertTrue(any(line.startswith("Traceback") for line in log))

    def test_both_entry_programs_look_for_the_same_words(self):
        for name in ("packaging/Launcher.cs", "packaging/AppRun"):
            self.assertIn(failure.BEGIN.strip(), (ROOT / name).read_text(encoding="utf-8"))

    @unittest.skipUnless(sys.platform == "linux", "the entry program of Linux")
    def test_without_a_terminal_the_window_shows_the_reason(self):
        with tempfile.TemporaryDirectory() as temp:
            temp = Path(temp)
            (temp / "support/tools").mkdir(parents=True), (temp / "bin").mkdir(), (temp / "data/logs").mkdir(parents=True)
            (temp / "AppRun").write_bytes((ROOT / "packaging/AppRun").read_bytes())
            (temp / "disc.iso").touch()
            (temp / "data/disc.txt").write_text(str(temp / "disc.iso"))
            (temp / "bin/zenity").write_text(f'#!/bin/sh\nprintf "%s\\n" "$@" > "{temp}/shown"\n')
            (temp / "bin/zenity").chmod(0o755)
            for text, wanted in (("The setup stopped: a reason\\nThe first error of the build: here\\n", "The setup stopped: a reason\nThe first error of the build: here"), ("nothing\\n", "could not be set up or started")):
                (temp / "support/tools/desktop.py").write_text(f"import os, pathlib, sys\npathlib.Path(os.environ['WRC4_DATA'], 'logs/setup-1.log').write_text('{text}')\nsys.exit(4)\n")
                code = subprocess.run(["sh", temp / "AppRun"], env=dict(os.environ, PATH=f"{temp}/bin:{os.environ['PATH']}", WRC4_DATA=str(temp / "data")),
                                      stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode
                self.assertEqual(code, 4)
                self.assertIn(wanted, (temp / "shown").read_text())

    def test_the_disk_image_is_opened_again(self):
        import package
        refuse = subprocess.CalledProcessError(1, "hdiutil")
        for answers, works in (([refuse, None], True), ([refuse] * 3, False)):
            with mock.patch.object(package, "run", side_effect=answers) as run, mock.patch.object(package.time, "sleep"), contextlib.redirect_stderr(io.StringIO()):
                if works:
                    package.attach("a.dmg", "mount")
                else:
                    self.assertRaises(subprocess.CalledProcessError, package.attach, "a.dmg", "mount")
                self.assertEqual(run.call_count, len(answers))


if __name__ == "__main__":
    unittest.main()
