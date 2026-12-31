"""What a failed setup says at its very end. A launcher shows only the last lines, and a player's report carries the newest .log: so both end with the
reason, the first error of the build, and what this computer tells about a program that was stopped.

The idea and the Windows error codes come from WRC: Rally Evolved Recomp (scripts/SetupError.cs). The file is the same in every game with
tools/desktop.py. A setup calls:
    raise BuildError(text, said)       when the build ended with an error; said holds the lines it printed
    refused(file)                      after the build: why the system does not start this program, or None
    lines(error, programs, folder)     for the last lines; they begin with BEGIN, by which the entry programs find them in the log"""
import errno
import os
from pathlib import Path
import re
import shutil
import subprocess

BEGIN = "The setup stopped: "
SPACE = 500 << 20  # less than this left on the drive is worth a line
ERROR = re.compile(r"\berror:|cmake error|permission denied|access is denied|no such file|no space left|createprocess|cannot execute|exec format error|^killed", re.I)
NOISE = re.compile(r"progress |stopped: |failed: |ninja: build stopped|traceback |\[\d+/\d+\] ", re.I)
MEMORY = re.compile(r"^killed|command: killed|out of memory|bad_alloc|memory exhausted", re.I | re.M)


class BuildError(RuntimeError):
    def __init__(self, text, said=()):
        super().__init__(text)
        self.said = [line.rstrip() for line in said]


def first_error(said):
    """The line of a build that says what went wrong. ninja prints "FAILED:" and the whole command in front of it."""
    for at, line in enumerate(said):
        if ERROR.search(line) and not NOISE.match(line):
            if re.match(r"cmake error.*:\s*$", line, re.I):  # CMake puts the text below
                line = line.rstrip() + " " + next((more.strip() for more in said[at + 1:] if more.strip()), "")
            return line.strip()
    return next((line.strip() for line in reversed(said) if line.strip() and not NOISE.match(line)), None)


def explain(error, name="a program"):
    """Plain words for an error of the system, or None when its own say enough."""
    code = getattr(error, "winerror", None)
    if code == 5:  # usually a security program, but not always
        return f"Windows refused to start or change {name} (error 5, access denied). A security program, such as a virus scanner, may have stopped it"
    if code in (225, 226):
        return f"A virus scanner on this computer stopped {name} (Windows error {code})"
    if code in (577, 1260, 4551):  # code integrity, group policy, application control
        return f"A security feature of Windows, such as Smart App Control, stopped {name} (Windows error {code})"
    if code in (39, 112) or getattr(error, "errno", None) == errno.ENOSPC:
        return "The drive is full"
    return None


def refused(file):
    """Windows is asked for the program without letting it run a single instruction."""
    file = Path(file)
    if not file.is_file():
        return None
    if os.name == "nt":
        try:
            part = subprocess.Popen([str(file)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000004)  # no window, suspended
        except OSError as error:
            return explain(error, file.name) or f"Windows does not start {file.name}: {error}"
        part.kill()
        part.wait()
    elif os.statvfs(file).f_flag & getattr(os, "ST_NOEXEC", 0):
        return f"The system starts no programs from the drive of {file.name} (it is mounted with noexec). Choose a folder on another drive"
    elif not os.access(file, os.X_OK):
        return f"The system does not let {file.name} start"
    return None


def lines(error, programs=(), folder=None):
    """The lines to end with, the reason first."""
    text = str(error).strip()
    plain = text and isinstance(error, (RuntimeError, ValueError, OSError, subprocess.SubprocessError))
    found = [BEGIN + (text if plain else f"{type(error).__name__} {text}".strip())]
    said = getattr(error, "said", [])
    if first := first_error(said):
        found.append(f"The first error of the build: {first}")
    more = [explain(error)]
    if MEMORY.search("\n".join(said)):
        more.append("The system stopped the compiler, as it does when the memory runs out. Close other programs and start the setup again")
    if not isinstance(error, ValueError):  # a wrong file has nothing to do with this computer
        more += [refused(file) for file in programs if file]
        try:
            free = shutil.disk_usage(folder).free if folder else SPACE
            if free < SPACE:
                more.append(f"Only {free >> 20} MB are free on the drive of {folder}")
        except OSError:
            pass
    found += [line for line in dict.fromkeys(more) if line and line not in found[0]]
    home = str(Path.home())
    return [" ".join((line.replace(home, "~") if len(home) > 3 else line).split())[:400] for line in found]
