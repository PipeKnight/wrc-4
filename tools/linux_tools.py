"""Build tools for Linux systems that have none, such as SteamOS: Clang, CMake, Ninja and the C++ and SDL2 development files.

A system that has them all uses its own, and nothing is fetched. Otherwise the packages in linux-sdk.explicit are downloaded from conda-forge,
checked against the SHA-256 beside each address and installed below the game's own data folder (see root() for the exception). Nothing is installed into the system and no
administrator rights are needed. The list and the way to install it come from WRC: Rally Evolved Recomp (scripts/LinuxPortableTools.sh).

The file is the same in every game. A setup calls:
    use(folder)              at every start: take the tools fetched earlier, if there are any
    provide(folder, say)     before a build: take the system's tools or fetch the set; say(part from 0 to 1, text) reports the progress
Both put the tools into PATH, CC and CXX of this process."""
import ctypes
import hashlib
import http.client
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import time
import urllib.error
import urllib.request

LIST = Path(__file__).resolve().with_name("linux-sdk.explicit")
MANAGER = ("https://github.com/mamba-org/micromamba-releases/releases/download/2.9.0-0/micromamba-linux-64",
           "366cd9cd8be14df1ab8ed50352a82111082a36686b2d389fdb79a92c3fafb3e3")
SIZE = 302227439 + 18292808  # the downloads of LIST and MANAGER together, in bytes
SPACE = 4 << 30  # free space while the set is being unpacked
CORE = ("bin/clang++", "bin/ld.lld", "bin/cmake", "bin/ninja")
SDL = "libSDL2-2.0.so.0"
PLAIN = r"[\w/ .+@-]+"
# The game runs with the system's graphics driver. So it takes the Vulkan loader from the system too and carries its C++ library inside, where the
# driver cannot meet it. Only what the system lacks lies in ../run.
COMPILER = """#!/bin/sh
here=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd -P) || exit 1
sdk=$here/sdk
exec "$sdk/bin/${0##*/}" --no-default-config -Qunused-arguments --target=x86_64-conda-linux-gnu \\
    --sysroot="$sdk/x86_64-conda-linux-gnu/sysroot" --gcc-toolchain="$sdk" --ld-path="$sdk/bin/ld.lld" -isystem "$sdk/include" "-L$sdk/lib" \\
    -static-libstdc++ -static-libgcc -Wl,--exclude-libs,libstdc++.a:libgcc.a:libgcc_eh.a "-Wl,-rpath,$here/run" "$@"
"""
NOT_IN_RUN = ("libvulkan", "libGL", "libEGL", "libOpenGL", "libGLES", "libdrm", "libgbm", "libstdc++", "libgcc_s", "libasan", "libtsan", "libubsan", "liblsan")


def root(folder):
    """Where the set lies: below the game's folder, or in the player's own data folder if the path has characters such as : , [ ] in it. CMake does not
    work from such a place, and PATH cannot hold it. The game itself may lie anywhere. None if both are unfit."""
    name = "linux-tools-" + hashlib.sha256(LIST.read_bytes()).hexdigest()[:16]
    folder = Path(folder).absolute()
    if re.fullmatch(PLAIN, str(folder)):
        return folder / name
    for place in (os.environ.get("XDG_DATA_HOME", ""), os.path.expanduser("~/.local/share")):
        if place.startswith("/") and re.fullmatch(PLAIN, place):
            return Path(place) / "game-build-tools" / hashlib.sha256(os.fsencode(folder)).hexdigest()[:12] / name
    return None


def system_tools():
    """What this system lacks for a build; an empty list means that its own tools do."""
    compiler = shutil.which(os.environ.get("CXX", "clang++"))
    missing = [name for name, there in (("Clang", compiler), ("CMake", shutil.which("cmake")), ("Ninja", shutil.which("ninja")),
                                    ("ar", shutil.which("ar") or shutil.which("llvm-ar"))) if not there]
    if compiler:
        try:
            test = subprocess.run([compiler, "-x", "c++", "-", "-o", os.devnull, "-lSDL2"], input="#include <vector>\n#include <SDL2/SDL.h>\n#undef main\n"
                                  "int main() { return std::vector<int>(1).size() + SDL_WasInit(0); }\n", capture_output=True, text=True, timeout=120)
            works = not test.returncode
        except (OSError, subprocess.SubprocessError):
            works = False
        if not works:
            missing.append("the C++ and SDL2 development files")
    return missing


