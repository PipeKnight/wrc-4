"""The build tools for systems without any. A made-up package list, installer and server take the place of the real ones; nothing is downloaded."""
import contextlib
import functools
import hashlib
import http.server
import io
import os
from pathlib import Path
import shutil
import sys
import tempfile
import threading
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import linux_tools as tools

NAME = "Game: a [2], it's #1"  # nothing in a folder's name may matter
INSTALLER = b"""#!/bin/sh
while [ $# -gt 0 ]; do [ "$1" = -p ] && sdk=$2; [ "$1" = --root-prefix ] && root=$2; shift; done
[ "$(find "$root/pkgs/https/" -name '*.conda' | wc -l)" = 2 ] || { echo "packages are missing"; exit 1; }
mkdir -p "$sdk/bin" "$sdk/lib"; : > "$HOME/.leftover"
for name in clang++ clang ld.lld cmake ninja x86_64-conda-linux-gnu-ar; do printf '#!/bin/sh\\necho "$@"\\n' > "$sdk/bin/$name"; chmod +x "$sdk/bin/$name"; done
for name in libSDL2-2.0.so.0 libSDL3.so.0 libvulkan.so.1 libstdc++.so.6; do : > "$sdk/lib/$name"; done
"""


class Server(http.server.SimpleHTTPRequestHandler):
    """Knows ranges, and breaks off in the middle of a file as often as asked."""
    breaks, asked = 0, []

    def do_GET(self):
        data = (Path(self.directory) / self.path.lstrip("/")).read_bytes()
        first = int(self.headers.get("Range", "bytes=0-")[6:-1])
        Server.asked.append((self.path, first))
        self.send_response(206 if first else 200)
        self.send_header("Content-Length", str(len(data) - first))
        self.end_headers()
        if Server.breaks:
            Server.breaks -= 1
            data = data[:first + (len(data) - first) // 2]
        self.wfile.write(data[first:])

    def log_message(self, *_):
        pass


@unittest.skipUnless(sys.platform == "linux", "Linux only")
class LinuxTools(unittest.TestCase):
    def setUp(self):
        self.temp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        shop = self.temp / "shop"
        shop.mkdir()
        self.files = {"a.conda": os.urandom(300000), "b.conda": os.urandom(5000), "installer": INSTALLER}
        for name, data in self.files.items():
            (shop / name).write_bytes(data)
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Server, directory=shop))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.server, Server.breaks, Server.asked = server, 0, []
        self.address = f"http://127.0.0.1:{server.server_port}/"
        entries = [(f"https://{name}", hashlib.sha256(self.files[name]).hexdigest()) for name in ("a.conda", "b.conda")]
        (self.temp / "list").write_text("@EXPLICIT\n" + "".join(f"{u}#{h}\n" for u, h in entries))
        real = tools.download
        for name, value in {"LIST": self.temp / "list", "MANAGER": ("https://installer", hashlib.sha256(INSTALLER).hexdigest()),
                            "SIZE": sum(map(len, self.files.values())), "SPACE": 1,
                            "download": lambda url, *rest: real(url.replace("https://", self.address), *rest)}.items():
            self.enterContext(mock.patch.object(tools, name, value))
        self.enterContext(mock.patch.object(tools.time, "sleep"))
        (self.temp / "home").mkdir()
        self.enterContext(mock.patch.dict(os.environ, HOME=str(self.temp / "home")))
        os.environ.pop("XDG_DATA_HOME", None)
        self.lines = []

    def provide(self, missing=("Clang",)):
        with mock.patch.object(tools, "system_tools", return_value=list(missing)), contextlib.redirect_stdout(io.StringIO()):
            return tools.provide(self.temp / NAME, lambda part, text: self.lines.append((part, text)))

    def test_a_system_with_tools_fetches_nothing(self):
        path = os.environ["PATH"]
        self.assertFalse(self.provide(missing=()))
        self.assertFalse(tools.use(self.temp / NAME))
        self.assertEqual((Server.asked, os.environ["PATH"], self.lines), ([], path, []))

    def test_missing_tools_are_fetched_once_and_leave_no_copies(self):
        Server.breaks = 2
        self.assertTrue(self.provide())
        self.assertTrue(any(first for _, first in Server.asked), Server.asked)  # went on where it broke off
        home = tools.root(self.temp / NAME)
        self.assertLessEqual({f.name for f in home.iterdir()}, {"sdk", "bin", "run", "ready", "micromamba"})
        self.assertEqual([f.name for f in (self.temp / "home").rglob("*") if f.name == ".leftover"], [])
        self.assertTrue(home.is_relative_to(self.temp / "home/.local/share"))  # because of the folder's odd name
        self.assertEqual(tools.root(self.temp / "a b").parent, self.temp / "a b")
        parts = [part for part, _ in self.lines]
        self.assertEqual(parts, sorted(parts))
        self.assertIn("of 0 MB", self.lines[1][1])
        for value in (os.environ["CXX"], os.environ["CMAKE_PREFIX_PATH"], *os.environ["PATH"].split(":")[:2]):
            self.assertRegex(value, r"^[\w/ .+-]+$")
            self.assertTrue(os.path.exists(value))
        said = tools.subprocess.check_output([os.environ["CXX"], "x y.cpp"], text=True)
        self.assertIn(f"--sysroot={home}/bin/../sdk"[:12], said)
        self.assertTrue(said.strip().endswith("x y.cpp"))
        self.assertTrue(os.path.samefile(shutil.which("ar"), home / "bin/ar"))
        self.assertTrue(os.path.samefile(shutil.which("cmake"), home / "sdk/bin/cmake"))
        Server.asked.clear()
        self.assertTrue(self.provide())
        self.assertTrue(tools.use(self.temp / NAME))
        self.assertEqual(Server.asked, [])
        (home / "sdk/bin/cmake").write_text("broken")
        self.assertTrue(self.provide())
        self.assertNotEqual((home / "sdk/bin/cmake").read_text(), "broken")

    def test_without_sdl2_the_game_gets_the_one_of_the_set_but_no_graphics_library(self):
        with mock.patch.object(tools.ctypes, "CDLL", side_effect=OSError):
            self.provide()
        run = tools.root(self.temp / NAME) / "run"
        self.assertEqual({f.name for f in run.iterdir()}, {"libSDL2-2.0.so.0", "libSDL3.so.0"})
        self.assertTrue(all(f.exists() for f in run.iterdir()))

    def test_no_internet_and_damaged_files_are_explained_and_the_rest_is_kept(self):
        (self.temp / "shop/b.conda").write_bytes(b"something else")
        with self.assertRaisesRegex(RuntimeError, "arrived damaged.*goes on where it stopped"):
            self.provide()
        kept = list((tools.root(self.temp / NAME) / "packages").rglob("*.conda"))
        self.assertEqual([f.name for f in kept], ["a.conda"])
        self.server.shutdown()
        self.server.server_close()
        with self.assertRaisesRegex(RuntimeError, "could not be downloaded.*Check the internet connection"):
            self.provide()
        self.assertFalse(tools.use(self.temp / NAME))

    def test_a_system_with_tools_may_have_any_folder_names(self):
        os.environ["HOME"] = str(self.temp / "a [1]")
        self.assertIsNone(tools.root(self.temp / NAME))
        self.assertFalse(tools.use(self.temp / NAME))
        self.assertFalse(self.provide(missing=()))
        with self.assertRaisesRegex(RuntimeError, "without special characters"):
            self.provide()

    def test_too_little_space_is_said_before_the_download(self):
        with mock.patch.object(tools, "SPACE", 1 << 60), self.assertRaisesRegex(RuntimeError, "GB of free space"):
            self.provide()
        self.assertEqual(Server.asked, [])

    def test_the_real_list_is_complete(self):
        text = Path(tools.__file__).with_name("linux-sdk.explicit").read_bytes()
        self.assertEqual(hashlib.sha256(text).hexdigest(), "a7ea2849bfd095b4a25325284b61c099595b786af9304a7ce6912371f45d32bc")


if __name__ == "__main__":
    unittest.main()
