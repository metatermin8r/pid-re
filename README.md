# pid-re

File format documentation and parsing tools for **Pathways Into Darkness**
(Bungie Software, 1993, Macintosh). The game’s source was never released.
This repository reverse-engineers the shipped 68020 binaries and data files,
building on fan documentation written between 1994 and 2000.

Pathways Into Darkness is © Bungie Software. **This repository contains no
game code or assets.** Get your own.

---

## Credits

Leads from the Pathways community, independently checked against the bytes.
Where this documentation and theirs disagree, `docs/FORMAT.md` says so.

- **Loren Petrich** — original map format research (2000)
- **Ben Semmler** — *Torch* and its sector-behaviour notes
- **Chuck Gray** — corpse-script encryption (1994)
- **Alan Earhart** — hand-drawn level maps
- **Alain Roy** — save-game tools and the PowerPC conversion

---

## Status

Solved to implementation depth. Numbers and sites live in `docs/FORMAT.md`.

- **Maps.** 25 records of `$41C2` (16834) bytes: 450-byte header + 32×32
  16-byte sectors. Six wall words: `+0` north (Y=0), `+2` west (X=0),
  `+4` NE, `+6` NW, `+8` SE, `+$A` (10) SW. South and east are the
  neighbouring cell’s slot 0 and 1. Type 32 blocks; type 33 is draw-only
  (levels 7–15). Transition graph: 118 edges. Sector types match
  Petrich’s 2000 sheet at 100%.
- **Descriptors and tag spans.** `tag = w >> 13`. Tag 0 is never drawn.
  Tag 1: 0..`$400` (1024); tag 2: `$100` (256)..1024; tag 3: 0..`$300`
  (768); tag 4: 256..768. `$217F` (8575) is tag 1 / selector 66 /
  s1index 127 on 4101 faces (L7–15); out of range, harmless — skip.
- **Corner chamfers.** Tag 5 is the 45° chamfer (dirs 4–7, CODE 5
  @13550), not a door. Door thickness is @16202.
- **`.256` RLE and overlays.** CODE 8 @2206: `$00..$7F` repeat `n=b+3`
  (emit 3..130); `$80..$FF` literal `n=b-$7F` (emit **1..128**). Resource
  192 s1 14–17 blit a 49×48 patch at dest `$1147` (4423) via @2030. The
  11,372-byte packed tail is UNKNOWN.
- **Renderer.** HFOV `2*atan(0.8)` = 77.3196°, VFOV `2*atan(0.6)` =
  61.9275°, both viewports 272×204 and 384×288 exactly 4:3. Band =
  `((15*(depth+|lateral|/2))/view+$14)>>10` clamp 15; `view+$14` is 3 /
  5 / 7. Floor/ceiling is the A5 `-$17FA` (6138) scanline table (fade
  `$6A..$78` (106..120); `$79` (121) never emitted). Near clip 51; no
  far plane, but the cell walk stays inside a view triangle `light × 1024`
  deep, where shading is already black; textured floors and ceilings
  are in the code but switched off. `height10` is HUD metres of fall, not
  world scale. Walls are drawn column by column with
  **perspective-correct** texture (`u = num/den` per column, like
  Doom), linear `v`; the shade band is what is interpolated linearly
  across the screen, quantised to 16 bands and LFSR-dithered. Sprites
  are row-major with a per-column scale table; texels 1–15 on some
  shapes are translucency (they remap the pixel behind).
- **Automap.** Needs the Map (id 0). A 32 × 32 seen-bitmap per level
  (world `+$2318`), marked only when you enter a cell: a flood 2 / 4 / 6
  cells deep (no light / flashlight / IR goggles) in a forward cone
  that never doubles back, stopping at void, closed doors and secret
  doors. Drawn as 8 × 8 tiles from resource 190: walls joined to their
  marked neighbours, doors, ladders, bodies, save runes, a red arrow
  for the player; floor is blank. Centred on what you have seen.
