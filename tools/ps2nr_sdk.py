"""Reproduce the game SDK from a local checkout of PipeKnight/ps2nr."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

GAME = "wrc-4"
REV = "ddd3c2110cc079006f69af309e74f1ad96fc8ba4"
SHA256 = "dc147cd0beb9c4ba58bd5b2629db57482c2514ba1d666d2fa3bf4469113856a3"
ROOT = Path(__file__).resolve().parents[1]
NAME = f"ps2-native-recomp-{REV}"


def obtain(path):
    path = Path(path).resolve()
    if path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == SHA256:
        return path
    bundle = ROOT / "ps2nr-sdk.zip"
    if bundle.is_file():
        if hashlib.sha256(bundle.read_bytes()).hexdigest() != SHA256:
            raise RuntimeError("Bundled ps2nr SDK verification failed")
        return bundle
    src = Path(os.environ.get("PIPEKNIGHT_PS2_SOURCE", ROOT.parent / "ps2nr")).resolve()
    if not (src / ".git").exists():
        raise RuntimeError("Clone PipeKnight/ps2nr beside the game or set PIPEKNIGHT_PS2_SOURCE")
    # Execute the pinned exporter even when the working tree is ahead.
    code = subprocess.check_output(["git", "-C", src, "show", REV + ":scripts/export_backend.py"])
    subprocess.run([sys.executable, "-I", "-c",
                    "__file__='scripts/export_backend.py';exec(compile(" + repr(code) +
                    ",__file__,'exec'))", GAME, REV, path, "--sha256", SHA256], cwd=src, check=True)
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA256:
        raise RuntimeError("ps2nr archive verification failed")
    return path
