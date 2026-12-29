"""Take the programs of the second vector unit from the player's disc, so that the setup compiles them before the first drive.

The runner compiles such a program when the game first starts it, and interprets it until then, which is much slower. The stage that the
setup plays meets about two thirds of the starts a player meets; the others were compiled during the first drive of a stage.
The boot program is packed, but one second after power-on it lies unpacked in main memory, with all programs behind each other: one that
stays at the start of the unit's memory, and about 45 others, of which the game loads one at a time behind it. They are found by the VIF
codes that load them and recognised by their contents, so their addresses do not matter. This file holds no programs, only where the game
starts them: found by driving stages of WRC 3 and WRC 4, and completed with the starts of WRC: Rally Evolved, whose programs are partly
the same. Every program behind the first one also gets its usual start, at its head, and the places where the game goes on after a pause: they can be
read from the code, so they need no list. Method: Vector-Programs.py of the WRC: Rally Evolved port. Any other start is compiled while playing.
"""
import hashlib
import re
import struct

SIZE, FIRST = 16384, "db1094083d17ca61"  # the unit's program memory; SHA-256 (16 digits) of the program that stays
STARTS = {
    "000db1249554b20f": "F8 108 1A0 978 A20 AC8 B70 C18",
    "09e23c72be03be41": "F8 110 140 1C0 9B0 A58 B00 BA8 C50",
    "0ce114c3e284362a": "F8 108 170",
    "0d66354266a2b57e": "F8 108 1A0 938 9E0 A88 B30 BD8",
    "14244392d9bc479b": "908 9C0 A78 B30",
    "14af00bf370ea615": "F8 148",
    "19c142d1dfe275dc": "148 7A0 A90 B38 BE0 C88 D30",
    "1fd7f6d56fdf1fea": "9E0 A98 B50 C08",
    "21ea2b78521f10b9": "F8 818 988 A40 AF8 BB0",
    "2ac580e581939c7f": "F8 1D8 1F0 208 220 238 250 268 280 298 2B0 2C8 2E0 2F8 310 328 340 358 370 388 8F0 10D0 1178 1220 12C8 1370",
    "32322a04d50a1d97": "108 188 640 940 9E8 A90 B38 BE0",
    "3acc423c0b2cd7a2": "F8 108 178 1D8 1F0 208 220 238 250 268 280 298 2B0 2C8 2E0 2F8 310 328 370 388 AA0 B30 B78 BC0 C08 C98 11F8 "
                        "1238 12C8 1310 13A0 1430 19A8 19E8 1D00 1DA8 1E50 1EF8 1FA0",
    "3ae641d53828e410": "F8 108 178 1D8 1F0 208 220 238 250 268 280 298 2B0 2C8 2E0 2F8 310 328 340 358 370 388 8A0 DA8 E38 E80 EC8 "
                        "F10 FA0 1500 1540 15D0 1618 16A8 1738 1CB0 1CF0 1D10 1F60 22C8 2370 2418 24C0 2568",
    "3db326977771812a": "F8 168 190 1B8 1E0 208 230 258 DA0 DB8 E10 10D8 1180 1228 12D0 1378 16A8 16B8 16C8 16D8 16E8",
    "42277906011dc3da": "F8 108 158 190 228 748 B58 10B0 1328 15E0 1838",
    "42881b17d3fee409": "148 6A0 828 998 A50 B08 BC0",
    "48d187217a47cbe8": "0 80 E0 F8 148 3C8 790 A80 B28 BD0 C78 D20 1050 1060 1070 1080 1090",
    "4a3c41be4c04489a": "F8 108 188 1A0 1B8 1D0 1E8 200 218 628 640 9B0 A58 B00",
    "4a82e9642125d23b": "F8 148 9F0 A28 D00 DA8 E50 EF8 FA0",
    "4da091463f9e680d": "108 1A8 6D0 9C0 A68 B10 BB8 C60",
    "53654a96f4a3c71f": "F8 108 190 1B8 230 258 2D0 2F8 370 398 410 438 4B0 4D8 550 578 DF0 E98 F40 FE8 1090",
    "5ade30ecf32397db": "F8 108 188 B68 EC0 F68 1010 10B8 1160",
    "60920d1b6835a19a": "F8 148 748 A30 AD8 B80 C28 CD0 1090",
    "62cb73ba608cb492": "F8 148 9F0 A28 CF8 DA0 E48 EF0 F98",
    "816caffd5d9b0b23": "F8 148",
    "87e068d8155d142d": "168",
    "94d72fadaab47440": "F8 108 3A0",
    "9b5bd23cbb79e38f": "F8 108 3F8 7B8 928 9E0 A98 B50",
    "9bb40dc69d141a49": "F8 148 668 8B0 A20 AD8 B90 C48 1048 1068 1078 1088 1098",
    "9c55aeb0b652e875": "F8 108 188 1A0 1B8 1D0 1E8 200 218 628 640",
    "9d2f23dc8753af64": "F8 108 190 1B8 1E0 208 230 258 280 2A8 2D0 2F8 320 348 370 398 3C0 3E8 410 438 460 488 4B0 4D8 500 528 550 "
                        "578 5A0 5C8 A98 AB0 AD0 AF0 B10 B30 B50 B70 B90 BB0 BD0 BF0 C10 C30 C50 13F8 14A0 1548 15F0 1698",
    "a485f139b0b26695": "F8 388 9B0 D00 DA8 E50 EF8",
    "a53f174775071bdd": "A08 AC0 B78 C30",
    "aab3b402a6a51140": "F8 108 190 1A0 1C0 1E0 200 220 240 260 280 2A0 2C0 2E0 300 320 340 360 380 3A0 3C0 3E0 400 420 440 460 480 "
                        "4A0 4C0 4E0 500 9E0 9F8 A18 A38 A58 A78 A98 AB8 AD8 AF8 B18 B38 B58 B78 B98 1048 1358 1400 14A8 1550 15F8",
    "acafb9040c491efe": "F8 388 9B0 A08 A48 1578 1620 16C8 1770",
    "bb943e2aa844bb6e": "F8 108 1C0 3A0 9E0 A88 B30 BD8",
    "be637c0b24692658": "F8 178 180",
    "c3851df9a2ddb4c7": "F8 180 538",
    "c736a137208440cc": "F8 168 190 1B8 1E0 208 230 258 DA0 DB8 E10 10D8 1180 1228 12D0 1378 17E0 17F0 1800 1810 1820",
    "cd9daf9591fb553a": "F8 108 1A0 1C0 220 240 2A0 2C0 320 340 3A0 3C0 420 440 4A0 4C0 D20 DC8 E70 F18 FC0",
    "d737bda37221f7ed": "F8 148 738 A20 AC8 B70 C18 CC0 1080",
    "de3f51cb08bbaf37": "F8 168 170 588",
    "e225a17c3f5a31b1": "108",
    "e5d37a52ea46afb7": "10B0 10D0 10E0 10F0 1100",
    "ec48b96209cc7add": "F8 108 178 180 508",
    "f42b3e7a97ad1490": "F8",
    "f6069f148cc2ec9a": "A20 AD8 B90 C48",
    "fcfe3f261f89a45e": "F8 390",
}


