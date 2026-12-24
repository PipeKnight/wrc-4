# Building the Windows package on a plain Windows PC

Packages normally come from the [workflow](../.github/workflows/packages.yml). This is the way without it.

`tools/package.py` makes the same two files as the workflow: the portable EXE and the Easy Setup ZIP. It needs no disc and
no game data, compiles none of the game, and installs nothing. **It has never run on Windows yet**; only its Linux
side and the parts it shares with my Tourist Trophy port have.

## What the PC needs

| Needed | Why | Check |
| --- | --- | --- |
| 64-bit Windows 10 or 11 with .NET Framework 4 | its C# compiler builds the EXE; both are part of Windows | `Test-Path "$env:SystemRoot\Microsoft.NET\Framework64\v4.0.30319\csc.exe"` |
| Git | applies the patches to the runtime | `git --version` |
| curl | downloads the runtime's source; part of Windows | `curl.exe --version` |
| Python 3.10 or newer | runs the scripts; the portable one below is enough | `python --version` |
| Internet | one source archive from GitHub, checked against its SHA-256 | |

Not needed: administrator rights, Visual Studio, Clang, CMake, Ninja, SDL.

If there is no Python, use the portable one that players get. It is one folder and can be deleted afterwards. Its
SHA-256 is `97dae5274cc54867065e8d5a3226e48c35017ed332a0fdb0e27d5b5821961297`.

```powershell
curl.exe -fLo "$env:TEMP\rb-python.zip" https://www.python.org/ftp/python/3.13.16/python-3.13.16-embed-amd64.zip
(Get-FileHash "$env:TEMP\rb-python.zip").Hash
Expand-Archive "$env:TEMP\rb-python.zip" C:\rb\python
```

Then write `C:\rb\python\python.exe` wherever `python` stands below.

## Building

In PowerShell, in a clean checkout of the commit to package. `git status --short` must print nothing.

```powershell
git rev-parse HEAD
git status --short
python -B tools\package.py
```

It takes a minute or two and ends with two SHA-256 sums. On the way it starts the new EXE three times: for its
version, its options, and to see a wrong disc image refused. The files are in `local\packages`:

- `WRC4-Windows-x64.exe`
- `WRC4-Easy-Setup-Windows-x64.zip`, the same EXE with `recomplauncher.json`
- `SHA256SUMS`

## Checking the result without a disc

```powershell
(Get-Item local\packages\WRC4-Windows-x64.exe).VersionInfo | Format-List ProductName, CompanyName, FileVersion, ProductVersion, LegalCopyright
Get-Content local\packages\SHA256SUMS
Get-FileHash local\packages\*.exe, local\packages\*.zip
```

The publisher is `PipeKnight`, and the file has an icon in Explorer. The EXE is not signed, so SmartScreen may warn about
an unknown publisher.

## Trying the player's path

This does need the disc image. A data folder of its own keeps the test apart from a real installation.

```powershell
$exe = ".\local\packages\WRC4-Windows-x64.exe"
$disc = "D:\path\to\WRC 4.iso"
& $exe --prepare --disc $disc --data-dir C:\rb\data
& $exe --direct --disc $disc --data-dir C:\rb\data
```

`--prepare` downloads Clang (191 MB), CMake, Ninja and Python into `C:\rb\data\cache\portable`, builds the game and
prepares its vector programs. It opens no window. `--direct` starts the game.

With those tools the package can also be tested without game data, as the workflow does:

```powershell
$tools = "C:\rb\data\cache\portable"
$env:PATH = "$tools\llvm-mingw\bin;$tools\cmake\bin;$tools\ninja;$env:PATH"
$env:CXX = "clang++"
python -B tools\launcher_zip.py local\packages\WRC4-Windows-x64.exe local\check\support
python -B tools\check_package.py local\check\support
```

## If something fails

| Message | Cause |
| --- | --- |
| `git apply` reports a patch that does not apply | the checkout changed line endings; clone again, `.gitattributes` keeps them |
| `Incorrect SHA-256` | the download was cut off or changed; run it again |
| `The runtime's tool installer has changed` | the pinned runtime was updated; `portable_installer` in `tools/package.py` must follow |
| The setup stops while compiling | the last lines and `C:\rb\data\cache\setup\*\warm-*.log` say why |

To clean up, delete `local\packages`, `local\check` and `C:\rb`.
