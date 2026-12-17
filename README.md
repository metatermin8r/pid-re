# pid-re

Reverse engineering of **Pathways Into Darkness**, Bungie's 1993
first-person game for the Macintosh. Its source code was never
released. This repository documents how the game works, read from the
shipped 68020 code and data files, and holds the tools that read them.

The goal is an open-source reimplementation in the spirit of
Daggerfall Unity: a new engine that plays the original game from data
you supply yourself. These docs are the specification it is built from.

---

## Credits

Pathways Into Darkness was written and designed by Jason Jones, with
graphics by Colin Brent, and published by Bungie Software in 1993.

This project stands on the work of the players who took the game apart
in the 1990s, with hex editors, ResEdit and no source code, and shared
what they found on Usenet and in the Mac shareware archives. Some of
them wrote to Jason Jones to learn how the game worked, so they could
build better tools for it. Their notes were the first map of the files.
Every field they named was checked against the game's code before it
went into these docs, and `docs/FORMAT.md` says where the code
disagrees. None of their code is used here.

- **Alain Roy** wrote Pathways Into Cheating, a saved-game editor, and
  thanked "Jason for his help" in its Read Me. The game's own credits
  name him with Jason Jones for the Power Macintosh version.
- **Chuck Gray** worked out how the dead soldiers' conversation scripts
  are encrypted, and posted every one of them (January 1994).
- **Pou Lee** catalogued the items and the saved-game fields, and
  **Micah Anderson** edited that work into the item cheat file (1993),
  with **Gabriele Callari**'s find of where a save keeps the elapsed
  time.
- **Alan Earhart** drew a map of every level, with notes on each
  level's items, height and save codes.
- **Loren Petrich** decoded the level format of the Maps file in
  PIDMapReader (2000), and identified the `.256` shape resources by
  swapping them and seeing what changed.
- **Ben Semmler** built Torch (2000), a level editor on Petrich's
  reader, and sorted out the sector types and most of the texture
  fields.
- **David Reevely**'s FAQ and walkthrough (1994) was one of the checks
  on what each level holds.
- **W'rkncacnter**'s AOPID, the Aleph One conversion of the game, was
  the reference for checking decoded art.

---

## Where it stands

The reverse engineering is complete. Every gameplay system, dialog
and player-visible part of the Mac shell has been read from the code.
`docs/FORMAT.md` cites every one of the 749 functions in the game's
own code (the Think C runtime aside) by segment and offset, and
`formats/symbols.tsv` gives every function and every global a name.
`tools/check_claims.py` runs 46 checks that execute the game's own
code and compare it with what the docs say.

A few things can only be settled by playing the original, such as
three creature types that have no name in the game and were never
seen in play. `docs/PID_HANDOFF.md` lists
them and `docs/PLAYTEST.md` is the checklist.

---

## What is documented

All of it is in `docs/FORMAT.md`. In short:

- **Files.** The Maps file (25 levels of 32 × 32 cells), the `.256`
  art and its compression, palettes, sounds, the corpse scripts, the
  start-of-game data (`dpin` 128) and the Saved Games file.
- **Rendering.** Projection and field of view, walls with
  perspective-correct texturing, distance shading and its dither,
  doors, billboards and translucent sprites, the weapon overlay, and
  the floor and ceiling (the textured version is in the code but
  switched off).
- **Palette effects.** Level fades, damage flashes by damage type, the
  view shake, the IR goggles' tint.
- **Movement.** Walking, turning, strafing, collisions with walls,
  doors, pillars and creatures, ladders and level changes.
- **Creatures.** The catalog, five AI states, when they wake, how they
  find a path, their attacks, death and respawn.
- **Weapons.** The weapon table, firing, damage over distance,
  accuracy, reloading and autoload, melee, and a bug in the Colt .45.
- **Items.** The item catalog, the inventory tree, weight and
  capacity, pickup and Search, potions, worn gear, the crystals and
  the Cedar Box.
- **The dead.** The conversation scripts are bytecode for a small
  interpreter; the docs cover it and how typed words are matched.
- **Levels.** Triggers and doors, the Labyrinth (level 13), which is
  generated fresh on every load, and level 24, the endgame arena.
- **The endgame.** The Nuclear Device, the escape and the six endings.
- **The interface.** The four windows, the automap, dialogs, alerts
  and menus, and the game's start-up.
- **Saves.** Every field, including the 25 per-level world blocks.

`docs/UNITY_PORT.md` separates what the original does from what a port
has to decide for itself. `docs/REFERENCE_DATA.md` describes test cases
for checking a port against the original rules. `docs/JOURNAL.md` is
how it was solved, dead ends included.

---

## Getting the game data

You need your own copy of the game. None of it is in this repository.

1. Put the archives listed in `checksums.txt` in `data/archives/`. Only
   `pathwaysintodarkness.zip` is needed: it holds `Pathways_1995.dsk`,
   the v2.0 CD image the tools read. `checksums.txt` has each file's
   SHA-256, so you can tell whether yours is the same.
2. Install the Python packages:

   ```bash
   pip install -r requirements.txt
   ```