def sha256(path):
    value = hashlib.sha256()
    with path.open("rb") as file:
        while block := file.read(1 << 20):
            value.update(block)
    return value.hexdigest()


def fingerprint(folder):
    """Names, modes, link targets and contents of everything below a folder."""
    value = hashlib.sha256()
    for path in sorted(Path(folder).rglob("*")):
        mode = path.lstat().st_mode
        content = os.readlink(path) if stat.S_ISLNK(mode) else sha256(path) if stat.S_ISREG(mode) else ""
        value.update(f"{path.relative_to(folder)}\0{stat.S_IFMT(mode) | mode & 0o111:o}\0{content}\0".encode("utf-8", "surrogateescape"))
    return value.hexdigest()


def download(url, expected, target, arrived):
    """Fetch one file, going on where an earlier try stopped. arrived(bytes) is told what came in; a negative number takes it back."""
    if target.is_file():
        if sha256(target) == expected:
            arrived(target.stat().st_size)
            return
        target.unlink()
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(target.name + ".part")
    have = part.stat().st_size if part.is_file() else 0
    arrived(have)
    for attempt in range(5):
        if attempt:
            time.sleep(2 ** attempt)
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "game-setup", **({"Range": f"bytes={have}-"} if have else {})})
            with urllib.request.urlopen(request, timeout=30) as answer, part.open("ab" if have and answer.status == 206 else "wb") as file:
                if have and answer.status != 206:  # the server sends it from the start
                    arrived(-have)
                    have = 0
                total = have + int(answer.headers.get("Content-Length") or 0)
                while block := answer.read(1 << 18):
                    file.write(block)
                    have += len(block)
                    arrived(len(block))
                if have < total:  # Python says nothing about it
                    raise OSError("the connection broke off")
        except (OSError, http.client.HTTPException) as error:
            reason = error
            if not (isinstance(error, urllib.error.HTTPError) and error.code == 416):  # 416: nothing is left to fetch
                continue
        if sha256(part) == expected:
            part.replace(target)
            return
        reason = "a file arrived damaged"
        arrived(-have)
        have = 0
        part.unlink()
    raise RuntimeError(f"The build tools could not be downloaded from {url.split('/')[2]} ({reason}). Check the internet connection and start the "
                       "setup again; it goes on where it stopped")


def packages():
    for line in LIST.read_text().splitlines():
        if line.startswith("https://"):
            url, _, expected = line.partition("#")
            yield url, expected


