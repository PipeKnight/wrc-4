# WRC 4 Recomp

Static recompilation of WRC 4 (2004, Evolution Studios), Europe `SCES-52389`. Early development:
there is no release. See [status](docs/STATUS.md), [acceptance](docs/ACCEPTANCE.md) and
[what carries over from Rally Evolved](docs/CARRY-OVER.md).

You need your own disc image. Game code, assets, saves and captures stay in `local/` and out of Git.

    tools/build.sh wrc-4 IMAGE.iso
    python3 tools/probe.py local/backend wrc-4 IMAGE.iso local/qa/boot --frames 2000 --press 1900:cross:12

The build runs twice: in between it starts your disc for a second without a window to fetch the programs of the first vector unit
(`tools/vu0.py`), so that they are compiled as well.

The backend is ps2-native-recomp, pinned in `tools/backend.py`, with the patches in `patches/order.txt`.
