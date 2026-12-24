# WRC 4 — status

## 2026-12-24 · The refused 0xD1700-byte allocation is harmless

- **Who asks.** `IOP_SNDM.IRX`, in its sample loader (`0x3434` in the module). It first asks for one buffer of the sample's
  size. If that is refused it takes 0x8000 bytes and sends the sample to the sound chip in pieces; both ways return
  success. Rally Evolved shows the same fallback for other sizes.
- **Checked from power-on to frame 3550** with `PS2_IOP_PROBE`: 25 samples loaded, 25 finished, two refused (0xD1700 and
  0xD1670 bytes, one before each film after the logos). Both continued in 27 pieces, as many as their size needs, at
  consecutive addresses. The state at 3550 holds all 27 pieces of the second at the right place in sound memory (first
  64 bytes of each compared). The area of the first had been reused by then.
- Not known: whether a console has the memory free and takes the short way. The sound data would be the same.

## 2026-12-24 · Finishes an 11.4 km gravel stage

Quick Race, Greece SS3 Drosohori 2, start line to finish with pad input only (`tools/pilot.py`): **10:48.00**, target 06:46.49.
Two parts joined by a saved state (frames 12301–17300 and 17301–48000), software renderer, 0 misses; from 17301 on drawn
only around captures ([307 captures](../tests/drosohori-finish.sha256)). Not repeated yet. The clock had run about
79 s before the car moved, which is why the first sector is slow.

- **Splits agree with the result table.** Sectors 03:15.76, 01:53.16, 01:59.50, 01:53.40, 01:46.18 add up to the
  times shown on the road, 03:15.76, 05:08.92, 07:08.42, 09:01.82 and 10:48.00. The gap +04:01.51 is right too.
- **Steering.** The car stayed within 5.6 m of the stage path.
- **Pace notes.** Icons set beside the corners of the path (`tools/notes.py`), one picture every 100 frames: none contradicts
  the side or the severity of its corner. Bends that pass between two pictures are not covered.
- **Saved and loaded again.** Leaving the replay writes the profile to the card. 10:48.00 cannot show up under Stage High
  Scores, whose eighth place on SS3 is 06:46.50. The replay was therefore saved ("GRC SS3"); a new process from power-on
  lists it with profile aaaaa, SS3 Drosohori 2 and the Lancer, and plays it ([hashes](../tests/replay-reload.sha256)).
  Compared with the log of the original drive at a fixed shift of 2,970 frames, the car runs 0.6–0.9 m (median per 1,000
  frames) and at most 1.4 m apart over 10,500 frames, about 4 km, without growing. The reason for the offset is
  not known. The rest of the replay was not played.
- **Deferred kick and car models.** `PS2_VU_DEFER_XGKICK` 0 and 1 from the same states and input, software renderer,
  interpreted vector code; service area (frames 4300, 4500, 4700) and start line (12350) looked at. With 0 stretched
  polygons cover the scene; with 1 they are gone and no body panel is missing. The switch stays on. The shading of the
  bodywork differs a little between the two; reflections of the stray polygons would explain it, not proven.
- **Sound.** 614 s recorded: one gap of 16 ms, almost no clipping, both channels equal (correlation 1.00). Not listened to.

## 2026-12-24 · Profile survives a restart; stage path found

- **Reload.** A new process from power-on with the card written on 23 December opens the main menu with "Current Profile
  aaaaa" and does not ask for a new profile; Quick Race then starts ([26 captures](../tests/profile-reload.sha256),
  software renderer).
- **Stage path.** Same layout as WRC 3. Drosohori 2: 2,280 points, 11,362 m, descriptor `0x14755DC`; the body matrix lies at
  `0x1877410`. The shared `tools/pilot.py` follows it.
- The stage clock is correct here: 0.20 s per 10 frames.

## 2026-12-23 · v1.00 drives a gravel stage

**Reference disc.** `SCES-52389` v1.00 PAL, 24 files, ISO SHA-256
`ff51353150a0b8f8ef52104817a850d5d5a6d491264156b0e11141d8d533dc06`, boot ELF
`a160d05d8142d7a4b7955a664f6ce40f0671a2f915f22f8335da77cfdf8b1dbe` (1,288,880 bytes). The RAR passes
`unrar t`. The text is English and nothing looks modified, but there is no independent retail hash to compare with.
The Russian image below is v1.01 with a different, repacked boot program. Do not mix their caches or results.

**Code.** The boot program is packed (`0x00400000`, entry `0x00400008`), so the static pass covers the loader and
the game is translated while it runs. Coverage, rejected seeds and unsupported instructions of the unpacked
game are not measured. No dispatch misses in the runs below.

**Observed.** Headless, Vulkan renderer on the RTX 4000 at 1×, scripted pad, disposable card. Logos, language, title, intro film,
profile name, card format and profile save, main menu, Quick Race, Greece SS3 Drosohori 2 (gravel). Loading screen,
service area, start, running timer, pace-note icons, acceleration to third gear, then the unsteered car stops at the
roadside. 13,500 frames, 79,626,263,378 cycles. The same frames repeat after a clean rebuild:
[boot](../tests/boot.sha256) (30) and [Quick Race](../tests/quick-race-drosohori.sha256) (76, from a saved state at 5900).

**Fixed.**
- Quick Race stopped at `0x002D5BC0` with "unsupported delay slot": two `blez` in a row to one `jr ra`.
  [Patch](../patches/ee-dynamic-delay-slot.patch), [synthetic test](../tests/test_delay_chain.py). The `jr` case follows
  the recorded `beq` rule and is not confirmed by a console recording.
- A rebuild seeded with addresses of unpacked code jumped to 0 at frame 50 of a cold boot. `tools/build.sh`
  now clears `entries.txt`. Static translation of packed bytes can still collide with a real entry by chance.

**Open.** Not tested: a stage with
rivals in the classification, Junior WRC against the top class, championship resume, listening to the sound, software
against Vulkan pictures, speed, controllers.

**Next.** Two championship stages in a row with a save and restart in between; a tarmac stage.

## 2026-12-23 · First boot, Russian fan translation

**Disc.** `SCES-52389` v1.01 PAL, 24 files. ISO SHA-256
`fec6a81bd5b2fe3a452dad766a9329fdef6107d210a82e7262dac4716981e2bf`, boot ELF
`447ca41af0a62206979383f4aadfd2c3ee4d042ad72d683aad51b390c87a36cd` (2,262,744 bytes).
Identified by contents as a modified image: Russian text replaces English under the British flag.
It is not the reference. The second image, now the reference above, needed unrar:
7-Zip 23.01 crashes and bsdtar 3.7.2 stops after 229 MB.


**Code.** The ELF is one packed segment at `0x01300000`, entry `0x01300008`. The static pass sees
only the loader. The game itself is translated while it runs (`PS2_EE_LIVE`), as in Rally Evolved.

**Observed.** Headless, Vulkan renderer on the RTX 4000 at 1×, no input, 3,000 frames, 17,694,736,992 cycles, no dispatch
misses, 583,005 primitives. 30 captures: publisher texts, Evolution Studios logo, language selection
from about frame 1100, then from frame 2600 a sequence of a car on a gravel road with the WRC 4 logo.
Hashes: [boot-rus.sha256](../tests/boot-rus.sha256). One run only; repeatability is not checked.

**Not observed.** Main menu, stage, any input, saves, sound, software renderer.
