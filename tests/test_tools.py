"""Checks of the disc reader and the player's options with made-up images. No game data."""
import argparse
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import types
import unittest
from unittest import mock
import zipfile
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import desktop
import disc
import tidy
import vu0
import vu1


def record(name, lba, size, flags=0):
    data = bytearray(33 + len(name) + (len(name) + 1) % 2)
    data[0], data[25], data[32] = len(data), flags, len(name)
    struct.pack_into("<I4xI", data, 2, lba, size)
    data[33:33 + len(name)] = name
    return bytes(data)


def sectors(serial=b"SCES_523.89", elf=b"\x7fELF" + bytes(100), gap=0):
    cnf = b"BOOT2 = cdrom0:\\" + serial + b";1\r\nVER = 1.01\r\nVMODE = PAL\r\n"
    volume = bytearray(2048)
    volume[:6] = b"\x01CD001"
    struct.pack_into("<I", volume, 80, 21 + gap)
    folder = record(b"\0", 18, 2048, 2) + record(b"\1", 18, 2048, 2) + record(b"SYSTEM.CNF;1", 19 + gap, len(cnf)) + record(serial + b";1", 20 + gap, len(elf))
    volume[156:156 + 34] = record(b"\0", 18, len(folder) if gap else 2048, 2)  # the real disc gives the size in bytes, not in whole sectors
    return [*[bytes(2048)] * 16, bytes(volume), bytes(2048), folder.ljust(2048, b"\0"), *[bytes(2048)] * gap, *(d.ljust(2048, b"\0") for d in (cnf, elf))]


class Discs(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="images [test] ")
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)

    def image(self, name, data, before=0, after=0):
        path = self.folder / name
        path.write_bytes(b"".join(b"\xAA" * before + s + b"\xBB" * after for s in data))
        return path

    def test_a_cut_image_is_refused_and_a_trimmed_one_is_not(self):
        whole = sectors()
        whole[18] = (whole[18].rstrip(b"\0") + record(b"FILM.DAT;1", 21, 5000)).ljust(2048, b"\0")
        whole += [b"\x01" * 2048] * 3
        for name, data, before, after in (("whole.iso", whole, 0, 0), ("whole.bin", whole, 24, 280), ("padded.iso", whole + [bytes(2048)] * 9, 0, 0)):
            source = disc.Disc(self.image(name, data, before, after))
            self.assertEqual(disc.identify(source)[0], "SCES-52389")
            source.file.close()
        for name, data, before, after in (("cut.iso", whole[:-1], 0, 0), ("cut.bin", whole[:-1], 24, 280), ("inside a sector.iso", [*whole[:-1], bytes(100)], 0, 0)):
            source = disc.Disc(self.image(name, data, before, after))
            with self.assertRaisesRegex(ValueError, "incomplete.*FILM.DAT"):
                disc.identify(source)
            source.file.close()

    def test_plain_and_raw_images_give_the_same_disc(self):
        plain = self.image("plain.iso", sectors())
        for name, before, after in (("mode2.bin", 24, 280), ("mode1.bin", 16, 288), ("sub.bin", 24, 376)):
            source = disc.Disc(self.image(name, sectors(), before, after))
            self.assertEqual(disc.identify(source)[:2], ("SCES-52389", "SCES_523.89"))
            info = disc.prepare(source, self.folder / name[:-4], source.file.name)
            self.assertEqual(Path(info["image"]).read_bytes(), plain.read_bytes())
            source.file.close()
        source = disc.Disc(self.image("late.iso", sectors(gap=3000)))  # behind the big data file, as on the real disc
        self.assertEqual(disc.identify(source)[0], next(iter(disc.EDITIONS)))
        source.file.close()
        source = disc.Disc(plain)
        self.assertEqual(disc.prepare(source, self.folder / "game", plain)["image"], str(plain.resolve()))
        source.file.close()

    def test_other_and_damaged_images_are_refused(self):
        other = disc.Disc(self.image("other.iso", sectors(b"SLES_000.01")))
        with self.assertRaisesRegex(ValueError, "found SLES-00001"):
            disc.identify(other)
        other.file.close()
        with self.assertRaisesRegex(ValueError, "not a disc image the setup can read"):
            disc.Disc(self.image("empty.iso", [bytes(2048)] * 20))
        short = disc.Disc(self.image("short.iso", sectors()[:20]))
        with self.assertRaisesRegex(ValueError, "incomplete"):
            disc.identify(short)
        short.file.close()


