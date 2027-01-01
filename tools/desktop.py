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
import traceback

sys.path.insert(0, str(Path(__file__).resolve().parent))  # an isolated Python does not add it
import backend
from build import EXE, ROOT
import disc as discs
import failure
from game import DATA, EDITIONS, NAME, ROUTES, TITLE
import linux_tools
import tidy
import together
import vu0
import vu1

CARD = NAME + ".ps2"
LIB = ".dll" if os.name == "nt" else ".dylib" if sys.platform == "darwin" else ".so"
QUIET = 5  # seconds without news before the setup reports a smaller step
RUNNER = "build/ps2run" + EXE
PAD_LIST = ROOT / "third_party/gamecontrollerdb/gamecontrollerdb.txt"  # button layouts of controllers that SDL does not know
PEDALS = "22-104,22-104"  # Cross and Square pressures: WRC 4 reacts from 22 and gives all from 104

NEED_TOOLS = 8  # exit code for the Windows program: bring back the tools that tidy.py took away, then start me again


class WrongDisc(ValueError):
    pass


class ToolsGone(Exception):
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


class AlreadyRunning(RuntimeError):
    """The game is open; a second one would have no memory card."""


def take(handle):
    """The lock of the setup folder, which ends with the program that holds it; False while another one has it."""
    try:
        if os.name == "nt":
            import msvcrt
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except OSError:
        return False


@contextmanager
def locked(folder):
    """One start at a time. The holder writes down whether it sets the game up or plays: a second start waits for a setup, but not for a game."""
    folder.mkdir(parents=True, exist_ok=True)
    note, waiting, deadline = folder / "holder.txt", False, time.monotonic() + 7200
    with (folder / "setup.lock").open("a+b") as handle:
        while not take(handle):
            with contextlib.suppress(OSError):
                if note.read_text() == "game":
                    raise AlreadyRunning("The game is already running. Close it before you start it again.")
            if not waiting:
                print("Waiting until another setup of this game has finished", flush=True)
            waiting = True
            if time.monotonic() > deadline:
                raise RuntimeError("Another setup is still running")
            time.sleep(0.5)
        try:
            note.write_text("setup")
            yield lambda: note.write_text("game")
        finally:
            with contextlib.suppress(OSError):
                note.unlink()


