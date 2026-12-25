#!/usr/bin/env bash
# Translate and build one disc with the pinned backend. Everything stays under local/.
# usage: tools/build.sh NAME IMAGE.iso [port.sh options]
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd); name=$1 iso=$2; shift 2
backend=${WRC_BACKEND:-$root/local/backend}  # another directory leaves a running build alone
python3 -B "$root/tools/backend.py" "$backend" --downloads "${PS2_DOWNLOADS:-$root/local/downloads}"
python3 -B "$root/tools/inspect_disc.py" "$backend" "$iso"
cd "$backend"
chmod +x scripts/*.sh  # zipfile drops the mode bits
# The boot program is packed. Addresses the runner learned from unpacked code must not seed the static pass.
rm -f "games/$name/entries.txt"
PS2_JOBS=${PS2_JOBS:-6} bash scripts/port.sh "$name" "$iso" --native-only "$@"
# The first vector unit's programs come out of the finished build (tools/vu0.py); a second pass compiles them in.
code=0; python3 -B "$root/tools/vu0.py" "$backend" "$name" "$iso" || code=$?
[ "$code" = 0 ] && exit 0
[ "$code" = 3 ] || exit "$code"
# The start in between has learned again: with those addresses this pass would translate packed data as code (WRC 4: a jump to 0 at frame 50).
rm -f "games/$name/entries.txt"
PS2_JOBS=${PS2_JOBS:-6} bash scripts/port.sh "$name" "$iso" --native-only "$@"
