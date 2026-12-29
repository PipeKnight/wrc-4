"""Start the parts of the setup so that they end with it. A closed launcher ends only the program it started; the compiler or the game that prepares
itself unseen would go on for minutes, with nothing on the screen to say so."""
from contextlib import contextmanager
import os
import signal
import subprocess
import sys

# Linux and macOS: a small program of its own process group stands between the setup and the part. It ends the whole group when the setup is gone.
WATCH = """import os, signal, subprocess, sys
parent, part = int(sys.argv[1]), subprocess.Popen(sys.argv[2:])
while True:
    try:
        status = part.wait(0.5)
        break
    except subprocess.TimeoutExpired:
        if os.getppid() != parent:
            os.killpg(0, signal.SIGKILL)
sys.exit(status if status >= 0 else 128 - status)"""
_job = None


def windows_job():
    """Windows ends everything in this job as soon as this process is gone, because nobody else holds the job."""
    global _job
    if _job is not None:
        return
    import ctypes
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateJobObjectW.restype = kernel.GetCurrentProcess.restype = ctypes.c_void_p
    _job = ctypes.c_void_p(kernel.CreateJobObjectW(None, None))
    limits = (ctypes.c_uint32 * 36)()  # JOBOBJECT_EXTENDED_LIMIT_INFORMATION, 144 bytes in a 64-bit program
    limits[4] = 0x2000  # LimitFlags: JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if not (_job and kernel.SetInformationJobObject(_job, 9, limits, ctypes.sizeof(limits)) and
            kernel.AssignProcessToJobObject(_job, ctypes.c_void_p(kernel.GetCurrentProcess()))):
        print(f"The parts of the setup are not tied together (Windows error {ctypes.get_last_error()})", file=sys.stderr)


@contextmanager
def started(command, **options):
    """subprocess.Popen for a part of the setup. Leaving the block early, also by Ctrl+C, ends the part."""
    options.setdefault("stdin", subprocess.DEVNULL)  # a launcher can leave an input that Windows refuses to pass on
    if os.name == "nt":
        windows_job()
        part = subprocess.Popen(command, **options)
    else:
        part = subprocess.Popen([sys.executable, "-I", "-S", "-B", "-c", WATCH, str(os.getpid()), *map(str, command)], start_new_session=True, **options)
    try:
        yield part
    finally:
        if part.poll() is None:
            if os.name == "nt":
                part.kill()
            else:
                os.killpg(part.pid, signal.SIGKILL)
        part.wait()


def run(command, timeout=None, **options):
    """subprocess.run(..., check=True) for a part of the setup."""
    with started(command, **options) as part:
        status = part.wait(timeout)
    if status:
        raise subprocess.CalledProcessError(status, command[0])
