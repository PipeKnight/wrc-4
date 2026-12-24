"""Identify a supported disc by SYSTEM.CNF, its boot ELF and its file table.

No image hash is checked: revisions are told apart by contents. Prints JSON.
usage: inspect_disc.py BACKEND IMAGE.iso [--files]
"""
import argparse
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

GAMES = {"SCES-51684": "WRC 3", "SCES-52389": "WRC 4"}


def cnf(text):
    fields = {}
    for line in text.splitlines():
        key, sep, value = line.partition("=")
        if sep:
            fields[key.strip().upper()] = value.strip()
    boot = re.fullmatch(r"cdrom0:[\\/]+([A-Z]{4})_(\d{3})\.(\d{2})(?:;1)?", fields.get("BOOT2", ""), re.I)
    if not boot:
        raise ValueError(f"No plain PS2 boot program in SYSTEM.CNF: {fields.get('BOOT2')!r}")
    prefix = boot[1].upper()
    return {"serial": f"{prefix}-{boot[2]}{boot[3]}", "program": f"{prefix}_{boot[2]}.{boot[3]}",
            "version": fields.get("VER", "unknown"), "video": fields.get("VMODE", "unknown").upper()}


def segments(elf):
    if len(elf) < 52 or elf[:7] != b"\x7fELF\x01\x01\x01" or struct.unpack_from("<HH", elf, 16) != (2, 8):
        raise ValueError("The boot program is not a little-endian MIPS executable")
    entry, start = struct.unpack_from("<II", elf, 24)
    count = struct.unpack_from("<H", elf, 44)[0]
    out = []
    for i in range(count):
        kind, offset, base, _, size, memory, flags = struct.unpack_from("<7I", elf, start + 32 * i)
        if kind == 1:
            if offset + size > len(elf):
                raise ValueError("Truncated EE load segment")
            out.append([f"{base:#010x}", size, memory, flags])
    return f"{entry:#010x}", out


def inspect(image):
    files = {name.upper(): (sector, length) for name, _, sector, length in image.files()}

    def read(name, limit):
        sector, length = files[name]
        if not 0 < length <= limit:
            raise ValueError(f"{name} has an unexpected length")
        image.file.seek(sector * 2048)
        data = image.file.read(length)
        if len(data) != length:
            raise ValueError(f"{name} is truncated")
        return data

    if "SYSTEM.CNF" not in files:
        raise ValueError("The disc has no SYSTEM.CNF")
    result = cnf(read("SYSTEM.CNF", 4096).decode("latin-1"))
    if result["program"] not in files:
        raise ValueError(f"The disc has no {result['program']}")
    elf = read(result["program"], 32 << 20)
    result["entry"], result["segments"] = segments(elf)
    result["elf_bytes"] = len(elf)
    result["elf_sha256"] = hashlib.sha256(elf).hexdigest()
    result["game"] = GAMES.get(result["serial"])
    beyond = [n for n, (s, l) in files.items() if s * 2048 + l > image.size]
    result["truncated_files"] = beyond
    table = "".join(f"{n} {l}\n" for n, (s, l) in sorted(files.items()))
    result["file_count"] = len(files)
    result["file_table_sha256"] = hashlib.sha256(table.encode()).hexdigest()
    return result, files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("backend", type=Path)
    parser.add_argument("iso", type=Path)
    parser.add_argument("--files", action="store_true")
    args = parser.parse_args()
    sys.path.insert(0, str(args.backend.resolve() / "scripts"))
    from disc import Image
    image = Image(args.iso)
    with image.file:
        result, files = inspect(image)
    print(json.dumps(result, indent=1))
    if args.files:
        for name, (sector, length) in sorted(files.items(), key=lambda f: f[1]):
            print(f"{sector:>8} {length:>11} {name}")
    if not result["game"] or result["truncated_files"]:
        raise SystemExit("Not a complete disc of a supported game")


if __name__ == "__main__":
    main()
