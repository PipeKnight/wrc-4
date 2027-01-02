"""Build the player packages of this system from a fixed list of inputs. They contain no game data and no code made from it."""
import argparse
import os
from pathlib import Path, PurePosixPath
import plistlib
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))  # the portable Python does not add it
import backend
from build import ROOT, run
from desktop import digest
from game import EDITIONS, NAME, PROJECT, ROUTES, TITLE

NEXT = "1.0.5"  # the only place that names the version
# A release build asks for this version by name (RELEASE_VERSION, set by a manual start of the workflow). Every other build says -dev.
VERSION = NEXT if os.environ.get("RELEASE_VERSION") else NEXT + "-dev"
if os.environ.get("RELEASE_VERSION") not in (None, "", NEXT):
    raise SystemExit(f"This source is version {NEXT}, not {os.environ['RELEASE_VERSION']}: change NEXT in tools/package.py first")
APP_ID = f"io.github.PipeKnight.{NAME}"
PROFILE = ROOT / "recomplauncher.json"
PACKAGING = ROOT / "packaging"
FOLDERS = ("cmake", "runtime", "recomp", "host", "tests")  # of the runtime
TOOLS = ("tools/backend.py", "tools/build.py", "tools/desktop.py", "tools/disc.py", "tools/failure.py", "tools/game.py", "tools/linux_tools.py", "tools/linux-sdk.explicit", "tools/scratch.py", "tools/tidy.py", "tools/together.py", "tools/vu0.py", "tools/vu1.py", "tools/windows-tools.txt",
         *(f"third_party/gamecontrollerdb/{name}" for name in ("gamecontrollerdb.txt", "LICENSE", "COMMIT")))


def text(path):
    """A text input with the same bytes on every system, whatever line endings the checkout has."""
    return path.read_bytes().replace(b"\r\n", b"\n")


def stamped(name):
    """A packaging file with the version filled in."""
    kind = "development" if VERSION.endswith("-dev") else "stable"
    values = {"VERSION": VERSION, "NUMBER": NEXT, "DATE": time.strftime("%Y-%m-%d", time.gmtime()), "KIND": kind}
    return re.sub(r"@(VERSION|NUMBER|DATE|KIND)@", lambda m: values[m[1]], text(PACKAGING / name).decode()).encode()


