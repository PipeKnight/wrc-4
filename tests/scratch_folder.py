"""The folder for the time being (scratch.py). On a Mac it runs a second time with Apple's own Python, which is 3.9 and the one that many players have.

    python tests/scratch_folder.py      scratch.py is looked for in ../scripts, as in ps2nr, and in ../tools, as in the games"""
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import warnings

HERE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HERE / "scripts"), str(HERE / "tools")]
from scratch import scratch  # noqa: E402

APPLE = "/usr/bin/python3"
failed = 0


def check(ok, what, more=""):
    global failed
    failed += not ok
    print("ok  " if ok else "FAIL", what, "" if ok else f"\n{more}", flush=True)


def main():
    print(f"Python {sys.version.split()[0]}", flush=True)
    warnings.simplefilter("error")  # nothing may be left for Python to tidy up by itself
    with tempfile.TemporaryDirectory(prefix="scratch ü ") as folder:
        folder = Path(folder)
        with scratch(folder) as plain, scratch(folder, "unseen-") as named:
            check(isinstance(plain, str) and Path(plain).parent == folder and Path(plain).match("tmp????????"), "the usual name", plain)
            check(Path(named).name.startswith("unseen-") and Path(named).is_dir(), "a name with a beginning of its own", named)
            (Path(named) / "a/b").mkdir(parents=True)
            kept = Path(named) / "a/b/write-protected"
            kept.write_text("x")
            kept.chmod(stat.S_IREAD)
        check(not list(folder.iterdir()), "both are gone, a write-protected file too", str(list(folder.iterdir())))

        try:
            with scratch(folder) as temp:
                raise KeyError("its own")
        except KeyError as error:
            check(error.args == ("its own",) and not Path(temp).exists(), "an error inside comes out as it was, and the folder is gone")

        with scratch(Path(folder)) as temp:
            os.rmdir(temp)
        check(not Path(temp).exists(), "a folder that somebody else deleted is no error")

        locked = None
        if os.name == "nt":  # an open file cannot be deleted
            with scratch(folder) as temp:
                locked = (Path(temp) / "open").open("w")
                (Path(temp) / "other").write_text("x")
            check((Path(temp) / "open").exists() and not (Path(temp) / "other").exists(), "what somebody holds stays without an error, the rest goes", str(list(Path(temp).iterdir())))
            locked.close()
        elif os.geteuid():  # root may delete everything. Nothing can be deleted from a folder whose parent is write-protected
            outer = folder / "closed"
            outer.mkdir()
            try:
                with scratch(outer) as temp:
                    (Path(temp) / "other").write_text("x")
                    outer.chmod(0o500)
                check(Path(temp).exists() and not (Path(temp) / "other").exists(), "what cannot be deleted stays without an error, the rest goes", temp)
            finally:
                outer.chmod(0o700)

    if sys.platform == "darwin" and os.path.realpath(sys.executable) != os.path.realpath(APPLE) and "--once" not in sys.argv:
        check(subprocess.run([APPLE, "-B", __file__, "--once"]).returncode == 0, "the same with Apple's Python")
    print(f"scratch folder: {failed} failed", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