class Program(unittest.TestCase):
    def test_another_version_is_named_and_not_refused(self):
        self.assertRegex(disc.other_version(b"\x7fELF" + bytes(100), {"VER": "9.99"}), "is version 9.99, program [0-9a-f]{12}. The port was tested with")

    def test_the_first_vector_unit_block_is_found_at_any_address(self):
        load = bytes(4) + b"\0\0\0\x4a", bytes(4) + b"\0\1\7\x4a"
        code = bytes(range(256)) * 8, b"rest" * 14
        block = (code[0] + code[1]).ljust(vu0.SIZE, b"\0")
        digest = hashlib.sha256(block).hexdigest()
        with tempfile.TemporaryDirectory() as temp, mock.patch.dict(vu0.BLOCKS, {digest: ("A_0000", "B_0008")}):
            for before in (0, 24, 70000):  # the lone first code is a trap
                memory = load[0] + bytes(before) + load[0] + code[0] + load[1] + code[1] + bytes(99)
                self.assertEqual(vu0.find(memory), (digest, block))
            file, folder = Path(temp) / "memory.bin", Path(temp) / "vu0"
            file.write_bytes(memory)
            self.assertFalse(vu0.ready(folder))
            self.assertTrue(vu0.cut(file, folder) and vu0.ready(folder))
            for changed in (memory.replace(b"rest", b"Rest", 1), memory[:-160], b""):
                self.assertIsNone(vu0.find(changed))
    def test_second_unit_programs_are_cut_out_of_memory(self):
        """Every known start gets the program that stays, its own code behind it, and nothing else; changed code is not taken for a known one."""
        stays, own, whole = bytes(range(31)) * 8, b"program!" * 300, b"alone..." * 9
        def codes(start, code):
            out = b""
            for i in range(0, len(code), 2048):
                part = code[i:i + 2048]
                out += bytes(4) + struct.pack("<HBB", (start + i) // 8, len(part) // 8 & 255, 0x4A) + part
            return out
        memory = codes(0, b"other..." * 5) + codes(0, stays) + bytes(24) + codes(0xF8, own) + codes(0, whole)
        table = {vu1.digest(own): "F8 1F0", vu1.digest(whole): "8", "0" * 16: "F8"}
        with tempfile.TemporaryDirectory() as temp, mock.patch.dict(vu1.STARTS, table, clear=True), mock.patch.object(vu1, "FIRST", vu1.digest(stays)):
            image = (stays + own).ljust(vu1.SIZE, b"\0")
            self.assertEqual(vu1.programs(memory), {f"{vu1.digest(own)}_00F8.bin": image, f"{vu1.digest(own)}_01F0.bin": image,
                                                    f"{vu1.digest(whole)}_0008.bin": whole.ljust(vu1.SIZE, b"\0")})
            nothing = struct.pack("<II", 0x8000033C, 0x2FF)
            other = nothing * 3 + struct.pack("<II", 0x8000033C, 0x400002FF) + nothing * 6  # not in the list: its head, and the place behind its pause
            self.assertEqual(set(vu1.programs(memory + bytes(8) + codes(0xF8, other))) - set(vu1.programs(memory)), {f"{vu1.digest(other)}_00F8.bin", f"{vu1.digest(other)}_0120.bin"})
            file, folder = Path(temp) / "memory.bin", Path(temp) / "vu1"
            file.write_bytes(memory)
            self.assertEqual((vu1.cut(file, folder), len(list(folder.iterdir()))), (3, 3))
            self.assertEqual(len(vu1.programs(memory.replace(b"program!", b"Program!", 1))), 1)
            self.assertEqual((vu1.programs(memory[len(codes(0, b"other..." * 5)) + 300:]), vu1.programs(b"")), ({}, {}))
        for name, starts in vu1.STARTS.items():
            self.assertRegex(name, "^[0-9a-f]{16}$")
            self.assertFalse([s for s in starts.split() if int(s, 16) % 8 or int(s, 16) >= vu1.SIZE])


class Player(unittest.TestCase):
    def test_every_launcher_argument_is_known_to_both_entry_points(self):
        options = subprocess.check_output([sys.executable, "-B", ROOT / "tools/desktop.py", "--help"], text=True)
        windows = (ROOT / "packaging/Launcher.cs").read_text(encoding="utf-8")
        profile = json.loads((ROOT / "recomplauncher.json").read_text(encoding="utf-8"))
        lists = [profile["prepare"]["args"], profile["start"]["args"], *(c["args"] for s in profile["settings"] for c in s["choices"])]
        for flag in {a for args in lists for a in args if a.startswith("--")}:
            self.assertIn(flag, options)
            self.assertIn(flag, windows)

    def test_helper_threads_are_switched_together_and_only_when_asked(self):
        class Options(types.SimpleNamespace):
            __getattr__ = lambda self, name: None  # every option not named is off
        for choice, expected in (("on", {"1"}), ("off", {"0"}), (None, {None})):
            env = {k: v for k, v in os.environ.items() if k not in ("PS2_TILE_THREAD", "PS2_GPU_SUBMIT_THREAD")}
            with tempfile.TemporaryDirectory() as temp, mock.patch.object(desktop, "runner_command", return_value=[sys.executable, "-c", "pass"]), \
                    mock.patch.object(desktop, "environment", return_value=env), contextlib.redirect_stdout(io.StringIO()):
                desktop.play(Options(data_dir=Path(temp), controls="classic", helper_threads=choice), Path(temp), {}, Path(temp) / "game.iso", "clang++")
            self.assertEqual({env.get("PS2_TILE_THREAD"), env.get("PS2_GPU_SUBMIT_THREAD")}, expected)

    def test_every_choice_of_the_start_window_is_an_option(self):
        import shlex
        lists = re.findall(r"new StartWindow\.Setting\((.*?)\)[,);]", (ROOT / "packaging/Launcher.cs").read_text(encoding="utf-8"), re.S)
        self.assertEqual(len(lists), 7)
        for setting in lists:
            choices = [(c + "|").split("|")[:2] for c in re.findall(r'"([^"]*)"', setting)[2:]]
            self.assertEqual([options for _, options in choices].count(""), 1, setting)
            self.assertEqual(choices[0][1], "", "the first choice is the one of a new player")
            for name, options in choices:
                with mock.patch.object(sys, "argv", ["desktop.py", "--inspect-disc", "--disc", "nothing.iso", *shlex.split(options)]), contextlib.redirect_stderr(io.StringIO()) as said:
                    try:  # a wrong option ends with 2, a missing image does not
                        code = desktop.main()
                    except SystemExit as end:
                        code = end.code
                    except OSError:
                        code = 1
                self.assertNotEqual(code, 2, f"{name}: {said.getvalue()}")

    def test_icons_are_whole_and_alike(self):
        import icons
        png, ico, icns = ((ROOT / f"packaging/icon.{kind}").read_bytes() for kind in ("png", "ico", "icns"))
        self.assertEqual(icons.check(png, ico, icns)["png"], [512])
        self.assertIn("MIT", (ROOT / "packaging/ICON.md").read_text(encoding="utf-8"))
        other = icns.replace(icons.read_icns(icns)[0][1], icons.read_icns(icns)[0][1][:-1] + b"\0")
        for damaged in (icns[:-1], icns.replace(b"ic07", b"ic08"), other):
            with self.assertRaises(ValueError):
                icons.check(png, ico, damaged)

        def plain(size):  # a grey picture instead of the real one
            chunk = lambda kind, body: struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
            return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)) +
                    chunk(b"IDAT", zlib.compress((b"\0" + b"\x80" * 3 * size) * size)) + chunk(b"IEND", b""))
        with self.assertRaisesRegex(ValueError, "another picture"):
            icons.check(plain(512), ico, icns)

    def test_support_files_are_found_before_a_large_icon(self):
        import launcher_zip
        inner, outer = io.BytesIO(), io.BytesIO()
        with zipfile.ZipFile(inner, "w") as archive:
            archive.writestr("CMakeLists.txt", "inner")
        with zipfile.ZipFile(outer, "w") as archive:
            archive.writestr("VERSION", "1")
            archive.writestr("runtime.zip", inner.getvalue())
        with tempfile.TemporaryDirectory() as temp:
            program = Path(temp) / "program.exe"
            program.write_bytes(b"MZ" + bytes(5000) + outer.getvalue() + (ROOT / "packaging/icon.ico").read_bytes() + bytes(500))
            with launcher_zip.open_zip(program) as archive:
                self.assertEqual(archive.namelist(), ["VERSION", "runtime.zip"])
                self.assertEqual(archive.read("runtime.zip"), inner.getvalue())

    def test_programs_that_cannot_be_prepared_do_not_stop_the_setup(self):
        with tempfile.TemporaryDirectory() as temp:
            for command in ([str(Path(temp) / "missing")], [sys.executable, "-c", "raise SystemExit(3)"]):
                (Path(temp) / "vu").mkdir(exist_ok=True)
                (Path(temp) / "vu/half.so").write_text("half")
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    self.assertFalse(desktop.prepare_programs(Path(temp), command, "clang++"))
                self.assertIn("The setup goes on", out.getvalue())
                self.assertEqual(list((Path(temp) / "vu").iterdir()), [])

    def test_options_alone_take_the_disc_of_the_last_time(self):
        with tempfile.TemporaryDirectory(prefix="data [test] ") as temp:
            data, image = Path(temp), Path(temp) / "other game.iso"
            image.write_bytes(b"".join(sectors(b"SLES_000.01")))
            start = lambda *more: subprocess.run([sys.executable, "-B", ROOT / "tools/desktop.py", "--data-dir", data, "--scale", "1", *more], capture_output=True, text=True)
            self.assertIn("no disc image known yet", start("--prepare").stderr)
            (data / "disc.txt").write_text(f"{image}\n")
            self.assertIn("found SLES-00001", start("--prepare").stderr)
            self.assertIn("no disc image known yet", start("--inspect-disc").stderr)
            image.unlink()
            self.assertIn("no disc image known yet", start("--prepare").stderr)

    def test_a_card_that_cannot_be_prepared_does_not_stop_the_setup(self):
        with tempfile.TemporaryDirectory() as temp:
            for command in ([str(Path(temp) / "missing")], [sys.executable, "-c", "raise SystemExit(3)"], [sys.executable, "-c", "print('no card')"]):
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    desktop.warm_card(Path(temp), command, "clang++")
                self.assertIn("was not prepared", out.getvalue())
            lines = ["[cpu] Some Processor: 8 logical processors", "[gpu] Some Card (1.2.3) on Direct3D 12", "[ee] stopped after 2 frames, 5 cycles"]
            with contextlib.redirect_stdout(io.StringIO()) as out:
                desktop.warm_card(Path(temp), [sys.executable, "-c", f"print({chr(10).join(lines)!r})"], "clang++")
            for line in ("Processor: Some Processor: 8 logical processors", "Graphics card: Some Card (1.2.3) on Direct3D 12", "Graphics card ready"):
                self.assertIn(line, out.getvalue().splitlines())

    def test_the_setup_prepares_every_resolution(self):
        with tempfile.TemporaryDirectory() as temp, contextlib.redirect_stdout(io.StringIO()):
            desktop.warm_card(Path(temp), [sys.executable, "-c", "import os;print('all', os.environ.get('PS2_PREWARM_STANDARD'))"], "clang++")
            self.assertIn("all 1", (Path(temp) / "warm-card.log").read_text())

    def test_every_part_of_the_build_shows_progress(self):
        """Also the small translator, and a build that has only a few steps left after an interruption."""
        with contextlib.redirect_stdout(io.StringIO()) as said:
            desktop.follow(["[0/2] Re-checking\n", "[1/2] Building CXX object a.o\n", "[2/2] Linking eerecomp\n", "The translator is done\n", "[1/300] b\n", "[6/300] b\n",
                            "[300/300] b\n"], 0.04, 0.25)
            desktop.follow(["The translator is done\n", "[1/4] b\n", "a warning\n", "[4/4] b\n"], 0.64, 0.07)
        self.assertEqual(said.getvalue().splitlines(), [
            "[0/2] Re-checking", "progress 0.04 Building the translator, 1 of 2", "progress 0.04 Building the translator, 2 of 2", "The translator is done",
            "progress 0.04 Compiling the runner, 6 of 300", "progress 0.29 Compiling the runner, 300 of 300",
            "The translator is done", "progress 0.66 Compiling the runner, 1 of 4", "a warning", "progress 0.71 Compiling the runner, 4 of 4"])
        self.assertIn('print("The translator is done", flush=True)', (ROOT / "tools/build.py").read_text())  # held back, it would come after the last step

    def test_the_translation_of_the_unpacked_game_is_counted(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "work-19b/src"
            source.mkdir(parents=True)
            for name in ("a.cpp", "b.cpp", "c.cpp", "a.o", "a.hpp"):
                (source / name).write_text("")
            (Path(temp) / ("1a2c-19a" + desktop.LIB)).write_text("")  # .dll on Windows
            self.assertEqual(desktop.translated(Path(temp)), (1, 1, 3))  # libraries, files compiled, files

    def test_the_unseen_race_shows_how_far_it_is(self):
        """A stand-in for the runner writes pictures and compiles two programs."""
        runner = """if True:
            import pathlib, shutil, sys, time
            frames, work = sys.argv[sys.argv.index("--frames") + 1], pathlib.Path(sys.argv[1]) / "vu/work-1/src"
            if frames == "1":
                print("[ee-live +0.0s] loaded 3 translated code windows from 3 files")
                print("[vu-live +0.0s] loaded 2 compiled vector programs from 1 files in vu")
            else:
                pictures = pathlib.Path(sys.argv[sys.argv.index("--frames-dir") + 1])
                for number in (100, 200):
                    (pictures / f"frame_{number:05d}.ppm").write_text("")
                time.sleep(2.2)
                work.mkdir(parents=True)
                (work / "vu1_000.cpp").write_text("static void x_s(Vu0Regs &r, std::uint8_t *mem) {\\n}\\nvoid vu1_x(Vu0Regs &r, std::uint8_t *mem) {\\n}\\n" * 2)
                (work / "vu1_000.o").write_text("")
                time.sleep(2.2)
                shutil.rmtree(work.parent)
                print("[vu-live +9.1s] 2 new vector programs compiled in 9.0 s (2 with jump targets; generate 0.4, compile 8.1, link 0.5), switched in", flush=True)
                time.sleep(1.2)
            print(f"[ee] stopped after {frames} frames, 5 cycles: frame limit reached")
            """
        with tempfile.TemporaryDirectory() as temp, contextlib.redirect_stdout(io.StringIO()) as said, mock.patch.object(desktop, "QUIET", 0), \
                mock.patch.object(desktop, "ROUTES", {"prepare": 400}):
            desktop.warm(Path(temp), [sys.executable, "-c", runner, temp], "clang++")
        self.assertEqual([line for line in said.getvalue().splitlines() if "unseen" in line],
                         ["progress 0.85 Playing the start of a race unseen, picture 200 of 400",
                          "progress 0.85 Playing the start of a race unseen, picture 200 of 400, 2 more vector programs compiled"])
        self.assertIn("2 more vector programs ready", said.getvalue())

    def test_a_program_that_never_ends_is_stopped(self):
        with tempfile.TemporaryFile() as log, self.assertRaises(subprocess.TimeoutExpired):
            desktop.watch([sys.executable, "-c", "import time; time.sleep(60)"], None, log, lambda: None, timeout=1)

    def watched(self, sign, looks):
        """How many seconds a made-up program lasts under desktop.watch(): sign(second) is what look() sees, `looks` when it ends by itself. The clock jumps as if the computer slept."""
        now = [0]

        class Part:
            def wait(self, seconds):
                now[0] += 1
                if now[0] >= looks:
                    return 0
                raise subprocess.TimeoutExpired("game", seconds)
        with tempfile.TemporaryFile() as log, mock.patch.object(desktop.together, "started", lambda *_, **__: contextlib.nullcontext(Part())), \
                mock.patch.object(desktop.time, "monotonic", lambda: now[0] * 1e5):
            try:
                desktop.watch(["game"], None, log, lambda: sign(now[0], log))
                return now[0], "ready"
            except subprocess.TimeoutExpired:
                return now[0], "stopped"

    def test_only_an_hour_without_a_sign_of_life_ends_a_step(self):
        def line(second, log):
            if second % 3000 == 0:
                log.write(b"a line\n")
                log.flush()
        self.assertEqual(self.watched(lambda second, log: second // 100, 30000), (30000, "ready"))  # a picture every 100 seconds, for more than eight hours
        self.assertEqual(self.watched(line, 30000), (30000, "ready"))  # only the log moves
        self.assertEqual(self.watched(lambda second, log: min(second, 5000) // 100, 30000), (5000 + 3600, "stopped"))  # the last news came in second 5000

    def test_a_slow_translation_is_not_ended(self):
        """More than three hours, a file every 1000 seconds; then one that stands still."""
        for still, looks in ((False, 24000), (True, 2000 + 7200)):
            now = [0]

            def poll():
                now[0] += 1
                return 1 if now[0] >= 24000 else None  # it ends with an error, so nothing after the translation is tried here
            game = mock.Mock(poll=poll, returncode=1)
            with tempfile.TemporaryDirectory() as temp, contextlib.redirect_stdout(io.StringIO()), mock.patch.object(desktop.time, "sleep"), \
                    mock.patch.object(desktop, "environment", return_value={}), mock.patch.object(desktop.time, "monotonic", lambda: now[0] * 1e5), \
                    mock.patch.object(desktop, "translated", lambda _: (0, min(now[0], 2000 if still else 10 ** 9) // 2000, 100)), \
                    mock.patch.object(desktop.together, "started", lambda *_, **__: contextlib.nullcontext(game)):
                with self.assertRaisesRegex(RuntimeError, "stood still for an hour" if still else "could not be translated"):
                    desktop.unpack(Path(temp), ["game"], "clang++", 1)
            self.assertAlmostEqual(now[0], looks, delta=2)

    def test_a_second_start_waits_for_a_setup_but_not_for_a_game(self):
        """The first one is another process that holds the real lock."""
        holder = (f"import sys, time; sys.path.insert(0, {str(ROOT / 'tools')!r}); import desktop, pathlib\n"
                  "with desktop.locked(pathlib.Path(sys.argv[1])) as playing:\n if sys.argv[2] == 'game': playing()\n print('up', flush=True); time.sleep(float(sys.argv[3]))")
        with tempfile.TemporaryDirectory() as temp:
            data, image = Path(temp), Path(temp) / "disc.iso"
            image.write_bytes(b"".join(sectors(b"SLES_000.01")))
            folder = data / "cache/setup"
            start = [sys.executable, "-B", ROOT / "tools/desktop.py", "--data-dir", data, "--disc", image]
            for what, seconds in (("game", 60), ("setup", 3)):
                with subprocess.Popen([sys.executable, "-B", "-c", holder, folder, what, str(seconds)], stdout=subprocess.PIPE, stdin=subprocess.DEVNULL) as first:
                    self.assertEqual(first.stdout.readline().strip(), b"up")
                    begun = time.monotonic()
                    try:
                        second = subprocess.run([*start, "--direct"], capture_output=True, text=True, timeout=50)
                        if what == "game":
                            self.assertEqual(second.returncode, 3)
                            self.assertIn("The game is already running. Close it before you start it again.", second.stderr)
                            self.assertLess(time.monotonic() - begun, 20)
                            self.assertEqual(subprocess.run([*start, "--prepare"], capture_output=True, timeout=50).returncode, 3)
                            self.assertIsNone(first.poll())
                        else:  # it waited, went on and found the wrong disc
                            self.assertIn("Waiting until another setup of this game has finished", second.stdout)
                            self.assertIn("found SLES-00001", second.stderr)
                            self.assertEqual(second.returncode, 1)
                    finally:
                        first.kill()  # as after a crash: the lock is free again, whatever the note says
                self.assertIn("found SLES-00001", subprocess.run([*start, "--direct"], capture_output=True, text=True, timeout=50).stderr)
            self.assertFalse((folder / "holder.txt").exists())

    def test_no_part_of_the_setup_outlives_it(self):
        part = "import subprocess,sys,time;subprocess.Popen([sys.executable,'-c','import time;time.sleep(60)'],start_new_session=True);print('up',flush=True);time.sleep(60)"
        setup = f"import sys;sys.path.insert(0,{str(ROOT / 'tools')!r});import together;together.run([sys.executable,'-c',{part!r}])"
        with subprocess.Popen([sys.executable, "-c", setup], stdout=subprocess.PIPE, stdin=subprocess.DEVNULL) as process:
            self.assertEqual(process.stdout.readline().strip(), b"up")
            process.kill()  # nothing in the setup can answer to this
            start = time.monotonic()
            process.stdout.read()  # ends when the last program that holds the pipe is gone
            self.assertLess(time.monotonic() - start, 20)
        setup = f"import sys;sys.path.insert(0,{str(ROOT / 'tools')!r});import together\nwith together.started([sys.executable,'-c','raise SystemExit(5)']) as p: p.wait()\nsys.exit(p.returncode+2)"
        self.assertEqual(subprocess.run([sys.executable, "-c", setup]).returncode, 7)

    @unittest.skipUnless(os.name == "nt", "Linux and macOS end only the parts of the setup")
    def test_an_editor_opened_after_a_setup_stays_open(self):
        for free in (False, True):
            code = (f"import subprocess,sys;sys.path.insert(0,{str(ROOT / 'tools')!r});import together\ntogether.run([sys.executable,'-c','pass'])\n"
                    + "together.let_go()\n" * free + "print(subprocess.Popen([sys.executable,'-c','import time;time.sleep(4);print(1)']).pid,flush=True)")
            with self.subTest(free=free):  # the editor writes a line when nobody ends it
                said = subprocess.run([sys.executable, "-c", code], stdin=subprocess.DEVNULL, capture_output=True, text=True).stdout.split()
                self.assertEqual(said[1:], ["1"] if free else [])

    def test_a_part_that_ends_by_the_broken_pipe_leaves_nothing_either(self):
        part = ("import subprocess,sys,time;subprocess.Popen([sys.executable,'-c','import time;time.sleep(60)'],start_new_session=True,stdout=subprocess.DEVNULL)\n"
                "while True: print('line',flush=True);time.sleep(0.01)")  # as Ninja with a compiler of its own process group
        setup = (f"import subprocess,sys;sys.path.insert(0,{str(ROOT / 'tools')!r});import together\n"
                 f"with together.started([sys.executable,'-c',{part!r}],stdout=subprocess.PIPE) as p:\n for line in p.stdout: print('up',flush=True)")
        with subprocess.Popen([sys.executable, "-c", setup], stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL) as process:
            self.assertEqual(process.stdout.readline().strip(), b"up")
            process.kill()
            start = time.monotonic()
            process.stderr.read()  # ends when the last program that holds the pipe is gone
            self.assertLess(time.monotonic() - start, 20)

    def test_the_package_takes_sources_and_misses_no_include(self):
        import package
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder)
            (source / "runtime").mkdir()
            (source / "tests").mkdir()
            for name, content in (("CMakeLists.txt", ""), ("LICENSE", ""), ("README.md", ""), ("runtime/a.cpp", '#include "b.h"\n#include "far.h"\n'), ("runtime/b.h", ""),
                                  ("runtime/NOTICE", ""), ("runtime/notes.txt", ""), ("tests/check.py", "")):
                (source / name).write_text(content)
            names = [f.relative_to(source).as_posix() for f in package.runtime_files(source)]
            self.assertEqual(names, ["CMakeLists.txt", "LICENSE", "runtime/NOTICE", "runtime/a.cpp", "runtime/b.h"])
            self.assertFalse(any(map(package.wanted, ("tests/check.py", "runtime/../a.cpp", "other/a.cpp", "a.cpp"))))
            (source / "runtime/c.hpp").write_text('#include "table.tab"\n')
            (source / "runtime/table.tab").write_text("")
            with self.assertRaisesRegex(RuntimeError, "runtime/table.tab"):
                package.runtime_files(source)

    def test_packaged_scripts_start_with_the_portable_python(self):
        """The Python that Windows players get does not look for modules beside a script; -I does the same here."""
        import package
        scripts = [name for name in package.TOOLS if name.endswith(".py")]
        self.assertIn("tools/build.py", scripts)
        for name in scripts:
            with self.subTest(name):
                result = subprocess.run([sys.executable, "-I", "-B", ROOT / name, "--help"], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_the_builds_own_files_go_only_if_the_game_runs_without_them(self):
        with tempfile.TemporaryDirectory() as temp:
            slot, revision = Path(temp), "0123456789abcdef"
            built = [slot / n for n in ("generated/a.cpp", "src/runtime/a.cpp", "src-0123456789ab/a.cpp", "build/CMakeFiles/a.o", "build/libps2game.a", "build/.ninja_deps")]
            stay = [slot / n for n in (desktop.RUNNER, "build/SDL2.dll", "build/shaders-dx12/a.bin", "build/mine.cpp", "src-ffff/mine.txt", "vu/a.dll", "game/SCES_523.89")]
            for file in (*built, *stay):
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text(file.name)

            def cut():
                raise KeyboardInterrupt  # ended by force in the middle

            def full():
                raise OSError("no space")
            for runs, after in ((lambda: False, built), (full, built), (cut, []), (lambda: not any(f.exists() for f in built), [])):
                with contextlib.suppress(KeyboardInterrupt):
                    self.assertEqual(tidy.build_files(slot, revision, runs), not after)
                self.assertEqual([f for f in built if f.exists()], after)
                self.assertEqual([f for f in stay if not f.exists() or f.read_text() != f.name], [])
            self.assertFalse((slot / "spare").exists() or (slot / "spent").exists())

    def test_only_downloaded_parts_of_the_tools_go(self):
        lines = [line.split("\t") for line in tidy.LIST.read_text().splitlines()]
        names = [line[1] for line in lines if line[0] == "part"]
        self.assertTrue({"cmake", "ninja", "llvm-mingw/bin/clangd.exe", "llvm-mingw/i686-w64-mingw32"} <= set(names))
        for needed in ("clang++.exe", "clang-23.exe", "ld.lld.exe", "libLLVM-23.dll", "libclang-cpp.dll", "x86_64-w64-mingw32-clang++.exe"):
            self.assertNotIn("llvm-mingw/bin/" + needed, names)
        self.assertFalse([n for n in names if "x86_64" in n or "*" in n or ".." in n or n.startswith("/")])

        def tree(root):
            files = {"llvm-mingw/bin/clang++.exe": "keep", "llvm-mingw/bin/clangd.exe": "tool", "llvm-mingw/bin/mine.exe": "keep", "llvm-mingw/python/a.py": "tool", "cmake/bin/cmake.exe": "tool",
                     "cmake/share/a.txt": "tool", "ninja/ninja.exe": "tool", "python/python.exe": "keep"}
            for name, text in files.items():
                (root / "portable" / name).parent.mkdir(parents=True, exist_ok=True)
                (root / "portable" / name).write_text(text)
            for name in ("llvm-mingw", "cmake", "ninja"):
                (root / "portable" / name / ".installed").write_text(name[0] * 64 + "\r\n")
            (root / "downloads").mkdir()
            (root / "downloads/a.zip").write_text("tool")
            return files
        with tempfile.TemporaryDirectory() as temp:
            made = Path(temp) / "list.txt"
            made.write_text("\n".join(["tool\tllvm-mingw\t" + "l" * 64, "part\tllvm-mingw/bin/clangd.exe\t4", "part\tllvm-mingw/python\t1\t" + tidy.listing([("a.py", 4)]),
                                       "tool\tcmake\t" + "c" * 64, "part\tcmake\t2\t" + tidy.listing([("bin/cmake.exe", 4), ("share/a.txt", 4)]),
                                       "tool\tninja\t" + "n" * 64, "part\tninja\t1\t" + tidy.listing([("ninja.exe", 4)]), "download\ta.zip\t4"]) + "\n")

            def go(name, change):
                root = Path(temp) / name
                files = tree(root)
                change(root)
                with mock.patch.object(tidy, "LIST", made):
                    tidy.tools(root / "portable", root / "downloads")
                self.assertFalse((root / "portable/.tidy").exists())
                self.assertEqual([n for n, t in files.items() if t == "keep" and not (root / "portable" / n).exists()], [])
                return root, {n for n, t in files.items() if t == "tool" and (root / "portable" / n).exists()}
            root, left = go("plain", lambda root: None)
            self.assertEqual(left, set())
            self.assertTrue((root / "portable/tidied.txt").is_file() and not (root / "downloads").exists())
            # one file of the player in a folder keeps the folder; another version of a tool is left alone; so is a download of another size
            root, left = go("mine", lambda root: ((root / "portable/cmake/share/mine.txt").write_text("x"), (root / "portable/llvm-mingw/python/mine.py").write_text("x"),
                                                  (root / "portable/ninja/.installed").write_text("other"), (root / "downloads/a.zip").write_text("longer")))
            self.assertEqual(left, {"llvm-mingw/python/a.py", "cmake/bin/cmake.exe", "cmake/share/a.txt", "ninja/ninja.exe"})
            self.assertTrue((root / "downloads/a.zip").exists() and (root / "portable/cmake/share/mine.txt").exists() and not (root / "portable/tidied.txt").exists())

    def test_a_package_is_compared_with_what_it_was_made_from(self):
        import package
        with tempfile.TemporaryDirectory() as temp:
            one, two = Path(temp) / "one", Path(temp) / "two"
            for folder in (one, two):
                (folder / "usr/share").mkdir(parents=True)
                for name in ("AppRun", "usr/share/a.txt", "usr/share/b.txt"):
                    (folder / name).write_text(name)
                if os.name != "nt":  # Windows asks for a special right to make a link
                    (folder / "link").symlink_to("usr/share/a.txt")
            self.assertEqual(package.different(one, two), [])
            (one / "usr/share/b.txt").write_text("other")
            (two / "usr/more").write_text("")
            expected = ["usr/more", "usr/share/b.txt"]
            if os.name != "nt":
                (one / "link").unlink()
                (one / "link").write_text("AppRun")  # a file in the place of a link
                (two / "AppRun").chmod(0o755)
                expected = ["AppRun", "link", *expected]
            self.assertEqual(package.different(one, two), expected)

    def test_a_finished_setup_is_cleaned_once_and_asks_for_the_tools_only_to_compile(self):
        """setup() with a made-up build: ready at once, cleaned once, a deleted copy of a raw image made again, and only a changed game needs the tools."""
        with tempfile.TemporaryDirectory() as temp, contextlib.redirect_stdout(io.StringIO()) as said:
            temp = Path(temp).resolve()
            (temp / "disc.bin").write_bytes(b"".join(bytes(24) + data + bytes(280) for data in sectors()))
            slot = temp / "setup/slot"
            (slot / "build").mkdir(parents=True)
            (slot / desktop.RUNNER).write_text("game")
            (slot / "build/build.ninja").write_text("old")
            (slot / "tmplz5xp7ww").mkdir()  # of a clean-up that was ended by force
            (slot / "tmplz5xp7ww/misses.txt").write_text("")
            (slot / "ready.json").write_text(json.dumps({desktop.RUNNER: desktop.digest(slot / desktop.RUNNER)}))
            args = argparse.Namespace(disc=temp / "disc.bin", data_dir=temp, setup_dir=temp / "setup", direct=False, jobs=1, cpu="auto", api="software")
            with mock.patch.object(desktop, "slot_for", lambda *a: (slot, sys.executable)), mock.patch.object(desktop.linux_tools, "use", lambda *a: None), mock.patch.object(desktop, "starts", return_value=True) as starts, \
                    mock.patch.dict(os.environ, {"WRC4_TOOLS": "tidied"}):
                image = desktop.setup(args)[2]
                self.assertEqual(image.read_bytes(), b"".join(sectors()))
                self.assertFalse((slot / "build/build.ninja").exists())
                self.assertEqual(list(slot.glob("tmp*")), [])
                desktop.setup(args)
                self.assertEqual(starts.call_count, 1)
                image.unlink()
                args.direct = True
                self.assertRaisesRegex(RuntimeError, "run --prepare", desktop.setup, args)
                args.direct = False
                desktop.setup(args)
                self.assertTrue(image.is_file())
                (slot / desktop.RUNNER).write_text("changed")
                self.assertRaises(desktop.ToolsGone, desktop.setup, args)
                (temp / "logs").mkdir(exist_ok=True)
                with self.assertRaises(desktop.ToolsGone), desktop.Log(temp / "logs/setup-1.log"):
                    desktop.setup(args)
                self.assertFalse((temp / "logs/setup-1.log").exists())
            self.assertEqual(said.getvalue().count("Deleting what only the setup needed"), 1)

    def test_a_finished_build_moves_with_its_compiler(self):
        said = "clang version {}\nTarget: x86_64-w64-windows-gnu\nInstalledDir: {}/bin\nConfiguration file: {}/bin/x86_64-w64-windows-gnu.cfg\n"

        def slot(number, folder):
            with mock.patch.object(desktop.shutil, "which", return_value=folder + "/bin/clang++"), \
                    mock.patch.object(desktop.subprocess, "check_output", return_value=said.format(number, folder, folder).replace("\n", "\r\n").encode()):
                return desktop.slot_for(Path("base"), b"made up")[0]
        self.assertEqual(slot("23.1.1", "C:/old place"), slot("23.1.1", "D:/new place"))
        self.assertNotEqual(slot("23.1.1", "C:/old place"), slot("23.1.2", "C:/old place"))

    def test_an_interrupted_build_goes_on_with_another_cmake(self):
        import build
        with tempfile.TemporaryDirectory(prefix="build [2] ") as temp:
            temp = Path(temp).resolve()
            folder, source, old, now = temp / "build", temp / "src", temp / "old/cmake", temp / "now/cmake"
            for file in (old, now):
                file.parent.mkdir()
                file.write_text("")

            def left(used, made_from=source, names=("CMakeCache.txt", "a.obj", "build.ninja")):
                shutil.rmtree(folder, ignore_errors=True)
                folder.mkdir()
                for name in names:
                    (folder / name).write_text(f"CMAKE_COMMAND:INTERNAL={used.as_posix()}\nCMAKE_HOME_DIRECTORY:INTERNAL={made_from.as_posix()}\n")
                with mock.patch.object(build.shutil, "which", return_value=str(now)):
                    build.forget_old_places(folder, source)
                return sorted(f.name for f in folder.iterdir()) if folder.exists() else None
            whole = ["CMakeCache.txt", "a.obj", "build.ninja"]
            self.assertEqual(left(now), whole)
            self.assertEqual(left(now.parent / "../now/cmake"), whole)  # another name for the same file
            self.assertEqual(left(old), ["a.obj"])  # still there, but not the one that runs now
            old.unlink()
            self.assertEqual(left(old), ["a.obj"])
            self.assertEqual(left(now, names=whole[:2]), ["a.obj"])  # a compiler check that failed
            self.assertEqual(left(now, names=whole[1:]), ["a.obj", "build.ninja"])
            self.assertIsNone(left(now, temp / "another"))
            build.forget_old_places(folder, source)  # nothing there yet

    def test_little_memory_means_fewer_compile_jobs(self):
        real = desktop.available_memory, desktop.os.cpu_count
        try:
            desktop.os.cpu_count = lambda: 16
            for free, jobs in ((None, 6), (12 << 30, 6), (2 << 30, 4), (100 << 20, 1)):
                desktop.available_memory = lambda: free
                self.assertEqual(desktop.compile_jobs(), jobs)
        finally:
            desktop.available_memory, desktop.os.cpu_count = real

    def test_a_failed_setup_leaves_a_log(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "logs/setup.log"
            with contextlib.redirect_stdout(io.StringIO()) as out, self.assertRaises(RuntimeError):
                with desktop.Log(path):
                    print("a step")
                    raise RuntimeError("a reason")
            text = path.read_text(encoding="utf-8")
            self.assertTrue("a step" in text and "The setup stopped: a reason" in text and str(path) in out.getvalue(), text)
            self.assertRegex(text, r"(?m)^  0:0\d a step$")
            self.assertRegex(text, r"(?m)^Failed after  0:0\d\nThe setup stopped: a reason$")  # what follows the reason is shown to the player
            self.assertEqual(out.getvalue().splitlines()[0], "a step")  # the times stand only in the file
            with contextlib.redirect_stdout(io.StringIO()), desktop.Log(path):
                print("another", end="")
            self.assertRegex(path.read_text(encoding="utf-8"), r"(?m)^  0:0\d another\nFinished after  0:0\d$")
            self.assertNotIn(str(Path.home()), text)

    def test_the_version_stands_in_one_place(self):
        import package
        for name in ("Launcher.cs", "appdata.xml"):
            source, result = (ROOT / "packaging" / name).read_text(encoding="utf-8"), package.stamped(name).decode()
            self.assertTrue("@NUMBER@" in source and package.NEXT not in source, f"{name} has a version of its own")
            self.assertFalse(re.findall("@[A-Z]+@", result), name)
        self.assertTrue((ROOT / f"docs/RELEASE-{package.NEXT}.md").is_file())

        def version(wanted):
            code = "import sys; sys.path.insert(0, 'tools'); import package; print(package.VERSION)"
            return subprocess.run([sys.executable, "-B", "-c", code], cwd=ROOT, env=dict(os.environ, RELEASE_VERSION=wanted), capture_output=True, text=True)
        self.assertEqual(version("").stdout.strip(), package.NEXT + "-dev")
        self.assertEqual(version(package.NEXT).stdout.strip(), package.NEXT)
        self.assertNotEqual(version("9.9.9").returncode, 0)

    def test_launcher_gets_the_session_log(self):
        """RecompLauncher sends what a program prints with a player's report: the session log has to be in it, the end of a long one too."""
        def printed(chunks, environ, limit=1000):
            out = io.StringIO()
            with tempfile.TemporaryDirectory() as temp, mock.patch.dict(os.environ, environ), contextlib.redirect_stdout(out):
                log = Path(temp) / "session.log"
                with log.open("wb", buffering=0) as stream, desktop.shown(log, every=.02, limit=limit):
                    for chunk in chunks:
                        stream.write(chunk)
                        time.sleep(.06)
            return out.getvalue()
        launcher = {"RECOMPLAUNCHER": "1"}
        self.assertEqual(printed([b"card\n", b"caf\xc3\xa9 \xff\n", b"end\n"], launcher), "card\ncaf? ?\nend\n")
        self.assertEqual(printed([b"card\n", b"end\n"], {"RECOMPLAUNCHER": ""}), "")
        long = printed([b"card\n" + b"a" * 995, b"b" * 5000, b"end\n"], launcher)
        self.assertTrue(long.startswith("card\na") and long.endswith("bbb\nend\n".replace("\nend", "end")) and "[...]" in long, long[-40:])
        self.assertLess(len(long), 1300)
        self.assertTrue(printed([b"c" * 1100], launcher).endswith("c" * 1100))  # only a little over: nothing left out
        with mock.patch("builtins.print", side_effect=BrokenPipeError):
            printed([b"card\n"], launcher)  # the launcher is gone, the game goes on


if __name__ == "__main__":
    unittest.main()
