"""The game starts although the launcher left an input that Windows refuses to duplicate (WinError 50, "The request is not supported")."""
import ast
import contextlib
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
import desktop
import together

SHIPPED = ("backend.py", "build.py", "desktop.py", "disc.py", "game.py", "linux_tools.py", "together.py", "vu0.py")


def unnamed_inputs(files):
    """Starts that redirect or capture output and do not say what the input is."""
    found = []
    for file in files:
        for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and getattr(node.func.value, "id", "") == "subprocess"):
                continue
            names = {word.arg for word in node.keywords}
            redirects = node.func.attr == "check_output" or names & {"stdout", "stderr", "capture_output"}
            if redirects and not names & {"stdin", "input"}:
                found.append(f"{file.name}:{node.lineno}")
    return found


def with_stale_input(call):
    """Runs `call` with a standard input as a launcher without a console can leave it: a number that Windows refuses to duplicate (error 50)."""
    import _winapi
    import ctypes
    from ctypes import wintypes
    kernel = ctypes.WinDLL("kernel32")
    kernel.SetStdHandle.argtypes = [wintypes.DWORD, wintypes.HANDLE]
    kernel.GetStdHandle.argtypes = [wintypes.DWORD]
    kernel.GetStdHandle.restype = wintypes.HANDLE
    me = _winapi.GetCurrentProcess()
    for handle in range(4, 4000, 4):
        try:
            _winapi.CloseHandle(_winapi.DuplicateHandle(me, handle, me, 0, 1, _winapi.DUPLICATE_SAME_ACCESS))
        except OSError as error:
            if error.winerror == 50:
                break
    else:
        raise RuntimeError("this process has no such handle")
    before = kernel.GetStdHandle(0xFFFFFFF6)
    kernel.SetStdHandle(0xFFFFFFF6, handle)
    try:
        return call()
    finally:
        kernel.SetStdHandle(0xFFFFFFF6, before)


class Arguments(SimpleNamespace):
    def __getattr__(self, name):  # every option that a test does not name is off
        return None


class InputHandles(unittest.TestCase):
    def play(self, folder):
        """The start of the game with a small program of Windows in the game's place."""
        program = Path(os.environ["SystemRoot"]) / "System32/where.exe"
        with mock.patch.object(desktop, "runner_command", return_value=[str(program)]), mock.patch.object(desktop, "environment", return_value=dict(os.environ)), \
                contextlib.redirect_stdout(io.StringIO()):
            try:
                desktop.play(Arguments(data_dir=Path(folder), controls="classic"), Path(folder), {}, Path(folder) / "game.iso", "clang++")
            except RuntimeError:
                pass  # it ran and did not like its arguments

    @unittest.skipUnless(os.name == "nt", "needs Windows")
    def test_the_game_starts_with_an_unusable_input(self):
        with tempfile.TemporaryDirectory() as folder:
            with_stale_input(lambda: self.play(folder))
            self.assertEqual(len(list(Path(folder, "logs").glob("*.log"))), 1)

    @unittest.skipUnless(os.name == "nt", "needs Windows")
    def test_the_same_start_without_a_named_input_fails(self):
        run = subprocess.run

        def unnamed(*command, **options):
            options.pop("stdin")
            return run(*command, **options)
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(subprocess, "run", unnamed), self.assertRaises(OSError) as caught:
            with_stale_input(lambda: self.play(folder))
        self.assertEqual(caught.exception.winerror, 50)

    def test_a_part_of_the_setup_gets_an_empty_input(self):
        with tempfile.TemporaryFile() as output:
            together.run([sys.executable, "-c", "import sys; print(repr(sys.stdin.read()))"], stdout=output)
            output.seek(0)
            self.assertEqual(output.read().strip(), b"''")

    def test_every_start_names_its_input(self):
        self.assertEqual(unnamed_inputs(TOOLS / name for name in SHIPPED), [])


if __name__ == "__main__":
    unittest.main()
