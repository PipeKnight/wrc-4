"""Time two scenes from saved states on the graphics card: 1x and 2x, on all allowed cores and on two of them.

usage: perf.py [--prepare | --verify]
Scenes, states and recorded pad input come from tests/perf.json. --prepare fills the code caches in local/perf-cache (slow, any
time); --verify replays each scene in software and compares its captures with the drive it was cut from. The plain call measures. It
means something only while nothing else uses the machine. Every measured run follows an unmeasured one of
the same scene and scale. A run that compiled or interpreted code fails; a run the queue paused is repeated. Drawing is uncapped
into SDL's dummy video driver, so presenting to a real screen is left out. Method: Bomberman Kart's tools/perf.py (a322477), processor
time per thread after The Fast and the Furious's (9ff67a9).
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
BUDGET, PAUSE, SKIP = 20.0, 1000.0, 5       # ms per frame at 50 Hz; a longer frame means a paused job; frames taken by loading
BUTTONS = {3: "start", 4: "up", 5: "right", 6: "down", 7: "left", 8: "l2", 9: "r2", 10: "l1", 11: "r1", 12: "triangle",
           13: "circle", 14: "cross", 15: "square"}


def pad(path, first, end):
    """Recorded lines "frame buttons stick" as runner options."""
    rows = [tuple(map(int, line.split())) for line in path.read_text().splitlines()]
    rows = [(max(f, first), b, s) for f, b, s in rows if f <= end]
    options, held = [], {}
    for (frame, buttons, stick), after in zip(rows, [r[0] for r in rows[1:]] + [end + 1]):
        if after <= frame:
            continue
        options += ["--axis", f"{frame}:lx:{stick}:{after - frame}"]
        for bit, name in BUTTONS.items():
            if buttons >> bit & 1:
                held.setdefault(bit, frame)
            elif bit in held:
                options += ["--press", f"{held[bit]}:{name}:{frame - held.pop(bit)}"]
    for bit, frame in held.items():
        options += ["--press", f"{frame}:{BUTTONS[bit]}:{end + 1 - frame}"]
    return options


def threads(pid):
    """Processor milliseconds used so far by thread name."""
    used, tick = {}, 1000 / os.sysconf("SC_CLK_TCK")
    for stat in Path(f"/proc/{pid}/task").glob("*/stat"):
        try:
            name, rest = stat.read_text().split("(", 1)[1].rsplit(")", 1)
        except (OSError, IndexError):
            continue        # this thread has just ended
        fields = rest.split()
        used[name] = used.get(name, 0) + (int(fields[11]) + int(fields[12])) * tick
    return used


def frames_done(path):
    """The last complete line's frame number; the log arrives in blocks."""
    try:
        with path.open("rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 400))
            lines = f.read().split(b"\n")[:-1]
        return int(lines[-1].split()[0])
    except (OSError, IndexError, ValueError):
        return 0


def measure(rows):
    wall, cpu = sorted(float(r[1]) for r in rows), sorted(float(r[2]) for r in rows)
    at = lambda values, part: values[min(len(values) - 1, int(len(values) * part))]
    slowest = wall[-max(1, len(wall) // 100):]
    return {"frames": len(wall), "average_fps": round(len(wall) * 1000 / sum(wall), 1),
            "one_percent_low_fps": round(len(slowest) * 1000 / sum(slowest), 1), "median_ms": at(wall, .5),
            "p99_ms": at(wall, .99), "worst_ms": wall[-1], "worst_frame": int(max(rows, key=lambda r: float(r[1]))[0]),
            "over_20_ms": sum(m > BUDGET for m in wall), "median_cpu_ms": at(cpu, .5)}


class Bench:
    sdl_picture = False

    def __init__(self, backend, frames):
        self.c = json.loads((ROOT / "tests/perf.json").read_text())
        port = backend.resolve()
        suffix = "" if port.name == "backend" else "-" + port.name   # a runner deletes code that another version compiled
        self.frames, self.out, cache = frames, ROOT / f"local/perf{suffix}", ROOT / f"local/perf-cache{suffix}"
        self.game = port / "games" / self.c["name"]
        self.runner = (port / f"build/native-{self.c['name']}/ps2run").resolve(strict=True)
        self.ee, self.vu = cache / "ee", cache / "vu"
        for folder in (self.ee, self.vu):
            folder.mkdir(parents=True, exist_ok=True)
        shutil.rmtree(self.out, ignore_errors=True)
        self.out.mkdir(parents=True)
        self.allowed = sorted(os.sched_getaffinity(0))

    def known(self):
        return {p.name for folder in (self.ee, self.vu) for p in folder.iterdir()}

    def run(self, scene, label, scale=1, cores=None, soft=0, limit=170):
        s, folder = self.c["scenes"][scene], self.out / label
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir()
        first, end = s["first"], s["first"] + self.frames
        env = {k: v for k, v in os.environ.items() if not k.startswith("PS2_")}
        env.update(PS2_EE_LIVE=str(self.ee), PS2_EE_LIVE_QUICK="off", PS2_EE_LIVE_REPEATED_INTERPRET="1", PS2_VU_LIVE=str(self.vu),
                   PS2_VU_LIVE_DRAIN="1", PS2_VU_CXX=shutil.which("clang++-18") or "clang++", PS2_VU_DEFER_XGKICK="1",
                   PS2_LANGUAGE="1", PS2_NO_LOG_COPY="1")
        command = [self.runner, next(p for p in (self.game / "disc").iterdir() if p.name == self.c["program"]), "--disc",
                   (ROOT / self.c["image"]).resolve(strict=True), "--pal", "--load-state", (ROOT / s["state"]).resolve(strict=True),
                   "--misses", "misses.txt", *pad(ROOT / s["inputs"], first, end)]
        if soft:
            env.update(PS2_GS="soft", PS2_TEST_DRAW_EVERY=str(soft))
            command += ["--frames", str(end + 1), "--frame-every", str(soft), "--frames-dir", folder, "--memcard", folder / "card.ps2"]
            end += 1
        else:
            env.update(PS2_GPU_BACKEND="vulkan", PS2_SCALE=str(scale), PS2_AUTO_SCALE="0", PS2_NO_LIMIT="1",
                       PS2_FRAME_LOG="frames.txt", SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
            if not self.sdl_picture:
                env["PS2_NO_SDL_PICTURE"] = "1"  # without a screen SDL would draw every picture again on the processor
            command += ["--frames", str(end), "--window", "--game-dir", folder, "--quick-dir", folder, "--no-record"]
        with (folder / "run.log").open("wb") as log:
            process = subprocess.Popen([str(c) for c in command], cwd=folder, env=env, stdout=log, stderr=subprocess.STDOUT,
                                       preexec_fn=lambda: os.sched_setaffinity(0, cores or self.allowed))
            started = last = None
            seen, now = first + SKIP, time.monotonic()
            while process.poll() is None:
                # A long gap means that the queue stopped this script together with the game: it does not count.
                before, now = now, time.monotonic()
                limit -= min(now - before, 1)
                if limit < 0:
                    process.kill()
                    process.wait()
                    raise RuntimeError(f"No end in time: {folder / 'run.log'}")
                done = frames_done(folder / "frames.txt")
                # A sample counts when the log has grown. At the very end the threads are already gone.
                if done > seen and "ps2 emulation" in (used := threads(process.pid)):
                    started, last, seen = started or (done, used), (done, used), done
                time.sleep(0.02)
            if process.returncode:
                raise RuntimeError(f"The runner ended with {process.returncode}: {folder / 'run.log'}")
        self.threads = {}
        if started and last[0] > started[0]:
            count = last[0] - started[0]
            each = {name: round((ms - started[1].get(name, 0)) / count, 1) for name, ms in last[1].items()}
            self.threads = {name: ms for name, ms in sorted(each.items(), key=lambda x: -x[1]) if ms >= 0.5}
        text, misses = (folder / "run.log").read_text(errors="replace"), folder / "misses.txt"
        if f"stopped after {end} frames" not in text or "WebGPU unavailable" in text or misses.exists() and misses.stat().st_size:
            raise RuntimeError(f"Incomplete run or no GPU: {folder / 'run.log'}")
        return folder if soft else [line.split() for line in (folder / "frames.txt").read_text().splitlines()[1:]][SKIP:]

    def verify(self):
        for scene, s in self.c["scenes"].items():
            reference = dict(reversed(line.split()) for line in (ROOT / s["reference"]).read_text().splitlines())
            folder = self.run(scene, f"verify-{scene}", soft=s["every"], limit=3000)
            seen = {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(folder.glob("frame_*.ppm"))}
            same = sum(reference.get(name) == digest for name, digest in seen.items())
            print(f"{scene}: {same} of {len(seen)} captures equal the original drive", flush=True)
            if not seen or same != len(seen):
                raise RuntimeError(f"{scene}: the recorded input does not reproduce the drive")

    def prepare(self, scales, limit):
        for scene in self.c["scenes"]:
            for scale in scales:
                for attempt in range(1, 6):
                    before = self.known()
                    rows = self.run(scene, f"prepare-{scene}-{scale}x", scale, limit=limit)
                    if self.known() == before and not sum(int(r[6]) for r in rows):
                        break
                else:
                    raise RuntimeError(f"{scene}: code was still being compiled in the fifth unmeasured run")
        print(f"caches ready: {len(self.known())} files", flush=True)

    def bench(self, scales, counts):
        results = {"allowed_cores": self.allowed, "load_before": os.getloadavg()}
        ready = self.known()
        for scene in self.c["scenes"]:
            for scale in scales:
                self.run(scene, f"warm-{scene}-{scale}x", scale)
                for count in counts:
                    cores = self.allowed[:count] if count else self.allowed
                    name = f"{scene}-{len(cores)}-cores-{scale}x"
                    for _ in range(3):
                        rows = self.run(scene, name, scale, cores)
                        paused = max(float(r[1]) for r in rows)
                        if paused < PAUSE:
                            break
                        print(f"{name}: paused for {paused / 1000:.0f} s, measuring again", flush=True)
                    else:
                        raise RuntimeError(f"{name}: paused three times")
                    if self.known() != ready or sum(int(r[6]) for r in rows):
                        raise RuntimeError(f"{name}: code was compiled or interpreted while measuring; run --prepare first")
                    results[name] = measure(rows)
                    results[name]["thread_cpu_ms_per_frame"] = self.threads
                    results[name]["over_budget"] = [t for t, ms in self.threads.items() if ms > BUDGET]
                    print(name, json.dumps(results[name]), flush=True)
        results["load_after"] = os.getloadavg()
        (self.out / "results.json").write_text(json.dumps(results, indent=2) + "\n")
        print(f"load {results['load_before'][0]:.1f} before, {results['load_after'][0]:.1f} after; {self.out}/results.json")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--backend", type=Path, default=ROOT / "local/backend")
    p.add_argument("--frames", type=int, default=500)
    p.add_argument("--cores", type=int, nargs="+", default=[0, 2], help="how many of the allowed cores; 0: all")
    p.add_argument("--scales", type=int, nargs="+", default=[1, 2])
    p.add_argument("--prepare", action="store_true")
    p.add_argument("--verify", action="store_true")
    p.add_argument("--sdl-picture", action="store_true", help="also let SDL draw the picture, as builds without no-sdl-picture.patch always do")
    a = p.parse_args()
    b = Bench(a.backend, a.frames)
    b.sdl_picture = a.sdl_picture
    if a.verify:
        b.verify()
    elif a.prepare:
        b.prepare(a.scales, 3000)
    else:
        b.bench(a.scales, a.cores)


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, subprocess.SubprocessError) as error:
        sys.exit(f"perf: {error}")