def install(home, say):
    if home.is_symlink():
        raise RuntimeError(f"{home} is a link; remove it and start the setup again")
    home.mkdir(parents=True, exist_ok=True)
    for name in ("ready", "sdk", "mamba", "run", "bin"):  # left by an interrupted or damaged installation; the downloads stay
        path = home / name
        shutil.rmtree(path) if path.is_dir() and not path.is_symlink() else path.unlink(missing_ok=True)
    if (free := shutil.disk_usage(home).free) < SPACE:
        raise RuntimeError(f"The build tools need {SPACE >> 30} GB of free space while they are unpacked; {home} has {free / (1 << 30):.1f} GB")
    count = shown = 0

    def arrived(size):
        nonlocal count, shown
        count += size
        if count - shown >= 5_000_000 or count == SIZE != shown:
            shown = count
            say(0.8 * min(1, count / SIZE), f"Downloading build tools, {count // 1_000_000} of {SIZE // 1_000_000} MB")
    say(0, f"This system has no build tools. Downloading them once, {SIZE // 1_000_000} MB, about 1.5 GB on the disk")
    download(*MANAGER, home / "micromamba", arrived)
    for url, expected in packages():
        download(url, expected, home / "packages/https" / url.removeprefix("https://"), arrived)
    (home / "micromamba").chmod(0o755)
    say(0.8, "Installing the build tools")
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("CONDA", "MAMBA", "LD_"))}
    (home / "mamba").mkdir()
    (home / "mamba/pkgs").symlink_to("../packages")  # where it looks by itself
    env.update(HOME=str(home / "mamba"), XDG_CACHE_HOME=str(home / "mamba/cache"))
    done = subprocess.run([home / "micromamba", "--no-rc", "--root-prefix", home / "mamba", "create", "--yes", "--offline", "--no-pyc", "--safety-checks", "enabled", "--extra-safety-checks",
                           "-p", home / "sdk", "--file", LIST], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          text=True, errors="replace")
    if done.returncode or not all(os.access(home / "sdk" / name, os.X_OK) for name in CORE):
        raise RuntimeError("The build tools could not be installed:\n" + "\n".join(done.stdout.splitlines()[-12:]))
    (home / "bin").mkdir()
    for name in ("clang++", "clang"):
        (home / "bin" / name).write_text(COMPILER)
        (home / "bin" / name).chmod(0o755)
    for file in (home / "sdk/bin").glob("x86_64-conda-linux-gnu-*"):  # ar and its like go by a longer name there, which CMake does not look for
        if (name := file.name.removeprefix("x86_64-conda-linux-gnu-")) in ("ar", "ranlib", "nm", "strip", "objcopy", "objdump", "readelf"):
            (home / "bin" / name).symlink_to(Path("../sdk/bin") / file.name)
    say(0.95, "Checking the build tools")
    part = home / "ready.part"
    part.write_text(f"{home}\n{fingerprint(home / 'sdk')}\n")
    part.replace(home / "ready")
    for name in ("packages", "mamba"):  # only needed for the installation
        shutil.rmtree(home / name, ignore_errors=True)
    print("Build tools installed", flush=True)


def activate(home):
    try:
        ctypes.CDLL(SDL)
    except OSError:  # the system has no SDL2 for the game: take the one of the set, with everything it opens, but none of the graphics libraries
        if not (home / "run" / SDL).exists():
            (home / "run").mkdir(exist_ok=True)
            for file in (home / "sdk/lib").glob("*.so*"):
                if not file.name.startswith(NOT_IN_RUN) and not (home / "run" / file.name).is_symlink():
                    (home / "run" / file.name).symlink_to(Path("../sdk/lib") / file.name)
    path = os.pathsep.join((str(home / "bin"), str(home / "sdk/bin")))
    if not os.environ.get("PATH", "").startswith(path):
        os.environ["PATH"] = path + os.pathsep + os.environ.get("PATH", os.defpath)
    os.environ.update(CC=str(home / "bin/clang"), CXX=str(home / "bin/clang++"), CMAKE_PREFIX_PATH=str(home / "sdk"))


def use(folder):
    """Take the tools fetched earlier. Quick enough for every start."""
    home = root(folder)
    if home and (home / "ready").is_file() and all(os.access(home / name, os.X_OK) for name in ("bin/clang++", *("sdk/" + name for name in CORE))):
        activate(home)
        return True
    return False


def provide(folder, say):
    """Everything a build needs: from the system if it has it all, otherwise the fetched set, whole and unchanged."""
    home = root(folder)
    if not home or not (home / "ready").is_file():
        missing = system_tools()
        if not missing:
            return False
        print("Not on this system: " + ", ".join(missing), flush=True)
        if os.uname().machine != "x86_64":
            raise RuntimeError(f"This system lacks {', '.join(missing)}; the README says how to install them")
        if not home:
            raise RuntimeError(f"The build tools do not work in {folder}. Choose a data folder without special characters in its name")
        install(home, say)
    elif (home / "ready").read_text().splitlines() != [str(home), fingerprint(home / "sdk")] or (home / "bin/clang++").read_text() != COMPILER:
        print("The build tools were moved or changed; installing them again", flush=True)
        install(home, say)
    activate(home)
    return True
