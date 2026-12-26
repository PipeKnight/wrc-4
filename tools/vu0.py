"""Fetch the programs of the first vector unit from the player's disc, so that the build can compile them.

usage: vu0.py BACKEND NAME IMAGE

The runner compiles programs of the second unit while playing, but interprets those of the first unless they are in the build.
The boot program is packed, so the block cannot be read from the disc. One second after power-on it lies unpacked in main memory,
in two parts, each behind the VIF code that loads it. Other versions of a game keep it at another address, so it is searched for by
these codes and recognised by its contents. This starts the finished build without a window, cuts the block out and stores it once per
start address, under the names the runner itself uses. The start addresses are all targets of the game's VCALLMS instructions.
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
FIRST = bytes.fromhex("000000000000004a")  # NOP, MPG: 256 instructions to address 0
BLOCKS = {  # SHA-256 of the 4 KiB block -> file names (program key, start)
    "16e0593a26ccb33913cda8b318efc46f04d1a43ca8120f86065b710413d0916c": ("269B6F81E760F05A_02A8", "F828A0A2A94ED26A_0580", "748DC0ED46D04707_05B8"),  # WRC 3 1.01
    "fdbf7d650f1d8f1a81d5833145aef277444508576f2a296297207228b0e06b68": ("E31336F43010B8DA_02A8", "F828A0A2A94ED26A_0580", "748DC0ED46D04707_05B8"),  # WRC 4 1.00 and 1.01
}


def ready(folder):
    return any(all((folder / f"{n}.bin").is_file() and hashlib.sha256((folder / f"{n}.bin").read_bytes()).hexdigest() == digest for n in names)
               for digest, names in BLOCKS.items())


def find(memory):
    """The known block in a copy of main memory: its digest and its bytes, or None."""
    at = memory.find(FIRST)
    while at >= 0:
        first = at + len(FIRST)
        code = memory[first + SPLIT:first + SPLIT + 8]
        if len(code) == 8 and code[:6] == bytes(4) + b"\0\1" and code[7] == 0x4A:  # NOP, MPG: the rest, to address 0x100
            second = first + SPLIT + 8
            block = (memory[first:first + SPLIT] + memory[second:second + 8 * (code[6] or 256)]).ljust(SIZE, b"\0")
            digest = hashlib.sha256(block).hexdigest()
            if digest in BLOCKS:
                return digest, block
        at = memory.find(FIRST, at + 1)
    return None


def cut(memory, folder):
    """Take the block out of a copy of main memory. False: no known block is there."""
    found = find(memory.read_bytes())
    if not found:
        return False
    digest, block = found
    folder.mkdir(parents=True, exist_ok=True)
    for name in BLOCKS[digest]:
        (folder / f"{name}.bin").write_bytes(block)
    print(f"vu0: {len(BLOCKS[digest])} programs taken from the disc", flush=True)
    return True


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("backend", type=Path)
    p.add_argument("name")
    p.add_argument("image", type=Path)
    a = p.parse_args()
    folder = a.backend / "games" / a.name / "vu0"
    if ready(folder):
        return 0
    with tempfile.TemporaryDirectory(dir=a.backend) as work:
        dump = Path(work).resolve() / "memory.bin"
        subprocess.run([sys.executable, "-B", TOOLS / "probe.py", a.backend, a.name, a.image, Path(work) / "run", "--soft", "--sparse",
                        "--compiled-vu", "--every", "50", "--frames", str(FRAMES)], env={**os.environ, "WRC_PS2_DUMP": str(dump)}, check=True)
        if not cut(dump, folder):
            print("vu0: unknown programs, the VU0 programs stay interpreted (slower)")
            return 0
    return 3


if __name__ == "__main__":
    sys.exit(main())