3. Unpack the archives. Classic Mac files have a resource fork that
   most unarchivers drop; `unar` keeps it. On Windows, put `unar.exe`
   in `tools/bin/` (the error message says where to get it).

   ```bash
   python tools/unpack_archives.py      # data/archives → data/extracted
   python tools/extract_hfs.py          # disk images → data/hfs
   ```

   The tools read `data/hfs/Pathways_1995/`: `Maps`,
   `Pathways Into Darkness.rsrc` and `Sounds.rsrc`.

4. Try it:

   ```bash
   python tools/export_level.py 0          # Ground Floor as JSON
   python tools/level_viewer.py --level 0  # Ground Floor as a PNG
   ```

Everything the tools write goes under `reference/`, `out/` and
`ghidra/`, which git ignores. `reference/README.md` lists what makes each part.

---

## Tools

| Tool | What it does |
|---|---|
| `tools/export_level.py` | levels → JSON |
| `tools/level_viewer.py` | levels → annotated PNGs |
| `tools/decode_256.py`, `tools/extract_256.py` | `.256` art → PNG tiles and contact sheets |
| `tools/extract_sounds.py` | `snd ` resources → WAV |
| `tools/decrypt_scri.py` | corpse conversation scripts → text |
| `tools/save_editor.py` | inspect, warp, give and equip in Saved Games |
| `tools/save_editor_gui.py` | the inventory tree in a window |
| `tools/build_code_inventory.py` | the 68020 function inventory (Capstone) |
| `tools/expand_datainit.py` | the initial A5 globals → `out/a5_image.bin` |
| `tools/ghidra_import.py` | a Ghidra project and decompiled C |
| `tools/ghidra_emulate.py` | runs single game functions in Ghidra's emulator |
| `tools/check_claims.py` | checks the docs against the game's own code |
| `tools/door500_sim.py` | replays the September door-500 test with the world tick |
| `tools/export_reference.py` | test cases for a port, as JSON |
| `tools/build_symbols.py` | `formats/symbols.tsv` from the docs |
| `tools/doc_coverage.py` | how much of the code the docs cite |

`formats/pid_level.ksy` is a Kaitai parser for a map record; compile
it to read levels from another language. `formats/mac_traps.tsv`
names the Mac Toolbox traps.

---

## Reading the code

The decompiler is a reading aid: cite instructions, not its C. To
build the Ghidra project and the decompiled C from your copy:

```bash
python tools/scan_256_loader.py          # CODE resources → reference/docs/code/
python tools/build_code_inventory.py     # function inventory
python tools/expand_datainit.py          # A5 globals image → out/a5_image.bin
pip install --no-index --find-links "$GHIDRA_INSTALL_DIR/Ghidra/Features/PyGhidra/pypkg/dist" pyghidra
python tools/ghidra_import.py            # → ghidra/ and reference/docs/code/decomp/
```

Decode as 68020: a 68000 decoder is silently wrong. Known gaps in the
decompiled C: the dozen hand-written Pascal file-call wrappers in
CODE 1 (the first is JT 39) do not decompile and confuse their
callers' stacks; `switch` jump tables are not recovered; SANE
(`_FP68K`) and other selector dispatchers have no stack model.

## Running the code

`tools/ghidra_emulate.py` runs single functions from that project in
Ghidra's emulator, with no Mac or ROM. It executes the original
instructions, so a script can check a claim against what the code
computes. Check the calibration first:

```bash
python tools/ghidra_emulate.py --calibrate        # .256 decoder + DATAINIT, must PASS
python tools/ghidra_emulate.py --call "JT 331" -- -5
python tools/ghidra_emulate.py --call "CODE 4 @4" l:600
```

From Python, `PidEmulator` gives `call()`, `alloc()`, `read()`,
`write()` and `hook()`, which turns a Python function into an address
the game can call, plus `init_a5()`, which runs the game's own
DATAINIT. Only Memory Manager basics and `_TickCount` are emulated;
any other trap stops the run and names itself. The emulator also
fixes two places where Ghidra's 68020 model is wrong: `jsr`/`jmp
d16(An)` and the 64-bit `divs.l` (see FORMAT, "Reading the 68k /
68020 binary").

`tools/check_claims.py` holds the docs' claims as runnable checks:
the Cedar Box timer, weapon damage, the pathfinder on every shipped
level, the conversation interpreter on every script, the Labyrinth
generator, sound mixing, wall texturing, the automap, palette
effects, the view triangle, movement and collisions, using items,
firing, creatures, saved games, sprite and wall drawing, and more. Each
check sets up the least state the routine reads and prints PASS or
FAIL:

```bash
python tools/check_claims.py                  # all checks
python tools/check_claims.py creature_hit     # one check
python tools/check_claims.py --jobs 4         # at most 4 at a time
```

The full run works on several checks at once, by default on half the
processors and at most 16. Each worker takes about 450 MB of memory and
its own temporary copy of the Ghidra project. With 16 workers on a
16-core machine it took a little over 4 minutes.

---

## Legal

Pathways Into Darkness is © Bungie. This project is not affiliated
with or endorsed by Bungie. The repository holds documentation and
tools only: no game code, art, sound, maps or text. The tools read a
copy of the game that you supply, and what they write stays on your
machine.