def portable_installer(source):
    """The runtime's tool installer without its developer shell. It downloads Clang, CMake, Ninja and Python and checks their hashes."""
    script = (source / "scripts/portable.ps1").read_text(encoding="utf-8-sig")
    script = script[script.index("param("):]
    script = script.replace("$repo = Split-Path -Parent $PSScriptRoot", "$repo = Split-Path -Parent $Dir")
    # -Play: only what a finished game needs; tools/tidy.py deletes the rest after the setup
    script = script.replace("param(\n", "param(\n    [switch]$Play,\n", 1)
    script = script[:script.index("    @{ Name = 'mingit'")].rstrip().removesuffix(",") + "\n" + script[script.index(")\n# Space to have free"):]
    script = script[:script.index("    if ($tool.Name -eq 'mingit')")] + script[script.index("    Set-Content -LiteralPath (Marker $tool)"):]
    script = script[:script.index("function Write-EnvFiles")] + script[script.index("function Show-Version"):]
    script = "\n".join(line for line in script.splitlines() if not line.strip().startswith(
        ("Write-EnvFiles", "Show-Version 'bash'", "Show-Version 'busybox'", "Say 'Next:", "Say '  bash ")))
    script = script.replace("\n# Space to have free", "\nif ($Play) { $tools = @($tools | Where-Object { 'llvm-mingw', 'python' -contains $_.Name }) }\n# Space to have free", 1)
    # an update brings back CMake and Ninja only and compiles the game anew, which takes less than a first setup
    script = script.replace("            if ($free -lt $neededBytes) {", "            if (-not ($todo | Where-Object { $_.Name -eq 'llvm-mingw' })) { $neededBytes = 1GB }\n"
                            "            if ($free -lt $neededBytes) {", 1)
    for name in ("cmake", "ninja"):
        script = script.replace(f"    Show-Version '{name}'", f"    if (-not $Play) {{ Show-Version '{name}'", 1)
    script = "\n".join(line + " }" if line.startswith("    if (-not $Play) { Show-Version") else line for line in script.splitlines())
    pinned = [line.split("\t")[2] for line in (ROOT / "tools/windows-tools.txt").read_text().splitlines() if line.startswith("tool\t")]
    if len(pinned) != 3 or not all(digest in script for digest in pinned):
        raise RuntimeError("The runtime installs other tools than tools/windows-tools.txt lists; make it anew with tools/tidy.py")
    if script.count("$Play") != 4 or script.count("$neededBytes = 1GB") != 1:
        raise RuntimeError("The runtime's tool installer has changed")
    # The reason of a failure for packaging/Launcher.cs: a launcher shows only the last lines.
    say = '        Write-Host "ERROR: $($_.Exception.Message)" -ForegroundColor Red\n'
    if script.count(say) != 1:
        raise RuntimeError("The end of the runtime's tool installer has changed")
    script = script.replace(say, say + "        if ($env:SETUP_REASON) { [IO.File]::WriteAllText($env:SETUP_REASON, $_.Exception.Message) }\n")
    # Every start of the game runs this script. Its commands come from these two modules; loaded by name, before the first of them: otherwise Windows
    # PowerShell looks through the modules of the computer one by one for that command.
    first = "$ProgressPreference = 'SilentlyContinue'\n"
    if script.count(first) != 1:
        raise RuntimeError("The beginning of the runtime's tool installer has changed")
    script = script.replace(first, first + "Import-Module Microsoft.PowerShell.Management, Microsoft.PowerShell.Utility\n")
    if "bypass" in script.lower() or script.count("    @{ Name = '") != 4:
        raise RuntimeError("The runtime's tool installer has changed")
    return script + "\n"


def wanted(name):
    """Whether a file of the patched runtime belongs into a package: what the player's build reads, and the licences. Python and PowerShell scripts do not."""
    path = PurePosixPath(name)
    return name in ("CMakeLists.txt", "LICENSE") or path.parts[0] in FOLDERS and ".." not in path.parts and (
        path.suffix in (".cmake", ".cpp", ".hpp", ".h", ".wgsl", ".inc") or path.name in ("LICENSE", "NOTICE", "rcheevos-LICENSE.txt"))


def runtime_files(source):
    """The patched runtime's files that a package takes."""
    every = {f.relative_to(source).as_posix(): f for folder in ("", *FOLDERS) for f in ((source / folder).rglob("*") if folder else source.iterdir()) if f.is_file()}
    files = {name: file for name, file in every.items() if wanted(name)}
    left = {name.rsplit("/", 1)[-1]: name for name in every if name not in files}
    names = {name.rsplit("/", 1)[-1] for name in files}
    for name, file in files.items():  # an included file that stays behind would only fail in the player's build
        for include in re.findall(r'^\s*#\s*include\s*"([^"]+)"', file.read_text(encoding="utf-8", errors="replace"), re.M):
            include = include.rsplit("/", 1)[-1]
            if include in left and include not in names:
                raise RuntimeError(f"The package lacks {left[include]}, which {name} includes")
    return [files[name] for name in sorted(files)]


def support(dest, work):
    """Everything a package needs besides its entry point. The runtime is patched here, so players need no Git."""
    dest.mkdir(parents=True)
    with tempfile.TemporaryDirectory(dir=work) as temp:
        source = Path(temp) / "native"
        backend.prepare(source, work / "downloads", source_only=True)
        with zipfile.ZipFile(dest / backend.BUNDLE.name, "w") as archive:  # fixed dates: the player's build stays valid
            for file in runtime_files(source):
                archive.writestr(zipfile.ZipInfo(file.relative_to(source).as_posix()), text(file), compress_type=zipfile.ZIP_STORED)
        if os.name == "nt":
            (dest / "portable.ps1").write_text(portable_installer(source), encoding="utf-8-sig")
    for name in ("LICENSE", "patches/LICENSE", *TOOLS, *(f"tests/{r}.route" for r in ROUTES)):
        (dest / name).parent.mkdir(parents=True, exist_ok=True)
        (dest / name).write_bytes(text(ROOT / name))
    (dest / "VERSION").write_text(VERSION + "\n", newline="\n")


