# WRC 4 — status

## 2026-12-23 · First boot, Russian fan translation

**Disc.** `SCES-52389` v1.01 PAL, 24 files. ISO SHA-256
`fec6a81bd5b2fe3a452dad766a9329fdef6107d210a82e7262dac4716981e2bf`, boot ELF
`447ca41af0a62206979383f4aadfd2c3ee4d042ad72d683aad51b390c87a36cd` (2,262,744 bytes).
Identified by contents as a modified image: Russian text replaces English under the British flag.
It is not the reference. A second image (RAR, 2,892,953,600-byte MDF listed) could not be unpacked:
7-Zip 23.01 crashes and bsdtar 3.7.2 stops after 229 MB. Whether that archive is damaged is unknown,
and so is whether the boot ELF above matches the retail one.

**Code.** The ELF is one packed segment at `0x01300000`, entry `0x01300008`. The static pass sees
only the loader. The game itself is translated while it runs (`PS2_EE_LIVE`), as in Rally Evolved.

**Observed.** Headless software renderer, no input, 3,000 frames, 17,694,736,992 cycles, no dispatch
misses, 583,005 primitives. 30 captures: publisher texts, Evolution Studios logo, language selection
from about frame 1100, then from frame 2600 a sequence of a car on a gravel road with the WRC 4 logo.
Hashes: [boot-rus.sha256](../tests/boot-rus.sha256). One run only; repeatability is not checked.

**Not observed.** Main menu, stage, any input, saves, sound, hardware renderer.