class Log:
    """What the setup prints also goes to a file: a launcher may show only that it failed."""
    def __init__(self, path, setup=None):
        self.path, self.screen, self.setup, self.began, self.fresh = path, sys.stdout, setup, time.monotonic(), True

    def __enter__(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.file = self.path.open("w", encoding="utf-8", errors="replace")
        self.file.write(f"{TITLE} {version()}, setup, {time.strftime('%Y-%m-%d %H:%M:%S')}\n{system()}\n")
        sys.stdout = self
        return self

    def write(self, text):
        for i, line in enumerate(text.split("\n")):  # in the file every line begins with the minutes and seconds since the start
            if i:
                self.file.write("\n")
                self.fresh = True
            if line and self.fresh:
                self.file.write(self.time() + " ")
                self.fresh = False
            self.file.write(line)
        self.file.flush()
        return self.screen.write(text)

    def time(self):
        minutes, seconds = divmod(int(time.monotonic() - self.began), 60)
        return f"{minutes:3}:{seconds:02}"

    def flush(self):
        self.screen.flush()

    def __exit__(self, kind, error, trace):
        sys.stdout = self.screen
        if isinstance(error, ToolsGone):
            self.file.close()
            self.path.unlink()  # nothing failed; the setup begins once more
            return
        # before the reason: the entry programs show a player everything from failure.BEGIN to the end of the file
        self.file.write(("" if self.fresh else "\n") + f"{'Failed' if error else 'Finished'} after{self.time()}\n")
        if isinstance(error, Exception):
            tools = [shutil.which(name) for name in (os.environ.get("CXX", "clang++"), "cmake", "ninja")]
            error.told = failure.lines(error, [*tools, *(self.setup.glob("*/" + RUNNER) if self.setup else ())], self.setup)
            if not isinstance(error, (RuntimeError, ValueError, OSError, subprocess.SubprocessError)):  # a fault of this program
                self.file.write("".join(traceback.format_exception(error)))
            self.file.write("\n".join(error.told) + "\n")
        elif error:
            self.file.write(f"{failure.BEGIN}{kind.__name__}\n")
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


# Every step of the setup that can translate code of the game goes on where the last one was interrupted (patches/ee-live-resume.patch): what is whole
# stays in the folder "ee", with a note of its checksum. forget_notes() ends that once the game is ready; ready.json has the checksums from then on.
RESUME = {"PS2_EE_LIVE_RESUME": "1"}


def forget_notes(folder):
    for old in folder.glob("work-*"):
        shutil.rmtree(old, ignore_errors=True)
    for note in folder.glob("*.sum"):
        note.unlink(missing_ok=True)


def translated(folder):
    """How far the translation is: the libraries that are done, and of the one being made the files compiled so far and all of them.
    src/runtime/src/ee_live.cpp keeps those in work-*/src; the newest folder counts, an older one is left from an interruption."""
    def age(work):
        try:
            return work.stat().st_mtime
        except OSError:  # finished and deleted just now
            return 0
    work = max(folder.glob("work-*"), key=age, default=None)
    files = [f.suffix for f in (work / "src").glob("*")] if work else []
    return len(list(folder.glob("*" + LIB))), files.count(".o"), files.count(".cpp")


class Patience:
    """Says when a program has shown nothing new for too long. Every new picture, program, file or log line counts, and how long it runs altogether
    never does: a slow computer needs hours. Looks are counted, not the clock, which also runs while the computer sleeps."""
    def __init__(self, looks):
        self.looks, self.still, self.seen = looks, 0, None

    def over(self, *signs):
        self.still = self.still + 1 if signs == self.seen else 0
        self.seen = signs
        return self.still >= self.looks


def unpack(slot, command, compiler, jobs):
    """Start the game for a second without a window. It unpacks itself; the runner translates it, which takes minutes, and writes the
    memory out, where tools/vu0.py and tools/vu1.py find the programs of the vector units."""
    (slot / "ee").mkdir(exist_ok=True)
    log = slot / "unpack.log"
    with tempfile.TemporaryDirectory(dir=slot) as temp:
        env = environment(slot, compiler, "software")
        env.update(RESUME, PS2_EE_LIVE_JOBS=str(jobs), PS2_VU_INTERPRET="1", PS2_TEST_DRAW_EVERY="1000", PS2_DUMP=str(Path(temp) / "memory.bin"))
        with log.open("wb") as stream, together.started(
                [*command, "--game-dir", temp, "--quick-dir", temp, "--no-record", "--misses", Path(temp) / "misses.txt", "--rtc", "17000",
                 "--frames", str(vu0.FRAMES)], env=env, stdout=stream, stderr=subprocess.STDOUT) as game:
            news, patience = time.monotonic(), Patience(7200)  # an hour, at two looks a second
            # the big libraries that an interrupted setup left count as parts, so that the bar goes on where it was
            shown, large = 0.0, len(list((slot / "ee").glob("*" + LIB)))
            parts = 1 + sum(f.stat().st_size > 4 << 20 for f in (slot / "ee").glob("*" + LIB))
            while game.poll() is None:
                time.sleep(0.5)
                ready, done, total = translated(slot / "ee")
                if patience.over(os.fstat(stream.fileno()).st_size, ready, done, total):
                    raise RuntimeError(f"Translating the game stood still for an hour. The next start goes on with what is finished; see {log}")
                if total <= 20 or not done or done > total:  # a small library takes a second or two
                    continue
                if ready != large:  # nobody knows beforehand how many libraries there will be: the first is the biggest, and each one fills a part of what is left
                    parts, large = parts + (shown > 0), ready
                far = 1 - 0.65 ** (parts - 1 + done / total)
                if far > shown and (far >= shown + 0.01 or time.monotonic() - news >= QUIET):
                    shown, news = far, time.monotonic()
                    progress(0.30 + 0.33 * far, f"Translating the unpacked game, part {parts}, {done} of {total}")
        text = log.read_text(errors="replace")
        if game.returncode or f"stopped after {vu0.FRAMES} frames" not in text or not list((slot / "ee").glob("*" + LIB)):
            raise failure.BuildError(f"The game could not be translated; see {log}", text.splitlines())
        if not vu0.cut(Path(temp) / "memory.bin", slot / "game/vu0"):
            print("This version of the game has other programs for the first vector unit. They are interpreted, which is slower", flush=True)
        if not vu1.cut(Path(temp) / "memory.bin", slot / "game/vu1"):
            print("This version of the game has other programs for the second vector unit. They are compiled while playing", flush=True)


def watch(command, env, stream, look, timeout=3600):
    """together.run() that calls look() once a second while the program runs. Gives up after `timeout` looks without a new log line or a new answer of look()."""
    with together.started(command, env=env, stdout=stream, stderr=subprocess.STDOUT) as part:
        patience = Patience(timeout)
        while True:
            try:
                status = part.wait(1)
                break
            except subprocess.TimeoutExpired:
                if patience.over(look(), os.fstat(stream.fileno()).st_size):
                    raise
    if status:
        raise subprocess.CalledProcessError(status, command[0])


def programs_made(vu, text, known):
    """Vector programs finished so far: those of the finished libraries, which the log names, and those in the files compiled for the next one.
    known keeps what was counted: each file is opened once only, because Windows cannot delete a file that somebody reads."""
    made = sum(int(n) for n in re.findall(r"\] (\d+) new vector programs compiled in ", text))
    for file in vu.glob("work-*/src/vu1_*.o"):
        try:
            if file not in known:
                known[file] = len(re.findall(r"^void \w+\(Vu0Regs &r, std::uint8_t \*mem\) \{$", file.with_suffix(".cpp").read_text(errors="replace"), re.M))
            made += known[file]
        except OSError:  # the library is finished and its folder just goes away
            pass
    return made


def picture_reached(folder):
    """How far an unseen race is: the number of the last picture that the game wrote. The ones before it are deleted."""
    done = sorted((int(re.sub(r"\D", "", file.stem)), file) for file in folder.glob("*.ppm"))
    for _, file in done[:-1]:  # the last one can still be open
        with contextlib.suppress(OSError):
            file.unlink()
    return done[-1][0] if done else 0


def warm(slot, command, compiler):
    """Compile the vector programs. The software renderer draws only now and then, so no graphics card is needed."""
    (slot / "vu").mkdir(exist_ok=True)
    env = environment(slot, compiler, "software")
    env.update(RESUME, PS2_TEST_DRAW_EVERY="1000", PS2_VU_LIVE_PRIORITY="normal", PS2_VU_LIVE_JOBS="2")
    programs = 0
    known, share = {}, 0.26 / len(ROUTES)
    steps = [(0.72 + share * i, name, frames) for i, (name, frames) in enumerate(ROUTES.items())]
    for part, name, frames in (*steps, (0.98, "reload", 1)):
        progress(part, "Checking the vector programs" if name == "reload" else "Preparing the vector programs")
        presses, reached, made, news = [], 0, 0, time.monotonic()
        if name in ROUTES:
            for line in (ROOT / f"tests/{name}.route").read_text().splitlines():
                step = line.split("#")[0].strip()
                if step:  # FRAME:BUTTON:FRAMES or FRAME:STICK:VALUE:FRAMES
                    presses += ["--axis" if step.count(":") == 3 else "--press", step]
        with tempfile.TemporaryDirectory(dir=slot) as temp:
            log = slot / f"warm-{name}.log"

            def look():  # minutes pass here on a slow computer; without a sign of life they look like a hang
                nonlocal reached, made, news
                if name not in ROUTES or time.monotonic() - news < QUIET:
                    return reached, made
                picture = max(reached, picture_reached(Path(temp)))
                count = max(made, programs_made(slot / "vu", log.read_text(errors="replace"), known))  # a library is uncounted for a moment
                if (picture, count) == (reached, made):
                    return reached, made
                reached, made, news = picture, count, time.monotonic()
                progress(part + share * picture / frames, f"Playing the start of a race unseen, picture {picture} of {frames}" +
                         (f", {count} more vector programs compiled" if count else ""))
                return reached, made
            with log.open("wb") as stream:
                watch([*command, "--game-dir", temp, "--quick-dir", temp, "--no-record", "--misses", str(Path(temp) / "misses.txt"),
                       "--memcard", str(Path(temp) / "card.ps2"), "--rtc", "17000",  # the clock the route was recorded with
                       "--frames", str(frames), *(["--frames-dir", temp, "--frame-every", "100"] if name in ROUTES else []), *presses], env, stream, look)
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
    if (int(loaded[1]) if loaded else 0) != programs:
        raise RuntimeError(f"{programs} vector programs were compiled, but the next start loaded {loaded[1] if loaded else 'none'}")
    if not programs and not any((slot / "game/vu1").glob("*.bin")):
        raise RuntimeError(f"No vector programs were compiled; see {log}")
    print(f"{programs} more vector programs ready", flush=True)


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
    env.update(RESUME, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", PS2_NO_SDL_PICTURE="1",  # no window, but the card draws
               PS2_PREWARM_STANDARD="1")  # every resolution now; the game itself builds only the chosen one before its first picture
    if sys.platform == "darwin":
        env["PS2_SDL_RENDERER"] = "1"  # SDL has no Metal window without a screen; the card's programs are made all the same
    log, card = slot / "warm-card.log", None
    start = news = time.monotonic()

    def look():  # the driver says nothing about how far it is, so this is no sign of life: no answer
        nonlocal news
        if time.monotonic() - news >= 3 * QUIET:
            news = time.monotonic()
            progress(0.99, f"Preparing the graphics card, {news - start:.0f} seconds so far")
    try:
        with tempfile.TemporaryDirectory(dir=slot, ignore_cleanup_errors=True) as temp, log.open("wb") as stream:
            watch([*command, "--game-dir", temp, "--quick-dir", temp, "--no-record", "--misses", str(Path(temp) / "misses.txt"), "--window",
                   "--frames", "2"], env, stream, look, timeout=600)
        text = log.read_text(errors="replace")
        if "using the software renderer" in text:
            api = "Metal" if sys.platform == "darwin" else "Direct3D 12 or Vulkan" if os.name == "nt" else "Vulkan"
            print(f"No graphics card with {api} could be used. The processor will draw the picture, which is usually too slow to play", flush=True)
            return
        card = re.search(r"^\[gpu\] (.* on (?:Vulkan|Direct3D 12|Metal))$", text, re.M)
        ready = "stopped after 2 frames" in text and card and "FAILED" not in text
        if processor := re.search(r"^\[cpu\] (.*)", text, re.M):
            print(f"Processor: {processor[1].strip()}", flush=True)
        if card:
            print(f"Graphics card: {card[1]}", flush=True)
    except (OSError, subprocess.SubprocessError):
        ready = False
    print("Graphics card ready" if ready else f"The graphics card was not prepared, so the first start can take longer; see {log}", flush=True)


def starts(slot, command, compiler):
    """Whether the built game runs at all: one picture with the software renderer."""
    log = slot / "warm-start.log"
    try:
        with tempfile.TemporaryDirectory(dir=slot, ignore_cleanup_errors=True) as temp, log.open("wb") as stream:
            together.run([*command, "--game-dir", temp, "--quick-dir", temp, "--no-record", "--misses", Path(temp) / "misses.txt", "--frames", "1"],
                         env=environment(slot, compiler, "software"), stdout=stream, stderr=subprocess.STDOUT, timeout=600)
    except (OSError, subprocess.SubprocessError):
        return False
    return "stopped after 1 frames" in log.read_text(errors="replace")


def clean(args, slot, command, compiler):
    """Once for every finished setup. The game is ready already and stays so, whatever happens here."""
    note = slot / "tidied.txt"
    if note.exists():
        return
    print("Deleting what only the setup needed", flush=True)
    for old in slot.glob("tmp????????"):  # an earlier clean-up was ended by force; whoever comes here holds the lock, so nobody uses them
        shutil.rmtree(old, ignore_errors=True)
    gone = tidy.build_files(slot, backend.revision(), lambda: starts(slot, command, compiler))
    if not gone:
        print("The files of the build stay, because the game did not start without them", flush=True)
    portable = args.data_dir / "cache/portable"
    if os.name == "nt" and Path(compiler).resolve().is_relative_to(portable):  # the tools of the start program, not a compiler of the system
        tidy.tools(portable, args.setup_dir / "downloads")
    try:
        note.write_text("done\n" if gone else "the files of the build are needed\n")
    except OSError:
        pass  # a full disk; the next start tries again


def runner_command(slot, info, image):
    return [str(slot / RUNNER), str(slot / "game" / info["program"]), "--disc", str(image), info["video"]]


def follow(lines, start, share):
    """Pass on what the build says and turn its steps into progress: first the translator, a minute or more on a slow computer, then the runner.
    A build that goes on after an interruption has only a few steps left, so their number does not tell the two apart. Returns what else was said."""
    translated, shown, news, said = False, 0.0, time.monotonic(), []
    for line in lines:
        step = re.match(r"\[([1-9]\d*)/(\d+)\] ", line)  # step 0 is a check that Ninja makes for itself
        if not step:
            said.append(line)
            print(line, end="", flush=True)
            translated = translated or line.startswith("The translator is done")
            continue
        done, count = map(int, step.groups())
        if not translated:
            progress(start, f"Building the translator, {done} of {count}")
        elif done / count >= shown + 0.02 or time.monotonic() - news >= QUIET:
            shown, news = done / count, time.monotonic()
            progress(start + share * shown, f"Compiling the runner, {done} of {count}")
    return said


def compile_runner(args, slot, base, start, share):
    with together.started([sys.executable, "-I", "-X", "utf8", "-B", ROOT / "tools/build.py", "--work", slot, "--downloads", base / "downloads", "--jobs", str(args.jobs),
                           "--cpu", args.cpu], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace") as build:
        said = follow(build.stdout, start, share)
        build.wait()  # its output ends a moment before it does; leaving the block then would end it by force
    if build.returncode:
        raise failure.BuildError("The game could not be built", said)
    if not (slot / RUNNER).is_file():
        raise RuntimeError(f"The build finished, but its {Path(RUNNER).name} is gone. A virus scanner may have removed it")
    if stopped := failure.refused(slot / RUNNER):
        raise RuntimeError(stopped)


def slot_for(base, elf):
    """The folder of the build that belongs to this game, this version and this compiler; None without a compiler."""
    compiler = shutil.which(os.environ.get("CXX", "clang++"))
    if not compiler:
        return None, None
    key = hashlib.sha256(elf)
    key.update(backend.revision().encode())
    said = subprocess.check_output([compiler, "--version"], stdin=subprocess.DEVNULL)
    # without the lines that name the compiler's own folder: moved together with it, a finished build stays valid
    key.update(b"\n".join(line.strip() for line in said.splitlines() if not line.startswith((b"InstalledDir:", b"Configuration file:"))))
    for name in ("build.py", "disc.py", "desktop.py", "game.py", "linux_tools.py", "vu0.py", "vu1.py"):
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
    if slot and installed(slot):
        if not image.is_file() and not args.direct:  # the plain copy of a raw image was deleted; nothing has to be compiled for that
            progress(0.03, "Converting the disc image")
            discs.prepare(source, slot / "game", args.disc, image)
        if image.is_file():
            print("Using the verified build", flush=True)
            if not args.direct:
                clean(args, slot, runner_command(slot, info, image), compiler)
            return slot, info, image, compiler
    if args.direct:
        raise RuntimeError("The game is not prepared yet, or its files changed; run --prepare")
    if os.environ.get("WRC4_TOOLS") == "tidied":
        raise ToolsGone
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
    (slot / "tidied.txt").unlink(missing_ok=True)
    for old in ("vu", "game/vu0", "game/vu1", "spare", "spent"):  # may hold half-written files of an interrupted setup; "ee" is sorted out by the runner (RESUME)
        shutil.rmtree(slot / old, ignore_errors=True)
    for old in slot.glob("tmp????????"):  # folders of a setup that was ended by force
        shutil.rmtree(old, ignore_errors=True)
    command = runner_command(slot, info, image)
    progress(0.04, "Building the runner")
    compile_runner(args, slot, base, 0.04, 0.25)
    progress(0.30, "Translating the unpacked game; this takes several minutes")
    unpack(slot, command, compiler, args.jobs)
    progress(0.64, "Adding the programs of the vector units")
    compile_runner(args, slot, base, 0.64, 0.07)
    prepare_programs(slot, command, compiler)
    if args.api != "software":
        warm_card(slot, command, compiler, args.api)
    forget_notes(slot / "ee")
    files = [slot / RUNNER, slot / "game" / program, *(slot / "build").glob("*.dll"), *(slot / "vu").glob("*" + LIB), *(slot / "ee").glob("*" + LIB),
             *(slot / "ee").glob("*.mark")]
    part = slot / "ready.part"
    part.write_text(json.dumps({f.relative_to(slot).as_posix(): digest(f) for f in files}, indent=2))
    part.replace(slot / "ready.json")
    for old in base.glob("*/ready.json"):  # an update leaves the former build unused
        if old.parent != slot and re.fullmatch("[0-9a-f]{20}", old.parent.name):
            shutil.rmtree(old.parent, ignore_errors=True)
    clean(args, slot, command, compiler)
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
    env.update(PS2_KEYS=str(data / "keys.ini"), PS2_PAD_PROFILE=args.controls, PS2_PAD_PEDAL_RANGE=PEDALS, PS2_PAD_LIST=str(PAD_LIST))
    if args.size:
        env["PS2_WINDOW_SIZE"] = args.size
    if args.picture:
        env.update(PS2_PICTURE_FORMAT=args.picture, PS2_PICTURE_FORMAT_KEEP="1" if args.remember_picture else "0")
    if args.presentation == "sdl":
        env["PS2_SDL_RENDERER"] = "1"
    if args.vsync:
        env.update(PS2_PRESENT_MODE="fifo" if args.vsync == "on" else "immediate", SDL_RENDER_VSYNC="1" if args.vsync == "on" else "0")
    if args.helper_threads:  # together: the second one alone was slower in Rumble Racing on two cores
        env.update(dict.fromkeys(("PS2_TILE_THREAD", "PS2_GPU_SUBMIT_THREAD"), "1" if args.helper_threads == "on" else "0"))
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
    p.add_argument("--helper-threads", choices=("on", "off"), help="two more threads share the work of drawing; usually only on Linux")
    picture = p.add_mutually_exclusive_group()  # without one the choice in the F1 menu counts, 4:3 at first
    for option, word in (("--original-aspect", "4:3"), ("--widescreen", "16:9"), ("--wide-camera", "wide")):
        picture.add_argument(option, dest="picture", action="store_const", const=word)
    p.add_argument("--remember-picture", action="store_true", help="keep this picture format, as if it were chosen in the F1 menu")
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
    if os.name != "nt" and DATA in os.environ and "--data-dir" not in sys.argv:  # on Windows the start program has said it
        print(f"The game's files are in {args.data_dir}", flush=True)
    with locked(args.setup_dir) as playing:
        if args.direct:
            ready = setup(args)
        else:
            with Log(args.data_dir / "logs" / time.strftime("setup-%Y%m%d-%H%M%S.log"), args.setup_dir):
                ready = setup(args)
        if not args.prepare:
            playing()
            try:
                play(args, *ready)
            finally:
                together.let_go()  # the player's editor for keys.ini stays open


if __name__ == "__main__":
    try:
        main()
    except ToolsGone:
        sys.exit(NEED_TOOLS)
    except WrongDisc as error:
        if "--prepare" in sys.argv:
            print(f"wrong-input game {error}", flush=True)
        sys.exit(f"{TITLE}: Error: {error}")
    except AlreadyRunning as error:
        print(f"{TITLE}: {error}", file=sys.stderr)
        sys.exit(3)
    except Exception as error:
        told = getattr(error, "told", None)  # by a setup that failed
        if not told and not isinstance(error, (RuntimeError, ValueError, OSError, subprocess.SubprocessError)):
            raise
        sys.stdout.flush()
        sys.exit("\n".join(told or [f"{TITLE}: Error: {error}", *filter(None, [failure.explain(error)])]))
