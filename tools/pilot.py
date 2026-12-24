"""Test driver over the PS2_DRIVE hook (patches/test-driver.patch). Reads guest memory only; all control is pad input.

usage: pilot.py FIFO_FOLDER OUT --car ADDRESS [...], or --hold / --steer / --dump for fixed input and memory dumps.
Every pad word sent is logged to OUT/inputs.txt. Each reply from the runner has a timeout, so a dead runner frees its slot.
"""
import argparse
import math
import os
import select
import struct
import sys
import time
from pathlib import Path

BUTTON = {"start": 3, "up": 4, "right": 5, "down": 6, "left": 7, "l2": 8, "r2": 9, "l1": 10, "r1": 11,
          "triangle": 12, "circle": 13, "cross": 14, "square": 15}


class Guest:
    def __init__(self, folder, wait=600):
        self.wait = wait
        self.replies = os.open(folder / "replies", os.O_RDONLY | os.O_NONBLOCK)
        end = time.monotonic() + wait
        while True:
            try:
                self.commands = os.open(folder / "commands", os.O_WRONLY | os.O_NONBLOCK)
                break
            except OSError:
                if time.monotonic() > end:
                    raise SystemExit("The runner did not open its pipe")
                time.sleep(0.05)
        os.set_blocking(self.commands, True)

    def take(self, size):
        parts = []
        while size:
            if not select.select([self.replies], [], [], self.wait)[0]:
                raise SystemExit("No reply from the runner")
            data = os.read(self.replies, min(size, 1 << 20))
            if not data:
                return None
            parts.append(data)
            size -= len(data)
        return b"".join(parts)

    def frame(self):
        data = self.take(8)
        return data and struct.unpack("<Q", data)[0]

    def block(self, address, size):
        os.write(self.commands, b"R" + struct.pack("<II", address, size))
        data = self.take(size)
        if data is None:
            raise SystemExit("The runner left")
        return data

    def read(self, address, form):
        return struct.unpack("<" + form, self.block(address, struct.calcsize("<" + form)))

    def pad(self, buttons=0, steer=128, brake=0):
        os.write(self.commands, b"G" + struct.pack("<HBB", buttons, steer, brake))


def mask(names):
    return sum(1 << BUTTON[n] for n in names.split("+") if n)


CROSS, SQUARE = 1 << BUTTON["cross"], 1 << BUTTON["square"]
RATE = 50


class StagePath:
    """The stage's own path: records of 32 bytes (x, y, z, 1.5, side vector), about 5 m apart, in metres."""

    def __init__(self, guest, address, near, grip, brake, top):
        address = address or self.find(guest, near)
        kind, n, start = guest.read(address, "3I")
        if kind != 3 or not 50 <= n <= 8000:
            raise SystemExit(f"No path descriptor at {address:#x}")
        raw = guest.read(start, f"{n * 8}f")
        self.address, self.n = address, n
        self.c = c = [(raw[k * 8], raw[k * 8 + 2]) for k in range(n)]
        self.gone = [0.0]
        for i in range(1, n):
            self.gone.append(self.gone[-1] + math.dist(c[i - 1], c[i]))
        limit = []
        for i in range(n):
            p, q, r = c[max(0, i - 2)], c[i], c[min(n - 1, i + 2)]
            bend = 0.0
            if p != q != r:
                turn = math.atan2(r[1] - q[1], r[0] - q[0]) - math.atan2(q[1] - p[1], q[0] - p[0])
                bend = abs(math.remainder(turn, math.tau)) / ((math.dist(p, q) + math.dist(q, r)) / 2)
            limit.append(min(top, math.sqrt(grip / max(bend, 1e-6))))
        for i in range(n - 2, -1, -1):
            limit[i] = min(limit[i], math.sqrt(limit[i + 1] ** 2 + 2 * brake * (self.gone[i + 1] - self.gone[i])))
        self.limit = limit

    @staticmethod
    def find(guest, near):
        """The {3, count, pointer} descriptor of the path that passes closest to the car."""
        ram = guest.block(0, 32 << 20)
        best = None
        for at in range(0x100000, len(ram) - 16, 4):
            if ram[at] != 3 or ram[at + 1] or ram[at + 2] or ram[at + 3]:
                continue
            _, n, start = struct.unpack_from("<3I", ram, at)
            if not 50 <= n <= 8000 or start & 15 or not 0x100000 <= start < len(ram) - n * 32:
                continue
            points = [struct.unpack_from("<3f", ram, start + 32 * k) for k in range(n)]
            if not all(0.5 < math.dist(p, q) < 12 for p, q in zip(points[:12], points[1:12])):
                continue
            far = min(math.dist((p[0], p[2]), near) for p in points)
            if far < 20 and (best is None or far < best[0]):
                best = far, at
        if best is None:
            raise SystemExit("No stage path found in memory")
        return best[1]