def upload(memory, at):
    """Follow the MPG codes from `at`: the address in the unit's memory and the code."""
    start, code = None, b""
    while at + 4 <= len(memory):
        word, = struct.unpack_from("<I", memory, at)
        if word >> 24 != 0x4A or start is not None and (word & 0xFFFF) * 8 != start + len(code):
            break
        start = (word & 0xFFFF) * 8 if start is None else start
        size = (word >> 16 & 0xFF or 256) * 8
        code += memory[at + 4:at + 4 + size]
        at += 4 + size
        if memory[at + 3:at + 4] != b"\x4a":
            at += 4  # the next code is aligned
    return start, code


def digest(code):
    return hashlib.sha256(code).hexdigest()[:16]


def pauses(code, target):
    """The head of a program, and where it goes on after each end bit and the instruction that still runs."""
    return {target} | {target + (i + 2) * 8 for i in range(len(code) // 8 - 2) if struct.unpack_from("<I", code, i * 8 + 4)[0] >> 30 & 1}


def looks_like_code(code):
    """Data can look like an upload code. In vector code many instruction pairs do nothing in one half."""
    idle = sum(low in (0x8000033C, 0x80000000) or up & 0x7FFFFFF == 0x2FF for low, up in struct.iter_unpack("<II", code))
    return idle > len(code) // 8 * 0.08


def programs(memory):
    """File name (contents_start) and program memory of every known start."""
    first, found = None, {}
    at = 0
    while match := re.compile(rb"(?:\0\0|\x1f\0).\x4a", re.S).search(memory, at):
        at = match.start() + 1
        if match.start() % 8 != 4:
            continue
        start, code = upload(memory, match.start())
        name = digest(code)
        if start == 0 and name == FIRST:
            first = code
        elif start + len(code) <= SIZE and (name in STARTS or start and looks_like_code(code)):
            found[name] = start, code
    if not first:
        return {}
    files = {}
    for name, (start, code) in found.items():
        entries = {int(entry, 16) for entry in STARTS.get(name, "").split()}
        if start == len(first):  # loaded behind the program that stays
            entries |= pauses(code, start)
        for entry in entries:
            files[f"{name}_{entry:04X}.bin"] = ((first if start else b"").ljust(start, b"\0") + code).ljust(SIZE, b"\0")
    return files


def cut(memory, folder):
    """Write the programs from a copy of main memory where build.py compiles them. Returns how many there are."""
    files = programs(memory.read_bytes())
    folder.mkdir(parents=True, exist_ok=True)
    for name, code in files.items():
        (folder / name).write_bytes(code)
    if files:
        print(f"vu1: {len(files)} programs taken from the disc", flush=True)
    return len(files)
