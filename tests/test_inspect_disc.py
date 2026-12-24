import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import inspect_disc as disc


class Disc(unittest.TestCase):
    def test_cnf(self):
        found = disc.cnf("BOOT2 = cdrom0:\\SCES_516.84;1\r\nVER = 1.00\r\nVMODE = PAL\r\n")
        self.assertEqual(found, {"serial": "SCES-51684", "program": "SCES_516.84",
                                 "version": "1.00", "video": "PAL"})

    def test_custom_loader(self):
        with self.assertRaises(ValueError):
            disc.cnf("BOOT2 = cdrom0:\\LOADER.ELF;1\r\n")

    def test_segments(self):
        head = b"\x7fELF\x01\x01\x01".ljust(16, b"\0") + struct.pack(
            "<HHIIIIIHHHHHH", 2, 8, 1, 0x100000, 52, 0, 0, 52, 32, 1, 0, 0, 0)
        ph = struct.pack("<8I", 1, 84, 0x100000, 0x100000, 8, 16, 5, 16)
        self.assertEqual(disc.segments(head + ph + b"\0" * 8), ("0x00100000", [["0x00100000", 8, 16, 5]]))
        with self.assertRaises(ValueError):
            disc.segments(head + ph)


if __name__ == "__main__":
    unittest.main()