- **Palette effects.** Everything is done in the colour table. Level
  changes fade to black and back over 16 ticks each way. A hit flashes
  the palette toward a colour by its damage class (red, green, yellow,
  purple, a blue ramp, a negative) and eases back one step per 8
  ticks, except class 1, which shakes the view for 40 ticks instead.
  Most creature hits flash red; Nightmares give a negative, Phantasms
  and Shocking Spheres a blue ramp, the Venomous Skitter green (with
  poison), and the Ghast shakes the view. The IR goggles tint
  everything orange by brightness. Death fades to black.
- **Doors.** World t3 at `+$39C` (924): command + position 0..`$400`
  (1024). Rate at A5 `-$8E0` (2272) `+$A` (10) — `$0C` (12) / `$11`
  (17) / `$19` (25). JT 161: position `> $200` (512) blocks (513+).
  Three-quad slab @16202.
- **Triggers.** Door open/close from the trigger dispatch (proximity
  `type_addl` 128/129/131/132/141, explicit 12/13/23, Alien Pipes 130,
  L1 chain). PID has no walk-up auto-open.
- **Time, health, status.** 1 tick = 1/60 s. HP at save `+0x0754`.
  Worn flags `+$132`..`+$137` (IR, watch, Red Cloak, flashlight, rings).
  Rest quantum `$6270` (25200); Red Cloak selects `$3138` (12600).
- **Items and Cedar Box.** Catalog 71×16 at A5 `-$14D6` (5334).
  Inventory tree at save `+0x0A30` (word 3 = next-sibling). Cedar Box
  (id 8) is JT 227 on player `+$144` (324) = 3600 ticks, not rest-gated.
- **Weapons.** Five-record table at A5 `-$810` (2064), 15 words.
  Fire is CODE 7 @16404; every weapon holds the trigger; w7 is a
  random flash, not an auto flag. Damage
  `base + (rank - cells) * base / 5`, no roll. Hitscan, M-79
  included. Overlay is tag 6, resource `128 + w2`, bottom-centre
  of a 384×288 view.
- **Saves.** `dpin` 128 initialises a new file: 2,876-byte header + 25 ×
  9,112-byte world blocks starting at byte 30,540. Live X/Y are 10-bit
  fixed point; facing is a 512-unit circle (0 = east, 128 = south).
- **Creatures.** Names are STR# 2001; world t0 `type` indexes those
  names. Catalog at A5 `-$104A` (4170), 17 × `$5C` (92); walk
  speed `+$0E`, projectile speed `+$50`. Five states, dispatch
  CODE 7 @1434. Wake is Manhattan (two JT 331 `abs` calls), not octile JT 151;
  creatures wake when drawn, when you come within 2 cells, when you
  play the Alien Pipes, or while you rest — not on gunfire or doors.
  No door opening; no kill score / treasure / drop. Gun damage falls
  by `base/5` per cell and past `rank + 5` cells it heals. Pathing
  (JT 16) is a breadth-first search in an 8 × 8 window that reads
  cell types but never walls, re-run whenever you change cell;
  creature movement has no wall test of its own. Corpse
  dialogue: 28 `scri` scripts, XOR, `scri_id = 128 + TypeAddl`. They
  are bytecode for a six-instruction interpreter (JT 21): say a line,
  prompt, jump on a per-corpse state word saved with the game, set
  it, test `dark` / `lock`, stop. Typed input matches keywords by
  Ratcliff/Obershelp similarity above 80%, and only the last word
  counts.
- **Sound.** 86 `'snd '` resources (8-bit mono). JT 95 plays an id or
  one of up to five consecutive variants at random, on one of three
  channels (yours, creatures, world). Loudness is full within a cell,
  falls linearly to a floor of 32/256 at 3.5 cells, and stereo pans
  left / right from the angle (front and back sound alike). Doors,
  weapons, creatures, crystals, potions and triggers each have a
  documented sound; the knife has none.
