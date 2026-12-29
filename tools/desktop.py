"""Build WRC 4 from the player's own disc image and play it: window, controllers, memory card.

The first start (or --prepare) builds the runner, lets the packed game unpack itself in memory, translates it there, and plays a stage
unseen so that its vector programs are compiled before the player needs them. Later starts verify the files and go straight to the game."""
import argparse
import contextlib
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))  # an isolated Python does not add it
import backend
from build import EXE, ROOT
import disc as discs
from game import DATA, EDITIONS, NAME, ROUTES, TITLE
import linux_tools
import together
import vu0

CARD = NAME + ".ps2"
LIB = ".dll" if os.name == "nt" else ".dylib" if sys.platform == "darwin" else ".so"
RUNNER = "build/ps2run" + EXE
PAD_LIST = ROOT / "third_party/gamecontrollerdb/gamecontrollerdb.txt"  # button layouts of controllers that SDL does not know


class WrongDisc(ValueError):
    pass


def progress(part, text):
    """RecompLauncher shows these lines during its setup step."""
    print(f"progress {part:.2f} {text}", flush=True)


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as file:
        while block := file.read(1 << 20):
            value.update(block)
    return value.hexdigest()


@contextmanager
def locked(folder):
    """One setup at a time; a second start waits for the first."""
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / "setup.lock").open("a+b") as handle:
        if os.name == "nt":
            import msvcrt
            deadline = time.monotonic() + 1800
            while True:
                try:
                    handle.seek(0)
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError:
                    if time.monotonic() > deadline:
                        raise RuntimeError("Another setup is still running")
                    time.sleep(0.5)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX)
        yield


