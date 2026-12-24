#!/usr/bin/env bash
# Build and run the runner's own tests; no game data needed. A missing, failing or silent test fails this script.
# usage: tools/selftest.sh NAME   (WRC_BACKEND=<folder> for another backend)
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd); name=$1
build=${WRC_BACKEND:-$root/local/backend}/build/native-$name
[ -f "$build/build.ninja" ] || { echo "selftest: $build is not a build folder" >&2; exit 1; }
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
ninja -C "$build" -j "${PS2_JOBS:-4}" ps2spu2mixrandomtest ps2thbasetest ps2padtest ps2decodeindextest > "$work/build.log" 2>&1 || { tail -n 30 "$work/build.log"; exit 1; }

check() {   # label, text a complete run prints, command
    local label=$1 expected=$2 log=$work/test.log; shift 2
    if ! timeout 300 "$@" > "$log" 2>&1 || ! grep -q -- "$expected" "$log"; then
        echo "selftest: $label FAILED"; grep -i "fail\|error" "$log" | head -n 20 || true; tail -n 12 "$log"; exit 1
    fi
    echo "selftest: $label passed: $(grep -- "$expected" "$log" | tail -n 1)"
}
export SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
cd "$work"
check "sound mixer, saved reverb step" "SPU2 rewind: sample-exact" "$build/ps2spu2mixrandomtest" 40
check "shared texture decodes" "0 differences" "$build/ps2decodeindextest"
check "IOP threads" "thbase: [1-9][0-9]* checks, 0 failed" "$build/ps2thbasetest"
check "pad, classic layout" "pad test: [1-9][0-9]* checks, 0 failed" env PS2_PAD_PROFILE=classic "$build/ps2padtest"
check "pad, racing triggers" "pad test: [1-9][0-9]* checks, 0 failed" env PS2_PAD_PROFILE=racing-triggers "$build/ps2padtest"
check "pad, wheel layout" "wheel test: [1-9][0-9]* checks, 0 failed" env PS2_PAD_PROFILE=wheel "$build/ps2padtest"
