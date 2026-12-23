"""Test driver over the PS2_DRIVE hook (patches/test-driver.patch). Reads guest memory only; all control is pad input.

usage: pilot.py FIFO_FOLDER OUT [--dump F,F,...] [--hold BUTTON[+BUTTON]]
Every pad word sent is logged to OUT/inputs.txt. Each reply from the runner has a timeout, so a dead runner frees its slot.
"""
import argparse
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


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--dump", default="")
    p.add_argument("--hold", default="")
    p.add_argument("--steer", default="", help="FRAME:VALUE,... held until the next entry")
    a = p.parse_args()
    dumps = {int(f) for f in a.dump.split(",") if f}
    steer = sorted(tuple(map(int, s.split(":"))) for s in a.steer.split(",") if s)
    guest = Guest(a.folder)
    while (frame := guest.frame()) is not None:
        if frame in dumps:
            (a.out / f"ram_{frame:06d}.bin").write_bytes(guest.block(0, 32 << 20))
        value = 128
        for f, v in steer:
            if frame >= f:
                value = v
        guest.pad(mask(a.hold), value)


if __name__ == "__main__":
    main()
