"""Fetch the programs of the first vector unit from the player's disc, so that the build can compile them.

usage: vu0.py BACKEND NAME IMAGE

The runner compiles programs of the second unit while playing, but interprets those of the first unless they are in the build.
The boot program is packed, so the block cannot be read from the disc. One second after power-on it lies unpacked in main memory,
in two parts. This starts the finished build without a window, cuts the block out and stores it once per start address, under the
names the runner itself uses. The addresses are all targets of the game's VCALLMS instructions.
Exit code 3: files written, build once more. 0: nothing to do.
"""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile

TOOLS = Path(__file__).resolve().parent
SPLIT, SIZE, FRAMES = 0x800, 4096, 60
GAMES = {  # by boot program: main memory address of both parts, bytes of the second, SHA-256 of the 4 KiB block, file names (program key, start)
    "SCES_516.84": (0x2D60D8, 0x2D68E0, 56, "16e0593a26ccb33913cda8b318efc46f04d1a43ca8120f86065b710413d0916c", ("269B6F81E760F05A_02A8", "F828A0A2A94ED26A_0580", "748DC0ED46D04707_05B8")),
    "SCES_523.89": (0x417A58, 0x418260, 56, "fdbf7d650f1d8f1a81d5833145aef277444508576f2a296297207228b0e06b68", ("E31336F43010B8DA_02A8", "F828A0A2A94ED26A_0580", "748DC0ED46D04707_05B8")),
}


def ready(folder, program):
    digest, names = GAMES[program][3:]
    files = [folder / f"{n}.bin" for n in names]
    return all(f.is_file() and hashlib.sha256(f.read_bytes()).hexdigest() == digest for f in files)


def cut(memory, program, folder):
    """Take the block out of a copy of main memory. False: it is not there."""
    first, second, rest, digest, names = GAMES[program]
    with memory.open("rb") as f:
        f.seek(first)
        block = f.read(SPLIT)
        f.seek(second)
        block += f.read(rest)
    block = block.ljust(SIZE, b"\0")
    if hashlib.sha256(block).hexdigest() != digest:
        return False
    folder.mkdir(parents=True, exist_ok=True)
    for name in names:
        (folder / f"{name}.bin").write_bytes(block)
    print(f"vu0: {len(names)} programs taken from the disc", flush=True)
    return True


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("backend", type=Path)
    p.add_argument("name")
    p.add_argument("image", type=Path)
    a = p.parse_args()
    program = next((g for g in GAMES if (a.backend / "games" / a.name / "disc" / g).is_file()), None)
    if not program:
        print("vu0: unknown boot program, the VU0 programs stay interpreted (slower)")
        return 0
    folder = a.backend / "games" / a.name / "vu0"
    if ready(folder, program):
        return 0
    with tempfile.TemporaryDirectory(dir=a.backend) as work:
        dump = Path(work).resolve() / "memory.bin"
        subprocess.run([sys.executable, "-B", TOOLS / "probe.py", a.backend, a.name, a.image, Path(work) / "run", "--soft", "--sparse",
                        "--compiled-vu", "--every", "50", "--frames", str(FRAMES)], env={**os.environ, "WRC_PS2_DUMP": str(dump)}, check=True)
        if not cut(dump, program, folder):
            print("vu0: another edition of this game, the VU0 programs stay interpreted (slower)")
            return 0
    return 3


if __name__ == "__main__":
    sys.exit(main())
