"""Two taken branches in a row that share one `jr ra`: the instruction at the return address runs twice.

usage: test_delay_chain.py BACKEND RUNTIME_BUILD_CXXFLAGS...  (synthetic program, no game data)
Runs the same program from translated code and in the interpreter.
"""
import os
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

backend = Path(sys.argv[1]).resolve()
code = [0x24020000, 0x0C040008, 0x240C0000,      # v0 = 0; jal 100020; t4 = 0
        0x24420001, 0x3C010020, 0xAC220000,      # return address: v0 += 1; store v0 at 0x200000
        0x1000FFFF, 0,
        0x19800003, 0x19800002, 0, 0,            # blez t4, 100030; blez t4, 100030
        0x03E00008, 0x24420010]                  # 100030: jr ra; v0 += 16 (must not run)
with tempfile.TemporaryDirectory(prefix="delay-") as temp:
    work = Path(temp)
    data = bytearray(0x100)
    data[:7] = b"\x7fELF\x01\x01\x01"
    size = 4 * len(code)
    struct.pack_into("<HHIIIIIHHHHHH", data, 16, 2, 8, 1, 0x100000, 52, 0, 0, 52, 32, 1, 40, 0, 0)
    struct.pack_into("<8I", data, 52, 1, 0x100, 0x100000, 0, size, size, 5, 4)
    elf = work / "input.elf"
    elf.write_bytes(data + struct.pack(f"<{len(code)}I", *code))
    subprocess.run([backend / "build/tools/eerecomp", elf, "--out", work / "generated"], check=True, stdout=subprocess.DEVNULL)
    text = "".join(p.read_text() for p in (work / "generated").glob("*.cpp"))
    assert "run_slot(c, " in text and "unsupported delay slot" not in text, "translator still rejects the chain"
    build = work / "build"
    subprocess.run(["cmake", "-S", backend, "-B", build, "-G", "Ninja", "-DCMAKE_BUILD_TYPE=Release",
                    "-DCMAKE_CXX_COMPILER=clang++", f"-DPS2_GENERATED={work / 'generated'}"], check=True, stdout=subprocess.DEVNULL)
    subprocess.run(["cmake", "--build", build, "-j", "6", "--target", "ps2run"], check=True, stdout=subprocess.DEVNULL)
    for name, extra in (("translated", {}), ("interpreted", {"PS2_INTERP_RANGE": "00100000,00101000"})):
        env = {k: v for k, v in os.environ.items() if not k.startswith("PS2_")}
        env.update(extra, PS2_DUMP=str(work / name))
        log = subprocess.run([build / "ps2run", elf, "--frames", "3"], env=env, cwd=work, capture_output=True, text=True)
        assert "frame limit reached" in log.stdout + log.stderr, (log.stdout + log.stderr)[-2000:]
        value = struct.unpack_from("<I", (work / name).read_bytes(), 0x200000)[0]
        print(name, "v0 =", value)
        assert value == 2, name
print("Delay slot chain passed")