def smoke(program, temp):
    version = subprocess.check_output([program, "--version"], text=True).strip()
    if version != f"{TITLE} Recomp {VERSION}":
        raise RuntimeError(f"Unexpected version: {version}")
    options = subprocess.check_output([program, "--help"])
    for flag in (b"--prepare", b"--direct", b"--controls", b"--scale", b"--vsync"):
        if flag not in options:
            raise RuntimeError(f"{flag.decode()} is missing from the help of {program.name}")
    wrong = temp / "not a disc [test].iso"
    wrong.write_bytes(bytes(40 * 2048))
    check = subprocess.run([program, "--inspect-disc", "--disc", wrong], capture_output=True)
    if not check.returncode or b"Error:" not in check.stderr:
        raise RuntimeError(f"A wrong disc image was not refused: {check}")
    print(f"{program.name}: starts, lists its options and refuses a wrong disc image", flush=True)


def windows(stage, app, output):
    payload = stage / "support.zip"
    with zipfile.ZipFile(payload, "w", compression=zipfile.ZIP_STORED) as archive:  # readable for virus scanners
        for file in sorted((app / "support").rglob("*")):
            if file.is_file():
                archive.write(file, file.relative_to(app / "support"))
    compiler = Path(os.environ["SystemRoot"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    program = output / f"{NAME}-Windows-x64.exe"
    for name in ("Launcher.cs", "GameFolder.cs", "StartWindow.cs"):
        (stage / name).write_bytes(stamped(name))
    run(compiler, "/nologo", "/target:exe", "/platform:x64", "/optimize+", "/r:System.Windows.Forms.dll", "/r:System.Drawing.dll", "/r:System.IO.Compression.dll",
        "/r:System.IO.Compression.FileSystem.dll", f"/win32icon:{PACKAGING / 'icon.ico'}", f"/resource:{payload},Support", f"/out:{program}", stage / "Launcher.cs", stage / "GameFolder.cs", stage / "StartWindow.cs")
    bundle = output / f"{NAME}-Easy-Setup-Windows-x64.zip"
    with zipfile.ZipFile(bundle, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.write(program, program.name)
        archive.write(PROFILE, PROFILE.name)
    with zipfile.ZipFile(bundle) as archive:
        archive.extractall(stage / "extracted")
    if digest(stage / "extracted" / program.name) != digest(program):
        raise RuntimeError("The ZIP holds a different program")
    smoke(stage / "extracted" / program.name, stage)
    sys.path.insert(0, str(ROOT / "tests"))
    from test_tools import sectors
    for gap in (0, 3000):  # on the real disc SYSTEM.CNF lies behind the big data file
        made_up = stage / f"made up {gap}.iso"
        made_up.write_bytes(b"".join(sectors(gap=gap)))
        found = subprocess.check_output([program, "--inspect-disc", "--disc", made_up], text=True).strip()
        if found != next(iter(EDITIONS)):
            raise RuntimeError(f"A made-up disc was not recognised: {found}")
    made_up.write_bytes(b"".join(sectors(b"SLUS_207.21", gap=3000)))
    check = subprocess.run([program, "--inspect-disc", "--disc", made_up], capture_output=True, text=True)
    if not check.returncode or "SLUS_207.21;1, version" not in check.stderr:
        raise RuntimeError(f"The Windows program did not say which disc it found: {check}")
    data = stage / "made up data"  # with options but without --disc it takes the image of the last time, here the wrong one
    data.mkdir()
    for known in (False, True):
        if known:
            (data / "disc.txt").write_text(str(made_up) + "\n", encoding="utf-8")
        check = subprocess.run([program, "--prepare", "--scale", "1", "--data-dir", data], capture_output=True, text=True)
        if not check.returncode or ("SLUS_207.21" if known else "No disc image known yet") not in check.stderr:
            raise RuntimeError(f"The Windows program did not look for the disc of the last time: {check}")
    print(f"{program.name}: recognises the game wherever SYSTEM.CNF lies, and names another disc", flush=True)
    return [program, bundle]


def tree(folder):
    """Every file below FOLDER with its hash and whether it can be started, and where its links lead."""
    return {f.relative_to(folder).as_posix(): os.readlink(f) if f.is_symlink() else (digest(f), os.access(f, os.X_OK)) for f in folder.rglob("*") if f.is_symlink() or f.is_file()}


def different(one, two):
    """The files and links that are not the same in both folders, or only in one."""
    one, two = tree(one), tree(two)
    return sorted(name for name in one.keys() | two.keys() if one.get(name) != two.get(name))


def linux(stage, app, output, cache):
    (app / "AppRun").write_bytes(text(PACKAGING / "AppRun"))
    (app / "AppRun").chmod(0o755)
    (app / PROFILE.name).write_bytes(text(PROFILE))  # RecompLauncher reads it here, in the AppImage and in the tarball
    entry = app / f"usr/share/applications/{APP_ID}.desktop"
    entry.parent.mkdir(parents=True)
    entry.write_text(f"[Desktop Entry]\nType=Application\nName={TITLE} Recomp\nExec=AppRun\nIcon={PROJECT}\n"
                     "Categories=Game;SportsGame;\nTerminal=true\n")
    (app / entry.name).symlink_to(entry.relative_to(app))
    shutil.copyfile(PACKAGING / "icon.png", app / f"{PROJECT}.png")
    (app / ".DirIcon").symlink_to(f"{PROJECT}.png")
    (app / "usr/share/metainfo").mkdir(parents=True)
    (app / f"usr/share/metainfo/{APP_ID}.appdata.xml").write_bytes(stamped("appdata.xml"))
    source = "https://github.com/AppImage/"  # releases with a number: the files of "continuous" are replaced now and then, and then the hashes no longer fit
    tool = backend.fetch(cache, "appimagetool-1.9.1", source + "appimagetool/releases/download/1.9.1/appimagetool-x86_64.AppImage",
                         "ed4ce84f0d9caff66f50bcca6ff6f35aae54ce8135408b3fa33abfc3cb384eb0")
    runtime = backend.fetch(cache, "runtime-20251108-x86_64", source + "type2-runtime/releases/download/20251108/runtime-x86_64",
                            "2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d")
    tool.chmod(0o755)
    os.environ.update(ARCH="x86_64", APPIMAGE_EXTRACT_AND_RUN="1")
    image, bundle = output / f"{NAME}-Linux-x64.AppImage", output / f"{NAME}-Linux-x64.tar.gz"
    run(tool, "--runtime-file", runtime, app, image)
    with tarfile.open(bundle, "w:gz") as archive:
        archive.add(app, arcname=NAME)
    run("tar", "-xzf", bundle, "-C", stage)
    smoke(stage / NAME / "AppRun", stage)
    smoke(image, stage)  # unpacked to a temporary folder, as on a system without FUSE
    del os.environ["APPIMAGE_EXTRACT_AND_RUN"]
    subprocess.run([image.resolve(), "--appimage-extract"], cwd=stage, check=True, stdout=subprocess.DEVNULL)
    if other := different(stage / "squashfs-root", app):
        raise RuntimeError(f"{image.name} holds other files than it was made from: {', '.join(other[:9])}")
    if os.access("/dev/fuse", os.R_OK | os.W_OK) and (shutil.which("fusermount3") or shutil.which("fusermount")):
        smoke(image, stage)  # mounted, as on most players' systems
        print(f"{image.name}: also starts mounted", flush=True)
    else:
        print(f"{image.name}: NOT tried mounted, this system has no FUSE", flush=True)
    return [image, bundle]


def macos(stage, app, output):
    folder = stage / "distribution"
    contents = folder / f"{NAME}.app/Contents"
    (contents / "MacOS").mkdir(parents=True)
    (app / "support").rename(contents / "Resources")
    (contents / "Resources/AppRun").write_bytes(text(PACKAGING / "AppRun"))
    shutil.copyfile(PACKAGING / "icon.icns", contents / "Resources/icon.icns")
    run("iconutil", "-c", "iconset", "-o", stage / "check.iconset", contents / "Resources/icon.icns")  # Apple's own reader accepts it
    run("clang", "-arch", "arm64", "-mmacosx-version-min=15.0", "-Wall", "-Werror", PACKAGING / "MacLauncher.c", "-o", contents / "MacOS" / NAME)
    (contents / "Info.plist").write_bytes(plistlib.dumps({
        "CFBundleName": f"{TITLE} Recomp", "CFBundleExecutable": NAME, "CFBundleIconFile": "icon", "CFBundleIdentifier": f"io.github.pipeknight.{PROJECT}",
        "CFBundlePackageType": "APPL", "CFBundleShortVersionString": NEXT, "CFBundleVersion": "1",
        "LSMinimumSystemVersion": "15.0"}))
    run("codesign", "--force", "--sign", "-", contents.parent)
    run("codesign", "--verify", "--strict", contents.parent)
    image, bundle, mount = output / f"{NAME}-macOS-arm64.dmg", output / f"{NAME}-macOS-arm64.zip", stage / "mount"
    run("hdiutil", "create", "-quiet", "-ov", "-volname", NAME, "-srcfolder", folder, "-format", "UDZO", image)
    attach(image, mount)
    try:
        smoke(mount / f"{NAME}.app/Contents/MacOS" / NAME, stage)
    finally:
        run("hdiutil", "detach", "-quiet", mount)
    with zipfile.ZipFile(bundle, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.write(PROFILE, PROFILE.name)
        for file in sorted(contents.rglob("*")):
            if file.is_file():
                archive.write(file, file.relative_to(folder))
    run("unzip", "-q", bundle, "-d", stage / "unpacked")
    run("codesign", "--verify", "--strict", stage / f"unpacked/{NAME}.app")
    smoke(stage / f"unpacked/{NAME}.app/Contents/MacOS" / NAME, stage)
    return [image, bundle]


def attach(image, mount, tries=3, pause=5):
    """Open the finished disk image. GitHub's Mac now and then refuses it once, right after it was made. (From the Enthusia project, 0d604de.)"""
    for left in reversed(range(tries)):
        try:
            return run("hdiutil", "attach", "-readonly", "-nobrowse", "-mountpoint", mount, image)
        except subprocess.CalledProcessError as error:
            if not left:
                raise
            print(f"The disk image did not open (hdiutil {error.returncode}), {left} more {'try' if left == 1 else 'tries'}", file=sys.stderr, flush=True)
            time.sleep(pause)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path, default=ROOT / "local")
    work = p.parse_args().work.resolve()
    output = work / "packages"
    shutil.rmtree(output, ignore_errors=True)
    output.mkdir(parents=True)
    with tempfile.TemporaryDirectory(dir=work, prefix="package test [1] ") as temp:
        stage = Path(temp)
        support(stage / "AppDir/support", work)
        if sys.platform == "win32":
            files = windows(stage, stage / "AppDir", output)
        elif sys.platform == "darwin":
            files = macos(stage, stage / "AppDir", output)
        else:
            files = linux(stage, stage / "AppDir", output, work / "downloads")
    sums = "".join(f"{digest(f)}  {f.name}\n" for f in files)
    (output / "SHA256SUMS").write_text(sums, newline="\n")
    print(sums, end="")


if __name__ == "__main__":
    main()