class Log:
    """What the setup prints also goes to a file: a launcher may show only that it failed."""
    def __init__(self, path):
        self.path, self.screen = path, sys.stdout

    def __enter__(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.file = self.path.open("w", encoding="utf-8", errors="replace")
        self.file.write(f"{TITLE} {version()}, setup, {time.strftime('%Y-%m-%d %H:%M:%S')}\n{system()}\n")
        sys.stdout = self
        return self

    def write(self, text):
        self.file.write(text)
        self.file.flush()
        return self.screen.write(text)

    def flush(self):
        self.screen.flush()

    def __exit__(self, kind, error, trace):
        sys.stdout = self.screen
        if error:
            self.file.write(f"Error: {error}\n")
        self.file.close()
        if error:
            print(f"Setup log: {self.path}", flush=True)


def version():
    file = ROOT / "VERSION"
    return file.read_text().strip() if file.is_file() else "source"


def system():
    """The system, processor count and memory, for the setup log. Nothing that names the player."""
    try:
        name = re.search(r'^PRETTY_NAME="?([^"\n]*)', Path("/etc/os-release").read_text(), re.M)[1]
    except (OSError, TypeError):
        name = platform.platform()
    free = available_memory()
    return f"{name}, {platform.machine()}, {os.cpu_count()} processors" + (f", {free >> 20} MB of memory free" if free else "")


def available_memory():
    try:
        return int(re.search(r"^MemAvailable:\s*(\d+) kB", Path("/proc/meminfo").read_text(), re.M)[1]) << 10
    except (OSError, TypeError):
        return None


def compile_jobs():
    """Six at most. The largest compiler process seen took 350 MB, so each gets 512 MB of the free memory."""
    free = available_memory()
    return max(1, min(6, os.cpu_count() or 1, free // (512 << 20) if free else 6))


def installed(slot):
    try:
        receipt = json.loads((slot / "ready.json").read_text())
        return RUNNER in receipt and all(digest(slot / name) == value for name, value in receipt.items())
    except (OSError, ValueError, AttributeError):
        return False


def environment(slot, compiler, api="auto"):
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("PS2_")}
    # The game's code is translated from memory, optimised at once (no quick first version), and code met only once is interpreted.
    # Without PS2_VU_DEFER_XGKICK dark polygons cover the picture (docs/STATUS.md).
    env.update(PS2_EE_LIVE=str(slot / "ee"), PS2_EE_LIVE_QUICK="off", PS2_EE_LIVE_REPEATED_INTERPRET="1", PS2_LANGUAGE="1",
               PS2_VU_LIVE=str(slot / "vu"), PS2_VU_LIVE_DRAIN="1", PS2_VU_DEFER_XGKICK="1", PS2_VU_CXX=str(compiler),
               PS2_WHEEL_FFB="off", PS2_WINDOW_TITLE=TITLE, PS2_NO_LOG_COPY="1")
    if api == "software":
        env["PS2_GS"] = "cpu"
    elif api != "auto":
        env["PS2_GPU_BACKEND"] = api
    return env


def unpack(slot, command, compiler, jobs):
    """Start the game for a second without a window. It unpacks itself; the runner translates it, which takes minutes, and writes the
    memory out, where tools/vu0.py finds the programs of the first vector unit."""
    (slot / "ee").mkdir(exist_ok=True)
    log = slot / "unpack.log"
    with tempfile.TemporaryDirectory(dir=slot) as temp:
        env = environment(slot, compiler, "software")
        # ps2nr can finish the 60 frames while the unpacked EE code is still compiling.
        env.update(PS2_EE_LIVE_JOBS=str(jobs), PS2_EE_LIVE_DRAIN="1", PS2_EE_LIVE_DRAIN_SECONDS="1800", PS2_VU_INTERPRET="1",
                   PS2_TEST_DRAW_EVERY="1000", PS2_DUMP=str(Path(temp) / "memory.bin"))
        with log.open("wb") as stream, together.started(
                [*command, "--game-dir", temp, "--quick-dir", temp, "--no-record", "--misses", Path(temp) / "misses.txt", "--rtc", "17000",
                 "--frames", str(vu0.FRAMES)], env=env, stdout=stream, stderr=subprocess.STDOUT) as game:
            started, shown = time.monotonic(), 0
            while game.poll() is None:
                if time.monotonic() - started > 5400:
                    raise RuntimeError(f"Translating the game took too long; see {log}")
                time.sleep(0.5)
                files = [f.suffix for f in (slot / "ee").glob("work-*/*")]
                done, total = files.count(".o"), files.count(".cpp")
                if total > 20 and shown + 5 <= done <= total:
                    shown = done
                    progress(0.30 + 0.33 * done / total, f"Translating the unpacked game, {done} of {total}")
        text = log.read_text(errors="replace")
        if game.returncode or f"stopped after {vu0.FRAMES} frames" not in text or not list((slot / "ee").glob("*" + LIB)):
            raise RuntimeError(f"The game could not be translated; see {log}")
        if not vu0.cut(Path(temp) / "memory.bin", slot / "game/vu0"):
            print("This version of the game has other programs for the first vector unit. They are interpreted, which is slower", flush=True)


def warm(slot, command, compiler):
    """Compile the vector programs. The software renderer draws only now and then, so no graphics card is needed."""
    (slot / "vu").mkdir(exist_ok=True)
    env = environment(slot, compiler, "software")
    env.update(PS2_TEST_DRAW_EVERY="1000", PS2_VU_LIVE_PRIORITY="normal", PS2_VU_LIVE_JOBS="2")
    programs = 0
    steps = [(0.72 + 0.26 * i / len(ROUTES), name, frames) for i, (name, frames) in enumerate(ROUTES.items())]
    for part, name, frames in (*steps, (0.98, "reload", 1)):
        progress(part, "Checking the vector programs" if name == "reload" else "Preparing the vector programs")
        presses = []
        if name in ROUTES:
            for line in (ROOT / f"tests/{name}.route").read_text().splitlines():
                step = line.split("#")[0].strip()
                if step:  # FRAME:BUTTON:FRAMES or FRAME:STICK:VALUE:FRAMES
                    presses += ["--axis" if step.count(":") == 3 else "--press", step]
        with tempfile.TemporaryDirectory(dir=slot) as temp:
            log = slot / f"warm-{name}.log"
            with log.open("wb") as stream:
                together.run([*command, "--game-dir", temp, "--quick-dir", temp, "--no-record", "--misses", Path(temp) / "misses.txt",
                                "--memcard", str(Path(temp) / "card.ps2"), "--rtc", "17000",  # the clock the route was recorded with
                                "--frames", str(frames), *presses], env=env, stdout=stream, stderr=subprocess.STDOUT,
                               timeout=3600)
            missed = (Path(temp) / "misses.txt").exists()
        text = log.read_text(errors="replace")
        if missed or f"stopped after {frames} frames" not in text or "frame limit reached" not in text:
            raise RuntimeError(f"The game stopped early while preparing; see {log}")
        if "did not finish compiling" in text or "building failed" in text:
            raise RuntimeError(f"A vector program could not be compiled; see {log}")
        programs += sum(int(n) for n in re.findall(r"\] (\d+) new vector programs compiled in ", text))
    loaded = re.search(r"\] loaded (\d+) compiled vector programs from ", text)
    if not re.search(r"\] loaded \d+ translated code windows from ", text) or "translating it now" in text:
        raise RuntimeError(f"The translated game was not used again; see {log}")
    if not programs or not loaded or int(loaded[1]) != programs:
        raise RuntimeError(f"{programs} vector programs were compiled, but the next start loaded {loaded[1] if loaded else 'none'}")
    print(f"{programs} vector programs ready", flush=True)


def prepare_programs(slot, command, compiler):
    """warm(), but the game is built already, so a preparation that fails must not stop the setup: the game compiles what is missing while it runs."""
    try:
        warm(slot, command, compiler)
        return True
    except (RuntimeError, OSError, subprocess.SubprocessError) as error:
        shutil.rmtree(slot / "vu", ignore_errors=True)  # may hold a half-written library
        (slot / "vu").mkdir(exist_ok=True)
        print(f"{error}\nThe vector programs could not be prepared. The setup goes on, and the game compiles them while you play, so it stutters at first", flush=True)
        return False


def warm_card(slot, command, compiler, api="auto"):
    """Let the graphics driver compile the game's shaders now. Otherwise it does so while the player waits for the first picture. The driver keeps them
    for later starts, if it has a cache; NVIDIA's on Linux keeps them apart by DISPLAY, so the environment stays as it is. Never a reason to fail."""
    progress(0.99, "Preparing the graphics card")
    env = environment(slot, compiler, api)
    env.update(SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", PS2_NO_SDL_PICTURE="1",  # no window, but the card draws
               PS2_PREWARM_STANDARD="1")  # every resolution now; the game itself builds only the chosen one before its first picture
    if sys.platform == "darwin":
        env["PS2_SDL_RENDERER"] = "1"  # SDL has no Metal window without a screen; the card's programs are made all the same
    log = slot / "warm-card.log"
    try:
        with tempfile.TemporaryDirectory(dir=slot, ignore_cleanup_errors=True) as temp, log.open("wb") as stream:
            together.run([*command, "--game-dir", temp, "--quick-dir", temp, "--no-record", "--misses", Path(temp) / "misses.txt", "--window",
                            "--frames", "2"], env=env, stdout=stream, stderr=subprocess.STDOUT, timeout=600)
        text = log.read_text(errors="replace")
        if "using the software renderer" in text:
            api = "Metal" if sys.platform == "darwin" else "Direct3D 12 or Vulkan" if os.name == "nt" else "Vulkan"
            print(f"No graphics card with {api} could be used. The processor will draw the picture, which is usually too slow to play", flush=True)
            return
        ready = "stopped after 2 frames" in text and re.search(r"^\[gpu\] .* on (Vulkan|Direct3D 12|Metal)$", text, re.M) and "FAILED" not in text
    except (OSError, subprocess.SubprocessError):
        ready = False
    print("Graphics card ready" if ready else f"The graphics card was not prepared, so the first start can take longer; see {log}", flush=True)


def runner_command(slot, info, image):
    return [str(slot / RUNNER), str(slot / "game" / info["program"]), "--disc", str(image), info["video"]]


def compile_runner(args, slot, base, start, share, least):
    with together.started([sys.executable, "-I", "-B", ROOT / "tools/build.py", "--work", slot, "--downloads", base / "downloads", "--jobs", str(args.jobs),
                           "--cpu", args.cpu], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace") as build:
        shown = 0.0
        for line in build.stdout:
            step = re.match(r"\[(\d+)/(\d+)\] ", line)
            if not step:
                print(line, end="", flush=True)
            elif int(step[2]) > least and int(step[1]) / int(step[2]) >= shown + 0.02:
                shown = int(step[1]) / int(step[2])
                progress(start + share * shown, f"Compiling the runner, {step[1]} of {step[2]}")
    if build.returncode:
        raise RuntimeError("The game could not be built; the messages above say why")


def slot_for(base, elf):
    """The folder of the build that belongs to this game, this version and this compiler; None without a compiler."""
    compiler = shutil.which(os.environ.get("CXX", "clang++"))
    if not compiler:
        return None, None
    key = hashlib.sha256(elf)
    key.update(backend.revision().encode())
    key.update(subprocess.check_output([compiler, "--version"], stdin=subprocess.DEVNULL))
    for name in ("build.py", "disc.py", "desktop.py", "game.py", "linux_tools.py", "vu0.py"):
        key.update((ROOT / "tools" / name).read_bytes())
    return base / key.hexdigest()[:20], compiler


def setup(args):
    base = args.setup_dir
    try:
        source = discs.Disc(args.disc)
        serial, program, elf, fields = discs.identify(source)
    except ValueError as error:
        raise WrongDisc(error)
    if sys.platform == "linux":
        linux_tools.use(base)
    slot, compiler = slot_for(base, elf)
    info = {"program": program, "video": EDITIONS[serial]}
    image = args.disc
    if source.stride != 2048:  # raw CD sectors: kept once as a plain image, whatever the build
        image = base / f"{serial}-{hashlib.sha256(source.volume + elf).hexdigest()[:12]}.iso"
    if slot and installed(slot) and (image == args.disc or image.is_file()):
        print("Using the verified build", flush=True)
        return slot, info, image, compiler
    if args.direct:
        raise RuntimeError("The game is not prepared yet, or its files changed; run --prepare")
    if sys.platform == "linux":
        linux_tools.provide(base, lambda part, text: progress(0.01 + 0.02 * part, text))
        slot, compiler = slot_for(base, elf)
    elif missing := [name for name, tool in (("Clang (clang++)", compiler), ("CMake", shutil.which("cmake")), ("Ninja", shutil.which("ninja"))) if not tool]:
        raise RuntimeError(f"This system lacks {', '.join(missing)}. The setup needs them to compile the game; the README says how to install them")
    progress(0.03, f"Reading {TITLE} {serial}")
    if note := discs.other_version(elf, fields):
        print(note, flush=True)
    discs.prepare(source, slot / "game", args.disc, image)
    (slot / "ready.json").unlink(missing_ok=True)
    for old in ("vu", "ee", "game/vu0"):  # may hold half-written files of an interrupted setup
        shutil.rmtree(slot / old, ignore_errors=True)
    command = runner_command(slot, info, image)
    progress(0.04, "Building the runner")
    compile_runner(args, slot, base, 0.04, 0.25, 80)  # 80: the runner, not the small translator
    progress(0.30, "Translating the unpacked game; this takes several minutes")
    unpack(slot, command, compiler, args.jobs)
    progress(0.64, "Adding the first vector unit's programs")
    compile_runner(args, slot, base, 0.64, 0.07, 3)
    prepare_programs(slot, command, compiler)
    if args.api != "software":
        warm_card(slot, command, compiler, args.api)
    files = [slot / RUNNER, slot / "game" / program, *(slot / "build").glob("*.dll"), *(slot / "vu").glob("*" + LIB), *(slot / "ee").glob("*" + LIB),
             *(slot / "ee").glob("*.mark")]
    part = slot / "ready.part"
    part.write_text(json.dumps({f.relative_to(slot).as_posix(): digest(f) for f in files}, indent=2))
    part.replace(slot / "ready.json")
    for old in base.glob("*/ready.json"):  # an update leaves the former build unused
        if old.parent != slot and re.fullmatch("[0-9a-f]{20}", old.parent.name):
            shutil.rmtree(old.parent, ignore_errors=True)
    return slot, info, image, compiler


@contextmanager
def shown(log, every=2.0, limit=256 * 1024):
    """Under RecompLauncher the session log also goes to the output that the launcher keeps, so that a player's report always holds it.
    At most `limit` bytes as they come, then the last quarter of that at the end. On its own the program prints only the file's name."""
    if not os.environ.get("RECOMPLAUNCHER"):
        yield
        return
    done, sent = threading.Event(), 0

    def copy():
        nonlocal sent
        with log.open("rb") as file:
            while True:
                last = done.wait(every)
                file.seek(sent)
                text = file.read(limit - sent)
                sent += len(text)
                if last and file.seek(0, os.SEEK_END) > sent:
                    start = max(sent, file.tell() - limit // 4)
                    file.seek(start)
                    text += (b"\n[...]\n" if start > sent else b"") + file.read()
                if text:
                    print(text.decode("utf-8", "replace").encode("ascii", "replace").decode(), end="", flush=True)  # any code page takes that
                if last:
                    return

    def quietly():  # the launcher may close its end; the game goes on
        with contextlib.suppress(OSError, ValueError):
            copy()
    thread = threading.Thread(target=quietly, daemon=True)
    thread.start()
    try:
        yield
    finally:
        done.set()
        thread.join(10)


def play(args, slot, info, image, compiler):
    data = args.data_dir
    (data / "logs").mkdir(parents=True, exist_ok=True)
    env = environment(slot, compiler, args.api)
    env.update(PS2_KEYS=str(data / "keys.ini"), PS2_PAD_PROFILE=args.controls, PS2_PAD_LIST=str(PAD_LIST))
    if args.size:
        env["PS2_WINDOW_SIZE"] = args.size
    if args.presentation == "sdl":
        env["PS2_SDL_RENDERER"] = "1"
    if args.vsync:
        env.update(PS2_PRESENT_MODE="fifo" if args.vsync == "on" else "immediate", SDL_RENDER_VSYNC="1" if args.vsync == "on" else "0")
    if args.scale == "low-spec":
        env.update(PS2_AUTO_SCALE="0", PS2_SCALE="1", PS2_NO_VU_THREAD="1", PS2_HW_CHECK_THREADS="0", PS2_VU_LIVE_JOBS="1")
    elif args.scale:
        env.update(PS2_SCALE="2" if args.scale == "auto" else args.scale, PS2_AUTO_SCALE="1" if args.scale == "auto" else "0")
    command = [*runner_command(slot, info, image), "--game-dir", str(data), "--quick-dir", str(data),
               "--fullscreen" if args.fullscreen else "--window"]
    if not args.no_card:
        command += ["--memcard", str(data / CARD)]
    if args.frames:
        command += ["--frames", str(args.frames), "--no-record"]
    log = data / "logs" / (time.strftime("%Y%m%d-%H%M%S") + f"-{os.getpid()}.log")
    print(f"Session log: {log}", flush=True)
    with log.open("wb") as stream, shown(log):
        # without a named input Python duplicates the one of the launcher, and Windows can refuse that (WinError 50 or 6)
        code = subprocess.run(command, env=env, cwd=data, stdin=subprocess.DEVNULL, stdout=stream, stderr=subprocess.STDOUT).returncode
    if code:
        raise RuntimeError(f"The game ended with an error ({code}); see {log}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--disc", type=Path, help="your disc image (.iso); default: the one of the last start without options")
    p.add_argument("--data-dir", type=Path, default=Path(os.environ.get(DATA, ROOT / "local/player")), help="memory card, keys, quick saves, logs")
    p.add_argument("--setup-dir", type=Path, help="the compiled game; default: cache/setup in the data folder")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--inspect-disc", action="store_true", help="only check the disc image")
    mode.add_argument("--prepare", action="store_true", help="set the game up without starting it")
    mode.add_argument("--direct", action="store_true", help="start a prepared game; never build")
    p.add_argument("--jobs", type=int, default=compile_jobs(), help="compile jobs at the same time")
    p.add_argument("--cpu", choices=("auto", "avx2", "sse4.1", "sse2"), default="auto")
    p.add_argument("--api", choices=("auto", "vulkan", "dx12", "software"), default="auto")
    p.add_argument("--presentation", choices=("standard", "sdl"), default="standard")
    p.add_argument("--controls", choices=("classic", "racing-triggers", "wheel"), default="classic")
    p.add_argument("--scale", choices=("auto", "1", "2", "3", "4", "low-spec"), help="default: the choice in the F1 menu")
    p.add_argument("--size", metavar="WIDTHxHEIGHT")
    p.add_argument("--fullscreen", action="store_true")
    p.add_argument("--vsync", choices=("on", "off"))
    p.add_argument("--no-card", action="store_true")
    p.add_argument("--frames", type=int, help="stop after this many frames")
    args = p.parse_args()
    size = re.fullmatch(r"(\d{3,4})x(\d{3,4})", args.size) if args.size else None
    if args.size and not (size and 320 <= int(size[1]) <= 7680 and 240 <= int(size[2]) <= 4320):
        p.error("--size takes a window size such as 1280x960")
    if args.jobs < 1 or (args.frames is not None and args.frames < 1):
        p.error("--jobs and --frames take positive numbers")
    if not args.disc and not args.inspect_disc:  # AppRun and the Windows program write down the image that the player chose
        with contextlib.suppress(OSError, ValueError):
            remembered = Path((args.data_dir / "disc.txt").read_text(encoding="utf-8").strip())
            args.disc = remembered if remembered.is_file() else None
    if not args.disc:
        p.error("no disc image known yet: add --disc IMAGE, or start once without options and choose it")
    args.disc = args.disc.resolve(strict=True)
    if args.inspect_disc:
        print(discs.identify(discs.Disc(args.disc))[0])
        return
    args.data_dir = args.data_dir.resolve()
    args.setup_dir = (args.setup_dir or args.data_dir / "cache/setup").resolve()
    with locked(args.setup_dir):
        if args.direct:
            ready = setup(args)
        else:
            with Log(args.data_dir / "logs" / time.strftime("setup-%Y%m%d-%H%M%S.log")):
                ready = setup(args)
        if not args.prepare:
            play(args, *ready)


if __name__ == "__main__":
    try:
        main()
    except WrongDisc as error:
        if "--prepare" in sys.argv:
            print(f"wrong-input game {error}", flush=True)
        sys.exit(f"{TITLE}: Error: {error}")
    except (RuntimeError, ValueError, OSError, subprocess.SubprocessError) as error:
        sys.exit(f"{TITLE}: Error: {error}")