class Driver:
    def __init__(self, guest, a, log):
        self.guest, self.a, self.log = guest, a, log
        self.path = self.at = self.yaw = self.last = None
        self.slow = self.back = self.still = 0
        self.done = False

    def drive(self, frame):
        m = self.guest.read(self.a.car, "16f")
        pos, right, ahead = (m[12], m[14]), (m[0], m[2]), (-m[8], -m[10])
        if self.path is None:
            self.path = StagePath(self.guest, self.a.path, pos, self.a.grip, self.a.brake, self.a.top)
            self.log.write(f"{frame} path at {self.path.address:#x}: {self.path.n} points, {self.path.gone[-1]:.0f} m\n")
        if self.done or self.last and math.dist(pos, self.last) > 100:
            if not self.done:
                self.log.write(f"{frame} finished: the game moved the car away\n")
            self.done = True
            return 0, 128
        path, c = self.path, self.path.c
        span = range(path.n) if self.at is None else range(max(0, self.at - 10), min(path.n, self.at + 25))
        self.at = at = min(span, key=lambda i: math.dist(c[i], pos))
        v = math.dist(pos, self.last) * RATE if self.last else 0.0
        self.last = pos
        yaw = math.atan2(ahead[1], ahead[0])
        rate = math.remainder(yaw - self.yaw, math.tau) * RATE if self.yaw is not None else 0.0
        self.yaw = yaw
        look, i = 5 + self.a.look * v, at
        while i < path.n - 1 and path.gone[i] - path.gone[at] < look:
            i += 1
        t = c[i][0] - pos[0], c[i][1] - pos[1]
        error = math.atan2(t[0] * right[0] + t[1] * right[1], t[0] * ahead[0] + t[1] * ahead[1])
        steer = max(-1.0, min(1.0, self.a.gain * error - self.a.damp * rate))
        stick = max(0, min(255, round(128 + 127 * steer)))
        self.still = self.still + 1 if v < 0.5 and path.gone[-1] - path.gone[at] < 200 else 0
        if self.still > 25:
            self.log.write(f"{frame} finished: stopped {path.gone[-1] - path.gone[at]:.0f} m before the end of the path\n")
            self.done = True
        allowed = path.limit[min(path.n - 1, at + 1)]
        buttons = SQUARE if v > allowed + 2 else CROSS if v < allowed else 0
        self.slow = self.slow + 1 if v < 1.5 else 0
        if self.slow > 150:
            self.slow, self.back = 0, 90
        if self.back:
            self.back -= 1
            buttons, stick = SQUARE, 256 - max(1, stick)
        if at >= path.n - 2:
            buttons, stick = 0, 128
        if frame % 10 == 0:
            self.log.write(f"{frame} m {path.gone[at]:.0f} v {v * 3.6:.0f} max {allowed * 3.6:.0f} off {math.dist(c[at], pos):.1f} "
                           f"err {error:.2f} rate {rate:.2f} stick {stick} buttons {buttons:04x} at {pos[0]:.1f},{pos[1]:.1f}\n")
        return buttons, stick


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--dump", default="", help="frames at which all 32 MB of guest memory are saved")
    p.add_argument("--hold", default="")
    p.add_argument("--steer", default="", help="FRAME:VALUE,... held until the next entry")
    p.add_argument("--car", type=lambda s: int(s, 0), help="address of the body matrix; follow the stage path")
    p.add_argument("--path", type=lambda s: int(s, 0), default=0, help="path descriptor; found by a scan without it")
    p.add_argument("--watch", action="store_true", help="with --car: only log the position, for replays")
    p.add_argument("--stop", type=int, default=1 << 60, help="from this frame on only --tap")
    p.add_argument("--tap", default="", help="FRAME:BUTTON:FRAMES,...")
    p.add_argument("--grip", type=float, default=5.0, help="sideways acceleration, m/s2")
    p.add_argument("--brake", type=float, default=3.5, help="m/s2")
    p.add_argument("--top", type=float, default=30.0, help="m/s")
    p.add_argument("--look", type=float, default=0.55, help="seconds to look ahead")
    p.add_argument("--gain", type=float, default=2.2)
    p.add_argument("--damp", type=float, default=0.25)
    a = p.parse_args()
    dumps = {int(f) for f in a.dump.split(",") if f}
    steer = sorted(tuple(map(int, s.split(":"))) for s in a.steer.split(",") if s)
    taps = [(int(f), mask(b), int(n)) for f, b, n in (s.split(":") for s in a.tap.split(",") if s)]
    guest, sent = Guest(a.folder), None
    with open(a.out / "inputs.txt", "w", 1) as inputs, open(a.out / "pilot.txt", "w", 1) as log:
        driver = Driver(guest, a, log) if a.car and not a.watch else None
        while (frame := guest.frame()) is not None:
            if frame in dumps:
                (a.out / f"ram_{frame:06d}.bin").write_bytes(guest.block(0, 32 << 20))
            if a.watch and frame % 5 == 0:
                x, y, z = guest.read(a.car + 48, "3f")
                log.write(f"{frame} {x:.3f} {y:.3f} {z:.3f}\n")
            if driver:
                pad = driver.drive(frame) if frame < a.stop else (0, 128)
            else:
                pad = mask(a.hold), next((v for f, v in reversed(steer) if frame >= f), 128)
            pad = pad[0] | sum(b for f, b, n in taps if f <= frame < f + n), pad[1]
            guest.pad(*pad)
            if pad != sent:
                inputs.write(f"{frame} {pad[0]} {pad[1]}\n")
                sent = pad


if __name__ == "__main__":
    main()
