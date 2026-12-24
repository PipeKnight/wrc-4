"""Open the ZIP with the support files inside the Windows program, or unpack it into a folder.

.NET stores the ZIP as a resource. The icon follows it and is larger than the 64 KB in which zipfile looks for the end of an archive.
From my Tourist Trophy port (46ab4e1)."""
import argparse
import io
from pathlib import Path
import zipfile


def open_zip(program):
    data = Path(program).read_bytes()
    return zipfile.ZipFile(io.BytesIO(data[:data.rindex(b"PK\x05\x06") + 22]))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("program", type=Path)
    p.add_argument("folder", type=Path)
    args = p.parse_args()
    with open_zip(args.program) as archive:
        archive.extractall(args.folder)


if __name__ == "__main__":
    main()
