"""A folder for the time being, for Python 3.9 and newer. MIT, PipeKnight.

    with scratch(build, "unseen-") as temp:
        ...

The same as tempfile.TemporaryDirectory(dir=build, prefix="unseen-", ignore_cleanup_errors=True), whose last argument came with Python 3.10; a Mac's own
Python is 3.9. What cannot be deleted at the end, such as a file that a virus scanner holds, stays there and is no error. This file needs nothing else of
the setup, so that a game with a setup of its own can take it as it is, with its test (tests/scratch_folder.py)."""
import contextlib
import shutil
import tempfile


@contextlib.contextmanager
def scratch(folder, prefix=None):
    """Gives the new folder's path as text and deletes it afterwards"""
    place = tempfile.TemporaryDirectory(dir=folder, prefix=prefix)
    try:
        yield place.name
    finally:
        try:
            place.cleanup()
        except (OSError, RecursionError):  # some versions of Python for Windows try an open file again without end
            shutil.rmtree(place.name, ignore_errors=True)
