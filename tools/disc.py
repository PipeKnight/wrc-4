"""Identify a WRC 4 disc image and prepare a 2048-byte-sector copy and its boot program.

The game comes on a DVD, so an image is normally plain and used where it is. An image with raw
sectors is converted once."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))  # the portable Python does not add it
from game import EDITIONS, PROGRAM, TITLE, VERSION

# (stride, user data offset) in the order they are tried.
LAYOUTS = ((2048, 0), (2352, 24), (2352, 16), (2336, 8), (2448, 24))


class Disc:
    def __init__(self, path):
        self.file = Path(path).open("rb")
        self.size = Path(path).stat().st_size
        for self.stride, self.offset in LAYOUTS:
            if self.sector(16)[:6] == b"\x01CD001":
                break
        else:
            self.file.close()
            raise ValueError("This file is not a disc image the setup can read. Images in packed forms, such as .chd or .cso, have to be converted to .iso first")
        self.volume = self.sector(16)
        self.blocks = struct.unpack_from("<I", self.volume, 80)[0]
        lba, size = struct.unpack_from("<I4xI", self.volume, 156 + 2)
        self.files = {}
        self.walk(lba, size, "", 0)

    def sector(self, lba):
        self.file.seek(lba * self.stride + self.offset)
        return self.file.read(2048)

    def read(self, lba, size):
        data = b"".join(self.sector(lba + i) for i in range((size + 2047) // 2048))
        if len(data) < size:
            raise ValueError(f"This disc image is incomplete: it ends after {self.size / 1e6:.0f} MB, before the files that the game needs. Copy the disc or the image again")
        return data[:size]

    def walk(self, lba, size, prefix, depth):
        if depth > 8:
            raise ValueError("Directory loop")
        data = self.read(lba, size)
        for base in range(0, size, 2048):
            pos = base
            while pos < min(base + 2048, size) and data[pos]:
                length = data[pos]
                start, extent = struct.unpack_from("<I4xI", data, pos + 2)
                flags, n = data[pos + 25], data[pos + 32]
                name = data[pos + 33:pos + 33 + n]
                if name not in (b"\0", b"\1"):
                    text = prefix + name.decode("ascii", "replace").split(";")[0].upper()
                    if flags & 2:
                        self.walk(start, extent, text + "/", depth + 1)
                    else:
                        self.files[text] = (start, extent)
                pos += length

    def file_data(self, name):
        return self.read(*self.files[name])


def identify(disc):
    if "SYSTEM.CNF" not in disc.files:
        raise ValueError("No SYSTEM.CNF: not a PlayStation 2 game disc")
    cnf = disc.file_data("SYSTEM.CNF").decode("ascii", "replace")
    boot = re.search(r"^\s*BOOT2\s*=\s*cdrom0:\\?([^;\s]+)", cnf, re.M | re.I)
    if not boot:
        raise ValueError("SYSTEM.CNF has no BOOT2 program")
    program = boot[1].replace("\\", "/").upper()
    serial = re.fullmatch(r"([A-Z]{4})_(\d{3})\.(\d{2})", program)
    serial = "-".join((serial[1], serial[2] + serial[3])) if serial else None
    fields = {k.upper(): v for k, v in re.findall(r"^\s*(\w+)\s*=\s*(\S+)", cnf, re.M)}
    if serial not in EDITIONS:
        raise ValueError(f"Expected {TITLE} {', '.join(EDITIONS)}; found {serial or program}, version {fields.get('VER', 'not named')}")
    elf = disc.file_data(program)
    if elf[:4] != b"\x7fELF":
        raise ValueError(f"{program} is not an ELF program")
    complete(disc)
    return serial, program, elf, fields


def complete(disc):
    """A copy that was cut off still starts, and the game waits for ever for the first film or stage behind its end. The size that the disc states is
    no measure: a good copy may leave out the empty sectors at its end. (From my Kaido Racer port.)"""
    here, (needed, name) = disc.size // disc.stride, max((start + (size + 2047) // 2048, name) for name, (start, size) in disc.files.items() if size)
    if needed > here:
        raise ValueError(f"This disc image is incomplete: it ends after {here * 2048 / 1e6:.0f} MB, but {name} reaches to {needed * 2048 / 1e6:.0f} MB. "
                         "Copy the disc or the image again")


def other_version(elf, fields):
    """A sentence for the log if this is not the version the port was tested with. Nothing in the port depends on the version."""
    found = hashlib.sha256(elf).hexdigest()
    if found == PROGRAM:
        return None
    return (f"This disc is version {fields.get('VER', 'not named')}, program {found[:12]}. The port was tested with version {VERSION}, "
            f"program {PROGRAM[:12]}. The setup goes on; please report what does not work")


def prepare(disc, game, path, image=None):
    """Write the boot program and the disc's description; convert raw sectors to IMAGE. Returns the image the runner reads."""
    serial, program, elf, fields = identify(disc)
    game.mkdir(parents=True, exist_ok=True)
    (game / program).write_bytes(elf)
    if disc.stride == 2048:
        image = path.resolve()
    else:
        image = image or game / "disc.iso"
        part = image.with_suffix(".part")
        with part.open("wb") as out:
            for lba in range(disc.blocks):
                data = disc.sector(lba)
                if len(data) != 2048:
                    raise ValueError(f"Image truncated at sector {lba} of {disc.blocks}")
                out.write(data)
        part.replace(image)
    info = {"serial": serial, "program": program, "video": EDITIONS[serial],
            "system_cnf": fields, "elf_sha256": hashlib.sha256(elf).hexdigest(), "elf_size": len(elf),
            "sector_layout": [disc.stride, disc.offset], "volume_sectors": disc.blocks,
            "image_sectors": disc.size / disc.stride, "files": len(disc.files), "image": str(image)}
    (game / "disc.json").write_text(json.dumps(info, indent=2) + "\n")
    (game / "files.txt").write_text("".join(
        f"{lba:8} {size:10} {name}\n" for name, (lba, size) in sorted(disc.files.items(), key=lambda f: f[1])))
    return info


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("image", type=Path)
    p.add_argument("game", type=Path, nargs="?", help="output directory; only identify when omitted")
    args = p.parse_args()
    try:
        disc = Disc(args.image)
        info = prepare(disc, args.game, args.image) if args.game else dict(zip(("serial", "program"), identify(disc)))
    except ValueError as error:
        raise SystemExit(f"{TITLE}: {error}")
    print(json.dumps(info, indent=2))


if __name__ == "__main__":
    main()