- **Endgame.** Trigger 22 on L17 places the Nuclear Device; it can
  only be armed on level 24, a 12-wave arena whose immune guardian
  (type 14, JT 246) becomes killable on the last wave and drops the
  Alien Gemstone. Escape is trigger 24 on the Ground Floor; six
  endings (STR# 1004) depend on the bomb time, the Radio Beacon and
  a 132-hour deadline. The Easter Egg warps to level 24.
- **Items in use.** JT 214: four potions (heal / cure, slow time,
  poison, damage shield), worn-gear toggles, the Alien Pipes. The
  Cedar Box clones its remembered item a minute after it is armed,
  or at once on rest.
- **L13.** Generated on every load: JT 164 fills the level with void
  and carves a new maze from a random seed (a randomised depth-first
  carver with 2–3 cell runs and occasional loops), then adds four
  exits, 20 Shocking Spheres, scenery and, until you have taken it,
  the Violet Crystal at the centre. The stored map is the maze for
  seed `$B400` (global seed 1); nothing dropped there survives.
- **Billboards.** `bottom = view+$0C` (12) (−614) + s1 lift (`+$C`);
  `top = bottom + s1 height` (`+$A`); width at `+$8`. No vertical clip.
  Yaw-only. Of 654 shapes: 337 lift 0, 177 negative, 140 positive
  (−240..+1050).
- **68020 inventory.** 771 functions, 355 jump-table entries, 232 A5
  globals. Decode as 68020; a 68000 decoder is silently wrong.

Levels are big-endian 68k data. Strings are Pascal (leading length
byte). Text is Mac Roman. Cell is `$400` (1024) world units.

---

## Open questions

`docs/PID_HANDOFF.md`. Short list: the unreproduced door-500 clip;
`type_addl` 134/135 (no reader); the `+$1B8` (440) poke (probable
bug); the 11,372 trailing packed bytes; JT 225 / 218 / 226;
inventory state bits 2–15; the Red Velvet Bag’s weightlessness;
WDEF 128.

---

## Contents

```
docs/FORMAT.md           spec — offsets, enums, disproven, open questions
docs/PID_HANDOFF.md      session handoff and current working state
docs/UNITY_PORT.md       DERIVED vs ACCOMMODATION for the Unity port
docs/REFERENCE_DATA.md   reference cases for testing a port against the original rules
docs/PLAYTEST.md         what only playing the original can confirm, as a checklist
docs/JOURNAL.md          how it was solved, including dead ends
formats/pid_level.ksy    Kaitai map-record parser (not the full spec)
formats/mac_traps.tsv    Mac A-line trap names and argument shapes (MIT, multiversal)
formats/symbols.tsv      function and A5-global names established in the docs
tools/export_level.py    levels → JSON
tools/level_viewer.py    levels → annotated PNGs
tools/decode_256.py      .256 decompressor (CODE 8 @2206)
tools/extract_256.py     tiles / contact sheets
tools/export_256_indices.py
                         R8 index PNGs + shade LUTs under out/
tools/save_editor.py     inspect / warp / give / equip Saved Games
tools/save_editor_gui.py inventory-tree GUI
tools/build_code_inventory.py
                         68020 function inventory (Capstone M68K_020)
tools/doc_coverage.py    how much of that inventory the docs cite
tools/build_trap_table.py
                         formats/mac_traps.tsv from multiversal defs/
tools/ghidra_import.py   Ghidra project + decompiled C (needs Ghidra 11.3+)
tools/ghidra_emulate.py  run single game functions in Ghidra's emulator
tools/check_claims.py    documented behaviour checked by running the game's code
tools/export_reference.py  known-correct cases as JSON for a port's tests (C#: tools/generated/PidReference.cs)
tools/build_symbols.py   formats/symbols.tsv from names established in the docs
tools/decrypt_scri.py    corpse-dialogue XOR
tools/extract_sounds.py  snd → WAV
reference/docs/code/inventory/
                         771-function inventory (local regenerate)
reference/docs/code/decomp/
                         decompiled C per CODE segment (local regenerate)
ghidra/                  Ghidra project (local regenerate)
```

### Reading the code

The decompiler is a reading aid; cite instructions, not its C. To
rebuild the Ghidra project and the decompiled C from your own copy:

```bash
python tools/scan_256_loader.py          # CODE resources → reference/docs/code/
python tools/build_code_inventory.py     # function inventory
python tools/expand_datainit.py          # A5 globals image → out/a5_image.bin
pip install --no-index --find-links "$GHIDRA_INSTALL_DIR/Ghidra/Features/PyGhidra/pypkg/dist" pyghidra
python tools/ghidra_import.py            # → ghidra/ and reference/docs/code/decomp/
```

Known gaps in the decompiled C: the dozen hand-written Pascal file-call
wrappers in CODE 1 (the first is JT 39) do not decompile and confuse their
callers' stacks; `switch` jump tables are not recovered; SANE
(`_FP68K`) and other selector dispatchers have no stack model.

### Running the code

`tools/ghidra_emulate.py` runs single functions from that project in
Ghidra's emulator, with no Mac or ROM. It executes the original
instructions, so a script can check a claim against what the code
actually computes. Check calibration first:

```bash
python tools/ghidra_emulate.py --calibrate        # .256 decoder + DATAINIT, must PASS
python tools/ghidra_emulate.py --call "JT 331" -- -5
python tools/ghidra_emulate.py --call "CODE 4 @4" l:600
```

From Python, `PidEmulator` gives `call()`, `alloc()`, `read()` and
`write()`, plus `init_a5()`, which runs the game's own DATAINIT. Only
Memory Manager basics and `_TickCount` are emulated. Any other trap
stops the run and names itself, so a handler can be added. The
emulator also fixes two places where Ghidra's 68020 model is wrong:
`jsr`/`jmp d16(An)` and the 64-bit `divs.l Dn,Dr:Dq` (see FORMAT.md,
"Reading the 68k / 68020 binary").

`tools/check_claims.py` holds claims from FORMAT.md as runnable
checks: the Cedar Box timer, the weapon damage formula, how a hit
changes a creature's HP, the creature pathfinder (run on the
shipped levels against the documented model, route for route), the
corpse-conversation interpreter (every script, through the game's
own decoder and interpreter), the Labyrinth generator (six seeds
cell for cell, plus a search showing the stored L13 is seed
`$B400`'s maze), sound mixing (loudness and stereo levels over
distance and angle), wall texture mapping (the game's projection
and wall drawer against true perspective), the automap (what
entering a cell marks as seen, the tile each cell gets, and the
centring), palette effects (fades, flashes, the IR tint, and
which damage class flashes what), the view triangle and cell walk
(every cell and face drawn, on all levels), occlusion trimming, the
switched-off textured floor, autoload's magazine pick, mouse
steering, the statistics dialog's numbers, the game's own CODE 2
checksum (which shows copy protection was patched out), stepping into
doors, pillars and Sentinels, the movement keys (turn, glance,
strafe), and small helpers such as max HP from points. `PidEmulator.hook()` turns a
Python function into a callable address, for routines the game
reaches through a pointer such as the Speak dialog callbacks.
Each sets up the smallest state the routine reads and prints PASS
or FAIL:

```bash
python tools/check_claims.py                  # all checks
python tools/check_claims.py creature_hit     # one check
```

---

## Getting started

You need a copy of the game. Bungie released it as freeware; Macintosh
Garden is a common source.

```bash
pip install rsrcfork

# Classic Mac files have two forks. On Windows and Linux, extract with
# `unar` rather than 7-Zip — resource forks become AppleDouble (._name)
# sidecars. rsrcfork reads those. Do not delete them.
unar Pathways.sit

python tools/export_level.py 0        # Ground Floor as JSON
python tools/export_level.py          # all 25 levels
python tools/level_viewer.py 0        # rendered PNG
```

To read maps in another language, compile `formats/pid_level.ksy`.
Everything else — renderer, doors, items, saves — is in `docs/FORMAT.md`.
