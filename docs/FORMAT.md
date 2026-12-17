# Pathways Into Darkness — file format specification

Phase 0 standalone spec. Every offset, field size, and type here has been
seen in the v2.0 bytes (or is marked as still open). Hypotheses stay in
**Open questions**. Dead ends stay in **Disproven**.

Kaitai: `formats/pid_level.ksy`. Hand parser: `tools/pid_level.py`.
Generated parsers: `tools/generated/pid_maps.py` (Python) and
`tools/generated/PidMaps.cs` (C#, Unity). Unity import JSON:
`tools/export_level.py`.

Per-file type/ID dumps: `reference/` (see `reference/INDEX.md`).
The narrative of how this was solved is `docs/JOURNAL.md`.

---

## What we have on disk

Local copies live under gitignored `data/`. These are observations about
*which files exist* and *which resource types/IDs they contain*, not a
Map-file struct layout.

| Label | Where | Notes |
|---|---|---|
| Demo | `data/extracted/PathwaysDemo/` | Loose app + Maps + Shapes + Sounds. `vers` 128 text includes `DEMO`. |
| Full v2.0 | `data/hfs/Pathways_1995/` | From `Pathways_1995.dsk`. `vers` 1 text includes `v2.0`. App data fork 213600 bytes (`cfrg`). Maps is a data-fork file (420850, no resource map). Art is `Shapes.rsrc` type `.256` ×50. Audio is `Sounds.rsrc` type `snd ` ×86. No `._*` sidecars; resource forks are `*.rsrc`. Full tree: `reference/hfs_inventory.txt`. |
| v1.1 floppies | `data/hfs/Pathways 1`–`3`, `Installer_Disk_*` | DiskCopy/HFS installer payloads, not a loose app+Maps tree. |
| Japanese | `data/hfs/PID_Japanese_*` | Installer payloads, not yet expanded to loose Maps. |
| v2.0 sit | `data/extracted/Pathways_-_2.0/` | Updaters only (68k/PPC + Shapes). |
| Trainers / guide | extracted sits + `data/hfs/Pathways_Extras/` | Includes fan `PIDMapReader` sources (local only). |

---

## Resource-fork inventory

`unar` on Windows wrote AppleDouble `.rsrc` sidecars (`magic 0x00051607`).
`extract_hfs.py` writes raw Resource Manager maps as `.rsrc`.
`tools/rsrc.py` accepts both.

### Application — demo (`Pathways into Darkness.rsrc`)

27 types. Custom (non-system) types seen: `scri` (18), `dpin` (1, 24258 bytes),
`påth` (1). Meaning not asserted.

`STR#` IDs: 128, 1000, 1001, 1002. **2018 and 2021 are absent** in the demo.

`CODE` IDs: 0–15.

### Application — v2.0 (`data/hfs/Pathways_1995/Pathways Into Darkness.rsrc`)

32 types. Also has `cfrg` (PPC fragment), `WDEF`, `STR ` (1).
Custom types seen: `scri` (30), `dpin` (1). `scri` is corpse
dialogue. `dpin` 128 is the save-file initialiser (see below).

`STR#` IDs observed: 128, 1000–1004, 2000–2021. Every id present
in the v2.0 application, with the declared count from the
resource (u16be at byte 0):

`STR#` is the published Resource Manager format (u16be count, then
Pascal strings). Decoded as Mac Roman. Full lists:
`reference/full_dump/strings/hfs__Pathways_1995__Pathways_Into_Darkness.rsrc.strings.md`
and `out/strings.json`.

| ID | Count | Content (from the strings, not guessed) |
|---|---|---|
| 128 | 17 | Startup / missing-file / RAM / Saved Games errors |
| 1000 | 8 | Inventory action failures (`^1` / `^2` slots) |
| 1001 | 71 | Item examine / use text; same index as catalog id / STR# 2000 |
| 1002 | 17 | Rest / save / bomb / beacon prompts |
| 1003 | 26 | Death messages (named monster types) |
| 1004 | 6 | Endings (escaped pyramid / bomb / beacon) |
| 2000 | 71 | Item *names*; same index as catalog id / STR# 1001 |
| 2001 | 17 | Creature names (see **Creature AI**) |
| 2002 | 18 | Message-ring lines (see **Messages window**) |
| 2003 | 5 | (see dump) |
| 2004 | 5 | (see dump) |
| 2005 | 20 | Message-ring lines (indices 0–19) |
| 2006 | 8 | Weapon-proficiency names; index 7 is empty |
| 2007 | 3 | Proficiency ranks: Beginner, Novice, Expert |
| 2008 | 6 | Inventory suffixes. [0] is ` (empty)`: Pascal length **8**, nine bytes on disk including the length byte — not a nine-character string |
| 2009 | 7 | Clock day / AM-PM fragments |
| 2010 | 3 | `REST` / `SEARCH` / `MAP` |
| 2011 | 2 | `EXAMINE` / `DROP` |
| 2012 | 4 | Window titles: `Inventory`, `Messages`, `Pathways Into Darkness`, `Untitled Game`. The last is the default save name and the player-panel title. The view title is the level name from STR# 2018, not this list. |
| 2013 | 6 | Player-panel headings and the Progress sentence |
| 2014 | 3 | (see dump) |
| 2015 | 6 | Item-name suffixes posted to the message ring, three on/off pairs: [0] ` ready.` / [1] ` put away.`; [2] ` turned on.` / [3] ` turned off.`; [4] ` worn.` / [5] ` removed.` The pair is chosen the same way as the inventory suffix, so the message and the line cannot disagree. |
| 2016 | 2 | Weight formats (`Total Weight: %3.2f kg.` / `Weight: %3.2f kg.`) |
| 2017 | 8 | Endgame scoring formula, not just labels: Carnage Bonus +1 per 250 bodies, Accuracy Bonus +1 per 10% over 40%, Treasure Bonus +1 per $100K, Time Bonus +1 per 10 hours left, plus Mission, Survival and Damage Ratio. A separate score from the Progress panel’s `%d of 41`. |
| 2018 | 28 | Level names (resource-fork copy). Indices 0–24 match the 25 Maps records. 25–27 are `Entrance To Hell`, `Search Me!`, `Carnage From Above`. They cannot load in this build; see the note under **Sector (16 bytes)**. |
| 2019 | 2 | Floor&Ceiling Textures / Plain Floors&Ceilings. **No reader.** Cut content. |
| 2020 | 5 | Demo file names (Demo Maps, Demo Shapes, …). **No reader.** Cut content. |
| 2021 | 3 | Ground Floor, Charon Doesn't Make Change, Come And Take Your Medicine. **No reader.** Cut content. |

`STR#` 2000 and 1001 both have 71 entries and share the item-id
index with the catalog at A5 `-$14D6`.

`CODE` IDs: 0–16 (one more segment than the demo).

The application also has a **data fork** (213600 bytes). Not opened yet.

### Reading the 68k / 68020 binary

The v2.0 application **contains 68020 instructions**. Observed encodings
include `EXTB.L` (`49 C0`), `MULU.L` (`4C 01 08 00`), and address-index
extensions with scale bits set. Any future disassembly must decode as
68020; a 68000 decoder will misread those sites.

**Capstone caveat.** Capstone 5.0.7 drops the index scale when an
indexed address also has a displacement: `30307e08` prints as
`$8(a0, d7.l)` but means `$8(a0, d7.l*8)` (for example the palette
ColorTable reads at CODE 5 @3534 and @3562). Without a displacement
the scale prints correctly. Check the extension word when it matters.

**Which compiler.** The runtime in CODE 1 carries MPW-style names
(`_RTInit` @6984, `__CplusInit` @6622, `dtors__Fv` @6848, FINDFOLDER
@9422), checks for the MPW shell (`'MPGM'` at low memory `$316`), and
looks for a CODE resource named
`%_Static_Constructor_Destructor_Pointers` (PID has none). CODE 12
and 13 carry the C library’s `open` / `_fsOpen` / `_coRead` names.
These docs say “Think C” for the runtime by habit; it may be Symantec
C++ or MPW. JT 0 (CODE 1 @6508) is the real entry: on a data-init
failure it stops with “Data initialization failed!”, otherwise it
calls JT 72 as `main` and then `exit`.

Jump table: CODE 0, **355** entries of 8 bytes starting at offset 16.
Base is `A5+0x20`. Each entry is `{u16 routine offset, u16 3F3C, u16
segment, u16 A9F0}`. Entry index = `(displacement - 0x20 - 2) / 8`.
The table’s segment field is **+4 versus every segment header**; trust
the table, not the header. File offset of a routine = `4 + routine
offset`.

**Citations.** `CODE n @off` is a decimal file offset in CODE n, and
so is each further offset in a list after it (`CODE 5 @7998, @8230
and @8470`). Any other bare `@off` belongs to the last `CODE n` before
it in the same paragraph or table row, else in the same section; the
segment is written out wherever that would be wrong. `tools/doc_coverage.py`
reads them by the same rule. Most even offsets are an instruction in
some segment, so a bare offset is never placed by searching for one.

A function inventory of that decode lives at
`reference/docs/code/inventory/`: **771** functions across CODE 1–16
(355 jump-table entries, 416 internal), 46,024 instructions, 13
UNKNOWN sites, 2,249 call-graph edges, 232 A5 globals. Trap counts
match an independent even-offset A-line scan on all 17 CODE
resources. Trap names come from `formats/mac_traps.tsv`, built by
`tools/build_trap_table.py` from the MIT-licensed multiversal
interface definitions; all 259 distinct trap words in the game code
resolve. OS traps are keyed on the low 8 bits, Toolbox traps on the
low 10 (bit 10 is auto-pop). CODE 11 and CODE 15 are C runtime
(`_doprnt`, `ZEROBUFFER`, `DATAINIT`) and contain no game logic. The
DATAINIT expander is specified under **Think C initialised-data
image**.

**Ghidra caveat.** Ghidra 12.1.3’s 68000 SLEIGH (`68000.sinc`) models
`jsr`/`jmp` through `(d16,An)`, `(d8,An,Xn)` and `(d8,PC,Xn)` as a
jump through the memory *at* the effective address; a 68k jumps *to*
it. That breaks every `jsr d16(A5)` jump-table call and every `jmp
d8(PC,Xn)` switch. `tools/ghidra_import.py` overrides the 1,174 A5
call sites for the decompiler; `tools/ghidra_emulate.py` performs all
1,223 affected transfers itself. The decompiler’s failure to recover
`switch` tables is probably the same fault (HYPOTHESIS, not tested).

A second SLEIGH fault: the 64-bit divide `divs.l Dn,Dr:Dq` returns
the wrong quotient when the low dividend word (`Dq`) has bit 31 set
(tested in isolation: `$FFFFFFE8:90000000 / -192000` gave 9786
instead of 524288; the 64-bit `muls.l` is correct). The game has two
such divides, CODE 5 @5994 and @6662, both in the wall drawers;
`tools/ghidra_emulate.py` performs them itself. Without that, emulated
walls lose runs of columns to texture column 0.

### Think C initialised-data image

The item catalog and several other A5 tables are **not**
resources. They live in a compressed block that the Think C
runtime expands into the A5 globals once at startup.

Expander: jump table entry **305**, CODE 11 file offset 4. CODE 11
has a 4-byte segment header; the first instruction is at +4.

A 20-byte header sits at CODE 11 +434 (`$1B2`), found via a
PC-relative `lea` at file offset 8. Fields:

| Off | Type | Value | Role |
|---|---|---|---|
| +0 | u32be | 7592 (`$1DA8`) | expanded size; matches CODE 0’s below-A5 size |
| +4 | u16be | 1 | must be 1 or the expander returns −1 |
| +6 | u16be | 0 | unread by the expander |
| +8 | u32be | 20 | offset from header to the packed stream → file +454 |
| +12 | u32be | 4467 | offset from header to the relocation stream → file +4901 |
| +16 | u32be | 0 | unread by the expander |

The packed stream runs file +454 through +4900 inclusive (**4447**
bytes) and ends exactly where the relocation stream begins.
Expansion emits **7592** bytes. High-water mark is **7218**; the
last **374** bytes stay zero from the buffer clear.

**Packing format.** One control byte per iteration. There is
**no fill or zero opcode**. Runs of zero come from the initial
buffer clear plus the skip field. This is not the `.256` RLE
(`tools/decode_256.py`) and not a guessed Mac data-init scheme.

- Low nibble n: the copy count is 2n (2 to 30). If n is 0, read a
  variable-length value and use it as the count as it is, not
  doubled; a count of 0 ends the stream.
- High nibble: the skip is `byte & $F0` shifted right by 3, twice
  the nibble (2 to 30). If it is 0, read a variable-length value as
  the skip, again not doubled. When both nibbles are 0 the count is
  read first.
- Then, repeat-count times: advance the destination by the skip and
  copy `count` bytes from the stream; each repeat copies new bytes.
  The repeat count is 1 on every control byte unless an `$F0` value
  replaced it.

Variable-length value, by the top bits of the first byte:

| First byte | Meaning |
|---|---|
| `$00`–`$7F` | the byte itself |
| `$80`–`$BF` | 14-bit, high part first: `(b0 & $3F) × 256 + b1` |
| `$C0`–`$DF` | 21-bit, high part first: `(b0 & $1F) × 65536 + b1 × 256 + b2` |
| `$E0`–`$EF` | the next four bytes as a u32be; the control nibble is discarded |
| `$F0`–`$FF` | two values in turn: the first is the count or skip, the second replaces the repeat count |

CODE 11 @94 is the loop, @190 reads the values. The shipped stream
(351 control bytes) uses only the one-byte and 14-bit forms, and
`$F0` 30 times, always as a count with one-byte halves (repeats up
to 32).

**Address mapping** (everything downstream depends on this):

```
image_offset = 7592 + a5_displacement
```

So A5 `-$14D6` is image +2258, `-$1066` is +3394, `-$A2C` is
+4988, `-$810` is +5528.

The image is **pre-relocation**. A separate stream adds the
runtime A5 to selected longs. Word-sized tables (the catalog, the
Cedar admit list) do not need it. Extracted image:
`out/a5_image.bin`. Expander: `tools/expand_datainit.py`.

Checked by running the game’s own JT 305 in the emulator
(`tools/ghidra_emulate.py --calibrate`): JT 305 calls CODE 11 @366
(clear 7592 bytes), @94 (expand from +454) and @274 (relocate from
+4901 with A5). The result equals `out/a5_image.bin` except for **58
longs, each exactly A5 larger**: the relocation stream relocates 58
pointer-valued longs. No other byte differs.

### Shapes

| Build | Types | IDs seen |
|---|---|---|
| Demo `Shapes.rsrc` | `.256` only | 128–131, 133, 148, 152–159, 190–192, 194 |
| v2.0 `Shapes.rsrc` | see dump | larger set; still dominated by `.256` |

`.256` is a four-character type code. Fan text `Ident256ShapeRsrcs.txt`
exists in the local docs zip; not copied here.

### Sounds

| Build | Types |
|---|---|
| Demo `Sounds.rsrc` | `snd ` ×32 |
| v2.0 `Sounds.rsrc` | `snd ` ×86 |

v2.0: all 86 parse as Sound Manager **format 1**, `stdSH`, 8-bit mono PCM.
None are format 2, `extSH`, or compressed (`cmpSH`). Sample rates are the
classic Mac clocks: 72 at 11127.3 Hz, 14 at 22254.5–22257.0 Hz. Durations
0.040 s (10630) to 4.739 s (10720). Extracted to `reference/sounds/snd_<id>.wav`
by `tools/extract_sounds.py`. Report: `reference/docs/sounds.txt`.
How and when the game plays them: **Sound**.

### Maps (data fork)

No resource map. Sizes:

| Build | Path | Bytes | Bytes / 0x41C2 |
|---|---|---|---|
| Demo | `data/extracted/PathwaysDemo/.../Maps` | 50502 | **3** |
| v2.0 | `data/hfs/Pathways_1995/Maps` | 420850 | **25** |

`0x41C2` (16834) is not invented: every harvested level name in both
files sits at `i * 0x41C2`, and both file sizes divide evenly by that
stride. See `reference/full_dump/MAPS_STRINGS.md`.

Machine-readable spec: `formats/pid_level.ksy`. Parser: `tools/pid_level.py`.
Kaitai-generated Python: `tools/generated/pid_maps.py`. Kaitai-generated
C#: `tools/generated/PidMaps.cs` (namespace `Pid.Formats`; needs NuGet
`KaitaiStruct.Runtime.CSharp`). JSON export: `tools/export_level.py`.

Field knowledge comes from Petrich/Semmler (`PIDMapReader.h` / Torch,
CD extras). Their **code** is not in this repo. Offsets below were
checked against the v2.0 Maps bytes and against
`reference/docs/sector_types_sqr.png` (100% sector-type agreement on
all 25 levels, 4 px/sector, origin 16, pitch 144).

### Record header (450 bytes)

| Offset | Type | Field |
|---|---|---|
| 0x00 | u8 + 127 payload | Pascal name in a 128-byte slot. Unused tail is leftover text (record 0 still has `o Darkness…`). |
| 0x80 | i32be | `level_number` (0..24, matches file order) |
| 0x84 | i16be | `height10` (metres × 10). HUD depth readout only. All 25 match Hex reps_notes **by name**. Record 24 is −32768. The 3D path never reads this word. |
| 0x86 | i32be × 2 | `unknown1`. High words are 0; low words vary with the level. **Never read or written by the game**: none of the 19 functions that load the level record (A5 `-$1A82`) uses `$86`–`$8D`, and no other code does. Not any tested checksum (u16 sum / XOR / byte-sum / CRC-16 CCITT / CRC-16 IBM). Safe to ignore. |
| 0x8E | i16be × 8 | `texture_list`. −1 = none. Low 12 bits + 128 = `.256` id (loader `ADD.W #$0080` confirms). High 4 bits = variation 0–3 (all four occur). Slot 0 is always walls (192/193/194). Slots 5–7 are often −1. Slot 7 is **never** set. No slot maps to floor/ceiling resources 195–202. |
| 0x9E | 15 × 8 | `door_list`: i16 x, y, direction (0–3), texture |
| 0x116 | 20 × 8 | `level_change_list`: i16 type, dest level, dest x, y. `x,y` is the drop tile on the dest level, not the departure. |
| 0x1B6 | 3 × 4 | `monster_list`: i16 type, frequency |
| 0x1C2 | 1024 × 16 | `sector_list` |

An earlier hex dump that put `0x41d9` at 0x84 was misaligned. Height10
at 0x84 is 0 for Ground Floor.

The 3D renderer never reads `height10`. The only consumer is CODE 3
@8762 (LINK `A6,#$FE86`): live level record `-$1A82(A5)+$84`,
`DIVS.W #10`, `SWAP` tenths, JT 331 abs, then **one** STR# 2013
sentence ([4] above if `tst.w $84` ≥ 0, else [5] below). JT 272
fetches an indexed STR# (destination, resource id, index) with
**no** format arguments; JT 343 (`strlen`, @9102) gives `_TETextBox` (@9118) its length. `_TETextBox`
(`A9CE`) as a single wrapped paragraph. Not a
player-Z field; no isolated writer of `+$84`. Not the world’s
vertical scale.

`unknown1` is **not** uncleared name-slot garbage: the values change
with the level. Whatever wrote them, the game itself never reads them.

Level-change `type` 4 appears (But Wait → Ground Floor). The ksy enum
stores it as `undocumented_4`; meaning is unknown. Unused slots are
`type = -1`.

Sector index is **row-major**: `i = y*32 + x`, x right, y down. Ground
Floor under that rule is a T with the stem south, matching the
published map. Transpose (`i = x*32 + y`) rotates the T onto its side
(stem east) and is wrong. Confirmed by `reference/levels/L00_rowmajor.png`
vs `L00_transposed.png`.

### Sector wall model (six WallList slots)

Each 16-byte sector stores **six** 16-bit shape descriptors
(see **Shape descriptor**). They are not two independent type/texture
bytes. Offsets and roles:

| Off | Slot | Face |
|---|---|---|
| `+0` (0) | 0 | north edge (Y=0) |
| `+2` (2) | 1 | west edge (X=0) |
| `+4` (4) | 2 | NE corner diagonal |
| `+6` (6) | 3 | NW corner diagonal |
| `+8` (8) | 4 | SE corner diagonal |
| `+$A` (10) | 5 | SW corner diagonal |

South and east edges are the **neighbouring** cell’s slot 0 and slot 1.

The renderer’s four emit gates (CODE 5 @12188 / @12248 / @12292 /
@12336) read the **current** cell’s slots 3, 5, 2, 4 with dir 4, 6, 5,
7. The @12740 path reads neighbour slots 0/1 via a 4-entry table at
A5 `-$179E` (6046) = `{3, 2, 0, 1}`, indexed by void-neighbour
direction. JT 155 (CODE 4 @1566) maps dir to word:

| dir | word |
|---|---|
| 0 | current `+$2` (2) (W) |
| 1 | south neighbour `+0` (this S) |
| 2 | east neighbour `+$2` (2) (this E) |
| 3 | current `+0` (N) |
| 4 | slot 3 |
| 5 | slot 2 |
| 6 | slot 5 |
| 7 | slot 4 |

Corner words are emitted **before** the void skip, so void cells
contribute chamfers though they draw no floor.

Only slots 0 and 1 are movement walls. This is the stored-edge model,
not four independent walls per tile.

| Index | Petrich name | Role |
|---|---|---|
| 0 | `Wall_Y` | own north / −Y edge |
| 1 | `Wall_X` | own west / −X edge |
| 2 | `Corner_HighX_LowY` | corner. Never blocks. |
| 3 | `Corner_LowX_LowY` | corner. Never blocks. |
| 4 | `Corner_HighX_HighY` | corner. Never blocks. |
| 5 | `Corner_LowX_HighY` | corner. Never blocks. |

Petrich’s names are correct. Semmler’s Torch line “Wall X is top,
Wall Y is left” is **transposed**: treating slot 1 as north and slot
0 as west breaks Ground Floor (178 / 214 reachable; the T collapses).

The assignment is not a naming preference. It was brute-forced over
all 30 ordered slot pairs and all 4 direction conventions (N/W, S/E,
N/E, S/W) on those pairs (`tools/round22_slots.py`,
`tools/round23_dirs.py`). The only combination that keeps Ground
Floor 214 / 214 as a T (stem south at x≈15–17, bar north at x=4–28),
keeps L3 / L4 Type 5 secret closets sealed, and does not invent
phantom corridors is **slots (0, 1) as N / W**.

Census over all 25600 sectors:

| Slot | types 32+33 | type 160 | other non-zero |
|---|---|---|---|
| 0 | 12205 | 0 | 1, 64, 96, 128 |
| 1 | 12177 | 0 | 1, 64, 96, 128 |
| 2–5 | **0** | 1807–1856 each | type 1 only (1024, L13) |

Slots 2–5 never hold a movement wall. Using any of them as an “edge”
is the same as having no barrier in that direction.

### Movement rule

**The engine never reads wall words for movement.** The player is
stopped by closed doors and pillars (JT 161), active Sentinels and
void neighbours (**Player movement**); creatures path over cell types
only (**Pathing and movement**). Apart from the six secret doors, no
type-32 edge separates two cells the creature pathfinder treats as
open, so in the shipped levels the cell rules block where the walls
are drawn. Do not make wall words colliders in a port.

The rest of this section classifies edge types for analysing the
maps (the connectivity flood). For that analysis `blocks_movement`
is true only for wall type **32**. Everything else on an edge is
either a drawn face or generator / decoration data.

| Type | Name | Movement | Where it lives |
|---|---|---|---|
| 32 | `Wall` | **blocks** | edges 0 / 1 only |
| 33 | `Wall_FancyCorners` | **draw-only** | edges 0 / 1 only |
| 64 / 96 / 128 | short low / high / both | do not block | edges 0 / 1 |
| 1 | `SwitchableWallCorner` | not a collider | L13 only: 207 + 204 on edges, **1024 on every corner slot** (all 4096 corner slots; unique in the file). Not a maze-generator input — see **The Labyrinth (L13)** |
| 160 | `CutoffCorner` | decorative | slots 2–5 only |

Type 32 and type 33 form a **hard partition by level**. No level
mixes them on edges. That is an authoring-tool signature (two
wall-placement modes), not two textures for one wall type.

| Band | Levels | Edge solids | Short 64/96/128 | Theme |
|---|---|---|---|---|
| Surface / deep | 0–6, 16–24 | all **32** | used | ordinary masonry |
| Mid-pyramid | 7–15 | all **33** | **zero** | crystal walls (`.256` 194) |

Treating 33 as a collider shatters 7–15 (L9 → 324 components,
largest 7; L10 → 140, largest 43). That is not authored sealing.
Under `{32}`-only the arrival flood covers every non-Void tile on
the playable floors except L3 / L4 Type 5 secret closets (real
type-32 barriers). Extra components elsewhere are void-separated
islands, designed traps (L20), or the L24 credit graphic — not
shattered type-33 walls. L9 is 415 / 415, L10 is 574 / 574, stored
L13 is 525 / 525. Report: `reference/docs/phase0_table.txt`. Final
renders: `reference/levels/L00.png` … `L24.png`.

**The Labyrinth (L13) is generated every time it loads.** The
stored floor (525 / 525 connected walkable: 499 void, 521 normal, 4
change-level) is never walked: the load path (CODE 2 @8546) calls
JT 164 (CODE 4 @3884) for level 13, which throws the stored cell
types away and carves a new maze from a random seed. The stored
floor is itself one output of that generator: maze seed `$B400`,
which is what JT 150 returns for global seed 1, reproduces it cell
for cell, and no other of the 65,536 seeds does. The earlier “no
generator” reading took the stored map for the playfield. The
algorithm is under **The Labyrinth generator**.

Checked by running the code: `tools/check_claims.py labyrinth` runs
JT 164 on the real L13 record and world block for six seeds and
compares every cell with a Python model of the carver, plus the
exits, the arrival cell, the creatures and the Violet Crystal. Six
seeds give six different mazes; seed 1 gives the stored one.

L13’s type-1 `SwitchableWallCorner` on all 4096 corner slots (plus
411 edge hits) is unique in the file, and also overwritten at load.
Semmler: “used on The Labyrinth to change the direction of walls.”

### Transition semantics

Arrival `(x, y)` for level N lives in the **source** level’s
`LevelChangeList`, not on the destination, **except on L13** (the
only level where transitions do not read from the source). A level’s
own Type 3 sectors are departures. Type 3 `type_addl` indexes that
list. Southmost-non-Void is not an entrance. Flood seeds = every live
entry with dest Level == N, plus the dest’s Type 9 saves.

L13’s exits are made at load, not read from the map. JT 164 scans row
1 from the west and from the east, and row 30 from the west and from
the east, for the first floor cell, and CODE 4 @5266 turns each into a
level change with `type_addl` 0, 1, 2, 3. Arrival is the exit whose
`level_change_list` entry leads back to the level you came from; the
source level’s change-list `.xy` is ignored. In all 65,536 mazes the
scans stop at the corners: from L14 → (1,1), L12 → (30,1), L15 →
(1,30), L16 → (30,30). (An earlier static reading of the stored map
listed eight change-level cells; the stored map is not what loads.)

`level_change_list`: 20 slots. Empty unused is `Type=-1, Level=0,
x=0, y=0` (368 slots). A few Type=-1 slots hold leftover dest
coords and are skipped. Live entries are Type 0–3 with dest level
0–24 and x,y on the 32-grid: **118 edges**. Type 4 is undocumented
(But Wait → Ground Floor). Graph: `reference/export/transition_graph.json`.

Ladders are two-way. Teleporters and traps are one-way. Happy
Happy’s north and south teleporters (`SecretDownward`) both drop
into the isolated 3×3 room on Don’t Get Poisoned (L20 (2,2), Items
210–218, no Type 3 exit) — a designed trap.

L24 (Ok, Who Else Wants Some?) is not a floor plan. Petrich’s
sector-type sheet draws a 1993 / snail credit graphic. Arrival is
(14,19) from L23, a 33-tile hub among 34 void-separated islands.

### Doors

`door_list` is at level `+$9E` (158), 15 × 8 bytes: x, y, direction,
texture. Type 2 `type_addl` is the `door_list` index (0–14).

Runtime **t3**: 15 slots × 4 bytes at A5 `-$1A86` `+$39C` (924).
`+0` command, `+2` position `0..$400` (1024). Initial state is
**authored per level** inside the 9112-byte (`$2398`) world image,
read wholesale by `FSRead`. There is no code initialiser.

Doors that ship **open** (position 0): L2[9], L4[0,1], L6[0,4–7],
L14[5,6], L18[5], L19[5]. All others ship at `$400` (1024), closed.

The ticker, CODE 7 @15230, runs from the world tick with its `dt`
(CODE 7 @9366) and from the rest step with 4 (CODE 7 @9508). It takes
slots 0–14 in order and skips a slot whose `door_list` direction
(`+4`) is `$FFFF`. Positions are signed 16-bit. Command 1: position
−= rate `+$A` × dt; if that leaves it below 0, the slot's long is
cleared, so command and position both become 0 (CODE 7 @15314).
Command 2: position += rate `+$C` × dt; if that leaves it above `$400`
(1024), position = `$400` and command = 0 (CODE 7 @15352). Any other
command, 0 included, is left alone (CODE 7 @15270–@15280). A door
that lands exactly on 0 or `$400` keeps its command until the next
tick overshoots; nothing tells the two apart, since only JT 161 and
the path window read the command, both as `command == 2`. JT 253
(CODE 7 @15020) writes a new command at once over the old one. Every
shipped door starts with command 0. `check_claims.py small_rules` runs
the ticker, JT 253 and JT 252 on every level's doors.

A stride-16 table at A5 `-$8E0` (2272), indexed by
`door_list.texture`, holds each door kind's art, sounds and rates:
`+0` the collection selector, `+2` the face s1, `+4` the cap s1, `+6`
the sound JT 253 plays when it gives command 1 to a door at exactly
`$400` (1024), `+8` the sound when it gives command 2 to a door at
exactly 0 (CODE 7 @15148, @15186), at the door cell's centre on
channel 2; at any other position the door changes direction in
silence, `+$A` (10) the rate for command 1, `+$C` (12) the rate for
command 2 (equal on every row). `+$E` is 0 and nothing reads it.

JT 254 (CODE 7 @15840–@15922) builds the face descriptor
`$2000 | (+0 & 63) << 7 | +2` (tag 1) and, unless the position is
`$400` (1024), the cap `$8000 | (+0 & 63) << 7 | +4` (tag 4); at
`$400` the cap is 0 and not drawn. Neither tag is 6, so the art is
resource 192 + `+0`: 192 for textures 0–2, 194 for 3–5, 193 for 6,
which on every level is the level's own wall art. The tags place
nothing; CODE 5 @16202 supplies the corners. Texture 2 (a copy of
rows 0 and 1) never appears in any level's `door_list`.

| tex | +0 selector | +2 face s1 | +4 cap s1 | +$A (10) rate | raw 16 |
|---|---|---|---|---|---|
| 0 | 0 | 12 | 13 | `$0C` (12) | `00 00 00 0C 00 0D 28 14 28 14 00 0C 00 0C 00 00` |
| 1 | 0 | 12 | 13 | `$0C` (12) | `00 00 00 0C 00 0D 28 14 28 14 00 0C 00 0C 00 00` |
| 3 | 2 | 9 | 10 | `$11` (17) | `00 02 00 09 00 0A 28 14 28 14 00 11 00 11 00 00` |
| 4 | 2 | 12 | 13 | `$11` (17) | `00 02 00 0C 00 0D 28 14 28 14 00 11 00 11 00 00` |
| 5 | 2 | 6 | 7 | `$11` (17) | `00 02 00 06 00 07 28 14 28 14 00 11 00 11 00 00` |
| 6 | 1 | 11 | 12 | `$19` (25) | `00 01 00 0B 00 0C 29 90 29 90 00 19 00 19 00 00` |

| texture | units/tick | 1024 / rate | seconds at 60 tick/s |
|---|---|---|---|
| 0, 1 | 12 | 85.33 ticks | 1.422 s |
| 3, 4, 5 | 17 | 61 ticks | 1.017 s |
| 6 | 25 | 41 ticks | 0.683 s |

**Collision.** A nibble-2 sector blocks iff position `> $200` (512)
or command `== 2`. JT 161 (CODE 4 @3690), `cmpi.w #$200` / `bgt`, so
**513 blocks and 512 passes.** Confirmed in game: at position 512 the
player walks through; at 513 the player is blocked. The player is a
point against the leaf: no collision radius and no `(1024 − position)`
term. Projectiles ignore doors entirely (CODE 7 @5450): a ray stops only on
nibble 0 (void) and nibble 7 (pillar). A closed door does not stop a
bullet. The automap explored flood (CODE 7 @10432) treats a door as opaque
only when position `> $200` (512).

Creature **pathing** uses the same `position > 512` / `command == 2`
predicate via JT 16 (CODE 1 @2164) and the internal routine CODE 1 @2444, which holds the test at @2688, producing `$08` (8)
blocked or `$80` (128) open. The creature **walk write** path
(CODE 7 @6976 → JT 159) has no door test. Creatures **cannot open**
a door (no JT 253 / @15020 writer on the creature tick). JT 16 will
not route through a closed leaf, so a pursuing creature does not
attempt that cell. A path computed while the leaf was passable is
stepped blindly — including if the door later closes. See
**Creature AI**.

**Four operation mechanisms:**

1. **Proximity.** Stepping into a nibble-4 cell with `type_addl` 128
   (close), 129 (open), 131 (open if the Silver Key, id 34, is held),
   132 (open if the Gold Key, id 36, is held) or 141 (open if player
   `+$139`: the Alien Gemstone held outside a closed Lead Box). The
   key test is JT 224 with `(id, 0)` (CODE 7 @11202, @11236), which
   walks the whole inventory and descends into every container, open
   or closed: a key in a closed bag counts. The key is not used up;
   without it nothing happens and nothing is posted. JT 252 (CODE 7
   @14142) then visits the four neighbours west, south, east, north
   and sends the command (JT 253, CODE 7 @15020) to every one whose
   type nibble is 2, with that cell's `type_addl` as the `door_list`
   index. L18 (8,9) and (14,13) each sit between two doors and open
   both.
2. **Explicit index.** Trigger cases 12, 13 and 23 name door indices
   directly.
3. **Item use on a sector.** `type_addl` 130 with the Alien Pipes
   (id 33), handled by JT 214 CODE 6 @2844, opening doors 0 and 1.
   Requires **both** nibble 4 and `type_addl` 130. The Pipes are not
   consumed.
4. **Incremental subtraction.** L1 cases 7 and 8 each subtract `$199`
   (409) from door 0’s position, with no clamp. From 1024: one pull
   leaves 615 (still blocked), two leave 206 (passable). Two chains,
   both required.

Trigger `type_addl` 24 is **not** a door_list index. It is the level
exit: it sets player `+$52` (82), read by JT 72 to run the ending at
CODE 2 @6106. 130 and 141 are trigger sectors (Alien Pipes; gemstone-gated
door), not door sectors.

Every OpenNgbr* trigger on the 25 levels but two (L18 (8,9) and (14,13), each between two doors) is 4-adjacent to exactly one
Type 2. Opening that door (ignore a type 32 when stepping onto or off
the Type 2) and re-flooding to a fixed point grows L11 / L12 / L14.
It does not move L7, L8, or L15: those Type 2 tiles sit in already-open
corridors. L9 / L10 / L13 have zero Type 2 and zero Type 4. Silver /
gold keys are progression gates (Welcome, Tasty Primate; Beware of
Low-Flying Nightmares), not extra-tile unlocks from the start set.
L1 cases 7 and 8 are not 4-adjacent to a door; Torch’s “door index 0”
matches L1.

Leaf geometry (slab, three quads, dir/anchor, screenshot confirmation)
is under **Rendering — door geometry**.

**Secret doors (nibble 5)** are walls the player can walk through.
The player's step test never looks at nibble 5 or at wall words: JT
161 (CODE 4 @3634) blocks only nibble 2 by the door rule and nibble
7, CODE 7 @11560 adds the Sentinel cells, and CODE 7 @11914 clamps
only at void neighbours. Creatures path through them too. CODE 5
@17146 draws one wall face only when `type_addl < 4`: on edge
`type_addl` of its own cell (0 west, 1 south, 2 east, 3 north), via
CODE 5 @13440, with the map's wall word for that edge (JT 155: own
`+2`, south neighbour's `+0`, east neighbour's `+2`, own `+0`); at 4
or more it draws nothing. The automap treats `type_addl < 4` as a
wall (**The automap**). No code writes `type_addl` on a nibble-5
cell. All six are corridor cells between two floor cells, with void
on the other two sides and `type_addl` 1–3, so all six look like
wall. On L3 a corpse (scri 131) tells the player that someone
walked through the opposite wall of its room
(CODE 5 @17190 dispatch: nibble 5 → CODE 5 @17146 → @13440):

| Level | Cell | edge drawn | word |
|---|---|---|---|
| L3 | (15,6) | north | `$200A` |
| L3 | (5,28) | south | `$200B` |
| L3 | (8,28) | north | `$200B` |
| L4 | (23,29) | east | `$2011` |
| L5 | (21,23) | east | `$2005` |
| L14 | (3,28) | north | `$2100` |

Each word has tag 1 (full width), on the edge toward a floor cell. The
cell is not void, so the walk also walks on through it; the face,
being nearer, hides what lies beyond.

L9 / L10 (and all of 7–15) use type 33 only. Those bytes mark drawn
faces. Light Phobic (L9 (9,17) scri 138) and Walter (L10 (14,14)
scri 139) sit in the main reachable blob. Item ids are not
contiguous `0..N` except on L13. Reports: `round19_doors.txt`,
`round20_arrive.txt`, `round21_walls.txt`, `round22_slots.txt`,
`round23_dirs.txt`, `round24_style.txt`.

### Trigger values (CODE 7 @10634)

When the player steps into a nibble-4 cell, JT 250 (CODE 7 @9670)
calls CODE 7 @10634 with the cell and its `type_addl`, last, after the
pickup and the respawn roll (see **Entering a cell (JT 250)**). Values below
128 fire **once per game**: the routine tests and sets bit
`type_addl & 7` of player byte `+$14A + (type_addl >> 3)` (16 bytes,
`+$14A`..`+$159`). Values 128 and up fire every time.

| `type_addl` | Cells | Effect |
|---|---|---|
| 7, 8 | L1 (2,2), (20,2) | Iron chain. STR# 1002[0] asks. Yes: sound 10210 (channel 2, at the player), then door 0 position −`$199` (409), then STR# 2005[6] (CODE 7 @10848–@10900). No: the once-bit is cleared, so it asks again |
| 12 | L14 (15,3) | Doors 2, 3 command 2; doors 0, 1, 4 command 1 |
| 13 | L14 (15,8) | Doors 2, 3 command 1 |
| 14, 17 | L4 (2,26), (29,26); L14 (3,10), (27,16) | JT 252 neighbour door, command 2 (as 128, but once) |
| 18, 19, 20, 21 | L17, 16 cells | Player `+$142` += 3: a swarm. See **Timed hazards**. The four values take one path |
| 22 | L17 (29,11) | JT 168 creates item 16 (Nuclear Device) on this cell; STR# 2005[8] “You see the Nuclear Device.”; then @14860 |
| 23 | L18 (29,5) | Doors 4, 5 command 2; player `+$1AA` = `$69780` (432000), `+$1AE` = `$9E340` (648000); STR# 2005[7] “Uh oh.” See **Timed hazards** |
| 24 | L0 (16,24) | Level exit: player `+$52` = 1. JT 72 runs the ending; see **Level 24 and the endgame** |
| 128, 129, 131, 132, 141 | — | Proximity doors (mechanism 1 above) |
| 130 | L0 (16,6) | No case: stepping on it does nothing. The Alien Pipes use it (mechanism 3) |
| 140 | L17, 33 cells | Violet pod, @14860 |
| 134, 135 | L15 (8,27), (4,20) | No case. Nothing happens |
| 6 | L1 (15,1) | No case. Its once-bit is set; nothing else happens |
| 136–139 | L16–L18, the nine Sentinel cells | No case. `type_addl − $88` is the side of the Sentinel’s shield panel (see **Creature AI**, Immunity) |

@14860 walks the cell’s object chain for descriptor `$D302` (the
unburst violet pod). If found: sound `$294A` (10570, channel 0, at the player), JT 237 deals 20 (class
2, cause `$14` (20): STR# 1003[20], the pod's own death message),
player `+$142` is cleared, the descriptor becomes `$D303` (burst) and
STR# 2005[9] “The violet pod explodes!” is posted. Door command 1
opens and 2 closes (as the Alien Pipes’ `door_command(0,1)`).

Checked by running the code: `tools/check_claims.py triggers` runs all
256 values, every trigger cell on the 25 levels, and 1,500 random cell
entries through JT 250 in order.

### Sector (16 bytes) at `record + 450 + 16*i`

| Offset | Type | Field |
|---|---|---|
| 0 | 6 × (u8 type, u8 texture) | walls: Y, X, then four corners |
| 12 | i16be | item (−1 = none). **Head of a chain** into the 500-entry object table at world-state `+$03D8` (CODE 5 @17190: `rec = [-$1A86(A5)] + $03D8 + item*16`; descriptor at `rec+$08`; next at `rec+$0E`). `$000E` = next object in the same cell; `$FFFF` ends the chain; `$FFFE` is a free slot. Item 0 is a valid entry (9 pillars use it). Values are distinct per level and run 0..398. 376, 377, 378, 383, 393 unused on all 25. Shared across sector types. Object **positions live in save state**, not in Maps; a fresh game’s layout comes from `dpin` 128. |
| 14 | u8 | sector type 0–9 |
| 15 | u8 | type_addl |

Wall types seen: `{0, 1, 32, 33, 64, 96, 128, 160}` — 0 violations in
25600 sectors. Sector types 0–9 — 0 violations.

`type_addl`: Door < 15, ChangeLevel < 20, Corpse 0–27 except one
**200** on Where Only Fools Dare Tread (Torch: Carlos sprite).

Corpse `type_addl` N → `scri` id `128+N` (observed on every corpse
except 200).

STR# 2018 entries 0–24 match Maps record order. Entries 25–27
(Entrance To Hell, Search Me!, Carnage From Above) have no
record, and nothing can reach them. Every `level_change_list` entry
on the 25 levels leads to 0–24, JT 80's only caller takes its level
from that list, and the save file's block table holds 25 levels a
row. Only an edited save could name one. CODE 2 @9968 seeks to
`level × 16834` in Maps with no bound check. Maps holds exactly 25
records, so that read fails, and @9968 calls JT 265 for the fatal
ALRT 128 with STR# 128[10] (“Your “Maps” file appears to be corrupted
or otherwise unreadable.”), which quits. (The level's world block
lies past its row's 25 entries in the block table, so that read can
fail first, with its own alert.)

Resource-fork names still differ in spelling (the / The, extra `!`).
Demo record 0 is `Pathways into Darkness…`, not Ground Floor.

### Enums (observed)

Wall type: `0` none, `1` switchable corner, `32` wall, `33` wall fancy
corners, `64` short low, `96` short high, `128` short both, `160` cutoff.

Sector type: `0` void, `1` normal, `2` door, `3` change-level, `4` door
trigger, `5` secret door, `6` corpse, `7` pillar, `8` other trigger,
`9` save.

Door direction: `0` −X, `1` −Y, `2` +X, `3` +Y.

Level-change type: `0` up, `1` down, `2` secret down, `3` secret up,
plus `4`, which every reader ignores (four cells on L22, records
`{4, 0, 0, 0}`): JT 250 (@9846), `take_level_change` (CODE 6 @7930)
and the map (CODE 2 @15220) all skip types outside 0–3, and CODE 5 @16912
handles only 2 and 3.

Monster type (header list): `−1` none, `0` nightmare … `16` venomous
skitter (see `formats/pid_level.ksy`). Each entry's frequency is its
weight in the respawn roll (see **Death and respawn**).

---

### Shape descriptor (16-bit)

One packed word addresses every piece of `.256` art — walls, objects,
item icons, and the weapon overlay. A `PID_Sector` `{u8 wall_type,
u8 texture}` pair is that word. CODE 5 @1618 (walls) and CODE 5
@1454 (objects / pillars) unpack the same bit fields:

| Bits | Field |
|---|---|
| 0–6 | `s1` index within a `.256` resource |
| 7–12 | selector into the resource cache at `-$17B6(A5)` |
| 13–15 | tag, equal to `wall_type >> 5` |

The tag is **three** bits and the selector is **six**. A two-bit
overlay tag is disproven.

Cache: 128 slots of **8** bytes `{u32 handle, u16 flags}`, allocated
`$400` at CODE 5 @108. Slot N holds `.256` resource **N+128**. The
selector is used as-is when tag == 6; otherwise the engine adds 64
before indexing (`$00(A0,D0.L*8)`). Tag 6 therefore selects slots 0–63
= resources 128–191 (the sprite resources) directly. Any other tag
adds 64, giving resources 192–255. **No sector pair word in
any of the 25 levels has tag 6.** Tag 6 is the object / pillar /
weapon-overlay path.

The item catalog’s w0 is the **same** format with the selector
empty, so it is an s1 index into resource 128. That is why 59
tiles cover 71 items: they share. The three AK magazines all
point at one picture. Resource 128 s1 1, 357×20, is the
PATHWAYS INTO DARKNESS wordmark. No item uses it. It is the
only tile in that resource wider than 256.

The weapon overlay is `0xC000 | (w2 << 7) | frame`: tag 6, and
the resource is `128 + w2`. See **Weapon overlay**.

Jump table entry 184 (CODE 5 @1138) loads the cache on demand: loop 1
releases slots where flags bit 1 is set and bit 0 is clear; loop 2
loads slots where flags bit 0 is set and the handle is null, by JSR
to the `.256` loader at CODE 5 @4892.

Tag 0 is **never drawn**. Emit gate CODE 5 @12202 (`C2 40`) /
@12206 (`67 16`), testing `(w >> 13) & 7 == 0`. Four identical
gates for slots `$6` (6), `$A` (10), `$4` (4), `$8` (8). CODE 5
@13440 remaps tag 0 to 1 at @13488 for **placement only**, after
the emit gate has already rejected it. That remap does not cause
tag 0 to be drawn.

Per-band selector results, all 25 levels:

| Levels | selector | resource | texture bit 7 |
|---|---|---|---|
| 0–6 | 0 | 192 | clear |
| 7–15 | 2 | 194 | — |
| 16–24 | 1 | 193 | **SET** on all 15,230 drawn pairs |

@1454 (objects) reads s1 fields `+$0008`, `+$000A`, `+$000C` into three
output longs, plus a `$2000` bit from s1 `+$0002` (the floor-decal bit;
see **Billboards**). It does **no** s2
lookup. @1618 (walls) reads s1 `+$0004` and s1 `+$0006` as `<<4`
indices into s2.

**`$217F` (closed).** 4,101 pairs on levels 7–15 are exactly `$217F`
(8575): tag 1, selector 66, s1index 127, on 4101 faces. s1index 127
is out of range for a 14-entry shape directory and is not bounds
checked; it resolves 4064 bytes into the decompressed blob and lands
in pixel data. Never on a walkable/void boundary. Harmless; skip
rather than emulate.

Pillars are objects, not map geometry. They enter the per-cell draw
dispatcher at CODE 5 @17190 via the object chain from `sector+$C`
(12) through world `+$3D8` (984). That path reaches @1454, not the
wall path at @1618. In game they stand at the sector centre and
block movement; they do not fill the sector as a solid block.
Billboard vertical extents are @17522–@17650 **within** @17190, not
the label of the whole routine.

---

### `dpin` 128 (230676 bytes)

**`dpin` 128 is the save-file initialiser.** It is not a runtime
table and it is not “2,876 records of 80 bytes.” When `Saved Games`
does not open (−43), CODE 2 @9262 creates it (creator `påth`, type
`$706C79A8`) and writes, in order:

| Bytes | File offset | From |
|---|---|---|
| 1,780 | 0 | the header buffer A5 `-$1ADC` (CODE 2 @9704) |
| 28,760 | 1,780 | `dpin` [0, 28,760): player records 0–9 |
| 2,876 | 24,788 (record 8, CODE 2 @10300) | `dpin` [0, 2,876): the new-game template |
| 227,800 | 30,540 (block 0, CODE 2 @10328) | `dpin` [2,876, 230,676): world blocks 0–24 |

Then it flushes (JT 277) and calls `ReleaseResource`; on an error it
closes and deletes the file. The file is **258,340** bytes: the
record-8 write lands inside the 28,760. Before the header write the
game sets only the 10 name length bytes (0) and block-index row 8
(0, 1, …, 24). The buffer comes from `_NewPtr` (CODE 2 @6478), which
does not clear, so the rest of the header is old heap: the captured
saves carry `_DATAINIT` and `uncompress_world` there. The game reads
those bytes only for named slots, or after row 9 is set, so a port
can write zeros.
Records 1–7 and 9 hold slices of the world blocks until used; Begin
rejects them (first word not 12). The handle is never stored in an
A5 global.

Resource layout:

| Offset | Size | Contents |
|---|---|---|
| 0 | 2,876 | header (first u16be pair is `12`, `2876`) |
| 2,876 | 227,800 | 25 world-state blocks of 9,112 bytes |

The four captured v2.0 saves’ home blocks 0–24 are byte-identical
to `dpin` at offset `2,876 + N*9,112`. Open item 2 is **closed**.

`0x000c0b3c` as a u32 is not a directory pointer; it is that
`u16be 12, 2876` pair. An earlier stride scan that treated the
payload as 2,876 rows of 80 was fitting structure onto the 25
world-state images. Those notes remain under `reference/dpin_*.txt`
as the failed model.

`Sector.item` indexes the object table inside each 9,112-byte
block, not a row of this resource.

### `scri` 128–157

28 non-stub resources (128–155) and two 14-byte stubs (156, 157).
**No** level-name bytes appear in any `scri` blob (raw or Pascal).

Chuck Gray (1994) and Torch 0.9.1 docs both call these corpse-dialogue
scripts, not per-level logic. Do not map `scri 128+N` to level N.
Map a **corpse sector** to a script with `scri_id = 128 + TypeAddl`.

Corpse `TypeAddl` values are **globally unique** across all 25 levels
(Semmler, not per-level). 29 corpse sectors. The set is `{0..27}` plus
one `200` on Where Only Fools Dare Tread (Carlos). No repeats. Every
`0..27` is used once. `128 + TypeAddl` matches DeadScripts `scri N`
for all 28 in-range corpses. `TypeAddl=200` has no `scri 328`.

DeadScripts headings omit `129` and `135`. Both resources exist and
decrypt to dialogue: `129` (209 bytes) is Lock&Load SE “Cold Guy”
(`I’m cold, so cold …`); `135` is Ascension Joachim. They are not
unused. `scri 156` and `157` are not dialogue: 156 is the checksum
record for the VBL integrity check (see **Integrity check**), and
157 has the same shape but matches nothing in this build.

Derived decrypt (Gray was off by 2): skip the first **2** bytes, then
XOR the rest with `00 01 02 …` wrapping at 256. Confirmed: plaintext
`Who are you?  Am I dead?` sits in scri 128 after that transform.

- u16be at 0 equals the resource length because those two bytes are
  **not** XOR'd.
- Raw `04 04 06 0d` at 6..9 is ciphertext of `00 01 00 0a`.
- Raw `fhpb` at 10..13 decrypts to `nazi` (the other two groups are the
  same four-byte field under the same keystream).

Stubs 156/157 are 14 bytes; published “Mumble, mumble…” is not in 156.

Stubs do **not** share a 14-byte prefix with the bodies. They start
`00 00` and both contain `35 5c` at offset 8. First u16 is 0, not 14.
No corpse uses them, which is as well: JT 19 decodes `length − 2`
bytes and would run away on a length of 0.

#### Decoded layout

| offset | size | field |
|---|---|---|
| 0 | u16 | total length (not encoded) |
| 2 | u16 | number of strings (all 28 agree; nothing reads it) |
| 4 | u16 | offset of the string table |
| 6 | u16 | number of speaker codes (1 in all 28) |
| 8 | u16 | offset of the code, counted from `+4` |
| 10 | 4 | speaker code: `nazi` (128–145), `dude` (146–152), `cubn` (153–155). No code reads it |
| `4 + [8]` | — | instructions, ending exactly at the string table |
| `[4]` | — | NUL-terminated Mac Roman strings, indexed from 0 |

The decode is JT 19 (CODE 1 @4212): the byte at offset `i`, from 2 to
the end, is XOR'd with `(i − 2) & $FF`, so offset 2 with 0 (the
keystream of **Derived decrypt**).

#### Running a conversation

Tab or keypad `*` with the Yellow Crystal readied and fully charged
reaches JT 234 (CODE 6 @8056; see **Pickup, drop and Search**). On a
corpse sector (nibble 6, `type_addl < $80`) it calls JT 92 (CODE 2
@17388) with the corpse index n:

1. `_GetResource('scri', $80 + n)`, `_MoveHHi`, `_HLock`; JT 19
   decodes it in place. `_ReleaseResource` at the end throws the
   decoded copy away, so the next talk decodes a fresh one.
2. A 28-byte context: `+0` code pointer, `+4` string count, `+6`
   string table pointer, `+10` the **state word**, `+12` input
   (CODE 2 @18060), `+16` say (@18340), `+20` event (@18394), `+24`
   test (@18406).
3. The state word is player `+$1B2 + n × 2`: one word per corpse,
   saved with the game, copied in before and back after. n is below
   `$80` (JT 234's test) and 0–27 in the shipped maps, so the words
   run from `+$1B2` to `+$1E8`. An n of 50 or more would reach the
   creature count at `+$216`; it cannot occur.
4. DLOG 2001 (DITL 2002: **Speak**, **Bye**, two display items, the
   text field, “Ask About”), then the interpreter, JT 21.

**The picture (DITL 2002 item 3).** Before showing the dialog, JT 92
makes a 10-byte handle at A5 `-$1ABE` (`+0` the dialog, `+4` the
picture's shape descriptor, `+6` the current line) and fills `+4` from
CODE 2 @17890 (at @17552): walk the object chain of the player's cell
(sector `+$C`, then each object's link `+$E`, until `$FFFF`) and take
the descriptor (`+8`) of the first object whose tag (bits 13–15) is 6
and whose selector (bits 7–12) is 28, 32, 33 or 37, that is `.256`
156, 160, 161 or 165; with none, `$C000` (`.256` 128 tile 0). So the
picture is the body lying in the cell, in the frame it was placed
with. Then JT 137(0) (the true palette) and `_ShowWindow`.

The dialog's filter (CODE 2 @17638) draws on every update event for
the dialog: first the line in item 4 (@17766), then the picture in
item 3, (9, 34, 105, 130) as (l, t, r, b), 96 × 96, through CODE 2
@14010, the routine Search and Examine use:

1. `_PaintRect` the item's rect in the pen: black.
2. If the descriptor is not 0: JT 186(descriptor, 1) copies the image
   row by row into the scratch PixMap, mirrored if its s1 record
   carries `$4000`, index 0 (transparent) becoming 255 (black).
3. The rect inset by 5, 86 × 86. JT 274 fits the image in it: the
   largest rect with the image's aspect, up or down, centred.
4. `_CopyBits` srcCopy, no mask, scaled by QuickDraw to that rect
   (it repeats or drops whole pixels; it does not filter).

No shading table (JT 182) is applied: the pixels show at their own
indices through the true palette. The banner covers the dialog's top
26 rows (see **Dialogs and alerts**). Then every event, the update
too, goes to the standard filter (JT 286). Return or Enter presses
Speak while it is lit, and Command-period presses Bye (see **Keys in
dialogs**). @17766 sets no colours: `_EraseRect` on item 4, then
`_TETextBox` in font 1, size 12, flush left, in the dialog's own
colours. dctb 2001 is empty, so that is black on white (Toolbox
behaviour).

#### Instructions (JT 21, CODE 1 @4290)

Jumps are relative to the start of the instruction.

| op | size | layout | does |
|---:|---:|---|---|
| 0 | 8 | `00 xx tttt oo` | if test `tttt` is true, jump `oo`; else next (CODE 1 @4498) |
| 1 | 8 | `01 xx mm vv oo` | if `state & mm == vv`, jump `oo`; else next. Mask 0 is a plain goto (CODE 1 @4540) |
| 2 | 4 | `02 nn ii` | say string `ii` + (abs(r) mod `nn`), r from `_Random` (JT 331, the `divs.l` remainder); every say draws one, `nn` is 1, 2 or 3 (CODE 1 @4582, CODE 2 @18340) |
| 3 | 6 + 2(k + c) | `03 k c xx ii` + `k + c` offsets | prompt; match the typed words against the `c` keywords at string `ii + k`; keyword j jumps through offset entry `k + j` (CODE 1 @4636, @4848). No match: continue after the offsets |
| 4 | 6 | `04 xx mm vv` | `state = (state & ~mm) \| vv` (CODE 1 @4914) |
| 5 | 6 | `05 xx eeee` | event `eeee`; `'STOP'` ends the conversation (CODE 1 @4962) |

`xx` bytes are not read. Op 3’s `k` is 0 in every script, and its
input routine ignores it. Op 2 only sets the text the dialog shows,
so consecutive says leave the last one on screen.

**Tests** (CODE 2 @18406): `'dark'` is true unless a Flashlight (id 2) is
at the top level of the inventory (JT 224 with 1) and on (state
bit 0); `'lock'` is true while player `+$1AE`, the trigger-23 door
timer, runs. **Any other code tests true.** Each is used once:
`'dark'` by scri 138 (L9 (9,17), on “We Can See In The Dark… Can
You?”), `'lock'` by scri 153 (L18 (30,3), two cells from trigger 23
at (29,5)). **Events** (CODE 2 @18394) do nothing; only `'STOP'` matters,
and the interpreter tests it itself.

#### Matching what the player types (op 3)

1. The input routine (CODE 2 @18060) reads the text field (at most 40
   characters) when Speak is pressed and converts it to a C string (JT
   70). Bye (item 2) ends the conversation. It empties the field
   (`_SetIText` with an empty string) when it starts (CODE 2 @18116)
   and again after reading it on Speak (@18292). Before each
   `_ModalDialog` it lights Speak (JT 288, hilite 0) if the field
   holds text and dims it (255) if not (@18152). So each prompt starts
   with an empty field and Speak dimmed, and Return does nothing until
   something is typed.
2. Exactly `bye`, lower case, ends it too (`strcmp` JT 341 against
   CODE 1 @4910). “Bye” is matched like any other word.
3. The text is split with `strtok`: the first word on space, CR or tab
   (CODE 1 @4906), later words on space only (CODE 1 @4904). Text of
   only spaces gives no word, and execution continues after the
   offsets (the original tests a score it never set, CODE 1 @4842; in
   practice no match).
4. Each word is scored against every keyword: `matched × 200 /
   (len(word) + len(keyword))` (CODE 1 @6056, `muls.w #$C8`, `divs.l`
   at @7760). `matched` is the Ratcliff/Obershelp count (CODE 1 @6152):
   the longest common run, then the same on the pieces to its left
   and right, with A–Z folded to lower case (JT 333).
   Starts are tried word position outer, keyword position inner,
   both from 0, and a run must be strictly longer to replace the
   best (@6282), so of equal runs the one earliest in the typed word
   (then in the keyword) is taken. The left pieces are matched only
   if both are non-empty, likewise the right. Ties matter: `atatck`
   takes `at` first and scores 83 against `attack`; the later `ck`
   would give 66.
   A later keyword
   needs a strictly higher score to win.
5. The best score is **reset for every word** (@4762), so **only
   the last word counts**: “tell me your name” finds `name`; “name
   please” matches nothing.
6. A score above 80 (`cmpi.w #$50` / `ble`, @4842) jumps through the
   offset table; otherwise execution continues after it.

Examples: `Name`, `nam`, `nme` and `names` all match `name` (100,
85, 85, 88); `dead` against `death` scores 66 and fails.

#### What the 28 scripts use

396 says (372 fixed; 14 pick one of two, 10 one of three), 29
prompts, 383 state jumps (372 plain gotos), 12 state writes, 2
tests and 28 `STOP`s, one per script. Nine scripts (128, 130, 131,
132, 135, 146, 151, 152, 154) keep a one-bit flag in the state
word; scri 144 (L14 (16,1)) steps bits 0–1 through 0, 1, 2.

Checked by running the code: `tools/check_claims.py
scri_interpreter` decodes every script with JT 19 and runs it with
JT 21, the four callbacks replaced by Python hooks, against a model
of this section: every keyword of every script, plus mixed-case,
multi-word, misspelt, nonsense and “Bye” inputs, with the tests
both ways and two starting states. 56 runs, 1,349 prompts answered,
no difference.

---

### Palettes (`clut`)

`clut` **256** (578 bytes) is **not** a palette. It is the About box’s
credits, stored under type `'clut'`: Mac Roman text in 41 lines, each
ended by a carriage return. The first line is empty (the first byte is
that carriage return), the 1993 Bungie copyright notice is line 1, and
the last line is `#E`. Headings are marked `#B`, the end `#E` (see
**The About box**). It is not a Pascal string; the first byte is the
carriage return.

The real palettes are `clut` 128–135: 128 bytes each.

| Field | Type | Observed |
|---|---|---|
| seed | u32be | 0 |
| flags | u16be | 0 |
| size | u16be | 14 (→ 15 colours) |
| entries | 15 × (u16 index, u16 R, u16 G, u16 B) | index 0..14; Mac 16-bit channel, 8-bit = value >> 8 |

They are not per-variation tables. Each is planted at palette indices
106–120 (`$6A`–`$78`). `clut` 128 is a blue ramp, (231, 239, 255) down
to (16, 16, 49), and fills those entries while a dialog shows the true
palette (JT 187). 129–135 are the 3D view’s fade colours, one per
level (see **The planted fade colours**). PNGs: `reference/palettes/clut_128.png` … `clut_135.png`.

### `.256` — art resources

50 resources in v2.0 `Shapes.rsrc`, IDs 128–137, 139–142, 148–167,
187–202. Packed bytes are **not** a header plus a raster. Offset 0
is a `u32be` decompressed size; offset 4 is the first opcode of a
compressed stream. The decoder was **read from the 68020
disassembly** of CODE 8 at offset 2206 (the `.256` loader’s
`(source, destination)` call) and is implemented in
`tools/decode_256.py`. It emits exactly the declared size on 50/50.
37/50 also consume the packed input in full; 13 stop when the
output is complete and leave an unread packed tail. That is the
original engine’s behaviour: the loop is copied from it.

Extractor: `tools/extract_256.py`. Per-tile PNGs:
`reference/docs/256/<id>/pal<n>/tile_<nn>_<w>x<h>.png`, walls drawn
as the game draws them (see **How the drawers read s3**). Contact
sheets: `reference/docs/256/<id>_sheet.png`.

#### How it was solved

Four rounds of statistical modelling of the packed bytes all
failed: PackBits; five literal-default RLE variants keyed on the
high bit; “a byte already in the colour table is a literal”; and
“sections 1–3 are stored uncompressed.” Those models were pointed
at a stream of opcodes, which is why they produced geometric
high-bit histograms and why 196’s 0.4% expansion (32628 → 32768)
looked impossible for a per-literal opcode.

The working decoder was not inferred. The type literal
`2E 32 35 36` (`.256`) sits in CODE 5. Following that site to
`GetResource` and through the jump table lands on CODE 8 offset
2206. The routine is 88 bytes and a two-opcode loop; it is not
PackBits.

#### Decompression (CODE 8 @2206)

Read from the disassembly, not inferred. Instruction
correspondence: `MOVE.L (A2),D4` reads the size; `ADDQ.W #4,A3`
sets the stream start; `MOVE.B (A3)+,D0` fetches the opcode;
`CMPI.W #$0080,D0` / `BGE` splits the cases; `ADDQ.W #3,D0` is
the run bias; `SUBI.W #$007F,D0` the literal bias; `CMP.L D2,D4`
/ `BGT` loops while size > total.

```
size = read_u32be(src[0:4])       // NOT part of the stream
p = 4; out = []
while size > len(out):
    b = src[p]; p += 1
    if b < 0x80:                  // RUN
        n = b + 3                 // 3..130
        v = src[p]; p += 1
        out += [v] * n
    else:                         // LITERAL
        n = b - 0x7F              // 1..128
        out += src[p:p+n]; p += n
```

| control | meaning | consume | emit |
|---|---|---|---|
| `$00..$7F` (0..127) | repeat, `n = b + 3`, of the next byte | 2 | 3..130 |
| `$80..$FF` (128..255) | literal, `n = b - $7F` (127) | 1+n | 1..128 |

Stop when emitted >= the declared u32be at src+0. There is no skip
opcode, no transparent run, and no 16-bit length.

ANOMALY: 11,372 bytes of packed data remain after the declared
count is met on resource 192, starting `13 14 15 16`. It is not
missing tile data, and the game never reads it: the decoder stops at
the declared count (`CMP.L D2,D4` / `BGT`). 13/50 resources leave an
unread packed tail the same way. A port ignores the tails.

There is no format tag, no 23-byte packed header, and no
raw/compressed boundary inside the resource. Packed offset 4 is
the first opcode. The four “malformed directories” (161 / 162 /
167 / 189) were short first literal runs.

#### Decompressed header — 18 bytes

Verified on all 50.

| Offset | Type | Field |
|---|---|---|
| 0x00 | u16be | tile count |
| 0x02 | u32be | v1 |
| 0x06 | u32be | v2 |
| 0x0A | u32be | v3 |
| 0x0E | u32be | v4 |

Sections: s0 = `[0x12, v1)`, s1 = `[v1, v2)`, s2 = `[v2, v3)`,
s3 = `[v3, v3+v4)`. Relations, 50/50:

- `tile_count == (v2 - v1) / 32` — tile count is the s1 record count
- `v3 + v4 == size` — v4 is the **length** of s3, not a fifth offset

s2 record count is `(v3 - v2) / 16` and is **not** always
`tile_count`. Iterate s2 by that quotient. Resource 192 has 22 s1
records and 23 s2 records; 193 gives 13, 194 gives 14, 195–202
give 2 (those match `tile_count`). s3 is not one raster: it is
the s2 rectangles plus align-4 padding between them.

| ID | tiles (s1) | s2 | v1 | v2 | v3 | v4 | first tiles (W×H) |
|---|---|---|---|---|---|---|---|
| 192 | 22 | 23 | 1944 | 2648 | 3016 | 182976 | 113×113, 85×113, 84×113 |
| 193 | 13 | 13 | 2616 | 3032 | 3240 | 100988 | 119×120, 90×120, 88×120 |
| 194 | 14 | 14 | 2072 | 2520 | 2744 | 180604 | 120×120, 120×120, 119×121 |
| 195–202 | 2 | 2 | 280 | 344 | 376 | 32768 | 128×128, 128×128 |

None of 192 / 193 / 194’s v4 values divide by 128. 195–202 are
the uniform case: two 128×128 images, 128×128×2 = 32768 = v4.
`[0x12, v1)` is byte-identical across those eight. 192’s extra
s2 record is tile 22 (84×113); that rectangle is the 9,492-byte
tail that a `tile_count`-only walk missed.

#### s0 — colour tables

Six bytes at 0x12, all 50: `u16be 0x0200`, `u16be` table count,
`u16be` entries per table. Tables begin at decompressed offset
**24**, first index **3**, stride **8** (Mac ColorSpec: `u16be`
index + three `u16be` channels; 8-bit = value >> 8). They sit at
fixed offsets counted **back from v1**: last table ends at v1 on
50/50. Enumerated table count matches `u16be@0x14` on 50/50.
Within one resource every table has the same first/last index.

| ID | tables | entries | first | last | last-end == v1 |
|---|---|---|---|---|---|
| 192 | 3 | 80 | 3 | 82 | yes (1944) |
| 193 | 4 | 81 | 3 | 83 | yes (2616) |
| 194 | 4 | 64 | 3 | 66 | yes (2072) |
| 195–202 | 2 | 16 | 3 | 18 | yes (280) |

Each resource has its **own** tables. Index values conflict
between resources. 192’s three tables cover the same 3–82 range
with different RGB. 195–202’s two tables both cover 3–18;
merging them produces 15 RGB conflicts. Native indices are not global:
each level’s palette is built from these tables (see **The level
palette**) and every texel is remapped into it.

#### Which colour table a shape uses

A tile has no table of its own. Every tile of a loaded resource uses
the table named by its cache slot’s variation (slot `+6`), which JT 180
(CODE 5 @794) sets from the top four bits of the word that marked the
slot:

| art | variation |
|---|---|
| walls, decorations | from the `texture_list` word; 0–3 all occur |
| creatures | from the type’s shape word (JT 240): 1 for types 12, 13, 15, 16 (`$1005`, `$100B`, `$1001`, `$100E`), else 0 |
| resource 128 (items, objects) | 0 (JT 180(0)) |
| weapon overlay, dialog art | 0 (JT 182 clears `+6`; weapon words are `$14`–`$18`) |

Every variation the levels use is below its resource’s table count.
`extract_256.py`’s `record_index % table_count` is wrong.

The load remap (CODE 5 @3670) takes, for each entry e of that table,
the first palette entry equal on all three `u16`s (CODE 5 @2916). With
flag 0 (the palette build and the weapon) a result of 0 becomes 1; with
flag 1 (dialog art) it stays 0. The result goes to LUT[table 0 entry
e’s index word] and into that word. Then LUT[header `+$12`] = 0,
`+$12` is cleared, and every s3 byte becomes LUT[byte] (CODE 5 @4). All
tables’ index words run 3, 4, 5, …, so native texel p shows entry p − 3
of the slot’s table. Palette entry 0 is white and the sprite drawers
skip texel 0, so a white texel in the world shows entry 1,
(238, 238, 238).

A slot that stays loaded across a level change is remapped again from
its remapped pixels: the key is the index word the last remap wrote, and
when two entries share a key the later entry wins. On the shipped levels
this changes one colour (ANOMALY): resource 193 kept from level 24
(variation 3, texels 19 and 20 white and (238, 238, 238), both 1) to
level 18 (variation 0). Texel 19 then shows (193, 121, 38), texel 20’s
colour, instead of (204, 129, 44), until 193 is freed.

#### Reserved indices

Colour tables universally begin at index 3, so 0 / 1 / 2 are
reserved. There are **two** transparent things and neither
substitutes for the other:

- **Index 0 is padding.** It is the blank margin the artwork sits
  in: 485 bytes across all 50, exactly the padding total, never a
  tile pixel. It must be **discarded, not looked up**. Palette
  entry 0 is **white**; drawing it paints a white box around
  everything.
- **Index 2 is the artwork’s own see-through colour.** Header byte
  `+$12` names it: 2 on all 50 resources, but nothing should assume
  that. On load, CODE 5 @3670 maps each colour-table entry to its
  game-palette slot, maps the `+$12` index to 0, and rewrites every
  pixel through that table (CODE 5 @4). The sprite drawers skip
  texel 0, so the see-through index is what they skip. With index 2
  treated as alpha, **0/50** resources have unmapped pixels.
  Across the earlier 35 resources that showed “unmapped” bytes,
  every such byte was index 2.
- **Index 1 never appears** anywhere in s3.

Resources with zero index-2 bytes are the opaque ones: 187–191,
193, 194, 195–202. Default extract writes RGBA with index 2 as
alpha 0. `--magenta` paints it opaque magenta instead.

A shade table’s first row is the **top** row of its PNG. Row 0 is
the unfogged identity palette and row 15 is solid black, so
reading them the wrong way round gives a black sprite with
correct edges. Everything from the original is top-down: window
rectangles, sprite rows, wall columns (byte 0 of a column is its
top), shade table rows.

The art is **data** and the shade table is **colour**. Reading
the art through a colour curve corrupts the indices; reading
the table without one makes every mid tone too bright.

#### s1 — 32 bytes per record, class tag (NOT geometry)

s1 does **not** hold pixel width, pixel height, or s3 offsets
(those are s2). A brute-force of every u16 pair as pixel dimensions
and every u16/u32 column as an s3 offset returned **0** passing
layouts (`sum(w×h)` plus align-4 equals v4 and the offsets
partition `[0, v4)`). Object s1 world-space width/height/lift live
at `+$8`/`+$A`/`+$C` (see **Billboards**).

`u16[0]` is a **class tag**. The game reads it only as 6 or not 6
(CODE 5 @1884, below), which picks the wall path or the plain one. It is
**not** a palette selector: its range does not fit
`0 .. (table_count-1)` under any 0-based, 1-based, or modulo
reading.

| Class | Role | Resources |
|---|---|---|
| 1–5 | walls and floors | 192, 193 use `{1,2,3,4,5}`; 194 uses `{1,4}`; 195–202 use `{1}` |
| 6 | everything else | every record of 128–191 |

HYPOTHESIS: a wall's class is the wall tag the tile was cut for.
192’s first five tiles are 113×113, 85×113, 84×113, 57×113, 42×114
(width × height) with class tags 1, 3, 2, 4, 5: the full width, the
¾ spans of tags 3 and 2, the centred half of tag 4, and about the
chamfer's diagonal for tag 5. The height is the same on every 192
tile (113; 120 on 193 and 194). The game itself reads the tag in one
place, and only to tell 6 from the rest. `unpack_wall_descriptor`
(CODE 5 @1884) compares it with 6. Class 6 records only the mirror
bit (`$4000`) and the `$8000` bit of s1 `+2`. Any other class takes the wall path: the layer shape when s1
`+2` has `$8000`, then the overlay test (@2030). Classes 1–5 are never
told apart, so the tag does not change how a wall is drawn. The two
other routines that read s1 records, `shape_frame_size` (@1306) and
`unpack_object_descriptor` (@1454), do not read it; they are the only
other places the code indexes 32-byte s1 records. The hypothesis
above is about how the tiles were cut, not about the game.

Object s1 (CODE 5 @1454): `+$8` (8) width, `+$A` (10) height,
`+$C` (12) lift. Billboard bottom = `view+$0C` (12) (−614) + lift.
Some class-6 records’ `i16[4]` / `i16[5]` are integer multiples of
that tile’s dimensions (`i16[4]` (width) `== k ×` the tile’s width,
`i16[5]` (height) `== k ×` its height; 187 tile 0 is 1536 × 816 =
3 × (512 × 272)) on 128, 134, 141, 153, 155–161, 163, 165, 187–191). 192–202
have zeros there except the overlay group (see **Composited tiles**).
`i16[6]` is the lift (−66 on 128 tile 0, half its height of 132).

`u16[1]` carries `$4000` (16384) when the blit walks
backwards. A mirrored s1 shares its raster with its original.
The weapon overlay uses this for the typed LEFT command; see
**Weapon overlay**.

#### Composited tiles (s1 overlay)

s1 records 14–17 of resource 192 all point at s2[14] (113×113) and
carry an **overlay**: `u16[3]` names a second shape (s2 15/16/17/18,
each 49 wide and 48 tall, solid stone) and a u32be at s1 `+$E` (14)
gives the destination offset, 4423 (`$1147`) = `39*113 + 16`:
column 39, row 16 of the wall, rect (39, 16)–(88, 64).

CODE 5 @2030 tests s1 `+$6` (6) and blits via @42: long-copy,
48/4 longs per column, then `dest_skip = 113 - 48 = 65` to the next
column. **No transparency test** — it is an unconditional paste.
Before compositing those tiles contain 2352 texels of index 2 in
that rect, emitted as 49 identical `2D 02` repeat runs, one per
column.

This is a memory saving: four wall variants stored as one
12,769-byte base plus four 2,352-byte patches. It is **not** a
decoder bug — the RLE stream and the opcode table are both correct.
Export (`tools/export_256_indices.py` `native_plane`) applies the
blit. Across all 50 resources only these four s1 records have
`u16[3] != 0`.

`u16[2]` on 192 is the base s2 index (records 14–17 share
`u16[2]=14`).

163 s1 0 and 1 are ordinary sprite records; `u16[1]` = `$2000` (8192)
is the floor-decal bit (see **Billboards**). Do not read sprite s1
with the wall overlay layout.

#### s2 — 16 bytes per record, geometry

`u32be` offset into s3, then `u16be` width (`+4`) and `u16be` height
(`+6`) on screen, then 8 zero bytes. The order of the two words is the
same for every class; the order of the bytes is not:

| Class | Bytes | Pixel `(x, y)` |
|---|---|---|
| 1–5 (walls) | column by column, each column top down | `src[x * height + y]` |
| 6 | row by row | `src[y * width + x]` |

`extract_256.py` picks the reading from `s1.u16[0]`, not from a
hardcoded resource ID.

**How the drawers read s3.** CODE 5 @1618 copies s2 `+4` and `+6` to
the shape record's `+0` (width on screen) and `+2` (height on screen)
for every class (CODE 5 @1844, @1852). Walls (classes 1–5) are stored
**column by column**: the texel at column `c` (left to right on the
wall) and row `v` (top down) is byte `c × (s2 +6) + v` (CODE 5 @5970
`muls.w $2(a4)`, read at @8192). Sprites (class 6) are stored **row by
row**: the texel at `(x, y)` is byte `y × (s2 +4) + x` (CODE 5 @5250,
@8676). The decal layer reads the same way (CODE 5 @6744–@6760).
The 2D path agrees: JT 186 transposes classes 1–5 into row order for
CopyBits and copies class 6 as it is. Until 3 December 2026
`extract_256.py` read walls row by row, so wall images made before
then are the game's walls turned about the diagonal (hieroglyphs in
rows that the game draws in columns). A screenshot of the game (the
one on Wikipedia's *Pathways into Darkness* page) shows 194 tile 4,
the mosaic panel, with its grey stone jambs down both sides, as the
column reading gives; the row reading puts them across the top and
bottom.

The data agree. Every 192 wall tile is 113 tall and every 193 and 194
tile 120, while the width varies with the span the tile was cut for.
192 tiles 15–18 (49 wide, 48 tall) patch a hole in tile 14 that is 49
columns of 48 bytes; the overlay offset only fits with 113-byte
columns (see **Composited tiles**).

Class 6 is confirmed by content. Square tiles cannot distinguish
`(h, w)` from `(w, h)`: 128 tile 25 (43×43 grey sentinel with a
lamp stack) and 129 tile 2 (101×101 one-eyed green creature)
render correctly under either order. Every non-square class-6
tile sheared when read as rows of s2 `+6` bytes, the old wall
reading (horizontal correlation kept, vertical destroyed). Under the class-6 order, 129 tile 12
is a standing creature, 187 tile 0 is an upright jungle /
pyramid landscape, 191 tile 0 is the readable “PATHWAYS INTO
DARKNESS” chrome logo, and 128 tile 1 is the 357×20 wordmark.
All four are sideways if class 6 is read that way, or if
class 6 is read column-major (that alternative is a diagonal
flip of the correct image; it also transposes the already-correct
squares). Class-6 resources reaching isotropy (mean vertical and
horizontal opaque-pixel correlation within 0.15): **1/39**
before the field-order fix, **34/39** after.

Reading class 1–5 walls row by row with the class-6 stride drops
the control group from 10/11 isotropic to 8/11 (192 and 194 shear;
195–202 are square and cannot show it). Do not use one byte order
for both classes.

The leftover anisotropic class-6 resources are 131, 151, 155,
157, 163. 131 (wraith), 155 (ladders / floor rune), 157
(mushroom mounds / puddles), and 163 (two wide 8-point stars)
are recognisable; the remaining Δ is content. **151 tile 2
(105×39) is still sheared under both orders** — tiles 0 and 1
of that resource are coherent first-person gun barrels. That
tile is not fixed by the class tag.

#### Partition arithmetic — 50/50 PASS

`sum(width * height)` across all s2 records, plus align-4
padding **between tiles**, equals v4 exactly. The offsets
partition `[0, v4)` with no gaps and no overlaps. Padding is
after each rectangle, not after each row: 494/494 tiles have
`gap == align4(w * h)`. A stride sweep of declared width ±4
found no control-like vertical-correlation peak.

192 without the 23rd s2 record left 9,492 bytes (84×113) plus
align-4; that was an off-by-one in the walker, not a bad model.

#### Resource identification

Walls by level band: 192 (levels 0–6), 194 (7–15), 193 (16–24).
A `texture_list` index plus 128 is the resource ID. That rule
appears in the shipped loader as `ADD.W #$0080`, independently
of the data-side derivation Loren Petrich published in 2000.

Decorations: 153–167, referenced by `texture_list` slots 1–7.
Not in any `texture_list`: 128–152, 187–191, 195–202. Resource
128 is still live art — item icons, the wordmark, and at least
one Ground Floor object. 148–152 are the first-person weapon
overlays. 13 resources have no shade table and never did: 187
to 191 and 195 to 202. None appear in any level’s load set.
190 has 35 tiles; 191 is title-screen art.

Identified from rendered content:

| ID | What it is |
|---|---|
| 128 | Inventory / HUD art: s1 1 is the 357×20 wordmark (no item uses it; only tile in the resource wider than 256); books, knife, chest, potion bottles, rug, lamp, M16, AK, shotgun, crystals, sentinel |
| 129 | One-eyed floating creature, walk / turn / death frames |
| 133 | Skeletal mummy with split headdress, walk and attack |
| 139 | Bulky humanoids, walk, attack, prone death |
| 148 | Walther P4 hands overlay |
| 149 | MP-41 hands overlay |
| 150 | AK-47 hands overlay |
| 151 | M-79 hands overlay |
| 152 | Survival Knife hands overlay |
| 163 | Two 8-point compass stars (177×40, 174×41) |
| 187 | Title landscape, jungle and stepped pyramid |
| 190 | Automap and compass: 35 tiles — 8×8 glyphs (corridors, junctions, stairs, direction arrows) plus a 64×100 parchment compass |
| 191 | “PATHWAYS INTO DARKNESS” chrome logo, 401×101 |
| 195–202 | Two 128×128 tiles each: floor (tile 0) and ceiling (tile 1) for the switched-off textured floor, chosen per level by JT 170 (see **Floors and ceilings**); not referenced by `texture_list`; no shade table |

190, 128, 187 and 191 are art that published fan sprite rips do
not contain, consistent with those rips having been captured
from gameplay rather than extracted from the file.

#### Open questions (this type)

Pixel decoding, s2 geometry, class-dependent field order,
reserved indices (0 = padding, discard; 2 = transparent), the
s3 partition, and **which s1 tile a wall descriptor selects**
(bits 0–6) are established. `$217F` is closed (out-of-range
s1index; skip). PID does **not** render floors or ceilings as
geometry (see **Floors and ceilings**); `.256` 195–202 exist as
art, have no shade table, and are not referenced by
`texture_list`. JT 170 picks one per level for the textured floor,
which is never drawn. s1 `+$8`/`+$A`/`+$C` (width /
height / lift) are under **Billboards**. Weapon-overlay frames
and `$4000` (16384) mirroring are under **Weapon overlay**.
Shade tables are per `(resource, variation)`, not per level.

---

### Saved Games — file layout

v2.0 `Saved Games` is one file holding every named slot. File size is
**258,340 + 9,112 × (highest block index − 24)**; a new file is
258,340 (blocks 0–24). One name: 267,452. Two names:
276,564. r16 (more names) is 294,788. Creator `påth`. Names are
128-byte Pascal strings at `k*128`.

**2,876 is the player-record stride. 9,112 is the per-save file
growth. They are unrelated quantities.** Player record `k` lives at
file offset `k*2876`. File bytes `[0, 1780)` are the name table
(10 × 128 Pascal strings) and the 10 × 25 u16be block-index table
starting at `0x0500`. CODE 2 @9638 / @9704 `FSRead` / `FSWrite`s
those 1,780 bytes into A5 `-$1ADC`. They overlap record 0 on disk
but are **not** part of the player I/O blob.

The live island begins at `k*2876 + 0x06F4`. CODE 2 @9788 / @9872
`SetFPos` to that offset and `FSRead` / `FSWrite` 2,876 bytes
into / from A5 `-$1A8A`. The save blob is a raw dump of that
live player buffer. Mapping: `mem+d = file k*2876+0x06F4+d`
throughout — there is no separate serialisation. Inventory is
at live `+$33C` = file `+0x0A30`. File `+0x0A00` is live
`+$30C` (46 bytes, zeros on the captures), not the tree.

| Rel | Type | Field |
|---|---|---|
| +0x06F4 | u16be | 12 |
| +0x06F6 | u16be | 2876 |
| +0x06F8 | u16be | slot `k` |
| +0x06FA | u32be | counter (CODE 2 `ADD.L` to mem+6) |
| +0x06FE | u16be | player `+$0A` **points**. CODE 6 @8206 adds catalog w2 the first time each item id is picked up or dropped, and never subtracts (**Score**). Shown live in the Progress panel as “scored %d of 41”. Catalog Map w2 is **0**; Gold Ingot w2 is 1. 1 on the one-name save and r16 k=3, 0 on the other seven — that 1 is not the Map. **Not** a boolean flag. |
| +0x0700 | u32be | player `+$0C` **treasure** accumulator. CODE 6 @8206 adds catalog w5. 0 on all nine captured records. |
| +0x0704–+0x0747 | — | zeros on all nine captured records |
| +0x0748 | u16be | dungeon argument. Load path pushes this into A5 `-$1AD8` via CODE 2 @8546. **0x0000 in all nine captured records.** Written together with `+0x074A` / `+0x074E`, this word **warps**: a save written for level 7 loaded a crystal-walled floor populated with ghouls (in-game test). |
| +0x074A | u32be | **live player X**, 10-bit fixed point |
| +0x074E | u32be | **live player Y**, 10-bit fixed point |
| +0x0752 | u16be | **live facing / yaw**. 512-unit circle (0..511). See below. |
| +0x0754 / +0x0756 | u16be | current / max HP. **Confirmed in game**: editing takes effect |
| +0x075A | 7 × 6 bytes | player `+$66`: weapon-proficiency records, keyed by STR# 2006 index 0..6. Each record is `u16be` rank (0 hidden, 1 Beginner, 2 Novice, 3 Expert) then `u32be` accumulated hit-damage. See Weapon proficiencies. |
| +0x07B2 | u32be | player `+$BE` total damage credited on hit (CODE 7 @16404 @17012) |
| +0x07B6 / +0x07CA | 5 × u32be | player `+$C2` / `+$D6`: shots fired / hits, keyed by the 5-entry weapon table at A5 `-$810` (not by STR# 2006 index) |
| +0x0826 | u8 | player `+$132` Infra-Red Goggles worn. See Worn gear |
| +0x0827 | u8 | player `+$133` Digital Watch worn |
| +0x0828 | u8 | player `+$134` Red Cloak worn |
| +0x0829 | u8 | player `+$135` Flashlight worn |
| +0x082A | u8 | player `+$136` Ruby Ring worn |
| +0x082B | u8 | player `+$137` Amethyst Ring worn |
| +0x0838 / +0x083A / +0x083C | u16be | player `+$144` / `+$146` / `+$148`: Cedar Box clone timer (armed to 3600), remembered item id, remembered word 2. See Cedar Box. |
| +0x0886 | u16be | player `+$192` ready-crystal slot (`$FFFF` = none). Yellow crystal is id 64. |
| +0x088C / +0x088E | u16be | player `+$198` ready-weapon inventory slot / `+$19A` rate-of-fire timer (ticks). See Weapon fire |
| +0x090A | u16be | player `+$216`, the number of active creatures (0–12). |
| +0x090C | u16be | player `+$218`, word 0 of active creature slot 0: that creature's t0 index (CODE 7 @5996). Not the level: writing it does not change the level (confirmed in game). |
| +0x0918 / +0x091A | u16be | player `+$224` / `+$226`, slot 0's `+$C` / `+$E`: the cell of its current waypoint (see **When a creature re-paths**). Not the player's position: writing them does not move the player (confirmed in game). |
| +0x091C | u16be | player `+$228`, word 0 of slot 1: its t0 index. The nine captured records hold 0, 1, 2, 12. |
| +0x0A00 | 46 bytes | player `+$30C` through `+$339`: the last 46 bytes of the creature projectile list (`+$2DA`, 6 × 16). Zeros on the captured saves. **Not** the inventory. |
| +0x0A2E | u16be | player `+$33A`, inventory walk head (0 on all nine captured records — slot 0 is the Map). |
| +0x0A30 | 256 × 8 | player `+$33C`, inventory records. Same four-word tree as the live A5 array. First-word `$FFFF` ends a linear scan; the other six terminator bytes are leftover, not a record. |

`+0x074A` is **not** a game clock. That reading is disproven. The
values 6903, 6989, 6808, 6963, 6780, 7133, 6910, 6828 are X
coordinates (`raw >> 10` = 6 on every captured record). There is
no derived “113–119 seconds into play.” The four unique local
saves are still a pristine corpus because home blocks 0–24 are
byte-identical to `dpin` 128 `[2876 + N*9112]`, not because of
any time field.

Live X/Y use the object-table encoding: sector = `raw >> 10`
(`ASR.L #10`). The writer (CODE 2 @8762–8788) does `LSL.L #10`
then `ADD.L #$200` and stores the two longs at `(A4)` and
`$0004(A4)`. @8830 copies those eight bytes to player+0x56.
player+0x56 is file `k*2876 + 0x074A`. The player has **no stored Z
coordinate**: the live position is those two longs only. CODE 2
@8546 writes exactly eight position bytes (`MOVE.L (A1)+,(A0)+`
twice). Confirmed in game: editing `+0x074A` teleports the player
on the same level, including into a wall — the load path writes
the position with no collision or sector check. `+0x0750` is the
low 16 bits of Y, not a separate field.

`+0x0752` is player+0x5E, the live facing: 512 units per circle,
increasing clockwise on the map as drawn (x right, y down).
**0 = east (+X), 128 = south (+Y), 256 = west (−X), 384 = north
(−Y).** The deciding code is the forward step, JT 145 (CODE 4 @38):
@78 `D1 94` `add.l d0,(a4)` adds `cos[facing] * speed >> 10` to X
and @100 `D1 AC 00 04` adds `sin[facing] * speed >> 10` to Y, with
cosine at A5 `-$1A8E` and sine at `-$1A92`. JT 147 stores the
cardinals itself: @822 `31 BC 04 00 7A 00` puts `$400` in cos[0],
@840 puts `$400` in sin[128], @878 puts `-$400` in cos[256]. Running
the VBL key handler (CODE 1 @998) with the up arrow at facing 0 moved
the player +17 in X and 0 in Y; left arrow lowers the facing;
strafe-left is facing − 128. The renderer (JT 146, facing copied at
CODE 3 @14950) and JT 148 (CODE 4 @1028, which searches the tangent table at
A5 `-$1A96`; see **Trig tables**) use the same frame. CODE 4 @4 (JT 144) wraps into
0..511.

An earlier reading had **0 = west**. It came from CODE 4 @3772, the
sound-pan angle `arctan(player − source) − facing` (@3836 `SUB.W
$5e(a0),d7`), read as “0 = straight ahead”. That angle is the bearing
plus 256, and the pan (CODE 2 @20652) cannot tell front from back, so
it does not define facing. Nine captured records hold 200, 202, 298,
302, 310, 318, 342, 422 at this word. `+0x091C` is not a facing
field: by file = live + `$06F4` it is player `+$228`, word 0 of
creature runtime slot 1 (`+$218 + 16`). Do not assume degrees.

**Vertical geometry** is in the next section. A screenshot
measurement that put wall height at 1,080 raw units (pillar
capital flush with the ceiling) is superseded: the 3D path
stores −614 and +409, span 1,023.

`+0x0918` / `+0x091A` are not mirrors of the live position: they are
active creature slot 0's waypoint cell (player `+$224` / `+$226`), so
they match the player's cell only by chance. The live position's axes,
X then Y, come from the CODE 2 store order (the same as the object
table) and the in-game `+0x074A` edit.

File offset **`0x06C2`** (not a player-record relative) is
`table[9][0]`, level 0’s entry in the live row 9. CODE 2 @8436
writes a fresh block index into `table[9][level]` (`0x06C2` + 2 ×
level, level = A5 `-$1AD8`), not the level itself. Loading copies the
slot’s row over row 9 (CODE 2 @10356), so in a saved file it is a
sink, not a block-index authority. `set-block` still writes the
word. Do not confuse it with `+0x090C`.

ItemCheat’s v1.1 X=1868 / Y=1872 / level=1875 do **not** apply to 2.0.

Inventory records are four `u16be` and form a **tree**, the same
8-byte shape as world-item rows in `dpin` t2:

| Off | Field | Meaning |
|---|---|---|
| +0 | id | indexes the item catalog and STR# 2000 / 1001 |
| +2 | state | suffix / ready / worn / on-off; STR# 2008 |
| +4 | word 2 | **overloaded by item class**: container first-child slot; magazine round count; crystal charge threshold (CODE 7 @16002 `ADD.W` to +$4); flashlight battery. Flashlight instance word 2 (`+$4`) is battery charge. At zero JT 214 still flips state bit 0 (CODE 6 @2544), then returns code 3 with no message and the light (`+$135`) unchanged, so the line gains or loses “ (on)” though the light does not change. Shipped saves carry 2880 (`$0B40`). World-item flashlights on the ground carry 0 |
| +6 | next-sibling | slot index of the next item in the same container (or the next top-level item). `$FFFF` ends the chain |

Word 3 is **not** a catalog instance id and not a lazy free-list.
The knife’s `0003` is a sibling slot, not an instance number assigned
from holes 1, 2, 5, 8. Containers hold children via +$4; a magazine
sits inside a weapon the same way. Live records are at A5 `-$1A8A`
+ `$33C`, stride 8 (`ASL.L #3`), max 256. The save I/O blob is a
raw dump of that array: file `k*2876 + 0x0A30`. There is no
separate packed serialisation. Slot numbers in word 2 / word 3
are the same indices the running game uses. File `+0x0A00` is
player `+$30C` (48 bytes before the array), the `+$30C` offset
that was wrongly called the live inventory earlier. A linear
scan of `+0x0A00` treats six zero words as fake Maps and shifts
every sibling pointer by 6; the tree only coheres from `+0x0A30`.
The terminator is a **single** `$FFFF` word, not an 8-byte
`$FFFF` record. Early 3-item saves can leave a dangling
sibling (Flashlight `next=5` with only slots 0–2 written) — a
stale default, not a hidden record past the terminator.

One-name file (`data/saves/Saved Games` / `reference/saves/Saved
Games`, 267,452, SHA-256 prefix `a4f03eb9b09e0470`): name
`Pathways Out of Darkness` at 0; live X/Y 6903 / 2669 (sectors
6, 2); dungeon 0; HP 60/60; inert level 0 at (6, 2); inventory
Map / Watch / Flashlight / Walther ammo / Walther / sack / Colt /
… leftover 68k strings `uncompress_world`, `DATAINIT` in unused
space. Longest zero run = 598. This is one populated save, not
two near-identical slots. Home blocks 0–24 match `dpin` 128.

Two-name files (`Saved Games AAA-AAB`, `Saved Games r14`): names `AAA`
at byte 0, `AAB` at byte 128. Live X at `0x074A` and `0x074A+2876`.
r14 X 6808 vs 6963 (both sector 6). Player-island AAA vs AAB differs
in the live X/Y longs, `u16@0x0752`, inventory append, knife sibling
slot, plus bytes `0x0840` and `0x0864`. By file = live + `$6F4` those
are player `+$14C`, the once-bits of triggers with `type_addl` 16–23
(byte `+$14A + (type_addl >> 3)`, bit `type_addl & 7`; see **Trigger
values**), and player `+$170`, the once-per-item points bits of item
ids 48–55 (byte `+$16A + (id >> 3)`, bit `id & 7`, CODE 6 @8284–@8324;
see **Score**). They are not a pickup map: the items on the ground are
kept in the 9,112-byte world blocks. The 32×32 explored-bitmap for
Ground Floor sits in the 260-byte tail (156 tiles in the captured
save, including (6, 2)).

#### Per-level world state (9,112-byte blocks)

The 25 home blocks of 9,112 bytes start at file offset **30,540**
(`$774C`), indices 0–24. Extra live copies sit at indices 25+.
`file_pos = index * 9112 + 30540`. File **`0x06C2`**
(`table[9][0]`) is a sink: loading overwrites row 9 from the slot’s
row, and CODE 2 @8436 writes a fresh block index into
`table[9][level]` when it stores a level’s block. It is not the
block-index authority. On level 24 CODE 2 @8436 stores nothing
(@8446), so that level’s changes are not kept when the player leaves
it or saves. `+0x090C` is not the level but active creature slot
0's t0 index (see the table). The level loaded is `+0x0748`.

- CODE 4 @1466 (jump table entry 152) does `NewPtr $2398` (9,112)
  into A5 `-$1A86` (and `$41C2` into `-$1A82`, `$0B3C` into
  `-$1A8A`).
- CODE 2 @10066 `SetFPos` to `index*9112 + 30540` then `FSRead`.
- CODE 2 @10174 is the matching `FSWrite`.

**Repair on open (CODE 2 @10492).** When the Saved Games file is
opened, the game counts the blocks it holds, `(EOF − 30,540) / 9,112`
(signed, truncated). Only named slots are checked: a slot 0–7 whose
name is not empty and whose level table holds a block index at or past
that count (signed words) has its name cleared, which drops that save.
If any was, ALRT 129 (JT 265) shows STR# 128[15] with “ID= -1” and the
header is rewritten.

**A save can be lost this way.** Save (CODE 2 @7732) ignores the result
of writing the level's world block (@8436). If that write fails, ALRT
129 appears, but the header and the player record are still written and
the game reports the save as made. Its level table then points past the
end of the file, so the next start clears it. A full disk is the likely
cause (inferred; the check only makes the write fail). A port should
stop the save when the world block fails.

**New blocks (CODE 2 @10670)** take the lowest index from 25 up that
no named slot’s table uses; rows 8 and 9 always count as used.

An earlier window at **39,392** was 8,852 bytes late. The claim
that those 25 blocks are live world state was **correct**; only
the offset was wrong. Do not use 39,392.

Internal layout, from the sentinel initialiser (jump table entry
164) and every `LEA` displacement observed against `-$1A86(A5)`:

| Offset | Size | Contents |
|---|---|---|
| 0x0000 | u16 | t0 count, max 60 |
| 0x0002 | 480 | t0: 60 × 8, monsters `(type, hp, 0, object index)`. type indexes STR# 2001 |
| 0x01E2 | u16 | t1 count, max 30 |
| 0x01E4 | 120 | t1: 30 × 4, `(object index, t2 slot)` |
| 0x025C | 320 | t2: 40 × 8, world item instances. Same four-word tree as an inventory record: `(id, state, word2, next-sibling)`. `$FFFF` in word 0 marks empty. Word 2 is the authored round count on magazines (see Item catalog). |
| 0x039C | 60 | t3: 15 × 4, door runtime. `+0` command, `+2` position `0..$400` (1024). Authored in the 9112-byte world image; no code initialiser. See **Doors** |
| 0x03D8 | 8000 | **500 records of 16 bytes — the object table** |
| 0x2318 | 128 | the automap’s seen bitmap, 32 × 32 bits (see **The automap**); zero in `dpin` 128, cleared by JT 164 and JT 169 |
| **total** | **9112** | `$2398` |

t0 words: 0 the creature type (CODE 7 @2630 tests 11, the Sentinel), 1
its HP (damage is subtracted at @2822), 2 always 0 (`place_creature`
clears it, CODE 7 @162, and nothing reads it), 3 its object. t1 words:
0 the item’s object, 1 its t2 slot (CODE 2 @13708).
t3 command/position are under **Doors**. t2 is the world-item tree,
not an OPEN blob.

**Unreached t2 records.** In `dpin` 128, 53 t2 records are in use
(word 0 not `$FFFF`) but no t1 entry reaches them, as a root or
through container word 2 and sibling word 3 links: L0 11, L2 1, L5 1,
L6 7, L9 17, L10 1, L11 1, L14 5, L15 3, L17 1, L19 3, L23 2. 45 are
magazines or 40mm cartridges. Nothing points at them: no t1 entry, no
reached record, no object (objects have no t2 field) and no creature
(t0 word 2 is 0 on all 1,218). The game never reaches them. Search and
auto-pickup go through t1, and t1 changes only by pickup (after the
tree has been moved out), drop and JT 168 (append) and JT 164 (clear).
They do hold slots, because every free-slot test reads word 0 alone
(CODE 6 @7024, CODE 6 @6184, CODE 4 @5594). So a new game's L14 has
all 40 slots in use and refuses every drop with STR# 1000[7] until
something there has been taken, and L9 has one free slot; every other
level takes a drop as first entered (`check_claims.py items`). Load them as
in-use records and never show them. Free records also keep their old
words 1–3, since a record is freed by writing word 0 alone (CODE 6
@6280), and t1 keeps stale entries past its count: the worlds were
saved after play by a build or tool that could leave records behind,
which the shipped code cannot.

Home blocks 0–24 at 30,540 are byte-identical to `dpin` 128
`[2876 + N*9112]` on every captured v2.0 save (25/25). They are
also identical across the four unique local files. Extra blocks
at 25+ are per-named-save live copies and do differ. Level 0
home: 144 live, 356 free (`$FFFE` at +0x0E), trailer 128 zeros.

#### Object table at +0x03D8

500 entries of 16 bytes. Field map from every read and write of
a displacement 0..15 off `[-$1A86(A5)] + $03D8`:

| Off | Type | Field |
|---|---|---|
| 0x00 | u32be | X, 10-bit fixed point |
| 0x04 | u32be | Y, 10-bit fixed point |
| 0x08 | u16be | packed shape descriptor (same format as wall pairs) |
| 0x0A | u16be | flags. Bits 0–2: the view mask (drawn when they share a bit with view `+$18`); an item with any of them set is taken by auto-pickup. Bits 4–7: the billboard's remap bank (see **Sprites and translucency**). `$2000`: listed by the renderer since the last missile step (set CODE 5 @17856; read and cleared only by the creature-missile step, see **Projectiles**). `$4000`: on creatures (cleared at death) and on authored scenery such as the pillars; JT 198 aims only at these and a respawn avoids their cell. `$8000`: a creature not in the active list (set by JT 241 and on deactivation, cleared on activation). Bit 3 and bits 8–12 are unused |
| 0x0C | u16be | unused. Zero on all 27,904 live objects; JT 157 never writes it (CODE 4 @3204) |
| 0x0E | u16be | next-index link. `$FFFE` = free slot. `$FFFF` = end of chain |

Sector derivation is **`raw >> 10`** (`ASR.L #10`). Sites: CODE 4
@3590, CODE 7 @6976. The writer (CODE 2 @8754) does `LSL.L #10`
then `ADD.L #$200` to place an object at a cell centre. `$200`
is a **writer-side centring constant only**. `(raw − $200) >> 10`
agrees with the reader **only** when `raw` ends in `$200`.
Off-centre objects were previously reported one cell west and
north.

`Sector.item` is the **head of a chain**. `$000E` links objects
that share a cell. Worked example, one-name save, level 0, the
only corpse at sector (14,6):

```
item=114
114 → 87 → 56 → 55 → 54 → 49 → 31 → $FFFF
x_raw ~14800–14960, y_raw ~6600–6660  →  (14,6) via raw>>10
descriptors 0xC030, 0xC015, 0xC02D (resource 128) and 0xCE00
(resource 156)
```

That chain is the corpse’s inventory, not a second sector.

Confirmed identifications (level 0 dump, one-name save):

- Save runes at (6,2), (26,2), (5,10), (27,10) = obj[000],
  obj[052], obj[090], obj[091], all `desc=0xC000` (tag 6,
  selector 0, cache slot 0, resource 128, s1 index 0).
- Pillars `desc=0xCC80` / `0xCC81` / `0xCC82` → resource 153.
  `texture_list` slot 1 on levels 0–6 is 153.
- Pillars and corpses are **billboarded sprites at cell
  centres**, confirmed in game and by exact `.5` coordinates
  (`raw` ending in `$200` → `raw/1024 = N + 0.5`).

There is no free list: a slot is free when its link is `$FFFE`. JT 157
(CODE 4 @3204) takes the lowest free slot (a scan from 0), puts it at
the head of its cell's chain, writes X, Y, descriptor and flags and
returns the index; with all 500 in use it writes nothing and returns
−1. JT 241 and Drop (JT 215) test for −1; the creature projectile
launch (CODE 7 @9148), the armed Nuclear Device's drop (CODE 6
@2960) and JT 168 (CODE 4 @5692) do not (see **Projectiles**, **Use
effects (JT 214)** and **Items the game makes**). JT
159 (CODE 4 @3430) moves an object; JT 158 (CODE 4 @3328) unlinks one
and writes `$FFFE`; JT 164 writes `$FFFE` to all 500 links. The table
can fill in a long stay on one level, since bodies keep their objects
and respawns add more (the shipped levels hold at most 383 live
objects, L10); then JT 241 refuses and respawns stop.

JT 156 (CODE 4 @3088) rebuilds every chain: all 1,024 heads to
`$FFFF`, then objects 0 to 499 in order, each live one put at the head
of its cell's chain, so a rebuilt chain runs from the highest index
down; every stored chain in `dpin` 128 is in this order. Its one call
is in the level load (CODE 2 @8636): New Game, Open, Revert, every
change to another level and every load of level 24. Between loads JT
157 and JT 159 put the object at the head of its new cell's chain
whatever its index, and JT 158 leaves the rest in order.

`Sector.item` is an index into this table, not a template id and
not content. Because the table lives in save state, a fresh
game’s object layout comes from `dpin` 128.

### Item catalog (A5 `-$14D6`)

71 entries of 16 bytes (1,136 bytes) at A5 `-$14D6` (image
+2258) through `-$1066` (image +3394). Indexed by item id.
Installed once at startup from the Think C image (see **Think C
initialised-data image**). Not a resource. Names are STR# 2000
(71 entries, 0-based); examine text is STR# 1001.

`-$14D6` − `-$1066` is **1136**, exactly 71 × 16. The catalog and
the Cedar Box admit list are adjacent with no gap. That
independently confirms the entry count. The 14 admit words begin
at `-$1066`; the next word at `-$104A` is 0 (creature catalog).

Eight `u16be` per entry. A site that **uses** the word is required
to name it. Values looking plausible are not a name.

| Word | Off | What the code does | Name |
|---|---|---|---|
| w0 | +0 | JT 211 CODE 6 @578: `(w0 & $7F) \| $C000` builds the sprite descriptor. Bits 7–15 are 0 on all 71 entries. Same packed format as a wall/object descriptor with the selector empty — an s1 index into resource 128. | s1 index in the low 7 bits |
| w1 | +2 | JT 214 CODE 6 @1534 dispatches use by this class: 2 potions, 3 weapons, 4 crystals, 5 specials, 6–8 worn gear | item class |
| w2 | +4 | CODE 6 @448 reads it. CODE 6 @8206 adds it to player `+$0A` once per item id (a bit at player `+$16A`), on the first pickup or drop of that id; it is never subtracted. The ±1 multiplier (pickup JT 216 @3686, drop JT 215 @3164) applies to the treasure w5 only | points, scored once per id |
| w3 | +6 | CODE 6 @478 reads it. CODE 6 @5634 adds it into a running sum. JT 217 CODE 6 @3870 converts the sum with `_FP68K` and divides by **28**, then JT 272 (CODE 8 @970) fetches STR# 2016 (`$7E0`) and JT 348 (`sprintf`, CODE 15 @4402) formats it as `%3.2f kg` | **weight**. Unit is 1/28 kilogram. Printed kg = Σ w3 / 28 |
| w4 | +8 | CODE 6 @508 returns this word (dead branch: if w1==1, returns w4 + record `+$4`; no catalog row has w1==1). CODE 6 @5690 adds that value over children | **bulk** — item size against a container’s fill. Distinct from w3 weight. **Not** a round count |
| w5 | +$A | CODE 6 @418 reads it. CODE 6 @4354 / @5758 accumulate it (children included when w6>0). @8206 does `MULS.W` by the pickup/drop multiplier and `ADD.L` into player `+$0C` | treasure accumulator credited on pickup/drop. **Not** the kg field. Shown in the live Progress panel (STR# 2013) |
| w6 | +$C | JT 207 CODE 6 @4: boolean `w6 > 0` (is a container / magazine holder). CODE 6 @616: insert allowed only if `w6 >= current_child_fill + @508(candidate)` | limit on the sum of children’s w4, and the is-container predicate. **Not** a round count |
| w7 | +$E | CODE 6 @794: equals the accepted child id, or `$FFFF` (any), or `$FFFB` (−5 → ids 58–60), or `$FFFA` (−6 → ids 53–55) | compatibility |

**Class domain.** Observed w1 values are **0 and 2 through 8**.
There is no class 1 and no class 9. Class 0 is the modal value
(41 of 71) and means **no use behaviour**: bags, ammunition,
treasure, junk, and the broken guns. JT 214 sends class 0 (and
the unused class 1) to the same no-op stub. Distribution:

| w1 | count | use (from JT 214 / names) |
|---:|---:|---|
| 0 | 41 | no use behaviour — bags, ammo, treasure, junk, broken guns |
| 2 | 5 | potions |
| 3 | 6 | weapons |
| 4 | 6 | crystals |
| 5 | 5 | specials: Map, vial, nuclear device, beacon, pipes |
| 6 | 1 | lights: goggles and flashlight, “turned on” |
| 7 | 6 | worn: gas mask, red cloak, both rings |
| 8 | 1 | the Digital Watch alone, “on wrist” |

STR# 2015 is the matching message-ring pair, chosen the same
way as the inventory suffix, so the line and the message cannot
disagree: ready / put away, turned on / turned off, worn /
removed.

Examining an item (JT 99) shows a **modal popup** with the
item’s picture, its name in bold, and the text from STR# 1001.
It is not a message line.

**Weight display (JT 217).** Arg slot `$FFFF` is the total: CODE 6
@4240 walks the inventory tree from player `+$33A` with callback @5634
(add w3). Otherwise it formats one item: w3 of that record, plus
children if JT 207 says w6>0, via walker @5590 starting at record
`+$4`. `_FP68K` opcodes on the stack (`pea` src, `pea` dest, `move.w`
op): `$200E` (16-bit int → extended; 2-byte src / 10-byte dest),
`$1010` (extended → double), `$100E` (double → extended), `$0006`
(`FODIV`, dest /= src). The divisor is `MOVEQ #$1C`. STR# 2016 [0]
`Total Weight: %3.2f kg.` / [1] `Weight: %3.2f kg.` @5634 does **not**
multiply by record `+$4`. Item id 9 is the Red Velvet Bag (STR#
2000[9]); its catalog **w3 is 2**, not 0. Callback @5634 adds nothing
for a record with id 9 and stops the walk descending into it (CODE 6
@5644–@5654). So the total leaves out the bag and everything in it.
With a row selected, JT 217 starts the sum from that record's own w3
(CODE 6 @4058, no id test) and the callback sees only the contents. A
selected Red Velvet Bag shows (2 + its contents' w3) / 28. A selected
container holding the bag leaves the bag and its contents out. Weight
has no other effect. Do not “fix” the export.

**Container fill (CODE 6 @616).** Current fill is CODE 6 @4284: sum of
@508 over children. A candidate is admitted if @794(container, id)
is true and `catalog[container].w6 >= fill + @508(candidate)`
(`CMP.L` / `BLT` fails). Cedar Box (id 8) is special: if `+$4 ==
$FFFF` the candidate id must appear in the **14-word** table at A5
`-$1066` (immediately after the catalog). The loop is
`moveq #$e,d2` / `cmp.w d7,d2` / `bgt` — indices 0..13 only:

`2, 45, 46, 51, 52, 53, 54, 55, 56, 57, 58, 59, 60, 61`
(Flashlight, Survival Knife, Walther P4 Pistol, every magazine
and 40mm cartridge, Silver Medal).

The next word at `-$104A` is **0**. That is the first word of the
**creature catalog**: 17 entries × `$5C` (92), indexed by creature
type (STR# 2001), read by JT 240 (CODE 7 @4). It is not a 15th
admit entry and not a Map-id pick-list. Field assignments are
under **Creature AI**. If the box already has a child
(`+$4 != $FFFF`) the extra gate returns false and the insert
fails. Catalog w1 for the box is **0**. JT 214’s switch (CODE 6
@1624–1638) sends class 0 and class 1 to the same stub:
`moveq #3, d6` then `bra` to the epilogue at @2998. **Use does
not clone.** Pickup of world items is JT 216 / JT 229, not JT 227.

Weapon / broken-weapon rows with w6 > 0 have w6 equal to the
admitted magazine’s (or cartridge’s) w4, so the ratio is 1: one
magazine or one 40mm round at a time. That is ids 46–50 and the
four broken guns (25–28). Survival Knife (id 45, class 3) has
w6 = 0 and is not a magazine holder. (A prompt that said “all
six weapons” counted the knife; the JSON does not give it a
ratio.) That 1:1 is the same *kind* of quantity as the bag
limits (Cedar 100, Lead 190, Canvas 400, Velvet 12000). It is
not a round count: a Walther magazine holds 8 (observed;
catalog w4 = 10), and the M-79 is single-shot with w6 = 5.
Canvas / Velvet have w4 = `$FFFF`, so @508 returns 65535 and
they do not fit inside any other container.

The four broken guns (ids 25 Broken M-16, 26 Melted AK-47, 27
Rusted MP-41, 28 Rusted Walther P4) carry live w6 and w7 matching
their working counterparts, but **class 0**. They accept
magazines and never dispatch as weapons.

Ids 53, 54 and 55 (AK-47, AK-47 HE, AK-47 SABOT Magazine) have
**byte-identical** catalog records:
`003200000000000F0021000000000000`. They differ only in name,
examine text, and per-instance round counts.

Three ids have blank names in STR# 2000 and are not the same
case:

- id 7 and id 44: all-zero catalog words, surviving examine
  text in STR# 1001 (a LAW blurb and a gold mask). Cut content.
- id 67: w0 = 7 (a real sprite index), everything else zero,
  blank entries in both STR# 2000 and 1001. It sits between the
  Orange and Violet crystals but has class 0, so it would not
  dispatch as a crystal.

Bags do **not** have `w6 / admitted.w4` always integer (Map w4=18
into Canvas 400 is not whole). Equality of a weapon’s w6 with
its magazine’s w4 shows they hold the same kind of quantity and
nothing more.

**Catalog dump** (id, w0..w7 decimal). Source:
`out/item_catalog.json`.

```
 id   w0   w1   w2    w3     w4    w5     w6     w7
  0    2    5    0     4     18     0      0      0
  1    4    8    0     2      4     0      0      0
  2    5    6    0    10     70     0      0      0
  3    6    7    1    25    450     0      0      0
  4   24    7    0    15    300     0      0      0
  5    0    0    0     0      0     0      0      0
  6    9    0    0     2  65535     0    400  65535
  7    0    0    0     0      0     0      0      0
  8   11    0    2     0    100     0    100  65535
  9   12    0    1     2  65535     0  12000  65535
 10   13    0    2    70    190     0    190  65535
 11    0    0    0     0      0     0      0      0
 12   15    5    0     3     12     0      0      0
 13    0    0    0     0      0     0      0      0
 14   23    7    1     2     60     0      0      0
 15    0    0    0     0      0     0      0      0
 16   25    5    1   220     90     0      0      0
 17   26    5    1    10     60     0      0      0
 18   17    2    0     1     10     0      0      0
 19   16    2    0     1     10     0      0      0
 20   18    2    0     2     10     0      0      0
 21   19    2    0     1     10     0      0      0
 22   21    0    0     4      0     0      0      0
 23    3    0    0     0      0     0      0      0
 24   22    2    2     2      0     0      0      0
 25   42    0    0   115      0     0     33     56
 26   46    0    0   120      0     0     33  65530
 27   43    0    0    97      0     0     36     52
 28   45    0    0    46      0     0     10     51
 29   28    7    0     5      2   380      0      0
 30   27    7    1     5      2   310      0      0
 31   40    7    1    20     20  1201      0      0
 32   39    0    5    20     40   540      0      0
 33   30    5    3    78    488   560      0      0
 34   32    0    1    18     12    92      0      0
 35   33    0    1    69    260   150      0      0
 36   31    0    1    25     12    11      0      0
 37   34    0    1   365    100   380      0      0
 38   36    0    1     2      4   150      0      0
 39    0    0    0     0      0     0      0      0
 40   37    0    1     3      4   119      0      0
 41   38    0    1     4     32   110      0      0
 42    0    0    0     0      0     0      0      0
 43    0    0    0     0      0     0      0      0
 44    0    0    0     0      0     0      0      0
 45    8    3    0    22     40     0      0      0
 46   45    3    1    46     50     0     10     51
 47   44    3    0    41     50     0     10     57
 48   43    3    1   103     70     0     36     52
 49   46    3    1   135     80     0     33  65530
 50   47    3    1   120     80     0      5  65531
 51   48    0    0     7     10     0      0      0
 52   49    0    0    19     36     0      0      0
 53   50    0    0    15     33     0      0      0
 54   50    0    0    15     33     0      0      0
 55   50    0    0    15     33     0      0      0
 56   50    0    0    19     33     0      0      0
 57   48    0    0    12     10     0      0      0
 58   51    0    0     2      5     0      0      0
 59   51    0    0     2      5     0      0      0
 60   51    0    0     4      5     0      0      0
 61   52    0    0    10     70     1      0      0
 62    3    0    0     0      0     0      0      0
 63    3    0    0     0      0     0      0      0
 64   53    4    2     0      0     0      0      0
 65   54    4    2     0      0     0      0      0
 66   55    4    2     0      0     0      0      0
 67    7    0    0     0      0     0      0      0
 68   56    4    2     0      0     0      0      0
 69   58    4    2     0      0     0      0      0
 70   57    4    2     0      0     0      0      0
```

**Round count is not a catalog field.** A fresh Walther magazine’s
8 lives in the instance record’s +$4. `dpin` 128 t2 has 180 rows
with id 51 across the 25 levels: qty `{1,3,4,5,6,7,8}`, 155 of
them 8, **maximum 8**. Pickup (JT 216) copies the t2 record.

**STR# 2013 is the live Progress panel, not an end-of-game recap.**
CODE 3 @8762 draws it into the GrafPort at A5 `-$1596` — the
**Player** window, not the inventory. Layout and per-field
rects: **Interface windows**. JT 109
(CODE 3 @7708) and JT 110 (@7892) call @8762 per row. JT 105
(@6988) and JT 108 (@7530) refresh that port; the rest handler
(JT 231) calls both before opening the rest dialog. The six
strings are:

- [0] `Health` [1] `Power` [2] `Progress` [3] `Weapon Proficiencies`
- [4] `You are %d.%dm above ground.  You have scored %d of %d points and recovered $%d.%d%s in treasure.`
- [5] the same sentence with `below ground`

Player `+$0A` (points) and `+$0C` (treasure) are formatted into
that sentence while the panel is up. Catalog w2 is the per-item
point value: a Gold Ingot (id 37, w2=1) reads as 1 point on the
panel. The denominator **41** is a hardcoded `moveq #$29` at
CODE 3 @8944. It is **not** computed from the catalog. Σ w2 over
all 71 rows is **44**.

The on-screen **REST** control is not a DITL/CNTL item of this
panel. There is no CNTL resource. STR# 2010 is `[0] REST
[1] SEARCH [2] MAP` (`00 03 04 52 45 53 54 06 53 45 41 52 43
48 03 4D 41 50`). CODE 3 @9618 (Messages `_NewCWindow`, **not**
a jump-table entry) loads them at @9946:
`48 78 07 DA` (`pea.l $7da.w` = 2010), `70 03` (count 3),
`48 6D E9 86` (dest `-$167A`), `jsr` @17836, which does
`2F 3C 53 54 52 23` (`'STR#'`) / `3F 06` / `A9 A0`
(`_GetResource`). JT 141 is a different routine (CODE 3
@22422) that pushes 2010 as a **DLOG** id. CODE 3 @10176
calls `_FindControl` (CODE 3 @18778) and dispatches part **1**
→ JT 231, part 2 → JT 232 (Search), part 3 → JT 88 (Check
Map). The Actions menu (MENU 131, id `$83`) item **3** “Rest”
(Command-R) is the same JT 231, from the MenuSelect dispatcher
at CODE 2 @1622 / jump table @2094. DITL 2013 is ALRT 2007’s
first-search tutorial (OK + four static texts), not these
labels.

DITL 2000 (DLOG `$7D0`) is the in-progress rest dialog: userItem
1, **Stop** button item 2, static text “You are resting…”. JT 84
loops `_ModalDialog` until item 2.

JT 227 (CODE 6 @5098) writes a newly created record’s id from
player `+$146` and its word 2 from `+$148`. That is the Cedar
Box clone, not pickup. Fire (CODE 7 @16404) subtracts the JT 8 tick delta from player
`+$19A` (410) (the RoF timer) and, when that timer is `<= 0` and
the fire latch is set, decrements the magazine **child’s word 2**
(`+$4` of that record) at @16730, reached as `+$198` → weapon →
word 2 child slot. JT 257 (CODE 7 @17270) sets `+$19A` to **1**
on ready — it does not copy the magazine’s word 2. After a shot,
`+$19A` is reloaded from the `-$810` table’s `+$12`. No catalog
word for id 51 is 8.

**Cedar Box — OBSERVED IN GAME.** Item id 8 clones ammunition.
Test sequence on a constructed save (editor wrote the tree; the
running insert path was not used):

1. Box containing one Walther P4 Magazine: nothing immediately.
2. Magazine removed from the box.
3. Player rested. A Map (id 0) appeared in the box.
4. Map removed, magazine put back. From then on the box cloned
   the magazine — a second magazine, original still inside.

The box remembers the last item placed in it. That memory
survives removal. The clone did not appear on insert or on Use.
It appeared on rest. The code also clones after a minute of play
without resting (below); the user recalls the box working that way
(2026-12-01).

Mechanism, from the 68020 stream:

- JT 212 (CODE 6 @898) is the inventory move/insert. After the
  @616 gate it calls CODE 6 @7314. If the destination slot’s id
  is 8 it writes `player+$146 = item.id`, `player+$148 =
  item.word2`, `player+$144 = $0E10` (3600). Moving any item
  **out** of the box arms +$144 to 3600 if it is 0, but does
  **not** change +$146 / +$148. No code writes the box record’s
  word 0 or word 1 on a non-empty box. The remember slot is not in
  the box record.
- The timer is armed (`$0E10`) at four sites: CODE 6 @7314 (move
  into or out of the box, above); JT 228 (CODE 6 @5366) after an
  inventory compaction, if the box is empty and `+$146 != 0`; and
  CODE 7 @18852, when autoload takes a magazine whose parent is the
  box. JT 227 never arms it.
- JT 231 (CODE 6 @7620) is Rest; the whole of it is under **Rest**.
  It refuses on player `+$139` (byte; STR# 1002[11]), `+$2D8`
  (STR# 1002[1]), `+$142` (STR# 1002[12]), `+$13E` (STR# 1002[3]).
  If HP == max HP it asks STR# 1002[2] via JT 91. Then `clr.w
  +$194`, JT 108, JT 105, JT 84.
- JT 84 (CODE 2 @10846) opens DLOG 2000 and passes filter
  CODE 2 @15980 to `_ModalDialog` (`lea $3e6c(pc)` at @10970).
  The static call graph of JT 231 does **not** include this
  filter; it is not a `jsr`.
- Every 60 ticks the filter calls JT 249 (CODE 7 @9428). That
  advances player `+$12E` by `$6270` and calls CODE 7
  @12696 with flag 1 and time `$6270` or `$3138`; the heal is in
  @12696 (see **The timed-effects pulse**).
- @12696 is the timed-effects pulse (poison / crystal charge /
  HP / Cedar Box). Its last block runs only if `+$144 != 0`
  (@13096 `beq` skips it otherwise): `+$144 -= elapsed`; if the
  result is `<= 0` (@13110 `ble`), or the flag is 1 (rest), it
  does `clr.w +$144` and calls JT 227. JT 248 (CODE 7 @9242,
  main-loop tick via CODE 2 @4) calls the pulse with flag 0 and
  the JT 8 delta; JT 249 calls it with flag 1. So an armed box
  clones **after 3600 ticks (one minute) of play, or at once on
  the next rest**, once per arming. Checked by running the code:
  `tools/check_claims.py cedar_timer` (eight cases, PASS),
  including “rest with remembered id 0 creates a Map”.
- JT 227 (CODE 6 @5098) calls JT 224 (@4800) with args `(8, 0)`: walk
  the inventory for item id 8. JT 224’s second argument is inverted
  from an earlier reading: **1 = do not descend**. Two callers pass 1
  (CODE 2 @18434 flashlight/dark, CODE 7 @17936 JT 259). Arg 0 here
  does descend. On hit it takes the first record of the 256 with id
  `$FFFF` (none free: it returns and makes nothing; the timer is
  already 0, so that clone is lost) and writes `id = +$146`,
  `state = 0`, `word2 = +$148`, `sibling = $FFFF`. If the box is empty
  it sets the box’s first-child to the new slot; otherwise it writes
  the new slot as the **first child’s sibling**, overwriting any
  previous sibling pointer. There is no fill check and no `+$144 == 0`
  test inside JT 227.

The constructed `out/item-tests/cedar-box` save has
`+$144 = +$146 = +$148 = 0`, so nothing happened at first.
Removing the magazine armed `+$144` (move out of the box) without
touching `+$146`, and the rest then cloned id 0 (Map). Putting
the magazine back set `+$146 = 51`. That is **not** a missing-Map
fallback. JT 88
(Check Map) is the only rest-adjacent id-0 test: JT 224
`(0, 0)`, and on `$FFFF` it shows STR# 1002[7] (“You don’t
seem to be able to find your map…”) and does **not** create
one. No rest-time path creates a Map because the player lacks
one. The Map in the observation is the clone of a zeroed
remember slot.

**Weapon proficiencies.** STR# 2006 has 8 strings (index 7
empty): Melee Combat, Colt .45 Pistol, Walther P4 Pistol,
MP-41 Submachine Gun, M-16 Rifle, AK-47 Assault Rifle, M-79
Grenade Launcher, `""`. STR# 2007 has 3 ranks: Beginner,
Novice, Expert. CODE 3 @8762 rows 6 and up call @9462 (k = row − 6), which
walks player `+$66` with stride 6, skips a slot whose rank
word is 0, and returns the STR# 2006 index plus the rank.
The rank string is STR# 2007[`rank - 1`].

Each `+$66` record is: `u16be` rank, `u32be` XP. JT 235
(CODE 6 @8402), called from fire CODE 7 @16980 on a hit, adds the
hit’s damage into that long and promotes the rank against two
thresholds at A5 `-$A2C` + 8×(STR# 2006 index). That table has
**seven** real entries (indices 0–6). Index 7 reads `$000B0000`
/ `$000B0007` against the empty STR# 2006[7] and is **not**
part of the table:

| index | name | t1 (→ Novice) | t2 (→ Expert) |
|---|---|---|---|
| 0 | Melee Combat | 0 | 0 |
| 1 | Colt .45 | 0 | 0 |
| 2 | Walther P4 | 4000 | 10000 |
| 3 | MP-41 | 8000 | 30000 |
| 4 | M-16 | 12000 | 30000 |
| 5 | AK-47 | 6000 | 30000 |
| 6 | M-79 | 0 | 0 |

**Promotion (JT 235, CODE 6 @8402).**
- XP `+=` the hit’s damage, sign-extended, so a long shot’s negative
  damage lowers it.
- The new rank is 1 (Beginner) if XP < t1, 2 (Novice) if XP < t2, and
  3 (Expert) otherwise. The compares are signed longs, so reaching a
  threshold exactly promotes.
- The rank word is written only when the new rank is higher, so rank
  never falls.
- A write redraws the proficiency rows (JT 109). A write of 2 or 3
  also plays sound 10180 and posts STR# 2005[5] “You have become
  more experienced with your weapon.”
- A first hit that leaves XP under t1 therefore writes rank 1
  silently, and the hidden row appears as Beginner.

`t1 = t2 = 0` means the first JT 235 call with XP ≥ 0 writes
rank 3 (Expert). A new character **starts** Expert in Melee
Combat, the Colt .45 and the M-16 — slots 0, 1 and 4 at rank 3
with zero experience. That is initialised data, not a display
rule: rank 0 hides a row. It is the Green Beret’s loadout, and
the three weapons he starts expert in are exactly the ones that
were never finished or never appear.

Fire looks up the ready weapon’s item id in
a 5-record table at A5 `-$810`, stride `$1E`, loop
`moveq #$5,d3` / `bgt` (indices 0..4). Full 15-word layout:
**The weapon table**. Short index map:

| table i | item id | table +2 (STR# 2006 index) |
|---|---|---|
| 0 | 45 Survival Knife | 0 Melee Combat |
| 1 | 46 Walther P4 | 2 |
| 2 | 48 MP-41 | 3 |
| 3 | 49 AK-47 | 5 |
| 4 | 50 M-79 | 6 |

Melee Combat is not an item. It is slot 0 of the same table;
the Survival Knife’s word 1 is 0, so knife hits write `+$66`
slot 0. Fire also `addq.l #1` into `+$C2` (shots) and `+$D6`
(hits) keyed by the **5-entry table index**, and adds damage
to `+$BE`. JT 260 formats those for the DITL 2019 Accuracy
panel. Ready (JT 257) does not touch `+$66`.

Colt .45 (id 47) and M-16 are **not** in the 5-entry fire
table (no record has STR# index 1 or 4). The catalog has no
working M-16 rifle — only Broken M-16 (id 25) and M-16
Magazine (id 56). Those two panel rows have `+$66` slots and
thresholds, but nothing writes them in play: JT 235 (CODE 6 @8402),
the only writer of `+$66`, is called only from CODE 7 @16980 with the
readied weapon record’s `+2` (@16972), which is 0, 2, 3, 5 or 6. Slots
1 and 4 keep the new game’s rank 3 with zero experience.

### Vertical geometry

Read from the 68020 stream. A screenshot measurement that put
wall height at 1,080 raw units is **not** the renderer’s figure.
Full projection, view record, FOV arithmetic, wall/door geometry,
shading, floors, and clipping are in **Rendering**.

- The player has **no stored Z**. Live position is two longs
  (`+0x074A`, `+0x074E`). CODE 2 @8546 writes exactly eight
  position bytes (`LSL.L #10` then `ADD.L #$200` (512) at @8762–8788;
  eight-byte copy to player+0x56 at @8830). All geometry derives
  height from the two eye-relative constants below.
- CODE 3 @13656 stores **−614** and @13664 stores **+409** on the
  view record at A5 `-$1542` (5442), stored as longs. Wall height is
  **1023** raw units. 614 + 409 = 1023. The eye sits at 614/1023 ≈
  **60%** of wall height, not half.
- Field of view is **derived from the arithmetic**, not fitted to
  screenshots. `tan(HFOV/2) = 0.8`, `tan(VFOV/2) = 0.6` at both
  authored 4:3 viewports (272 × 204 and 384 × 288). HFOV =
  `2*atan(0.8)` = **77.3196°**. VFOV = `2*atan(0.6)` = **61.9275°**.
  CODE 5 @9856 computes `view+$1C = trunc(5*H/6)`; column height
  divides by that word, so the port height cancels. Horizontal
  `view+$1A = trunc(5*W/8)` from the 5/8 factor at CODE 5 @9806.
  `tan(HFOV/2) = tan(VFOV/2) * 4/3` exactly.
- `height10` at level record `+0x084` is **not** vertical scale.
  The 3D path never reads it. CODE 3 @8762 does `DIVS.W #10`,
  takes the remainder as tenths, and calls `_DrawString` — it is
  the HUD depth readout in metres.

CODE 5 @17190 is the **per-cell draw dispatcher**, not an “object
vertical extents” routine. Billboard extents are @17522–@17650
within it.

---

## Rendering

Implementation-neutral. Every constant below is from the 68020
stream. Hex constants are given with decimal alongside.

### Coordinate system and units

Cell is `$400` (1024) world units square. Grid is 32 × 32, row-major.
Wall height is 1023 raw units. Eye-relative floor −614, ceiling +409
(CODE 3 @13656 / @13664, stored as longs). 614 + 409 = 1023.
There is no stored Z anywhere. All geometry derives height from those
two. Cell centre = `(cell << 10) + $200` (512). Object positions are
10-bit fixed point.

Everything from the original is top-down and every Unity coordinate
is bottom-up: window rectangles, texture rows, shade table rows.
See **Reserved indices**.

### Projection

Rotation: JT 146 (CODE 4 @116). Eye at `view+$40` (64), angle at
`view+$48` (72).

```
dx = P.x - eye.x ; dy = P.y - eye.y
cos = word[A5-$1A8E (6798) + angle*2] ; sin = word[A5-$1A92 (6802) + angle*2]
depth   = (cos*dx >> 10) + (sin*dy >> 10)
lateral = (cos*dy >> 10) - (sin*dx >> 10)
```

Each product is a 32-bit `muls.l` shifted arithmetically (`asr.l`)
before the add or subtract (CODE 4 @168–@250). The result can differ by
1 from shifting the sum.

Facing is a 512-unit circle: 0 = east (+X), 128 = south (+Y),
256 = west, 384 = north. See the `+0x0752` paragraph under Saved
Games for the deciding bytes.

**Trig tables (JT 147, CODE 4 @266).** Built once at start-up into three
heap blocks: cosine words at A5 `-$1A8E`, sine words at `-$1A92`, tangent
longs at `-$1A96`. For i = 0..511:

```
cos[i] = trunc(1024 × cos(2πi/512) + 0.5)      trunc is toward zero
sin[i] = trunc(1024 × sin(2πi/512) + 0.5)
then cos/sin[0] = $400 (1024)/0, [128] = 0/$400, [256] = −$400/0, [384] = 0/−$400
tan[i] = (sin[i] × $400) / cos[i]   32-bit, truncated; $80000000 (−2^31) where cos[i] = 0
```

Because trunc is toward zero, every negative entry is one nearer zero than
its positive mirror: cos[1] = 1024, cos[255] = −1023. Only the cardinals are
exact negatives. sin[i] = cos[(i − 128) mod 512]. The game computes this with
SANE (extended cos/sin of an angle rounded to double, + 0.5, FOTTI), but IEEE
double gives the same 1,024 words: no entry comes within 0.015 of a rounding
boundary.

**Arctangent (JT 148, CODE 4 @1028).** `arctan_512(dx, dy)` searches the
tangent table:

```
if dx = 0: return dy < 0 ? 384 : 128
t = (dy × $400 (1024)) / dx                32-bit, truncated
if t = 0: return dx < 0 ? 256 : 0
k = (dy > 0 ? 1 : 257) + (t < 0 ? 128 : 0)
e0 = t − tan[k − 1]
repeat 127 times:
    e1 = t − tan[k]
    if not (e0 > 0 and e1 > 0) and not (e0 < 0 and e1 < 0):
        return |e1| <= |e0| ? k : k − 1
    e0 = e1; k = k + 1
return k mod 512
```

Past a quarter's last entry it returns the next axis without comparing, and
the quarters starting at 129 and 385 meet the `$80000000` (−2^31) sentinel first, so
they never return 128 or 384: (−1, 2000) gives 129. Results are within about
one unit of true atan2. JT 147 was run once in the emulator (its SANE calls done in
Python); `check_claims.py creature_attack` runs JT 148 on random
vectors.

Screen X (CODE 5 @14178):

```
sx = (lateral * view+$1A (26) + $200 (512)) / depth + view+$20 (32)
```

Screen Y: same shape using `view+$24` (36) (floor scale) and
`view+$28` (40) (ceiling scale), against centre `view+$22` (34).

`$200` (512) is a **pre-divide bias** on the numerator, not a
half-screen term. Half-screen is `view+$20` (32) / `view+$22` (34),
added after the divide.

**ANOMALY, PRESERVE:** X always adds `$200` (512) on the unclipped path
(CODE 5 @14186 and @14240). Y adds it only when the face's **second**
endpoint is left of its first on screen (`d7 < d6`, CODE 5 @14266; `d6`, `d7`
are the x of the first and second point the caller passes). A cardinal wall
runs east or south from its first point (CODE 5 @13832–@13928), so this is an
east–west wall seen from the north or a north–south wall seen from the east;
a chamfer's points are in the order of the chamfer table, and a door face's
run from its moving edge to its fixed edge. With L, R the left
and right ends and b = `$200` on that branch, 0 on the other:

```
top    = view+$22 − (view+$28 + b) / z        bottom = view+$22 − (view+$24 + b) / z
```

(32-bit divides, truncated toward zero; CODE 5 @14278, @14302, @14326,
@14350 with b, @14474 and its three siblings without). b lifts both ends by
`512/z` px: 10.04 px at the near clip 51, 0.50 px at depth `$400` (1024),
0.17 px at 3000. Nothing else differs between the branches: each fills the
span from L and R the same way (`+$18` = `$10000` (65536) − F_L, `+$1C` = F_R −
`+$18`, `+$20` = −z_L, `+$10` = L's shade), so a face's texture always runs
left to right on screen, whichever side it is seen from.

### View record fields

| Off | Contents |
|---|---|
| `+$00` (0) | 10-byte SANE 0.5 |
| `+$08` (8) | screen width |
| `+$0A` (10) | screen height |
| `+$0C` (12) | −614 floor |
| `+$10` (16) | +409 ceiling |
| `+$14` (20) | shade divisor (see Distance shading) |
| `+$16` (22) | IR goggles on (JT 134, from player `+$132`): the dither seed is not reset per span |
| `+$17` (23) | Low Resolution: the 2 × 2 drawers (JT 74 → JT 134) |
| `+$18` (24) | object mask: an object is drawn only if its flags (`+$A`) share a bit with it (CODE 5 @17804). JT 134 sets 2 with the IR goggles on, else 1 (CODE 3 @14986) |
| `+$1A` (26) | `trunc(5W/8)` |
| `+$1C` (28) | `trunc(5H/6)` |
| `+$1E` (30) | `trunc(512 * atan_term / 2pi + 1)` |
| `+$20` (32) | W/2 |
| `+$22` (34) | H/2 |
| `+$24` (36) | `+$1C * +$0C` |
| `+$28` (40) | `+$1C * +$10` |
| `+$2C` (44) | the view triangle’s reach, `round(light × 1024 / cos(atan 0.8))` |
| `+$30` (48) | side-plane slope, `1024 × +$1A / +$20` (1280) |
| `+$34` (52) | `+$14 * $400` (1024) |
| `+$38`–`+$3F` (56–63) | unused: nothing reads or writes them. No A5 access falls in them, and no code handed the record’s address (JT 134, JT 193, JT 198) uses a `$38`–`$3F` displacement |
| `+$40` (64) | eye XY |
| `+$48` (72) | facing |

### Field of view

`_SetRect` is Pascal order. A packed long’s **high** word is the
bottom, not the right. The immediates at CODE 3 @13394 / @13428
are `$00CC0110` (bottom 204 = `$CC`, right 272 = `$110`) and
`$01200180` (bottom 288 = `$120`, right 384 = `$180`): window
content **272×204** and **384×288**. Those are already 4:3. A
previous note that read them as portrait 204×272 / 288×384 had
the long transposed. The view being 384×288 is the only reading
that satisfies the engine’s 4:3 requirement. Measured rectangles:
**Interface windows**.

```
tan(HFOV/2) = (W/2) / trunc(5W/8)
  at 384: 192/240 = 0.8
  at 272: 136/170 = 0.8
tan(VFOV/2) = (H/2) / trunc(5H/6)
  at 288: 144/240 = 0.6
  at 204: 102/170 = 0.6
```

HFOV = `2*atan(0.8)` = **77.3196 degrees**. VFOV = `2*atan(0.6)` =
**61.9275 degrees**. Both exact at both sizes.
`tan(HFOV/2) = tan(VFOV/2) * 4/3` exactly.

These are **derived from the arithmetic**, not fitted to screenshots.

### Wall geometry

Descriptor is one 16-bit word: `tag = w >> 13`,
`selector = ((w >> 7) & $3F (63)) + 64` (`+ 0` for tag 6),
`s1index = w & $7F` (127). Wall slots 0 = north, 1 = west.

Tag 0 is **never drawn**. Emit gate CODE 5 @12202 (`C2 40`) /
@12206 (`67 16`), testing `(w >> 13) & 7 == 0`. Four identical gates
for slots `$6` (6), `$A` (10), `$4` (4), `$8` (8).

Walls have **zero perpendicular extent**: one face, no pair, no gap
(CODE 5 @13440, @13722).

The tag also selects a **horizontal span** along the cell edge.
Vertical extent is the full wall height in every case.

| tag | span along the face |
|---|---|
| 1 | 0 to `$400` (1024) (full) |
| 2 | `$100` (256) to `$400` (1024) |
| 3 | 0 to `$300` (768) |
| 4 | `$100` (256) to `$300` (768) (centred half) |
| 5 | **corner chamfer**, dirs 4–7 only (not a door) |

Tag selects a horizontal span on the cell edge (CODE 5 @13440 /
@13722). Vertical extent is the full wall height in every case.
code 0..3 places the span on one cell edge (CODE 5 @13816): 0 west
(x = 0), 1 south (y = `$400` (1024)), 2 east (x = `$400`), 3 north
(y = 0). West and east faces run south from the tag's start; north
and south faces run east.

Tag 5 is the **corner chamfer**, a 45-degree face with endpoints on
two different cell edges (@13550), cutting the `$100`×`$100`
(256×256) notch tags 2/3/4 leave open:

| dir | slot | endpoints |
|---|---|---|
| 4 | 3 | NW (`$100` (256), 0)– (0, `$100` (256)) |
| 5 | 2 | NE (`$300` (768), 0)– (`$400` (1024), `$100` (256)) |
| 6 | 5 | SW (0, `$300` (768))– (`$100` (256), `$400` (1024)) |
| 7 | 4 | SE (`$300` (768), `$400` (1024))– (`$400` (1024), `$300` (768)) |

Door thickness comes from @16202, not from tag 5.

**UV is not world-pinned.** Both @14006 branches leave `span+$18` (24)
= 0 and `span+$1C` (28) = `$10000` (65536) for cardinals **and**
chamfers, i.e. 0..`$400` (1024) raw: the tile is **stretched** to
whatever face it lands on. Tag spans place geometry only; they are
never stored as U. Doors are the sole exception — @16202 overwrites
`$18` (24) / `$1C` (28) from the leaf position.

Census, slots 0+1, all 25 levels: tag 0 = 18578, tag 1 = 24382,
tag 2 = 2073, tag 3 = 2075, tag 4 = 4092, tags 5–7 = 0. Levels 7–15
have **zero** tag 2/3/4. Levels 0–6 carry 3244 tag 2/3/4 faces. On
L0 every nonzero slot 2–5 word is tag 5, selector 64, resource 192,
s1 4 (128 of them) or s1 9 (12).

CODE 5 @13440 remaps tag 0 to 1 at @13488 for **placement only**,
after the emit gate has already rejected it. That remap does not
cause tag 0 to be drawn.

`$217F` (8575): tag 1, selector 66, s1index 127, on 4101 faces across
levels 7–15. s1index 127 is out of range for a 14-entry shape
directory and is not bounds checked; it resolves 4064 bytes into the
decompressed blob and lands in pixel data. Never on a walkable/void
boundary. Harmless; skip rather than emulate.

### Distance shading

Shading is a **palette index remap**, not a colour blend and not fog.

Texel output: `move.b (a1),d1` / `move.b (a2,d1.w),d1` /
`move.b d1,(a1)` at CODE 5 @8270 and siblings @8082, @8096, @8202,
@8330.

Band selection (shade per end in CODE 5 @14006; band per column in
the span drawer CODE 5 @5708, @6230–@6312):

```
s    = ((15 × d5) / view+$14) << 6       16.16 per end (CODE 5 @14680); 32-bit divide, truncated
band = s >> 16;  frac = s & $FFFF (65535)
```

where `d5 = depth + (|lateral| / 2)` — an **octagonal** metric, not
Euclidean. It over-darkens toward screen edges relative to true
distance.

The band value is **interpolated across the span**: `span+$10` (16) is the
left end's s, `span+$14` (20) the step `(s_R − s_L) / (x_R − x_L)`, 32-bit,
truncated toward zero, over the span's `+0` / `+2` x (after the side-plane
clip, before the screen cut and occlusion; CODE 5 @14772). The drawer adds the
step on every column from `+0`, drawn or not. A face whose two x are equal is
never emitted (CODE 5 @14258), so the divide never sees 0. One wall face can
straddle several bands. This is Gouraud-like, not flat per face.

The clamp is on the row, in the drawer (CODE 5 @6240): band 16 and up read row
15. The dither's second row is `row + $100` (256) only while band + 1 < 16,
else row 15 again (@6278). The fraction is not zeroed, but from band 15 up both
rows are row 15, so row 16 is never read.

`view+$14` (20) from JT 239 (CODE 6 @9046), in precedence order:

| condition | view+$14 | full darkness at |
|---|---|---|
| A5 `-$1BCC` (7116) set | 5 | 5 cells |
| player `+$132` (306) (Infra-Red Goggles) | 7 | 7 cells |
| player `+$135` (309) (Flashlight) | 5 | 5 cells |
| else | 3 | 3 cells |

A5 `-$1BCC` (7116) is **DEAD**: no writer anywhere; always 0. Its
branch (`view+$14` = 5 from this flag) is unreachable.

Shade table generation, CODE 5 @4044 (fill @4090–@4168), reached via
JT 184 @1138 → @2986 → @3448:

```
out[band][i] = i + ((N - 1 - off) * band) / 14     for band 0..14
out[15][i]   = $0F (15)
```

where N is the length of the run that holds i (see **The level palette**)
and `off` is i’s offset within it.
Band 0 is identity; band 14 lands on the run’s dark end; band 15 is
forced to slot `$0F` (15).

The runs are the level palette's (CODE 5 @2986, grouped by CODE 5
@3884; see **The level palette**). **Not** from a clut and **not** from
a fixed ROM ramp.

Rebuilt when JT 184 runs: at startup (CODE 2 @2298), after a level
load (JT 154, CODE 4 @1526), and when the winning sequence loads and
releases its explosion art (CODE 3 @24450 / @24922). **Not** rebuilt
on flashlight toggle.

`$0F` (15) is a runtime ColorSpec slot, black on the L0 wall table.
It is **not** `.256` index 15, which is (21, 35, 21).

The four `$1000` (4096) banks are 256 × 16 remaps (selectors 0–3).
Filled by CODE 5 @4332 with a divide by 15 and a window origin:

| A5 | selector | fill | role |
|---|---|---|---|
| `-$17BA` (6074) | 0 | CODE 5 @4044 identity-lerp | 2D/PICT remap; floor/ceiling pass 1; walls, doors, untinted objects, swarm, weapon |
| `-$17C2` (6082) | 1 | window (`$F` (15), `$10` (16)) = 15 entries from index 16 | objects hit by class 8 |
| `-$17BE` (6078) | 2 | window (`$F` (15), `$1F` (31)) = 15 entries from index 31 | objects hit by class 4 |
| `-$17C6` (6086) | 3 | window (`$F` (15), `$00` (0)) = 15 entries from index 0 | creatures killed by class `$20` |
| `-$17CA` (6090) | 4 | `$100` (256) table via CODE 5 @4544, window (13, `$4C` (76)) | secret exit tint, row 0 only |
| `-$17CE` (6094) | 5 | `$100` (256) table via CODE 5 @4544, window (14, `$2E` (46)) | Sentinel panel tint, row 0 only |

CODE 5 @4332 divides by `N − 1` with no guard for a one-colour run
(CODE 5 @4544 has one). No level’s load set has such a run, so it
never fires. The shortest run JT 184 ever builds is 8 entries (level
9). Banks 1–3 are not cleared (`_NewPtr`, CODE 5 @130–@154) and @4332
writes only entries 0 to d6 − 1, so their entries above keep older
values; no texel reads them, since every loaded shape is remapped
below d6.

Windows are 15 entries, not 16, and origins 0 / 16 / 31 are not
contiguous: index 15 (`$0F`) is deliberately skipped because it is
the reserved black slot. The fifth `$1000` (4096) allocation is
A5 `-$17FA` (6138) (floor/ceiling scanline table). It has no other
role: JT 177 allocates it (CODE 5 @168), JT 179 fills it, and its
only readers are @7698 and @7780 in the blit at CODE 5 @7536.

JT 178 (@484): copies band 9 of `-$17BA` (6074) and forces palette
indices `$6A..$79` (106..121) to `$0F` (15) in a 256-byte local that
JT 175 applies to the offscreen picture in place, to dim the paused
view (CODE 3 @17260, its only caller; see **The view dims while
paused**). The fade CODE 5 @4742 only emits `$6A..$78`
(106..120), fifteen entries. `$79` (121) is never emitted — leftover
unique rgb8 (245, 171, 94). JT 178’s blackout therefore covers one
index the fade never uses. ANOMALY, preserve; do not shrink the
range.

#### The level palette

JT 184 (CODE 5 @1138) builds the palette each time it runs, in this order.

1. **Load set.** After a level loads, JT 154 (CODE 4 @1526) calls JT 180
   (CODE 5 @794) on: each `texture_list` word that is not −1, in slot
   order; for each of the three monster-list types that is not −1, the
   type’s shape word (JT 240, CODE 7 @4: the word at A5 `-$104A` + type ×
   `$5C` (92) + 4); the readied weapon’s word when player `+$198` is not −1
   (JT 255: weapon record `+4`, `$14`–`$18`); last, 0. A word’s low 12
   bits are the cache slot (resource = slot + 128) and its top four bits
   the slot’s variation. JT 153 (CODE 4 @1510) gave the old level’s set the
   release flag first. JT 184 frees released slots that were not marked
   again, loads marked slots that hold no handle, and keeps the rest as
   they are.
2. **Collect** (CODE 5 @2986). For each slot from 0 to 127 that holds a
   handle, take entries 0 to n − 1 of its variation’s colour table (n =
   header `+$16` (22); RGB at `+$1A` (26) + (variation × n + e) × 8).
   Append a colour unless one equal on all three `u16`s is already in the
   list. The count is d6; there is no cap.
3. **Remap** every slot that holds a handle against this list (CODE 5
   @3586; see **Which colour table a shape uses**).
4. **Plant** (CODE 5 @3214). Entries 106–120 become entries 0–14 of
   `clut` 129 + A5 `-$17A6`, by position. d6 does not change. When d6
   is 106 or less, which happens only in the winning sequence (d6 =
   102, see **Fades**), the planted entries lie past d6 and reach no
   table; the window palette's 106–120 are then interface colours.
5. **Tables.** The true palette (A5 `-$17AE`, CODE 5 @3470) is
   entries 0 to d6 − 1. The window palette also holds the 26
   interface colours of A5 `-$6F8` at d6 to d6 + 25, and black above.
   With d6 at most 227 on the shipped levels, they end at entry 252
   at most. Usage (CODE 5 @3262): entry 0 tolerant, 0; entries 1 to
   d6 − 1 pmAnimated + pmExplicit (`$C`, 12); the interface colours
   tolerant, `$400` (1024); black tolerant, 0. Then
   `_ActivatePalette` on the front window. The palette is set
   (`_NSetPalette`) on every game window; dialogs and alerts have
   none. The Palette Manager reserves device indices 1 to d6 − 1 for
   the animated entries, so ordinary colour matching (the desktop,
   frames, menus, `RGBForeColor`) never uses them; it takes the
   nearest of white, black, the interface colours and the device's
   other unreserved entries. What those hold is the Palette Manager's
   and the screen's, not the game's: nothing in the code sets or reads
   them. Nor does it check that d6 + 26 stays within 256 (CODE 5
   @3316–@3376), which d6 ≤ 227 ensures.
6. **Runs** (CODE 5 @3884, from the shade fill after the plant), over
   entries 0 to d6 − 1. A run starts at the first entry not yet in a run
   and takes each next entry that is not greater than the entry before it
   on any channel (unsigned 16-bit, CODE 5 @2862). An entry greater on
   some channel starts the next run. A run can be one entry long.

Resource 128 is slot 0 and loaded at all times but the winning
sequence (see **Fades**), so entries 0–144 are its 145 colours in
table order: 0 white, 1 (238, 238, 238), 15 black, 106–120 a blue ramp
equal to `clut` 128. The plant always replaces that ramp; no other
shape uses those colours. At start-up the list is resource 128 alone
(d6 = 145). On the levels d6 is 175 (level 13) to 227 (level 9).
Ground Floor: resources 128, 130, 132, 133, 153, 154, 155, 156, 192
add 145, 15, 14, 0, 15, 15, 0, 0, 15 colours (d6 = 219); runs start at
0 (16 entries), then every 15 entries up to 106, then 121 (9), 130,
145, 160 (14), 174, 189, 204. The runs below 145 are the same on every
level.

A collection JT 182 loaded is collected too if it is loaded when JT 184
runs: the readied weapon, and the Saved Games art (collection 60) on the
first level loaded from that screen (CODE 2 @6868 loads the level before
@6878 closes the dialog). All their colours are in resource 128’s table,
so they add nothing. `tools/export_256_indices.py` (`collect_unique`,
`plant_clut`, `group_runs`) gives this list, plant and runs on all 25
levels.

#### Shade table generator

`tools/export_256_indices.py` writes one shade LUT per
`(resource, variation)` to `out/256-lut/`: 16 rows (bands) × 256
native indices, each cell the final RGB. Since 3 December 2026 each
LUT is cut from a level's palette (`level_lut_arrays`): the level's
remap of that resource (white becomes entry 1), its shade table and
its planted palette, as the game builds them (see **The level
palette**). Every pair gives the same RGB on every level except
resource 128, whose chrome run (106–120) shows the level's fade
colours; 128 gets one LUT per level (`lut_L<nn>_r128_v0.png`).

The history below is the earlier per-resource generator
(`build_own_lut_arrays`, now removed). It had two bugs, and the
symptoms were misleading.

`plant_clut` overwrote `unique[106..120]` without advancing its
index, erasing resource 128’s fifteen-step blue chrome run.
Those indices resolved to black, which made the wordmark look
like hollow letters. Not advancing the index is the Mac’s own
rule at CODE 5 @3214.

`force_nonzero` remapped any later ColorSpec whose RGB matched
resource 128’s white to 238 238 238. That hit index 3 on
sprites 130, 132, 133 and others, and wall entries on 193 and
194. Invisible by eye.

All 216 tables were re-emitted from each resource’s **own**
ColorSpecs. 210 changed.

Every `(resource, variation)` table is now identical across all
levels. The table was never level-dependent; the merge made it
look that way. Palette variation is carried by the variation
field. The 216 files are about 50 distinct tables.

Those files were still not the original’s shading. The original’s
runs are the level palette’s, where a colour an earlier slot already
supplied sits in that slot’s run (resource 128 is first; black is its
entry 15), and white shows entry 1. Of the 51 pairs other than
resource 128, 47 differed from the original in some band, 14 of them
only on native index 3. That is why the LUTs are now cut from the
level palette.

13 resources have no table and never did: 187 to 191 and 195 to
202. None appear in any level’s load set.

**What the original does with that chrome run (from the code).** The
palette build remaps every cached shape (CODE 5 @3196 → @3586)
**before** it plants the clut (@3206 / @3214), and builds the shade
table after (@3448). So the colours collected at 106–120, resource
128’s fifteen-step chrome run on Ground Floor, keep those indices.
Once the plant lands they show the level’s fade colours: on Ground
Floor the greys 30 down to 2, nearly black. In a dialog the same
entries hold `clut` 128, the matching blue ramp (JT 187), so the
chrome shows blue there. The lookup (@2916) never misses in this
order; its no-match result would be the count − 1. The old Unity
port drew both from the resource’s own table, so it showed the
chrome blue in the world too; the per-level 128 LUTs now show the
fade colours.

`tools/export_256_indices.py`’s per-level diagnostic remapped
against the already-planted list with `clut` 129 for every level. It
now remaps first and plants the level’s clut, as the game does.

### Door geometry

Doors are the **only** geometry with thickness. Leaf is a slab with
two parallel faces at perpendicular `+$100` (256) and `+$300` (768)
— 512 units thick, centred in the 1024 cell — at full wall height.

Emitted as **three** quads by CODE 5 @16202 via @14006: the +256 face
(@16324), the +768 face (@16498), and a leading cap across the moving
edge (@16630), the cap suppressed when position `== $400` (1024).

`door_list` is at level `+$9E` (158), 8 bytes: x, y, direction,
texture. `dir & 1` selects the slide axis (1 = Y). `(dir >> 1) & 1`
selects the anchor:

| anchor | dir | fixed | moving |
|---|---|---|---|
| low | 0, 1 | S0 | S0 + position |
| high | 2, 3 | S0 + `$400` (1024) | fixed − position |

**Ends and texture.** Each face goes to @14006 from the moving edge to
the fixed edge (CODE 5 @16324, @16498) and the cap from the +256 side
to the +768 side. The moving edge is therefore the first point, so a
face takes the `+$200` y bias (see the anomaly under **Screen X**,
above) when its fixed edge is left of its moving edge on screen.

JT 254 gives the texture range S to E in 1/1024: `$400`−pos to `$400`
(1024) when the dir bits differ, 0 to pos when they match. The +256
face uses S to E. The +768 face uses `$400`−E to `$400`−S (CODE 5
@16394–@16438), so on one face the range is 0 to pos and on the other
`$400`−pos to `$400`. A face's texture runs left to right on screen
from either side, so on both sides the moving edge shows an edge column
of the art: **the art slides with the leaf**, and does not stretch. A
clip by the screen edge scales the range like any wall's: @16202 turns
the fractions @14006 left in the span into
`+$18` = (S + ((E − S) × `+$18` >> 16)) << 6 and
`+$1C` = (E − S) × `+$1C` >> 10 (CODE 5 @16328–@16390, @16502–@16564).
`tools/check_claims.py door_faces` runs @16202 on 128 views.

Position 0 skips the draw entirely (CODE 7 @15512 `tst.w` / `beq`).

**Confirmed by screenshot:** door 0 on L0 (21,6) dir 3, viewed facing
east, has the leaf on the high-Y (south, right) side and the gap on
the low-Y (north, left) side, spanning full wall height with a
visible leading cap.

### Floors and ceilings

PID does **not** render floors or ceilings as geometry. In the shipped
game there is no floor texture and no ceiling texture; a textured
version is in the code but switched off (end of this section).

A precomputed u32 scanline table at A5 `-$17FA` (6138) (allocated
`$1000` (4096) in JT 177 @168) is blitted directly as pixel data by
CODE 5 @7536 / @7946, source = `-$17FA + (y << 2)`, one long per screen row,
read once (`move.l (a2)+,d0`, @7978) and stored across the span
(`move.l d0,(a1)+`, @7980).

Filled by JT 179 (CODE 5 @546) for `n` rows, where `n` is the view
height at A5 `-$1538` (5432), doubled in Low Resolution, so the table
always has one long per full-size screen row. The knots are 32-bit
divides that truncate:

| lighting | d4 | d5 |
|---|---|---|
| lit (flashlight or IR) | `2n/5` | `3n/5` |
| unlit | `3n/10` | `7n/10` |

| rows | fill |
|---|---|
| `[0, d4)` | CODE 5 @4742 (`$EF` (239) `* i / (d4-1)`), packed longs of `$6A..$78` (106..120) / `$0F` (15), 4-way dither |
| `[d4, d5)` | `$0F0F0F0F` (black) |
| `[d5, n)` | CODE 5 @4742 with phase `$EF * (n-1-i) / (n-1-d5)`: 239 at row `d5`, 0 at row `n-1` |

CODE 5 @4742 (`4E 56 FF FE` … `4E 75`, file 4742–4891, 150 bytes):
`phase/16` selects the coarse index `d6`; `phase%16` indexes a
16-word table at A5 `-$17F6` (6134); `row%4` picks a 4-bit nibble
(`asr` 0/4/8/12). DATAINIT words at `-$17F6`:

| i | word | hex |
|---|---|---|
| 0 | 0 | `$0000` |
| 1 | 32768 | `$8000` |
| 2 | 32800 | `$8020` |
| 3 | 40992 | `$A020` |
| 4 | 41120 | `$A0A0` |
| 5 | 42144 | `$A4A0` |
| 6 | 42145 | `$A4A1` |
| 7 | 42401 | `$A5A1` |
| 8 | 42405 | `$A5A5` |
| 9 | 58789 | `$E5A5` |
| 10 | 58805 | `$E5B5` |
| 11 | 62901 | `$F5B5` |
| 12 | 62965 | `$F5F5` |
| 13 | 65013 | `$FDF5` |
| 14 | 65015 | `$FDF7` |
| 15 | 65527 | `$FFF7` |

No CODE writer (one read: `lea.l -$17f6(a5)` at CODE 5 @4750). DATAINIT only.

`i` is the row in both fades, and it is also the row @4742 receives,
so the lower fade's `row % 4` is not counted from the far edge.

**The long for row `r` and phase `p`** (CODE 5 @4742): `c = p / 16`,
`w = table[p % 16] >> (4 × (r % 4))`. `lo = $6A + c`. `hi = $6B + c`,
except that `c == 14` gives `hi = $0F` (15), so `$79` (121) is **never
emitted**. Pixel `k` (0–3, left to right) is `hi` when bit `k` of `w`
is set, else `lo` (@4848–@4878). Pixel 0 is the long's most
significant byte.

Phase 0 (outer edge) is solid `$6A`. Phase 239 (band edge) is mostly
`$0F`, because table[15] = `$FFF7`. The ramp is linear in **row →
phase**, then quantized to 15 index pairs. It is not linear in RGB.

Every fill stores whole longs at x positions that are multiples of 4.
CODE 5 @7708 rounds the left end down to a multiple of 4 and the width
up to one. In Low Resolution, @7598 does the same in half-size pixels
and writes each long at double size. So screen pixel `(x, y)` always
shows byte `x % 4` of long `y`, at both resolutions. Test values for
n = 288, lit: `d4` = 115, `d5` = 172, row 1 = `$6A6B6A6A`, row 50 =
`$71707170`, row 172 = `$0F0F0F78`, row 287 = `$6A6A6A6A`.

#### The planted fade colours

Which `clut` fills indices 106–120 depends on the level. After a level
loads, CODE 4 @1526 looks the level up in a table (CODE 4 @6294) and
passes the entry to JT 188 (A5 `-$17A6`). The palette build then loads
`clut` 129 + that entry (CODE 5 @4986):

| levels | clut | tint | brightest → darkest |
|---|---|---|---|
| 0–5 | 129 | grey | (30, 30, 30) → (2, 2, 2) |
| 6 | 130 | red | (60, 30, 30) → (4, 2, 2) |
| 7–9 | 131 | blue | (30, 30, 60) → (2, 2, 4) |
| 10–12 | 133 | yellow | (60, 60, 30) → (4, 4, 2) |
| 13 | 132 | cyan | (30, 60, 60) → (2, 4, 4) |
| 14–15 | 134 | green | (30, 60, 30) → (2, 4, 2) |
| 16–23 | 130 | red | (60, 30, 30) → (4, 2, 2) |
| 24 | 135 | red | (60, 30, 30) → (4, 2, 2) |

130 and 135 hold the same colours. The backdrop ramp above draws with
these entries, so its colour changes with the level. The level table
is checked by `check_claims.py helpers`.

Ground Floor global palette **after** the clut 129 plant at index
106 (`$6A`). 15 planted greys, then leftover unique `$79`:

| idx | rgb8 |
|---|---|
| `$6A` (106) | (30, 30, 30) |
| `$6B` (107) | (28, 28, 28) |
| `$6C` (108) | (26, 26, 26) |
| `$6D` (109) | (24, 24, 24) |
| `$6E` (110) | (22, 22, 22) |
| `$6F` (111) | (20, 20, 20) |
| `$70` (112) | (18, 18, 18) |
| `$71` (113) | (16, 16, 16) |
| `$72` (114) | (14, 14, 14) |
| `$73` (115) | (12, 12, 12) |
| `$74` (116) | (10, 10, 10) |
| `$75` (117) | (8, 8, 8) |
| `$76` (118) | (6, 6, 6) |
| `$77` (119) | (4, 4, 4) |
| `$78` (120) | (2, 2, 2) |
| `$79` (121) | (245, 171, 94) UNIQUE leftover; not used by @4742 |

Bright end of each fade is (30, 30, 30), **not** white. Dark end
dithers (2, 2, 2) against slot `$0F` (15) black. 30/255 = 0.1176.

The dark band across the middle is **wider** without a light, and
narrowing it is the flashlight’s second effect (the first being
`view+$14`). The emitted fade is `$6A..$78` (106..120). JT 178
blackouts `$6A..$79` (106..121), one index past the fade — see
Distance shading.

**Textured floors and ceilings exist, but are switched off.** CODE 5
@19976 maps a 128 × 128 texture onto the floor or ceiling row by row:

- Each row's distance is `view+$1C × height / rows from the horizon`
  (height −614 for the floor, 409 for the ceiling).
- Its world start and step come from the facing's cos and sin, one
  tile per cell (8 world units per texel).
- Each row takes one shade band from its distance, without dither.

JT 197 sets up both calls (tile 0 floor, tile 1 ceiling) but clears
`d7` at @11222 and branches on it at once, so they never run; the flat
fill always does. The textures are resources **195–202**, chosen per
level by JT 170 (CODE 4 @6410):

| levels | resource |
|---|---|
| 0–5 | 195 |
| 6 | 196 |
| 7–12 | 197 |
| 13 | 198 |
| 14, 15 | 202 |
| 16–19 | 199 |
| 20–23 | 201 |
| 24 | 200 |

These resources have no shade table of their own, which fits a
feature left unfinished. `tools/check_claims.py floor_texture` runs
CODE 5 @19976 for floor and ceiling at four views and matches the model in
every pixel.

### View triangle and cell walk

Checked by running the code: `tools/check_claims.py renderer` runs
JT 194, JT 195 and the walk for 200 random eyes, facings and lights
on all 25 levels and compares the cell ranges and every cell and face
handed to the drawers with the model below; then JT 196 on 300 random
span lists. No differences.

**The triangle (JT 194, CODE 5 @10206).** Three points: the eye, and
the eye moved `view+$2C` along `facing ± view+$1E` (JT 145).
`view+$1E` is 55 (half of the 77.3° field of view in 512ths, plus 1).
`view+$2C = round(light × 1024 / cos(atan 0.8))`, computed with SANE
by the view setup (CODE 5 @9282): 3934, 6557 or 9180 for light 3, 5
or 7. The far corners therefore sit at depth `light × 1024`.

**Cell rows (JT 195, CODE 5 @10340).**

1. Sort the three points by y (JT 337 with comparator CODE 5 @15526).

   JT 337 is the C library’s V7 Unix `qsort` (its helpers `qs1`,
   `qsexc` and `qstexc` keep their names): middle element as pivot,
   equal keys gathered beside it, the smaller part handled by
   recursion. It is **not stable**. The renderer calls it three times
   (here, the span sort in JT 197 and the cell walk’s span pointers at
   @13422), so spans with equal keys come out in an order only this
   algorithm reproduces.

   To get the same order, a port sorts the pointer array with this
   routine (qs1, CODE 14 @558; qsexc @946 is `swap`, qstexc @994 is
   `rot`). Elements are span pointers; `cmp` gets two spans and only
   the sign of its 32-bit result counts. Read from the code; not yet
   run against it.

   ```
   sort(e, a, l):                       # e[a] .. e[l-1]
     while l - a > 1:
       lp = hp = a + (l - a) / 2        # integer divide
       i = a;  j = l - 1
     top:
       if i < lp:
         c = cmp(e[i], e[lp])
         if c == 0: lp -= 1; swap(i, lp); goto top
         if c < 0:  i += 1; goto top
     inner:
       if j > hp:
         c = cmp(e[hp], e[j])
         if c == 0: hp += 1; swap(hp, j); goto inner
         if c < 0:  j -= 1; goto inner
         if i == lp: hp += 1; rot(i, hp, j); lp += 1; i = lp; goto inner
         swap(i, j); i += 1; j -= 1; goto top
       if i != lp: lp -= 1; rot(j, lp, i); hp -= 1; j = hp; goto top
       if lp - a >= l - hp: sort(e, hp + 1, l); l = lp
       else:                sort(e, a, lp);     a = hp + 1

   rot(p, q, r): t = e[p]; e[p] = e[r]; e[r] = e[q]; e[q] = t
   ```

   Do `rot` in that order: `q` and `r` can be the same slot.
2. Split them into a left and a right edge chain (CODE 5 @14962). If two
   points share the top or bottom y, each chain is one segment.
   Otherwise the middle point goes on whichever side it lies.
3. For each grid line `r` from `ceil(top y / 1024)` to
   `floor(bottom y / 1024)`, take the chains' x at `y = r × 1024`
   (CODE 5 @14858: 16-bit differences, 32-bit divide), giving cells
   `floor(x_left / 1024)` to `ceil(x_right / 1024)`, clamped to 0–32.
4. Each cell row takes the union of the ranges on its two bounding
   lines. The rows just above the first line and below the last line
   copy their neighbour's range. Then the cell of each of the three
   points is added to its row. That cell can lie off the grid (CODE 5
   @10744–@10784 does not clamp its x), but the walk never gets there: it
   does not go on from a void cell, and every border is void.

**The walk (CODE 5 @12052).** It is a breadth-first search from the
eye's cell. Queue entries are 6 bytes (x, y, barred directions). The
32 × 32 visited bitset is a stack local (`-$2EA(A6)`), not an A5
global. For each cell taken off the queue:

- For each corner word (`+6`, `+$A`, `+4`, `+8`) whose tag
  (bits 13–15) is set, draw that corner face (@13440, codes 4, 6, 5,
  7).
- Void (nibble 0) cells stop there. Otherwise draw the cell's contents
  (@17190) and try N, E, W, S (A5 `-$178E` / `-$1786`), skipping a
  direction whose bit (1, 2, 4, 8 at A5 `-$1796`) is barred. The
  neighbour inherits the barred set plus the reverse of the step, so
  no path doubles back (the automap flood's rule, on four
  directions).
- Queue the neighbour if it lies in the triangle's rows and has not
  been seen. A cell is marked seen when it is queued (the eye's cell
  at the start), not when it is taken off. Void cells are queued too;
  taken off, they draw their corner faces and stop.
- If the neighbour is void and inside the rows, draw the face between
  the two cells (@13440, code from A5 `-$179E`: N 3, E 2, W 0, S 1).
  Then, for the two corners of the void cell beside the step, in the
  order below: if its corner word has a tag (any) and the turn is not
  barred for the void cell (barred = the current cell's set plus the
  reverse of the step), queue the void cell's neighbour in the turn
  direction, with the same rows and seen tests. Its barred set adds
  the reverse of the turn. Nothing reads that cell's sector. This is
  how the walk sees round 45° corners.

  | step | void cell's corner | turn | cell queued |
  |---|---|---|---|
  | N | SW `+$A` | W | x−1, y−1 |
  | N | SE `+8` | E | x+1, y−1 |
  | E | NW `+6` | N | x+1, y−1 |
  | E | SW `+$A` | S | x+1, y+1 |
  | W | NE `+4` | N | x−1, y−1 |
  | W | SE `+8` | S | x−1, y+1 |
  | S | NW `+6` | W | x−1, y+1 |
  | S | NE `+4` | E | x+1, y+1 |

  The table at A5 `-$177E` is four rows (N, E, W, S) of four words:
  two corner bits, then the two turns as direction indices (0 N, 1 E,
  2 W, 3 S): `2, 1, 2, 1`; `8, 2, 0, 3`; `4, 1, 0, 3`; `8, 4, 2, 1`.
  The corner bits are 8 for `+6`, 2 for `+$A`, 4 for `+4`, 1 for `+8`
  (CODE 5 @12744–@12850).

At the end it adds the weapon overlay (@17892, unless player `+$198`
is `$FFFF` (65535)) and the swarm (JT 24), both only while A5
`-$1BCA` is set (always). It then puts the spans' pointers in the
order they were made (CODE 5 @13346) and sorts them with JT 337 and
CODE 5 @15550, `a.+$C − b.+$C`: nearest first, all types together.

### Occlusion (JT 196)

JT 196 (CODE 5 @10836) walks the span pointers in the walk's order
(nearest first). Each span A that is type 0 at that moment trims every
later span B that is not type 3. `lo` / `hi` are record `+4` / `+6`
(signed words; the span covers columns `lo` to `hi` − 1); `far` is 1
when `B.+$C − A.+$C > $400` (1024), else 0. In this order, each step
seeing the last one's result:

1. If `A.lo <= B.lo < A.hi`: `B.lo = A.hi + far`.
2. If `A.lo < B.hi <= A.hi`: `B.hi = A.lo − far`.
3. If `B.lo < A.lo` and `B.hi > A.hi`, B keeps one side: the left
   (`B.hi = A.lo − far`) if `B.hi − A.hi < A.lo − B.lo` and
   `B.lo > 0`, or if `B.hi >` view `+8`; else the right
   (`B.lo = A.hi + far`).
4. If `B.hi − B.lo <= 1`, B becomes type 3 and is not drawn.

A span more than 1024 deeper than the wall stops one column short,
so that column is drawn by neither. A wall already made type 3 trims
nothing. A sprite seen past both edges of a nearer pillar is drawn on
one side only; a GPU depth buffer would show both. Checked by running
the code: `tools/check_claims.py renderer` (300 random span lists).

### Screen overlays (the swarm)

JT 25 (CODE 1 @5574) is called with a kind by the timed swarm hazard
(see **Timed hazards**). It draws one JT 150 number and discards it,
then takes `side = JT 150 & 1`. It plays the kind's bite sound (JT 95,
angle +128 for side 1, −128 for side 0) and calls JT 237 (class 64,
the kind's damage, no sound, cause 22 + kind). Then, if the list at
A5 `-$75A` holds fewer than 6 entries (count `-$6FA`), it appends
one. The bite and the hit happen even when the list is full. The
hazard uses kind 0 on level 9 and kind 1 elsewhere.

| off | entry (16 bytes) |
|---|---|
| `+0` | kind |
| `+2` | side: 1 starts at the left and moves right, 0 the reverse |
| `+4` | x, long, 1/65536 of the view width: 0 for side 1, `$10000` (65536) for side 0 |
| `+8` | y, long: `((a >> 8 or b) & 255) << 8`, from two more JT 150 words, OR-ed |
| `+$C` | frame, starts at 0 |
| `+$E` | frame timer, starts at 0 |

Every bit of the y byte is set 3 times in 4, so the swarm runs low on
the screen more often than high.

Kind records (16 bytes at A5 `-$77A`, DATAINIT): `+0` collection,
`+2` first frame, `+4` frame count, `+6` frame period, `+8` sound,
`+$A` speed, `+$C` damage.

| kind | collection | images | frames | period | sound | crosses in | hit |
|---|---|---|---|---|---|---|---|
| 0 | 34 | resource 162 | 2 | 10 | 10340 | 70 ticks (speed 936) | 4 |
| 1 | 38 | resource 166 | 1 | 20 | 10500 | 60 ticks (speed 1092) | 3 |

JT 23 (CODE 1 @5022) runs on every world tick with the tick delta
`dt`. It moves x by `dt × speed` toward the far side and removes an
entry once x < 0 or x > `$10000` (later entries move down). Otherwise
it adds `dt` to the timer. When the timer is then above the period
(`>`), it goes back to 0, the excess lost, and the frame steps on,
wrapping at the frame count. JT 22 (@5010) empties the list when
another level, or level 24, is loaded (CODE 2 @8632), not on a change
within a level.

After the walk, JT 24 (CODE 1 @5240) turns each entry into a sprite
span in screen space. `W` and `H` are view `+8` and `+$A`.

- The frame is `f` = first frame + frame, plus the frame count for
  side 1, which picks the mirrored records.
- The image is `$C000 | collection << 7 | f`.
- The size comes from JT 185: `w = s1+8 × W >> 10`, `h = s1+$A × H >> 10`
  (kind 0 is 216 × 60 at 384 × 288, kind 1 is 211 × 110).
- Columns: `left = ((W + 2w) × x >> 16) − w`, `right = left + w`. The
  sprite enters and leaves just off the edges.
- Rows: `top = (H × y >> 16) − h/2`, `bottom = top + h`.
- It is type 2, object `$FFFF`, depth 0 (so it is drawn last), with
  shade 0 (band 0, no dither).

### Clipping and traversal

Near clip is 51 world units (CODE 5 @15746 `moveq #$33` (51), compared
against rotated depth; repeated at CODE 5 @15776 and @15978). Objects:
CODE 5 @17454 skips rotated X `<= 51`.

There is no depth test in projection, but the cell walk stops at the
view triangle (see **View triangle and cell walk**), whose far edge is
at depth `light × 1024`: 3, 5 or 7 cells. That is exactly where
shading reaches band 15 on the centre line, so nothing visible is lost.

Per-cell draw dispatch is CODE 5 @17190:

| nibble | dest |
|---|---|
| 2 | @16202 (door) |
| 3 | @16912 (secret exit, see **Tint spans**) |
| any | @16648 (Sentinel panel) while player `+$190` is not 0 and the cell is player `+$18A`; after the nibble's drawer, before the objects |
| 5 | @17146 (secret door: one face on edge `type_addl` via @13440, see **Doors**) |
| then | object chain from `sector+$C` (12) through world `+$3D8` (984) |

**Tint spans.** Two cell drawers add a face that is not art.

- Secret exit (CODE 5 @16912). The cell's `level_change_list` entry
  (level `+$116`, 8 bytes) of type 2 adds a face from (X + `$200`
  (512), Y + `$40` (64)) to (X + `$200`, Y + `$3C0` (960)), X and Y
  the cell's corner; type 3 adds (X + `$40`, Y + `$200`) to (X +
  `$3C0`, Y + `$200`). Other types add nothing. Span `+2` = 4.
- Sentinel panel (CODE 5 @16648). Side (player `+$18E`) 0: (X +
  `$100`, Y) to (X + `$100`, Y + `$400`); 2: the same at X + `$300`;
  1: (X, Y + `$300`) to (X + `$400`, Y + `$300`); 3: the same at Y +
  `$100`. Span `+2` = 5.

Both are full wall height (`view+$24` / `+$28`), go through @14006,
and then become type 2 with descriptor 0 and `+6` = `$FFFF`. They draw
as screen tints (see **Sprites and translucency**): no texels are
read, so they look the same on every level's art. `-$17CA` maps each
colour run onto the 13 entries from index 76 (`$4C`), `-$17CE` onto
the 14 from 46 (`$2E`) (CODE 5 @4274–@4314, filled by @4544). Faces
are two-sided (@14006 takes either end as the left), so endpoint order
changes nothing.

Billboard vertical extents are @17522–@17650 **within** @17190, using
CODE 5 @1454 (s1 unpack of `object+$8`) and `view+$1A` / `+$1C` /
`+$20` / `+$22`. Earlier docs labelled @17190 as “object vertical
extents”; that is the second half of the routine only.

`.256` index 0 is padding and is discarded; index 2 is the
artwork’s transparent colour. See **Reserved indices**.

### Billboards

For each object in a cell's chain, CODE 5 @17190 rotates its position
with JT 146 into `depth` and `lat`, and skips it when `depth <= 51`
(CODE 5 @17454). Before that test a sleeping creature (flags `$8000`) goes to JT 242 (CODE 5 @17446; see **Wake by drawing**). CODE 5 @1454 reads the s1 record the object's
descriptor (`+8`) names: width `+8`, height `+$A`, lift `+$C`, all
signed words, and returns 1 when s1 `+2` has bit `$2000` (8192). Then
(CODE 5 @17512–@17732; `/` is a signed 32-bit divide that truncates
toward zero; there is no `$200` (512) bias):

```
hw     = width >> 1
left   = view+$20 + (lat − hw) × view+$1A / depth       span +0, +4
right  = view+$20 + (lat + hw) × view+$1A / depth       span +2, +6
base   = view+$0C (−614) + lift
top    = view+$22 − view+$1C × (base + height) / depth  span +8
bottom = view+$22 − view+$1C × base / depth             span +$A
shade  = (15 × (depth + (|lat| >> 1)) / view+$14) << 6  span +$10
```

`+$18` = 0 and `+$1C` = `$10000` (65536). In a sprite span `+8` is the
top row and `+$A` the row after the last one drawn; `+$C`, `+$E`,
`+$14` and `+$20`–`+$28` are not written. The entry is type 1 when
@1454 returned 1, else type 2 (see **The s1 `$2000` bit** below).
Entry `+2` is the object's flags bits 4–7, the remap bank selector
(see **Sprites and translucency**); `+4` is the descriptor, or `$FFFF`
when the flags share no bit with `view+$18`, and JT 197 then skips
the span (CODE 5 @11592); `+6` is the object index; `+$C` is `depth`,
the object's own depth, used as the sort depth. The object's flags
get `$2000` (CODE 5 @17856).

The shade is taken once, at the object's centre, and covers the whole
sprite. Billboards scale `view+$0C` + lift by `view+$1C` themselves
and never read `view+$24` / `+$28`, so the view shake's eye-height
jitter (JT 133 writes only those two) moves walls but not sprites.

Nothing here clips; the sprite drawer clips rows and columns to the
view. Yaw-only (the billboard does not pitch to face
the camera). Sprites are not uniformly floor-anchored: the lift
word is per-shape. The lift is **not** used for the weapon
overlay.

**The s1 `$2000` bit.** When s1 `+2` has `$2000` (8192), CODE 5
@1454 returns 1 and the billboard's span is type 1 instead of 2
(CODE 5 @17760). It is still an upright billboard, drawn by the same
code. JT 197 sorts by type first (CODE 5 @15578), so type 1 spans are
drawn after the walls and before every type 2 span, far to near among
themselves; JT 198 neither aims at nor stops at them (CODE 5 @11956).
So these sprites never cover a creature or item standing on them, and
shots pass over them. Ten records have the bit: 128 s1 0 (save rune)
and 23, 129 s1 21, 154 s1 2, 155 s1 3, 157 s1 10 and 11, 163 s1 0 and
1, 166 s1 3. Their lift is negative, half the height or more, so the
image straddles floor level and its lower part is drawn over the
floor fill.

### Weapon overlay

Drawn by CODE 5 @17892. Descriptor `0xC000 | (w2 << 7) | frame`
(tag 6; resource `128 + w2`): Walther 148, MP-41 149, AK-47 150,
M-79 151, knife 152.

**Colours.** Readying a weapon (JT 257, CODE 7 @17270) frees the old
overlay (JT 183) and loads the new one with JT 182(w2, 0) (CODE 5 @878),
a fresh copy (CODE 5 @4892). JT 182 copies the true palette’s d6
colours, puts `clut` 128 entries 0–14 at 106–120 (the colours the
collection put there), and runs the load remap (see **Which colour table
a shape uses**) with variation 0 and flag 0. The match is exact on all
three `u16`s and the first equal entry wins; there is no nearest colour.
White becomes entry 1 and the see-through index entry 0. With no match
the search would return d6 − 1; it never misses, because every colour of
148–152 is in resource 128’s table, so each overlay colour gets resource
128’s index for it (below 145) on every level. A weapon readied when a
level loads is also in its load set (JT 255) and the build remaps it the
same way. Dialog art (collections 60–63) uses flag 1, so its white stays
entry 0.

Frame layout, resources 148 to 152:

| rid | weapon | idle | firing | reload | mirrored s1 |
|---|---|---|---|---|---|
| 148 | Walther | 0 / 1 | 2 | 4 / 5 | 1, 3, 5 |
| 149 | MP-41 | 0 / 1 | 2, 3, 4 | 8 / 9 | 1, 5, 6, 7, 9 |
| 150 | AK-47 | 0 / 1 | 2, 3, 4 | 8 / 9 | 1, 5, 6, 7, 9 |
| 151 | M-79 | 0 / 1 | 2 | 4 / 5 | 1, 3, 5 |
| 152 | knife | 0 / 1 | 2, 3 | 0 / 1 | 1, 4, 5 |

The MP-41 and AK do not play three frames. Their w7 ends the
animation after one period, so w13 = 3 is a pool of three
variants and one is picked at random per shot. The knife,
Walther and M-79 play their columns in order.

The knife’s s1 3 is a second unique pose, not a mirror. Its
mirrors are 1, 4, 5. The knife has no reload art: w11 is 0, so
reloading shows the idle frame.

Mirroring is the typed LEFT command, player `+$51` (81), written
by the key dispatch at CODE 3 @14412 and @14424. The s1 flags
word carries `$4000` (16384) meaning the blit walks backwards,
and a mirrored s1 shares its raster with its original.

CODE 5 @12052 adds the overlay at the end of the walk only when
player `+$198` (408) is not `$FFFF` (65535) (CODE 5 @13320); with no
readied weapon nothing is drawn. CODE 5 @17892 takes the descriptor
from JT 256 and sizes it from the view's own width W and height H
(`view+8` / `+$A`: 384 × 288, or 272 × 204 in the small view) with
CODE 5 @1306:

```
w      = s1 width  × W >> 10      (signed, floor)
h      = s1 height × H >> 10
left   = (W − w) >> 1             span +0, +4
right  = left + w                 span +2, +6
top    = H − h                    span +8
bottom = H                        span +$A
```

The span is type 2 with `+2` = 0, object `$FFFF`, depth 0 and shade 0,
and goes through the sprite drawer (CODE 5 @5038) like a billboard.
Depth 0 puts it first in the walk's near-first order, so JT 196 never
trims it, and last among type 2 spans in JT 197, so it is drawn over
every sprite. Shade 0 is band 0 with no fraction: no shading, no
dither. Mirroring is the s1 `$4000` bit; no weapon s1 has `$8000`, so
none is translucent.

The tile’s lift is **not** used here. That field is for placing
billboards in the world.

### Frame pipeline

CODE 3 @14920 renders a frame through JT 194–197 (CODE 5):

1. **JT 194 (@10206)** builds the view triangle and **JT 195
   (@10340)** turns it into per-row cell ranges, then runs the cell
   walk (@12052), which builds a list of spans (A5 `-$175A`, 60
   bytes each, count `-$1756`) and sorts their pointers (A5 `-$175E`)
   by mean depth, near first. See **View triangle and cell walk**.
   The pool holds 100 spans and the pointer array 100 pointers (JT 192).
   Nothing checks the count: each emitter fills slot `-$1756` and adds
   one, so a 101st span writes past the pool, and the pointer fill
   (@13346) writes past the array. Real views get there. On level 6
   (Ascension) as first entered, with the Infra-Red Goggles on, the
   view from (13248, 6848) facing 256 makes 105 spans (78 walls, 21
   objects drawn, 6 hidden objects, which still take a slot), at
   either view size. The player can stand there, and the goggles
   (which start on levels 11 and 15) can be carried back up to level 6.
   The same view makes 63 with the flashlight and 32 with no light. A
   readied weapon adds 1 span and the swarm up to 6 (see **Screen
   overlays (the swarm)**). No
   other level passes 100 as first entered: the next busiest are level
   5 (96) and level 22 (95). Moving creatures change these counts
   little. The world tick (JT 248) was run for 10 seconds of play at
   each busiest view, with the creatures the view wakes walking in.
   The most any view gained was 3: level 6 peaks at 108, and no other
   level passes 97. The test was repeated at each level's three most
   crowded spots, facing the busiest of 16 directions, with the player
   turning to face the awake creatures as in a fight. The most there
   is 82 (level 14), and a fight added at most 8. At most 12 creatures
   are awake at once (the active slots), and most of their objects are
   in the static count already, so a fight mostly moves spans around.
   Not counted: dropped items, the player's shots and what kills leave
   behind. The original has no defined behaviour past 100; a port
   must size its list to fit. `check_claims.py span_pool` reruns each
   level's busiest view.
   @17190 dispatches each cell’s contents;
   @13440 and the door / chamfer routines call **@14006**, which
   rotates both endpoints into view space (JT 146), clips them
   (@15682, CODE 5 @16030), projects them and fills one span.
2. **JT 196 (@10836)** trims spans hidden behind nearer walls (see
   **Occlusion**).
3. **JT 197 (@11164)** sorts the spans (JT 337 `qsort`, comparator
   @15578): by type first (0, 1, 2, 3); walls by `+$14` (record `+4`,
   the left column after JT 196); types 1 and 2 by `+$C`, far first.
   Equal keys return 0. It skips spans whose descriptor is `$FFFF`
   (CODE 5 @11592) and stops at the first type 3, setting the span count
   to its index (CODE 5 @11810). The descriptor is tested first, so a
   type 3 span with `$FFFF` does not stop it and stays in the count;
   that is harmless, since JT 198 looks only at types 0 and 2. Spans it
   skipped are still there for JT 198 (see **Depth** under **Damage**).
   It then fills
   the floor and ceiling where no wall covers them (@7536 for gaps,
   CODE 5 @7282 above and below each wall; the floor/ceiling are flat shaded
   rows, see **Floors and ceilings**) and draws every span with one
   of three column or sprite drawers.

**What the backdrop covers.** All of it is painted before the first
span is drawn: the horizon row (view `+$22`) across the whole width
(CODE 5 @11164–@11218); full-height columns between the type 0 spans,
and left and right of them (CODE 5 @11428–@11472, @11518–@11558); and over each type
0 span's columns, rows 0 to max(`+8`, `+$A`) − 1 and from min(`+$C`,
`+$E`) down (CODE 5 @7302–@7362, @7404–@7480). Left edges are rounded down, and
widths up, to 4 pixels. A wall's own rows always lie between its two
ends', so every pixel that no wall covers is painted, and none is
painted over a wall. Filling the whole view and then drawing the walls
gives the same frame (`tools/check_claims.py backdrop`).

**Clipping (CODE 5 @15682).** An end (z, l) is clipped if `z < 51` (`$33`) or
`|l| > (z × $400 (1024)) / view+$30` (32-bit, truncated; `view+$30` = 1024 ×
`view+$1A` / `view+$20` = 1280 at both view sizes). The face is dropped if both
ends are clipped and both laterals are < 0, or both > 0; or if both ends have
`z < 51`. Each clipped end P is then moved onto the side plane on its own side
(right if `l > 0`, else left) along the line from the other end Q, using Q's
original position even if Q is clipped too (CODE 5 @16030):

```
h  = l_P > 0 ? view+$20 : −view+$20
t  = ((z_Q × h − l_Q × view+$1A) × $400 (1024)) / ((l_P − l_Q) × view+$1A − (z_P − z_Q) × h)
z' = z_Q + ((z_P − z_Q) × t) / $400      l' = l_Q + ((l_P − l_Q) × t) / $400
kept fraction F = |t| × 64               (16.16; $10000 (65536) = the whole face)
```

All 32-bit, divides truncated toward zero; coordinates enter the products as
16-bit words and t is kept as a word. Nothing guards the divide (CODE 5
@16134): a face exactly parallel to the side plane divides by 0 and traps
the 68020, so a port should drop it. t is in 1/1024 of the face from Q. An
unclipped end has F = `$10000` (65536). Last, the face is dropped if either end is
still nearer than 51. There is no near-plane clip: when a face crosses
z = 51 between the side planes, its near end lands on a side plane still
nearer than 51, and the face is dropped. A clipped end is placed at x = 0 or `view+$8` (W) by the
sign of its new lateral, not projected (CODE 5 @14150). With L and R the left
and right ends on screen, span `+$18` = `$10000` − F_L and `+$1C` = F_R −
`+$18`.

**Span record** (`@14006`, offsets in the 44 bytes at entry `+$10`):

| off | holds |
|---|---|
| `+0` / `+2` | left / right screen x |
| `+4` / `+6` | columns drawn, `+4` to `+6` − 1. Every emitter copies `+0` / `+2` here; JT 196 trims them; the drawers clamp them to 0 and view `+8` and write them back (CODE 5 @5842, @5062) |
| `+8` / `+$A` | top y at the left / right end |
| `+$C` / `+$E` | bottom y at the left / right end |
| `+$10` | shade (16.16; integer part = band) at the left end |
| `+$14` | shade step per column |
| `+$18` / `+$1C` | texture start / length as 16.16 fractions of the face (`$10000` (65536) = whole face); the drawer multiplies them by the shape's width |
| `+$20` | `num` step per column: −depth of the left end |
| `+$24` | `den` at the left end: `(z_r − z_l)(x_l − W/2) − (lat_r − lat_l) × view+$1A` |
| `+$28` | `den` step per column: `z_r − z_l` |

**Span header** (entry `+0`, 16 bytes):

| off | holds |
|---|---|
| `+0` | type: 0 drawn like a wall, 1 and 2 sprites, 3 hidden (JT 196) |
| `+2` | mode: the table CODE 5 @1618 gives the drawer, 0 `-$17BA`, 1 `-$17C2`, 2 `-$17BE`, 3 `-$17C6`, 4 `-$17CA`, 5 `-$17CE`. For types 1 and 2, below 4 uses the sprite drawer, 4 and up a tint (see **Tint spans**) |
| `+4` | shape descriptor; `$FFFF` (65535) is not drawn |
| `+6` | face code (0–7) for @13440 faces, object index for billboards, else `$FFFF` |
| `+8` | the cell (x, y words) for @13440 faces; nothing reads it |
| `+$C` | depth key (long) |

| made by | type | `+2` | `+4` | `+6` | `+$C` |
|---|---|---|---|---|---|
| CODE 5 @13440: walls, corners, chamfers, secret doors | 0 | 0 | wall word | face code | mean |
| CODE 5 @16202: door faces and cap | 0 | 0 | door descriptor | `$FFFF` | mean |
| CODE 5 @16912: secret exit | 2 | 4 | 0 | `$FFFF` | mean |
| CODE 5 @16648: Sentinel panel | 2 | 5 | 0 | `$FFFF` | mean |
| CODE 5 @17454: billboard | 1 if the frame's s1 flags have `$2000` (8192) (CODE 5 @1592), else 2 | `object+$A >> 4 & 15` | `object+8`, or `$FFFF` if `view+$18 & object+$A` is 0 | object index | object depth |
| CODE 5 @17892: weapon | 2 | 0 | descriptor | `$FFFF` | 0 |
| JT 24 (CODE 1 @5240): swarm | 2 | 0 | descriptor | `$FFFF` | 0 |

CODE 5 @14006 writes type 0 and `+$C` when it makes a span (CODE 5 @14794,
@14840); the secret exit and the panel then set type 2. "Mean" is
`(z1 + z2) >> 1`, arithmetic shift, of the two end depths after
clipping. A billboard's key is the depth of its position, not a mean.
The weapon and swarm (key 0) sort last among type 2, so they are
drawn last; their order between themselves is JT 337's.

### Texture mapping: walls are perspective-correct

Wall columns are drawn by `draw_wall_span` (CODE 5 @5708; @6398 for walls
with a decal layer). For each screen column `i` from the left end:

```
u0  = tw × span+$18          du = tw × span+$1C         (tw = shape width; 32-bit, CODE 5 @5820, @5832)
num = i × (span+$20)          den = span+$24 + i × (span+$28)
u   = u0 + du × num / den     if den < 0 and den < num   (64-bit muls.l / divs.l, truncated, CODE 5 @5990)
    = u0 + du − 1             otherwise (the far end)
texture column = u >> 16      (the shape is column-major: column c starts at pixels + c × th)
```

Column i counts from span `+0`. Columns left of `+4` (raised to 0) are
stepped but not drawn; drawing stops at `+6` (cut to the screen width).

**v.** Each column's top and bottom come from two edge DDAs along `+8`→`+$A`
and `+$C`→`+$E` (CODE 5 @7806, @7906): `y(i) = ((y_L << 16) + i × slope +
$8000 (32768)) >> 16`, `slope = ((y_R − y_L) << 16) / (x_R − x_L)`, truncated. Then,
per column (CODE 5 @6064–@6186):

```
dv = (th << 16) / (bottom − top)       unclipped height, truncated
v  = 0, or dv × (−top) if top < 0      (drawing then starts at row 0)
rows max(top, 0) .. min(bottom, screen height) − 1;  texel = column[v >> 16]; v += dv
```

`num / den` is exactly where the view ray through column `i` meets
the wall, so **u is perspective-correct**, the way a
Wolfenstein/Doom column renderer does it, not affine. `v` is linear
down the column, which is exact for a vertical wall (one depth per
column). Checked by running the code: `tools/check_claims.py
wall_texture` projects and draws five walls with the game’s own
CODE 5 @14006 and @5708; every drawn column equals this model, and is
within one texel of true perspective (more only where many texels
share one pixel), where screen-linear (affine) interpolation would
be up to 81 texels off. An earlier version of this section called
the mapping affine per column; that was wrong.

**What is linear in screen space is the shading.** Each end gets a
band from the octagonal distance `15 × (depth + |lateral|/2) /
view+$14` (in 1/1024 of a band, ×64 into 16.16), and the shade steps
linearly across the span’s columns. The integer part picks one of 16
remap rows; per pixel the LFSR (see **Dither LFSR**) chooses that row
or the next when it is below the fraction. A GPU port that shades by
per-pixel depth will band differently from the original.

For a port: GPU perspective-correct interpolation reproduces the
wall **texture** exactly; the original’s look then comes from
quantising light into 16 bands, interpolating the band linearly in
**screen x** along each wall, and dithering between neighbouring
bands. Affine (`noperspective`) interpolation is wrong for walls.

**Decals (CODE 5 @6398).** Unused: no shipped wall has a second layer
(none of the 654 s1 records has `+2` bit `$8000` (32768) on a wall
class), so this drawer never runs and a port can leave it out. It
works, and differs from @5708 only where the column crosses a box:

- The box is s1 `+$12` (18): top, left, bottom, right, in texels of
  the wall's own tile. A column is in it when `left <= u >> 16 <
  right`; any other column is a plain wall column.
- The layer is tile s1 `+6`, `lw` × `lh`. Its column is `lw × ((u −
  left × 65536) / (right − left)) >> 16`. Its step down the column is
  `((lh − 1) << 16) / (((bottom − top) × column height) / tile width)`:
  it divides by the tile's width, not its height, so the layer is
  stretched on a tile that is not square.
- Where the column starts above the screen inside the box, the layer
  starts at `lh × ((v − top × 65536) / (bottom − top))`; otherwise at 0
  when `v >> 16` reaches top.
- Per pixel, a 0 in the layer shows the base tile.
  Its pixel loops are CODE 5 @8346 and @8470.

### Sprites and translucency

Sprite spans (types 1 and 2 with `+2` below 4) are drawn by CODE 5
@5038. `left`, `right`, `top`, `bottom` are span `+0`, `+2`, `+8`,
`+$A`; W and H are the view's width and height; `tex_w` / `tex_h` are
the s2 record's `+4` / `+6`.

1. `x0` = `+4` raised to 0, `x1` = `+6` lowered to W. Nothing is drawn
   if `x0 >= x1`, `top >= H`, `bottom <= 0`, `top >= bottom` or
   `x1 − x0 >= 1024`.
2. Band `b = +$10 >> 16`. Row A is bank row `min(b, 15)`; row B is
   the next row, or row A when `b + 1 >= 16`. The fraction is `+$10 &
   $FFFF` (65535). One band covers the whole sprite.
3. `du = (tex_w << 16) / (right − left)` (signed 32-bit, truncated;
   no +1). Screen column `x` reads texture column `((x − left) × du)
   >> 16`, or `((right − 1 − x) × du) >> 16` when s1 `+2` has `$4000`
   (mirrored). Trimming by JT 196 and the screen clamp only move `x0`
   and `x1`; the texture stays pinned to `left` and `right`.
4. `dv = (tex_h << 16) / (bottom − top)`. `v` starts at 0, or at
   `−top × dv` when `top < 0`, where drawing starts at row 0. Rows
   stop at `min(bottom, H)`. Each row reads texture row `v >> 16`,
   then `v += dv`.
5. Texel 0 (the see-through index after the load remap; see
   **Reserved indices**) is not drawn and does not step the LFSR.
   Any other texel steps it (see **Dither LFSR**) and writes row
   B`[texel]` when the LFSR is below the fraction (unsigned), else row
   A`[texel]`.

**Remap banks.** Every drawer reads its bank from the shape record's
`+$A`, which CODE 5 @1618 sets from the span's `+2` before it unpacks
the descriptor: 0 `-$17BA`, 1 `-$17C2`, 2 `-$17BE`, 3 `-$17C6`, 4
`-$17CA`, 5 `-$17CE`; other values leave it as it was. For 4 and 5 it
returns at once (CODE 5 @1706 / @1716). Walls, doors, the swarm and
the weapon overlay have `+2` = 0. A billboard's `+2` is its object
flags' bits 4–7, which only creature hits write: 1 on a class 8 hit
(CODE 7 @3224), 2 on a class 4 hit (CODE 7 @3198), 3 when a class
`$20` (32) hit kills (CODE 7 @2786). A state change (CODE 7 @8150)
and the end of the death animation (CODE 7 @1662) clear them. Authored
objects have 0.

**Translucency.** Pixel loops: CODE 5 @8624, or @8908 when the shape
record's byte `+8` is set. @1618 sets that byte from s1 `+2` bit
`$8000` (32768) for class 6 shapes (byte `+9` is the mirror bit
`$4000`). Only resource 131 (the wraith, s1 0–9) has it. In @8908
texels 16 and up draw as in @8624. A texel `t` from 1 to 15 makes
the pixel `bank[t × 256 + pixel already on screen]`, row `t` of the
span's bank whatever the distance, and does not step the LFSR. With
bank 0 that darkens what is behind by `t` bands.

**Screen tints.** A span whose `+2` is 4 or more goes to
`draw_wall_span` with its last flag set (CODE 5 @11738). Its pixel
loop (CODE 5 @8298; @8230 in low detail) reads no texels: each pixel
of the column becomes `bank[pixel already on screen]`, from row 0.
Secret exit faces use `+2` = 4 (CODE 5 @17094) and the Sentinel
panel 5 (CODE 5 @16856); see **Tint spans**. No object reaches 4.

**Decal walls** (CODE 5 @8346, @8470): the base tile's v steps only on
pixels where the decal texel is 0 (@8422 skips both the base read and
the `add.l $24(a0),d7` at @8432). A column's base texture lags one
row for every opaque decal pixel above it. Preserve this.

**Low detail (Low Resolution).** JT 138 (CODE 3 @16944) halves view
`+8` and `+$A` before view setup. JT 134 halves the screen record's
width and height but keeps its full row bytes (CODE 3 @15132). So
projection, spans, shading and texture stepping all run on a
half-size view.

With `view+$17` set, each pixel loop has a twin (CODE 5 @7998, @8230,
@8470, @8746, @9054). The twin draws half-size pixel `(x, y)` exactly
as the full-size loop would, then writes it to the 2 × 2 block at
`(2x, 2y)`. That is one texel, one band choice and one LFSR step per
block, and a sprite's texel 0 leaves the whole block alone. Where a
loop reads the pixel already on screen (@8298, and the translucent
texels of @8908), the twin reads the block's top-left pixel. Spans and
rows are whole blocks, so there are no odd ends. With an odd window
height the offscreen's last row would never be drawn, yet JT 132
copies the whole offscreen, so that row would show whatever the
reallocation (JT 299, never cleared) left there. The game never makes
such a height: every View height is a multiple of 12 (see **The view
window**), so only an edited preferences file gives one.

Only the floor and ceiling fill works at full size: its table has a
long per full-size row, and its dither is per full-size pixel (see
**Floors and ceilings**).

Checked by running the code: `tools/check_claims.py drawing` draws 108
random scenes of sprites, see-through sprites, walls, layered walls and
tints with JT 197, at both details, with the goggles on and off; every
pixel matches. `check_claims.py shading` checks the tables under it: the
six shade and tint banks (CODE 5 @4044), the load remap (CODE 5 @3670),
the floor and ceiling rows (JT 179), and the spans of the Sentinel panel
(CODE 5 @16648) and the swarm (JT 24).

### Dither LFSR

Each step shifts the 16-bit state right by one (`lsr.w #1`). If the
bit shifted out was 1, it XORs `$B400` (46080) (CODE 5 @8062–@8066:
`lsr.w`, `bcc`, `eori.w`). The new state is then compared, unsigned,
with the low word of the 16.16 shade (its fraction). Below it, the
pixel uses the next band's row; otherwise it uses the band's own row.
From seed 1 the states run `$B400`, `$5A00`, `$2D00`, `$1680`, …

- **Walls** (CODE 5 @8128, decals @8346; state in ctx `+$14` (20),
  fraction in `+$16` (22)): one step per pixel, column by column
  from the span's clipped left end, each column top to bottom over
  its on-screen rows. No texel is skipped. Each column writes the
  state back to ctx `+$14` (@8220), so it runs on across the span.
- **Sprites** (@8624, @8908; ctx `+$18` (24), `+$1A` (26)): row by
  row from the top, each row left to right. Texel 0 does not step,
  and neither do the translucent texels 1–15 in @8908. The loops
  never write the state back.
- The unshaded column loop (@8298) has no LFSR.

A5 `-$17A0` (6048) is the scene-wide seed. DATAINIT word = 1. The
plain wall drawer @5708 copies it into ctx `+$14` (@5892) and writes
the advanced state back (@6382). The decal drawer (@6600) and the
sprite drawer (@5254) start from it but leave it unchanged.

**Reset per span, except with the IR goggles.** JT 197’s draw loop
sets the seed back to 1 before each span (@11586 `move.w #$1,
-$17a0(a5)`) whenever `view+$16` (22) is 0. JT 134 copies player
`+$132` (Infra-Red Goggles on) into `view+$16` (CODE 3 @14974). So
normally every wall and sprite starts its dither from 1 and looks the
same every frame. With the goggles on, the seed carries on from one
plain wall to the next and from frame to frame, and the dither
shimmers. Decal walls and sprites start from wherever it was left. JT 150 is a
separate LFSR at `-$1A98` (6808), same tap, not used here.

---

## Palette effects

Checked by running the code: `tools/check_claims.py palette` builds
the palette for 27 effect settings over 256 colours, runs six fades
frame by frame, hits the player with every damage class, and steps
four flashes back to normal. All match the model below.

The screen is 8-bit indexed, so every effect rewrites colours, never
pixels. There are two colour tables (CTab handles): the true palette
at A5 `-$17AE` and the working one at A5 `-$17B2`, which is what the
screen shows. JT 206 (CODE 5 @19096) rebuilds the working table from
the true one with the current effects. JT 205 (@18984) rebuilds it
and shows it with `_AnimatePalette` on the front window, entries 1 to
`ctSize`; entry 0 is never animated. The effect state is a 1,548-byte
block at A5 `-$171C`, allocated by CODE 5 @18076:

| offset | meaning |
|---|---|
| `+0` | tint mode (0 off, 1 IR goggles) |
| `+2` | byte, cleared at setup and never set; when set, JT 205 would use `_RestoreEntries` instead. `+3`, also cleared at setup (CODE 5 @18116), is never read |
| `+4` | flash on |
| `+6` | flash type |
| `+8` | flash amount; counts down as the flash fades |
| `+$A` | word, set to 8 by JT 203 (CODE 5 @18766) and each JT 204 turn (@18846); never read |
| `+$C` | per-entry step, 3 words (R, G, B) × 256, shared with fades |

Effect colours (A5 `-$1750`, 16-bit RGB):

| A5 | colour | use |
|---|---|---|
| `-$1750` | (0, 0, `$7530`) dark blue | flash type 5, dark end |
| `-$174A` | (`$D6D8`, `$EA60`, `$FFFF`) pale blue | flash type 5, light end |
| `-$1744` | (`$FFFF`, `$3A98`, 0) orange | IR goggles tint |
| `-$173E` | (`$FFFF`, 0, 0) red | flash type 0 |
| `-$1738` | (`$6D60`, `$CF08`, 0) green | flash type 1 |
| `-$1732` | (`$FFFF`, `$CF08`, 0) yellow | flash type 2 |
| `-$172C` | (`$9470`, 0, `$CF08`) purple | flash type 3 |
| `-$1726` | (`$FFFF`, `$EE48`, `$BB80`) pale yellow | flash type 4 |
| `-$656` | (0, 0, 0) black | fades and death |

The table is indexed as tint `-$174A + 6 × mode` and flash colour
`-$173E + 6 × type`; only mode 1 and types 0–4 are ever read.

### Building the working palette (JT 206)

For each entry `c = (R, G, B)` of the true palette, with
`v = max(R, G, B)`:

1. **Tint.** With the IR goggles (mode 1) the entry becomes
   `v × orange >> 16` per channel: a monochrome orange image by
   brightness. Otherwise it stays `c`. Call the result `base`.
2. **Flash** (only while `+4` is set), by type:
   - types 0–4: `base + ((colour − base) × amount >> 3)` per channel,
     so amount 8 is the full flash colour and 5 is five-eighths of the
     way;
   - type 5: a two-colour ramp on `v` (not on the tint): dark blue
     below `$4000` (16384), pale blue above `$C000` (49152), else per
     channel `dark + ((v − $4000) × (light − dark) >> 15)` (32-bit,
     truncated; CODE 5 @19454);
   - type 6: `base XOR $FFFF` (a negative);
   - type −1: `base` (no colour; used for the death fade).
3. **Way back.** With a flash on, the per-entry step is
   `(target − flashed) / (amount + 1)` (truncated), where `target` is
   `base`, or black once player HP is 0.

### Fades (JT 199)

`JT 199(in, duration)`: `in` 0 fades to black (A5 `-$656`), 1 fades
back. It cancels any flash, rebuilds the working palette, and takes
`steps = duration / 4`. Each entry steps by `±c / steps` (truncated).
It shows `steps` palettes, holding each until `TickCount` has moved on
4, then the exact end: all black, or the rebuilt palette. Duration 0
jumps to the end. The fade is a busy-wait: the game does nothing else
during it. It polls only `TickCount`. The VBL task still runs: it
fills device `+$20` to its cap (14; 7 with TURBO) in the first ticks,
moving its own position and latching fire as keys are held. The next
tick's delta is that cap and the rest of the time is lost. Clicks and
keys wait in the Event Manager's queue and are handled after the fade,
one per main-loop pass. At a level change the fades run inside
world-tick step 4. The load path resets the VBL's position and facing
(CODE 2 @9046, @9062), so steps keyed during the fade out are lost,
but a latched fire still fires in step 5. A running flash is
cancelled; a shake goes on.

| caller | sequence |
|---|---|
| level change (JT 80) | out over 16 ticks; load the level; instant black; sound 10245 for a teleport (types 2 and 3); in over 16 (see **Changing level**) |
| rest (JT 84) | out over 16; JT 135; back at once; then the rest dialog |
| the ending (CODE 2 @6106) | out over 16; JT 135; back at once |

16 ticks is four steps: a quarter of a second each way.

**The winning sequence's palette (JT 143).** The black window gets the
window palette A5 `-$17AA` (`_NSetPalette`, CODE 3 @24394). JT 76
closes the game, marking the level's shapes and the readied weapon
releasable (JT 153). Then JT 180(59), JT 181(0), JT 184 (CODE 3
@24434): every slot but 59 is freed, resource 128 too, so the build
collects `.256` 187 alone: 102 colours (its 103 entries; entry 87
repeats black), d6 = 102, entry 48 black. The fade `clut` (129 + A5
`-$17A6`) lands at 106–120, past d6, so it reaches no table. The
window palette holds the 102 colours at 0–101, the 26 interface
colours at 102–127 and black at 128–255. JT 205 shows entries 1–101.
JT 143 then fills the window in palette entry 48 (`_PmForeColor(48)`,
CODE 3 @24494), so the background fades with the picture, and draws
`$DD80`. The picture and the five frames go through JT 186 with copy
0, so the PixMap points at the image and carries a copy of the
screen's colour table, with the same seed. `_CopyBits` then copies
them srcCopy, with no mask and a black foreground: every pixel, index
for index. Collection 59 is remapped by the build with flag 0, not by
JT 182. Its table entry 0, (12, 151, 17), is palette entry 0, so its
11,100 texels of that colour show entry 1, (12, 147, 17), instead
(ANOMALY). No texel is 0. After the last step and the end of 10710
(see **Fade to white**), JT 143 erases the window (`_EraseRect` in the
window's white background, index 0, which is never animated). Only
then do JT 181(59), JT 180(0) and JT 184 bring resource 128 back. It
shows the cursor and calls JT 87. So the statistics come up over a
plain white screen with the menu bar still hidden. JT 283 brings the
bar back, and the window closes, after OK.

**Fade to white.** CODE 3 @24968 calls JT 206, then takes
`(65535 − c) / 5` per channel (`divu`, truncated) of true entries 0 to
ctSize (0–101). After sound 10720 has finished (JT 96) and 120 more
ticks, sound 10710 starts six steps. Step k (1–6) reads `TickCount`,
draws explosion image `$DD80 + k` (steps 1–5), adds one fade step
(steps 2–6, CODE 3 @25096), then waits until `TickCount` is at least 5
past its reading (CODE 3 @24838), step 6 included. So step k comes 5 ×
(k − 1) ticks after 10710 starts. The fade step asks `_AnimatePalette`
for `ctSize + 1` entries from index 1, one more than every other
caller, so it names one entry past the end of the table (ANOMALY).
Entry 102 is a tolerant interface entry, not an animated one, so the
extra entry changes nothing. A port should animate entries 1 to ctSize
(1–101). After five steps each channel is
`65535 − ((65535 − c) mod 5)`. After the sixth step JT 143 waits until
channel 0 is idle, that is until 10710 has finished (JT 96, CODE 3
@24872), and only then erases the window (see **The winning sequence's
palette (JT 143)**). 10710 lasts 3.9 s, about 234 ticks from its
start, so the statistics come then, not 5 ticks after step 6. With
sound off the wait normally ends at once (see **Channels**).

### Flashes (JT 203) and the view shake (JT 251)

`JT 203(type, amount)`:

- **Type 7 is not a colour.** It calls JT 251 (CODE 7 @13574): sound
  10030 and a **view shake** for `amount × 8` ticks (player `+$13C`).
  If that hit left the player at HP 0, the type becomes −1 and the
  death fade below runs as well; otherwise nothing more happens.
- Otherwise, if JT 3 says the game is active (a byte JT 2 sets from
  the pause and resume paths), it sets `+4`, `+6` = type,
  `+8` = amount, and shows the flashed palette at once (JT 205).

JT 204 (@18786), from the main loop (JT 72), steps it back: once 8
ticks have passed since the last step (A5 `-$1754`), and only while A5
`-$17A4` is set, it adds the per-entry step and animates. A5 `-$1754`
(0 at start) holds the tick of the last turn, a step or the turn that
clears `+4`. Only JT 204 writes it (CODE 5 @18838); JT 203 leaves it
alone. So a new flash takes its first step on the first JT 204 call 8
ticks past the last turn. When no flash has turned for 8 ticks, that
call is in the same main-loop pass (JT 204 follows JT 248, CODE 2
@542, even when the tick's delta is 0), before the frame is drawn. A
flash that replaces a running one keeps its phase. `amount + 1` steps
bring it exactly to `base`. On the next turn it clears `+4` and, if
the player is alive, rebuilds and shows the clean palette. If the
player is dead it stays black: the death screen follows once the main
loop sees no effect running (JT 201: `+4` set or `+$13C` nonzero).

A5 `-$17A4` is the game-palette flag. JT 187 (CODE 5 @2590) sets it to
0 for modal dialogs (the arming code, Check Map and the others through
JT 137) and back to 1 after, switching the screen between the true and
the working palette. So flashes pause while a dialog is open. Rest is
the exception: JT 84 calls JT 137(0) and then, once the dialog is
shown, JT 187(1) (CODE 2 @10990), so the rest dialog is on the working
palette; JT 187(0) after Stop (@11018), then JT 137(1). When the flag
changes, JT 187 stores it, then copies 15 entries of the fade clut
(CODE 5 @4986, which reads the new flag: `clut` 128 for 0, the level's
for 1) into the true palette's entries 106–120, then animates entries
1 to ctSize of the true (flag 0) or working (flag 1) palette if the
front window uses the game palette (A5 `-$17AA`). So a dialog shows
the untinted, unflashed colours and the banner's chrome in blue.

**The shake.** JT 251 sets A5 `-$8E6` to 6 as it starts a shake (CODE
7 @13598), so a shake that starts while another runs resets it. In its
step 5 (see **Timed hazards**) the clock takes its adjusted delta m
from `+$13C`, so the Red Cloak ends a shake twice as fast and the
Bubbling Red Potion half as fast. If that leaves `+$13C` at 0 or less
it is cleared and JT 133(1) runs. Otherwise m comes off `-$8E6`, and
at 0 or less JT 133(0) runs and `-$8E6` is set to 6 again (no carry);
`-$8E6` does not count when no shake runs. JT 133 (CODE 3 @14776)
picks new random offsets: facing `(r & 15) − 7` (−7 to 8, out of 512),
x and y `(r & 63) − 32` (−32 to 31, out of 1024 per cell), and the eye
height. When `+$13C` reaches 0, JT 133(1) puts the eye height back.
The eye-height offset is `J = (r & 63) − 32` (−32 to 31), from a
fourth JT 150 number that JT 133(0) draws after facing, x and y. JT
133(1) uses `J = 0` without drawing it. JT 133 sets
`view+$24 = (view+$0C + J) × view+$1C` and
`view+$28 = (view+$10 + J) × view+$1C` (CODE 3 @14872, @14894), which
lowers the eye by `J`. `+$0C` and `+$10` keep −614 and 409. These two
products stay until the next JT 133 call or view setup (CODE 5 @9862
writes them without `J`), whatever `+$13C` is. JT 251 calls JT 133(0)
at once, and the clock calls it again each time A5 `-$8E6` runs out.
JT 134 (CODE 3 @14920), which draws the 3D view, adds the facing and
position offsets while `+$13C` is nonzero.

**Who flashes what.** JT 237 (player damage) maps its damage class
to a type and calls `JT 203(type, 5)`:

| class | type | effect |
|---|---|---|
| −1 | — | none (unless the hit kills: then the death fade) |
| 1 | 7 | shake, 40 ticks |
| 2 | 3 | purple |
| 4 | 1 | green; also poison (`+$13E = 300`) |
| 8 | 2 | yellow |
| 16 | 5 | blue two-colour ramp |
| 32 | 6 | negative |
| 64, 128 | 0 | red |

Creature attacks pass catalog `+$34`, for melee (CODE 7 @4654) and for
projectile hits (CODE 7 @354) alike:

| class | creatures |
|---|---|
| 64 (red) | Headless, Ghoul, Zombie, Ooze, Invisible Wraith, Skitter, types 8 and 13 |
| 32 (negative) | Nightmare, Greater Nightmare |
| 16 (blue ramp) | Phantasm, Shocking Sphere |
| 8 (yellow) | type 9 |
| 4 (green, poison) | Venomous Skitter |
| 1 (shake) | Ghast |
| −1 (none) | Sentinel, Stalker |

Other hits: the swarm hazard (JT 25) and the death-proximity splash
(CODE 7 @2536) are class 64; the violet pod is class 2 (purple); the
timed pulses and deadline deaths are −1.

No caller passes another class. The callers pass 64, 2, −1, or the
creature catalog's `+$34`, which holds only −1, 1, 4, 8, 16, 32 and
64, and nothing passes 128. The switch has no default case. With the
Pale Violet Potion's shield up (`+$140`), every hit but class −1 is
absorbed, class 1 included: no HP is lost. It flashes type 4 (pale
yellow) with amount 2, except class 1, which still shakes (type 7,
amount 5).

**JT 237 (CODE 6 @8682)**, `(class, amount, sound, cause)`, in this
order:

1. If HP `+$60` is 0, return: a hit on a dead player does nothing.
2. An amount of 0 becomes 1. Type from the table above, flash amount
   5.
3. If `+$140` ≠ 0 and the class is not −1: a sound other than −1
   becomes `$2972` (10610); unless the class is 1, type 4 and flash
   amount 2. `+$140 −= amount × 60` in 16 bits, with no clamp (CODE 6
   @8848). HP, the cause, poison and damage taken are left alone. Go
   to 5.
4. Otherwise: cause `+$64` = cause (every hit that reaches HP, class
   −1 too); class 4 sets poison `+$13E` = 300; HP −= amount; damage
   taken `+$BA` += amount; HP below 0 becomes 0; JT 107(0) redraws the
   Health bar.
5. JT 95(sound) on channel 0, at the player; −1 plays nothing.
6. Class not −1: JT 203(type, flash amount). Class −1: JT 203(−1, 5)
   only if HP is now 0 (the death fade).

So HP (or the shield) changes before the sound, and the sound comes
before the flash. A shield driven below 0 still absorbs, since the
test is ≠ 0, until the next pulse clears it to 0 (CODE 7 @12810).
`check_claims.py palette` checks the flash and the shake, and
`damage_taken` the HP, shield, poison and order of calls (1,280 hits).

Crystals (CODE 7 @19054, from the crystal use @16002): the Violet
Crystal (id 68) plays 10100 and flashes type 5 with amount 3; the Green
Crystal (id 69) shakes for 48 ticks (`JT 203(7, 6)`).

**Tint.** JT 130 (after the goggles or flashlight are switched, from
JT 214) and CODE 3 @13312 set mode 1 exactly when the IR goggles are
on (`+$132`) and apply it; CODE 3 @14622 sets mode 0. JT 200 sets the
mode; JT 202 sets it and applies it at once.

---

## Sound

Read from the code (2026-12-01). The mixing maths is checked by
running it: `tools/check_claims.py sound_mix` (792 distance / angle
cases, mono and stereo, all equal to the formulas below).

### Playing a sound (JT 95, CODE 2 @19392)

`play_sound(id, channel, mode, distance, angle)`:

1. Nothing plays if sound is off (A5 `-$1AAE`, the channel count, is
   0), `id` is −1, or the Mac’s system volume (low-memory `$260`) is 0.
2. **Variants.** CODE 2 @20388 finds the sound group for `id`; CODE 2
   @20192 loads it: `'snd '` `id`, `id+1` … up to five consecutive
   resources, stopping at the first missing one. Each play that passes
   step 4 draws one `_Random` r, single sounds too, and takes variant
   `(r & $7FFF) mod count` (CODE 2 @19616–@19642). In the shipped
   `Sounds.rsrc`: 10000 (2), 10020 (2), 10170 (3), 10340 (2), 10500
   (2), 10650 (3); every other id is single. Up to 64 groups are kept
   (A5 `-$1AA6`, 32 bytes: `+0` flag, `+2` last-used tick, `+6` id,
   `+8` count, `+10` handles); past 64 groups or 256,000 bytes
   (`$3E800`, total at A5 `-$1AA2`) the least recently used group is
   released (CODE 2 @19986). It does not check the channels: a channel
   can still hold the released handle, and its next play writes the
   saved rate through it (CODE 2 @20468). A port keeps a sound while a
   channel holds it.
3. **Mix** (CODE 2 @20580): loudness and left / right levels, below.
4. **Channel.** Records at A5 `-$1AB4` + 16 × channel: `+0` busy, `+2`
   handle, `+6` loudness, `+8` saved sample rate, `+$C` SndChannel.
   With one channel, everything uses channel 0. If the channel is busy
   (CODE 2 @19556–@19586): mode 0 replaces the sound unless the new one is at
   least 64 quieter; mode 1 replaces it only if the new one is more
   than 64 louder; higher modes never replace. Only modes 0 and 1 are
   used (doors use 1).
5. **Commands.** `quietCmd` and `flushCmd` (CODE 2 @20496), restore the old
   sound’s rate (CODE 2 @20440), then `volumeCmd` (46) with `right << 16 |
   left` in stereo or `ampCmd` (43) with the loudness in mono, then
   `bufferCmd` (81) and `callBackCmd` (13). The callback (CODE 2 @19954)
   clears the busy flag.
6. **Pitch.** When the channel asked for is not 0 (CODE 2 @19774
   tests the argument, not the record used, so with one channel a
   sound asked for on channel 1 or 2 is still pitched), the sample
   rate (patched into the sound header, restored next time the
   channel is used) is halved when A5 `-$1AB0` is 0 and doubled when
   it is 2. JT 93 sets it from JT 238: 0 with the Bubbling Red Potion
   and no Red Cloak, 2 with the Red Cloak and no potion, 1 otherwise.
   TURBO (A5 `-$1BCE`; see **Typed codes**) doubles it again, on
   every channel. Halving is `lsr.l #1` and doubling `lsl.l #1` on
   the 32-bit rate: the low bit is lost on halving, and doubling
   wraps. A 22 kHz sound (`$56EE8BA3`) doubled twice (Red Cloak and
   TURBO) is `$5BBA2E8C`, 23,482 Hz. The 22 kHz sounds asked for on
   channel 1 or 2 are 10030, 10040 (`$56F10000`, wrapping to
   `$5BC40000`), 10140, 10460 and 10660.

The patched rate is in the resource's own header (one per variant,
shared by every channel). Each play first writes back the rate its
channel saved last time (record `+8`, CODE 2 @20440), then saves the
header's rate there (CODE 2 @19760) and patches from it. A channel
writes its rate back only when it is used again or JT 94 runs, not
when the sound ends. No id is played on two channels at once (10710 is
on channel 2 for the bomb death and on channel 0 in the winning
sequence), so every play starts from the resource's own rate.

### Channels (@18948, @18830)

Preferences choose off, one, or several channels (A5 `-$1AAC` 0 / 1 /
2 → 0, 1 or 3 channels) and stereo (A5 `-$1AAA`), which is kept only
if the hardware has it (CODE 2 @18718). Each channel is
`_SndNewChannel(sampledSynth, initMono $80 or initStereo $C0)`. If
channel 0 fails, sound is turned off with an alert; if channel 1 or 2
fails, the game drops to one channel. JT 94 stops everything and
writes each channel's rate back. JT 96(n) returns record n's busy byte
with no check of the channel count. Switching sound off runs JT 94,
which clears every busy byte, and nothing sets one while sound is off,
so the waits on it (JT 234, the winning sequence; see **Fade to
white**) end at once. If sound has been off since launch, the records
are as `_NewPtr` left them (CODE 2 @18538, not cleared) and the
original reads an undefined byte. A port answers not busy.

By convention **channel 0** is the player’s own sounds, **channel 1**
creatures’ attacks and pain and the swarm, **channel 2** the world.

Checked by running the code: `tools/check_claims.py play_sound` runs JT
93–96 and the channel set-up with stand-ins for the Sound Manager traps:
3,600 steps and 96 settings, comparing groups, channels, levels, pitch
and every command sent.

### Distance, direction and mixing

World sounds go through JT 163 (CODE 4 @3772; JT 162 is a wrapper):
`distance` is JT 151’s octile distance from the player to the source,
and `angle = arctan(player − source) − facing` (JT 148, 512 to the
circle). Sounds at the player pass distance and angle 0.

JT 162 hands its arguments (point, id, channel, mode) to JT 163
unchanged; the point is anything that starts with x and y longs, such
as a world object. Distance and angle are taken once, when the sound
starts; the sound does not follow its source. Every creature sound
goes through JT 162 with mode 0, at the creature's world object (t0
record `+6`) where it stands: CODE 7 @2536's pain (channel 1), death
cry, 10120, 10130 and 10590 (channel 2), @1188's fall (2), @4288's
attack (1) and @4654's launch (1). A projectile's end (CODE 7 @354,
channel 2) plays at the projectile's object, which is still at the
step's start point. When a projectile hits a creature, that creature's
sounds play at the creature.

CODE 2 @20580:

```
loudness = 256                                  if distance < $400 (one cell)
         = max(32, ($1000 - distance) * 256 / $1000)   otherwise
mono:    loudness 256 becomes 255; one level
stereo:  s = wrap512(angle + 128); if s > 256: s = 512 - s
         right = loudness                if s <= 128, else loudness * (256 - s) >> 7
         left  = s * loudness >> 7       if s <  128, else loudness
```

Full volume within a cell, falling linearly to 32 at 3.5 cells, and
never below 32: a distant sound is quiet but audible. A source to
the left (relative angle 128) plays only on the left, to the right
(384) only on the right; ahead and behind both play centre — the pan
cannot tell front from back.

### Which sound plays when

| id | channel | event |
|---|---|---|
| 10000 (2), 10006, 10008 | 0 | Walther: fire, reload, empty click (weapon table w4 / w5 / w6) |
| 10320, 10325, 10008 | 0 | MP-41: fire, reload, empty |
| 10650 (3), 10325, 10008 | 0 | AK-47: fire, reload, empty |
| 10430, 10325 | 0 | M-79: fire, reload (no empty click) |
| — | — | Survival Knife: no sounds (all −1) |
| 10030 | 1 | view shake (JT 251): a class 1 hit (JT 237 → JT 203), or the Green Crystal |
| 10040 | 2 | message beep (JT 111), which only Search's “nothing of interest” line uses; also the View's H, J and K keys: hard left, centre, hard right (CODE 3 @14532, @14560, @14586; see **Typed codes**) |
| 10100 | 0 | Violet Crystal discharged (CODE 7 @19054), with a type 5 flash |
| 10120, 10130, 10590 | 2 | creature hit by class 8, class 4, class `$20` (CODE 7 @2536) |
| 10180 | 2 | proficiency rank gained (CODE 6 @8402) |
| 10210 | 2 | iron chain pulled (trigger 7 / 8) |
| 10240 | 2 | stepping into a secret level-change cell, type 2 or 3 (JT 250, CODE 7 @9886); types 0 and 1 play nothing here |
| 10245 | 2 | arriving by a teleport (level-change types 2 and 3, and the Easter Egg): once, after the new view is blitted on a black palette and before the fade in. JT 80 has the call twice (CODE 2 @8084, @8242), one per path; see **Changing level** |
| 10250 | 0 | Alien Pipes played |
| 10260, 10640 | 2, mode 1 | door opening or closing: door table `+6` / `+8` (A5 `-$8E0`), 10260 for door textures 0–5, 10640 for 6; at the centre of the door's cell, `(x << 10) + $200` and `(y << 10) + $200` from `door_list` (CODE 7 @15098) |
| 10310, 10312 | 0 | crystal shatters; crystal discharges and hits nothing (not 68, 69) |
| 10330 | 0 | item taken by stepping on it (CODE 7 @13632) |
| 10340 (2), 10500 (2) | 1 | swarm bite, level 9 / elsewhere (A5 `-$772` table; hard left or right at random) |
| 10510 | 2 | the first take or drop of an item id worth points (catalog w2 not 0; CODE 6 @8356) |
| 10540 | 0 | before a corpse conversation; JT 234 waits for it to finish |
| 10550 | 0 | drinking a potion |
| 10570 | 0 | violet pod bursts (at the player) |
| 10610 | 0 | damage absorbed by the Pale Violet shield (JT 237), when the hit carried a sound (a creature projectile; CODE 6 @8814) |
| 10660 | 2 | the god wakes: the 132-hour deadline |
| 10680 | 1 | level 24 arena exit opens (JT 167, at the centre of cell (14, 13), CODE 4 @4662) |
| 10710, 10720 | 2; 0 | bomb detonates with the player inside (clock); the winning end sequence (JT 143) plays 10720, waits for it and 120 more ticks, then 10710 with the explosion and the fade to white |
| catalog `+$14` / `+$16` | 1 / 2 | creature pain / death cry (CODE 7 @2536) |
| catalog `+$18` | 2 | creature death animation finished (CODE 7 @1188) |
| catalog `+$40` / `+$42` | 1 | creature attack / projectile launch (CODE 7 @4288 / @4654) |
| catalog `+$44` | 2 | creature projectile ends (CODE 7 @354) |
| JT 237’s sound argument | 0 | the player is hurt, at the player. Only a creature projectile’s hit passes one (catalog `+$46`, CODE 7 @354); melee, the swarm, the violet pod, the death splash, the timed pulses and the deadlines pass −1 |

Creature sounds come from the catalog (A5 `-$104A`), per type, in
the order `+$14` pain, `+$16` death, `+$18` fall, `+$40` attack, `+$42`
launch, `+$44` projectile end; −1 means none. For example the Headless
is 10020, 10010, −1, −1, 10050, 10060.

---

## The world tick (JT 248)

JT 248 (`world_tick`, CODE 7 @9242) is the game's update. The main loop
(JT 72) calls it at CODE 2 @538. The same pass then runs JT 204, JT 12,
JT 134 (draw) and JT 132 (blit).

It takes the delta `n` from JT 8 (`tick_delta`; see **Fire path**). If `n`
is 0 it returns at once and none of the steps below run. JT 8 keeps its
count, so no time is lost, and the fire and crystal latches stay set. The
frame drawn in that pass uses player `+$56` / `+$5E` from the last tick
that ran (CODE 3 @14938).

From `n` it makes the adjusted delta `m` (CODE 7 @9264): `2n` with the
Red Cloak (player `+$134`) and no Bubbling Red Potion (`+$13A` zero);
`n >> 1` with the potion and no cloak (the odd tick is lost); `n` with
both or neither.

| step | call | delta |
|---|---|---|
| 1 | JT 8 `tick_delta` (CODE 1 @392) | gives `n` |
| 2 | JT 238 `update_sound_pitch` | none |
| 3 | Sentinel panel: if player `+$190` is nonzero, subtract `m`, stop at 0 | `m` |
| 4 | `apply_player_step` (CODE 7 @9982; see **Player movement**), then JT 250 if the cell changed (see **Entering a cell**) | none |
| 5 | `player_fire` (CODE 7 @16404) with JT 9's fire latch | `n` |
| 6 | `discharge_crystal` (CODE 7 @16002) with JT 10's crystal latch | none |
| 7 | `door_tick` (CODE 7 @15230) | `m` |
| 8 | JT 23 `move_swarm` (CODE 1 @5022) | `m` |
| 9 | `creature_tick` (CODE 7 @1188) | `m` |
| 10 | `step_creature_projectiles` (CODE 7 @354) | `m` |
| 11 | `clock_tick` (CODE 7 @13138) | `m` |
| 12 | `timed_effects_pulse` (CODE 7 @12696), flag 0 | `n` |

Nothing stops the tick part way, not even the player's death. A level change
made in step 4 is complete before step 5, so steps 5–12 run on the new
level with the same deltas.

- The player steps against the doors as the last tick left them.
- A door a trigger commands in step 4 starts to move in step 7.
- Creatures re-path to the cell the player reached in step 4.
- A shot is tested against creatures where the last tick left them.
- A projectile launched in step 9 moves in step 10.

**Creature slots (step 9).** Active slots run from 0 up (player `+$218`, 16
bytes each). The count `+$216` is read again on every pass. Each slot:

1. Clear bit 6 of `+$2`.
2. Re-path if bit 7 is set (see **Pathing and movement**). One limit
   applies: after the first re-path in a tick that finds a route, a later
   creature that still has a route (`+$3` not `$FF`) keeps it and stays
   dirty until a later tick.
3. Run the state step.

Inside step 9 a slot leaves the list in two ways: no route (CODE 7 @6134,
before its state step), or the end of its death animation (CODE 7 @8280).
Either way the later slots move down one, in order, and the same index runs
again. No creature is skipped or run twice. Nothing else adds or removes a
slot during step 9. Waking appends, so slots are in waking order.

Step 10 walks the creature projectiles (player `+$2DA`, count `+$2D8`) the
same way.

### Entering a cell (JT 250)

JT 250 (`enter_cell`, CODE 7 @9670) runs when the tick's player step ends in
a different cell (CODE 7 @10090). Only that cell counts; a cell crossed
inside one tick is not entered. `arrive_on_level` (CODE 2 @9078) also runs
it on the player's cell, after its message and with A5 `-$8EC` set: on a
new game, a load, Revert and every change to another level. A change
within one level runs it from CODE 2 @8196. In order:

1. On level 9 with the Flashlight on, `random & 3 == 0` adds 1 to player
   `+$142` (the swarm). The random number is drawn only there.
2. Creature range (CODE 7 @11344). t0 in index order, cell Manhattan
   distance: a sleeping creature within 2 wakes, an awake one 8 or more
   away sleeps. Then every awake creature is marked path-dirty.
3. The automap flood (CODE 7 @10116).
4. Auto-pickup (CODE 7 @13632). Items in t1 order, each “%s taken.”
   (JT 216) and sound 10330. ALRT 2008 comes right after the first item
   ever taken, before the next. Then one “You see…” line per object in
   the cell.
5. The respawn roll (CODE 7 @14254).
6. The cell's nibble:
   - 3: its `level_change_list` entry. Type 2 or 3 plays sound 10240,
     then types 0–3 change level through JT 233 with `-$8EC` set. Type −1
     or 4 does nothing, and so does any type while `-$8EC` is set.
   - 4: the trigger (CODE 7 @10634).
   - 6: ALRT 2007 the first time (`+$14B` bit 7; the bit is set even in
     Expert Mode).

A trigger's messages therefore come after the pickup lines. An item a
trigger makes, trigger 22's Nuclear Device, is not taken on the step that
makes it, because step 4 has run. It is taken on a later entry if its
flags `& 7` are nonzero, or by Search. This holds for any item made on the
player's cell, since only JT 250 runs auto-pickup.

A level change finishes inside step 6. JT 80 saves the old level's world
block (not on level 24), loads the new one and runs JT 250 on the arrival
cell before the first JT 250 returns; the guard stops a chain. Steps 2–5 have already run on the old
level, so a level change makes two respawn rolls. A creature the first
roll places is saved with the level left.

`+$14B` bit 7 and `+$14C` bit 0 are trigger 15's and 16's once-bits. No
shipped cell uses 15 or 16.

### Changing level (CODE 6 @7820, JT 80)

Step 6 of **Entering a cell** and the Easter Egg (**Use effects**) both
call `take_level_change` (CODE 6 @7820). It is the only caller of JT 80.

1. Read the player's cell (JT 160, JT 171) and its `level_change_list`
   entry `type_addl` (level record `+$116 + 8 × type_addl`: `+0` type,
   `+2` level, `+4` x, `+6` y).
2. The arrival point is the destination cell's centre: `(x << 10) +
   $200`, `(y << 10) + $200`.
3. By type (switch at CODE 6 @7938): 0 (up) fetches STR# 2005[15]
   “Ascending to “%P”.”, 1 (down) STR# 2005[16] “Descending…”, 2 and 3
   (secret) STR# 2005[17] “Teleporting…”. Only types 2 and 3 set the
   sound flag. (Other types never get here: JT 250 skips them.)
4. JT 80(level, &point, facing −1, the string, sound flag).

JT 80 (`level_change`, CODE 2 @7868). If the destination is the level
the player is on, it first clears the automap's seen bitmap (JT 169).
Then:

- **Another level, or level 24** (even from 24):
  1. Fade out over 16 ticks (JT 199(0, 16)); black out the View (JT 135).
  2. If a level is loaded (A5 `-$1AD8` not −1): deactivate every creature
     (JT 243).
  3. Save the live world block (CODE 2 @8436; not level 24's). If the
     write fails, @8436 shows ALRT 129 (JT 265 mode 1, an STR# 128
     index from @10790) and JT 80 returns here, the View still black and
     the player still on the old level.
  4. If a level is loaded: release its shapes (JT 153).
  5. Read the destination's world block (CODE 2 @10066) and level
     record (@9968). A read error is fatal: ALRT 128, whose only button
     is Quit (JT 265 mode 0).
  6. Unless the destination is level 16 or 17, clear the swarm
     (player `+$142` = 0, CODE 2 @8012).
  7. Player `+$54` = the destination; the load path (CODE 2 @8546) with
     the point and facing −1.
  8. `arrive_on_level` (CODE 2 @9078) with the string: posts
     sprintf(string, level name STR# 2018[level]) through JT 112 (no
     beep), runs JT 250 on the arrival cell with A5 `-$8EC` set, sets
     the View title and the Progress panel, and draws a frame (JT 134).
  9. JT 199(0, 0): the palette goes straight to black. JT 132 blits the
     new frame.
  10. If the sound flag is set: sound 10245 on channel 2, mode 0, at the
      player (distance 0, angle 0) (CODE 2 @8084).
  11. Fade in over 16 ticks (JT 199(1, 16)).
- **The same level, not 24** (CODE 2 @8146): fade out over 16 and
  black out the View; the load path (which on the same level skips JT
  15, JT 22, JT 156, JT 244 and JT 154: active creatures keep their
  routes and the swarm list keeps its entries; the JT 250 below marks
  the creatures dirty); JT 250 on the arrival cell (JT 160), with the
  guard still set by the JT 250 that took the change; draw (JT 134);
  JT 199(0, 0); blit; sound 10245 if the flag is set (@8242); fade in
  over 16. No message, no world-block save or read, no swarm clear.
  This is the path of the teleporters inside levels 20–23: 44 of their
  `level_change_list` entries, all type 2 or 3, lead to the level they
  are on, so stepping in plays 10240 (JT 250), arriving plays 10245,
  and nothing is posted. Level 24's one entry (type 3, to (14, 19))
  leads back into level 24 and takes the first path.

**Facing.** JT 80 always passes facing −1, so the load path takes the
facing from the arrival cell's open neighbours through A5 `-$1AFC`
(CODE 2 @9018; see the globals table): one open side faces it, two at
a corner face the diagonal between them, three face the middle one.
For none, two opposite and all four the table holds `$FFFF` and the
player keeps the facing they had when they stepped in. The neighbours
are read with no bounds test (CODE 2 @8854–@9010), but no arrival cell
is on the grid's edge: every level's border is void, every
`level_change_list` cell is in 1..30, and level 13 arrives on a carved
exit in row 1 or 30.

Checked by running the code: `tools/check_claims.py saved_games` makes a
new Saved Games file, then 400 random New Games, loads, reverts, saves,
deletes, repairs and level changes, and compares the whole file, the
live blocks and the order of every call. It also makes 17 reads and
writes fail in turn and compares the alert and where each command stops.
`small_rules` takes every `level_change_list`
entry.

---

## Player movement

Player step is applied in the VBL (CODE 1 @642 → @902 → @998),
~60/sec. 26-entry key table at A5 `-$1B98` (7064), 6 bytes each.

**When the step is tested.** The VBL task runs every tick. It calls
the key handler (CODE 1 @998) only when all of these hold:

- the running flag (device `+$E` (14)) is set;
- the mouse button is up, or held for steering (device `+$43` (67));
- fewer than 14 steps (7 with TURBO) wait in device `+$20` (32).

Each call first adds 1 to `+$20`. The key handler moves the VBL’s own
position (device `+$14` (20) / `+$18` (24)) and tests nothing.

The test is in the world tick. The main loop (CODE 2 @538) calls JT
248 once on each pass that got no event while the game runs, then
draws (JT 134). JT 248 (CODE 7 @9242) first calls JT 8. If fewer than
2 steps wait (1 with TURBO), JT 8 returns 0 and the tick does nothing,
step and test included. Otherwise JT 8 clears `+$20` and the tick calls
CODE 7 @9982 once:

1. The old point is player `+$56` (86). The new point is the VBL’s
   position (JT 4).
2. CODE 7 @11914 constrains the step from old to new.
3. The result goes to `+$56` and back to the VBL (JT 6).
4. JT 250 runs if the cell changed.

@9982 also copies the view heading (JT 5, glance included) to `+$5E`
(94) (`check_claims.py small_rules`).

So one test covers all the steps since the last tick, as a single move
from the old point to the end point: 2 to 14 steps walking, or 1 to 7
with TURBO. JT 134 draws from `+$56` and `+$5E`, so the picture moves
only on ticks. JT 8’s count is also the world’s clock. While the button
is held but not steering, or the game is not running, no steps are
counted and the world stands still.

Step sizes, world units per application:

| key | walk | TURBO |
|---|---|---|
| forward | 17 | 34 |
| backward | 12 | 24 |
| strafe (heading `± $80` (128)) | 12 | 24 |

The run speeds apply only while TURBO is on: A5 `-$1BCE` (7118)
(DATAINIT 0), toggled only by the typed code (CODE 3 @14394–@14402;
see **Typed codes**). There is no run key. TURBO also caps the VBL
accumulator at 7 instead of 14 and doubles JT 8’s delta before its
`>= 2` test, so it is a fire-rate cheat as well as a move-speed one
(see **Weapon fire**). A VBL that arrives while the accumulator is
full is lost, so a host that delivers VBLs in bursts runs the game
slower than 60 ticks a second. At 60 the AK-47’s w9 = 6 is 600 rounds
a minute, the real weapon’s rate.

**Correction:** 24 is **not** the walk step. 24 is backward and strafe
with TURBO.

Turn keys change facing by `±2`, or `±4` with TURBO, per VBL out
of 512. Two modifiers change what they do (CODE 1 @1070–@1606):

- **Shift (8): glance.** The turn keys move the glance offset
  `device+$1C` (28) by 8 per VBL, up to `±128` (90°). With no turn key
  it swings back by 8 per VBL. JT 5 adds it to the facing the view is
  drawn with; the player’s own facing does not change.
- **Command (64): strafe.** The turn keys step sideways instead, at
  facing `∓128` and speed 12 (24 with TURBO). Keys 512 and 1024 strafe
  without the modifier.

**One VBL’s keys (CODE 1 @998).** It reads the keys with `_GetKeys`. While steering (device
`+$43` (67)), @1618 then adds the keys of entries 2–5.

The 26 entries are then taken in table order. An entry acts when its
key is down and its action bit is not yet in a done mask. Acting adds
the bit, so of two keys with one action only the first counts. Each
action takes effect at once:

- **64 (Command)** sets a strafe flag. **8 (Shift)** sets glance and
  clears the strafe flag. They are entries 0 and 1, so with both held
  Shift wins.
- **16 / 32:** JT 145 at the facing as it is now, speed 17 / −12 (34 /
  −24 with TURBO). With both held, both calls are made.
- **2 / 4:**
  - With the strafe flag: JT 145 at facing −128 / +128 (wrapped),
    speed 12 (24), and 512 / 1024 goes into the done mask.
  - Else with glance: this VBL’s glance direction is set to left or
    right. The last one taken wins.
  - Else: the facing turns −2 / +2 (−4 / +4 with TURBO) at once,
    wrapped to 0–511.
- **512 / 1024** set the strafe flag, then act as 2 / 4.
- **128 / 256** set the fire / crystal latch (device `+$22` (34) /
  `+$23` (35)).

After the loop, the glance moves 8 in the chosen direction (left −8,
right +8), within ±128. With no direction chosen, it moves 8 toward 0.

So a turn key before a move key in the table turns that move (Left,
entry 4, before keypad 8, entry 6). One after it does not (Up, entry 2,
before Left).

Every move is its own JT 145 call with its own `>> 10`. Forward plus
back is 17 then −12, and Command with Left and Right strafes both
ways. `check_claims.py keys` runs @998 over 1,056 key states.

**Keys.** The table’s DATAINIT form is `(Mac key code, action bit)`.
@1618 reads entry `+0` as a byte index into the `_GetKeys` map and
`+5` as its mask. JT 1 converts the codes at startup (CODE 1
@152–@224): word `+0` becomes code >> 3, word `+4` the mask
1 << (code & 7).

| entries | keys (Mac key code) | actions |
|---|---|---|
| 0–1 | Command ($37), Shift ($38) | 64, 8 |
| 2–5 | Up ($7E), Down ($7D), Left ($7B), Right ($7C) | 16, 32, 2, 4 |
| 6–10 | keypad 8 ($5B), 5 ($57), 4 ($56), 6 ($58), 2 ($54) | 16, 32, 2, 4, 32 |
| 11–14 | P ($23), ; ($29), L ($25), ' ($27) | 16, 32, 2, 4 |
| 15–17 | Space ($31), Return ($24), keypad Enter ($4C) | 128 |
| 18–19 | Tab ($30), keypad * ($43) | 256 |
| 20–25 | keypad 7 ($59), keypad 9 ($5C), Z ($06), X ($07), [ ($21), ] ($1E) | 512, 1024, 512, 1024, 512, 1024 |

**Mouse steering (CODE 1 @1618).** In Mouse movement mode (Preferences
→ Movement; JT 11 copies preference `+$46` to the VBL device record,
A5 `-$1B9C` `+$42`), the VBL (@642) reads the button each tick. The
pointer is read only once per main-loop pass: JT 12 (@584) puts
`_GetMouse`, local to the view window, into device `+$46`. Pressing
the button inside the view window, but not in its bottom-right 16 × 16
grow-box corner, sets device `+$43`. Only the first VBL that finds the
button down tests the pointer (`+$45` keeps the last state, CODE 1
@718), so a press made outside and dragged in does not steer. It stays
set while the button is held. While it is set, @998 calls @1618, which
presses arrow keys from
the pointer `(h, v)` in window coordinates, with
`tw = portRect.right / 3` and `th = portRect.bottom / 3` (`divs.w`,
truncated):

- turn left if `h < tw`; turn right if `h > 2·tw`;
- forward if `v < th`, or if `tw < h < 2·tw` and `v < 2·th` (the
  centre square);
- back if `v ≥ 2·th`.

In the middle band the columns `h = tw` and `h = 2·tw` press nothing.
At 384 × 288 that is left h ≤ 127, right h ≥ 257, centre 129–255 ×
96–191, back v ≥ 192; at 272 × 204, left h ≤ 89, right h ≥ 181, centre
91–179 × 68–135, back v ≥ 136.

They combine, so the top-left corner is forward and turn left.
`tools/check_claims.py mouse_steering` matches 3,114 positions over
both view sizes, and `keys` runs the whole VBL task for 6,000 ticks with
the button, the pointer and the keyboard together. Keys held while
steering still count.

The pointer shows the zone. In Mouse mode JT 13 (CODE 1 @1832) sets
one of nine colour cursors, `crsr` 500–508 (500 + column + 3 × row:
column 2 if `h > 2·tw`, else 1 if `h > tw`, else 0, and the row
likewise from `v` and `th`; 504 is the centre), and the arrow while
the view is inactive, is not in front, or the pointer is outside it.
Its edges are one pixel off the keys' at `h = tw`, `v = th` and
`v = 2·th`.

JT 145 (CODE 4 @38): `delta = table[facing] * speed >> 10`, added to
`device+$14` (20) (X) and `+$18` (24) (Y). Tables are 512 words at
A5 `-$1A8E` (6798) (cosine, to X) / `-$1A92` (6802) (sine, to Y),
heap-filled by JT 147. Facing 0 walks east (+X); see Saved Games.

The player is a point. Doors, pillars and Sentinels stop it at the cell
edge, with no radius. Void cells keep it 409 away (below).

**Blocked cells (CODE 7 @11560).** Each step is first tested against
the cell it lands in. The cell blocks when JT 161 says so (a closed
door, or a pillar, nibble 7), or when an active Sentinel stands on it
(a trigger cell with `type_addl` `$88`–`$8B`). Bumping a Sentinel hits
it with class `$40` and no damage (@3768): each bump plays its pain
sound (10600), and one that starts pain flinches it and shows its
shield panel. A blocked step keeps the player in the old cell: on each
blocked axis the coordinate is set to that cell’s edge (cell offset 0
moving west or north, `$3FF` moving east or south), and the other axis
keeps its movement, so the player slides along. If the step stays in
the same column of cells y is stopped; else, if it stays in the same
row, x is (CODE 7 @11702–@11726). So a step that stays inside a blocked
cell (a door closing on the player) sends y to `$3FF`, whichever way it
goes. A diagonal step tries
the cell at (old x, new y) first. If it is open, only x is stopped. If
not, y is stopped, and x as well when (new x, old y) is blocked too.
These two tries use JT 161 alone (CODE 7 @11752, @11788), so only the
cell the step lands in can bump a Sentinel.
Then the void-face clamps below apply (@11914).

The bump puts the Sentinel into its hit reaction (slot state 3).
Bumping it again before that ends still stops the step, but shows no
new panel. `check_claims.py player_step` runs about 3,500 steps on levels
0, 7 and 16 against this description.

**Void keep-out (CODE 7 @11914).** Next comes the new point’s cell,
with offsets `x`, `y` (the low 10 bits, 0–1023).

The point is near:

- the west edge when `x < $199` (409), the east when `x > $266` (614);
- the north when `y < 409`, the south when `y > 614`.

Each near edge whose neighbour across it is void (nibble 0) sets that
offset to 409 (west, north) or 614 (east, south). If any edge did,
nothing more is done.

Otherwise the corner test applies. It needs the point to be near two
edges and the diagonal cell between them to be void. If the point is
strictly past that corner’s cut, it is moved square onto it:

| corner | moved when | new `x` | new `y` |
|---|---|---|---|
| north-west | `x + y < 409` | `(x − y + 409) / 2` | `(y − x + 409) / 2` |
| north-east | `x − y > $267` (615) | `(x + y + 615) / 2` | `(x + y − 615) / 2` |
| south-west | `y − x > 615` | `(x + y − 615) / 2` | `(x + y + 615) / 2` |
| south-east | `x + y > $667` (1639) | `(x − y + 1639) / 2` | `(y − x + 1639) / 2` |

Every dividend is positive, so `/ 2` is `>> 1`. The cell bits are
kept. Checked by running the code: `tools/check_claims.py keep_out`
tries 6,144 steps in 256 rings of cells and 2,250 points on the shipped
levels.

**Creature revert (CODE 7 @3242).** This is the last step. It is
gated on A5 `-$1BCA` (7114), which is DATAINIT 1 with no writer, so it
is always on.

Every active slot counts, whatever its state (player `+$216` (534)
count, 16-byte records at `+$218` (536)). A slot’s point is its
object’s: world `+$3D8` (984) + 16 × object index.

Let `d` be the JT 151 distance to that point. If any slot has both
`d(new) < $154` (340) and `d(new) < d(old)`, the whole old point
replaces the new one, with no sliding. JT 151 (CODE 4 @1362) is
`min + (max >> 1)` of `|dx|` and `|dy|`.

Door collision (JT 161, position `> $200` (512) or command `== 2`)
is under **Doors**.

**In play: a creature behind a door.** A sleeping creature joins the
active slots as soon as a frame draws its cell (JT 242, **Wake by
drawing**), so one seen through a doorway counts before it moves.
That explains the door-500 clip of September 2026. Door 0 on Ground
Floor, at (21, 6), was save-edited to command 0 and position 500, and
it stopped the player twice. Run with the game's code
(`check_claims.py door_500`, and `tools/door500_sim.py` for the live
ticks), the door is not what stops the player:

- With no creature awake (the save as loaded), the player walks
  through with the door at 0, 200, 350, 500 or 512, and stops at 513
  (JT 161), as the later save-edited retest found.
- One frame facing the door wakes the creatures in view: 4 with no
  light, 7 with the flashlight. Among them is a Ghoul (t0 19, object
  88) asleep at (23072, 6829) in (22, 6), just past the door. Standing
  still, it stops the player on the corridor's centre line at x 22726,
  200 past the door cell. On a line 102 nearer the Ghoul (y 6758) the
  stop is inside the door cell, at x 22522. The door's position (0,
  500 or 512) makes no difference.
- With the world tick running (JT 248), the woken creatures path to
  the player and come through the door, which is open to them at 512
  or less (JT 16). Six runs were made, with the door at 0, 500 or 512
  and the player walking at once or after 20 ticks. In four of them
  the first undone step was inside the door cell (x 22386–22488),
  held by the Ghoul. In the other two the Ghoul had moved aside, and a
  Zombie stopped the player one cell further on, at x 23304. The exact
  spot varies from run to run. With the door at 513, the door itself
  stops the player at x 21503.

So the player is held by creatures coming through the door, usually
in the doorway.
That is what the first attempt saw: the enemies could pass and the
player could not. In the second attempt the creatures were seen
through the opening but did not seem to move. Being drawn was enough
for them to count. The simulation does not reproduce them standing
still, though: it has them walking within a few ticks.

---

## Worn gear

All toggled by JT 214 (CODE 6 @2556) by catalog id:

| player | item | catalog id |
|---|---|---|
| `+$132` (306) | Infra-Red Goggles | 3 |
| `+$133` (307) | Digital Watch | 1 |
| `+$134` (308) | Red Cloak | 14 |
| `+$135` (309) | Flashlight | 2 |
| `+$136` (310) | Ruby Ring | 29 |
| `+$137` (311) | Amethyst Ring | 30 |

**Correction:** `+$134` was previously an unidentified dt modifier.
It is the Red Cloak. It doubles the adjusted delta `m` of JT 248 (doors, the swarm,
creatures, projectiles, the clock and the Sentinel panel) and selects the shorter rest quantum
(`$3138` (12600) rather than `$6270` (25200)). It does **not** scale
the player’s JT 145 step.

---

## Use effects (JT 214)

Use is JT 214 (CODE 6 @1534). It switches on the item’s catalog
`w1` class (CODE 6 @388 reads `-$14D4(A5) + id*16`, i.e. catalog
`+2`). Returns are message codes; `-$14` means “used up”.

| class | items | Use |
|---:|---|---|
| 0, 1 | containers, keys, treasure, junk, magazines, Notes | nothing |
| 2 | potions 18–21, Easter Egg 24 | effect below, then the item is used up |
| 3 | weapons 45–50 | ready / unready (`+$198`); the old weapon is put away |
| 4 | crystals 64–70 | ready / unready (`+$192`); charge `+$194` reset to 0 |
| 5 | Map 0, Ornate Glass Vial 12, Nuclear Device 16, Radio Beacon 17, Alien Pipes 33 | below; the Vial has no case and does nothing |
| 6–8 | worn items | toggle state bit 0 and the flag in **Worn gear**; Gas Mask (4) and Diamond Necklace (31) have no flag here |

Classes 3 and 4 toggle state bit 0 of the item and of the one put
away, and post STR# 2015[0] “ ready.” or [1] “ put away.” for each
(CODE 6 @6486). Readying refuses an item inside a container with code
5 (STR# 1000[5]; CODE 6 @2116, @2310), and a weapon for which JT 225
finds no magazine with code 6 (STR# 1000[6]; @2330). The knife passes:
JT 225 gives it 0. Classes 6–8 refuse with code 5 in the same way when
switched on (CODE 6 @2534–@2540). Putting away and switching off are
never refused. Both codes show in ALRT 2000; JT 259 (the weapon
hotkeys) drops them silently, acting only on −19. It finds only guns at
the top level of the inventory, never one in a bag. Classes 0 and 1
return code 3.

Readying a weapon whose row is open first closes it (JT 98, CODE 6
@2430–@2466), and opening the readied weapon's row puts the weapon
away (JT 213, CODE 6 @1372–@1396), so the readied weapon's row is
always closed and its magazine hidden.

Checked by running the code: `tools/check_claims.py inventory` makes
2,843 uses, openings and moves on 240 random inventories and compares
every record, flag, message and sound; `player_fire` does the same for
the hotkeys.

Class 2 (each plays sound `$2936` and posts STR# 2005[n]):

| id | item | effect | 2005 |
|---:|---|---|---|
| 18 | Clear Blue Potion | Not poisoned: heal by max HP (JT 236). Poisoned: clear `+$13E`, heal 0 | [1] “Mmmm… That was good.” |
| 19 | Bubbling Red Potion | `+$13A += $1C20` (7200, two minutes; 16 bits, CODE 6 @1830) | [2] “You feel extremely lightheaded” |
| 20 | Thick Brown Potion | poison: `+$13E = 300` | [3] “Yuk! That tasted awful!” |
| 21 | Pale Violet Potion | damage shield: `+$140 += $1C20` (7200; 16 bits, CODE 6 @1960: past 32767 it wraps negative and the next pulse clears it, so a fifth potion on four ends the shield) | [4] “You quickly lose all sensation in your skin.” |
| 24 | Easter Egg | warp to level 24 (below) | — |

The Easter Egg sets player `+$1A8 = 0`, turns the player’s cell into
a nibble-3 level change with `type_addl` 0, overwrites the live
level record’s `level_change_list[0]` with `{2, 24, 14, 19}` (type
SecretDownward, level 24, x 14, y 19) and calls CODE 6 @7820 to
change level. It lands on level 24’s arrival cell and restarts its
waves. The overwrite is in the live record only.

Class 5:

- **Map (0):** JT 88 (Check Map).
- **Nuclear Device (16):** state bit 0 clear → JT 85 (CODE 2 @11054)
  asks for the arming code and delay. If it returns true (CODE 6
  @2932), JT 157 puts a bare object at the player's own point (player
  `+$56`) with the item's sprite descriptor (JT 211, `$C019`) and
  flags 7, and CODE 6 @6354 unlinks the record and frees it; JT 214
  returns −20. This is not JT 215: no t1 or t2 entry, no placement
  tries, no score, no message, so neither auto-pickup nor Search ever
  offers the device again. JT 157's result is not checked: with the
  object table full the device is simply gone, still armed. Bit 0 set
  → STR# 1002[13] (“Once the Nuclear Device has been armed, the
  countdown cannot be stopped…”), but nothing sets bit 0 on this item
  (class 5 Use writes no state, and JT 168 makes the only device with
  state 0), so [13] is never shown. See **Level 24 and the endgame**.
- **Radio Beacon (17):** always STR# 1002[14] (“…it wouldn’t do any
  good because you’re inside or underground. Wait until you exit
  the pyramid.”). Carrying it matters only at the escape.
- **Alien Pipes (33):** sound `$280A`. If the player stands in a
  nibble-4 cell with `type_addl` 130, door commands (0, 1) and
  (1, 1) open doors 0 and 1. Every use then wakes creatures within
  8 cells (JT 245, radius `$2000`, flag 1).

JT 91 (CODE 2 @12386) is the alert used here: STR# 1002[n] through
`_ParamText`, then `_Alert` 2005 (or 2006 when its flag is set);
it returns true for item 1.

## Timed hazards

Player-record timers and counters, with the routine that runs
them. “Pulse” is the timed-effects routine CODE 7 @12696 (raw tick
delta; on rest, the rest quantum with flag 1). “Clock” is CODE 7
@13138, which gets JT 248’s adjusted delta: doubled with the Red
Cloak, halved with `+$13A` set, unchanged with both (see **Worn
gear**).

The clock (CODE 7 @13138, adjusted delta m) takes these steps in
order. None returns early, so all of them can run on one tick:

1. `+$06` += m. The god: at ≥ `$1B30F00`, sound `$29A4` and JT 237
   deals the player’s HP (cause `$19`) (CODE 7 @13170).
2. The bomb: if `+$1A2` and `+$06` > `+$1A4`, sound `$29D6` and death
   (cause `$18`) (CODE 7 @13242). A second JT 237 on a dead player
   does nothing, so when both kill on one tick the god's cause stands.
3. Trigger 23's door timer (CODE 7 @13298): if `+$1AE` ≠ 0 it loses m;
   at ≤ 0, JT 253(4, 1) and JT 253(5, 1) run and `+$1AE` and `+$1AA`
   are cleared.
4. The watch redraw (JT 113) when `+$06` − A5 `-$8E4` ≥ 3600.
5. The shake: `+$13C` and A5 `-$8E6` (see **The shake**).
6. The swarm, last: `+$142` and A5 `-$8E8`, with level 9's flashlight
   test (see the `+$142` row).

| field | set by | runs in | effect |
|---|---|---|---|
| `+$139` (byte) | carrying the Alien Gemstone outside a closed Lead Box; recomputed by JT 212, 213, 215, 216 (move, open/close, drop, pickup) | pulse | A5 `-$8EA` counts down from 10; at 0, JT 237 deals 1 (cause `$11`). Rest refused, STR# 1002[11] |
| `+$13A` | Bubbling Red Potion | pulse; cleared on rest | while set, JT 248 halves `m`, the delta for doors, the swarm, creatures, projectiles, the clock and the Sentinel panel, rounding down (with the Red Cloak the two cancel) |
| `+$13E` | Thick Brown Potion; a hit of class 4 (JT 237) | pulse | each time it counts down to 0, reset to 300 and JT 237 deals 1 (cause `$13`). Only the Clear Blue Potion clears it; despite STR# 1002[3] (“…or wait for the poison to wear off”), nothing else does. Rest refused, STR# 1002[3] |
| `+$140` | Pale Violet Potion | pulse; cleared on rest | JT 237: while nonzero, every hit but class −1 (class 1 too) costs `+$140 −= amount × 60` (16 bits, no clamp) instead of HP, and leaves the cause, poison and damage taken alone. A sound the caller passed becomes `$2972` (CODE 6 @8814); a hit with none stays silent. It flashes type 4, amount 2; class 1 still shakes. Driven below 0 it still shields until the pulse clears it |
| `+$142` | trigger cases 18–21 (+3); on level 9 with the flashlight on, 1 in 4 per step (+1) | CODE 7 @13138 | the clock's last step, only while `+$142` ≠ 0: A5 `-$8E8` −= m. At ≤ 0 it is set to 30, the excess lost; then on level 9 with the flashlight off `+$142` = 0; then one JT 150 number r, and if `(r >> 8) & 7 < +$142`, JT 25 (CODE 1 @5574) plays a bite sound panned left or right at random and deals damage, kind 0 on level 9 and kind 1 elsewhere. Between these checks nothing tests the flashlight. `-$8E8` is 30 at launch and is never reset or saved, so a new swarm resumes the count where the last stopped. With `+$142` = 0 nothing runs and nothing is drawn. Cleared by a violet pod (CODE 7 @14860) and on a change to another level unless it is 16 or 17 (JT 80, CODE 2 @8012; see **Changing level**). Rest refused, STR# 1002[12] (“strange creatures flying around your head”) |
| `+$144` | Cedar Box moves and autoload | pulse | clone, see **Cedar Box** |
| `+$194` | the readied crystal's charge; 0 on ready (JT 214), on discharge (CODE 7 @16002) and on rest (JT 231) | pulse, not on rest | grows by the raw delta (halved by the Amethyst Ring, doubled by the Ruby Ring) up to the crystal's word 2; below |
| `+$1AA` (long) | trigger 23 (`$69780`, 432000) | pulse | at 0, JT 237 deals the player’s HP (cause `$12`): death |
| `+$1AE` (long) | trigger 23 (`$9E340`, 648000) | clock | at 0, door commands (4, 1) and (5, 1) open doors 4 and 5, and both `+$1AA` and `+$1AE` are cleared |
| `+$06` (long) | game clock | clock | past `$1B30EFF` (28,511,999 ticks, 132 h): sound `$29A4`, JT 237 deals the player’s HP (cause `$19`). See **Level 24 and the endgame** |
| `+$1A4` (long) | bomb detonation time, if `+$1A2` | clock | clock past it: sound `$29D6`, death (cause `$18`) |

**Trigger 23 (L18).** `+$1AA` counts raw ticks; `+$1AE` counts the
clock’s adjusted ticks. Without the Red Cloak the two-hour death timer
runs out before the three-hour door timer. With the Red Cloak (and no
potion) `+$1AE` runs at double rate and the doors reopen at 1.5 hours,
first. Nothing else clears `+$1AA`. JT 253 acts on doors 4 and 5 of
whatever level is loaded when `+$1AE` runs out, and plays the open
sound for each door at `$400`. The world tick runs the clock (its step
11) before the pulse (step 12), so when both timers run out on one
tick the doors open and `+$1AA` is cleared before the pulse would
kill; a rest step runs the pulse first (JT 249, CODE 7 @9610), and
there the death comes first. `check_claims.py door_timer` runs JT 248
and JT 249 on both cases. Without the Red Cloak the death timer always
runs out first: it starts 216,000 ticks shorter and both lose the same
delta, in play and at rest. With the cloak worn throughout, the doors
always open first. So both timers run out together only when the cloak
goes on or off during the countdown. In play the window is one tick;
in a rest step it is the whole step (25,200 ticks on the clock).

Checked by running the code: `tools/check_claims.py clock` runs CODE 7
@13138 for 10,000 ticks (the deadline, the bomb, the shake, the swarm
and the doors), all of JT 248 in order for 600, 300 rest steps, and both
potions' timers.

### The timed-effects pulse (CODE 7 @12696)

`pulse(delta, rest)`: `delta` is a long, `rest` a byte flag. The world
tick calls it last with the raw delta `n` and flag 0 (JT 248 step 12),
so neither the Red Cloak nor the Bubbling Red Potion changes it, but
TURBO's doubled `n` does. A rest step (JT 249) calls it with flag 1
and 12,600 with the Red Cloak, else 25,200. The word timers subtract
the delta's low word. In this order:

1. **Alien Gemstone.** If `+$139`: A5 `-$8EA` −= delta; at ≤ 0, JT 237
   deals 1 (cause `$11`) and `-$8EA` = 10. `-$8EA` is 10 at launch and
   is neither saved nor reset: a new game, a load and Revert continue
   its count, which also holds while the gemstone is boxed.
2. **Bubbling Red Potion.** If `+$13A` ≠ 0: −= delta; it becomes 0 if it
   went below 0, or at once on a rest.
3. **Pale Violet Potion.** `+$140`, the same.
4. **Trigger 23's death timer.** If the long `+$1AA` ≠ 0: −= delta; at
   ≤ 0, JT 237 deals the player's HP (cause `$12`). It is not cleared,
   so this repeats on every later pulse.
5. **Poison.** If `+$13E` ≠ 0: −= delta; at ≤ 0, `+$13E` = 300 and JT
   237 deals 1 (cause `$13`).
6. **Crystal charge** (CODE 7 @12926–@13036). Only with a crystal
   readied (`+$192` ≠ −1) and not on a rest. The crystal is the
   inventory record at player `+$33C + 8 × +$192`; its word 2 (`+4`) is
   the full charge. If `+$194` < word 2 (signed words):
   - `c` = delta's low word; with the Amethyst Ring (`+$137`) `c >>= 1`
     (arithmetic); then with the Ruby Ring (`+$136`) `c <<= 1`. With
     both, an odd delta loses one.
   - `+$194 += c`. If `+$194` ≥ word 2, it is set to word 2 and JT 105
     redraws the crystal name (no longer grey).
   - JT 108(0) redraws the Power bar.

   A full crystal is skipped entirely: no add, no redraw. The charge
   never passes word 2, so CODE 7 @16002's test for equality holds
   once it is full. At 60 ticks a second a crystal fills in word 2
   ticks; the Amethyst Ring doubles that, the Ruby Ring halves it.
7. **Rest heal.** Only on a rest, and only if HP `+$60` ≠ 0: JT 236
   heals `((max HP + 3) / 6) × delta / 25200`, each division a
   truncating 32-bit signed divide (CODE 7 @13052–@13082). That is a
   sixth of max HP, rounded, per rest step, or half of it (rounded
   down) with the Red Cloak's 12,600.
8. **Cedar Box.** If `+$144` ≠ 0: −= delta; at ≤ 0, or at once on a
   rest, `+$144` = 0 and JT 227 (see **Cedar Box**).

Nothing else in the pulse looks at the flag. The rest refusals keep
blocks 1 and 5 from running on a rest in practice.

The three hits (blocks 1, 4 and 5; CODE 7 @12746, @12866, @12918) are
JT 237 with class −1 and sound −1: no hurt sound, no flash unless the
hit kills, and the Pale Violet shield does not take them.

`check_claims.py pulse` runs blocks 1, 5, 6 and 7 and the rest step
that calls them. Ticks to fill each crystal, plain / Ruby Ring /
Amethyst Ring, at 2 ticks a pulse: Blue, Orange and Violet 60 / 30 /
120, Yellow 300 / 150 / 600, Green 360 / 180 / 720, Black 10 / 6 / 20.
In 1,800 ticks poison takes 5 HP and the Alien Gemstone about 155.

## Rest

Actions > Rest (Command-R, the MenuSelect dispatcher at CODE 2 @1622),
the Messages window's REST button (CODE 3 @10176, part 1) and the R
key with the View in front (CODE 3 @14520; see **Typed codes**) all
call JT 231.

**JT 231 (CODE 6 @7620).**

1. `n` = −1. Then, in this order, each test that holds overwrites `n`:
   `+$139` (gemstone) 11; `+$2D8` ≠ 0 (creature projectiles in
   flight) 1; `+$142` ≠ 0 (the swarm) 12; `+$13E` ≠ 0 (poison) 3. So
   the last one wins: poison, then the swarm, then projectiles, then
   the gemstone.
   If `n` ≠ −1: JT 91(0, n) shows STR# 1002[n] in ALRT 2005, and Rest
   ends.
2. If HP `+$60` equals max HP `+$62`: JT 91(1, 2) asks STR# 1002[2]
   in ALRT 2006; Rest ends unless it returns true (item 1).
3. `+$194` = 0, so a readied crystal loses its charge; JT 108(0)
   redraws the Power bar and JT 105 the crystal name; then JT 84.

`check_claims.py small_rules` runs JT 231 in all 64 combinations of
these.

**JT 84 (CODE 2 @10846).**

1. Fade out over 16 ticks (JT 199(0, 16)), black out the View (JT
   135), restore the palette at once (JT 199(1, 0)), JT 137(0).
2. Copy A5 `-$6E6` (`$CCCC`, `$CCCC`, `$FFFF`) over the colour at `+$78`
   of `ppat` 128 (it already holds that value), then `_GetPixPat(128)`.
3. The rest state, a local record passed as the dialog's refCon: `+0`
   phase (word, 0), `+2` last-step tick, `+6` last-animation tick
   (both `TickCount` now), `+$A` the PixPat.
4. DLOG 2000 through JT 290, `_ShowWindow`, JT 187(1).
5. `_ModalDialog` with the filter CODE 2 @15980 until the item hit is 2.
6. JT 187(0), `_DisposeDialog`, JT 137(1), draw a frame (JT 134), blit
   (JT 132).

DLOG 2000 is 388 × 100. DITL 2000, rects as (l, t, r, b): item 1 a
disabled user item, (14, 73, 277, 84), 263 × 11; item 2 the **Stop**
button, (309, 69, 376, 89); item 3 static text, (12, 31, 367, 65),
that says the player will wake if attacked. The dialog banner (see
**Dialogs and alerts**) covers the top 26 rows.

**The filter (CODE 2 @15980)** runs on every event, null events
included, with the dialog as the port:

1. **Animate.** If `TickCount − +6` > 6: phase += 1, and `+6` =
   `TickCount − (JT 150 & 7)`. Each step draws one global random number
   (CODE 2 @16036).
2. **Draw the bar.** `p` = phase & 15. `_SetOrigin(p, 0)`; item 1's rect
   moved right by `p`, so it stays in place on screen; `_FrameRect`
   (black, 1 pixel); `_PenPixPat` with the PixPat; the rect inset by 1;
   `_PaintRect`; `_SetOrigin(0, 0)`; `_PenPat(black)`.
   `ppat` 128 is 16 × 16 at 1 bit: colour 0 is (`$CCCC`, `$CCCC`,
   `$FFFF`), pale blue, colour 1 is (`$4444`, `$4444`, `$4444`), dark
   grey. Row `r` is dark in the columns `c` with `(c − r) mod 16 < 8`:
   diagonal stripes, 8 dark and 8 pale. QuickDraw lines a pattern up
   with the port's local coordinates, so the pixel at window `(x, y)`
   shows row `y mod 16`, column `(x + p) mod 16`: the stripes move one
   pixel left per step and repeat every 16 steps (the direction comes
   from QuickDraw's rule, not from the game's code; **PLAYTEST**).
3. **Rest step.** If `TickCount − +2` > 60: JT 249. If it returns true,
   the item hit is 2 and the filter returns true: the rest ends, and
   the standard filter is not called. Otherwise `+2` = `TickCount`, so
   the next step comes at least 61 ticks after this one ended.
4. Everything else goes to the standard filter (JT 286). Item 1 is
   not a button, so Return and Enter press item 2, Stop; so do
   Command-period, and S or Command-S (Stop's first letter; the dialog
   has no text field). A click does nothing but on Stop.

**One rest step, JT 249 (CODE 7 @9428).**

1. Wake creatures within `$2000` of the player (JT 245, CODE 7 @3578,
   flag 0).
2. `r` = JT 150; the respawn roll (CODE 7 @14300) with
   `(r ^ (r >> 8)) & $FF`, the low byte XOR the high byte, and flag 1.
3. 420 sub-steps (a counter from 0 by 60 while below 25,200). Each:
   note HP; `door_tick`, `creature_tick` and
   `step_creature_projectiles` (CODE 7 @15230, @1188, @354), each with
   delta 4; if HP is now below the note, return true at once. Nothing
   below runs then.
4. Player `+$12E` (long) += 25,200. Nothing reads it: it is the total
   time spent resting, kept in the save (file `+0x0822`).
5. Note HP. The pulse with flag 1 and 12,600 with the Red Cloak
   (`+$134`), else 25,200.
6. `clock_tick` (CODE 7 @13138) with 25,200, whatever is worn: the game
   clock `+$06` moves 7 minutes a step, the watch redraws, and the
   132-hour and bomb deaths and `+$1AE` run as in play.
7. Return true if HP changed in 5–6 and is now max HP, or if it fell;
   else false.

So a rest ends on Stop (or its keys), on a hit during the sub-steps,
when a heal reaches max HP, or when the pulse or the clock costs HP
(trigger 23's timer, the 132-hour limit, the bomb). Started at full
HP after STR# 1002[2], it runs until Stop or a hit. The world tick
does not run during a rest: no player step, fire, crystal charge or
discharge, swarm (JT 23), Sentinel panel, sound pitch or JT 250.

---

## Global RNG

JT 150 (CODE 4 @1304) is a 16-bit Galois LFSR, taps `$B400` (46080),
seed at A5 `-$1A98` (6808), seeded from Mac low-memory Time (`$20C`
(524)) via JT 149 (0 becomes 1). Each call shifts the state right one
bit (`lsr.w`) and XORs `$B400` when the bit shifted out was 1, stores
it, and returns the new state, 0–65535, with the high word of `d0`
clear (CODE 4 @1304–@1354). The seeding happens at start-up inside the
copy-protection routine (CODE 2 @4230, `time()` from CODE 14 @1482,
seconds since 1904), before the patched branch, so it still runs.
Different every play. The C library’s `rand` (JT 339, the ANSI
`× 1103515245 + 12345` generator, seed at A5 `-$1C4`) is separate and
used only by the VBL checksum’s set-up. Nothing needs to reproduce the
sequence. QuickDraw's `_Random`, used only for sound variants (CODE 2
@19616) and corpse lines (CODE 2 @18346), is separate too. The game
never sets its `randSeed` (A5 `-$4E2`; InitGraf is given `-$464`, CODE
2 @2192), so it starts from InitGraf's seed at every launch (Toolbox
behaviour).

## Writer-less DATAINIT tables

Three A5 locations are filled only by Think C `_DATAINIT` (JT 305;
see **Think C initialised-data image**) and have **no writer** in
any CODE segment. They are not runtime state. A port should
hardcode the reachable path, not allocate them as mutable globals.

| A5 | size | DATAINIT | Writers | Reachable path | Port |
|---|---|---|---|---|---|
| `-$1BCA` (7114) | byte | 1 | none | Branches are **LIVE**: creature proximity revert CODE 7 @3242, JT 242 draw wake CODE 7 @190, JT 130 light radius CODE 3 @14134, JT 134 goggles flag and object mask CODE 3 @14964 | Hardcode 1; **implement** those branches |
| `-$1BCC` (7116) | byte | 0 | none | Its branches are **UNREACHABLE**: `view+$14` (20) = 5; CODE 1 @940, which would keep the VBL running after a failed integrity check (itself bypassed); and CODE 4 @4348 (`4A2D E434`), which would put the Violet Crystal back on every Labyrinth load | Hardcode 0; do not implement that branch. `view+$14` is 7 / 5 / 3 from JT 239 only |
| `-$17F6` (6134) | 16 words | the CODE 5 @4742 dither pattern (see Floors and ceilings) | none (one read: `lea.l -$17f6(a5)` @4750) | Always the DATAINIT table | Hardcode the 16 words; do not generate them |

`-$17A0` (6048) is DATAINIT 1 but **has** writers (CODE 5 @6382, @11586).
It does not belong on this list.

## Bomb Code (closed)

`reference/saves/BombCode.bin` == `BombCode_1995.bin` ==
`data/hfs/Pathways_1995/Bomb Code`: **321 bytes, 0 diffs**.
Mac Roman text: the briefing, with arming code **2870334** and a
1400 Friday deadline. Static game content, not per-playthrough state.

**The game does not accept that code.** It accepts only **6580334**, a
Pascal string at CODE 2 @11598 that JT 85 compares with the typed text
through JT 68 (`IUCompString`, @11344). It weighs case and accents, so
only those seven digits, with nothing before or after, match. A dead
teammate (`scri` 151) tells the player the first three digits were
changed from 287 to 658, and the old code gets STR# 1002[10]: “Sorry,
the code you have entered is incorrect. The rest of your team must
have changed it since your briefing last week.” The string is covered
by the `scri` 156 checksum, which matches CODE 2 once the
copy-protection branch is restored, so the shipped game held 6580334
too.

## Level 24 and the endgame

Read from the code and the shipped data; none of it has been played
through in game for this project.

### The Nuclear Device

- **Where it comes from.** Trigger 22, a once-per-game cell at L17
  (29,11): JT 168 (CODE 4 @5570) creates item 16 on that cell and
  posts STR# 2005[8] “You see the Nuclear Device.”
  The pickup has already run for that step, so the device stays on the
  floor until the player enters the cell again or uses Search (see
  **Pickup, drop and Search**; `check_claims.py items`).
- **Arming.** Use (JT 214, class 5) calls JT 85 (CODE 2 @11054). It
  refuses unless player `+$54` (the current level) is 24 (`cmpi`
  `$18`), with JT 91 showing STR# 1002[8] (“Your mission is to arm the
  bomb as low in the catacombs as possible…”). On level 24 it opens
  DLOG 2003 for the code and a delay. The delay is accepted only in
  0..48 (`local < $31`). The code must be **6580334** (see **Bomb
  Code**); a wrong one shows STR# 1002[10] (@11506). A delay that is
  not a number (`sscanf "%d"`) or is outside 0–48 shows [9] (@11474).
  After either alert the offending field is selected again. On
  success: player `+$1A2 = 1` (armed) and
  `+$1A4 = +$06 + delay × $34BC0` (216000 ticks, one hour). JT 214
  then leaves the device on the floor as scenery (see **Use effects
  (JT 214)**).
- **The dialog.** DLOG 2003's items are DITL 2006 (DITL 2003 is ALRT
  2000's): 1 **Arm**, 2 **Cancel**, 3 the code field (beside 5
  “Authentication Code”), 4 the delay field (beside 6 “Detonation In”
  and 7 “Hours”), 8 the instructions; 5–8 are disabled. Before each
  `_ModalDialog` (filter JT 286) JT 85 lights Arm (JT 288, hilite 0)
  if items 3 and 4 both hold text, else dims it (255); it opens
  dimmed. A hit on 3 or 4 does nothing more. Cancel closes the dialog
  and JT 85 returns 0. Arm checks item 3 and reads item 4 only when
  the code is right (CODE 2 @11350), so with both wrong only [10]
  shows; after a failed check the alert shows, that field's text is
  selected (`_SelIText` 0 to `$7FFF`) and the dialog stays. On success
  it closes and returns 1, and only then does JT 214 drop the device
  (CODE 6 @2932). Return, Enter and Command-A press Arm only while it
  is lit; Command-period and Command-C press Cancel (CODE 2
  @11102–@11580).
- **Detonation in the pyramid.** CODE 7 @13138 (the clock): once the
  clock `+$06` passes `+$1A4` with the bomb armed, sound `$29D6` and
  JT 237 deals the player’s HP (cause `$18`).
- **The god wakes.** The same routine kills the player once `+$06`
  passes `$1B30EFF` (28,511,999 ticks; 132 hours, 5.5 days): sound
  `$29A4`, cause `$19`.
  Both tests are on signed longs, god first: `+$06 >= $1B30F00`
  (CODE 7 @13170) and, when armed, `+$06 > +$1A4` (CODE 7 @13242).
  At exactly `+$1A4` the pyramid has not blown yet, but reaching
  the exit then is already too late.
  Neither test is switched off once it has killed, and each plays its
  sound before JT 237, which ignores a dead player. The world ticks on
  through the death fade (see **Death and Revert**), so every one of
  those ticks plays the sound again: channel 2, mode 0, the same
  loudness, so it cuts off the one playing and the sound stutters. The
  death alert then deactivates the View, whose JT 94 silences it (see
  **Leaving the View window**).

### Escape and the six endings

Trigger 24 (L0 (16,24), the Ground Floor exit) sets player `+$52`;
JT 72 (CODE 2 @4) then runs CODE 2 @6106:

1. Bomb not armed (`+$1A2 == 0`): ending 0, `+$52` cleared.
2. Armed: add the time to reach safety to `+$06` — `72000` (20
   minutes) if JT 224 finds the Radio Beacon (id 17) in the
   inventory (flag 0, so inside containers too; its state is not
   tested), else `$1A5E00` (1,728,000; 8 hours) on foot.
3. If the clock is now below `+$1A4` (CODE 2 @6226, signed; equal
   counts as too late), it is set to `+$1A4`. If that is below
   `$1B30F00`, the tick the god wakes (CODE 2 @6242): ending 5
   (beacon) or 3 (on foot), won. Otherwise ending 1, `+$52` cleared.
4. Otherwise HP (`+$60`) is cleared directly, without JT 237:
   ending 4 (beacon) or 2 (on foot).

The text is STR# 1004[n] through `_ParamText`, shown in ALRT 2009
(`$7D9`) through JT 289 (CODE 2 @6364):

| n | outcome |
|---:|---|
| 0 | escaped, forgot to arm the bomb; world destroyed |
| 1 | bomb set to detonate after the god awoke |
| 2 | no beacon; the bomb goes off before you get clear on foot; you die, the world is saved |
| 3 | no beacon; eight hours on foot; won |
| 4 | the bomb goes off before the extraction team can carry you clear; you die |
| 5 | picked up on schedule; the bomb buries the dreaming god; won |

The alert's button is not tested. Every ending then closes the game;
play never continues and nothing is saved:

- Endings 3 and 5: the winning sequence (JT 143), which closes the
  game itself and ends with the statistics.
- Endings 0, 1, 2 and 4: the statistics (JT 87, CODE 2 @6420), then
  the last-save tick A5 `-$1BDE` = now and CODE 2 @3906(0).

Because `-$1BDE` is set first, closing never shows ALRT 1001. The death
alert never follows endings 2 and 4: the main loop shows it only
while a game is open (`-$1BC8`). Last, JT 139 opens the Saved Games
screen (CODE 2 @6442). The slot keeps its last save.

### Death and Revert

When HP reaches 0 the main loop (JT 72) keeps running until no screen
effect is left (JT 201: the death fade and any shake), then calls
CODE 2 @5832:

1. JT 205 puts the clean palette back; STR# 1003[player `+$64`], the
   cause, goes into `^0` (`_ParamText`).
2. ALRT 2003 (DITL 2010), with JT 137 switching to the true palette
   around it: **Restore** or **OK**.
3. **Restore** runs Revert (CODE 2 @6976); **OK** calls @3906(0),
   which closes the game (A5 `-$1BC8` = 0) without the save prompt,
   since HP is 0.

Until the alert each pass is an ordinary one. JT 248 runs in full, and
nothing in it but JT 237 tests HP. So the dead player can still move,
fire, pick up and take triggers (even a level change), creatures act
and the clock runs, for the second or so the fade takes. If the game
is paused while HP is 0, the alert comes at once (CODE 2 @106).

**Revert (CODE 2 @6976)**, also on the File menu (@1622): set the
current level to −1, read the player record back from its slot in
`Saved Games` (@9788), then that level’s world block (@10066), and run
the load path at the saved position and facing (@8546). It posts STR#
2005[19] “Reverting to “%P”.” A read error is fatal (ALRT 128). The
slot is player `+$04`. New Game sets it and writes the slot at once,
so a game never saved reverts to its start.

**Closing a live game (@3906(0))** first shows ALRT 1001, “Close “^0”
without saving?” (`^0` the name of slot player `+$04`). It does so
when HP (`+$60`) is not 0 and at least 120 ticks have passed since A5
`-$1BDE` (TickCount − `-$1BDE` ≥ 120, unsigned). Only a Save that
succeeds and the endings set `-$1BDE` (CODE 2 @1848, @6428, CODE 3
@24422); Revert, New Game and Begin leave it, so closing just after a
Revert still asks. The answers are **No** (item 1, the default:
Return, Enter, Command-period, N) and **Yes** (item 3, Y). No returns
at once and the game stays open. Nothing is ever saved here. Otherwise
it disposes of the game, updates menus 131 and 132, and clears
`-$1BC8`. File > Close (CODE 2 @1914) and File > Quit (CODE 2 @1996)
both start with it and stop if the game is still open, so No also
cancels a Quit. Then Close opens the Saved Games screen (JT 139); Quit
closes that screen if it is in front (JT 140) and exits (JT 28).

### Level 24: the arena

Level 24 (“Ok, Who Else Wants Some?”) is a wave arena. Its one
authored creature is type 14 (`monster_list[0]`, frequency 0;
STR# 2001 “Stalker”, the hint book’s “demon”), immune to everything
(`+$08 = $FFFF`). Its exits (`level_change_list`): [0] → L24 (14,19),
itself; [1] → L18 (2,2). The arrival from L23, and the Easter Egg,
is (14,19).

The load path (CODE 2 @8546) handles level 24 specially:

- It runs again even when the destination is the current level
  (`param != current || param == 24`).
- `+$1A8` counts entries. Above 11 it resets to 0; JT 165 (CODE 4
  @4386) sets `monster_list[1]` to wave `+$1A8`’s type, frequency
  `$100`. After the common load steps, JT 166 (@4428) places the wave,
  `+$1A8 += 1`, and JT 167 (@4582) with 0 makes cell (14,13) a plain
  floor (type 1).
- JT 166 walks y 14..19, x 12..16 (x fastest), placing one creature of
  the wave’s type at each cell centre with JT 241, asleep, until the
  count is spent. (14,16) gets none but still spends one, so a count of
  13 or more places one fewer: 19 → 18, 14 → 13, 10 → 10. A refusal by
  JT 241 is not checked. No random draws.
- Every level load also calls JT 246 with 1, re-arming type 14’s
  full immunity (`$FFFF`).

Waves are 12 × `{u16 type, u16 count}` at A5 `-$1862`:

| wave | type | count | | wave | type | count |
|---:|---|---:|---|---:|---|---:|
| 0 | Headless | 19 | | 6 | Invisible Wraith | 19 |
| 1 | Zombie | 19 | | 7 | Shocking Sphere | 19 |
| 2 | Phantasm | 14 | | 8 | Skitter | 19 |
| 3 | Ghoul | 19 | | 9 | Ghast | 10 |
| 4 | Nightmare | 19 | | 10 | Venemous Skitter | 19 |
| 5 | Ooze | 19 | | 11 | Greater Nightmare | 14 |

When CODE 7 @8280 removes a dead creature on level 24 and the level's
creature list (world `+$0`: all living creatures, asleep or awake,
type 14 included) then holds one or none:

- Waves 1–11 (`+$1A8 != 12`): JT 167 with 1 turns (14,13) into a
  level-change cell to exit 0, plays `$29B8` there, and clears
  `+$140` and `+$13A`. Re-entering spawns the next wave. Because
  type 14 cannot die, this happens when only it is left. Rest adds to
  the list: on level 24 every rest step tries to spawn a wave creature
  2 cells out (slot 1, frequency `$100` (256)), so resting prolongs
  the wave.
- Wave 12 (`+$1A8 == 12`), one left: JT 246 with 0 writes `$FF3F`,
  clearing the gun classes `$40` / `$80` from type 14’s immunity.
- Wave 12, none left: JT 167 opens (14,13) to exit 1 (L18), and if
  the last death was type 14, JT 168 creates item 32 (the Alien
  Gemstone) at (14,16).

The Alien Gemstone opens the trigger-141 door (proximity, player
`+$139`). On the Ground Floor that door guards the exit; the user
has seen Ghouls behind it that are only reachable at the end of the
game.

**After the twelfth wave** (`+$1A8 == 12`, until level 24 is entered
again and the count resets), every load of a level other than 13
forces `monster_list` slot 0’s frequency to 15
when any slot holds a type other than 11 or empty (CODE 2 @8710
`31 7C 00 0F 01 B8`, `move.w #$f,$1b8(a0)`). The test is indexed
and the write is not, so slot 0 is written whichever slot matched:
probably an original bug.

## The Labyrinth generator

JT 164 (CODE 4 @3884) runs on every load of level 13 (CODE 2 @8546,
`param == 13`), with the level you came from. It builds a parameter
block — area (0,0)–(32,32), start (16,16), seed (one JT 150 call),
loop chance 7, run length 2..4, callbacks CODE 4 @4956 (set cell) and CODE 4 @4900
(is solid) — and then:

1. **Fill.** CODE 4 @7854 sets every cell to void through CODE 4 @4956, which
   writes nibble 0 (void) or 1 (floor) and clears the object chain
   (`+$C = $FFFF`).
2. **Carve (CODE 4 @6864).** A randomised depth-first carver with its own
   16-bit LFSR (CODE 4 @7990: shift right, XOR `$B400` when bit 0 was set,
   return `& $7FFF`; state at A5 `-$181C`) and an 8 KB direction
   stack (`NewPtr $2000` at A5 `-$181A`, depth `-$1816`). From
   (16,16), floor:
   - Pick `d = rnd & 3` (0 W, 1 S, 2 E, 3 N; JT 173 (CODE 4 @6614)
     steps forward and sideways in that frame) and try `d`, `d+1`,
     `d+2`, `d+3`.
   - A direction is open (CODE 4 @7618) if the next cell is not on the
     border (CODE 4 @6742) and the cell two ahead, the two cells beside it
     and the next cell are all still solid — a new corridor never
     touches an old one.
   - Open: carve a straight run of `2 + rnd % 2` cells, pushing the
     direction for each, stopping early if the way ahead closes. A run
     cut short opens a loop 7 times in 16 (`rnd & $F < 7`): CODE 4
     @7470 carves the next cell if it is not on the border and the one
     beyond is already floor; neither test reads outside the grid.
   - Closed in all four: pop a direction and step back; an empty
     stack ends the carve.
3. **Walls (CODE 4 @1798, callback CODE 4 @5026).** Two passes, each
   one loop over all cells, row by row (y outer, x inner); every
   callback call takes one JT 150 number.
   - **Pass 1**, every cell: the north edge (+0, not on row 0) and
     the west edge (+2, not on column 0) become `tag << 13 | $100 |
     (random & 1)`, tag 1 when this cell or that neighbour is void,
     else 0. Then one tag-0 word goes into all four slots 2–5.
   - **Pass 2**, every cell, the border too. If x and y are both in
     1..30, find the cell's class (CODE 4 @7204, below). If the table
     at A5 `-$1A7E` has a row for it, CODE 4 @5738 rewrites four edges
     in this order: north (own +0), west (own +2), east (the east
     neighbour's +2), south (the south neighbour's +0). Each call
     takes one callback number and drops it, then writes `$2100 | (v &
     $7F)`: tag 1, `.256` 194, index v; v = −1 gives `$217F`. A 2
     written over an edge whose low 7 bits are 3 or 4, or a 3 over 2
     or 4, writes 4. Then, before the next cell, one fresh tag-0 word
     goes into slots 2–5 (CODE 4 @2334). So each cell's corner number
     is drawn right after its own edges, not in a second loop. The
     Labyrinth draws no corners.

   CODE 4 @7204 builds an 8-bit mask of void neighbours (NW `$80`, N
   `$40`, NE `$20`, W `$10`, E `$08`, SW `$04`, S `$02`, SE `$01`;
   south is y + 1), inverts it when the cell itself is void, and
   returns the first i with `mask_i & bits == value_i` among the 11
   byte pairs at A5 `-$1832`, else 11; plus 12 for a void cell. The
   table at `-$1A7E` is 18 rows of five words `{class, N, S, E, W}`:
   classes 0–8 and 12–20. Classes 9–11 and 21–23 rewrite nothing.

   | c | pair | void (floor cell) | floor | c: N S E W | c + 12: N S E W |
   |---:|---|---|---|---|---|
   | 0 | `$5A`, `$5A` | N, W, E, S | — | 4 4 4 4 | 4 4 4 4 |
   | 1 | `$5B`, `$0B` | E, S, SE | N, W | −1 3 2 −1 | −1 2 3 −1 |
   | 2 | `$DA`, `$D0` | NW, N, W | E, S | 3 −1 −1 2 | 2 −1 −1 3 |
   | 3 | `$5E`, `$16` | W, SW, S | N, E | −1 2 −1 3 | −1 3 −1 2 |
   | 4 | `$7A`, `$68` | N, NE, E | W, S | 2 −1 3 −1 | 3 −1 2 −1 |
   | 5 | `$5F`, `$1F` | W, E, SW, S, SE | N | −1 4 2 3 | −1 4 3 2 |
   | 6 | `$DE`, `$D6` | NW, N, W, SW, S | E | 3 2 −1 4 | 2 3 −1 4 |
   | 7 | `$FA`, `$F8` | NW, N, NE, W, E | S | 4 −1 3 2 | 4 −1 2 3 |
   | 8 | `$7B`, `$6B` | N, NE, E, S, SE | W | 2 3 4 −1 | 3 2 4 −1 |
   | 9 | `$5A`, `$42` | N, S | W, E | — | — |
   | 10 | `$5A`, `$18` | W, E | N, S | — | — |

   For a void cell (class c + 12) read “floor” for “void”. A −1 always
   lies between two floor or two void cells. The shipped L13 is this
   generator's output for JT 150 seeded 1: the first number is maze
   seed `$B400` (46080), and pass 1 starts at the second. All 1,984
   edge words and all 1,024 corner words (one `$0100 | r` word in all
   four slots) match it exactly, bit 0 included. Pass 2 rewrites 888
   of the edges, and 207 + 204 edges are tag 0. Pass 1 takes 3,008
   numbers; pass 2 takes 2,000, 976 for edges and 1,024 for corners.
   Without the 2-and-3 rule, 37 edges differ; with the corners in a
   second loop, 490 cells' corner words differ in bit 0. JT 164’s one
   call (CODE 4 @3996) passes 1, so the wall pass’s other branch (a
   table at A5 `-$19CA` and CODE 4 @5904) never runs.
4. **Clear the world block.** No creatures, objects or items survive:
   t0 count 0, t1 count 0, 500 object links `$FFFE`, 40 t2 slots
   free, the 128-byte tail zeroed. Anything dropped in the Labyrinth
   is gone after leaving it.
5. **Exits.** The first floor cell scanning row 1 from the west, row 1
   from the east, row 30 from the west and row 30 from the east
   becomes exit 0, 1, 2, 3. Each scan starts on the border cell and
   tests with the is-solid callback (CODE 4 @4900: anything but nibble
   1), so an exit already placed counts as solid; it has no stop. In
   all 65,536 mazes the corners (1,1), (30,1), (1,30) and (30,30) are
   floor, so the exits are always there. For each, CODE 4 @5266 sets
   the sector's type nibble to 3 and `type_addl` to k, and puts an
   exit object at the cell's centre (`(x << 10) + $200` (512),
   likewise y; flags 7, through CODE 4 @5092 and JT 157): `$CF81` for
   exit 1, `$CF80` for the others. The picture goes by exit index (the
   call sites pass it, CODE 4 @4134, @4192, @4248, @4306), not by the
   change's type; with L13's list (0 down to L14, 1 up to L12, 2 and 3
   down to L15 and L16) that is `$CF80` going down and `$CF81` going
   up, as on the other levels. The player arrives on the exit whose
   `level_change_list[k]` leads to the level they came from.
6. **The Violet Crystal.** Unless player `+$172` bit 4 is set — bit
   68 of the once-per-item points bitfield at `+$16A`, set the first
   time item 68 is picked up — JT 168 puts the Violet Crystal (68)
   at (16,16).
7. **Creatures** (CODE 4 @5402, called at @4368, before step 8 at
   @4372): 20 Shocking Spheres (type 7). For each: `x` = JT 150 mod 32,
   then `y` = JT 150 mod 32 (`divsl` remainders, CODE 4 @5422, @5444);
   if the cell's nibble is not 1 (floor) or its object chain is not
   empty (`+$C` ≠ `$FFFF`), draw both again. Exit cells (nibble 3) and
   the Violet Crystal's cell are refused that way. Then JT 241 (CODE 7
   @28) at the cell's centre, `(x << 10) + $200`, `(y << 10) + $200`;
   the count goes up whether or not JT 241 placed it. At least 40
   draws, two per try.
8. **Decoration** (CODE 4 @4752): one loop over all 1,024 cells, row
   by row (y outer, x inner). Every cell, void and occupied ones too,
   first draws `r` = JT 150. The cell gets a scenery object only when
   `r & 7 < 5`, its nibble is 1 (floor; CODE 4 @4900, so not an exit)
   and its object chain is empty (`+$C` = `$FFFF`). That takes three
   more draws, in this order:
   - picture `$CE80` (52864) + JT 150 % 14;
   - x = `(cell x << 10) + $100` (256) + JT 150 % `$200` (512);
   - y likewise. Both come from CODE 4 @5092 with centre flag 0.

   Each % is taken on the zero-extended 16-bit number (`divsl.l`). JT
   157 puts the object, flags 7, in the first free object slot, at the
   head of the cell's chain. A cell takes four numbers when it gets
   scenery, otherwise one. Scenery lands on about 5 in 8 empty floor
   cells, anywhere in the middle half of the cell. Steps 5–8 make 263
   to 368 objects, whatever the JT 150 state, so the object table
   never runs out here.

Steps 3, 7 and 8 use the global RNG (JT 150), seeded from the clock,
so a port cannot reproduce a particular player’s maze, only the
algorithm.

**The stored level 13 does not include step 7.** With JT 150 seeded 1,
and step 8's draws following the wall pass's directly, JT 164's output
matches the shipped level 13 byte for byte: in `Maps`, all 1,024
sector records; in `dpin` 128's level 13 block, t0 count 0, t1 count 1
and the 294 live objects (exits in slots 0–3, the Violet Crystal in 4,
and 289 scenery objects in 5–293 in cell order). Steps 4–6 draw no
numbers. In this build step 7 runs between them and draws at least 40
numbers from the same JT 150 (CODE 4 @4368, @5412, @5434). So the
stored level was made by a run without step 7 (an earlier generator or
a tool; which is not known). It does not matter in play: JT 164 clears
the world block and builds a new maze, spheres included, on every
load. A port reproducing the stored level for a test skips step 7; in
play it runs it. The model in `tools/check_claims.py`
(`labyrinth_model`) reproduces the floor plan exactly for a given maze
seed.

Two things in the stored block are not the generator's, and neither is
read in play:

- Five scenery objects near exit 2 carry the drawn bit `$2000` (8192),
  set by the cell drawer (CODE 5 @17856).
- Free slots 294–309 still hold scenery of an earlier maze, because
  step 4 writes only each slot's link (CODE 4 @4040).

## The automap (Check Map)

Checked by running the code: `tools/check_claims.py automap` runs
the flood, the tile choice and the centring on all 25 levels against
the model below (300 random floods with random cells, facings,
lights and door positions; 28,900 tile choices; 100 centrings; no
differences).

### Opening it

The Messages window's MAP button and Actions → Check Map both reach
JT 88 (CODE 2 @11788). It looks for catalog id 0 (the Map) anywhere in
the inventory with JT 224(0, 0); without one it shows the alert with
STR# 1002[7] and stops. With one, it loads shape collection 62
(resource 190) with JT 182, opens DLOG 2005 (444 × 317, DITL 2007:
item 1 OK, item 2 a 344 × 272 user item), and runs `_ModalDialog`
with the filter CODE 2 @13162 until OK. JT 183 releases the shapes. The
filter draws the map on each update event (@14420) and passes
everything else to the standard filter (JT 286). It never calls the
game tick, so time should not pass while the map is open (read from
the code, not checked in game).

### What gets marked as seen

The map is a 32 × 32 bitmap at world `+$2318` (8984): row `y` is the
four bytes at `+$2318 + 4y`, cell `x` is bit `x & 7` of byte `x >> 3`.
It is the last 128 bytes of the 9,112-byte world block, so each level
keeps its own map, and the map is saved with the game.

Only CODE 7 @10116 sets bits. It runs from JT 250 (CODE 7 @9670)
whenever the player enters a new cell (@9982, from JT 248 every
tick) and on level arrival. Turning on the spot marks nothing. The
facing that counts is the one held when entering the cell.

@10116 is a breadth-first flood from the player's cell:

- **Depth.** Up to `light − 1` steps, where `light` is JT 239's
  `view+$14`: 3 with no light, 5 with the flashlight, 7 with the
  Infra-Red Goggles. So 2, 4 or 6 cells, 8-connected.
- **Blocking.** Every cell taken off the queue is marked. Void (nibble
  0), a closed door (nibble 2, position `> $200` (512), the same test
  as the mover) and a closed secret door (nibble 5, `type_addl < 4`)
  are marked but not expanded. Pillars (nibble 7) do not block.
- **Direction rule.** Each queued cell carries a set of barred
  directions (A5 `-$9B0`: bit 0 `y − 1`, bit 1 `x + 1`, bit 2 `y + 1`,
  bit 3 `x − 1`). A step is skipped if it moves in a barred direction.
  Each step adds the reverse of its own direction to the set, so a
  path never doubles back on either axis.
- **Starting set.** From the facing octant `(facing − 32) >> 6`
  (JT 144 wrap first): the half behind the player. Facing within
  32 units of east bars `x − 1`; within 32 units of south-east bars
  `x − 1` and `y − 1`; and so on round the circle (table @10202).
- **Order.** Neighbours are tried in the order of A5 `-$9C4` / `-$9D4`:
  `(0, −1)`, `(1, −1)`, `(1, 0)`, `(1, 1)`, `(−1, −1)`, `(−1, 0)`,
  `(−1, 1)`, `(0, 1)`. A cell is queued once, the first time it is
  reached, so the order decides which barred set it carries.

The result is a cone ahead of the player that follows open floor round
corners but never wraps back. The walls on the map are the void cells
bounding that floor, which the flood marks without entering. There is
no range check on `x` or `y`; the flood relies on the void border:
rows and columns 0 and 31 are void on all 25 levels and in every
Labyrinth, and nothing changes them, so the flood marks them at most
and never leaves the grid.

The bitmap is cleared by JT 169 (CODE 4 @6262), which JT 80 (CODE 2
@7868) calls when a level change targets the level the player is
already on (level 24's wave exit back into itself; the Easter Egg
used on level 24), and by JT 164 on every Labyrinth load (a new maze
gets a blank map).

### Drawing

CODE 2 @14420 draws into DITL item 2:

1. **Centring (CODE 2 @14786).** Take the bounding box of the marked cells;
   the shift on each axis is `(32 − (max − min)) / 2 − min`
   (`min` starts at 32 and `max` at 0, so an empty map shifts by 0).
2. **Grid.** Rows −1 to 32 (34 rows, 272 pixels) and columns 0 to 42
   (344 / 8). Screen column `c`, row `r` shows cell
   `(c − shift_x − 1, r − shift_y)`. Each row is built in an 8-pixel
   offscreen strip (the JT 186 scratch PixMap), one tile at a time
   with JT 176, then `_CopyBits` to the dialog. The shift puts every
   seen cell in columns 1–32 and rows 0–31, so columns 33–42 are
   always blank parchment; the compass and legend are drawn over them.
3. **Tile per cell (CODE 2 @14962)**, from resource 190 (8 × 8 tiles):

| cell | tile |
|---|---|
| not marked, or outside 0–31 | 19 (blank parchment) |
| the player's cell (player `+$56`) | `26 + octant`: 26 SE, 27 S, 28 SW, 29 W, 30 NW, 31 N, 32 NE, 33 E. North is up. |
| void (0), or closed secret door (5, `type_addl < 4`) | 0–15 by which neighbours are marked walls of either kind (CODE 2 @15504): +1 above (`y − 1`), +2 left, +4 below, +8 right |
| door (2) | open (position ≤ 512): 19. Closed: `door_list` direction bit 0 set (slides along Y) 21, a vertical bar; clear 22, a horizontal bar |
| level change (3) | `level_change_list` type 0 (up) 17, 1 (down) 16, 2 or 3 (secret) 20, anything else 19 |
| corpse (6) | `type_addl < 128`: 23 (Body). `≥ 128`: 25, a different body glyph. Only Carlos (L23 (1, 28), `type_addl` 200) has one. |
| pillar (7) | 18 |
| save (9) | 24 (Save Rune) |
| normal (1), door trigger (4), other trigger (8) | 19 |

Floor and open doors are blank, so the map shows walls and features
only. All six authored secret doors have `type_addl < 4` (see
**Doors**), so they always draw as wall, though the player can walk
through them.

4. **Compass and legend (CODE 2 @15638).** Image `$DF22` (tile 34 of
   resource 190, the 64 × 100 compass) goes in the item's top-right
   corner, 9 pixels in from the top and right. It is drawn over the
   grid and covers the last pixel column of map column 33, which is
   always blank. Below the compass, five legend rows from A5 `-$1AD2`
   (first tile, count): (23, 1) Body, (24, 1) Save Rune, (21, 2)
   Doors, (16, 2) Ladders, (26, 1) You Are Here, labelled from STR#
   2003[0–4]. The Body row is 34 pixels above the item's bottom, the
   rows are 25 pixels apart going up, the tiles in a row 12 pixels
   apart, and each label's baseline 18 pixels below its row, in font 1
   at size 10, left-aligned with the compass. JT 186 builds the PixMap
   for an image id `$DF00 | n`.

---

## Inventory tree

The panel is not a List Manager LDEF. Flatten is CODE 6 @5590 /
@5838. Raw dumps and constructed saves: `out/INVENTORY_TREE.md`,
`out/inv-tests/`.

### State word (inventory record word 1)

| bit | mask | meaning | writer / reader |
|---|---|---|---|
| 0 | `$0001` (1) | equipped / on | JT 214 `eor.w #1` at CODE 6 @2430 (ready) and @2378 (unready the previous `+$198` (408)); for a crystal at CODE 6 @2216 (ready) and @2164 (the previous `+$192` (402)). JT 209 tests it with compare-to-1 / `bne` (suffix when the bit is **SET**), not with the flags from the preceding `and`. JT 212 via `btst #0`. |
| 1 | `$0002` (2) | **OPEN / EXPANDED** — one flag, not two | JT 213 toggles with `eor.w #$2, $2(record)` at CODE 6 @1338 / @1354. JT 227’s clone writes `state = 0`, so clones ship **CLOSED**. The shipped save has Canvas Bag at `state = 2`, so bags ship **OPEN**. |
| 2–15 | — | **always 0** | Nothing sets them. The only writers are JT 213 (`eor` of bit 1, stores at CODE 6 @1340 / @1356), JT 214 (`eor` of bit 0, stores at @2174, @2222, @2388, @2438, @2552), the Cedar Box clone (`clr.w`, @5254) and `create_world_item` (JT 168, `clr.w`, CODE 4 @5638); the rest of the item code copies whole 8-byte records with two `move.l` (`drop_item` CODE 6 @3106, `move_inventory_records` @6198, `copy_record_cb` @5750). Every record in the shipped data holds 0, 1 or 2: the new-game template's inventory, and state 0 on all world items. A port can keep just the two flags. |

### Disclosure and the panel

Open/closed and expanded/collapsed are **one flag** (word 1 bit 1).
Bit 1 set = expanded (down triangle); clear = collapsed (right
`>`). The same bit is what CODE 6 @6874 uses for the Lead Box / Alien
Gemstone lookup.

JT 219’s callback at CODE 6 @5788 increments the visible-row count
then calls JT 208; if false it sets the walker’s don’t-descend
byte. JT 208 = JT 207 (catalog w6 > 0) AND `(state >> 1) & 1`.

The triangle is a real hit-tested rect at CODE 3 @5316 / @5410 →
CODE 3 @2722 → JT 213, not a whole-row click.

Indentation is **not** stored. JT 223 walks depth (CODE 6 @5974 counts
depth while descending only into expanded containers). CODE 3 @5958
computes `(depth + 1) * 18` pixels (`moveq #$12` (18) / `muls.l`)
added to the name rect’s left.

**Nuance.** The default walker CODE 6 @5838 still descends on JT 207
**alone**. Only the panel callbacks and the Lead Box hard case
consult JT 208. A gemstone in a **closed Cedar Box still drains**
— closed hides contents from the **panel** and from the gemstone
lookup specifically, not from everything.

### Inventory line (JT 209)

Built by jump table entry 209, CODE 6 +106 (`tools/check_claims.py
item_lines` compares 3,550 lines, every item among them). One line:

1. Always emit STR# 2000 at the item id. JT 272 takes
   (destination, STR# id, index) and copies that string there as a
   C string with **no** format arguments; later parts are appended by
   passing destination + `strlen`. (The `sprintf` is JT 348; JT 343 is `strlen`.)
2. A byte argument gates everything after the name. When it is
   zero the line is the bare name.
   Only the inventory rows (CODE 3 @6050) and the Examine title (CODE
   2 @13340) pass 1. Every other caller passes 0 and shows the bare
   name: the Search list, the refusal alert, the Player window's
   weapon and crystal, the taken, dropped and toggle messages, and the
   Accuracy panel.
3. If the id is 51 to 57 (magazines) **and** inventory word 2 is
   nonzero, append the code literal ` (x%d)` with the round
   count. If word 2 is zero, append STR# 2008[0], ` (empty)`.
4. If inventory state bit 0 is set, append a class suffix from
   STR# 2008.

STR# 2008[0] is the **empty-magazine** label. It is **not** a
general default for unequipped items. Ids below 51 and above 57
branch past that block entirely.

The class-to-suffix map is **not** `(class − 3)`. The engine
subtracts three and uses the result to select a branch; the
branch numbers are not the string indices. Classes below 3 and
above 8 skip the remap and index STR# 2008 with the raw class
value, which is how classes 0 and 2 reach their entries.

| class | STR# 2008 | text |
|---:|---|---|
| 0 | [0] | ` (empty)` |
| 2 | [2] | ` (in hand)` |
| 3 | [2] | ` (in hand)` |
| 4 | [3] | ` (ready)` |
| 5 | [5] | ` (on wrist)` |
| 6 | [1] | ` (on)` |
| 7 | [4] | ` (worn)` |
| 8 | [5] | ` (on wrist)` |

**Anomaly.** Class 5’s slot in the branch table sets nothing, so
the index register still holds 5 and specials collide with worn
class 8 on `(on wrist)`. Class 5 is Map, Ornate Glass Vial,
Nuclear Device, Radio Beacon, Alien Pipes. Confirmed unreachable
in play: no class 5 item is ever seen equipped.

The bit-0 test is a compare-against-1 followed by `bne`, not a
test of the flags the preceding `and` already set. This compiler
routinely emits compare-to-1 where a flag test would do. An
earlier reading got the sense backwards: the suffix runs when
the bit is **SET**.

### Capacity

w6 is a **fill capacity** measured against the sum of the
children’s w4, not a boolean and not an item count. Two reads:
JT 207 (`w6 > 0`, is-a-container) and CODE 6 @616 (fill capacity).
`CODE 6 @616`: `w6 >= Σchild.w4 + candidate.w4`.

A weapon holds exactly one magazine because w6 equals the
admitted magazine’s w4 — Walther 10 against magazine 10 — so one
fills it exactly. Same ratio on ids 46–50 and on Broken M-16
(id 25, w6 = 33 against M-16 Magazine w4 = 33). Survival Knife
(id 45) has w6 = 0.

CODE 6 @616’s “already has a child” test is **not** the general one-child
rule. That check is an **extra restriction specific to the Cedar
Box** (id 8): if `+$4 != $FFFF` (65535) the extra gate returns
false even when fill would allow it. The general rule is capacity.

w4 is item **bulk**, distinct from w3 weight. Identified. Over-fill
produces STR# 1000[2].

### Moving (JT 212)

JT 212 (CODE 6 @898) takes (row a, row b, into) and moves the record
on row a with its subtree. The inventory drag (CODE 3 @3716) is its
only caller. The new parent P is:

- **into set:** row b's record (a container). The moved record goes
  last among its children.
- **row b past the end:** the top level. The moved record goes last.
- **otherwise:** row b's record's parent (JT 218). The moved record is
  linked immediately before row b's record, so a container on row b
  never takes it.

Then:

1. If into is clear and P is the current parent, skip to step 4 (a
   reorder: no checks, no un-equip).
2. If P is not the top level and CODE 6 @616 refuses, return 2.
   Nothing has changed.
3. If state bit 0 is set, Use the item first (JT 214 on row a). That
   puts it away, turns it off or removes it, with its message.
4. CODE 6 @7314 (the Cedar Box timer).
5. CODE 6 @6354 unlinks and relinks the record: into set, at the end
   of P's child chain; otherwise at the link that points at row b's
   record, or at the end of the top level past the last row.
6. Recompute `+$139`.
7. Return −20 if into was set and P is closed (JT 208 false), else
   −19.

JT 213 (open or close) ends the same way: it recomputes `+$139`, and
if that is set while the player stands in a nibble-4 cell with
`type_addl` 141 it opens the doors beside the cell (JT 252, CODE 6
@1440–@1516). So opening the Lead Box there, with the Alien Gemstone
inside, opens the door without another step.

@616 runs before the unlink, so a record dropped on its own
container's name is counted twice: a Walther P4 Pistol holding its
magazine refuses that magazine (10 + 10 > 10). The fill is the sum of
the direct children's w4 only. The Cedar Box (id 8) skips w7 and the
fill test (CODE 6 @682–@718): it admits only when empty and the id is
on its list.

### Loading is insertion

There is no separate reload routine: a magazine goes into a weapon
through JT 212 → @616, the same path as putting anything into
anything. A weapon differs from a box only by catalog w6 / w7.

Unloading via JT 212 / @6354 moves the magazine out as a sibling
with its remaining rounds intact in word 2.

**Asymmetry.** Firing dry **destroys** the magazine — weapon word 2
and magazine id both become `$FFFF` (65535), freed in place —
while manual unload preserves the count.

The fire path reaches the ammunition as `+$198` (408) → weapon →
word 2 child slot → `sub.w` on that child’s word 2 at CODE 7 @16730.

### Compatibility

Catalog w7 at CODE 6 @794: an exact id match, `$FFFF` (65535) (accepts
any), `$FFFA` (65530) (ids 53–55, the AK types) or `$FFFB`
(65531) (ids 58–60, the 40mm types).

A mismatch returns false from CODE 6 @616, JT 212 returns 2, and CODE 3
@3474 prints STR# 1000[2]: `Sorry, the ^1 won't fit into the ^2.`
The same message covers both incompatibility and over-fill.

### Weight

JT 217 sums w3 / 28 and descends on JT 207, **not** JT 208 — so
collapsed contents still weigh. Format STR# 2016, `%3.2f kg`.

**The Red Velvet Bag (id 9) is a bag of holding.** Catalog w3 is 2,
but the weight walk’s callback (CODE 6 @5634) skips id 9 and
everything inside it, so Total Weight leaves out the bag and its
contents. Only the bag's own Weight line, when it is selected, counts
them: its w3 plus its contents (`check_claims.py items`, 432 weight
lines). Its capacity (w6) is 12,000 against
the Canvas Bag’s 400. One is placed in the game, on level 16 at (11,
11), holding a Clear Blue Potion.

### Tree mutation

Add and unlink are both in CODE 6 @6354 (the unlink at CODE 6 @6382).
CODE 6 @6098 moves a record (flag set) or a sibling chain (clear),
with contents, from one record array to another, into the first free
slots, and frees the source; with both arrays the same it does
nothing. A first child writes the parent’s word 2; a sibling writes
the previous last child’s word 3. A free slot is found by **linear
scan** for `id == $FFFF` (65535) — 256 slots in the player array, 40
in world t2. A copy goes depth-first in tree order: the record, then
its first child and that child's contents, then the next child, each
record taking the lowest free slot at that moment, and each source
record freed as it is copied. JT 229 (a pickup, JT 216) links the
copied root last in the destination's top-level chain. JT 221 (CODE 6
@4666) is not delete either: it returns a record’s visible row, the
inverse of JT 222; the parent search is CODE 6 @6686. After every read
of a player record, CODE 2 @9858 calls JT 228, which keeps the player
records the walk from `+$33A` (826) reaches, at their indices, and
frees the rest. World t2 is never compacted (see **Unreached t2
records**). The only known orphan path in play is the Cedar Box
clone’s sibling overwrite.

---

## Pickup, drop and Search

Checked from the bytes (2026-12-01) against claims in the Sep 13–19
relay chats. Ground items are t1 entries (object index, t2 slot) at
world `+$1E4` (484), with their trees in t2 at `+$25C` (604).

**When pickup runs.** JT 248 calls CODE 7 @9982 every tick. It
moves the player and compares old and new cells (JT 174 at @10090
`4E AD 05 92`); only on a change (`66 0A` at @10100) does it call
JT 250 (CODE 7 @9670). Level arrival also calls JT 250 (CODE 2
@8196, @9174). JT 250 calls the pickup, CODE 7 @13632, every time.
It is step 4 of **Entering a cell (JT 250)**: after the creature range
and the automap, before the respawn roll and the trigger.
`tools/check_claims.py floor_items` runs it on 1,500 cells, and 1,500
drops through CODE 6 @7066.

**Auto-pickup (CODE 7 @13632).** Walks t1 in index order and takes
every item on the cell whose object flags `& 7` are nonzero (@13676
`70 07 C0 6B 00 0A 67 7A`), through JT 216, posting STR# 2005[14]
“%s taken.” There is no dialog. In the shipped `dpin` 128 world
blocks, 135 of the 137 t1 items on corpse sectors have flags
`& 7 == 0`, so they wait for Search; 142 of 149 floor items have 7.
Then it walks the cell’s object chain: a body posts STR#
2005[12] “You see a dead %s.”, named from STR# 2001 (CODE 7 @3358). A
body is a sprite whose image belongs to one of the level’s three
`monster_list` types (selector equal to catalog `+$04 & $FFF`) and
whose frame is one of the catalog `+$20` frames after the death
animation (`+$2E` + `+$30` onward). If two of the level's types share a
sprite, the last matching slot names the body. Types 8, 9 and 13 have empty
names, so they would read “You see a dead .”; a sprite listed in the 18 × 10-byte
table at A5 `-$9A0` (2464) posts STR# 2002[i]; otherwise nothing.

Each record of that table is five words: `+0` the selector as the
drawer computes it (descriptor bits 7–12, plus 64 (`$40`) unless the
tag is 6), `+2` the first s1 index, `+4` the count. An object matches
record i when its selector equals `+0` and its s1 index is in [`+2`,
`+2` + `+4`) (CODE 7 @13934–@14080); the first match posts STR#
2002[i]. `+6` and `+8` are 0 in all 18 records and nothing reads or
writes them: the table's only reference is CODE 7 @13640. Records
(selector, first, count): 0 (0, 0, 1); 1 (28, 0, 6); 2 (32, 0, 6); 3–6
(27, 0–3, 1); 7 (33, 0, 6); 8–11 (31, 0–3, 1); 12–13 (35, 0–1, 1); 14
(37, 0, 4); 15 (38, 3, 1); 16–17 (36, 14–15, 1).

ALRT 2008 (JT 75) follows the first item ever taken, before the next
(player `+$14C` bit 0). ALRT 2007, on the first corpse sector, is not part
of the pickup: JT 250 shows it last (CODE 7 @9956, `+$14B` bit 7).

**Taking (JT 216, CODE 6 @3416).** Room is the only test: free
inventory slots (`id == $FFFF` of 256, CODE 6 @7024) against the
tree’s size (1 + descendants, CODE 6 @5508), compared at @3500. Too
big returns 0 with no message. Weight and container fill are not
checked. On success it posts STR# 2005[14] “%s taken.” itself, with
the bare name (JT 209 with 0), through JT 112, then scores the take
(CODE 6 @8206 with +1). The object is freed (JT 158) and later t1
entries shift down (JT 335).

**Score (CODE 6 @8206).** Pickup passes +1, drop −1. Treasure `+$0C`
+= that × Σ w5 over the whole tree (`muls.w`, @8256). Points `+$0A` += the root’s w2
only, once per item id (a bit per id at player `+$16A` (362),
@8284–@8324). Dropping never removes points; the contents of a
taken container score none. 29 of the 71 ids score, and their w2 add
up to **44**. The Player window's “of 41” is a constant (`moveq #$29`,
CODE 3 @8944), not that sum, and nothing caps the score at it. Why the
two differ is not known (`check_claims.py items`).

**Points raise max health.** CODE 6 @8206 sets the id's bit before it
reads w2, so the first take or drop of a 0-point item uses up its bit
and does nothing else. Only when the root's w2 is not 0 does it go on
(CODE 6 @8338): sound 10510 (JT 95, channel 2), points `+$0A` += w2,
then CODE 6 @8580, which sets max HP (`+$62`) to `60 + 20 × ⌊points /
4⌋` if that is higher and never lowers it. Then the Health bar (JT
107(0)) and the Progress box (JT 110(2)) are redrawn. On the Player
window that is 6.0 plus 2.0 for every 4 points (`check_claims.py
helpers`). The treasure add comes first: it runs on every take and
drop whose Σ w5 is not 0, and redraws the Progress box (JT 110(3)).

**Search (JT 232, CODE 6 @7766 → JT 89, CODE 2 @11928).** CODE 2
@13560 lists every t1 item on the cell, with **no** flags test. None:
STR# 2005[0] (“There seems to be nothing of interest here.”) and no
dialog. Otherwise DLOG 2002 (DITL 2001: Done, the list, a preview, the
help text, Take). The list is single-select (`selFlags $80`, @12082).
Take or a double-click runs JT 216 once (CODE 2 @13818). That posts
“%s taken.” as auto-pickup does; Search adds no sound (10330 is
auto-pickup's) and no ALRT 2008. In the list (@12904) Home and Page Up
select the first row, End and Page Down the last; with nothing
selected, Down picks the first and Up the last. The list is never
auto-scrolled, so the selection can move out of view. Item pictures in
Examine, Search and Speak are scaled to fit 5 pixels inside their box,
aspect kept and centred (JT 274, CODE 8 @1462), up as well as down.
The dialog closes only on Done (CODE 2 @12218). **There is no Take All
in v2.0**: DLOG 2002 uses DITL 2001, whose only buttons are Done and
Take, no DITL in the application has a “Take All” button, and no file
under `data/` contains the string. The user recalls a Take All that
closed the dialog, playing what they believe was the CD build
(`Pathways_1995.dsk`, the copy read here). Unresolved: memory, or a
different build.

**Examine (JT 86, CODE 2 @11608).** DLOG 2006 (DITL 2008: OK, then
three user items). Its filter (CODE 2 @13268) draws on each update
event for the dialog, in font 1 at size 10: the inventory line (JT 209
with 1, so with its suffixes) in bold with `_TETextBox` in item 2,
rect (40, 83, 58, 417) as (top, left, bottom, right); STR# 1001 at the
item id in plain with `_TETextBox` in item 4, (63, 83, 145, 417); then
the picture in item 3, (40, 11, 102, 73), through CODE 2 @14010. Both
boxes are flush left (justification 0); `_TETextBox` wraps at word
breaks and clips to the box. Every event, the update included, then
goes to the standard filter (JT 286), so Return or Enter presses OK.

**Drop (JT 215, CODE 6 @3010).** Refusals go to ALRT 2000 with
STR# 1000[code] (CODE 3 @3474):

- 7: t1 already holds 30 (`70 1E B0 68 01 E2 6F` at CODE 6 @3036), or the
  tree is larger than the free t2 slots (of 40).
- 4: no place found.

Placement (CODE 6 @7066): a change-level cell refuses at once (@7110).
Up to 16 tries (`7C 10` at CODE 6 @7078): the first at the player,
each later one 170 (`$AA`) from the player at angle `JT 150 & $1FF`
through JT 145. A try must stay in the player’s cell (JT 174, CODE 6
@7196) and be at least 85 (`$55`) from every t1 object by JT 151’s
`min + (max >> 1)` (CODE 6 @7252 `72 55 B2 80 6E 0C`). If the dropped
row's own record has state bit 0 set (CODE 6 @3148), Drop then runs
Use on that row (JT 214) and ignores its result, so the item is put
away, turned off or removed with Use's own line before “%s dropped.”.
Only that record is tested; no record inside a container can have bit
0 set (JT 214 refuses with 5, JT 212 unreadies before moving). The
refusals above come first and leave the item equipped. The new object
gets flags `$0007` (@3270), and STR# 2005[13] “%s dropped.” is posted.
Success returns `$FFEC`. If the object table has no free entry (JT 157
returns −1, CODE 6 @3312) the drop still returns `$FFEC`: the tree is
already in t2 but gets no t1 entry and no object, so the item is lost.
The treasure is taken off and “%s dropped.” posted as usual, since both
come before JT 157 (CODE 6 @3172, @3228).

**Items the game makes (JT 168, CODE 4 @5570).** JT 168 takes the
first free t2 slot (none free: nothing is made) and writes
`(id, 0, w2, $FFFF)`, w2 being the crystal's full charge (JT 258) for
class 4 and `$FFFF` otherwise. It inserts the object (JT 157) at the
cell's centre, `(x << 10) + $200` (512) and `(y << 10) + $200`, with
the item's sprite descriptor (JT 211) and flags `$0007`, and appends
`(object, t2 slot)` to t1 without checking t1's count. With 30 already
there (a drop stops at 30) the 31st entry lands at world `+$25C`
(604), on t2 slot 0's id and word 1, since t1 ends where t2 begins;
the count becomes 31. Nor does it test JT 157's −1: with the object
table full the t1 row holds object −1 and the item is never offered.
The overflow takes 30 ground items on L17 when trigger
22 fires, or on L24 when wave 12 ends. Flags 7 make it an auto-pickup
item, like a dropped one. Three items come this way: the Nuclear
Device (16) at L17 (29,11) from trigger 22, the Alien Gemstone (32) at
L24 (14,16) after wave 12, and the Violet Crystal (68, word 2 = 60) at
L13 (16,16). JT 250 runs the pickup (CODE 7 @9754) before the trigger
(@9804), so an item made on the cell the player has just entered stays
on the floor until the next entry, or until Search.

**Weight gates nothing.** STR# 1000 is fetched only at CODE 3
@3624, inside @3474, and no caller passes index 0, so STR# 1000[0]
(the encumbered message) is never shown. Catalog w3 feeds only the
JT 217 display. This matches the user’s experience: no weight limit.

**Corpse talk.** Tab or keypad `*` (key action `$100`; CODE 1 @1478
sets device `+$23`) reaches CODE 7 @16002 through JT 10 and JT 248.
It discharges the readied crystal only when fully charged (`+$194`
equal to the crystal’s word 2). For the Yellow Crystal (id 64,
@16258) it calls JT 234 (CODE 6 @8056), which reads the **map
sector** at the player’s cell (JT 171): nibble `== 6` and
`type_addl < $80`. JT 92 then loads `scri` `$80 + type_addl` (CODE 2
@17402). The interpreter and its dialog are under **`scri` 128–157**.

---

## Weapon fire

Raw listing and per-field readers: `out/FIRE_PATH.md`. Player
pointer A5 `-$1A8A` (6794). Table A5 `-$810` (2064), 5 × 30,
DATAINIT.

### The weapon table

Five records of 30 bytes at A5 `-$810` (2064), image +5528.
Only the five weapons that work: there is no Colt .45 row and
no M-16 row, which matches those two being unfinished
everywhere else. Fifteen `u16be` per record:

| word | off | holds | values (knife, Walther, MP-41, AK-47, M-79) |
|---|---|---|---|
| w0 | +0 | item id | 45, 46, 48, 49, 50 |
| w1 | +2 | proficiency slot, indexing STR# 2006 | 0, 2, 3, 5, 6 |
| w2 | +4 | hands shape selector; `.256` resource is `128 + w2` | 24, 20, 21, 22, 23 |
| w3 | +6 | hotkey, as an ASCII character. **Not** in table order: M-79 is 4, AK is 5 | |
| w4 | +8 | `'snd '` id, fired | |
| w5 | +$A (10) | `'snd '` id, reloading | |
| w6 | +$C (12) | `'snd '` id, empty click. `$FFFF` (65535) on the knife and the M-79 | |
| w7 | +$E (14) | `$0100` (256) picks a **random** muzzle flash. **Not** an automatic-fire flag | |
| w8 | +$10 (16) | reload time in ticks | 0, 45, 55, 40, 120 |
| w9 | +$12 (18) | ticks between shots | 40, 28, 8, 6, 20 |
| w10 | +$14 (20) | idle frame | 0 on all five |
| w11 | +$16 (22) | reload frame | 0, 4, 8, 8, 4 |
| w12 | +$18 (24) | offset to the first firing frame, skipping the idle pair | 2 on all five |
| w13 | +$1A (26) | firing frame count **and** the offset to the mirrored copies, both | 2, 1, 3, 3, 1 |
| w14 | +$1C (28) | ticks per animation frame | 6, 10, 10, 10, 12 |

w7 as semi versus automatic is **disproven**. Every weapon fires
while the button is held, through the JT 9 latch. The flag only
gates the random flash pick and the early end of the flash.

w13 carries two meanings and they are the same number by
construction, because the mirrored tiles sit immediately after
the unmirrored ones. The frame count comes from CODE 7 @16610;
the mirror offset from @17208.

Rate of fire at 60 ticks per second, from w9:

| weapon | ticks | rounds/sec |
|---|---:|---:|
| Survival Knife | 40 | 1.5 |
| Walther P4 | 28 | 2.143 |
| MP-41 | 8 | 7.5 |
| AK-47 | 6 | 10 |
| M-79 | 20 | 3 |

The AK’s w9 = 6 is 600 rounds a minute at 60 Hz, the real
weapon’s rate.

### Fire path

Routine CODE 7 @16404 to @17100, called from JT 248 at CODE 7
@9242.

Tick delta comes from JT 8, CODE 1 @392: read the accumulated count;
if the typed TURBO flag is set, double it; if the result is under 2,
return 0 and keep accumulating; otherwise clear the accumulator and
return the **full** count. So the poll runs at most 30 times a second
but the timer still counts down at the full rate. Only the granularity
is coarse. TURBO doubles `n` for the whole world tick, not only the
fire timer: doors, creatures, projectiles, the swarm, the clock and
the timed effects all run at double rate (see **The world tick (JT
248)**). The same flag, A5 `-$1BCE` (7118), selects the doubled steps
(see **Player movement**).

The trigger is JT 9, CODE 1 @434, a read-and-clear latch at
device `+$22` (34). Held fire: `_GetKeys` action `$80` (128) →
that latch → `$f(a6)`. VBL CODE 1 @998 writes `device+$22 = 1`
on that action. `tst.b $f(a6)` is the gate — automatic while
the latch is set each poll, not one-shot-per-press.

Preconditions for a shot: `+$198` (408) `!= $FFFF` (65535);
`$f(a6) != 0`; `+$19A` (410) `<= 0` after the tick subtract;
and either the weapon is id 45 (Survival Knife) or a child
magazine has word 2 `> 0`.

Order per poll, and the order matters:

1. If the timer is not zero, subtract the delta. If it has
   reached zero or below: clear a reloading state, then if the
   weapon has no magazine or the magazine is empty, try to
   reload. Reloading is attempted whenever the timer expires,
   **not** when you fire.
   “Empty” reads the word 2 of the record the weapon’s word 2 names
   (CODE 7 @16504–@16548). The knife’s word 2 is 0, so for it this
   reads record 0’s word 2 (the Map’s 0 in a new game) and may call
   autoload; autoload returns at once for item 45 (CODE 7 @18690),
   before JT 225, the sound or any write. So the knife never reloads.
2. While `+$19C` (412) is 1, advance the animation. Add the delta to
   `+$1A0` (416). When it is **greater than** w14, not greater or
   equal, clear it and add 1 to `+$19E` (414). Then, if `+$19E` ≥ w13
   or w7 is set, end the animation. Ending writes only `+$19C = 0`;
   `+$19E` keeps its value, which the idle frame does not use.
3. If the trigger is up, or the timer is above zero, clamp a
   negative timer to zero and stop.
4. Count rounds: add w9 to the timer until it goes positive, counting
   the additions. One poll can owe several rounds. w9 is at least 6 on
   every weapon, so this ends.
5. Ammunition. The knife takes none. With no magazine (word 2
   `$FFFF` (65535)) or an empty one, play the click (JT 95 w6;
   silent for the M-79, whose w6 is −1) and **return** (CODE 7
   @16796). Nothing else runs, not even step 3’s clamp. There is no
   fire sound, no write to `+$19C`, `+$19E` or `+$1A0`, and no shot
   counted. The timer keeps step 4’s value, 1 to w9. If more rounds
   are owed than are left, fire the rounds left and set the
   magazine’s word 2 to 0.
6. JT 95 w4. If `+$19C` (412) is not 1, set it to 1 and **set** the
   timer to w9, throwing away what step 4 computed. If it is already
   1, the timer keeps step 4’s value. This is the case in a held MP-41
   or AK-47 burst, whose w9 is below w14.
   If w7 is set, `+$19E` (414) = JT 150 (zero-extended) mod w13, drawn
   again while it equals the current `+$19E` (CODE 7 @16860–@16890);
   only the MP-41 and AK-47 set w7, both with w13 = 3, so a new value
   is always found; a finished w7 burst has already stepped `+$19E`
   once, so only the old pick + 1 is excluded.
   Without w7, `+$19E = 0`. `+$1A0 = 0` either way (CODE 7 @16896–@16908).
7. Fire the rounds. `+$C2` (194)`[i]++` per round, then CODE 7 @18510
   (type 0/2/4) + CODE 7 @18376 (flag `$40` (64) / `$80` (128)) +
   CODE 7 @2002 (hitscan; applies CODE 7 @2536 the same tick). On a hit:
   JT 235(w1, damage), `+$D6` (214)`[i]++`, `+$BE` (190) `+=`
   damage. A magazine emptied by the volley is destroyed and
   the weapon’s child cleared (`$FFFF` (65535)).

**Empty gun.** Autoload runs only from step 1, when a nonzero timer
runs out on a weapon with no magazine or an empty one. A click leaves
the timer at 1 to w9, so autoload is tried when that runs out, trigger
held or not. Held, the gun clicks again every w9 ticks. A failed
autoload writes neither the timer nor `+$19C` (CODE 7 @18940). With
the trigger up, step 3 then clamps the timer to 0, and nothing is
tried until the timer is set again. That happens on a press; on ready
(JT 257 sets it to 1); and on taking an item (JT 216, CODE 6 @3564)
or a Cedar Box clone (JT 227, CODE 6 @5350). The last two set it to 1
when it is 0 and JT 225 finds nothing to load for the readied weapon.
So a magazine picked up for an empty gun is loaded on the next poll.

Experience is added **on a hit**, by the damage amount, at
JT 235. Rank only ever increases. Thresholds at A5 `-$A2C`
(2604) are 0 and 0 for melee, the Colt and the M-79, so their
first hit that leaves XP at 0 or more goes straight to Expert.

Player shots are hitscan, the launcher included.

### Player weapon fields

All `u16be`.

| offset | holds |
|---|---|
| `+$198` (408) | readied inventory slot, `$FFFF` (65535) = none. Written only by JT 257 (@17398 / CODE 7 @17446), which also sets `+$19A` (410) `= 1` and clears `+$19C` (412). |
| `+$19A` (410) | **rate-of-fire timer** in ticks. **Not** a readiness flag. |
| `+$19C` (412) | 0 idle, 1 firing, 2 reloading |
| `+$19E` (414) | animation column (JT 256 @17102). Not aim. |
| `+$1A0` (416) | animation tick accumulator |
| `+$C2` (194) | shots[5], indexed by **table** index, not proficiency slot |
| `+$D6` (214) | hits[5], same index |
| `+$BE` (190) | total damage dealt |
| `+$144` (324) | Cedar Box timer. Armed to `$E10` (3600), one minute, by moves in or out of the box and by autoload from it; on expiry or rest, JT 227 clones `+$146` / `+$148` into the box |
| `+$51` (81) | typed LEFT command; mirrors the overlay |

### Damage

CODE 7 @17570, rank read at @17780. No random roll anywhere.

```
damage = base + (rank - cells) * base / 5
cells  = depth >> 10
```

Algebraically the same as `base * (5 + rank - cells) / 5`.
Rank is `+$66` (102) `+ 6 *` (STR# 2006 index). Base is a hard
switch on weapon id then magazine id — **not** the catalog and
**not** a table field. The knife returns flat 20 before the
formula, leaving early.

**Depth.** `depth` is the target's span depth in the last frame the
view drew. JT 198 (CODE 5 @11834) hands it back with the target, and
CODE 7 @2002 passes it on (@2116, @2368). For a creature it is the
object's rotated depth (see **Projection**; CODE 5 @17416, kept at
span `+$C` by CODE 5 @17846): distance along the view's facing, not
Euclidean or octile. A creature off to one side counts the same as
one straight ahead at the same depth. The eye is `view+$40` and the
facing `view+$48`. JT 134 (CODE 3 @14920) takes them from player
`+$56` and `+$5E` and, while `+$13C` is nonzero, adds the shake
offsets (x A5 `-$1544`, y `-$1546`, facing `-$1548`, wrapped by JT
144). The main loop ticks before it draws (CODE 2 @538 JT 248, @550
JT 134). So a shot sees the previous pass's frame: the player before
this tick's step, the creatures where they were drawn. `cells` is an
arithmetic shift (`asr.l`, CODE 7 @17754). JT 198 finds only spans
deeper than 51 (CODE 5 @17454) and shallower than `$8000` (32768),
so cells runs 0 to 31. A creature can be hit only if the last frame
kept a span for it: in a cell the walk reached, and not wholly hidden
behind a nearer wall (JT 196 makes that span type 3 and JT 197 cuts
type 3 from the list, CODE 5 @11810). A creature the view does not
draw (descriptor `$FFFF`) keeps its span and can be hit.

**Crystals are the exception (CODE 7 @17466).** They roll: damage is
`base + random % range`, rolled for each creature tried (see **Hitscan
modes**), from a table of 6 × 16-byte records at A5 `-$870` (`+0` id,
`+2` hitscan class, `+4` hitscan mode, `+6` base, `+8` range, `+$A`
full charge, `+$C` wear per discharge, `+$E` discharges before it
shatters). Each discharge adds the wear to the crystal’s word 2, the
charge it must reach again, so a worn crystal recharges more slowly;
past `+$A` + `+$E` × `+$C` it shatters (CODE 7 @16002). JT 258
(@17820) gives a new crystal its full charge as word 2. Both find the
record by id with no fallback; a missing id would read on into the
weapon table at `-$810`.

| id | crystal | damage | full charge | class | mode | wear | discharges |
|---|---|---|---|---|---|---|---|
| 64 | Yellow | (0, 0; it talks to the dead instead) | 300 | −1 | −1 | 0 | 60 |
| 65 | Blue | 20 + random % 15 | 60 | 8 | 1 | 2 | 60 |
| 66 | Orange | 55 + random % 10 | 60 | 4 | 1 | 7 | 50 |
| 68 | Violet | 90 + random % 30 | 60 | 16 | 2 | 15 | 40 |
| 69 | Green | 100 + random % 100 | 360 | 1 | 3 | 15 | 30 |
| 70 | Black | 10,000 + random % 1,000 | 10 | 32 | 1 | 1 | 10 |

Read from the A5 image and run through @17466 and @17820 by
`check_claims.py helpers`.

**Rank and range trade off in the same term:** damage falls 20%
of base per cell, and each rank buys back one cell. Every
weapon is a close-range weapon; proficiency buys standoff
distance rather than raw power.

Switch at @17570: no child (`weapon.word2 == $FFFF` (65535))
returns 0 before the switch (`70 FF` / `B0 6C 00 04` / `57 C3`
/ `44 03` / `67 04` / `70 00`). Else `subi.w #$2d` (45),
`bmi` / `cmpi.w #$5` / `bgt` → rank formula with d7 unset.
Unset means the caller’s d7: CODE 7 @2002 calls @17570 only at @2120,
@2214 and @2372, each time with d7 the target’s active slot (0 to 11)
from @8178. No shipped game gets there: the Colt cannot be readied
(**The Colt .45 bug**), an AK-47 or M-79 takes only its own cartridges
(catalog w7 `$FFFA` (65530) / `$FFFB` (65531)), and every one in
`dpin` 128 holds 53, 54 or 59.
Table `@17662`: `00 0E 00 16 00 58 00 1A 00 1E 00 36`.
`4E FB 00 00` jmp through that table.

| weapon id | magazine id | base | raw |
|---|---|---:|---|
| (no child) | — | 0 | return before switch |
| 45 Survival Knife | (unused) | 20 (`$14`) | `7E 14` then `30 07` / `bra.w` to RTS — **no** rank term |
| 46 Walther P4 | any | 30 (`$1E`) | `7E 1E` |
| 47 Colt .45 | — | **unset** | case 2 → `@17748` with d7 never written |
| 48 MP-41 | any (52 not tested) | 40 (`$28`) | `7E 28` — **40 is correct** |
| 49 AK-47 | 53 | 65 (`$41`) | `subi.w #$35` / `beq` → `7E 41` |
| 49 AK-47 | 54 HE | 80 (`$50`) | `subq` / `beq` → `7E 50` |
| 49 AK-47 | 55 | 65 (`$41`) | fall into `7E 41` |
| 49 AK-47 | other | **unset** | `bne` → `@17748` |
| 50 M-79 | 58 HE | 600 (`$258`) | `subi.w #$3A` / `beq` → `3E 3C 02 58` |
| 50 M-79 | 59 Frag | 200 (`$C8`) | `3E 3C 00 C8` |
| 50 M-79 | 60 Projectile | 400 (`$190`) | `3E 3C 01 90` |
| 50 M-79 | other | **unset** | `bra` → `@17748` |
| id `< 45` or `> 50` | — | **unset** | `bmi` / `bgt` → `@17748` |

Point-blank damage, internal / displayed (formula weapons only;
knife is flat 20 / 2.0 at every rank):

| | rank 0 | rank 1 | rank 2 | rank 3 |
|---|---|---|---|---|
| Walther base 30 | 30 / 3.0 | 36 / 3.6 | 42 / 4.2 | 48 / 4.8 |
| MP-41 base 40 | 40 / 4.0 | 48 / 4.8 | 56 / 5.6 | 64 / 6.4 |
| AK mag 53 or 55, 65 | 65 / 6.5 | 78 / 7.8 | 91 / 9.1 | 104 / 10.4 |
| AK HE mag 54, 80 | 80 / 8.0 | 96 / 9.6 | 112 / 11.2 | 128 / 12.8 |

**Long shots heal.** Past `rank + 5` cells the expression goes
**negative**, and nothing clamps it. The hit is applied by CODE 7
@2536, not JT 237 (JT 237 only damages the player):

| at | bytes | instruction |
|---|---|---|
| @2820 | `30 11` | `move.w (a1),d0` (damage) |
| @2822 | `91 68 00 02` | `sub.w d0,$2(a0)` (creature HP) |
| @2830 | `4A 68 00 02` | `tst.w $2(a0)` |
| @2834 | `6C 66` | `bge` (alive while HP ≥ 0) |

Nothing tests the sign, so a negative amount **raises** the
creature’s HP, uncapped, and the creature still enters the pain
state (3). The weakness double at @2708 doubles a heal too. A
creature at exactly 0 HP is alive. CODE 7 @2002’s case-0 hitscan
has no distance check (only case 4 tests `< $355` (853)).

Checked by running the code: `tools/check_claims.py
weapon_damage` (Walther, rank 0: 30, 24, 18, 12, 6, 0, −6, −12 …
per cell; rank 3 reaches 0 at 8 cells; knife 20 everywhere) and
`creature_hit` (100 HP hit by −6 → 106, state 3; 30 by 30 → 0,
alive; 10 by 30 → −20, state 4; a Phantasm ignores class `$40`).
Not yet observed in game.

### Accuracy

There is **no to-hit roll**. Hitting is purely geometric: JT 198
with width 0 is the centre column. With width 4 the window is `view+$8 / 4` either side of the centre
column, the middle half of the view. The Fragmentation cartridge and
every crystal but the Green and Yellow use it. It is a wider column,
not a random deviation. Walls stop the search only at width 0 (CODE 5
@12016), so the wide window also finds creatures partly behind a
wall. A creature wholly hidden has no span left (see **Depth** under
**Damage**). JT 150 during fire
writes `+$19E` (414) (the overlay), not aim.

**Hitscan modes (CODE 7 @2002).** The mode is `shot_mode` (CODE 7
@18510) for a gun, and crystal table `+4` for a crystal. Modes other
than 3 call JT 198 again and again from depth 0, near to far. JT 198
passes over every sprite whose object lacks `$4000` (16384), so items,
scenery and bodies never stop a shot. “Not a
creature” means @8178 gives −1: a live creature that is not in the
active list, so only one still asleep. “Takes the hit” means CODE 7 @2536
returns true. It returns false for a dead creature (state 4), and for
a gun-class hit (`$C0` (192)) on a creature immune to it whose catalog
`+$00` is set (only the Phantasm). Any other immune creature takes the
hit for 0, with no sound and no pain. A Sentinel takes every hit (see
**Immunity**). A hit taken ends a mode 0, 1 or 4 shot there, and fire
counts it (step 7) with its damage, 0 in these cases. The crystal roll
(@17466, one JT 150 draw) is drawn for each creature before CODE 7
@2536 is asked, so one that refuses still uses a draw; mode 3 draws
for every active slot, dead ones included. Non-creatures and gun-class
mode 2 hits draw nothing.

| mode | used by | width | targets | damage |
|---|---|---|---|---|
| 0 | guns but the knife and Frag | 0 | Near to far. Stops with no hit at a wall, at nothing, or at a non-creature. Goes on past a creature that refuses. Ends at the first that takes the hit. | @17570 at its depth |
| 1 | Blue, Orange, Black | 4 | Near to far. Skips non-creatures and refusals. Ends at the first creature that takes the hit. | crystal roll |
| 2 | M-79 with Frag (59), Violet | 4 | Every creature in the window | @17570 if class `& $C0`, else crystal roll |
| 3 | Green | none | Every active slot, 0 to player `+$216` − 1, seen or not | crystal roll |
| 4 | Survival Knife | 0 | The nearest target only, if it is a creature at depth under 853 that takes the hit | @17570 at its depth |

Other modes hit nothing. The result is true if any creature took the
hit. The damage reported for XP is the one hit's for modes 0 and 4,
and the sum for 1 to 3. JT 198 wants a depth strictly past the last
one, so of two targets at the same depth only one is found.

Checked by running the code: `tools/check_claims.py hitscan` makes 3,000
hits on all 17 types (CODE 7 @2536) and 2,500 shots from every gun load
and crystal; `player_fire` polls the trigger 15,451 times (timer,
bursts, rounds, reloads, empty magazines, shot counts, proficiency) and
discharges crystals until they shatter. No shipped type has a
double-damage class, so `hitscan` tests the doubling with made-up ones.

JT 260 loops `d7 = 0..4` over `+$C2` (194) / `+$D6` (214) using
the **same** 5-entry table index that fire writes. There is no
index mismatch.

### Projectiles

Player bullets are **hitscan**. The M-79 is hitscan too: the
three 40mm ids change only the base damage and the `$40` (64) /
`$80` (128) resist flag — there is no splash, no radius and no
falloff beyond the shared per-cell term.

`+$2DA` (730) is the **creature** projectile list, not the player's:
count `+$2D8` (728), at most 6, 16 bytes each. c below is the shooter
type's catalog record.

| off | holds |
|---|---|
| `+$0` | heading, 0–511 |
| `+$2` | bit 0: has reached the player's box |
| `+$4` | shooter's type (the cause for JT 237) |
| `+$6` | frame, 0 to `c+$58` − 1 |
| `+$8` | frame timer |
| `+$A` | object index |
| `+$C` | octile distance to the player, once bit 0 is set |
| `+$E` | shooter's active slot; 12 = none. When a slot goes, at death (CODE 7 @8280) or deactivation (CODE 7 @6134), CODE 7 @9176 sets its missiles' owner to 12 and lowers every higher owner by one, 12 included |

Record 5's `+$E` is player `+$338`. Removal shifts later records down
and never writes record 5, so it keeps its last value. The Player
window reads it for a weapon with no magazine (**Player window — field
to source**).

**Launch** (CODE 7 @8964, from CODE 7 @4654). With 6 in flight it does
nothing. The start point is the creature's position moved `c+$54`
sideways (CODE 7 @8868); heading = JT 148 from there to the player.
Type 8 fires two, 128 either side, both aimed from its own position,
so they fly parallel. `+$2`, `+$6`, `+$8` = 0; object = JT 157(start,
0, flags 7). No random draw: damage is rolled at impact. A shooter
does not start an attack while 6 are in flight (CODE 7 @4426): it
counts as a blocked shot. JT 157's −1 (all 500 objects in use) is not
tested: the record is still added, with object `$FFFF`, and the count
rises. The step then takes the 16 bytes before the object table (t3
doors 11–14) for its object and corrupts them and the cell chains. The
table can fill: each spawn adds an object and bodies keep theirs (the
shipped worlds hold up to 383). A port should launch nothing then.

**Step** (CODE 7 @354), each world tick after the creatures, same dt,
in list order (a removal closes the gap; order is kept). old = the
object's point.

1. `+$8 += dt`. Past `c+$5A`: `+$8` = 0, next frame, wrapping at
   `c+$58`.
2. b = JT 148(old − player). If `c+$3B`: heading += dt when
   JT 144(b − heading) > 256 (`$100`), else heading −= dt, wrapped.
3. v = 0 if `c+$4E`, else `[−1, −2, −1, 0, 1, 2, 1, 0][JT 144(b −
   heading − 32) >> 6]`. Descriptor `$C000 | (c+$04 & 63) << 7 |
   ((c+$56 + v × c+$58 + frame) & 127)`.
4. new = old + JT 145(heading, `c+$50` × dt); `c+$50` is 34 or 51.
5. Hit test old → new (below). A creature: it takes 2 × (`c+$3C` +
   JT 150 mod `c+$3E`), class `$40` (64), through CODE 7 @2536; remove.
   The player: set bit 0, `+$C` = JT 151(old, player).
6. Bit 0 clear and CODE 7 @5450(old, new) meets nibble 0 or 7 in a cell
   after old's: play `c+$44` at old (JT 162, args 2, 0) and remove.
   Doors do not stop it.
7. Bit 0 set: d = JT 151(old, player). If object flag `$2000` (8192) is clear
   or d > `+$C`: JT 237(`c+$34`, `c+$3C` + JT 150 mod `c+$3E`, `c+$46`,
   `+$4`) and remove. Else `+$C` = d.
8. Clear object flag `$2000`; JT 159 to new.

The cell drawer sets `$2000` on each object it queues (CODE 5 @17856,
depth over 51). So an unseen shot hurts as it meets the player's box;
a seen one flies through the player's point and hurts in the first
step that starts farther away. Walls no longer stop it then, and a
creature it meets first takes it. There is no lifetime.

**Hit test** (CODE 7 @4878). Active slots from the last down to 0, then
the player; the first hit wins. Skip the owner and creatures in state 4.
Boxes: ±113 (`$71`) around a creature's object, ±256 (`$100`) around player
`+$56`/`+$5A`. A creature is also skipped when old lies inside its box.
In 16.16: r = (target − old) << 16, h = half << 16, m = new − old.
For each axis with m ≠ 0, t = (r ∓ h) / m (`divs.l`), sorted, clipped
to 0..`$10000` (65536); a miss if that leaves no t (touching still
hits). An axis with m = 0 needs −h ≤ r ≤ h. A creature hit also needs
its `+$10` & mask (`c+$52`) ≠ 0, and not both class & `$C0` (192) and
its `+$00` ≠ 0.

Draws: none at launch or in flight; one at impact, then those of
CODE 7 @2536 or JT 237.

### Melee

The Survival Knife fires through CODE 7 @16404. Flat 20 internal /
2.0 displayed (`7E 14` at CODE 7 @17674), no rank or range term —
**if** CODE 7 @17570 reaches case 0. No child (`word2 == $FFFF`)
returns 0 before the switch. Reach: the target's depth (see **Depth** under **Damage**) must be
under `$355` (853), about 0.83 of a cell (`$400` (1024)) (CODE 7
@2104). Like a gun's, it is measured along the view's facing from the
last frame's eye, so it is a depth, not a radius. Earns XP through
JT 235 at index 0; t1 = t2 = 0 so the first hit promotes to
Expert, which for the knife is cosmetic since rank does not
apply.

### Reload

There is no player reload command. Reloading is attempted
whenever the rate-of-fire timer expires, not when you fire.
Autoload is CODE 7 @18678: find an acceptable magazine, destroy
whatever is in the weapon, move the new one in, set the timer
to w8 and the state to 2. With nothing to load, the empty
magazine is destroyed anyway. If the magazine came out of item
8, the Cedar Box, player `+$144` (324) is set to `$E10` (3600).
When that timer expires the box clones its remembered item (JT
227); see **Cedar Box** under Item catalog.

The reload sound w5 plays only here (CODE 7 @18738): JT 95(w5) on
channel 0, mode 0, at the player, once JT 225 has found a magazine and
before the old one is destroyed. A failed autoload, the knife (CODE 7
@18692 returns first) and a magazine put in by hand play nothing. No
other code reads w5.

**Which magazine (JT 225, CODE 6 @4858).** If the weapon’s loaded
magazine still has rounds, that one. Otherwise the first magazine in
inventory order that fits the weapon (catalog `w7`, see
**Compatibility**) and has rounds left, found by the tree walker
(@5838) from the inventory root. The walker descends into every
container, and weapons are containers, so a loaded spare gun of the
same kind gives up its magazine if it comes first. Returns −1 if
nothing fits, and 0 (record 0) if the weapon is not a container.
JT 218 then finds the magazine’s parent (the Cedar Box test), and
JT 226 finds the link word that points at it so it can be unlinked.
`tools/check_claims.py autoload_pick` checks the pick on hand-built
and 300 random inventories.

Firing empty produces JT 95 (w6) and no STR# message. STR# 1000[6] is
Use's refusal to ready a weapon with no loaded magazine (see **Use
effects (JT 214)**). The knife has no reload art (w11 = 0), so
reloading shows the idle frame.

### The Colt .45 bug

Item id 47 has a proficiency row and thresholds but **no** entry in
the 5-entry A5 `-$810` (2064) table. CODE 7 @18620 has no fallback: a4
would be left holding the item id 47 as a **pointer**, dereferenced
for the damage base, rate of fire and rank slot. With the shipped data
this never runs, because the Colt cannot be readied. Its only magazine
is the empty one it starts with (`dpin` 128 record 7, word 2 = 0), no
world item is an id 57, and the Cedar Box copies id and word 2
together. JT 225 wants word 2 ≠ 0 (CODE 6 @6844), so Use refuses with
STR# 1000[6] (CODE 6 @2330, @2506; see **Use effects (JT 214)**). The
crash in player reports needs a Colt magazine with rounds, which only
an edited save has. The weapon is unusable set dressing. A port that
keeps Use's check refuses the Colt the same way; it should not
reproduce the fault.

CODE 7 @17570 has a Colt case that jumps to the rank formula with d7
unset.

**M-16 (STR# 2006[4]).** Proficiency row and thresholds at A5 `-$A2C`
(t1 = 12000, t2 = 30000). No working weapon: catalog has only Broken
M-16 (id 25) and M-16 Magazine (id 56). No entry in the 5-entry A5
`-$810` (2064) table. Unlike the Colt (id 47, which Use refuses), the
M-16 is simply **absent**. Nothing in play writes `+$66` (102) index
4: JT 235 takes its index only from the weapon record’s `+2` (CODE 7
@16972), which never holds 4, so the slot keeps the new game’s rank 3
(Expert, experience 0) and the Progress panel always shows it. The one
other reader is `weapon_damage` (CODE 7 @17570, @17780):
`weapon_proficiency_slot` (@18992) returns 4 for an id not in the
table, so a readied Colt, which only an edited save allows, would take
the M-16’s rank.

---

## Creature AI

Creature catalog: A5 `-$104A` (4170), 17 × `$5C` (92), STR# 2001
index. Runtime record: player `+$218` (536), stride 16, count
`+$216` (534), cap 12. In the tick, a4 is this record (byte `+$2`
is state), not the world object.

### Catalog fields

| off | holds |
|---|---|
| `+$00` (0) | when non-zero, creature missiles of class `$40` / `$80` pass through it (CODE 7 @4878; tested with event `$C0` (192)) |
| `+$02` (2) | spawn flags (JT 241 ors `$8000` (32768) / `$4000` (16384)). The low bits meet the view’s object mask (view `+$18`): 7 for most types, so always drawn; 2 for the Invisible Wraith, drawn only with the IR goggles on; 1 for the Phantasm, drawn only with them off. These are for creatures JT 241 makes (respawns). Placed creatures carry their own bits in the object's flags: all 55 Wraiths have 2, but only the 3 Phantasms on level 11 have 1. The 11 on levels 4–6 have 7, so the goggles do not hide them (`check_claims.py draw_wake`) |
| `+$04` (4) | shape / sprite index; bit `$1000` (4096) marks a “greater” variant sharing art |
| `+$06` (6) | internal HP |
| `+$08` (8) | event-class mask (immunity) |
| `+$0A` (10) | double-damage mask |
| `+$0C` (12) | pain from guns: when 0, a hit of class `$40` or `$80` never starts pain (CODE 7 @3022). Set for Headless, Ghoul, Shocking Sphere, Skitter, Sentinel, Ghast, Stalker, Venomous Skitter |
| `+$0E` (14) | **walk speed** scale, stepped by dt through JT 145. Sentinel (type 11) and Stalker (type 14) are 0 and do not move. **Not** `+$50`. |
| `+$10` (16) | target bits: a creature’s missile can hit it only if they share a bit with the shooter’s `+$52` (CODE 7 @4878) |
| `+$12` (18) | death-splash damage: Nightmare 6, Greater Nightmare 12 (see **Death splash**) |
| `+$14` (20) / `+$16` (22) / `+$18` (24) | `'snd '` ids |
| `+$1A` (26) | byte: no facing views; the walk shows its triple's index (CODE 7 @6696). Shocking Sphere, types 8, 9, Sentinel, Stalker |
| `+$1B` (27) | byte: in state 0 the creature steps only when the walk frame advances, by the time since the last advance × `+$0E` (CODE 7 @6554–@6614). Headless, Ghoul, Zombie, Ooze, types 8, 9, 13, both Skitters, Sentinel, Ghast |
| `+$1C` (28) | no body: the object is freed (JT 158) when the death animation ends (CODE 7 @1680). Phantasm, Invisible Wraith, Shocking Sphere, type 8, Stalker |
| `+$1E` (30) | pain frame, held for all of state 3 (CODE 7 @3106) |
| `+$20` (32) | number of corpse frames after the death animation; a body takes one at random, JT 150 % `+$20` (CODE 7 @1724). CODE 7 @3358 names a body by them |
| `+$22` (34) | stand-anim triple (state 1): index, count, period. Its index is also a sleeping creature's frame (JT 241) |
| `+$24` (36) | **not a field** — middle word of the `+$22` triple |
| `+$26` (38) | **not a field** — third word of the `+$22` triple |
| `+$28` (40) | walk-anim triple (state 0): index, count, period; five facing views (see **States 0 and 1**) |
| `+$2A` (42) / `+$2C` (44) | walk-anim count / period; also seed runtime `$4` / `$6` at activate |
| `+$2E` (46) | death-anim triple (index, count, period) |
| `+$30` (48) | death-anim count |
| `+$34` (52) | attack **damage class**: JT 237's first argument, which picks the flash (see **Palette effects**). Start of the attack record CODE 7 @4654 reads: `+$34` class, `+$38` melee flag, `+$3C` / `+$3E` damage, `+$42` sound. **Not** an aggro radius, and not the death-message cause |
| `+$36` (54) | **attack period**: the creature attacks when runtime `+$08 >` catalog `+$36`. **Not** `+$58` / `+$5A` |
| `+$38` (56) | attack gate: `!= 0` selects melee (Phantasm, Shocking Sphere, Ghast); else CODE 7 @8964 projectile |
| `+$39` (57) | attack gate (skip CODE 7 @4654 from state 2 when set) |
| `+$3A` (58) | attack gate (require JT 151 `<= $400` (1024) before state 2) |
| `+$3B` (59) | projectile homing: each step its shot turns dt toward the player (CODE 7 @502). Only type 15 |
| `+$3C` (60) | damage addend |
| `+$3E` (62) | damage RNG divisor. JT 150's 16-bit result, zero-extended, is divided by `+$3E` with `divsl.l` and the remainder added (CODE 7 @4744–@4762): `damage = +$3C + (JT 150 mod +$3E)` |
| `+$40` (64) / `+$42` (66) | `'snd '` ids (attack) |
| `+$44` (68) | sound when a wall stops its projectile (CODE 7 @978) |
| `+$46` (70) | hit sound: JT 237's third argument when a projectile hits (CODE 7 @354) |
| `+$48` (72) | attack-anim triple |
| `+$4E` (78) | its projectile has one view: sprite `+$56` + frame (CODE 7 @572). Types 0, 3, 10, 15, 16 |
| `+$50` (80) | **projectile** speed via JT 145 (34 or 51 on the types that shoot). **Not** walk speed |
| `+$52` (82) | the hit mask of its missiles, matched against `+$10` (CODE 7 @4878): 2 for most shooters, 1 for types 10 and 16 |
| `+$54` (84) | sideways offset of the point its attack leaves from (CODE 7 @8868): Ghoul −256, Zombie 146, Ooze and type 13 −204, others 0 |
| `+$56` (86) | first frame of its projectile's middle view, seen head-on or tail-on (CODE 7 @582) |
| `+$58` (88) | its projectile's frames per view: the frame count, and the stride between views |
| `+$5A` (90) | its projectile's ticks per frame |

Every catalog word is now named. `+$24` is not an independent field.

**Zero divisors.** The random ranges divide by `+$20`, `+$2A`, `+$2C`,
`+$36` halved and `+$3E`. None reached is 0: `+$3E` is 0 only for the
Sentinel and Stalker, whose `+$34` = −1 refuses every attack before
any roll (CODE 7 @4376); `+$20` is 0 only where `+$1C` frees the
object instead (types 2, 6, 7, 8, 14) and on type 9, which nothing can
kill. `+$2A` is at least 1, `+$2C` at least 5 and `+$36` at least 30.
The code has no guard against 0.

**Immunity.** CODE 7 @2536 ignores a hit whose event class is set in
`+$08` and doubles it when the class is set in `+$0A`. Classes `$40`
and `$80` are the gun classes: CODE 7 @2002 takes damage from
`weapon_damage` (@17570) only when `class & $C0`. Type 11 (Sentinel)
is hard-coded at @2536 to take damage only from class 1. Any other hit
on it first becomes class `$40` (64) with damage 0 (CODE 7 @2630): it
plays the pain sound `+$14` (10600), leaves HP alone and returns true.
If that hit starts pain (see **Pain**: not in state 3, guard bit
clear), @2536 also calls @4214: player `+$18A` = its cell, `+$18E` =
that cell’s `type_addl − $88`, and `+$190` = 6, counted down by the
adjusted delta `m` of JT 248 (CODE 7 @9298), stopping at 0. While
`+$190` runs, the cell drawer (CODE 5 @17190 → CODE 5 @16648) adds a
full-height tint (see **Tint spans**) across that cell: for side 0 or
2, at x `+$100` or `+$300` within the cell, running along y; for side
1 or 3, at y `+$300` or `+$100`, running along x. All nine Sentinels
(L16–L18) stand on trigger cells with `type_addl` 137–139, which the
trigger switch ignores; the value only sets the panel’s side. DATAINIT
values (A5 `-$104A` + type × `$5C`):

| type | STR# 2001 | `+$06` HP | `+$08` immune | `+$0A` double |
|---:|---|---:|---|---|
| 0 | Nightmare | | `$0001` | 0 |
| 1 | Headless | | 0 | 0 |
| 2 | Phantasm | | `$00C1` (guns) | 0 |
| 3, 4 | Ghoul, Zombie | | 0 | 0 |
| 5 | Ooze | | `$0008` | 0 |
| 6 | Invisible Wraith | | `$0011` | 0 |
| 7 | Shocking Sphere | | `$001D` | 0 |
| 8 | *(blank)* | 12000 | 0 | 0 |
| 9 | *(blank)* | 5500 | `$FFFF` | 0 |
| 10, 11 | Skitter, Sentinel | | 0 | 0 |
| 12 | Ghast | | `$0001` | 0 |
| 13 | *(blank)* | 240 | `$FFFF` | 0 |
| 14 | Stalker | | `$FFFF`; JT 246 rewrites it | 0 |
| 15 | Greater Nightmare | | `$0041` | 0 |
| 16 | Venemous Skitter | | 0 | 0 |

So type 8 is killable by anything, and types 9 and 13 by nothing.
The Sep 19 chat matched the three blank types to the hint book’s
“Special Monsters”: 8 Big Blue Meanie, 9 Giant Purple Mutant
Hellbeast (cannot be killed), 13 Green Ooze (immune to everything).
The masks agree; the names are the hint book’s, not the game’s.
The low classes are the crystals: `$01` Green, `$04` Orange, `$08`
Blue, `$10` Violet, `$20` Black (crystal table `+2`; see **Damage**). Type 14 and JT 246: see **Level 24 and the
endgame**.

An earlier pass named `+$50` “motion scale, per-tick move via
JT 145” and `+$58` / `+$5A` “period vs runtime `+$06` / `+$08`”
as if those runtimes were the creature’s. Both are **wrong**.
See **Disproven**.

### State machine

State is runtime `$2(a4) & $3F` (63). Only values 0–4 are used.
Dispatch is in the creature tick at CODE 7 **@1434**, not @6460.
@6460 is the walk / anim body for states 0 and 1 only.

```
@1434  70 3F              moveq   #$3F, d0          ; $3F (63)
@1436  C0 2C 00 02        and.b   $2(a4), d0
@1440  0C 00 00 04        cmpi.b  #$4, d0           ; $4 (4)
@1444  62 00 01 68        bhi.w   skip
@1458  4E FB 10 00        jmp     $5B4(pc,d1.w)     ; $5B4 (1460)
```

Table raw at CODE 7 @1462, `jmp` base CODE 7 @1460: `00 0C 00 0C 00 28 01 26 00 7C`.

| state | hex | table | target | does | exits |
|---|---|---|---|---|---|
| 0 | `$00` (0) | `00 0C` | @1472 → @6460 | walk, anim `+$28`, facing views | to 1 on a tick it does not move (CODE 7 @6872); to 2 on attack |
| 1 | `$01` (1) | `00 0C` | @1472 → @6460 | stand, anim `+$22`, front view | to 0 on a tick it moves (CODE 7 @6678); to 2 on attack |
| 2 | `$02` (2) | `00 28` | @1500 | attack, anim `+$48` | to 0 when CODE 7 @6328 completes |
| 3 | `$03` (3) | `01 26` | @1754 | pain, timer `$6` | to 0 when the timer goes negative |
| 4 | `$04` (4) | `00 7C` | @1584 | death, anim `+$2E` | @8280 removes the slot |
| 5–63 | — | — | `@1444 bhi` | unused | never entered |

The two bits masked off by `$3F` (63):

| bit | mask | holds |
|---|---|---|
| 7 | `$80` (128) | path-dirty. Set at activation (@5998 writes `$80` (128)), on level load (JT 244) and on every player cell change (@11344). The next tick runs JT 16 into `$3(a4)` then `andi.b #$3F` (63) at @1346. @8076 preserves it: `($2 & $80) \| new_state`. See **Pathing and movement** |
| 6 | `$40` (64) | pain guard. Cleared at every tick start (`andi.b #$BF` (191), @1226). Every state 3 tick, the last one included, sets it when JT 150 is odd (@1784–@1800). While set, a hit of class `$40` or `$80` does not start pain (@3044). It matters only on the tick after pain ends |

State writers: @5998 (spawn 0, `$2 = $80`); @8076 from @1574 (0),
@1774 (0), @2864 (4), @3066 (3), @4538 (2), @6678 (0), @6872 (1).

**States 0 and 1 (CODE 7 @6460).** State 0 walks, state 1 stands.
Runtime `+$4` is the frame, `+$6` the frame timer, `+$8` the attack
counter, `+$A` the heading. Each tick, with `dt` the world delta:

```
tri = state 0 ? +$28 : +$22                 # index, count, period
+6 += dt; +8 += dt; step = dt × +$0E
if +6 >= tri.period:
    if +$1B and state 0: step = +6 × +$0E
    +4 += 1; +6 = 0; if +4 >= tri.count: +4 = 0
if +$1B and state 0 and the frame did not advance: moved, no step
else if $3 != $FF: moved = walk(step)       # CODE 7 @6976; false when @7392 refuses
else: not moved
if moved:  state 1 → 0, tri = +$28; base = view(tri), or tri.index if +$1A or $3 = $FF
else:      +8 += dt again; state 0 → 1, tri = +$22; base = tri.index
if +8 > +$36: attack (CODE 7 @4288)
frame = +$48 if the attack started, else base + +4
```

A state change (CODE 7 @8076) zeroes `+$4` and `+$6`. `view`:
`s = wrap512(JT 148(creature − player) − +$A − 32) >> 6`; s = 1:
index − 2 × count; 2: index − count; 4: index + count; 5: index +
2 × count; 0, 3, 6, 7: index. Walking at the player is s = 3. There
are no back views.

**Animations.** Stand and walk loop. Attack (`+$48`) and death
(`+$2E`) run once through CODE 7 @6328: when the timer reaches the
period the frame advances and the timer goes to 0, losing the
excess. The advance onto the last frame lands the attack; the
advance past it ends the state and holds the last frame. Pain shows
the one frame `+$1E`. Waking (CODE 7 @5886) sets `+$4` = JT 150 %
`+$2A` and `+$6` = JT 150 % `+$2C`.

**Attack counter `+$8`.** Waking sets `(+$36 >> 1) + JT 150 %
(+$36 >> 1)`. It grows only in states 0 and 1, by dt a tick and by
dt more on a tick the creature did not move, so a blocked creature
attacks twice as often. Over `+$36` it tries to attack: a refused
attack halves it (CODE 7 @4640), an attack sets JT 150 % (`+$36` / 2)
(@4566).

### Detection

360 degrees. No view cone: absolute deltas only. **No line-of-sight
test on waking.**

The engine uses **two different distance metrics**. A port that
uses one everywhere will get wake ranges wrong.

| metric | formula | site | used for |
|---|---|---|---|
| Manhattan | `abs(dx) + abs(dy)`, summed by the caller from two calls to JT 331 (CODE 14 @4), which is a one-argument `abs` | CODE 7 @3578 / JT 245 | creature **wake** |
| Octile JT 151 | `min + (max >> 1)` | CODE 4 @1362; CODE 7 @3242 | player-step **revert** (`< $154` (340)) |

Wake thresholds are immediates, not catalog fields. Deciding
bytes: CODE 7 @3652 `jsr` JT 331; CODE 7 @9440 `pea.l $2000` (8192); @11468
`cmpi.w #$2` (2).

| threshold | hex | cells (1024/cell) | when |
|---|---|---|---|
| 8192 | `$2000` | 8 | JT 249 rest step (flag 0: skips creatures standing in nibble-8 cells), and every Use of the Alien Pipes (JT 214, flag 1) |
| 2560 | `$0A00` | 2.5 | JT 242 (CODE 7 @190), from the cell drawer (CODE 5 @17446) for each sleeping creature in a walked cell, while A5 `-$1BCA` is set (always). Wakes that creature, then every sleeping creature less than 2560 from it (JT 245 flag 1). See **Wake by drawing** |
| 2 cells | — | 2 | player step (JT 250): cell Manhattan `<= 2` activates, `>= 8` drops (CODE 7 @11344) |

**Sight ray (CODE 7 @5450)**, from point a to point b. It stops only
on nibble 0 (void) and nibble 7 (pillar). **Doors do not block
sight**; a creature can see and shoot through a closed door.

```
if cell(a) == cell(b): clear
dx = b.x − a.x; dy = b.y − a.y                # 16-bit
dx < 0: sx = −1, ex = a.x & $3FF; else sx = 1, ex = $400 − (a.x & $3FF); dx = |dx|
y likewise: sy, ey, dy
tx = ex × dy; ty = ey × dx                    # 32-bit
loop:
    if ty > tx: x += sx; tx += dy << 10
    else:       y += sy; ty += dx << 10       # a tie steps y
    if the cell's nibble is 0 or 7: blocked
    if the cell is cell(b): clear
```

The start cell is never tested; the end cell is. Both ends are always
on the grid and every step moves toward b, so the ray never leaves the
rectangle between cell(a) and cell(b). JT 171 has no bounds test and
needs none.

JT 245 has exactly three callers: the Alien Pipes (CODE 6, in JT
214), JT 242 and the rest step. Opening a door does **not** wake
creatures; the Pipes do, whether or not they open a door.
**Gunfire does not** either — there is no call from CODE 7 @16404 into
the wake path. In practice a creature wakes when its cell is walked,
when the player steps within 2 cells, when the Pipes are played
within 8 cells, or during rest. That matches the user’s experience
of the game (2026-12-01): waking feels like line of sight only, and
gunfire does not wake creatures.

**Wake by drawing.** CODE 5 @17190 takes each object of a walked
cell in this order: JT 146 into `depth` and `lat`; if its flags have
`$8000` (32768), a sleeping creature, JT 242 (@17446); the near clip
(`depth <= 51`, @17454); the span; the object mask (`view+$18`,
@17804); flags `|= $2000`. There is no screen-edge test, and
occlusion (JT 196) comes after the walk. So the wake test is the
cell walk alone (see **View triangle and cell walk**): a sleeping
creature wakes when its cell is in the triangle's rows and the walk
reaches it through non-void cells. Closed doors and pillars do not
stop the walk, so creatures behind them wake. Nothing need reach the
screen: the Invisible Wraith (flags 2) wakes with the IR goggles
off, a level 11 Phantasm (1) with them on, and a creature in the eye's cell
wakes even behind the eye. The reach is the light: 7 cells with the
goggles, 5 with the flashlight, 3 with neither. A port that draws
differently must still run the original walk for this test.
`check_claims.py draw_wake` compares the creatures awake with the cells
walked in 176 views, goggles on and off, and wakes a Wraith through a
shut door from 3 cells with no light and 5 with the flashlight.

Deactivation is CODE 7 @6134: free its route (JT 18) unless `$3` is
`$FF`, mark object `+$A` with `$8000` (32768), renumber missile owners
(CODE 7 @9176) and remove the slot from player `+$218` (536), the
later slots moving down one. The t0 record stays. A creature that
loses the player is **removed** from the active list; it does not idle
in place.

### Pathing and movement

Checked by running the code: `tools/check_claims.py creature_path`
runs JT 16 on the shipped levels (Maps records, `dpin` 128 door
states, real creatures for crowding) and compares every route with
the model below — eight named cases and 1,000 random pairs over all
25 levels, with the active creatures moved into the search window
(crowding changes 75 of the 545 routes). No route differs.
`check_claims.py creature_tick` runs the whole tick (CODE 7 @1188) and
the missile step for 25 crowds on the shipped levels: routes, walking,
standing, attacks, pain, death and removal all match the rules here.

**When a creature re-paths.** Runtime bit 7 of `$2` is “path
dirty”. It is set at activation (CODE 7 @5998), for every active creature
on level load (JT 244, CODE 7 @1938, which also sets `$3 = $FF`),
and for every active creature **each time the player enters a new
cell** (@11344, from JT 250). On a later tick (CODE 7 @1188) the
creature stores its own cell as the first waypoint (runtime `+$C`
/ `+$E`), clears the bit, frees its old path (JT 18) and calls JT 16
(creature cell, player cell) into `$3`. With no route it is
**deactivated** (@6134) and goes back to sleep. After the first re-path
in a tick that finds a route, a later dirty creature that still
holds a route keeps it and stays dirty until a later tick (CODE 7
@1200, @1302–@1312, @1432). A creature with no route (`$3 = $FF`)
always re-paths.

**JT 16 (CODE 1 @2164)** returns a path record index or −1:

1. **Window (@2444).** Fails if the two cells are 8 or more apart
   on either axis. Otherwise an 8 × 8 window with origin `min −
   (8 − span) / 2` per axis, clamped to 0..24. Each cell is blocked
   (8) if its nibble is 0 (void), 3 (level change) or 7 (pillar), or
   if it is a door (2) with position `> $200` (512) or command `== 2`
   (@2688, the JT 161 rule); every other cell is open (`$80`),
   including nibble 5 (the cut secret doors). **Wall words are never
   read.**
2. **Crowding (CODE 1 @2766).** Each active creature standing on an open
   window cell adds 1 to it.
3. **Flood (CODE 1 @2926).** Breadth-first from the creature (marked 9) to
   the player (10). Neighbours are tried N, W, E, S, NW, NE, SW, SE.
   A newly reached cell is marked with the direction it was entered
   by: 0 N, 1 NE, 2 E, 3 SE, 4 NW, 5 W, 6 SW, 7 S (`code ^ 7` is
   the reverse). A cell holding k creatures waits k extra rounds in
   the queue before it expands: crowded cells cost more but are not
   blocked. A diagonal checks only the window edge, not its two
   corner cells. JT 174 (CODE 4 @6820) short-cuts the same cell.
4. **Trace (CODE 1 @3776).** Takes a free record from the 12 × 32 bytes at
   A5 `-$9B4` (allocated by JT 14, freed by JT 15 / JT 18; `+0` next
   step, `+2` length, `$FFFF` free, `+4` steps). Walks back from the
   player’s cell. A straight step is kept. A diagonal becomes two
   straight steps (vertical part A5 `-$9F4`, horizontal part `-$9E4`):
   vertical first, unless the cell that order passes through is
   blocked, then horizontal first — the other corner is not checked.
   More than **28 steps** fails. The steps are reversed in place.

Offsets per direction code are A5 `-$9C4` (dx `0, 1, 1, 1, −1, −1,
−1, 0`) and `-$9D4` (dy `−1, −1, 0, 1, −1, 0, 1, 1`).

**Following the route.** The walk (CODE 7 @6976) moves along heading
`+$A` (10) by catalog `+$0E` × dt through JT 145. Only @7392 can
refuse a step. It measures from the point the step would reach, by
octile (`min + (max >> 1)` of 16-bit deltas), and refuses, in this
order: a Green Ooze (type 13) while the player is poisoned (`+$13E`);
another active creature under 340 (`$154`) unless the step moves away
from it; the player at 425 or less (`< $1AA` (426)), so creatures stop
about 0.4 cell short. Moving away is judged on the step's longer axis
(either on a tie): the distance to that creature on that axis must
grow without the step passing it, so stepping away from a creature that
was level on that axis counts (CODE 7 @7810–@7834). There is **no wall, void or
cell-type test** on creature movement. After each step it takes (a
refused step tests nothing), the walk tests the point reached (CODE 7
@7072–@7248). When that point is a quarter-cell into the waypoint cell
on both axes (sub-cell `> $100` moving east / south, `< $300` moving
west / north, or past the cell), CODE 7 @7284 calls JT 17 to advance
the waypoint by the next step and points the heading at its centre (JT
148) from that point, in the same tick. For this test headings 128–384
count as west and the others as east; 0–255 as south and 256–511 as
north. A cardinal heading leaves the creature within about 22 units of
the waypoint's centre line on the other axis, so that axis always
passes. A new route is aimed at once: re-path calls @7284 right after
JT 16 (CODE 7 @1426). At the end of the route JT 17 frees the record
and `$3` becomes `$FF`.

Consequences:

- Creatures pass through the **secret doors**, as the player can
  (L3 (15,6), (5,28), (8,28); L4 (23,29); L5 (21,23);
  L14 (3,28)): nibble 5 is open to the pathfinder and nothing tests
  the walls around them. They are the only places in the game where
  a type-32 wall separates two cells the pathfinder treats as open
  (ten edges on L3–L5). Checked: L3 (15,5) → (15,7) routes S, S.
- At the **31 diagonal pinches** (two open cells touching only at a
  corner, both other cells blocked: L12 4, L13 4, L24 23), a route
  can step through a blocked cell. Checked: L12 (15,15) → (14,16)
  routes W into void (14,15), then S.
- A route through an open door is followed even if the door closes
  later (see below).
- A player 8 cells away on either axis, or unreachable inside the
  window, sends the creature back to sleep.
- Twelve path records match the cap of 12 active creatures.

A port that moves creatures freely, or tests walls the original
does not, will not match: the route model above decides where they
can go.

Creatures **cannot open doors**: no door-command writer on the
creature tick, and JT 16 @2688 (`cmpi.w #$200` (512), `$2(a2)`)
refuses a closed leaf. A path computed while the leaf was
passable is stepped **without** a second check — staleness, not
an open-door capability. Because every player cell change
marks every creature dirty, a stale route lasts only until the
player moves to another cell.

### Attack

CODE 7 @4288 when runtime `+$08 >` catalog `+$36`. Melee if `+$38 != 0`
(Phantasm, Shocking Sphere, Ghast), else a projectile via CODE 7 @8964.
Damage `= +$3C + (JT 150 mod +$3E)`, damage class `+$34`
(the flash colour; see **Palette effects**).
Creature damage **is** randomised; player damage is not.

**Gates.** The attack leaves from the creature's position moved
sideways by `+$54` (CODE 7 @8868). It is refused when:

1. the sight ray (CODE 7 @5450) to the player is blocked;
2. `+$34` is −1 (Sentinel, Stalker);
3. it is type 13 and the player is poisoned (`+$13E`);
4. it shoots (`+$38` = 0) and 6 creature missiles are in flight
   (player `+$2D8`), or the missile sweep (CODE 7 @4878, class
   `+$34`, mask `+$52`, its own slot skipped) from that point to the
   player meets another creature;
5. `+$3A` is set and JT 151 from that point to the player is over
   `$400` (1024) (Phantasm, Shocking Sphere).

Otherwise it enters state 2. It lands at once (CODE 7 @4654) when
`+$39` is set (Phantasm, Shocking Sphere) or the attack animation
has one frame (`+$4A` = 1: both Skitters); else `+$40` plays and it
lands when that animation reaches its last frame. The Ghast is
melee without `+$3A`: it strikes from any distance in sight.
`check_claims.py creature_attack` checks the gates, the sight ray, the
sweep and the missiles' flight.

| type | kind | internal | displayed (÷10) |
|---|---|---|---|
| Headless (1) | projectile | 7–9 | 0.7–0.9 |
| Nightmare (0) | projectile | 15–19 | 1.5–1.9 |
| Ghast (12) | melee | 30–39 | 3.0–3.9 |

### Death and respawn

**Pain (CODE 7 @2536).** A hit that leaves HP at 0 or more plays a
sound (class 4: 10130, class 8: 10120, else `+$14`) and starts pain,
unless it is class `$40` or `$80` and `+$0C` is 0, the creature is
already in state 3, or the pain guard (bit 6) is set. Any other
class starts pain even in state 3, restarting it. Pain is state 3
with timer `+$6` = 90 (`$5A`) for class 8, which leaves the frame as
it was; otherwise the frame becomes `+$1E` and the timer is 45
(`$2D`) for class 4, else 6. Each tick takes dt off the timer; below
0 the creature goes back to state 0 (CODE 7 @1758). The tick never
changes the frame in state 3.

**Death.** A hit that leaves HP below 0 plays `+$16`, sets state 4 and
checks the death splash. The tick plays `+$2E` once. When it ends
(CODE 7 @1608): sound `+$18`, flags bits 4–7 and `$4000` (16384)
cleared, and CODE 7 @8280 removes the creature, in this order: frees
its route (JT 18) unless `$3` is `$FF`; lowers by one the t0 index of
every active slot naming a later t0 record; counts the kill; renumbers
missile owners (CODE 7 @9176); moves the later t0 records and the
later active slots down one each, order kept; lowers both counts. It
leaves the object. Then, if `+$1C` is set, the object is freed (JT
158); otherwise it stays as a body with frame
`+$2E + +$30 + JT 150 % +$20`, one of the corpse frames at random. A
creature in state 4 takes no hits (@2668) and missiles pass it
(@5040).

**Class `$20` (32).** Unless immune, a class `$20` hit does nothing
while HP > damage. Otherwise: sound 10590, flags bits 4–7 = 3,
`$4000` cleared and CODE 7 @8280 at once (@2800). No death
animation, no `+$16` or `+$18`, no splash; the object keeps the
frame it had, even when `+$1C` is set.

Kill count at player
`+$EA` (234) `+ type*4`. **No drop, no score (`+$0A`), no treasure
(`+$0C`)** — with one scripted exception on level 24 (the Alien
Gemstone; see **Level 24 and the endgame**). The body is **not** a
nibble-6 corpse; corpse sectors are unrelated to dead creatures.

**Death splash.** At the hit that takes a creature's HP below 0
(CODE 7 @2868), if catalog `+$12` is not 0 and JT 151 from its object
to the player (`+$56`) is below `$300` (768), the player takes JT
237(class 64, `+$12`, no sound, cause `$15` (21)). Only the
Nightmare (6) and Greater Nightmare (12) have `+$12`. It fires once,
at the killing hit, whoever made it; not when the death animation
ends, and never for a class `$20` kill. STR# 1003[21] is its death
message.

Respawn is CODE 7 @14300(roll, flag). JT 250 calls it through CODE 7
@14254 with flag 0, so on every player cell change and on arrival at
a level; JT 249 calls it with flag 1 each rest step, after its wake.
Each draws one JT 150 number r: roll = `(r ^ (r >> 8)) & 255`.

1. Slots 0, 1, 2 of `monster_list` in order. Skip type −1. If roll ≥
   frequency, roll −= frequency and go on; on level 24 with flag 0, do
   the same. Otherwise spawn this slot's type and stop. So each slot
   has a frequency / 256 chance, and at most one creature comes per
   call.
2. Radius R: 2 for flag 1 on levels 13 and 24, else JT 239's light
   distance (7 goggles, 5 flashlight, 3).
3. Up to 16 tries of three draws a, b, c: dx = a & 1 ? R : −R,
   dy = (b mod (2R + 1)) − R, swapped if c & 1. The cell is the
   player's cell + (dx, dy), on the ring R out. Off the 32 × 32 map:
   draw again without using a try. The try fails unless the cell is
   type 1 and no object in its chain has flag `$4000` (a live
   creature).
4. JT 241 at the cell centre; if it works, activate it (CODE 7 @5886).
   Return either way.

Respawn itself has no cap. JT 241 refuses when the level's creature
list (world `+$0`) holds 60. The 12 is the active list: at 12, the
new creature replaces the active one farthest from the player
(JT 151) if that one is farther, and otherwise stays asleep. Flag 1
differs only by spawning on level 24 and by R = 2 on levels 13 and
24. Draws: the roll; 3 per try, redraws included; 3 for the
activation (none if it stays asleep).

Checked by running the code: `tools/check_claims.py respawn` makes 3,000
rolls and 416 deaths on levels 23 and 24; `leftovers` covers the wake
and sleep ranges, waypoints and missile hits.

---

## Interface windows

PID is Mac Toolbox windows, not a Marathon HUD. There are **no
WIND** resources. All four main panels are `_NewCWindow`
(`AA 45`) in CODE 3, with refCons identifying them. Inventory is
its own window. Health / Power / Progress / Weapon Proficiencies
are on the Player window. REST / SEARCH / MAP are controls on
the Messages window, not a fifth panel. The three labels are
**STR# 2010**, loaded at CODE 3 @9946 via @17836
`_GetResource('STR#', 2010)` (`48 78 07 DA` / `2F 3C 53 54 52
23` / `A9 A0`). DITL 2013 does **not** name them. DITL 2013
is ALRT 2007’s first-search tutorial (614 bytes, 5 items: OK +
four static texts about clicking Search in the Message Window;
ALRT +8 = `$07DD` (2013)). The four panels are `_NewCWindow`,
not built from a DITL. DITLs supply modal dialogs and alerts
(ALRT / DLOG `itemsID`). They do not attach to the four panels
and they do not feed those three control titles. Raw dumps:
`out/UI_RESOURCES.md`, `out/loose-ends.txt`.

| Panel | Creator | A5 ptr | refCon |
|---|---|---|---:|
| view | CODE 3 @13312 | `-$1586` (5510) | `$80` (128) |
| messages | CODE 3 @9618 | `-$158E` (5518) | `$81` (129) |
| inventory | CODE 3 @1338 | `-$1592` (5522) | `$82` (130) |
| player | CODE 3 @6304 | `-$1596` (5526) | `$83` (131) |

The Windows menu items 1–4 map to `$80` (128) / `$82` (130) /
`$81` (129) / `$83` (131).

**Behaviour common to the panels.**

- No window has a close box: every `_NewCWindow` passes goAwayFlag 0,
  so JT 126, which would hide the Inventory, never runs.
- A click in a window that is not in front both brings it forward and
  acts (JT 124, @12080 calls `_SelectWindow` and then handles the
  click): one click on REST, SEARCH, MAP, DROP, EXAMINE or an
  inventory row does the action.
- Messages, Inventory and Player drag with `_DragWindow`, limited to
  the main screen. The View has its own drag (@15576): a grey outline
  of the whole window, kept on the game screen with its content at
  least 10 pixels below the top, moving in steps of 4 pixels across.
- Saved window positions (JT 116, @13054) are used only if the View
  lies wholly on the game screen (its `gdRect`, menu bar included;
  edges allowed) and the others, with 20 pixels added above the
  content (none at the sides or bottom), lie wholly in GrayRgn;
  otherwise a window gets its default place. An empty saved rect also
  gets the default.
- Each panel window carries a record at window `+$9C`: `+0` scroll bar,
  `+4` row-draw callback, `+8` scroll offset in pixels, `+$A` content
  height (13 per row + 4), `+$C` row count, `+$10` header height (20,
  20, 68), `+$12` width, `+$14` visible list height, `+$16` list width
  (window width − 15), `+$18` button count, `+$1A` a pointer to the
  buttons, 72 bytes each (title, state at `+$42`: 0 up, 1 pressed, 255 disabled; left `+$44`,
  width `+$46`).
- The header buttons are drawn by the game, not the Control Manager
  (@21020): 16 pixels tall, face #DDDDDD (#555555 pressed), a #333366
  / #CCCCFF double frame. They are laid out from the right (@21536):
  each is its title's StringWidth (font 1, size 10) + 14 wide, the
  first ending 2 pixels from the window's right edge, 2 pixels apart,
  top at (header − 16) / 2. The label is at (left + 7, top + 12),
  black up or pressed, #777777 when disabled. A disabled button
  ignores clicks; the Inventory greys EXAMINE and DROP with nothing
  selected.
- The colours come from a table at A5 `-$6F8` that JT 261 refreshes at
  start-up and on every update from the System 7 window colours
  (`wctb` 0) and the user’s highlight colour, so they follow the Color
  control panel; without them it keeps lavender defaults. The
  inventory selection is painted in the highlight colour behind the
  name only.
- Scrolling: an arrow click moves 13 pixels (one row), a page click or
  Page Up / Page Down half the visible list. The scroll bar shows only
  while the window is in front. Holding an arrow or page area repeats
  with no delay of the game's own: the action procedure (CODE 3
  @20494) runs each time `_TrackControl` calls it, as long as the
  button is held.

### Layout

A panel with no saved rect (or one CODE 3 @13054 rejects) gets a default
built from the game screen: `-$159A` (5530), a GDevice handle,
`+$22` (34) its `gdRect`. With W and H the screen’s width and height
and m = MBarHeight (low memory `$BAA`) when that device is
`_GetMainDevice` (trap `$AA2A`), else 0, each creator sets a rect
at (0, 0), offsets it as below, then offsets it by (gdRect left,
gdRect top + m). `_SetRect` is Pascal order (left, top, right,
bottom); a packed long’s **high** word is the bottom, not the
right.

If W > 512 (`cmpi.l #$200`), the layout is fixed whatever the
screen size:

| Panel | size | offset |
|---|---|---|
| view | 384 × 288 | (4, 23) |
| messages | 384 × 119 | (4, 336) |
| player | 238 × 184 | (396, 23) |
| inventory | 238 × 223 | (396, 232) |

If W ≤ 512 it follows the screen (`/ 2` truncates):

| Panel | size | offset |
|---|---|---|
| view | 272 × 204 | (0, 18) |
| messages | 272 × (H − 242 − m) | (0, 242) |
| player | 238 × ((H − 42 − m) / 2 + 2) | (W − 238, 18) |
| inventory | 238 × ((H − 40 − m) / 2 − 1) | (W − 238, (H − 40 − m) / 2 + 40) |

The View, default or saved, is then cut to the limit `-$15A2` (see
**The view window**) when that is narrower: width = limit, height =
limit × 12 / 16 (CODE 3 @13488).

On a 640 × 480 main screen (m = 20) the content rects are view (4,
43, 388, 331), messages (4, 356, 388, 475), player (396, 43, 634,
227) and inventory (396, 252, 634, 475). The composition closes
exactly: `4 + 384 + 8 + 238 + 6 = 640` across, and both columns run
from 23 to 455 below the menu bar. The view being 384 × 288 is the
only reading that satisfies the engine’s 4:3 requirement.

Three numbers describe the wide layout: margin 4, gap between
stacked panels 6, title bar 19. The top row, 23 below the menu bar,
is `4 + 19`, and the 25 between stacked panels is `6 + 19`. The
column gap is 8. The right margin is 6, not 4, and the columns stop
5 pixels above the bottom of a 640 × 480 main screen.

procID 0, 1 or 8 on every `_NewCWindow` site — never
`16 * 128` (2048). Observed: procID 8 (grow/zoom) on view,
inventory, player; procID 0 on messages. Titles: view = the
level name from STR# 2018; inventory / messages STR#
2012[0]/[1] (`Inventory`, `Messages`); player = save name at
`+$04`, default STR# 2012[3] `Untitled Game`. STR# 2012[2] is
`Pathways Into Darkness`.

**WDEF 128** (2,102 bytes) is the game’s own window definition, used
only by the Saved Games dialog. JT 139 passes procID `$805` (WDEF 128,
variant 5) to `_NewCDialog` (CODE 3 @21852) and switches to the
built-in movable modal, procID 5, only when `SysEnvirons` succeeds and
reports System 7 or later (@21864–@21882); System 6 had no movable
modal frame of its own. The dialog’s content is DLOG 2008’s 482 × 326
rect centred on the game screen (JT 275) and its title is STR#
2012[2], `Pathways Into Darkness`, so on System 6 the window is 498 ×
357. The WDEF reads no game globals and handles all seven messages.
Variant 5 is a dialog-box frame with a title bar and no close, zoom or
grow box (wNew clears goAwayFlag, WDEF 128 @360). With the content at
x 0…W−1, y 0…H−1 and rects as (left, top)–(right, bottom), right and
bottom exclusive:

- Structure (−8, −23)–(W + 8, H + 8), no shadow, with a 1-pixel black
  outline round all of it (WDEF 128 @506, wCalcRgns @1336–@1380).
- Inside the outline on the sides and bottom (@570–@656): 2 pixels
  white, 2 black (when the window is not active, the QuickDraw gray,
  black where global x + y is even), then 3 white. The rings also
  cross the top below the title bar: the 2-pixel ring on rows −5 and
  −4 is the bar’s bottom edge, then 3 white rows.
- Title bar: rows −22 to −6, x −7 to W + 6, erased white (@708). Title
  in the system font (Chicago 12) in srcOr, clipped to the bar,
  baseline y = −9, left x0 = −7 + max(2, (W + 14 − titleWidth) >> 1)
  (@710–@832). Drawn active or not.
- Active only (@868–@982): pattern `$FF00FF00FF00FF00` (@1934) aligned
  to row −19, giving black lines on rows −19, −17, −15, −13, −11 and
  −9 from x −5 to W + 4, but leaving 6 pixels clear each side of the
  title (x0 − 6 to x0 + titleWidth + 5).
- Hits (wHit @1052–@1162): the title bar (rows −23 to −5) is inDrag,
  active or not; the rest, frame included, is inContent.

On Color QuickDraw the black and white are the window colour table’s
frame and content colours, the bar the title-bar colour, the text the
text colour and the lines the hilite colour; `_NewCDialog` gives the
default table, black on white (Toolbox behaviour). The bar height is
max(19, (ascent + descent + 4) | 1) from the system font (@216–@248).
The other variants are the System 6 standard ones (varCode & 3: 0
document, 1 dialog box, 2 plain box, 3 plain box with a 2-pixel
shadow; + 4 no grow box; + 8 zoom box), and the game never uses them.

### Player window — field to source

| Element | Rect in window (l,t,r,b) | Source | Format | Draw |
|---|---|---|---|---|
| Health | 6, 6, 232, 20 | player `+$60` (96) / `+$62` (98) | bar from the raw pair; text divided by 10, `"%d of %d"` (CODE 3 @8740) or `"%d.%d of %d"` (CODE 3 @8750) | JT 107 @7354 → CODE 3 @7964 |
| Power | 6, 26, 232, 40 | `+$194` (404) against the equipped crystal’s word 2, located via `+$192` (402) | same CODE 3 @7964 | JT 108 @7530 → CODE 3 @7964 |
| Crystal name | 130, 52, 232, 64 | slot `+$192` (402) | STR# 2000 name | JT 105 + JT 209; JT 105 @6988 |
| Weapon name | 6, 52, 129, 64 | slot `+$198` (408) | STR# 2000 name, no suffix | JT 106 @7164 (JT 209 with 0) |
| Progress | (4, 86, 223, 128) less the scroll: row 1’s band, 30 pixels taller (see **Rows**) | height from **level** `-$1A82` (6786) `+$84` (132) / 10 (abs); score player `+$0A` (10) of hardcoded 41 (`moveq #$29` CODE 3 @8944); treasure `+$0C` (12): / 10, mod 10, `K` if `< $2710` (10000), else / 10000, mod 10000, `M` | **one** of STR# 2013[4] (height10 ≥ 0) or [5] (negative) — not both | CODE 3 @8762 + `_TETextBox` (one paragraph) |
| Proficiencies | CODE 3 @19266 per row | `+$66` (102) stride 6, skipping rank 0, at most 7 rows, row index from CODE 3 @9396 | STR# 2006[index] + STR# 2007[rank−1] | JT 109 / @9462 / CODE 3 @8762. Not a List Manager list |

**Bars (CODE 3 @7964).** Health and Power share one routine. The
frame is the element’s rect with its left moved right by
StringWidth(label) + 4; call it (L, T, R, B). With W = R − L − 1 the
fill is f = W × value / max (32-bit, truncated; 0 when max is 0; not
clamped).

1. Window update only: the label at (rect left, B − 3), grey
   #878787 (A5 `-$6F8` +$30) when max is 0; then `_FrameRect` (L, T,
   R, B) in black.
2. A black line at x = L + f from T to B − 1.
3. If f < W, the trough (L + f + 1, T + 2, R − 1, B − 2) is painted
   with `qd.gray` (A5 `-$47C`) in #262626 on #555555, then edged:
   #262626 left (x = L + 1, only when f = 0) and top (y = T + 1),
   #555555 right (x = R − 2) and bottom (y = B − 2). Health then
   draws its text in white at (R − 4 − StringWidth, B − 3), clipped
   to the trough rect: `%d of %d` (CODE 3 @8740: value / 10, max /
   10) when value mod 10 is 0, else `%d.%d of %d` (CODE 3 @8750:
   value / 10, value mod 10, max / 10). A full bar shows no text.
4. If f ≥ 2, the fill (L + 2, T + 2, L + f − 1, B − 2) is painted
   with `qd.gray` in the light colour on the dark one, then edged:
   light left (x = L + 1) and top (y = T + 1), dark right (x = L + f
   − 1) and bottom (y = B − 2).

| bar | light on dark | value / max | text |
|---|---|---|---|
| Health | #FF6666 on #DD0000; #66CC66 on #00BB00 while poisoned (`+$13E` ≠ 0) | `+$60` / `+$62` | yes |
| Power | #6666FF on #0000DD | `+$194` / the crystal’s word 2; 0 / 0 with none | none (CODE 3 @7640 passes 0) |

These are A5 `-$6F8` entries +$1E, +$24, +$4E, +$60, +$6C, +$72, +$84
and +$90, which JT 261 does not change. A value change redraws steps
2–4 only. The crystal name is right-aligned to x 232 on baseline 62,
grey #878787 when `+$194` differs from the crystal’s word 2 (CODE 3
@6988). The weapon name is drawn at (6, 62), grey when the weapon is a
container (JT 207) whose first child's word 2 is 0 (CODE 3 @7164).
With no magazine (word 2 = `$FFFF`) that read lands on player `+$338`
(824). That word is `+$E` (the shooter's slot) of the sixth creature
projectile record (`+$2DA` + 5 × 16). It is 0 from the new-game
template and is written only by a launch while five are in flight
(CODE 7 @9114) and by the renumbering while that shot lives (CODE 7
@9176). Removal never clears it. So a gun with no magazine draws grey
until the first six-projectile volley, and afterwards only when the
stored owner value is 0.

**Rows (CODE 3 @8762).** Row r is the band (0, 73 + 13r, 223, 85 +
13r) less the scroll, pen at (4, 83 + 13r) (CODE 3 @19266, header
68). There are 4 rows, plus n + 2 when n proficiencies have a rank
(CODE 3 @6626):

| row | holds |
|---|---|
| 0 | heading STR# 2013[2]: band painted black, text in `srcXor` (white on black) |
| 1–3 | the Progress sentence; each redraws the whole box, `_TETextBox` left-justified in (4, 86, 223, 128) less the scroll: row 1’s band from the pen, 30 pixels taller |
| 4 | blank |
| 5 | heading STR# 2013[3], as row 0 |
| 6 + i | the i-th proficiency with a nonzero rank, in `+$66` order (CODE 3 @9462, k = row − 6): STR# 2006 name at the pen, STR# 2007[rank − 1] right-aligned to x 219; odd i on a #DDDDDD band |

JT 109 (CODE 3 @7708) redraws row 6 + i when a rank rises; when the
new rank is 1 it first opens a row there (CODE 3 @19464).

**Progress sentence.** STR# 2013[4] (level `+$84` ≥ 0) or [5]
(below 0) with abs(h / 10), abs(h mod 10) (h = level `+$84`, tenths
of a metre, truncated before `abs`), points `+$0A`, 41, then the
treasure t = `+$0C` (units of $100): below 10,000, t / 10, t mod 10
and `K`; otherwise t / 10,000, t mod 10,000 and `M`. The second
treasure `%d` is that remainder, unpadded: t = 10,050 ($1,005,000)
shows `$1.50M`.

The **clock** is on the **Messages** window, not the player window:
JT 113 (CODE 3 @10374), port `-$158E` (5518). It erases the header
line (row −1 of CODE 3 @19266: x 4 to 4 left of the MAP button, y 4
to 16) and, only while the Digital Watch is worn (player `+$133`),
draws at (4, 14) the format at CODE 3 @10700, `%s, %02d%02d
(%d:%02d %s)`. With S = player `+$06` + 1,342,800 ticks (6 h 13 min):

- day = STR# 2009[(S / 5,184,000) mod 7], Sunday to Saturday;
- h = (S mod 5,184,000) / 216,000 and m = (S mod 216,000) / 3,600;
- the arguments are day, h, m, h mod 12 (12 for 0), m, then `AM`
  for h < 12, else `PM`.

So `+$06` = 0 reads `Sunday, 0613 (6:13 AM)`. The code adds `$113190`
(5 h 13 min), shows the hour after the one it computes (0 after 23)
and takes the day from that sum plus `$34BC0` (one hour); the result
is the same. It redraws when `+$06` is a minute (3,600 ticks) past
the minute it last drew, kept at A5 `-$8E4` (CODE 7 @13368), when
the watch is put on or off (CODE 6 @2628), and on each Messages
update.

### Inventory window

**Keys (CODE 3 @2190).** Up and down arrows move the selection; with
Command, up closes the selected container and down opens it. With
nothing selected, Up selects the first row and Down the last (the
reverse of the Search list); Up on the first row and Down on the last
do nothing. With no rows Up still selects row 0, which does not exist
(CODE 3 @2400–@2416; @5592 has no count test), and EXAMINE and DROP
then act on it; a port should ignore Up with no rows. Return, Enter or
Space uses the selected item (JT 214), then clears the selection. Esc,
`` ` `` and `~` call JT 127 (CODE 3 @12398) with −1: the Inventory
comes to the front if the View is frontmost, otherwise the View does.
JT 127 is also the Windows menu (1–4 select View, Inventory, Messages,
Player). The Player and Messages windows handle those three keys the
same way. Other keys go to CODE 3 @18612.

**Clicks (@1848).** Dragging a row more than 4 pixels moves the item
(JT 212, threshold JT 268). A double-click on the same row within the
double-click time uses it. The disclosure triangle has its own hit
area, 18 pixels wide, just left of the name. A click elsewhere on the
row or in empty list space deselects. A drag let go in the list below
the last row moves the item to the end of the top level. The header
shows “Total Weight”, or the selected item’s “Weight” (STR# 2016).

Its own window, no DITL, not a List Manager LDEF. 20 rows
(`#$14` (20)) before it scrolls. Line height is a literal 13
and text size 10. There is no font metric lookup anywhere in
the binary. Flattened through the walker at CODE 6 @5590.
Tree at live `+$33C` (828). Disclosure = record state bit 1
(`$0002` (2)). JT 208 reads it; JT 213 `eor.w #2` toggles it.
Indent = `(depth+1)*18` via JT 223 — 18 per level of nesting,
with the top level already one level in. Raw dumps:
`out/INVENTORY_TREE.md`.

Suffixes come from JT 209 (CODE 6 @106). Rule: **Inventory line
(JT 209)**. STR# 2008[0] is the empty-magazine label only, not
an unequipped default. Ids outside 51 to 57 never reach it.
The class map is not `(class − 3)`.

Weight via JT 217, Σ w3 / 28, STR# 2016 `%3.2f kg`. Drop is
JT 101, Examine is JT 99, slot selection JT 102. Examine is a
**modal popup** with the item’s picture, its name in bold and
the text from STR# 1001 — not a message line. STR# 2011
labels; MENU 131 items 5/6 → JT 101 / JT 99.

Buttons are laid out from the **right** edge, so they read in
the reverse of their string-list order: STR# 2011 is
`EXAMINE`, `DROP` and shows as `DROP EXAMINE`.

The Inventory and Player windows resize and zoom only in height, at a
fixed width of 238; the Messages window may be 250 to 400 wide
(CODE 3 @1792, @6928, @10148).

### Messages window

Append is JT 112 @10276 into a 20 × 80 ring, a 1,600-byte handle at
A5 `-$1680` (5760), with the index at `-$167C` (5756). Row r shows
entry (index + r) mod 20, so the top row is the oldest message.

JT 112 copies the C string into the slot at the index with `strcpy`
(JT 342) and makes it a Pascal string in place (JT 71); nothing
stops it at 79 characters, so a longer line would run into the next
slot. No message the game posts is longer than 61 (STR# 2005[18]
with the longest level name). Then the index becomes (index + 1)
mod 20, the list scrolls to its end (CODE 3 @19104 with 32,000,
clamped by the scroll bar) and up one 13-pixel row (CODE 3 @19822),
drawing the new line in the bottom row. Row r’s text is at (4, 35 +
13r) less the scroll. Opening the game windows empties all 20 slots
and sets the index to 0 (CODE 3 @9648).

**The beep.** JT 111 (CODE 3 @10240) plays sound 10040 (channel 2,
mode 0, at the player) and then posts through JT 112. Only Search
uses it (CODE 6 @7806): when the Search dialog finds nothing (JT 89
returns false), STR# 2005[0] “There seems to be nothing of interest
here.” Every other post in the game is a plain JT 112 with no sound
(byte search of all segments for `jsr` to JT 111 and JT 112: 1 and 23
sites).

Every JT 112 feed:
STR# **2002**, **2005** (indices 0–19), **2015** (the on/off
item-name suffixes), **2018**, plus
six posts of five **C-strings** in JT 78 (see **Starting a game**). 2000/2001 appear only as
`%s` inside 2005 (e.g. [12]). STR# 1000 / 1002 / 1003 are
`_ParamText` alerts, **not** the ring. REST / SEARCH / MAP
labels are STR# 2010 (not DITL 2013). Those buttons are also
laid out from the right edge: STR# 2010 is `REST`, `SEARCH`,
`MAP` and shows as `MAP SEARCH REST`. Parts 1/2/3 → JT 231 /
232 / 88. Full dumps: `out/PANEL_STRINGS.md`.

### Panel displayed elements

Ordered on-screen items. Source / arithmetic / format only.
Dumps and assemblers: `out/PANEL_STRINGS.md`.

**Player window** (Health / Power / Progress / Proficiencies):

| # | element | source | arithmetic | format |
|---|---|---|---|---|
| 1 | heading Health | STR# 2013[0] | none | JT 271 + `_DrawString` |
| 2 | health bar + text | player `+$60` / `+$62` | bar = raw pair; text both `/10` | rem(current/10)==0 → CODE 3 @8740 `%d of %d`; else CODE 3 @8750 `%d.%d of %d`. Zero → `0 of N` |
| 3 | heading Power | STR# 2013[1] | none | JT 271 |
| 4 | power bar | `+$194` vs crystal w2 via `+$192` | same @7964 as health; `+$192` = `$FFFF` → 0/0 | no text (CODE 3 @7640 passes 0) |
| 5 | crystal name | slot `+$192` | none | STR# 2000 via JT 209; rect 130,52,232,64 |
| 6 | heading Progress | STR# 2013[2] | none | JT 271 when @8762 `d7==0` |
| 7 | Progress body | level `-$1A82+$84`; player `+$0A`; player `+$0C` | height `/10` abs, sign picks sentence; score raw; treasure `<10000` → `/10`, `mod 10`, `K` else `/10000`, `mod 10000`, `M` | **one** of STR# 2013[4] or [5]; `_TETextBox` one paragraph. Zero → `0.0m above` / `0 of 41` / `$0.0K` |
| 8 | heading Weapon Proficiencies | STR# 2013[3] | none | JT 271 |
| 9 | proficiency rows | `+$66` stride 6, skip rank 0, ≤7, row index @9396 | rank index − 1 | STR# 2006[i] then STR# 2007[rank−1]; no glue; rank `_DrawString` at `right−4−StringWidth` |

**Inventory window:**

| # | element | source | arithmetic | format |
|---|---|---|---|---|
| 1 | window title | STR# 2012[0] | none | `Inventory` |
| 2 | row name | catalog id | none | STR# 2000[id] via JT 272 (indexed string, not printf) |
| 3 | magazine count | ids 51–57, instance `+$4` | none if word 2 ≠ 0 | C-string CODE 6 @380 ` (x%d)`; word 2 == 0 → STR# 2008[0] ` (empty)` |
| 4 | state suffix | state bit 0 SET, then class map | not class−3; see **Inventory line** | STR# 2008: [0] ` (empty)` (Pascal length 8), [1] ` (on)`, [2] ` (in hand)`, [3] ` (ready)`, [4] ` (worn)`, [5] ` (on wrist)` |
| 5 | weight line | Σ catalog w3 | `/ 28` (`#$1C`) | STR# 2016[0] `Total Weight: %3.2f kg.` or [1] `Weight: %3.2f kg.` |
| 6 | buttons | STR# 2011 | laid out from the right edge | [0] `EXAMINE` [1] `DROP`; shown as `DROP EXAMINE`; CODE 3 @17836; rects from @21536 |

**Messages window:**

| # | element | source | arithmetic | format |
|---|---|---|---|---|
| 1 | window title | STR# 2012[1] | none | `Messages` |
| 2 | clock | player `+$06`; drawn only with the watch (`+$133`) | S = `+$06` + 1,342,800; day (S / 5,184,000) mod 7; h = (S mod 5,184,000) / 216,000; m = (S mod 216,000) / 3,600 | `%s, %02d%02d (%d:%02d %s)` CODE 3 @10700: day, h, m, h mod 12 (12 for 0), m, `AM`/`PM`. `+$06=0` → `Sunday, 0613 (6:13 AM)` |
| 3 | ring | JT 112 | 20×80 at `-$1680` | STR# 2002, 2005[0–19], 2015, 2018, JT 78 C-strings |
| 4 | buttons | STR# 2010 | laid out from the right edge | [0] `REST` [1] `SEARCH` [2] `MAP`; shown as `MAP SEARCH REST`; rects from CODE 3 @21536 |

**View window:** title is the level name from STR# 2018. Player
window title is the save name, default STR# 2012[3]
`Untitled Game`.

### The view window

The 3D view is its own window (refCon `$80`, procID 8, a zoomable
document window), created at CODE 3 @13312. Its size follows these
rules, read from the code (they call `_Button`, `_GetMouse` and SANE,
so the emulator does not check them):

- **Dragging the corner (CODE 3 @16180)** keeps it exactly 4:3. While
  the button is held, the drags are the content size at the press plus
  the pointer's move since the press: `dx = W0 + (h − h0)`,
  `dy = H0 + (v − v0)`. The new width is `(dx + dy × 16 / 12) / 2`
  (`divs.l`, truncating), then at least 128, then at most the limit
  below, then rounded down to a multiple of 16. A press that does not
  move keeps the size. Height is width × 12 / 16.
- **The limit.** JT 114 (CODE 3 @10838) sets A5 `-$15A2` at startup to
  `floor(sqrt((FreeMem − 1,703,700) × 4 / 3))` rounded down to 16: the
  largest 4:3 8-bit picture that fits in the memory left above a 1.7
  MB reserve. The screen edges limit it too, measured from the
  content's top-left at the press to the game screen's right and
  bottom edges (CODE 3 @16326). The width is at most
  `min(room across, limit)` rounded down to 16, and at most
  `(room down rounded down to 12) × 16 / 12`. The frame and shadow are
  not counted and can go off the screen. A new View opens at its
  default or saved rect, cut to this limit when the limit is narrower
  (CODE 3 @13488).
- **The zoom box (CODE 3 @12272 → CODE 3 @15474)** calls
  `_ZoomWindow(view, part, true)` with the part `_FindWindow` gave.
  The game sets the View's standard state once, when it makes the View
  (CODE 3 @13738), and writes it into the window's WStateData. It
  takes the game screen's rect, moves the top down 20 (plus the menu
  bar on the main screen) and insets it by 4. If its height / 12 is
  more than its width / 16, the width is (width / 16) × 16; else the
  height is (height / 12) × 12. The other side follows at 4:3. The
  rect is cut to the limit, centred (JT 275) and moved left by
  `(left − screen left) & 4`. On a 640 × 480 screen that is 576 × 432
  at (32, 44). The user state is left to the Window Manager.
- **After any resize**, JT 299 (CODE 9 @1172) reallocates the frame and JT 138
  (CODE 3 @16944) sets the view size to the window’s `portRect`
  (halved in Low Resolution), then reruns the view setup (JT 193)
  and the backdrop (JT 179).

The view setup uses `view+$1A = 5W/8` and `view+$1C = 5H/6`, so the
field of view is 77.3° × 61.9° at every size and shape. Every way of
sizing the View keeps it 4:3 with a height that is a multiple of 12:
corner drags, the zoom box's standard state, the limit and the
default 288. Only an edited preferences file can give another shape,
so the picture is never stretched.

**Screen depth (JT 129, CODE 3 @12530).** The game compares the
screen’s colour table with its offscreen one. A new seed at the same
depth just rebuilds the offscreen (JT 136). A change of depth clears
A5 `-$15A0`; while it is clear (JT 115) the main loop skips the game,
and clicks and menu picks only show STR# 128[5] (256 colours or
greys) through JT 128, which does not quit.

With the depth wrong, update events only erase the windows and
activate events are ignored (JT 119, JT 122).

**Leaving the View window (CODE 3 @16846)** pauses the game (JT 2),
stops all sound (JT 94) and shows the arrow cursor. The game runs only
while the View is the active window and the depth is right.

**The view dims while paused (CODE 3 @17260).** On leaving the View,
when the Saved Games or Save dialog opens, and when a frame is drawn
while paused, the offscreen picture is remapped in place through shade
band 9 with indices `$6A`–`$79` forced to black (JT 178 builds the
table, JT 175 applies it). Saved Games and Save also switch the screen
to the true palette (JT 137 with 0) and back (with 1).

**The offscreen (CODE 9).** The frame is drawn into an offscreen
buffer (A5 `-$159E`) through the game’s own layer, which works one of
three ways by A5 `-$54E` (set by JT 291): built by hand without 32-bit
QuickDraw, the real GWorld calls on System 6, and the same with
keepLocal on System 7. Two latent bugs: without 32-bit QuickDraw, JT
298 expects a tag `'myGW'` at `+$6C` that nothing writes, so the call
from CODE 3 @15312 would set the current device to NULL; and JT 299’s
System 6 path disposes of the old buffer before making the new one and
reports success even if that fails.

### Starting a game

At launch JT 72 runs, in this order:

1. Startup (CODE 2 @2174), including JT 114’s view limit and the start-up
   checks below.
2. The Saved Games screen (JT 139), which stays open as a modeless
   dialog (A5 `-$158A`).
3. Copy protection (CODE 2 @4150), patched out in this copy (see
   **Copy protection**).
4. Mouse steering setup if Movement is Mouse.
5. The main loop. The first-run welcome (ALRT 2002) and the
   background warning (ALRT 130) come from inside it.

**Start-up checks (CODE 2 @3640)** stop the game with ALRT 128 (see
**Dialogs and alerts**):

- less than 1,900,000 bytes free, although STR# 128[3] asks for
  “at least 2000k”;
- no Color QuickDraw (STR# 128[1]);
- the 68020 message (STR# 128[0]) only when the processor type is
  reported as 0 (unknown): a `bne` at @3728 skips the test otherwise,
  so a 68000 Mac gets the Color QuickDraw message instead;
- Maps, Shapes or Sounds missing (STR# 128[11]).

If the Saved Games file cannot be created because the volume or file
is locked or write-protected (errors −61, −46, −45, −44, @6458), the
game shows STR# 128[16], left over from the demo: “…Please copy the
Pathways Demo folder to your hard drive…”. Other errors show STR#
128[8]. Both are fatal (ALRT 128). If a later step fails, @9262 first
closes and deletes the half-made file. Only the second write (28,760
bytes at 1,780) has its result ignored (@9446). `check_claims.py
saved_games` makes each of the 13 steps fail in turn.

The Saved Games screen lists the 8 slot names (JT 81) and handles its
buttons in the dialog event code (CODE 3 @22078). It has **no**
banner: that code clears the dialog draw callback (JT 284 with 0,
@22122) before its filter and `_DialogSelect` run and puts JT 73 back
after (@22168), and its update events come through the same code (JT
119, CODE 3 @11446). So the band and wordmark every other dialog shows
(see **The banner** under **Dialogs and alerts**) are never drawn
here; DITL 2018's items start at y 4. The picture in item 15 is `.256`
188 tile 0 (shape `$DE00`). New Game is dimmed when all 8 names are
used; Begin and Delete Game are dimmed when none are. Double-clicking
a named slot acts as Begin; clicks on empty slots and typing are
ignored. Because New Game (and File > New) is dimmed with all 8 slots
named, JT 78’s “slot 8” fallback cannot be reached. The slot is the
selected name field, `editField − 2`. It opens on slot player `+$04`
(0 at start-up, else the last game's slot, CODE 3 @21972); if that
name is empty, the first named slot is selected instead (CODE 3
@22852).

- **Begin**: JT 77 loads the slot; JT 76 (@3906) opens the game.
- **New Game** (JT 78, CODE 2 @7204):
  1. Takes the first slot k with an empty name, or slot 8 if all are
     used, reads player record 8 (the new-game template @9262 wrote
     from `dpin` 128) into the live record (@9788) and sets player
     `+$04` = k (@7262). Revert, Save and the close alert read the
     slot from there.
  2. Names slot k STR# 2012[3] “Untitled Game” (@10450) and copies
     block-index row 8 into rows k and 9 (@10356).
  3. Writes the header and player record, then loads the starting
     level through the normal load path (@8546).
  4. Opens the game windows (JT 116), runs `arrive_on_level` (CODE 2
     @9078) with no message, then posts six lines through JT 112, with
     no beep (CODE 2 @7436–@7480). They are NUL-terminated Mac Roman C
     strings in CODE 2 itself, each found by a `pea` relative to the
     PC; file offsets in the CODE 2 resource, posted in this order:

     | order | offset | length | line |
     |---:|---:|---:|---|
     | 1 | 7696 | 22 | the title, in capitals |
     | 2 | 7652 | 43 | copyright, Bungie |
     | 3 | 7612 | 38 | copyright, Convergent Series |
     | 4 | 7576 | 35 | design credit |
     | 5 | 7552 | 23 | graphics credit |
     | 6 | 7550 | 0 | an empty line |

     They are stored in reverse order from 7550, each starting on an
     even offset (a NUL pad byte after 7650); the copyright sign is
     `$A9`. Opening the windows emptied the ring (CODE 3 @9648), so
     after a new game the Messages window holds whatever entering the
     starting cell posted, then these six lines. Nothing but New Game
     posts them.

  JT 76 then opens the game. A file error shows an alert.
- **Delete Game**: JT 90 asks STR# 1002[16] (ALRT 2006, Yes / No); on
  Yes, JT 82 clears the slot and JT 81 redraws the list.

The same screen comes back from the menu, after death’s OK and after
the ending.

### Dialogs and alerts

Every dialog but one goes through JT 290 (CODE 8 @3972), and every
alert through JT 289 but the two error alerts and ALRT 2005 / 2006,
which JT 90 and JT 91 (CODE 2 @12260, @12386) put up with `_Alert`
directly. The Saved Games screen
builds its own (JT 139, `_NewCDialog`). JT 265 (CODE 8 @560) puts up
the error alerts itself, always with a STR# 128 message: ALRT 128 is
fatal (the message, “ID= n” and Quit; the game then exits with −1),
ALRT 129 the same with OK.

**The banner (JT 73, CODE 2 @2458).** Start-up registers JT 73 as the
dialog draw callback (A5 `-$53E`, through JT 284 at CODE 2 @2306), and
only the Saved Games code ever changes it. On an update event for its
own dialog, the standard filter (JT 286, CODE 8 @3516) sets the port
to the dialog; if item 1 is a button it outlines it (pen 3 × 3, the
item rect grown by 4, `_FrameRoundRect` 16 × 16, pen back to 1 × 1);
then, if a callback is set, CODE 8 @4832 sets the dialog's visRgn and
clipRgn to its portRect grown by 4 on every side and calls
`callback(dialog, &that rect)`; then CODE 8 @4548. The filter returns
false, so the Dialog Manager draws the items afterwards, over the band.

`JT 73(dialog, r)`, with `r` the portRect grown by 4:

1. JT 186(`$C001`, 1): the wordmark, `.256` 128 tile 1, 357 × 20,
   copied into the scratch PixMap, index 0 becoming 255.
2. The band, (`r.left`, `r.top`, `r.right`, `r.top` + 20 + 10):
   `_PaintRect` in the port's pen, which is black: every dialog's
   `dctb` (130, 2000–2010) is an empty table (ctSize −1), so the
   default colours hold. In the dialog's coordinates the band runs from
   x −4 to width + 4 and y −4 to 26: the top 26 rows of the content and
   4 pixels beyond it on three sides.
3. The wordmark's bounds moved to (`r.left` + 10, `r.top` + 5), which is
   (6, 1) in the dialog; `_CopyBits` from the PixMap to the dialog,
   srcCopy, no mask, at its own size.

No shading table (JT 182) is used: the wordmark's indices show through
the screen's current palette, the true one in dialogs that call JT
137(0) first, the working one in the rest dialog (JT 187(1)). Resource
128 is loaded at start-up (JT 180(0), JT 184), so the banner works
before any level is loaded.

Every dialog and alert whose filter is JT 286, or passes update events
to it, shows the banner: all in the table below but the About box,
the Saved Games screen, the two error alerts (JT 265 calls `_Alert`
with no filter) and ALRT 1000, whose only caller (JT 114, CODE 2 @2278)
runs before the callback is registered. Those are also the only DITLs,
with the unused ALRT 27309, whose first item is above y 31 (Saved
Games 4, the error alerts 9, ALRT 1000 11, ALRT 27309 10); every other
DLOG and ALRT starts its items at y 31 to 40, below the band.

| resource | opened by | what |
|---|---|---|
| About box | JT 97 (Apple menu item 1, CODE 2 @1740) | its own window; see **The About box** |
| DLOG 130 | CODE 2 @2622 (menu) | Preferences, below |
| DLOG 2000 | JT 84 | rest |
| DLOG 2001 | JT 92 | Speak (corpse conversation) |
| DLOG 2002 | JT 89 | Search / Take |
| DLOG 2003 | JT 85 | arm the Nuclear Device |
| DLOG 2004 | JT 87 | statistics, below |
| DLOG 2005 | JT 88 | Check Map |
| DLOG 2006 | JT 86, from JT 99 | Examine |
| DLOG 2007 | CODE 2 @4150, at startup (unreachable in this copy) | copy protection, below |
| DLOG 2008 | JT 139 | Saved Games: Begin, New Game, Delete Game; at startup, from the menu, after death and after the ending |
| DLOG 2010 | JT 141 | Save, below |
| DLOG 2009, 5000 | none found | name / sex / handedness, and “Test Script #”: leftovers |
| ALRT 128 / 129 | JT 265 | STR# 128 error, fatal (Quit) or a warning (OK); see **Start-up checks** |
| ALRT 130 | JT 72 | background processes are slowing the game (only with Background Warnings on) |
| ALRT 1000 | CODE 3 @12646 | the monitor must be set to 256 colours or greys: Change Now / Quit |
| ALRT 1001 | CODE 2 @3906, from Close and Quit | close without saving? No (the default) keeps the game, Yes closes it |
| ALRT 2000 | CODE 3 @3474 | inventory action failure |
| ALRT 2001 | the menu (CODE 2 @1622) | revert? |
| ALRT 2002 | JT 72 | first-run welcome: the view window can be resized from its corner; Low Resolution is faster |
| ALRT 2003 | CODE 2 @5832 | death (see **Death and Revert**) |
| ALRT 2005 / 2006 | JT 91 | STR# 1002 messages, OK or Yes / No |
| ALRT 2007 / 2008 | JT 75 | first corpse sector / first pickup (not in Expert Mode) |
| ALRT 2009 | CODE 2 @6106 | the ending text |
| ALRT 27309 | none found | leftover |

Icon items: ALRT 128, 129, 1000 and 2000 show icon 128, ALRT 130 and
2002 icon 129, each 32 × 32; the Dialog Manager draws them. The
`cicn`s come first: 2-bit and masked, 128 in white, (255, 204, 153),
(221, 0, 0) and black, 129 in (255, 204, 153), (255, 255, 153) and
black; the `ICON`s are their black-and-white forms.

**Group frames (CODE 8 @4548).** On every update that reaches JT 286,
banner or not, each user item followed by a static-text label that
straddles its top edge (and starts right of its left edge) is framed
in #555555 (A5 `-$6F8` + `$24` (36), a fixed entry): a 1-pixel line
from (label left − 2, top) round the box's four edges, bottom and
right edges included, to (label right + 2, top). Framed: Preferences
(DITL 130 items 7, 13, 19), Save (DITL 2016 item 11), Saved Games
(DITL 2018 item 11; its pre-filter passes updates to JT 286) and
statistics (DITL 2019 items 2, 4, 6, 8).

**Keys in dialogs (JT 286, the standard filter, CODE 8 @4056 on).**
Return or Enter flashes OK for 7 ticks. Command-period presses item 2
(item 1 if item 2 is not a button); it is read through the keyboard’s
own map, so it works on any layout. **Escape does nothing**: the
branch meant for it (@4248) ANDs the event message with 0, so it never
matches. Command plus a letter presses the first active button whose
title starts with that letter, and a plain letter does the same when
the dialog has no text field. Shift-Tab moves back through the text
fields. The rest of text entry is the Dialog Manager's: the first
edit-text field is current when the dialog opens, Tab moves to the
next and selects all its text, wrapping, and ModalDialog blinks the
caret at the user's caret time (32 ticks by default). While a dialog
has an enabled field, the filter sets the pointer on every event: the
I-beam (`_GetCursor` 1) inside the current field's rect, the arrow
anywhere else (CODE 8 @5286). Saved Games turns this off (JT 285 with
0 around its filter). Dialog boxes are placed on System 6 the way
System 7 places them itself (@4270).

#### The About box

Apple menu item 1 (CODE 2 @1740) runs JT 97 (CODE 3 @4): a window with
the standard modal-dialog frame (`_NewCWindow` procID 1, `dBoxProc`,
no title, no close box; CODE 3 @526), with its own event loop (record
at A5 `-$1A9C`). It draws `.256` 191 tile 0, the logo (shape `$DF80`),
at (30, 30). The window's content is the logo's rect grown by 30 on
every side and by 48 more at the bottom (461 × 209), centred by JT 275
(halves truncated) on the game screen's whole `gdRect` (A5 `-$159A`),
menu bar included: (89, 135) on a 640 × 480 screen. The credits from
`clut` 256 run in a strip 30 in from each side, from 63 to 15 pixels
above the window's bottom (48 tall), clipped to it. Line k (k = 0 is
the empty line before the copyright notice) is drawn in Geneva (font
3) 10, bold after `#B`, centred: x = strip left + (strip width −
`StringWidth`) / 2, truncated; baseline at strip top + 12k − s + 10, s
being the scroll count. At the start the copyright's baseline is 22
below the strip's top. A line is drawn when its slot, 12k to 12k + 12,
meets s to s + 48. The About code sets no colours: `_EraseRect` gives
the window's default white and the text is the default black, in
`srcOr`. A step comes once `TickCount` is past the stored time:
`_ScrollRect` moves the strip up one pixel (the new bottom row is
erased), s goes up by 1, the lines are drawn again and the next step
is due at `TickCount` + 5, so one pixel every 6 ticks. When the `#E`
line (k = 40) reaches the strip (480 < s + 48, at s = 433), the last
name has already left the top; s goes back to 0, the opening lines are
drawn at once and the next step is due at `TickCount` + 240. The first
step waits for `TickCount` + 240 too, read before the window opens.
The parser (@1062) knows `#B` (bold) and `#E` (end), and also `#U` (on
the same line as the previous one), `#L` and `#R` (left or right
aligned), which the text does not use. A key or a click on it closes
it; a click elsewhere beeps.

#### Statistics (DLOG 2004)

JT 87 shows it after every ending (from JT 143 for endings 3 and 5,
from CODE 2 @6420 for the others) and for the CARNAGE code. Its
filter (CODE 2 @16228) redraws four boxes on each update event in
font 1, size 9 (the application font; `_TETextBox` spaces lines by
its ascent + descent + leading). Each box is a DITL 2019 user item (2
Body Count, 4 Accuracy, 6 Score, 8 Damage) inset by 8 (CODE 2
@16488): the values go in with `_TETextBox` right-justified across
the whole inset rect, the labels left-justified in the same rect with
its right edge pulled in by 120 (Accuracy), 50 (Body Count, Damage)
or 40 (Score). Lines pair up by `\r`. Drawn in the order Accuracy,
Body Count, Damage, Score:

- **Body Count** (JT 247, CODE 7 @3954): one line per creature type
  with kills (player `+$EA + 4 × type`), STR# 2001 name and count,
  skipping types 8, 9 and 14; then, only if the total is not 0 (CODE 7
  @4122), STR# 2017[6] (a blank line, “Body Count”) and the total.
  With no kills the box is empty. The total leaves the three types out
  too; it is summed in 32 bits, and the Score gets it as a signed
  16-bit word. Type 13 has no name but is listed.
- **Accuracy** (JT 260, CODE 7 @18024): for each `-$810` weapon entry
  k = 0…4 that fired (`+$C2`[k] ≠ 0), its bare STR# 2000 name as
  `%s\r` and `%d%% (%d/%d)\r` (CODE 7 @18372, @18358): hits × 100 /
  shots, hits `+$D6`[k], shots. If anything fired, then STR# 2017[7]
  (`\rOverall Accuracy\r`, used as the format) and `\r%d%%\r` (CODE 7
  @18350), the overall accuracy Σhits × 100 / Σshots (truncated),
  which the Accuracy Bonus uses. With no shots the box is empty and
  the accuracy 0.
- **Damage** (CODE 2 @16600): Damage Inflicted = player `+$BE / 3`, Damage
  Taken = `+$BA`; if any damage was taken, Damage Ratio =
  `r = (+$BE × 100 / 3) / +$BA` in 32 bits, truncating, then cut to
  its low 16 bits, signed (CODE 2 @16742). It is shown as `%d.%02d` of
  `r / 100` and `r % 100`, both truncating, so a ratio over 327.67
  shows negative: 400.00 shows as `-255.-36`.
  Only JT 237 writes `+$BA` (CODE 6 @8894): each hit on a living
  player adds its amount (0 counts as 1) unless the Pale Violet
  shield takes it, before HP is clamped at 0, so the killing blow
  counts in full.
- **Score** (CODE 2 @16860), from the points `+$0A`:
  - Carnage Bonus = the Body Count total / 250 (types 8, 9 and 14
    excluded).
  - Accuracy Bonus = 0 below 60 % overall accuracy, else
    `(accuracy − 40) / 10`. The label says “+1 per 10% over 40%”,
    but 40–59 % earns nothing and 60 % jumps straight to +2.
  - Only if you escaped (player `+$52`): Treasure Bonus = `+$0C /
    1000` (+1 per $100K), Time Bonus = `($1B30F00 − clock) / $20F580`
    (+1 per 10 hours left), Mission Bonus +5, and, if alive, Survival
    Bonus +10.
  - Total Score is the sum.

The frames are the standard filter’s (JT 286; see **Group frames**),
drawn after the text: grey `$5555` lines on each box’s edges, bottom
and right included, broken for its title from the title’s left − 1 to
its right + 1. The Dialog Manager then draws the titles (items 3, 5,
7, 9) in the system font.

`tools/check_claims.py statistics` runs the three builders on 152
random players and matches every line, including an empty Body Count
and a wrapped ratio.

#### Preferences (DLOG 130)

Kept in the record at A5 `-$1BC6`, edited on a copy and saved on OK:

| offset | control | default | used by |
|---|---|---|---|
| `+$42` | Background Warnings | on | JT 72: ALRT 130 when other processes slow the game |
| `+$43` | Expert Mode | off | JT 75 skips the first-time alerts |
| `+$44` | High / Low Resolution | high | JT 74 → JT 134: `view+$17`, the 2 × 2 drawers |
| `+$45` | Stereo Output | off | the sound setup (CODE 2 @18830) |
| `+$46` | Movement: Keyboard / Mouse | keyboard | JT 11 → device `+$42` (mouse steering) |
| `+$48` | Sound: None / One / Three Channel | three | the sound setup (CODE 2 @18830) |

Three Channel and Stereo are disabled when the machine lacks them
(CODE 2 @18718). Turning Stereo on shows STR# 1002[4]; turning
Background Warnings off shows STR# 1002[5]. On OK the copy replaces
the record, which is written at once (JT 280); then JT 138 sets the
view up again (CODE 2 @3386), changed or not, then the sound setup and
JT 11. Cancel changes nothing. The record also holds the copy
protection’s last-pass time (`+$3C`, a long, 0 by default), a counter
at `+$40` (3 at first, one less per pass; the patched-out test stops
asking at 0) and a disk or machine id (`+$4A`). Defaults are written
by CODE 2 @3444.

The rest of the record: `+0` is `$FFFE`; `+2` is a checksum, the byte
sum of `+4`…`+$51` (@6062), checked at startup (@5996) and rewritten
before each save (@6034). A wrong sum resets the preferences (see
**Copy protection**). `+4`…`+$23` hold the four window rectangles
relative to the screen, View, Inventory, Player and Messages; JT 118
saves them after every move or resize, and JT 116 reopens the windows
there. `+$24`…`+$3B` are three more rectangles, always zero. The
checksum is checked by `check_claims.py helpers`.

**The file.** The record is saved as “Pathways Preferences” (STR#
2004[4]), type `'pref'`, creator `'påth'` (`$708C7468`), 82 bytes, in
the System Folder’s Preferences folder, which is created if missing
(on System 6, the System Folder itself). A file of the wrong size, or
whose first word is not `$FFFE`, is rewritten with defaults (JT 281,
CODE 8 @2392). After any window move or resize the record is written
at once (JT 280).

#### Saving

Save (JT 141, DLOG 2010) is only offered when JT 230 (CODE 6 @7452)
allows it. That needs a save rune (nibble 9) in the player’s cell or
one of the 8 around it, or the ANYWHERE code’s flag (A5 `-$A2E`),
which levels 13 and 24 ignore. Otherwise STR# 1002[6]. The dialog
lists the 8 slot names as editable fields (items 3–10). It opens on
the game’s own slot (player `+$04`, item `+$04` + 3), whole name
selected, with the edited flag (A5 `-$14F0`) clear. Save is active
only while the flag is set and the current field is not empty. The
flag is set each time `_ModalDialog` returns a name field. That
happens on any click in one, which also makes it current, and on any
key the filter (CODE 3 @23232) passes on: characters, Backspace,
Left/Right Arrow. Return or Enter with the flag clear sets it and puts
the insertion point at the end; with the flag set, they press Save.
Up/Down Arrow and Tab/Shift-Tab step through all 8 fields, wrapping.
They put back the stored name of the field left and clear the flag
(CODE 3 @24112). Esc does the same for the current field. A click
restores nothing. Save writes the current field’s slot (`editField −
2`) under its text, cut to 127 characters (JT 79), with no overwrite
warning.

#### Copy protection (CODE 2 @4150)

**Patched out in this copy.** JT 72 calls it at startup, but the
branch that decides whether to ask (CODE 2 @4292) is a `bra.w`
(`60 00`) that always jumps to the end (@4646). The question is never
asked. The game’s own checksum for CODE 2 (`scri` 156, see
**Integrity check**) is `$3FC9`, and the segment sums to `$38C9`. The
`$0700` difference is exactly a `beq.w` (`67 00`) turned into
`bra.w`. Run through the game’s own checksum code
(`check_claims.py integrity_checksum`), CODE 2 sums to `$38C9` as
shipped and to `$3FC9`, the value in `scri` 156, with `beq.w` put
back. So the shipped game read `beq.w`.

Two steps before that branch still run. @5996 checks the
preferences record’s checksum (the byte sum of `+4`…`+$51`, kept at
`+2`) and, if it is wrong, inverts the id byte at `+$4A`. Then, if the 8-byte disk or
machine id (@20758) does not match `+$4A` (@20904), the preferences
are reset to defaults (@3444), which stores the new id. So editing
the preferences file, or moving the game to another disk or machine,
resets the preferences.

With `beq.w` restored, it asks only when more than 12 hours (43,200 s,
`GetDateTime` against preference `+$3C`) have passed or the clock was
set back, **and** the counter at `+$40` is not 0. The counter starts
at 3 and drops by one per pass, so a copy is asked at most three
times. Then:

1. A random `r % 38` gives page `r / 2 + 1` (1–19) and side STR#
   2014[1 or 2] (“right” / “left”).
2. DLOG 2007 asks for the monsters on that side of that page, in
   order, picked from images in collection 61. Four clicks enable
   OK, and Delete takes one back.
3. You get three tries, with STR# 2014[0] “That is incorrect, try
   again.” between them. A pass stores the time; failing quits
   (`_ExitToShell`).

#### Integrity check

A second check sums CODE 2 in the background, also bypassed in this
copy. JT 11 (CODE 1 @474) stores CODE 2’s handle, its length in words
and `scri` 156 in the VBL record (A5 `-$1B9C` `+$24`, `+$3E`, `+$28`).
Each VBL tick adds one more word into a running record at `+$2C`
(CODE 1 @5866 / @5918). Once every word is counted, @930 compares the record
with `scri` 156 (CODE 1 @6000: mode 0 at `+4` compares the word sums at `+6`).
On a mismatch the VBL does not re-arm itself unless A5 `-$1BCC` is
set (CODE 1 @940), and since the VBL runs the keys and movement, the game
would stop responding. That flag is DATAINIT 0 with no writer.

In this copy CODE 1 @918 is a `bra.b` straight to the re-arm (@946),
so the compare never runs and the copy-protection patch goes
unnoticed. `scri` 156 is 14 bytes: mode 0 at `+4`, sum `$3FC9` at
`+6`. `scri` 157 has the same shape with sum `$09C3`; it matches no
segment of this build, and nothing loads it.

#### Typed codes

CODE 3 @14266 feeds every typed character to CODE 3 @17426. That takes
only control characters (ctype `$20`, CODE 3 @17450), keeps the last
20 (stored with `$40` added) and compares their tail with the table at
A5 `-$156C`, which holds the codes as plain capitals. So a code is
typed with Control held: Control-C (`$03`) is stored as `C`. The table
is six 6-byte records: a word, the number CODE 3 @14360 switches on,
and a pointer to a C string: (0, CARNAGE), (1, TURBO), (3, RESET), (2,
ANYWHERE), (4, LEFT), (5, RIGHT). They are tried in that order with
`strcmp` (JT 341) against the last `strlen` letters; the first match
clears the 20 letters (JT 336). There are no other codes.

| typed | effect |
|---|---|
| CARNAGE | the statistics dialog (JT 87) |
| TURBO | toggles A5 `-$1BCE` (CODE 3 @14394–@14402): doubled steps (**Player movement**), a doubled world-tick delta, so faster fire (**Weapon fire**), and doubled sound rates (**Playing a sound**) |
| ANYWHERE | toggles A5 `-$A2E`: save without a rune, except on levels 13 and 24 |
| RESET | game clock (player `+$06`) to 0, then redraws the clock (JT 113) |
| LEFT / RIGHT | handedness, player `+$51` = 1 / 0 |

CODE 3 @14266 is the View's key handler (JT 123 sends it the View's
keys). Its order (the character is lower-cased first, JT 333):

1. A digit 0–9 from the main keyboard goes to JT 259 (weapon hotkeys)
   and nothing else happens. Keypad keys (key codes `$52`–`$5C`) skip
   this step, so a keypad digit is not a weapon hotkey.
2. Every other key goes to the code matcher (CODE 3 @17426) and, on a
   match, the effect above.
3. Then by character (CODE 3 @14458):

| key | effect |
|---|---|
| Esc, `` ` ``, `~` | JT 127 with −1: the Inventory to the front (see **Inventory window**) |
| G | Search (JT 232) |
| M | Check Map (JT 88) |
| R | Rest (JT 231) |
| H | sound 10040 on channel 2, angle 128: left speaker only |
| J | sound 10040, angle 0: both |
| K | sound 10040, angle −128: right speaker only |

H, J and K are a speaker test with the message beep, mode 0 and
distance 0 (CODE 3 @14532, @14560, @14586; pans from **Distance,
direction and mixing**). Step 3 runs after the matcher on every key,
but a code's letters are control characters (Control-R is `$12`, not
R), so typing a code never reaches these keys.

### Menus

MBAR 128 = [128, 129, 130, 131, 132] (Apple, File, Edit,
Actions, Windows). MENU 131 Actions: Check Map → JT 88, Search
→ JT 232, Rest → JT 231, Drop → JT 101, Examine → JT 99.

**Dispatch (CODE 2 @1622).** While the screen depth is wrong (JT 115),
only the desk accessories work; every other choice, About included,
shows the 256-colour warning (JT 128). Apple: item 1 runs JT 97, the
others `_OpenDeskAcc`. File (table at CODE 2 @1804): 1 New (JT 78
under the watch cursor, then JT 76 with its result), 4 Close, 5 Save
(JT 141 where JT 230 allows it, else STR# 1002[6] through JT 91), 7
Revert (ALRT 2001; item 1 reverts), 9 Preferences (CODE 2 @2622), 11
Quit. Open… and Save As… are stored disabled and never enabled; their
entries do nothing. Edit is stored disabled and does nothing. Actions:
1 JT 88, 2 JT 232, 3 JT 231, 5 JT 101 and 6 JT 99 on the selected row
(JT 102). Windows: JT 127 with the item number. Every choice ends with
`_HiliteMenu(0)`.

Before every `_MenuSelect` and `_MenuKey`, CODE 2 @1282 clears every
checkmark and sets what is enabled: File > New only with no game open
and an empty name among the 8 slots (JT 142); Close and Save with a
game open; Revert whenever a game is open (its test, player `+$04` ≠
−1, always passes: start-up sets 0, New Game and Save the game's
slot); Actions > Drop and Examine only with an inventory row selected
and the Inventory in front. Apple menu item 1 is the About box. The
winning ending hides the menu bar (JT 282 and JT 283, from JT 143) so
its full-screen window can cover it.

MENU 131 and 132 are stored with their titles disabled. JT 76 (CODE 2
@3906) enables both (JT 264 on item 0) when a game opens and disables
them when it closes, then calls `_DrawMenuBar` and sets `-$1BC8`;
nothing else touches them, so Actions and Windows are live exactly
while a game is open.

---

## Helper index

The small functions the sections above use without describing them,
the ones they describe without naming, and the Mac plumbing around
them: accessors, callbacks, window and
dialog handlers, file and memory glue, the runtime in CODE 1 and the
libraries in CODE 9–16. All were read from the disassembly. Code that
calls the Toolbox stops the emulator unless a check supplies stand-ins
for those traps, as `play_sound` does, so most of those rows are read,
not checked. Names match `formats/symbols.tsv`, which names every
function; offsets are decimal.

### CODE 1 helpers

The VBL’s accessors and checksum helpers, the C runtime (start-up, `atexit`, the multiply and divide helpers, `setjmp`) and the File and Memory Manager glue.

| Where | JT | Name | What it does |
|---|---|---|---|
| CODE 1 @4 | 1 | `vbl_install` | Installs the VBL task: a 74-byte device record (NewPtr) at A5 -$1B9C with vType 1, task @642, count 1 and the game’s A5 at +$10, paused (+$E = 0), with the tick accumulator +$20, the fire and crystal latches +$22 / +$23 and the counter +$3A cleared; then JT 11(0), a kind-0 checksum at +$2C (@5800), `_VInstall`, and vbl\_remove (@620) registered with atexit (JT 27). Last it converts the 26-entry key table (A5 -$1B98) from Mac key codes: word +0 becomes code >> 3 (the byte of the `_GetKeys` map), word +4 the mask 1 << (code & 7). |
| CODE 1 @236 | 2 | `set_game_running` | Sets the VBL device record’s running flag (A5 -$1B9C +$E) to its byte argument and clears the fire and crystal latches (+$22, +$23). The VBL moves the player only while the flag is set (@844). Called by the View window’s activate handler (CODE 3 @16846) and when the View window closes (CODE 3 @14622). |
| CODE 1 @270 | 3 | `game_running` | Returns the VBL running flag (A5 -$1B9C +$E) that JT 2 sets. The main loop (CODE 2 @4), the frame draw (JT 134) and the flash start (CODE 5 @18678) test it. |
| CODE 1 @286 | 4 | `get_player_xy` | Copies player X/Y (two longs at VBL device +$14/+$18) into the caller’s 8-byte buffer. |
| CODE 1 @310 | 5 | `get_view_heading` | Returns view heading = wrap\_angle\_512(device facing +$1E + glance offset +$1C), 0…511. |
| CODE 1 @342 | 6 | `set_player_xy` | Copies an 8-byte X/Y from the caller’s buffer into VBL device +$14/+$18. |
| CODE 1 @366 | 7 | `set_facing` | Sets device facing +$1E to the argument word and clears the glance offset +$1C. |
| CODE 1 @454 | 10 | `read_crystal_latch` | Returns and clears the crystal latch, VBL device record (A5 -$1B9C) +$23, which the VBL sets for key action $100 (Tab, keypad *; @1482). The world tick (CODE 7 @9242) reads it once a tick and discharges the readied crystal (CODE 7 @16002). |
| CODE 1 @584 | 12 | `sample_view_mouse` | Each main-loop pass (JT 12) reads the mouse in View-window coordinates (GetMouse under port -$1586) into VBL record +$46, where the VBL’s mouse steering (@1618) reads it. |
| CODE 1 @620 |  | `vbl_remove` | Exit handler: removes the game’s VBL task (record at A5 -$1B9C) with \_VRemove; JT 1 registers it with atexit. |
| CODE 1 @1832 | 13 | `steering_cursor` | In Mouse movement mode, shows one of nine colour cursors, `crsr` 500–508, by where the pointer is in the view window: 500 + column + 3 × row: column 2 if h > 2·tw, else 1 if h > tw, else 0 (tw, th a third of the portRect's width and height), and the row likewise (504 is the centre); one pixel off the steering keys' edges at h = tw, v = th and v = 2·th. Each is loaded on first use into A5 -$1BC2 and set only when it changes (A5 -$1B9E). Shows the arrow instead when its argument is true, outside Mouse mode, while A5 -$14F6 is set (view inactive), or when the view is not in front or the pointer is outside it. Called by the main loop and by the view window’s create, rebuild, close (CODE 3 @14622) and activate handlers. |
| CODE 1 @4260 | 20 | `skip_c_strings` | Returns the pointer just past n NUL-terminated strings (n = low word of arg 2). |
| CODE 1 @5800 |  | `checksum_init` | Starts a checksum context: srand(TickCount()), salts ctx+0 and ctx+$A with rand(), stores kind at ctx+4 and, for kind 0, zeroes the sum ctx+6. |
| CODE 1 @5866 |  | `checksum_update` | Checksum context update: if kind word ctx+4 is 0, sums the buffer (@5918); kinds 1, 2 and others do nothing. |
| CODE 1 @5918 |  | `checksum_add_words` | Adds len/2 big-endian words from buf into ctx word +6 (an odd trailing byte is dropped). |
| CODE 1 @6000 |  | `checksum_equal` | For a kind-0 context returns 1 if ctx+6 equals ref+6, else 0; other kinds return 0 or leftover d0. |
| CODE 1 @6508 | 0 | `rt_start` | Program entry (JT 0): \_RTInit (@6984); on -1 \_SysError -491 with ’Data initialization failed!’; else setjmp(A5 -$312), main(argc, argv, envp) = JT 72, then exit(result). |
| CODE 1 @6622 |  | `cplus_init` | \_\_CplusInit: calls each A5-relative static constructor listed in CODE resource ’%\_Static\_Constructor\_Destructor\_Pointers’ and hooks JT 26 as destructor; PID has no such resource, so nothing runs. |
| CODE 1 @6848 | 26 | `cplus_dtors` | Dtors\_\_Fv (JT 26): if constructors ran (count A5 -$40A), calls their destructors in reverse order from the same named CODE resource; a no-op in PID. |
| CODE 1 @6984 |  | `rt_init` | \_RTInit: expands DATAINIT (JT 305; -1 on failure); outside the MPW shell (low-mem $316 ’MPGM’) sets argc 1 and argv[0] = CurApName as a C string; runs static constructors. |
| CODE 1 @7488 | 27 | `atexit` | Think C atexit: puts fn in the first free slot of 32 at (\*A5 -$3EE)+$10…+$8C; returns 0, or 1 if full. |
| CODE 1 @7570 | 28 | `exit` | Think C exit: masks status to 24 bits and calls \_RTExit (@7602). |
| CODE 1 @7602 |  | `rt_exit` | Think C \_RTExit: calls exit procs last-first, stores status if A5 -$3E0 set, then table exit proc or longjmp. |
| CODE 1 @7708 | 29 | `lmul` | 32x32 multiply runtime, d0 = d0 \* d1 (low 32 bits) from three mulu.w partial products. |
| CODE 1 @7746 | 30 | `ldiv_signed` | Signed 32-bit divide runtime, d0 = d0 / d1. |
| CODE 1 @7782 | 31 | `ldiv_unsigned` | Unsigned 32-bit divide runtime, d0 = d0 / d1. |
| CODE 1 @7818 | 32 | `lmod_signed` | Signed 32-bit remainder runtime, d0 = d0 % d1 (takes the dividend’s sign). |
| CODE 1 @7898 | 33 | `lmod_unsigned` | Unsigned 32-bit remainder runtime, d0 = d0 % d1. |
| CODE 1 @8010 |  | `setjmp` | Think C setjmp: saves d2-d7, return address, a2-a4, a6-a7 into the jmp\_buf and returns 0. |
| CODE 1 @8022 |  | `longjmp` | Think C longjmp: restores the jmp\_buf registers and returns val (0 becomes 1) at the setjmp site. |
| CODE 1 @8040 | 34 | `sig_dfl` | Think C default signal action: exits via \_RTExit with status (lowest set bit index + 1) << 24. |
| CODE 1 @8124 | 35 | `get_ptr_size` | GetPtrSize(p) Pascal glue: \_GetPtrSize, returning 0 instead of a negative Memory Manager error. |
| CODE 1 @8138 | 36 | `get_handle_size` | GetHandleSize(h) Pascal glue: \_GetHandleSize, returning 0 instead of a negative Memory Manager error. |
| CODE 1 @8152 | 37 | `nget_trap_address` | NGetTrapAddress(trapNum, trapType) glue: ToolTrap (1) uses \_GetToolTrapAddress, OSTrap (0) \_GetOSTrapAddress; CODE 9 @4 uses it to test for WaitNextEvent. |
| CODE 1 @8172 | 38 | `equal_string` | Pascal glue for `EqualString(a, b, caseSens, diacSens)`: picks the `_EqualString` variant from the two flags and returns true when the strings match. Used only by the C library’s console and `dev:` drivers (CODE 13 @3226, @3550) to compare device names. |
| CODE 1 @8236 | 39 | `pbopen` | PBOpen(pb, async) Pascal glue: \_Open ($A000, async $A400), returns OSErr; used only by the C library’s \_fsOpen (CODE 13 @210). |
| CODE 1 @8254 | 40 | `pbclose` | PBClose(pb, async) Pascal glue: \_Close ($A001, async $A401), returns OSErr; used only by the C library’s \_fsOpen (CODE 13 @210). |
| CODE 1 @8272 | 41 | `pbcreate` | PBCreate(pb, async) Pascal glue: \_Create ($A008, async $A408), returns OSErr; used only by the C library’s \_fsOpen (CODE 13 @210). |
| CODE 1 @8290 | 42 | `pbopenrf` | PBOpenRF(pb, async) Pascal glue: \_OpenRF ($A00A, async $A40A), returns OSErr; used only by the C library’s \_fsOpen (CODE 13 @210). |
| CODE 1 @8308 | 43 | `pbseteof` | PBSetEOF(pb, async) Pascal glue: \_SetEOF ($A012, async $A412), returns OSErr; used only by the C library’s \_fsOpen (CODE 13 @210). |
| CODE 1 @8326 | 44 | `open_df` | Pascal glue for `OpenDF(name, vRefNum, &refNum)`: `_HFSDispatch` selector $1A with permission 0 (as allowed), then plain `_Open` if that returns paramErr (−50), as on systems without it. Stores the refNum and returns the result. Opens the data files (CODE 2 @6458) and the new Saved Games file (CODE 2 @9262). |
| CODE 1 @8390 | 45 | `fsclose` | FSClose(refNum) Pascal glue: \_Close on a 50-byte stack parameter block, returns OSErr; closes the Maps, Saved Games and preferences files. |
| CODE 1 @8416 | 46 | `fsread` | FSRead(refNum, &count, buffer) glue: PBRead at fsAtMark, \*count = ioActCount, returns OSErr. |
| CODE 1 @8420 | 47 | `fswrite` | FSWrite(refNum, &count, buffer) glue, same body as JT 46 but PBWrite. |
| CODE 1 @8422 |  | `fsread_write_body` | Shared body of FSRead (@8416, d1 false) and FSWrite (@8420, d1 true): PBRead or PBWrite of \*count bytes at fsAtMark; sets \*count = ioActCount; returns OSErr. |
| CODE 1 @8488 | 48 | `getfinfo` | GetFInfo(fileName, vRefNum, &fndrInfo) Pascal glue: \_GetFileInfo, then copies the 16-byte Finder info to the caller; returns OSErr. |
| CODE 1 @8542 | 49 | `getvol` | GetVol(volName, &vRefNum) Pascal glue: \_GetVol, stores ioVRefNum; its one caller is the disk/machine-id routine (CODE 2 @20758) that guards the preferences. |
| CODE 1 @8576 | 50 | `fscreate` | Create(fileName, vRefNum, creator, fileType) Pascal glue: \_Create, then \_GetFileInfo and \_SetFileInfo to set type and creator; init\_save\_file creates Saved Games with it. |
| CODE 1 @8638 | 51 | `fsdelete` | FSDelete(fileName, vRefNum) Pascal glue: \_Delete ($A009), returns OSErr; init\_save\_file deletes a half-written Saved Games with it, as does the C library (CODE 13 @4). |
| CODE 1 @8674 | 52 | `fsrename` | Rename(oldName, vRefNum, newName) Pascal glue: \_Rename ($A00B) with ioMisc = new name, returns OSErr; used only by the C library’s \_fsFAccess (CODE 13 @4). |
| CODE 1 @8718 | 53 | `setfinfo` | SetFInfo(fileName, vRefNum, &fndrInfo) Pascal glue: \_GetFileInfo, copies 16 bytes of Finder info in, \_SetFileInfo; the GetFileInfo error is not checked. |
| CODE 1 @8776 | 54 | `geteof` | GetEOF(refNum, &logEOF) Pascal glue: \_GetEOF ($A011), stores the logical EOF; repair\_saved\_games uses it to count the world blocks in Saved Games. |
| CODE 1 @8810 | 55 | `seteof` | SetEOF(refNum, logEOF) Pascal glue: \_SetEOF ($A012) with ioMisc = new length, returns OSErr; used only by the C library’s \_fsIoctl (CODE 13 @1372). |
| CODE 1 @8842 | 56 | `getfpos` | GetFPos(refNum, &filePos) Pascal glue: \_GetFPos ($A018), stores ioPosOffset; used only by the C library’s \_fsIoctl (CODE 13 @1372). |
| CODE 1 @8876 | 57 | `setfpos` | SetFPos(refNum, posMode, posOff) Pascal glue: \_SetFPos ($A044), returns OSErr; positions every Saved Games and Maps read and write. |
| CODE 1 @8914 |  | `pbhgetvol` | PBHGetVol(pb, async) Pascal glue: trap $A214 (async $A614), returns OSErr; used by hgetvol (JT 61). |
| CODE 1 @8932 | 58 | `pbgetfcbinfo` | PBGetFCBInfo(pb, async) Pascal glue: \_HFSDispatch selector 8 ($A260, async $A660), returns OSErr; used only by the C library’s \_fsOpen (CODE 13 @210). |
| CODE 1 @8954 | 59 | `pbhopen` | PBHOpen(pb, async) Pascal glue: trap $A200 (async $A600), returns OSErr; used by hopen (JT 62) and the C library’s \_fsOpen. |
| CODE 1 @8972 | 60 | `pbhopenrf` | PBHOpenRF(pb, async) Pascal glue: trap $A20A (async $A60A), returns OSErr; used only by the C library’s \_fsOpen (CODE 13 @210). |
| CODE 1 @8990 |  | `pbhcreate` | PBHCreate(pb, async) Pascal glue: trap $A208 (async $A608), returns OSErr; used by hcreate (JT 63). |
| CODE 1 @9008 |  | `pbhdelete` | PBHDelete(pb, async) Pascal glue: trap $A209 (async $A609), returns OSErr; used by hdelete (JT 64). |
| CODE 1 @9026 |  | `pbhgetfinfo` | PBHGetFInfo(pb, async) Pascal glue: trap $A20C (async $A60C), returns OSErr; used by hcreate (JT 63). |
| CODE 1 @9044 |  | `pbhsetfinfo` | PBHSetFInfo(pb, async) Pascal glue: trap $A20D (async $A60D), returns OSErr; used by hcreate (JT 63). |
| CODE 1 @9062 | 61 | `hgetvol` | HGetVol(volName, &vRefNum, &dirID) Pascal glue around PBHGetVol. |
| CODE 1 @9134 | 62 | `hopen` | HOpen(vRefNum, dirID, name, permission, &refNum) Pascal glue around PBHOpen. |
| CODE 1 @9224 | 63 | `hcreate` | HCreate(vRefNum, dirID, name, creator, type): PBHCreate, then PBHGetFInfo/PBHSetFInfo for type and creator. |
| CODE 1 @9358 | 64 | `hdelete` | HDelete(vRefNum, dirID, name) Pascal glue around PBHDelete. |
| CODE 1 @9422 | 65 | `find_folder` | FindFolder glue (MacsBug FINDFOLDER): real Folder Manager if Gestalt ’fold’ bit 0; otherwise the boot volume’s blessed System Folder for eight types including ’pref’, else paramErr. |
| CODE 1 @9766 | 66 | `hand_to_hand` | HandToHand(&h) Pascal glue: replaces \*h with a copy made by \_HandToHand and returns the OSErr; used by shape\_pixmap (CODE 5 @2170) and CODE 9. |
| CODE 1 @9788 | 67 | `gestalt` | Gestalt(selector, &response) glue: calls \_Gestalt when implemented, else emulates ’vers’ ’mach’ ’sysv’ ’proc’ ’fpu ’ ’qd  ’ ’kbd ’ ’atlk’ ’mmu ’ ’ram ’ ’lram’ from low memory; others -5551. |
| CODE 1 @10314 | 68 | `iu_comp_string` | IUCompString(aStr, bStr) glue: IUMagString (Pack6 selector 10) on two Pascal strings, 0 if equal; @10322 is IUEqualString (selector 12). The Nuclear Device dialog checks the code with it. |
| CODE 1 @10362 | 69 | `ctopstr_pascal` | Think C CtoPstr (pascal): C string to Pascal string in place, length capped at 255; returns the pointer. |
| CODE 1 @10416 |  | `ptocstr_pascal` | Think C PtoCstr (pascal): Pascal string to C string in place; returns the pointer. |
| CODE 1 @10480 | 71 | `c2pstr` | C-convention c2pstr: C string to Pascal string in place (at most 255 chars); returns the pointer. |

### CODE 2 helpers

Start-up checks, the menus, the preferences record, the Saved Games and Maps files, the arming dialog and the sound setup.

| Where | JT | Name | What it does |
|---|---|---|---|
| CODE 2 @588 |  | `handle_event` | The main loop’s event dispatcher. Mouse-down: `_FindWindow`; at the wrong screen depth a click outside the menu bar and system windows only shows the 256-colour warning (JT 128). Otherwise the menu bar goes to `_MenuSelect` and the menu dispatcher (@1622, after the enables @1282), system windows to `_SystemClick`, content to JT 124, drag and grow to JT 121 and JT 120 followed by storing the window rects in the preferences (JT 118) and writing the file (JT 280), the close box to JT 126, the zoom box to JT 125. Key-down and auto-key: Command with a printable character goes to `_MenuKey` and the menu dispatcher, unless it is a keypad key (key codes $52–$5C), which is dropped; other keys go to the front window (JT 123), or show the depth warning. Update: JT 119. Activate: JT 122. Resume: arrow cursor, front window reactivated, sound channels opened (@18948), depth checked (JT 129). Suspend: sound channels disposed, front window deactivated. |
| CODE 2 @1282 |  | `update_menu_enables` | Before MenuSelect/MenuKey: enables File New (no game, some Saved Games name empty), Close and Save (game open), Revert (also slot player+$04 not -1), Drop/Examine (inventory row selected, Inventory frontmost). |
| CODE 2 @2174 |  | `init_application` | Start-up, the first call in JT 72: `_MaxApplZone`, four `_MoreMasters`, the Toolbox managers (`_InitGraf` with thePort at A5 -$464), three `_GetNextEvent`s, MBAR 128 with the desk accessories in menu 128; the system checks (@3640), JT 114, JT 177, the depth check (JT 129), shapes (JT 180(0), JT 184), the dialog banner (JT 284 with @2458; see **The banner**), JT 261, JT 152, JT 192, JT 147 and the VBL (JT 1); the preferences file STR# 2004[4] (JT 281, defaults @3444), the data files (@6458), sound (@18508), the path table (JT 14) and the movement mode (JT 11). |
| CODE 2 @2458 | 73 | `draw_dialog_banner` | The dialog draw callback (JT 73, set through JT 284 at start-up), called by the standard filter on update: paints a black band image-height+10 (30) tall across the top of the portRect grown by 4 and CopyBits (srcCopy) the PATHWAYS INTO DARKNESS wordmark ($C001) at +10,+5. Every dialog and alert using JT 286 but Saved Games, which clears the callback; see **The banner**. |
| CODE 2 @3640 |  | `check_system_requirements` | Startup SysEnvirons(2) check: fatal STR# 128[2] on error or System < 6.0.5, [1] without Color QuickDraw, [0] only for CPU code 0, [3] if FreeMem < 1,900,000. |
| CODE 2 @3822 | 75 | `first_time_alert` | One-time tutorial alerts, skipped in Expert Mode (prefs +$43): kind 0 shows ALRT 2008 (first pickup, from CODE 7 @13800), kind 1 ALRT 2007 (first corpse sector, from CODE 7 @9956), through JT 289 with the standard filter (JT 286), between JT 137(0) and JT 137(1). The callers test and set the once-bits (player +$14C bit 0, +$14B bit 7). |
| CODE 2 @4134 |  | `prefs_window_rects` | Returns a pointer to the window-rectangle block inside the preferences record (prefs + 4). |
| CODE 2 @4678 |  | `protection_filter` | The copy-protection dialog’s filter (DLOG 2007, passed at @4406). Its state is the dialog’s refCon: a pick count and the picked image numbers. A click on one of the six pictures (rects from @5606) adds it while fewer than four are picked; with four picked, a click on a picture compares them with the answer for the page side asked (A5 -$1C7C, four bytes each, through the table at A5 -$1BE4) and clears the state’s `+8` flag on a match. Delete or Left Arrow takes the last pick back. Updates redraw the picks from collection 61. Everything else goes to JT 286. Never reached in this copy: the patched branch at @4292 skips the dialog. |
| CODE 2 @5478 |  | `protection_wrong_answer` | Copy-protection wrong answer: erases the picked-monster row (DLOG 2007 item 4), zeroes the pick count, replaces item 5 with STR# 2014[0] ’That is incorrect, try again.’, beeps. |
| CODE 2 @5606 |  | `protection_pick_rect` | Copy protection: returns the rect for the n-th picked monster (image $DE80 \| k, collection 61) in the answer row: left to right, 10-pixel gaps, vertically centred. |
| CODE 2 @5996 |  | `verify_prefs_checksum` | Recomputes the preferences checksum; if it differs from the word at prefs +2, inverts the id byte at prefs +$4A. |
| CODE 2 @6034 |  | `store_prefs_checksum` | Stores the preferences checksum (@6062) into prefs +2. |
| CODE 2 @6062 |  | `prefs_checksum` | Returns the 16-bit sum of the 78 bytes at prefs +4…+$51 (window rects, pass time, counter, options, id). |
| CODE 2 @6458 |  | `open_data_files` | Startup: atexit(close\_data\_files), allocates the 1,780-byte Saved Games header (A5 -$1ADC), opens Maps (else fatal STR# 128[11]) and Saved Games, creating it if missing, then reads and repairs it. |
| CODE 2 @6746 | 77 | `load_game` | Begin on the Saved Games screen: reads slot k’s player record (@9788) and requires its first word to be 12 (else error −1); copies the slot’s block-index row to the live row 9 (@10356); reads the level’s world block (@10066) and level record (@9968); runs the load path at the saved position and facing (@8546); opens the game windows at the saved rects (JT 116, with the rects from @4134); posts STR# 2005[18] “Restoring game on “%P”.” (@9078). A file error shows ALRT 129 (JT 265) with an STR# 128 index from @10790. Returns true on success. |
| CODE 2 @7720 | 79 | `save_game` | Save to slot k under a name: stores the current level’s world block in a fresh block (@8436), copies the live block-index row 9 into slot k’s row (@10356), names the slot (@10450) and writes the header (@9704); then sets player +4 = k and writes the player record (@9872). A file error shows ALRT 129 (JT 265) with an STR# 128 index from @10790. Returns true on success, and also when only the world block failed (see **Repair on open**). Called from the Save dialog (CODE 3 @22732). |
| CODE 2 @7854 |  | `clear_current_level` | Sets the current level (A5 -$1AD8) to −1. Called once, from JT 76 (@4064), which opens and closes games. |
| CODE 2 @8274 | 81 | `show_slot_names` | Copies Saved Games names into a dialog: for slot k = first … first + count − 1, `_SetDialogItemText` of item base + k to the 128-byte name at A5 -$1ADC + k × 128. Saved Games and Save call it with base 3 for all 8 slots (items 3–10), and with count 1 to restore one name. |
| CODE 2 @8370 | 82 | `clear_slot_name` | Delete Game: sets slot k’s name to the empty string (@10450) and writes the header (@9704). The player record stays in the file; a slot with an empty name counts as free, and its world blocks become free for reuse (@10670). |
| CODE 2 @8400 | 83 | `get_slot_name` | Copies Saved Games slot k’s 128-byte name from the header buffer (A5 -$1ADC + k\*128) to the caller’s buffer. |
| CODE 2 @8436 |  | `save_live_world_block` | Writes the world block in memory to a fresh block: takes the lowest block index from 25 up that no named slot, the template row 8 or the live row 9 uses (@10670), records it in the live row (table[9][level], file 0x06C2 + 2 × level, level = A5 -$1AD8) and writes the block there (@10174). Does nothing on level 24. A write error shows ALRT 129 (JT 265) and returns false. Called by Save (JT 79) and on level change (JT 80). |
| CODE 2 @9078 |  | `arrive_on_level` | Level arrival: fetches the level name STR# 2018[player +$54]; if the format string is not NULL, posts sprintf(fmt, name) to Messages (JT 348, JT 112): STR# 2005[18] from load, [19] from Revert, the caller’s string from level change (JT 80); New Game passes NULL. Then runs JT 250 on the arrival cell (JT 160) with A5 -$8EC set, so a level-change cell there does not fire, sets the View title (JT 131), redraws the Progress panel (JT 110(1)) and draws a frame (JT 134). |
| CODE 2 @9214 |  | `close_data_files` | Exit handler: closes the Maps file (-$1AD6) and the Saved Games file (-$1AD4) if their refnums are not -1. |
| CODE 2 @9968 |  | `read_level_record` | Reads level N’s $41C2-byte record from Maps into the level buffer; fatal STR# 128[10] (Maps corrupted) on error. |
| CODE 2 @10300 |  | `player_record_offset` | Returns the Saved Games file offset of slot k’s player record: k \* $B3C + $6F4. |
| CODE 2 @10328 |  | `world_block_offset` | Returns the Saved Games file offset of world block i: i \* $2398 + $774C. |
| CODE 2 @10356 |  | `copy_block_row` | Copies one row of the Saved Games block-index table (25 words at A5 -$1ADC + $500 + row × 50) to another. Load copies the slot’s row to the live row 9, Revert likewise, Save row 9 to the slot, New Game the template row 8 to the slot and to row 9. |
| CODE 2 @10450 |  | `set_slot_name` | Copies a 128-byte name into Saved Games slot k of the header buffer (A5 -$1ADC + k\*128); New Game, Save (JT 79) and Delete Game (JT 82) use it. |
| CODE 2 @10492 |  | `repair_saved_games` | Counts world blocks in the file; empties any named slot 0–7 whose table holds a block at or past the end, then ALRT 129 with STR# 128[15] and code −1, and rewrites the header. |
| CODE 2 @10670 |  | `find_free_world_block` | Returns the lowest world-block index >= 25 not used by any named slot’s level table or by rows 8 and 9. |
| CODE 2 @10790 |  | `file_error_string_index` | Maps a File Manager OSErr to an STR# 128 index: locked or write-protected → 9, disk or directory full → 7, other → 6. |
| CODE 2 @11608 | 86 | `examine_dialog` | Examine (DLOG 2006 through JT 290): stores the selected inventory record (from CODE 3 @3074) in the dialog’s refCon for its filter (CODE 2 @13268), switches to the true palette (JT 137(0)), shows the dialog and runs `_ModalDialog` until OK (item 1), then disposes of it and calls JT 137(1). |
| CODE 2 @11928 | 89 | `search_dialog` | Search: returns false at once when nothing is on the cell (@13560 with no list). Otherwise DLOG 2002 (JT 290) with filter @12532: a one-column List Manager list in item 2 (LDEF 0; the scroll bar in its right 15 pixels, rows 13 high with the text baseline 10 down, lOnlyOne) filled by @13560, its handle in the refCon. Each pass enables Take (item 5, JT 288) only while a row is selected; Take runs @13818 and @14298. Done (item 1) closes it: `LDispose`, `_DisposeDialog`, JT 137(1). Returns true. |
| CODE 2 @12260 | 90 | `confirm_delete_game` | Delete Game confirmation: `_ParamText` ^0 = STR# 1002[16] (“…permanently delete the saved game “^1”?”), ^1 = the slot name; ALRT 2006 with the standard filter (JT 286) between JT 137(0) and JT 137(1); then clears the four strings. Returns true on item 1 (Yes). |
| CODE 2 @12532 |  | `search_dialog_filter` | Search dialog (DLOG 2002) filter: keys go to @12904, and those it does not take go to JT 286 (Return, Enter and Command-period press Done; D and T press Done and a lit Take); clicks in the list go to LClick (double-click = Take, item 5), other clicks to JT 286. On its update it redraws the list (font 1, size 10), frames item 2's rect grown by 1, redraws the picture, then passes the update to JT 286, which rings Done. A single click in the list returns true without setting itemHit (CODE 2 @12722–@12760), and search\_dialog keeps its item variable between passes (CODE 2 @12178–@12224), so unless \_ModalDialog clears itemHit first, a single click right after Take takes that row too. |
| CODE 2 @12904 |  | `search_list_key` | Search list keys: Up/Down step the selection (with none, Down picks the first row, Up the last), Home/PageUp the first, End/PageDown the last; refreshes the picture; never scrolls. |
| CODE 2 @13268 |  | `examine_dialog_filter` | Examine dialog (DLOG 2006) filter: on an update for the dialog, in font 1 size 10, `_TETextBox` (flush left) of the inventory line (JT 209 with 1) bold in item 2 and of STR# 1001[id] plain in item 4, then the picture in item 3 (@14010); every event then goes to JT 286. |
| CODE 2 @13560 |  | `fill_search_list` | Lists the items on the player’s cell for Search: walks the world t1 table (+$1E4, count +$1E2) and, for each entry whose object (+$3D8 + 16 × index) is on the player’s cell (JT 160, JT 174), adds a row (`LAddRow`) holding the item’s bare name (JT 209 with 0 on its t2 record at +$25C; no suffix, no round count) and selects row 0. With a NULL list it only checks. Returns true if any item is there. |
| CODE 2 @13818 |  | `search_take_selected` | Search’s Take: takes the selected row’s t1 item (@14132) with JT 216; if that moved anything, tells the inventory window how many rows were added (JT 100, with the row count from JT 219 taken first) and deletes the list row (font 1, size 10 in the dialog port), selecting the row that takes its place, or the one above when it was the last. |
| CODE 2 @14010 |  | `draw_dialog_picture` | Paints a dialog rect black (\_PaintRect in the pen) and, for a non-zero shape descriptor, CopyBits (srcCopy) its .256 image (JT 186 with copy 1, so index 0 shows as 255) scaled to fit, aspect kept, centred (JT 274) in the rect inset by 5. The whole image is the source rect and the fitted rect the destination; which pixels repeat or drop is QuickDraw's. No shading table. Used by Search, Examine and Speak. |
| CODE 2 @14132 |  | `search_selected_t1` | Returns the world t1 index of the selected Search-list row: the r-th t1 entry (+$1E4) whose object stands on the player’s cell; -1 if nothing is selected. |
| CODE 2 @14298 |  | `search_show_selected` | Draws the selected Search item’s picture in DLOG 2002 item 3 (descriptor via JT 211 from its world t2 record at +$25C), or blanks it if nothing is selected. |
| CODE 2 @17638 |  | `speak_dialog_filter` | Speak dialog (DLOG 2001) filter used by talk\_input: on update redraws the corpse’s current line (@17766) and its picture (descriptor at -$1ABE +4) in item 3. Every event then goes to JT 286. |
| CODE 2 @17766 |  | `draw_corpse_text` | Erases Speak dialog item 4 and draws the corpse’s current line (C string at -$1ABE +6) with TETextBox in font 1, size 12, left aligned. |
| CODE 2 @17890 |  | `corpse_shape_at_player` | Returns the descriptor of the first object on the player’s cell (sector +$C, then links +$E) with tag 6 and selector 28, 32, 33 or 37 (`.256` 156, 160, 161, 165), else $C000. JT 92 stores it at -$1ABE +4 for the Speak picture. |
| CODE 2 @18508 |  | `sound_init` | Sound set-up at start-up (@2174): allocates the group table (A5 -$1AA6, 64 × 32 bytes) and three 16-byte channel records (A5 -$1AB4, each with a 1,060-byte SndChannel at +$C), zeroes the group count (A5 -$1A9E) and byte total (A5 -$1AA2), stores the completion callback @19954 in A5 -$1ABA, opens the Sounds file (STR# 2004[2]) as A5 -$1AB6 (failure: ALRT 128 with STR# 128[11], then quit) and registers @19940 with atexit. Then applies the preferences’ setting and stereo flag (@18830). |
| CODE 2 @18948 |  | `sound_open_channels` | Opens (arg true) or closes the channels: 1 or 3 (pref -$1AAC) SndNewChannel(sampledSynth, mono $80 / stereo $C0); channel 0 failing alerts STR# 128[13], channel 1 or 2 [14]. |
| CODE 2 @19940 |  | `close_sounds_file` | Exit handler: CloseResFile on the Sounds file (refnum A5 -$1AB6), registered with atexit once the file opens (CODE 2 @18664). |
| CODE 2 @20758 |  | `machine_id` | Builds the 8-byte disk/machine id the preferences keep at +$4A: from `_SysEnvirons`(2) the machine type, the System version’s low byte, the processor and the keyboard type, two zeros, hasFPU and hasColorQD; then each character i of the default volume’s name (JT 49) is XORed into byte i mod 8. Defaults (@3444) store it; start-up resets the preferences when it differs (@4150, compare @20904). |
| CODE 2 @20904 |  | `ids_equal_8` | Returns 1 if the two 8-byte blocks at arg1 and arg2 are identical, else 0. |

### CODE 3 helpers

The four game windows (event handlers, panel lists with their scroll bars and buttons), the view window, the About box, and the Saved Games and Save dialogs.

| Where | JT | Name | What it does |
|---|---|---|---|
| CODE 3 @4 | 97 | `about_box` | About box (Apple menu item 1): logo (.256 191 tile 0) above credits from ’clut’ 256 scrolling 1 px per 6 ticks; a key or click on it closes it. |
| CODE 3 @342 |  | `create_about_window` | Builds the About window: loads collection 63 (JT 182), sizes the window to the logo (descriptor $DF80) with 30 pixels round it and 48 more below, centred on the game screen's whole gdRect (A5 -$159A, menu bar included; JT 275 mode 0). Allocates the 18-byte credits record at A5 -$1A9C (`+8` the `clut` 256 script, `+$C` line 0, `+$E` first scroll at TickCount + 240, four seconds), opens a visible dialog-frame window (procID 1), gives it the game palette (A5 -$17AA) and calls @16784(0), sets the credits strip to the bottom of the window (from 63 to 15 pixels above it, 30 in from each side) and draws it all (@710). |
| CODE 3 @664 |  | `about_box_close` | Closes the About box: JT 183(63) releases the logo shapes, CloseWindow, JT 137(1) restores the game palette, then releases ’clut’ 256 and frees the 18-byte record at A5 -$1A9C. |
| CODE 3 @710 |  | `about_box_draw` | Redraws the About window: erases it to the window's default white (no colour is set; text is the default black), CopyBits the PATHWAYS INTO DARKNESS logo (.256 191 tile 0, descriptor $DF80) with its top-left at (30,30), then redraws the credits strip (@836). |
| CODE 3 @836 |  | `about_draw_credits` | Draws the visible credit lines: clips to the strip rect (A5 -$1A9C +0), Geneva 10, lines 12 px apart scrolled by count +$C; line k's baseline at strip top + 12k − scroll + 10, centred; draws the lines whose 12-pixel slot meets the strip; returns true once the ’#E’ line's slot top is above the strip's bottom. |
| CODE 3 @1062 |  | `about_parse_credit_line` | Parses one CR-terminated credits line into a Pascal string: ’#B’ bold, ’#U’ back up a line, ’#L’/’#R’ align left/right (default centred); ’#E’ returns 1 (end); else y += 12. |
| CODE 3 @1722 |  | `close_inventory_window` | Closes the Inventory window (A5 -$1592); called by close\_game\_windows (JT 117). |
| CODE 3 @1736 |  | `inventory_update` | Inventory window update: redraws the weight line, then the panel (separator lines, buttons, controls, rows). |
| CODE 3 @1760 |  | `inventory_zoom` | Inventory zoom-box handler: zooms the window to a standard width of 238. |
| CODE 3 @1792 |  | `inventory_grow` | Inventory grow-box handler: height only, width min = max = 238. |
| CODE 3 @1820 |  | `inventory_activate` | Inventory activate/deactivate: shows or hides its scroll bar and redraws the grow icon. |
| CODE 3 @1848 |  | `inventory_click` | Inventory content click (JT 124): DROP/EXAMINE act on the selected row (A5 -$1712); on a row, the triangle toggles, the name selects, dragging moves it, a double-click uses it. |
| CODE 3 @2604 |  | `inventory_use_row` | Uses the item on inventory row r (JT 214): -19 redraws the row, -20 deselects and removes it, other codes go to ALRT 2000. |
| CODE 3 @2722 | 98 | `inventory_toggle_row` | Opens or closes the container on inventory row r: shows its disclosure triangle half-turned and pressed for 7 ticks (JT 262), then pointing the new way, and calls JT 213. On −19 it opens or closes the panel rows below (@19464) and moves the selection (A5 -$1712) with them, or clears it if it was among the rows that closed; any other code goes to the refusal alert (@3474). Called by the inventory click and Command-arrow keys and by Use (JT 214). |
| CODE 3 @3082 | 100 | `inventory_rows_inserted` | N rows added at row r: selection +1 if r <= selection, or total-weight line redrawn if none; list opens n rows. |
| CODE 3 @3286 | 103 | `inventory_row_removed` | Row r removed: deselects if it was selected, shifts a lower selection up one, closes the row, refreshes weight. |
| CODE 3 @3372 | 104 | `inventory_redraw_row` | Redraws one inventory row r: clips to the list area (@19206), erases the row rect (@19266), draws it with inventory\_draw\_row (@4848), then restores the old clip. |
| CODE 3 @3474 |  | `inventory_refusal_alert` | Inventory refusal: ^0 = STR# 1000[code] (JT 271), ^1 and ^2 = the bare names of rows a and b (JT 222, JT 209 with 0; b = −1 leaves ^2 empty); ALRT 2000 with the standard filter (JT 289, JT 286), the true palette around it (@16784 with 0, then 1); the four ParamText strings are cleared after. The only reader of STR# 1000. |
| CODE 3 @3716 |  | `inventory_drag_rows` | Drags inventory row r and its visible contents (JT 220 rows): a grey (A5 -$47C) XOR outline of their name rects, drawn in a port on the game screen (A5 -$159A), follows the mouse; a container under the pointer is highlighted as the target (@5592); the list scrolls 12 pixels per 7 ticks while the pointer is above or below it. On release, b is the row under the pointer, clamped to the row count (@19930 with 1); outside the list nothing happens. into is set when b is the highlighted target. With n = JT 220(r): b = r does nothing; r < b < r + n shows STR# 1000[1]; b = r + n does nothing unless into is set or b is the row count. Otherwise JT 212(r, b, into) (see **Moving (JT 212)**): −19 selects b, or b + span(b) with into, less n when r < b or b < r < b + span(b) (wrong by n without into, an original quirk), and moves the rows there (@19616); −20 clears the selection and removes the n rows (@19464); other codes go to @3474 with row b (into) or the row of b's parent. |
| CODE 3 @4760 |  | `inventory_draw_weight` | Redraws the inventory weight text in the header left of the buttons (row -1 rect): JT 217 gives STR# 2016 Total Weight, or the selected row’s (A5 -$1712) Weight. |
| CODE 3 @4848 |  | `inventory_draw_row` | Inventory panel row-draw callback: JT 209 text indented (depth+1)\*18; the selected row (A5 -$1712) is backed by the highlight colour (A5 -$6F8 +$18); containers get a disclosure triangle. |
| CODE 3 @4992 |  | `draw_disclosure_triangle` | Draws a disclosure triangle left of a pen point: state 0 points right (closed), 1 down (open), 2 diagonal (mid-animation); filled A5 -$6F8 +$12, or black while pressed. |
| CODE 3 @5316 |  | `inventory_hit_test` | Hit-tests inventory row r at a point: 1 on the name rect, 0 on the disclosure triangle, −1 elsewhere (rects from @5958). Used by the inventory click (@1848). |
| CODE 3 @5410 |  | `track_triangle_press` | Tracks a press on row r's disclosure triangle until the button comes up: draws it pressed (@4992) while the pointer is inside the triangle rect and plain outside, clipped to the list (@19206); returns true if released inside. |
| CODE 3 @5592 |  | `inventory_select_row` | Moves the inventory selection (A5 -$1712) to row r, or to none with −1: redraws the old row’s text plainly, paints the new row in the highlight colour (A5 -$6F8 `+$18`) with its text in the contrasting colour (@6232), and, with the flag set, scrolls it into view (@18972), enables or dims EXAMINE and DROP (@18500) and redraws the weight (@4760). Row text and rects come from @5958. Used by the inventory’s click, key, Use, Drop and redraw paths. |
| CODE 3 @5958 |  | `inventory_row_geometry` | Lays out inventory row r: the line text (JT 209) as a Pascal string into the caller's buffer; the pen point from @19266 moved right (depth + 1) × 18 pixels (JT 223); the name rect from 1 left of the pen to StringWidth + 1 past it; and, for a container, the triangle rect from 20 to 2 pixels left of the name with the open state (JT 208), else state −1 and an empty rect. Shared by the draw, hit-test, select, toggle and drag paths. |
| CODE 3 @6232 |  | `contrast_text_color` | Picks text colour for a background RGB: white (-$65C) if (R+G+B)/3 < $4000, else black (-$656). |
| CODE 3 @6688 |  | `close_player_window` | Closes the Player window (A5 -$1596); called by close\_game\_windows (JT 117). |
| CODE 3 @6702 |  | `set_player_window_title` | Sets the Player window (A5 -$1596) title to a Pascal string, the save name: at creation (@6598) and after a Save in DLOG 2010 (@22742, name capped at 127). |
| CODE 3 @6720 |  | `player_update` | Player window update (JT 119, refCon $83): Health and Power bars, a grey #AAAAAA rule (6,47)-(231,47), the readied weapon name (CODE 3 @7164), the crystal name, then the panel rows (@17920). |
| CODE 3 @6802 |  | `player_activate` | Player window activate/deactivate: shows or hides its scroll bar. |
| CODE 3 @6830 |  | `player_click` | Player window content click: tracks its scroll bar through find\_control; the result is ignored. |
| CODE 3 @6858 |  | `player_key` | Player window keys: Esc, ` or ~ call JT 127(-1) (View / Inventory toggle); other keys go to list scrolling @18612. |
| CODE 3 @6928 |  | `player_grow` | Player grow-box handler: height only, width min = max = 238. |
| CODE 3 @6956 |  | `player_zoom` | Player zoom-box handler: zooms to a standard width of 238. |
| CODE 3 @7164 | 106 | `draw_readied_weapon` | Player window: erases (6,52)–(129,64) and draws the readied weapon's bare name (player +$198; JT 209 with 0, no suffix) at (6,62), in grey (A5 -$6F8 +$30, #878787) when the weapon is a container (JT 207) and word 2 of its first child is 0. With no child it reads record −1's word 2, player +$338, the sixth creature projectile's owner. Called by the Player update (@6720) and when a weapon is readied or reloaded (CODE 7 @17270, CODE 7 @18678). |
| CODE 3 @7892 | 110 | `redraw_player_panel_row` | Redraws Player window panel row n: port to the Player window (A5 -$1596), clip to its list (@19206), draw the row (@8762), then clip and port restored. Called on entering a level (CODE 2 @9078) and when an item changes the score (CODE 6 @8206). |
| CODE 3 @9396 |  | `proficiency_row_index` | Returns how many of the weapon proficiencies before k (player +$66, stride 6, at most 7) have a nonzero rank: proficiency k's place among the shown rows. JT 109 (@7708) adds 6 to get its Player window row. |
| CODE 3 @9560 |  | `count_ranked_proficiencies` | Stores in \*out how many of the 7 weapon-proficiency records (player +$66, stride 6) have a nonzero rank. |
| CODE 3 @10012 |  | `close_messages_window` | Closes the Messages window (A5 -$158E); called by close\_game\_windows (JT 117). |
| CODE 3 @10026 |  | `messages_update` | Messages window update: redraws the clock (JT 113), then the panel (separator lines, buttons, controls, rows). |
| CODE 3 @10050 |  | `messages_activate` | Messages window activate/deactivate: shows or hides its scroll bar. |
| CODE 3 @10078 |  | `messages_key` | Messages window keys: Esc, ` or ~ call JT 127(-1) (View / Inventory toggle); other keys go to list scrolling @18612. |
| CODE 3 @10148 |  | `messages_grow` | Messages grow-box handler: width limited to 250…400, height limits from the list. |
| CODE 3 @10734 |  | `messages_draw_row` | Messages panel row-draw callback: draws ring entry (A5 -$167C + r) mod 20, an 80-byte Pascal string in the 1600-byte handle at A5 -$1680, so row 0 is the oldest. |
| CODE 3 @11138 | 115 | `screen_depth_wrong` | True while A5 -$15A0 is clear, i.e. the screen’s pixel type or size no longer matches the offscreen GWorld. |
| CODE 3 @11162 | 116 | `open_game_windows` | Opens the game windows: closes the Saved Games dialog if it is in front (refCon $86, @22026), then creates the Inventory, Messages, Player and View windows in that order, each in front of all others (behind −1), so they stack View, Player, Messages, Inventory from front to back, each at its preferences rect (prefs +4: View +0, Inventory +8, Player +$10, Messages +$18) when @13054 accepts it, else at its default place; then checks the screen depth (JT 129). Called by Begin (CODE 2 @6746), Revert and New Game. |
| CODE 3 @11310 | 117 | `close_game_windows` | Closes the View, Inventory, Messages and Player windows. |
| CODE 3 @11334 | 118 | `save_window_rects` | Stores each window’s screen-relative rect into a block: view +0, inventory +8, player +$10, messages +$18. |
| CODE 3 @11398 | 119 | `window_update_dispatch` | JT 119 update: refreshes colours (JT 261) and depth; at wrong depth only erases; else redraws by refCon: Messages, Inventory, Player, and the View (JT 132) only when not frontmost. |
| CODE 3 @11622 | 120 | `window_grow_dispatch` | JT 120 grow box: passes the event to drag\_resize\_view (View), inventory\_grow, player\_grow or messages\_grow by refCon; the caller then saves window rects to the prefs file. |
| CODE 3 @11722 | 121 | `window_drag_dispatch` | JT 121 title-bar drag: the View uses its own outline drag (@15576); other windows use DragWindow limited to qd.screenBits.bounds (A5 -$4D8, the main screen); caller saves rects to prefs. |
| CODE 3 @11786 | 122 | `window_activate_dispatch` | JT 122 activate/deactivate (also suspend/resume): calls view\_activate, messages\_activate, inventory\_activate or player\_activate by refCon, Saved Games ($86) to saved\_games\_events; ignored while the depth is wrong. |
| CODE 3 @11940 | 123 | `window_key_dispatch` | JT 123 key-down: sends the char code to the front window’s handler by refCon: typed\_key\_handler (View), messages\_key, inventory\_keys, player\_key; Saved Games ($86) gets saved\_games\_events. |
| CODE 3 @12080 | 124 | `window_click_dispatch` | JT 124 content click: brings a background window to front and still acts on the same click, then passes the local point to Messages buttons, inventory\_click, player\_click or Saved Games. |
| CODE 3 @12272 | 125 | `zoom_game_window` | Zoom-box handler, by refCon: View $80 → @15474, Inventory $82 → @1760, Player $83 → @6956; Messages has none. Called from the event dispatcher (CODE 2 @588). |
| CODE 3 @12366 | 126 | `window_close_box` | JT 126 close box (after TrackGoAway): hides the Inventory window (refCon $82), else nothing; no game window is created with a close box (goAwayFlag 0), so it never fires. |
| CODE 3 @12398 | 127 | `select_game_window` | Brings a game window to the front: 1 View, 2 Inventory (also shown), 3 Messages, 4 Player, as on the Windows menu; −1 (Esc, ` and ~ in any panel) selects the Inventory if the View is in front, else the View. |
| CODE 3 @12502 | 128 | `warn_256_colors` | Non-fatal alert with STR# 128[5] (only works in 256 colors or grays, reset your monitor). |
| CODE 3 @12530 | 129 | `check_screen_depth` | Compares screen and offscreen colour tables; seed changed at same depth → JT 136 resync; depth changed → -$15A0 = 0. |
| CODE 3 @12646 |  | `find_game_screen` | Finds the screen to play on at depth d (8, from JT 114): the main device if it is already an indexed d-bit screen, else the first such device (@12870). Failing that, if a device can switch, ALRT 1000 (JT 289): Change Now sets it to d bits (\_PaletteDispatch SetDepth) and returns it, Quit exits (JT 28). No candidate or a failed switch is fatal: STR# 128[4] (JT 265). The result goes to A5 -$159A. |
| CODE 3 @12870 |  | `device_depth_candidate` | Tests one GDevice for depth d: true if an active screen already indexed at d; otherwise HasDepth (colour, then grey) may record it as the switch candidate, colour preferred. |
| CODE 3 @13054 |  | `validated_window_rect` | Turns a saved screen-relative window rect into global coords (plus game screen gdRect top-left, A5 -$159A) or NULL if empty or off-screen: View inside that screen, others with 20 pixels added above the content inside GrayRgn. |
| CODE 3 @13248 |  | `window_rect_rel_screen` | Stores a window’s content rect in global coordinates (JT 263) minus the game screen’s top-left (A5 -$159A gdRect), the form JT 118 saves into the preferences. |
| CODE 3 @14134 | 130 | `update_light_and_tint` | After the IR goggles or flashlight are switched (JT 214): sets the light radius (A5 -$152E, view +$14) to 7 with the goggles on (player +$132), 5 with the flashlight (+$135), else 3, gated on A5 -$1BCA (always 1); resizes and redraws the view (JT 138, JT 134); applies tint mode 1 with the goggles on, else 0 (JT 202); and shows the frame (JT 132), before the tint change when the goggles have just come off. |
| CODE 3 @14622 |  | `close_view_window` | Closes the View window: tint mode 0 (JT 200), arrow cursor (JT 13 with 1), view marked inactive (A5 -$14F6 = 1) and the game paused (JT 2 with 0), View-open flag A5 -$14F8 cleared, then \_CloseWindow on A5 -$1586. Called by close\_game\_windows (JT 117). |
| CODE 3 @14670 | 131 | `set_view_title` | Sets the View window (A5 -$1586) title; CODE 2 @9078 calls it with the level name, STR# 2018 indexed by player +$54, on entering a level. |
| CODE 3 @14688 | 132 | `blit_view` | Shows the rendered frame: locks the offscreen GWorld (A5 -$159E, JT 293), CopyBits its whole portRect 1:1 into the View window in srcCopy, then unlocks (JT 294). |
| CODE 3 @15312 | 135 | `black_out_view` | Paints the View window's portRect and the offscreen GWorld's (A5 -$159E, made current through JT 297 / JT 298) black (A5 -$656), so the fade back in shows black. Used after the fade out for rest, death, a level change and the ending. |
| CODE 3 @15406 | 136 | `rebuild_offscreen` | If the view window exists, UpdateGWorld the offscreen (-$159E) to the view’s global rect, reset cursor, redraw view. |
| CODE 3 @15576 |  | `drag_view_window` | View title-bar drag: a grey XOR outline (@17092) follows the mouse inside the game screen (content top >= desktop top + 10), x moving in 4-px steps; then MoveWindow. |
| CODE 3 @16776 |  | `view_click` | View window content-click handler; does nothing. |
| CODE 3 @16784 | 137 | `set_dialog_palette` | Palette switch around dialogs and alerts. With 0, if the View window is open (A5 -$14F8), active (A5 -$14F6 clear) and at the right depth (JT 115), it first dims the paused frame (@17260) and shows it (JT 132); then JT 187(flag): 0 the true palette, 1 back to the game palette. |
| CODE 3 @16846 |  | `view_activate` | View activate: game runs (JT 2) only if active and depth OK; on deactivate arrow cursor, all sound stopped, frame redrawn. |
| CODE 3 @17092 |  | `frame_window_outline` | Draws a window-shaped outline for a global content rect: frame plus 19-px title bar, the title bar’s bottom line and the 16-px grow-box corner, in screen-port coordinates. |
| CODE 3 @17260 |  | `dim_paused_view` | Dims the 3D view while paused: draws a frame if none (A5 -$14F4), then once (-$14F2) remaps every offscreen pixel through JT 178’s table: shade band 9, indices $6A-$79 black. |
| CODE 3 @17620 |  | `init_panel_record` | Sets up a panel window's record at window +$9C: font 1, size 10; an invisible scroll bar (\_NewControl procID 16) at +0; row-draw callback +4; grow flag +$E (the window may grow past its rows, @18286); header height +$10; button count +$18 and a pointer to the 72-byte buttons at +$1A; then the row count (@21670) and button layout (@21536). With the scroll-to-end flag (Messages) the list starts at its bottom. Called by the Inventory, Player and Messages create routines. |
| CODE 3 @17920 |  | `draw_panel` | Panel redraw body: grow icon (@20834), double rule at y = header (panel+$10) and +2, each header button in its stored state, the scroll bar, then all visible rows. |
| CODE 3 @18082 |  | `activate_panel` | Panel activate/deactivate: shows or hides the scroll bar (panel+0) and redraws the grow icon (@20834); shared by the Inventory, Player and Messages activate handlers. |
| CODE 3 @18150 |  | `zoom_panel` | Panel zoom box: standard size = width argument x max(all rows + header + 3, header + 75), placed by JT 273; then EraseRect, \_ZoomWindow, InvalRect, scroll-bar refit (@20634). |
| CODE 3 @18286 |  | `grow_panel` | Panel grow box: width limits from the two arguments, height from header+75 to 32000 (panel+$E set) or the whole list; SizeWindow, invalidate, refit scroll bar (@20634) and buttons (@21536). |
| CODE 3 @18500 |  | `set_panel_button_state` | Sets header button n’s state (+$42: 0 up, 1 pressed, 255 disabled); if changed, redraws only its label, grey #777777 when disabled. Inventory dims EXAMINE and DROP without a selection. |
| CODE 3 @18612 |  | `panel_scroll_key` | Panel list keys: Home (char 1) to the top, End (4) to the bottom, Page Up / Page Down (11 / 12) half the visible height, up / down arrow (30 / 31) 13 pixels, one row. Moves the scroll bar value and scrolls the list (@20296). Used by the Inventory, Player and Messages key handlers. |
| CODE 3 @18972 |  | `scroll_row_into_view` | Scrolls a panel list so row r is fully visible, with a 2-pixel margin. |
| CODE 3 @19104 |  | `scroll_panel_by` | Scrolls a panel list by delta pixels through its scroll bar (Control Manager clamps) and redraws via @20296; returns false if delta is 0 or already at that end. |
| CODE 3 @19206 |  | `clip_to_panel_list` | Sets a panel window’s clip region to its list rectangle (@19870) and returns the previous clip region for the caller to dispose of and restore. |
| CODE 3 @19266 |  | `panel_row_rect` | Returns a panel row's 12-pixel rect and text pen point: row r spans the list width at header + 5 + 13r − scroll offset, pen 4 in and 10 down. Row −1 is the header line, from x 4 to 4 left of the leftmost button, centred in the header, pen at its left. |
| CODE 3 @19464 |  | `open_panel_rows` | Adds n rows at row r of a panel list (negative n removes): updates the row count (@21670), scrolls rows from r down by 13n pixels, redraws the gap. |
| CODE 3 @19616 |  | `move_panel_rows` | Moves a block of count rows from row a to row b with one 13\*count-pixel ScrollRect over the rows between, redrawing the exposed band; used by inventory drag-and-drop (CODE 3 @3716). |
| CODE 3 @19822 |  | `scroll_list_lines` | Scrolls a panel’s list area up by n rows of 13 pixels and redraws the exposed rows. |
| CODE 3 @19870 |  | `get_panel_list_rect` | Returns a panel window’s list rectangle: x from 0 to the scroll bar (panel+$16 = width-15), y from header+3 (panel+$10) for the visible height (panel+$14). |
| CODE 3 @19930 |  | `panel_row_at_point` | Panel row under a local point: (v+scroll-header-5)/13; -1 if outside the list rectangle or rows 0…rows-1, unless the clamp flag is set (then clamped to 0…rows). |
| CODE 3 @20074 |  | `draw_panel_rows_between` | Redraws the panel rows touching a vertical band (y offsets from the list top), clipped to that band, by calling the panel’s row-draw callback (panel+4) for each row. |
| CODE 3 @20296 |  | `apply_panel_scroll_value` | Brings a panel’s list in line with its scroll bar: scrolls the list area by (control value - stored offset panel+$8) pixels and stores the new offset. |
| CODE 3 @20372 |  | `scroll_panel_rect` | Scrolls a rectangle of a panel window up by dy pixels (down if negative) with \_ScrollRect and redraws the rows in the exposed region through @20074. |
| CODE 3 @20494 |  | `panel_scroll_action` | TrackControl action procedure for panel scroll bars: arrows scroll 13 pixels (one row), page areas half the visible list height; then redraws via @20296. |
| CODE 3 @20634 |  | `fit_panel_scroll_bar` | Refits a panel to its window: visible height, list width, scroll offset clamp, 16-wide scroll bar from header+2 to bottom-14 with new maximum and value; bar shown only when frontmost. |
| CODE 3 @20834 |  | `draw_panel_grow_icon` | Draws the window’s grow icon with the clip limited to the right 15-pixel column below the header (from panel+$10+3), keeping DrawGrowIcon’s scroll-bar lines out of the header and list. |
| CODE 3 @20912 |  | `get_panel_button_rect` | Header button n’s rectangle: left at +$44 and width +$46 of its 72-byte record, 16 pixels tall, centred vertically in the header ((panel+$10 - 16)/2). |
| CODE 3 @21020 |  | `draw_panel_button` | Draws header button n: face #DDDDDD, #555555 when pressed (state 1); #333366/#CCCCFF double frame, swapped when pressed; label at left+7, grey #777777 when disabled (255). Flag: label only. |
| CODE 3 @21310 |  | `track_panel_button` | Finds the enabled header button under a click and tracks it like a push button (pressed look while the mouse is inside); returns its index if released inside, else -1. |
| CODE 3 @21536 |  | `layout_panel_buttons` | Lays out header buttons from the window’s right edge leftward: each is its title’s StringWidth + 14 wide with 2-pixel gaps, so STR# order reads right to left. |
| CODE 3 @21670 |  | `set_panel_row_count` | Sets a panel’s row count and content height (13 x rows + 4), refits the scroll bar, scrolls the list if its offset shrank, then redraws the scroll bar. |
| CODE 3 @22026 | 140 | `close_saved_games_dialog` | JT 140; closes the modeless Saved Games dialog (A5 -$158A): frees art collection 60 (JT 183), \_CloseDialog, disposes its detached DITL, then @16784(1) restores the game palette. |
| CODE 3 @22776 | 142 | `saved_games_has_empty_slot` | JT 142; true if any Saved Games slot name (items 3-10) is empty; CODE 2 @1282 enables File > New only then, and only with no game open. |
| CODE 3 @22852 |  | `update_saved_games_buttons` | Saved Games: New Game (13) dims when all 8 are named, Begin (1) and Delete Game (14) when none; empty focus moves to the first name or hidden item 16. |
| CODE 3 @23116 |  | `draw_saved_games_picture` | Draws the Saved Games picture: tile 0 of .256 resource 188 (shape $DE00, cache slot 60) copied into dialog item 15, the 167 x 312 box on the left. |
| CODE 3 @23232 |  | `save_dialog_filter` | ModalDialog filter for Save (DLOG 2010): name-field clicks and keys it handles return item 13; the rest go to JT 286. |
| CODE 3 @23368 |  | `saved_games_filter` | Saved Games event pre-filter before DialogSelect: update redraws the picture; name clicks via @23534 (a double-click returns Begin, item 1); keys via @23740; handled events are nulled, then JT 286. |
| CODE 3 @23534 |  | `slot_list_click` | Saved Games click in a slot name (items 3-10): selects a named slot, swallows clicks on empty ones, flags a double-click (within DoubleTime of the last click, whose time is A5 -$1718); does nothing in editable mode. |
| CODE 3 @23740 |  | `slot_list_key` | Keys in slot-name lists: arrows and Tab/Shift-Tab step slots (@24112); Return/Enter starts editing and Esc restores the stored name (Save only); Cmd-X/C/V blocked; Saved Games swallows typing. |
| CODE 3 @24112 |  | `step_slot_selection` | Moves the slot-name selection by +-1, wrapping 3-10; Saved Games skips empty names, Save restores the slot being left to its stored name (JT 81) and clears the edited flag. |
| CODE 3 @24278 | 143 | `winning_sequence` | The winning sequence, from the ending (CODE 2 @6106): a black window over the whole game screen (refCon $87, A5 -$14DA; menu bar hidden on the main screen, JT 282) in the game palette; last-save tick A5 -$1BDE set to now and the game closed (JT 76 with 0); collection 59 loaded with JT 180(59), JT 181(0), JT 184, so the palette is resource 187's 102 colours alone (see **Fades**); the window filled in palette entry 48 (black, animated); image $DD80 centred (JT 275); sound 10720 and the white-fade set-up (CODE 3 @24968). After the sound and 120 ticks, sound 10710 and six 5-tick steps: frames $DD81–$DD85 offset by the (v, h) table at A5 -$14EE, fade steps from the second (CODE 3 @25096). Then it waits for 10710 to finish (JT 96, CODE 3 @24872), erases the window, brings resource 128 back and shows the statistics (JT 87). |

### CODE 4 helpers

Level shapes, the object chains and the Labyrinth’s helpers.

| Where | JT | Name | What it does |
|---|---|---|---|
| CODE 4 @1510 | 153 | `release_level_shapes` | Marks every .256 cache slot the current level uses (textures, monsters, readied weapon) as releasable (JT 181) before a level change. |
| CODE 4 @1526 | 154 | `load_level_shapes` | After a level load: sets the level clut (@6294 → JT 188), marks the level’s shapes and slot 0 needed (JT 180), then JT 184 loads/frees. |
| CODE 4 @1740 |  | `cell_is_void` | Labyrinth wall-pass callback: true if the cell’s sector type nibble is 0 (void). |
| CODE 4 @3088 | 156 | `rebuild_object_chains` | Sets all 1024 sector object-chain heads to $FFFF, then puts every live object (+$E != $FFFE), 0 to 499, at the head of its cell's chain, so each chain runs from the highest index down. Called only by the level load (CODE 2 @8636). |
| CODE 4 @3204 | 157 | `object_insert` | Inserts an object (point, descriptor, flags) into the lowest free slot (link $FFFE, scanned from 0) at the head of its cell's chain and returns the index; +$C is not written. With all 500 in use it writes nothing and returns −1. |
| CODE 4 @3328 | 158 | `object_free` | Unlinks object i from its cell's chain (the rest keep their order) and writes $FFFE to its link. |
| CODE 4 @3430 | 159 | `object_move` | Moves object i to a point: in the same cell only X and Y change; otherwise it is unlinked and put at the head of the new cell's chain. |
| CODE 4 @3590 | 160 | `world_to_cell` | Converts a world point (two longs, X and Y) to its cell: each is shifted `>> 10` (`asr.l`) and stored as a word in the caller's buffer, which it returns. The one point-to-cell conversion: pathing, objects, the automap, pickup, dropping and creatures all call it. |
| CODE 4 @4956 |  | `labyrinth_set_cell` | Labyrinth set-cell callback: type nibble 0 (void) if the flag is true, else 1 (floor); keeps the high nibble; object chain = $FFFF. |
| CODE 4 @5026 |  | `labyrinth_wall_word` | Wall-word callback: (tag & 7) << 13 \| $100 (selector 2 = .256 194) \| (random & 1), so tile 0 or 1. |
| CODE 4 @5092 |  | `place_object_in_cell` | Inserts an object (shape word, flags 7) in a cell: at the centre if the flag is set, else at random 256…767 in x and y; returns index. |
| CODE 4 @5266 |  | `labyrinth_make_exit` | Labyrinth exit k: sector type nibble 3, `type_addl` k, an exit object at the cell's centre (@5092 with centre 1, flags 7): `$CF80`, or `$CF81` when the caller's flag is 0 (exit 1 only); if `level_change_list[k]` leads to the level the player came from, that cell is the arrival. |
| CODE 4 @5738 |  | `labyrinth_set_edge` | Labyrinth wall pass 2 (from @1798): sets one edge word to `$2000 \| collection << 7 \| v`, v from the class table (A5 -$1A7E entries: class, then N, S, E, W) and the collection from a fresh tag-1 word of the wall callback (@5026, called with 1; its frame is dropped). v = 2 on an edge holding 3 or 4, or v = 3 on 2 or 4, becomes 4. Run on the cell's north and west words and the east and south neighbours' west and north words. |
| CODE 4 @5904 |  | `merge_short_wall_word` | Writes a wall word retagged to a new tag into a slot; tags 2+3 or any 4 (short both) write the given ’both’ word; old tag 1 always retagged. |
| CODE 4 @6094 |  | `for_each_level_shape` | Calls a callback on each .256 word the level needs: texture\_list (8), monster types’ shapes (JT 240), the readied weapon’s hands (JT 255). |
| CODE 4 @6294 |  | `level_clut_index` | Level (player +$54) → clut offset for the planted fade colours: L0-5 0, L6 1, L7-9 2, L10-12 4, L13 3, L14-15 5, L16-23 1, L24 6. |
| CODE 4 @6542 | 171 | `sector_at_cell` | Returns the address of a cell's 16-byte sector record: level record (A5 -$1A82) + $1C2 (`sector_list`) + (y × 32 + x) × 16, for a cell point (x, y words). No bounds check. |
| CODE 4 @6590 | 172 | `set_point` | Writes (x, y) into a cell point and returns its address. |
| CODE 4 @6614 | 173 | `step_relative` | Moves a cell point (x, y words) in place and returns its address: `fwd` cells along direction d, `side` cells to its right. d 0 W: (x − fwd, y − side); 1 S: (x − side, y + fwd); 2 E: (x + fwd, y + side); 3 N: (x + side, y − fwd). d is a signed byte; outside 0–3 the point is unchanged. Used by the Labyrinth carver (CODE 4 @6864, @7470, @7618) and JT 252's four-neighbour visit (CODE 7 @14180). Checked by `check_claims.py labyrinth`. |
| CODE 4 @6706 |  | `set_area` | Writes four words (x0, y0, x1, y1) into an area rect and returns its address. |
| CODE 4 @6820 | 174 | `same_cell` | Returns 1 if two cell points (x, y words) are equal, else 0. |
| CODE 4 @7204 |  | `classify_void_pattern` | Labyrinth pass 2: 8-neighbour void mask (inverted if the cell is void) → first of 11 (mask, value) pairs at A5 -$1832; +12 if void. |
| CODE 4 @7854 |  | `labyrinth_fill` | Sets every cell of the parameter block’s area to void through its set-cell callback (+$14) with flag 1. |
| CODE 4 @7930 |  | `labyrinth_push` | Pushes a direction byte on the carve stack (A5 -$181A, depth -$1816); no overflow check. |
| CODE 4 @7956 |  | `labyrinth_pop` | Pops a direction from the carve stack; -1 when empty. |
| CODE 4 @7990 |  | `labyrinth_rng` | Carver LFSR at A5 -$181C: shift right, XOR $B400 if bit 0 was set; returns state & $7FFF. |

### CODE 5 helpers

The shape cache, the palette build, the wall drawer’s inner steps and the Shapes file.

| Where | JT | Name | What it does |
|---|---|---|---|
| CODE 5 @794 | 180 | `mark_shape_needed` | Cache slot word & $FFF gets flags \|= 1 (keep/load) and variation (word >> 12) & $F at +6. |
| CODE 5 @850 | 181 | `mark_shape_releasable` | Cache slot word & $FFF gets flags \|= 2, so JT 184 frees it unless JT 180 also marks it. |
| CODE 5 @878 | 182 | `load_collection` | Loads .256 collection n outside the per-level cache: the loader (@4892) fills cache slot n (A5 -$17B6) and its flag words are cleared, so JT 184 leaves it alone. Its colours are remapped (@3670) to the true palette (A5 -$17AE) with entries 106–120 from the first 15 of `clut` 128. Flag 1 (dialog art 60–63) lets a colour map to entry 0 (white); flag 0 (the readied weapon's overlay, CODE 7 @17270) moves it to 1, keeping 0 see-through. JT 183 releases it. |
| CODE 5 @1096 | 183 | `release_collection` | Releases a collection loaded with JT 182: `_DisposeHandle` on cache slot n's handle (A5 -$17B6) and clears the slot's handle. |
| CODE 5 @1306 | 185 | `shape_frame_size` | Size of a shape frame from a descriptor: collection `(d >> 7) & 63`, +64 unless the tag `d >> 13` is 6 (CODE 5 @1352), frame `d & 127`; the frame record’s `+8` and `+$A` words, each scaled by its factor (`× f >> 10`), go to the two outputs. Used by the swarm spans (JT 24) and the weapon overlay (@17892). |
| CODE 5 @2730 | 188 | `set_level_clut` | Stores the clut offset at A5 -$17A6; the palette build loads clut 129 + n for the 15 fade colours planted at 106. |
| CODE 5 @2744 | 189 | `lock_shape` | Moves shape-cache slot n’s .256 handle (A5 -$17B6, 8-byte slots) high and locks it before its pixels are blitted. |
| CODE 5 @2780 | 190 | `unlock_shape` | Unlocks shape-cache slot n’s .256 handle (A5 -$17B6); the pair of JT 189. |
| CODE 5 @2812 | 191 | `shape_pixel_base` | Pointer to a cached .256’s s3 pixel data, \*handle + header v3 (+$A). |
| CODE 5 @2848 |  | `close_shapes_file` | Exit handler: CloseResFile on the Shapes file (refnum A5 -$17A2), registered with atexit once the file opens (CODE 5 @310). |
| CODE 5 @2862 |  | `rgb_breaks_run` | Run test: true if the candidate RGB exceeds the previous one on any channel (unsigned), ending a darkening run. |
| CODE 5 @2916 |  | `find_rgb_index` | Index of the first 6-byte RGB record equal to the given RGB; no match falls off returning count-1 (loop residue). |
| CODE 5 @3470 |  | `build_true_ctab` | Fills the true palette CTab (A5 -$17AE) from n collected 6-byte RGBs: ctSeed = GetCTSeed(), ctFlags 0, ctSize n-1, entry i = (value i, RGB i). |
| CODE 5 @3586 |  | `remap_all_cached_shapes` | Remaps every loaded .256 cache slot’s colours into the collected RGB table (@3670) using the slot’s variation and flag 0. |
| CODE 5 @4332 |  | `fill_shade_bank` | 16x256 bank. For each palette run (start, N) and j = 0..N−1, band b < 15 of entry start + j = origin + W − 1 − p + p × b / 15, p = (N − 1 − j)(W − 1) / (N − 1), truncated; p falls from W − 1 to 0, so bands move toward origin + W − 1, the window’s dark end. Band 15 = $0F. Entries d6 and up are not written. |
| CODE 5 @4544 |  | `fill_window_remap` | 256-byte remap: run position j → origin + (W-1)\*j/(N-1); one-colour runs and the run starting at 106 → origin+W-1. |
| CODE 5 @4986 |  | `get_fade_clut` | Returns the `clut` that supplies palette entries 106–120: `clut` 129 + A5 -$17A6 (the level's fade entry, JT 188) while the game palette is on (A5 -$17A4 set), else `clut` 128. Used by the palette build (JT 187) and the colour collection (@2986). |
| CODE 5 @7806 |  | `edge_step_init` | Edge DDA setup: x0, y0, x\_end, y0 as 16.16 and slope ((y0-y1)<<16)/(x0-x1); slope 0 when x0 == x1. |
| CODE 5 @7906 |  | `edge_step` | Advances the edge DDA one column: y16 += slope, y = (y16 + $8000) >> 16, x++. |
| CODE 5 @7946 |  | `fill_rows_from_table` | Row filler for the floor and ceiling (from @7536). Takes a block {dest, source, row skip, width in longs, rows}; for each row it reads the next long of the source (the scanline table at A5 -$17FA) and stores it across the row, then adds the skip to reach the next row. |
| CODE 5 @8128 |  | `wall_column_pixels` | One wall column: texel col[v>>16], v += dv; per pixel an LFSR ($B400) below the fraction picks the next band row, else this band. |
| CODE 5 @9250 | 192 | `alloc_span_buffers` | Allocates the span pool (6000 bytes = 100 spans of 60) at A5 -$175A and its 100-pointer sort array (400 bytes) at -$175E. Nothing checks the 100-span limit, and level 6 reaches 105 with the goggles on, 108 with creatures moving (see **Frame pipeline**). |
| CODE 5 @9282 | 193 | `view_setup` | View setup, run by JT 138 (CODE 3 @16944) once the view is sized. From the view record's width (+8), height (+$A), eye heights (+$C, +$10) and shade divisor (+$14) it computes with SANE: `+$1A` = 5W/8, `+$1C` = 5H/6, `+$1E` the half field of view in 512ths (55), `+$20` / `+$22` the centre, `+$24` / `+$28` = `+$1C` × each eye height, `+$2C` the view triangle's reach, `+$30` the side-plane slope and `+$34` = `+$14` × 1024. See **View record fields**. |
| CODE 5 @11834 | 198 | `aim_target` | Target query for the hitscan (CODE 7 @2002). Scans the sorted spans (A5 -$175E, count -$1756) for the nearest one deeper than *depth whose emitted ends `+0` / `+2` (not the trimmed `+4` / `+6`) put the centre column c = `view+$20` strictly between them, or, with n ≠ 0, put an end strictly within W/n of c (c − W/n < end < c + W/n, W/n = `view+$8` / n truncated); signed word compares (CODE 5 @11926–@11954). With n = 0 a nearer wall span blocks (result −1); with n ≠ 0 walls are ignored. A target is a type-2 span with `+2` below 4 whose object (`+6`) is −1 or has flags bit $4000. Returns the object and stores its depth in *depth, so repeated calls walk targets near to far. |
| CODE 5 @16912 |  | `draw_secret_exit` | Draws a change-level cell (nibble 3) for the dispatch @17190, from its `level_change_list[type_addl]` entry. Only the secret exits show: type 2 adds a full-height face running north–south through the cell centre (x + $200, y + $40 to y + $3C0), type 3 the same face running east–west; types 0, 1 and 4 draw nothing. The span (@14006) is type 2 with `+2` = 4, descriptor 0 and no object, so JT 197 draws it as a tint through -$17CA (the wall drawer @5708 with its last flag; no texels are read) and JT 198 never aims at it. |

### CODE 6 helpers

Inventory-tree walkers and item messages.

| Where | JT | Name | What it does |
|---|---|---|---|
| CODE 6 @388 | 210 | `item_class` | Returns an item record's class: catalog w1 (`+2` of the 16-byte entry at A5 -$14D6 for the record's id). Use (JT 214) switches on it. |
| CODE 6 @4536 | 220 | `row_visible_span` | Number of visible inventory rows row n covers: 1 plus its visible descendants if an open container; 0 if the row is empty. |
| CODE 6 @4728 | 222 | `record_at_row` | Inventory record index on visible row n (walk descends only into open containers); -1 past the end. |
| CODE 6 @5366 | 228 | `compact_inventory` | Inventory compaction after a game is read (CODE 2 @9788): marks 256 scratch records free ($FFFF in word 0 only; the other three words are whatever was on the stack, and a later save writes them out), walks the tree from player `+$33A` with the copy callback (CODE 6 @5728), so every reachable record keeps its index, and copies the 2,048 bytes back over player `+$33C` (JT 335). Records not in the tree become free. Then, if the Cedar Box (id 8, found with JT 224) is empty and player `+$146` is not 0, it arms the clone timer: `+$144` = 3600. |
| CODE 6 @5508 |  | `subtree_size` | Returns the number of records in the tree rooted at record i: 1, plus every descendant if it is a container (JT 207), open or closed (walker @5590 with the counting callback @5824). Taking (JT 216) and dropping (JT 215) compare it with the free slots (@7024). |
| CODE 6 @5728 |  | `copy_record_cb` | Walker callback: copies the visited 8-byte record to the same index of the scratch array in ctx. |
| CODE 6 @5824 |  | `count_record_cb` | Walker callback: adds 1 to the counter in ctx for every record visited (never stops descent). |
| CODE 6 @6486 |  | `post_toggle_message` | Posts the item's bare name (JT 209 with 0) plus STR# 2015[k] after a toggle, k from the class and the new state bit 0 (set, then clear): classes 3–4 [0] “ ready.” or [1] “ put away.”; class 6 [2] “ turned on.” or [3] “ turned off.”; classes 7–9 [4] “ worn.” or [5] “ removed.”. |
| CODE 6 @6686 |  | `find_parent_rec` | Recursive search of a sibling chain for a record, descending containers; on the way out sets \*parent to the innermost enclosing record. |
| CODE 6 @6806 |  | `pick_magazine_cb` | Pick\_magazine walker callback: stops at the first record the weapon accepts (item\_accepts) with nonzero word 2 (rounds); stores index. |
| CODE 6 @6962 |  | `row_of_record_cb` | Walker callback for JT 221: skips the children of anything that is not an open container (JT 208), stops at the wanted record, and otherwise counts the record. |
| CODE 6 @7024 |  | `count_free_records` | Counts the free records (word 0 = $FFFF) among the first n 8-byte records of an array: the 256 inventory slots at player `+$33C` when taking (JT 216), the 40 t2 slots at world block `+$25C` when dropping (JT 215). |
| CODE 6 @7066 |  | `find_drop_spot` | Finds where a dropped item lands (JT 215). Returns 0 at once if the point's cell is a change-level cell (nibble 3). Otherwise up to 16 tries: the first at the point itself, each later one 170 from it at angle `JT 150 & $1FF` (JT 145). A try must stay in the same cell (JT 160, JT 174) and be at least 85 from every t1 object (JT 151 over the list at world block `+$1E4`, count `+$1E2`). On success it writes the spot back and returns 1. |
| CODE 6 @8580 |  | `raise_max_hp_from_points` | Raises max HP (player +$62) to 60 + 20 x floor(points / 4) when that is higher; never lowers it. |
| CODE 6 @8632 | 236 | `heal_player` | Heals the player by n: HP `+$60` += n, capped at max HP `+$62`, then redraws the Health bar (JT 107(0)). Used by the Clear Blue Potion (JT 214) and the timed-effects pulse (CODE 7 @12696). |
| CODE 6 @8682 | 237 | `apply_damage` | Damages the player (class, amount, sound, cause). Nothing if HP `+$60` is 0; amount 0 counts as 1. With the Pale Violet shield (`+$140` ≠ 0) any class but −1 costs `+$140` −= amount × 60 instead (sound becomes 10610; flash type 4, amount 2, but class 1 still shakes). Otherwise cause `+$64`, class 4 poisons (`+$13E` = 300), HP −= amount (floored at 0), `+$BA` += amount, Health bar redrawn (JT 107). Then the sound on channel 0 (JT 95) and the flash (JT 203; for class −1 only when the hit kills). See **Who flashes what**. |
| CODE 6 @8984 | 238 | `update_sound_pitch` | Sets the sound pitch mode (JT 93) from the Red Cloak (player `+$134`) and the Bubbling Red Potion (`+$13A`): 0 with the potion only, 2 with the cloak only, 1 with both or neither. Called from the world tick (JT 248). |

### CODE 7 helpers

The active-creature list, projectiles, crystals and proficiency slots.

| Where | JT | Name | What it does |
|---|---|---|---|
| CODE 7 @28 | 241 | `place_creature` | Puts a creature of type t at point p: with fewer than 60 in t0 (world +0) it inserts an object (JT 157) with descriptor $C000 \| (catalog +$04 & 63) << 7 \| (catalog +$22 & 127) and flags catalog +$02 \| $C000, then appends the t0 record (type, HP = catalog +$06, 0, object index). Returns 1, or 0 when t0 is full or the object table refuses. Used by the arena waves (CODE 4 @4428), the Labyrinth (CODE 4 @5402) and respawn (CODE 7 @14300). |
| CODE 7 @286 |  | `deactivate_creature_of` | Finds the active-list slot (player +$218) holding a t0 creature index and deactivates it; no not-found guard. |
| CODE 7 @1866 | 243 | `deactivate_all_creatures` | Level exit: deactivates every active creature (last first), then removes every creature projectile. |
| CODE 7 @3768 |  | `sentinel_bump` | If an active Sentinel (type 11) is on the given cell, hits it with class $40 and 0 damage (shield panel) and returns true. |
| CODE 7 @4654 |  | `deliver_creature_attack` | Lands a creature's attack: plays catalog +$42 at the creature (JT 162). Melee (+$38 ≠ 0) hurts the player at once: JT 237 with class +$34, damage +$3C + random % +$3E, no sound, cause = creature type. Otherwise it shoots (@8964): one projectile from the side offset +$54 (@8868), or for type 8 two, 128 units either side, flying parallel. creature\_tick calls it on the attack animation’s last frame; creature\_attack calls it at once when +$39 is set or that animation has one frame (+$4A = 1). |
| CODE 7 @4878 |  | `projectile_hit_test` | Swept hit test for a creature missile moving from point a to b: tests each active creature but the shooter’s slot and the dead (state 4) against a box of half-extent 113 round its object, then the player (+$56) with 256, by clipping the move’s 0–1 parameter on each axis. A creature counts only if its catalog +$10 shares a bit with the mask (the shooter’s +$52: 2, or 1 for the Skitters) and, for classes $40 and $80, its +$00 is 0. Stores the slot hit (−1 = player) and returns 1, else 0. |
| CODE 7 @5722 |  | `remove_creature_projectile` | Frees a creature projectile’s object (JT 158) and closes its gap in the list at player +$2DA (count +$2D8). |
| CODE 7 @5860 |  | `creature_catalog_entry` | Returns a pointer to the creature catalog record for a type: A5 -$104A + type x $5C. |
| CODE 7 @5886 |  | `creature_activate` | Activates t0 creature k: with 12 active it first asks @8724 to evict the farthest one and gives up if that refuses. Appends a runtime record at player +$218 (count +$216): +0 = k, +$2 = $80 (state 0, path-dirty), +$3 = $FF, +$4 = random % catalog +$2A, +$6 = random % +$2C, +$8 = +$36/2 + random % (+$36/2); then clears bit 15 of the object’s flags (+$A). Called by @190, @3578, @11344 and respawn (@14300). |
| CODE 7 @6328 |  | `step_creature_anim` | Steps one creature animation: adds dt to the runtime timer +$6; at the triple’s period (+4) it advances frame +$4 and zeroes the timer. Sets *last when an advance lands on the last frame (count − 1) and *done when it passes the end, which holds the last frame. Returns the sprite index, triple base + frame. creature\_tick uses it for the attack (catalog +$48; the attack lands on *last, @4654) and death (+$2E) animations. |
| CODE 7 @8178 |  | `active_slot_for_object` | Maps a world object index to the active slot of the t0 creature using it; -1 if none or not active. |
| CODE 7 @8724 |  | `evict_farthest_creature` | With 12 active: deactivates the active creature farthest from the player if farther than the new position; true if one went. |
| CODE 7 @8868 |  | `attack_origin` | Copies the 8-byte point b to a, then moves a by d units at a right angle (+128 of 512) to the bearing from b to the player (JT 148, JT 144, JT 145). This is where a creature’s attack leaves from: d is catalog +$54 (Ghoul −256, Zombie 146, Ooze and type 13 −204, others 0), or ±128 for type 8’s two shots. creature\_attack tests its line of fire from this point (@4878). |
| CODE 7 @9176 |  | `renumber_projectile_owners` | After active slot k is removed: projectile owners above k shift down one; projectiles of k get owner 12 (none). |
| CODE 7 @9982 |  | `apply_player_step` | The player’s move each tick (from JT 248): saves the old position, copies the view heading (JT 5) to player +$5E and the VBL’s position (JT 4) to +$56, constrains the step (@11914), hands the result back to the VBL (JT 6), and calls enter\_cell (JT 250) when the cell changed (JT 160 on both points, compared by JT 174). |
| CODE 7 @11344 |  | `update_creatures_in_range` | On a player cell change (enter\_cell, JT 250): every t0 creature whose object is inactive (+$A bit 15) and within cell Manhattan distance 2 of the new cell is activated (@5886); every active one 8 or more cells away is deactivated (@286). Then every active creature is marked path-dirty (bit 7 of runtime +$2), so all re-path on the next tick. |
| CODE 7 @11914 |  | `constrain_player_step` | Constrains the player’s step from old to new: blocked cells first (@11560). Then the void keep-out in the new cell: within 409 ($199) of an edge whose neighbour is void (nibble 0), that coordinate is clamped to $199 or $266 (614); near a corner where neither face is void but the diagonal cell is, the point is moved onto the 45° line cutting 409 off that corner. Last, with A5 -$1BCA set, @3242 can put the old position back. Called by @9982. |
| CODE 7 @13632 |  | `auto_pickup` | Auto-pickup when the player enters a cell (JT 250): takes every t1 item on it whose object flags & 7 are non-zero (JT 216), with sound 10330, the rows inserted (JT 100) and ALRT 2008 the first time (player +$14C bit 0, JT 75). Then walks the cell’s object chain and posts one line per object: STR# 2005[12] “You see a dead %s.” for a body (@3358), or STR# 2002[i] for a sprite in the 18 × 10-byte table at A5 -$9A0 (selector, first s1 index, count; the last two words are 0 and never read). |
| CODE 7 @15940 | 255 | `ready_weapon_hands` | The readied weapon’s hands shape selector (weapon table w2; .256 128 + w2) for the shape loader. |
| CODE 7 @16002 |  | `discharge_crystal` | Fires the readied crystal (player +$192) when the latch (JT 10) is set and it is full (+$194 = its word 2). Each discharge adds the crystal record’s +$C (A5 -$870) to word 2; past +$A + +$E × +$C it shatters instead (10310, STR# 2005[10]) and leaves the inventory; never when +$C is 0, so the Yellow never shatters (CODE 7 @16100–@16132). The Yellow Crystal (64) talks to the dead (JT 234); the rest run @19054 and the hitscan (@2002, class +2, mode +4). Charge goes to 0. If no creature took the hit (the hitscan, or JT 234 for the Yellow, returned false), it plays 10312 and posts STR# 2005[11] “The crystal discharged, but nothing happened!”. The Violet (68) and Green (69) never do. An immune creature still takes a crystal hit, for 0. |
| CODE 7 @17102 | 256 | `weapon_overlay_frame` | Shape descriptor for the weapon overlay: the readied weapon’s record (@18620), frame by state +$19C: idle w10, firing w12 + column +$19E, reloading w11; LEFT (+$51) adds 1 to idle and reload and w13 to firing (the mirrored tiles). Returns $C000 \| (w2 & 63) << 7 \| frame. Called by draw\_weapon\_overlay (CODE 5 @17892). |
| CODE 7 @17466 |  | `crystal_damage_roll` | Damage for the readied crystal: crystal table +6 + random % +8, the record found by id in 6 x 16 bytes at A5 -$870. |
| CODE 7 @17820 | 258 | `crystal_full_charge` | Crystal table +$A, stored by create\_world\_item as a new crystal’s word 2 (charge threshold). |
| CODE 7 @17868 | 259 | `weapon_hotkey` | Weapon hotkeys, from the typed-key handler (CODE 3 @14266): finds the weapon record (A5 -$810) whose w3 is the character typed; unless the readied record’s id (word 0 of record +$198) is that weapon’s id (CODE 7 @17926), finds its item id among the inventory’s top-level records (JT 224 with 1, no descent) and uses it (JT 221, JT 214), redrawing its row (JT 104) when Use returns −19. Only the first match counts. |
| CODE 7 @18376 |  | `shot_class` | Event class of the readied weapon’s shots, for the hitscan: $80 for the AK-47 (49) loaded with a SABOT magazine (55) and for the M-79 (50) with a 40mm HE (58) or Projectile (60) cartridge; $40 for everything else, the Fragmentation cartridge (59) included. The magazine is the weapon’s child (word 2). |
| CODE 7 @18510 |  | `shot_mode` | Hitscan mode for the readied weapon (the switch in @2002; see **Hitscan modes**). 0 if the weapon’s word 2 is $FFFF. Otherwise 4 for the Survival Knife (45), 2 for the M-79 (50) whose child is a Fragmentation cartridge (59), and 0 for everything else. The starting knife’s word 2 is 0 (`dpin` 128), so it gets 4. |
| CODE 7 @18992 |  | `weapon_proficiency_slot` | Proficiency slot (weapon table w1, STR# 2006 index) for a weapon id; ids not in the table fall off returning 4 (the M-16 slot). |

### CODE 8 helpers

Toolbox wrappers: the error alerts (JT 265), the standard dialog filter (JT 286), dialog placement, picture scaling, the preferences file and the menu bar.

| Where | JT | Name | What it does |
|---|---|---|---|
| CODE 8 @4 | 261 | `load_tinge_colours` | Refreshes the interface colour ramp at A5 -$6F8: System 7 ’wctb’ 0 tinge dark/light (entries 12/11) to +0/+$12, two thirds-blends at +6/+$C, HiliteRGB to +$18. |
| CODE 8 @284 | 262 | `delay_7_ticks` | Busy-waits 7 ticks (about 0.12 s) on TickCount; the pause used when a key flashes a dialog button. |
| CODE 8 @316 | 263 | `window_global_rect` | Stores the window’s portRect converted to global (screen) coordinates via LocalToGlobal of local (0,0). |
| CODE 8 @408 | 264 | `set_menu_item` | Enables or disables the menu item, and unless check is -1 sets its checkmark to that flag. |
| CODE 8 @478 | 265 | `error_alert` | ParamText ^0 = STR# id[index], ^1 = code; mode 0 shows ALRT 128 (Quit) then exit(-1), mode 1 ALRT 129 (OK). |
| CODE 8 @656 | 266 | `is_app_window` | True if the window is non-null and its windowKind (+$6C) >= 0, i.e. not a desk-accessory window. |
| CODE 8 @698 | 267 | `front_window_refcon` | Returns the front window’s refCon (game windows use $80-$83), or -1 when no window is open. |
| CODE 8 @734 |  | `set_rgb` | Fills a 3-word RGBColor from the low words of args 2-4 (red, green, blue) and returns the pointer. |
| CODE 8 @764 | 268 | `drag_past_slop` | While the button stays down, returns 1 once the mouse leaves a +/-slop box around point; 0 if released first. Inventory drags start after 4 pixels. |
| CODE 8 @854 | 269 | `new_ptr` | NewPtr wrapper; returns the block or NULL. The block is not cleared. |
| CODE 8 @870 | 270 | `dispose_ptr` | DisposePtr wrapper. |
| CODE 8 @884 | 271 | `get_indexed_pstring` | Copies string index (0-based) of STR# id into dst as a Pascal string and returns dst: GetResource, HLock, skips index strings, copy\_pstring (@1018), HUnlock. A missing resource is not checked. JT 272 (@970) is the same followed by JT 70, giving a C string; the Player window headings (STR# 2013) use this one. |
| CODE 8 @1018 |  | `copy_pstring` | Copies a Pascal string (length byte plus text) from src to dst with BlockMove and returns dst. |
| CODE 8 @1062 | 273 | `set_zoom_std_state` | Sets the zoom box’s standard state to the given size at the userState rect's top-left, kept on the screen that rect overlaps most (@2890; else the main one): its gdRect inset by 3, top lowered by the title bar height − 1 and, on the main screen, MBarHeight. Too tall (wide) takes that rect's top and bottom (left and right); otherwise it moves up (left) to end inside, then down (right) to start inside. |
| CODE 8 @1462 | 274 | `fit_rect_centred` | (bounds, src, &out): the largest rect with src’s aspect that fits bounds, up as well as down, centred in bounds. It compares the width and height ratios in 16.16 fixed point (JT 29, JT 30); the limiting side takes bounds’ size and the other is scaled to match. Used by draw\_dialog\_picture (CODE 2 @14010) for the item pictures in Examine, Search and Speak. |
| CODE 8 @1766 | 275 | `position_rect` | (bounds, rect, out, mode): mode 0 moves rect to left = bounds.left + (bounds width − rect width) / 2, top = bounds.top + (bounds height − rect height) / 2; mode 1 the same left, top = bounds.top + (bounds height − rect height) / 3 (alert position); other modes copy it. Signed divides, truncated toward zero. |
| CODE 8 @2066 | 276 | `psprintf` | Sprintf into a Pascal string: vsprintf to dst+1, length byte = strlen; returns vsprintf’s count. |
| CODE 8 @2128 | 277 | `flush_file_and_volume` | PBFlushFile on the open file, then PBFlushVol on the default volume (vRefNum 0); returns the OSErr. Run after each saved-game write. |
| CODE 8 @2192 | 278 | `deref_handle` | Returns \*h, the handle’s master pointer. |
| CODE 8 @2294 | 280 | `write_preferences` | Opens the prefs file (spec at \*A5 -$54C) read/write, writes GetPtrSize(prefs) bytes, closes; returns OSErr. |
| CODE 8 @2392 | 281 | `load_preferences` | Reads the 82-byte ’Pathways Preferences’ file (Preferences folder, type ’pref’, creator ’påth’) into A5 -$1BC6; missing, wrong size or first word not $FFFE writes defaults. |
| CODE 8 @2782 | 282 | `hide_menu_bar` | If it is the main screen, saves and zeroes MBarHeight and swaps GrayRgn for the whole screen so a window can cover the menu bar (flag A5 -$542). |
| CODE 8 @2852 | 283 | `restore_menu_bar` | Undoes JT 282 when flag A5 -$542 is set: restores MBarHeight and GrayRgn, disposes the temporary region and redraws the menu bar. |
| CODE 8 @2890 |  | `best_device_for_rect` | Returns the active screen GDevice whose rectangle overlaps the given rect by the largest area, or NULL if none overlaps. |
| CODE 8 @3028 | 284 | `set_dialog_draw_proc` | Stores a draw callback in A5 -$53E; dialog filter @3056 calls it on update via CODE 8 @4832 (clip = portRect + 4). |
| CODE 8 @3042 | 285 | `set_dialog_ibeam` | Sets flag A5 -$540; when set, dialog filter @3056 shows the I-beam over the edit-text item (CODE 8 @5286). |
| CODE 8 @3056 | 286 | `standard_dialog_filter` | The standard ModalDialog filter (Pascal: dialog, event, itemHit). Keys: Command-period presses item 2 (item 1 if item 2 is not an enabled button), Return or Enter item 1 (item 2 if item 1 is not), Shift-Tab steps back through edit fields (@5178), and a letter presses the button it starts (@4936) unless Option or Control is down, or a text field is present without Command. Updates draw the default-button ring, the draw proc (@4832) and group frames (@4548); other windows go to JT 119 and JT 122. |
| CODE 8 @3642 |  | `flash_dialog_button` | (dialog, item): if the item is an enabled, active push button, highlights it, waits 7 ticks and returns 1 (leaving it highlighted); otherwise returns 0. |
| CODE 8 @3716 | 287 | `set_radio_group` | Sets control value 1 on the selected item and 0 on every other item from first to last. |
| CODE 8 @3804 | 288 | `set_dialog_control` | HiliteControl(hilite) unless -1, then SetControlValue(value) unless -1; used to enable or dim OK and set checkboxes. |
| CODE 8 @3892 | 289 | `positioned_alert` | Alert(id, filter) with System 6 placement: if ALRT id is the 14-byte System 7 form, its position word (+$C) goes to auto\_position\_rect (@4270) first. Returns the item hit. JT 90 and JT 91 (CODE 2 @12260, @12386) call \_Alert themselves and skip it, as do the error alerts of JT 265. |
| CODE 8 @3972 | 290 | `positioned_get_new_dialog` | GetNewDialog(id, storage, behind) with System 6 placement: if DLOG id is the 24-byte System 7 form, its position word (+$16) goes to auto\_position\_rect (@4270) first. Every game dialog but Saved Games (JT 139, \_NewCDialog) is opened through it. |
| CODE 8 @4056 |  | `is_command_period` | Dialog-filter test: true for a keyDown/autoKey that is Command-period, read through the current keyboard’s KCHR; without Command it always returns false, so Escape never cancels. |
| CODE 8 @4270 |  | `auto_position_rect` | (rect, spec): only before System 7 (SysEnvirons version < $0700) and with spec's low byte $0A. Bounds: the main screen less the menu bar; spec $4000 (parent window's screen) uses the gdRect of the screen the front window overlaps most when that is not the main one; $8000 (parent window) the front window's global rect. Then $2800 centres (JT 275 mode 0) and $3000 takes the alert position (mode 1). The game's resources use $300A, $680A and $700A. |
| CODE 8 @4548 |  | `draw_dialog_group_frames` | On dialog updates, frames each user item whose following static-text label straddles its top edge, leaving a gap for the label: grey $5555 (A5 -$6F8 +$24) in colour, gray pattern otherwise; lines include the box's bottom and right edges; Preferences, Save, Saved Games and statistics. |
| CODE 8 @4832 |  | `call_dialog_draw_proc` | The standard filter’s update step for the draw callback at A5 -$53E (set by JT 284): sets the dialog’s visRgn and clipRgn to one region, the portRect grown by 4 pixels on each side, calls proc(dialog, &rect) with that rect, then restores both regions and disposes the new one. |
| CODE 8 @4936 |  | `press_button_by_initial` | (dialog, char): finds the first enabled, active button whose title starts with that letter (any case), highlights it for 7 ticks and returns its item number; -1 if none. |
| CODE 8 @5104 |  | `dialog_has_edit_text` | Returns true if any item in the dialog is an enabled edit-text field (item type $10). |
| CODE 8 @5178 |  | `select_previous_edit_text` | Shift-Tab in dialogs: steps back from the current field (editField + 1), wrapping from item 1 to the last item, to the first item whose type is exactly 16 (an enabled edit-text field; $90 is skipped) and selects all its text (\_SelIText 0 to $7FFF); back at the current field it changes nothing. The filter returns that item. The only disabled field, DITL 2018 item 16, is in Saved Games, whose Tab keys CODE 3 @23740 takes first. |
| CODE 8 @5286 |  | `update_dialog_ibeam` | If the dialog has an edit-text field (@5104), sets the cursor from the mouse: the I-beam (GetCursor 1) inside the current edit field’s rect (editField +$A4, plus 1), the arrow (InitCursor) anywhere else. The standard filter calls it on every event while A5 -$540 is set (JT 285). |

### CODE 9 helpers

The game’s own offscreen-drawing layer. Each routine stands in for a GWorld call (NewGWorld, LockPixels, GetGWorldPixMap, SetGWorld, UpdateGWorld and others) and works one of three ways, chosen by A5 `-$54E` (JT 291): by hand without 32-bit QuickDraw, the real calls on System 6, and the real calls with keepLocal on System 7.

| Where | JT | Name | What it does |
|---|---|---|---|
| CODE 9 @4 | 291 | `detect_offscreen_mode` | Chooses the offscreen method in A5 -$54E: 1 = no 32-bit QuickDraw (hand-built port), 2 = 32-bit QuickDraw under System 6, 3 = System 7. |
| CODE 9 @106 | 292 | `new_gworld_shim` | NewGWorld shim; modes 2/3 call NewGWorld (flags 0 / keepLocal), mode 1 hand-builds an 8-bit CGrafPort, GDevice and width x height pixel handle. |
| CODE 9 @624 | 293 | `lock_pixels_shim` | LockPixels shim; in mode 1 locks the pixel handle and stores its stripped address as baseAddr of both the GDevice’s and the port’s pixmap. Returns true. |
| CODE 9 @762 | 294 | `unlock_pixels_shim` | UnlockPixels shim; in mode 1 clears the lock flag, unlocks the pixel handle and zeroes the GDevice pixmap’s baseAddr. |
| CODE 9 @866 | 295 | `gworld_pixmap_shim` | GetGWorldPixMap shim: returns the port’s portPixMap (+2) in modes 1 and 2, GetGWorldPixMap in mode 3. |
| CODE 9 @922 | 296 | `pix_base_addr_shim` | GetPixBaseAddr shim: the 32-bit-clean address of the offscreen pixels the renderer writes into. |
| CODE 9 @1010 | 297 | `get_gworld_shim` | GetGWorld shim: mode 1 (A5 -$54E) returns the current port and GetGDevice; modes 2 and 3 call GetGWorld (\_QDExtensions selector $00080005). It only reads them. Callers: JT 135 (CODE 3 @15312) and new\_gworld\_shim (CODE 9 @106). |
| CODE 9 @1078 | 298 | `set_gworld_shim` | SetGWorld shim; mode 1 uses the port’s own GDevice only if tagged ’myGW’ at +$6C, a tag nothing writes, so it always sets gdh. |
| CODE 9 @1172 | 299 | `update_gworld_shim` | UpdateGWorld shim: mode 3 UpdateGWorld, mode 2 dispose and NewGWorld, mode 1 resizes the pixel buffer and refreshes the colour table. |

### CODE 10 helpers

Glue for Apple’s floating-point package (SANE): float to long and to short (after an inline truncate), and the decimal conversions that `scanf` and `printf` use.

| Where | JT | Name | What it does |
|---|---|---|---|
| CODE 10 @4 | 300 | `ext_to_long` | SANE FOX2Z to a 32-bit integer (opword $2810); callers truncate first with an inline FOTTI, so together they are C’s (long) cast. |
| CODE 10 @24 | 301 | `ext_to_short` | SANE FOX2Z to a 16-bit integer (opword $2010); after the caller’s inline FOTTI it is C’s (short) cast of a double. |
| CODE 10 @44 | 302 | `str2dec` | SANE str2dec(s, &index, &decimal, &valid) C glue: calls Pack7 CStr2Dec (selector 4) and stores the valid-prefix Boolean as a word. |
| CODE 10 @80 | 303 | `num2dec` | SANE num2dec(&decform, extended x, &decimal): FOB2D (opword $000B) converts an extended passed by value into a decimal record. |
| CODE 10 @100 | 304 | `dec_to_ext` | SANE glue: `_FP68K` opword 9 (FOD2B), a decimal record to an extended; returns the 80-bit result in d0, d1 and a0. Its only caller is CODE 15 @4 in the C runtime (number conversion). |

### CODE 12 helpers

The core of the C library’s Unix-style I/O, MPW-style: `open`, `close`, `read`, `write`, `ioctl`, error mapping, `signal` and `raise` (dead code here). Each routine’s name is compiled in after it. A device table at A5 `-$2DC` has three 24-byte entries, `'FSYS'`, `'CONS'` and `'SYST'`, each with faccess, close, read, write and ioctl handlers at `+4`…`+$14`. Ports are 20-byte records (`+0` open flags + 1, `+4` device, `+$C` count, `+$10` buffer); `errno` is A5 `-$2E0`. The only way in from the game is the arming dialog’s `sscanf` (JT 347): reading past the end of its string calls `_filbuf` (CODE 15 @2786) and `read` on descriptor 20, which builds the port table on first use by opening `dev:console` three times, then refuses descriptor 20. No data passes.

| Where | JT | Name | What it does |
|---|---|---|---|
| CODE 12 @4 |  | `open` | C open(path, oflag): claims the first free descriptor, sets its flags word to oflag+1, has \_faccess run F\_OPEN ($6400) and records the device entry; returns the descriptor or -1. |
| CODE 12 @116 | 306 | `close` | C close(fd), JT 306: runs the device’s close (+8) on the port, frees the slot even on failure; returns 0, or -1 with errno (22 if fd<0, 9 if unopened). |
| CODE 12 @230 | 307 | `read` | C read(fd, buf, n), JT 307: needs flags bit 0 (else errno 9), calls the device’s read (+$C) with n and buf in the port; returns bytes read or -1. |
| CODE 12 @382 | 308 | `write` | C write(fd, buf, n), JT 308: needs flags bit 1 (else errno 9), calls the device’s write (+$10) with n and buf in the port; returns bytes written or -1. |
| CODE 12 @534 | 309 | `ioctl` | C ioctl(fd, request, arg), JT 309: hands request to the device’s ioctl (+$14), giving 0/-1; FIODUPFD $6601 duplicates the port into the first free descriptor >= arg, returning it. |
| CODE 12 @802 | 310 | `get_io_port` | \_getIOPort(int \*fd), JT 310: returns \*fd’s 20-byte port in the A5 -$3E8 table (errno 9 closed, 22 out of range); negative \*fd = ~n allocates from slot n, growing it. |
| CODE 12 @1116 |  | `init_io_ptable` | Think C library \_initIOPtable: allocates the 400-byte (20 x 20) descriptor table at A5 -$3E8 and opens ’dev:console’ as descriptors 0-2; installs \_coreIOExit. |
| CODE 12 @1324 | 311 | `core_io_exit` | The exit procedure init\_io\_ptable installs (exit slot +4, run last by \_RTExit): close() on every table descriptor, then the empty \_coExit (JT 325) if A5 -$408 is non-zero. |
| CODE 12 @1400 |  | `map_os_err` | \_mapOSerr(err): switch turning a Mac OS error (low word) into an errno number, e.g. fnfErr→2, dupFNErr→17, paramErr→22, rfNumErr→9, dskFulErr→28, memFullErr→12; unlisted codes, noErr included, give 0. |
| CODE 12 @1706 |  | `uerror` | \_uerror(err, oserr): stores oserr’s low word at A5 -$2E2 and sets errno (A5 -$2E0) to \_mapOSerr(oserr) if oserr is non-zero, else to err; the I/O core’s common error exit. |
| CODE 12 @1760 |  | `grow_file_table` | Think C library \_\_growFileTable(ptr, size): realloc for the descriptor table: shrinks in place, or allocates a new block, copies the old one, frees it and zero-fills the rest. |
| CODE 12 @1894 | 312 | `lib_strncpy` | The library’s own strncpy(dst, src, n): copies at most n bytes, zero-pads after a short src, no terminator if src fills n; returns dst. |
| CODE 12 @1968 |  | `faccess` | \_faccess(&dev, name, cmd, arg): asks each device’s faccess (+4) in the FSYS/CONS/SYST table at A5 -$2DC, last first, until one returns >= 0; $40000000-flagged results set errno and give -1. |
| CODE 12 @2156 |  | `signal` | C signal(sig mask, func): fills slot (lowest bit) of the A5 -$264 handler table, 1 meaning default (JT 34); 3/5 hold/release through A5 -$224 masks; returns old handler or -1. |
| CODE 12 @2402 | 313 | `raise` | C raise(sig), JT 313: a held signal is marked pending; otherwise the slot is reset to default and handler(sig) called, returning 0; bad signal, held or null handler give -1. |

### CODE 13 helpers

The C library’s device drivers for that I/O: files (`_fs…`), the console (`_co…`, whose alerts say console I/O is not supported) and the `dev:` pseudo-devices (`_sy…`: `dev:null`, and `dev:stdin`, `dev:stdout`, `dev:stderr`, which duplicate descriptors 0–2). Private copies of `strcpy`, `strlen` and `memcpy` serve the console alerts.

| Where | JT | Name | What it does |
|---|---|---|---|
| CODE 13 @4 | 314 | `fs_faccess` | Think C library \_fsFAccess (JT 314), the file driver’s name check: a NULL or empty name gives $40000016 (EINVAL). Otherwise the name, copied and made a Pascal string, is opened with \_fsOpen (@210) for F\_OPEN ($6400), deleted with FSDelete (JT 51) for F\_DELETE ($6401), or renamed to arg with Rename (JT 52) for F\_RENAME ($6402), on the default volume; these return 0, or the OSErr with $40000000 set. Other commands: $40000016. |
| CODE 13 @210 |  | `fs_open` | Think C library \_fsOpen: file driver open: opens a file’s data or resource fork, creating it as ’TEXT’ (unless binary) for O\_CREAT, honouring O\_EXCL and O\_TRUNC. |
| CODE 13 @974 | 315 | `fs_close` | Think C library \_fsClose: drops the open count; at zero FSCloses the file, deletes it if temporary (flag $2000) and frees its info handle; returns 0, or 9 on error. |
| CODE 13 @1122 | 316 | `fs_read` | Think C library \_fsRead (JT 316): FSReads entry+$C bytes into the buffer at entry+$10, eofErr counting as success, and advances both; returns 0, or 5 with the OSErr at entry+2. |
| CODE 13 @1230 | 317 | `fs_write` | Think C library \_fsWrite (JT 317): with O\_APPEND (flag 8) seeks to EOF first (failure: 29), then FSWrites entry+$C bytes from entry+$10 and advances both; returns 0, or 5. |
| CODE 13 @1372 | 318 | `fs_ioctl` | Think C library \_fsIoctl (JT 318): FIOLSEEK ($6600) maps whence 0/1/2 to SetFPos from start/mark/EOF (a zero move from the mark only reads; failure 29, ESPIPE) and, unless from the start, returns the new position through arg with whence 0; FIODUPFD ($6601) raises the file’s open count; FIOREFNUM ($6605) gives the refNum; FIOSETEOF ($6606) calls SetEOF. Anything else returns 22 (EINVAL). OSErrs go to entry +2. |
| CODE 13 @1678 |  | `console_strcpy` | The console module’s private strcpy(dst, src): copies src including its NUL into dst and returns dst; used only by DoPrintAlert and DoReadAlert. |
| CODE 13 @1726 |  | `console_strlen` | The console module’s private strlen(s): returns, as a long, the number of bytes before the terminating NUL; used only by DoPrintAlert and DoReadAlert. |
| CODE 13 @1770 |  | `console_memcpy` | The console module’s private memcpy(dst, src, n): copies n bytes forward one at a time (nothing when n <= 0) and returns dst; used only by DoPrintAlert and DoReadAlert. |
| CODE 13 @1826 | 319 | `hilite_dialog_button` | Think C library HiliteDialogButton, a Pascal userItem proc: draws the default-button ring, a 3-pixel round rect (corner 16) 4 pixels outside the item’s rect. |
| CODE 13 @1926 |  | `do_print_alert` | Think C library DoPrintAlert: shows console output (up to 255 chars) in a modal 424x170 box headed ’Warning! Writing to the console in applications is NOT supported!’, with OK. |
| CODE 13 @2534 |  | `do_read_alert` | Think C library DoReadAlert: console input via a modal box (’Alert! Reading from the console in applications is NOT supported!...’) with an edit field; returns the typed line plus CR. |
| CODE 13 @3226 | 320 | `co_faccess` | Think C library \_coFAccess (JT 320), the console driver’s name check: -1 unless the name is ’dev:console’ (case-insensitive EqualString); then 0 for F\_OPEN ($6400), otherwise $40000016 (EINVAL). |
| CODE 13 @3348 | 321 | `co_close` | Think C library \_coClose (JT 321), the console driver’s close: does nothing and returns 0. |
| CODE 13 @3370 | 322 | `co_read` | Think C library \_coRead, the console driver’s read (JT 322): initialises QuickDraw and the Window Manager if not yet done, then asks for input with DoReadAlert; returns 0. |
| CODE 13 @3422 | 323 | `co_write` | Think C library \_coWrite, the console driver’s write (JT 323): same QuickDraw/Window Manager initialisation, then shows the written text with DoPrintAlert; returns 0. |
| CODE 13 @3476 | 324 | `co_ioctl` | Think C library \_coIoctl (JT 324): FIOINTERACTIVE ($6602) returns 0 (the console is interactive), FIOBUFSIZE ($6603) stores 255 through the argument and returns 0; anything else returns -1. |
| CODE 13 @3532 | 325 | `co_exit` | Think C library \_coExit (JT 325): empty (link, unlk, rts); \_coreIOExit (CODE 12 @1324) calls it after closing every descriptor when the long at A5 -$408 is non-zero. |
| CODE 13 @3550 | 326 | `sy_faccess` | Think C library \_syFAccess (JT 326), the ’dev:’ device: ’dev:null’ always returns 0; F\_OPEN of ’dev:stdin/stdout/stderr’ duplicates descriptor 0/1/2 (rejecting O\_CREAT\|O\_EXCL, wider access); other names -1. |
| CODE 13 @3938 | 327 | `sy_close` | Think C library \_syClose (JT 327), the ’dev:’ device’s close: does nothing and returns 0. |
| CODE 13 @3960 | 328 | `sy_read` | Think C library \_syRead (JT 328): returns 0 without transferring anything, leaving the entry’s count unchanged, so read() on ’dev:null’ reports end of file (0 bytes). |
| CODE 13 @3980 | 329 | `sy_write` | Think C library \_syWrite (JT 329): discards the data by advancing the buffer pointer (+$10) by the count (+$C) and zeroing the count, so write() reports everything written; returns 0. |
| CODE 13 @4026 | 330 | `sy_ioctl` | Think C library \_syIoctl (JT 330): FIOLSEEK ($6600) zeroes both longs of the argument (position 0) and FIODUPFD ($6601) is accepted, each returning 0; anything else returns 22 (EINVAL). |

### CODE 14 helpers

The string and utility library: case conversion, `memset`, string copy, join, search and split, `qsort`’s internals, `rand` / `srand` and `time`. Each routine’s name is compiled in after it.

| Where | JT | Name | What it does |
|---|---|---|---|
| CODE 14 @38 | 332 | `toupper` | C toupper(c) (JT 332): subtracts 32 from values ’a’…’z’ ($61-$7A) and returns anything else unchanged, ASCII only, as a long; its one game caller is slot\_list\_key. |
| CODE 14 @134 | 334 | `cvt` | Think C library \_cvt(buf, x, ndigits, &decpt, &sign, fixed) (JT 334), printf’s float-to-digits step: SANE num2dec (JT 303) into the decimal record buf, then returns its digits NUL-terminated, with decpt = length + exponent and the sign. A ’?’ in fixed style retries in floating style with 19 digits; ’I’ and ’N’ (infinity, NaN) come back as text, decpt unset. The formatter (CODE 15 @4638) calls it for %e, %f and %g. |
| CODE 14 @316 | 335 | `memcpy` | C memcpy(dst, src, n) (JT 335): copies forward and returns dst; one byte at a time below 17 bytes or when dst and src differ in parity, else one byte to make dst even, 16-byte blocks of longs, then the tail. Safe for overlap only when dst is below src, as when t1 entries shift down after a pickup (CODE 6 @3416). |
| CODE 14 @402 | 336 | `memset` | C memset(dst, c, n) (JT 336): byte loop below 19 bytes, else replicates c to a long, aligns dst to 4, fills 16-byte blocks, then the tail; returns dst. |
| CODE 14 @498 | 337 | `qsort` | C qsort(base, nel, width, compar) (JT 337): calls qs1 (@558) on base to base + nel × width (JT 29 multiply). The V7 Unix quicksort, not stable. Its only callers are the renderer’s three sorts (CODE 5 @10340, @11164, @12052). |
| CODE 14 @558 |  | `qs1` | Qsort’s core qs1(lo, hi, size, compar), V7-style: middle pivot, equal keys gathered beside it, recursion on the smaller part, loop on the larger; stops when hi-lo <= size; unstable. |
| CODE 14 @946 |  | `qsexc` | Qsort helper qsexc(a, b, size): swaps two size-byte elements byte by byte (do-while, so size must be at least 1). |
| CODE 14 @994 |  | `qstexc` | Qsort helper qstexc(i, j, k, size): rotates three size-byte elements byte by byte, i taking k’s byte, k taking j’s and j taking i’s old one. |
| CODE 14 @1070 | 338 | `srand` | C srand(seed) (JT 338): stores the long seed for rand at A5 -$1C4; its only caller, checksum\_init, seeds it with TickCount. |
| CODE 14 @1092 | 339 | `rand` | C rand() (JT 339): seed = seed x 1103515245 + 12345 (mod 2^32, long at A5 -$1C4), returns bits 16-30 of the new seed (0…32767); only checksum\_init calls it. |
| CODE 14 @1146 | 340 | `strcat` | C strcat(dst, src) (JT 340): appends src, NUL included, to the end of dst and returns dst. |
| CODE 14 @1222 | 342 | `strcpy` | C strcpy(dst, src) (JT 342): copies src including its NUL into dst and returns dst. |
| CODE 14 @1274 |  | `strpbrk` | C strpbrk(s, set), no jump-table entry: returns a pointer to the first character of s that also occurs in set, or NULL; used only by strtok. |
| CODE 14 @1320 |  | `strspn` | C strspn(s, set), no jump-table entry: returns the length of the leading run of s made only of characters in set; used only by strtok. |
| CODE 14 @1368 | 344 | `strtok` | C strtok(s, delim) (JT 344): NULL s resumes from the pointer at A5 -$1C0; skips delimiters (strspn), NUL-terminates the token at the next one (strpbrk); NULL when none remain. |
| CODE 14 @1482 | 345 | `time` | C time(tp) (JT 345): reads low-memory Time ($20C, seconds since 1 January 1904 local time, no trap), stores it through tp if non-NULL and returns it. |

### CODE 16 helpers

The maths library on SANE: `sqrt`, `tan`, `sin`, `cos` and `atan` (JT 350–354).

| Where | JT | Name | What it does |
|---|---|---|---|
| CODE 16 @14 |  | `copy_ext_arg` | Shared helper of sqrt/tan/sin/cos/atan: copies the 10-byte extended argument at 8(a6) into the frame at -10(a6) and returns A1 pointing at it for the in-place SANE call. |
| CODE 16 @30 | 350 | `sqrt` | Think C math sqrt(x): copies the extended argument into the frame and applies SANE FOSQRT (Pack4 $0012); used for the view-size limit. |
| CODE 16 @50 | 351 | `tan` | Tan(x) through Elems68K FOTANX (Pack5 $001C). |
| CODE 16 @70 | 352 | `sin` | Sin(x) through Elems68K FOSINX (Pack5 $0018). |
| CODE 16 @90 | 353 | `cos` | Cos(x) through Elems68K FOCOSX (Pack5 $001A). |
| CODE 16 @110 | 354 | `atan` | Atan(x) through Elems68K FOATANX (Pack5 $001E). |

### WDEF 128

The Saved Games dialog’s window definition on System 6 (see
**Layout**). Offsets are into the 2,102-byte resource.

| Where | JT | Name | What it does |
|---|---|---|---|
| WDEF 128 @0 |  | `wdef_128` | Window definition (varCode, window, message, param): all seven messages. Variant 5, the only one the game uses (procID `$805`, CODE 3 @21852), is an 8-pixel dialog-box frame (1 black, 2 white, 2 black or gray when inactive, 3 white) with a 19-pixel title bar on top: centred system-font title, six hilite lines with a 6-pixel gap round it when active, inDrag in the bar and inContent elsewhere; wNew clears goAwayFlag. Variants 0–3, + 4 and + 8 are the System 6 document, dialog, plain and shadowed boxes, no grow box and zoom box. Reads only QuickDraw and Window Manager low memory. |

### A5 globals

The globals the sections above do not describe. A5 offsets are
negative, in hex with the decimal in brackets; the expanded DATAINIT
image is `out/a5_image.bin`, with A5 at byte 7,592.
`formats/symbols.tsv` names every global, these and the ones the
sections describe.

| A5 | Size | Name | What it is |
|---|---|---|---|
| `-$1BDA` (7130) | word | `slow_pass_count` | Background check: main-loop passes in the current window whose \_GetNextEvent took 4 ticks or more, i.e. time given to other processes. JT 72 (CODE 2 @4) zeroes it when a window opens (@190) and counts at @200; when the window reaches 900 ticks, more than 14 gives ALRT 130 (@282). |
| `-$1BD8` (7128) | byte | `first_run_welcome` | First-run flag. default\_preferences (CODE 2 @3626) sets it when it builds new preferences; JT 72 then shows the welcome, ALRT 2002 (JT 289 with the JT 286 filter), once 300 ticks of the current window have passed, and clears it (@258). |
| `-$1BD6` (7126) | byte | `background_check_done` | Background check finished: set by JT 72 when a 900-tick window ends with more than 14 slow passes (CODE 2 @332), whether or not ALRT 130 was shown (it needs Background Warnings, prefs +$42). While set, JT 72 skips both the welcome and the check. Cleared at start-up (@38) and by a resume event (handle\_event, @1238). |
| `-$1BD4` (7124) | byte | `check_window_open` | A measuring window is open: JT 72 sets it with its start time (CODE 2 @184); cleared after the welcome (@254), when a window ends (@338), on every pass while the game is paused (JT 3 false, @344), at start-up (@34) and on a resume event (handle\_event, @1234). |
| `-$1BD2` (7122) | long | `check_window_start` | TickCount when the current measuring window opened (CODE 2 @180). JT 72 adds the time spent in handle\_event to it (@374), so dialogs and other events do not count towards the 300- and 900-tick limits. |
| `-$1AFC` (6908) | 16 words | `arrival_facing_table` | Facing on arrival, indexed by which neighbours of the player's cell are open (north 1, south 2, east 4, west 8; open means sector nibble not 0 void or 7 pillar): one open side faces it, two at a corner face the diagonal between them, three face the middle one; none, opposite pairs and all four are $FFFF, keep the facing. load\_level\_and\_position (CODE 2 @9018) uses it only when its caller passes facing -1. |
| `-$1ABA` (6842) | ptr | `sound_callback_ptr` | Address of sound\_done\_callback (CODE 2 @19954), stored by the sound set-up (CODE 2 @18548) and passed as the userRoutine of every \_SndNewChannel (sound\_open\_channels, @19122). |
| `-$1AA8` (6824) | byte | `sound_channels_open` | Channels-open flag. The sound set-up sets it to 1 (CODE 2 @18678) with the channel preference at 0; sound\_open\_channels(open) does nothing when open equals it, otherwise opens or closes the channels and stores open (@19312); sound\_stop\_all acts only while it is set (@19332). |
| `-$1A9E` (6814) | word | `sound_group_count` | Number of loaded sound groups (0-64) in the 32-byte records at A5 -$1AA6. Cleared at set-up (CODE 2 @18514); sound\_load\_group evicts the least recently used group when it reaches 64 and then adds one; sound\_evict\_group removes one and closes the gap; sound\_find\_group searches up to it. |
| `-$1814` (6164) | word | `wall_layer_width` | First word of an 8-byte bitmap descriptor (A5 -$1814: width, height, pixel pointer) for the second shape of a wall s1 record whose flag word (s1 +2) has bit $8000 set. unpack\_wall\_descriptor (CODE 5 @1962) points the output record's +$16 at it and fills it from s2[s1 +6]: this word is the s2 record's +4, the width on screen (the decal drawer scales its column by it, CODE 5 @6744). Without the bit the second shape is pasted into the first once and +$16 is 0. |
| `-$1812` (6162) | word | `wall_layer_height` | Second word of the layer descriptor at A5 -$1814: the s2 record's +6, the height on screen and the column stride (CODE 5 @6756), written by unpack\_wall\_descriptor (CODE 5 @2000). |
| `-$1810` (6160) | ptr | `wall_layer_pixels` | Pixel pointer of the layer descriptor at A5 -$1814: the collection's s3 base plus the s2 record's offset, written by unpack\_wall\_descriptor (CODE 5 @2022). |
| `-$17D6` (6102) | ptr (78400 bytes) | `shape_pixmap_buffer` | 78,400-byte ($13240, 280 x 280) pixel buffer from \_NewPtr in JT 177 (CODE 5 @406). When asked to copy, shape\_pixmap (JT 186) rewrites an image into it row-major: class 6 row by row, optionally mirrored, with index 0 turned into 255; classes 1-5 transposed. The PixMap then points at it (@2388). |
| `-$17D2` (6098) | PixMapHandle | `shape_pixmap_handle` | The scratch PixMap JT 186 returns. JT 177 makes it with \_NewPixMap (CODE 5 @394) and sets 8 bits per pixel, 1 component; shape\_pixmap points its baseAddr at an image (or the buffer at A5 -$17D6), sets its bounds and row bytes, and swaps in a copy of the screen's colour table when the screen's changes. |
| `-$174E` (5966) | word | `flash_dark_green` | Green of the dark-blue flash colour (triple at A5 -$1750: 0, 0, $7530); read by JT 206 (CODE 5 @19500, @19512). |
| `-$174C` (5964) | word | `flash_dark_blue` | Blue of the dark-blue flash colour (triple at A5 -$1750), $7530; read by JT 206 (CODE 5 @19540, @19552). |
| `-$1748` (5960) | word | `flash_light_green` | Green of the pale-blue flash colour (triple at A5 -$174A: $D6D8, $EA60, $FFFF), $EA60; read by JT 206 (CODE 5 @19506). |
| `-$1746` (5958) | word | `flash_light_blue` | Blue of the pale-blue flash colour (triple at A5 -$174A), $FFFF; read by JT 206 (CODE 5 @19546). |
| `-$1720` (5920) | ptr (516 bytes) | `restore_entries_list` | Request list for \_RestoreEntries: a count word, then palette indices. CODE 5 @18076 allocates 516 bytes ($204) and writes entries 0-254 with their own index, then sets entry 0 to 1. JT 205 stores the working table's ctSize as the count (@19014) and passes it to \_RestoreEntries, but only on the branch for effect-state +2, which is never set. |
| `-$1714` (5908) | word | `inventory_last_click_row` | Row of the last inventory click, for double-clicks: inventory\_click (CODE 3 @2170) stores the row with the click time in A5 -$1718; a click on the same row within DoubleTime (low memory $2F0) of it (@2032) uses the item. |
| `-$1710` (5904) | 2x72 bytes | `inventory_button_titles` | The Inventory's two button records (72 bytes each: title, state at +$42), filled from STR# 2011 (EXAMINE, DROP) by load\_string\_list. create\_inventory\_window (CODE 3 @1350) passes them to CODE 3 @17620 after setting both states to 255 (disabled: nothing is selected). DATAINIT already holds 'EXAMINE' in the first. |
| `-$1582` (5506) | 21 bytes | `typed_letters` | The last 20 typed letters plus a NUL. match\_typed\_code (CODE 3 @17442) shifts it left by one for each control character it gets, appends the character + $40, compares the tail with each code in the table at A5 -$156C, and clears it on a match. |
| `-$1548` (5448) | word | `shake_facing` | Shake offset added to the facing, (r & 15) - 7, from JT 133 (CODE 3 @14796); JT 134 adds it through JT 144 while player +$13C is non-zero (@15014). |
| `-$1546` (5446) | word | `shake_y` | Shake offset added to the eye Y (view +$44), (r & 63) - 32, from JT 133 (CODE 3 @14836); added by JT 134 (@15042). |
| `-$1544` (5444) | word | `shake_x` | Shake offset added to the eye X (view +$40), (r & 63) - 32, from JT 133 (CODE 3 @14816); added by JT 134 (@15032). |
| `-$153A` (5434) | word | `view_screen_width` | View record +$08, the screen width: while the View window exists (A5 -$14F8), apply\_view\_size (CODE 3 @17002) sets it to the content width (portRect right - left) divided by 2 in Low Resolution (JT 74), else 1. |
| `-$1536` (5430) | long | `view_floor` | View record +$0C, the floor relative to the eye, -614, stored by create\_view\_window (CODE 3 @13656); JT 133 adds the eye-height jitter to it for +$24 (@14872). |
| `-$1532` (5426) | long | `view_ceiling` | View record +$10, the ceiling relative to the eye, +409, stored by create\_view\_window (CODE 3 @13664); JT 133 adds the eye-height jitter to it for +$28 (@14894). |
| `-$152E` (5422) | word | `view_light` | View record +$14, the light distance in cells: create\_view\_window sets it from JT 239 (CODE 3 @13652); JT 130 resets it to 7 with the IR goggles, 5 with the flashlight, else 3 (@14204). |
| `-$152C` (5420) | byte | `view_ir_goggles` | View record +$16, IR goggles on: JT 134 copies player +$132 into it (CODE 3 @14974), or clears it when A5 -$1BCA is clear (@15062, never). |
| `-$152B` (5419) | byte | `view_low_res` | View record +$17, Low Resolution: JT 134 sets it from JT 74 (CODE 3 @14960) and tests it after drawing (@15122). |
| `-$152A` (5418) | word | `view_object_mask` | View record +$18, the object visibility mask: the per-cell draw dispatcher (CODE 5 @17190) draws an object only if its flags (+$A) & mask is non-zero. JT 134 sets 2 with the IR goggles, else 1 (CODE 3 @14994); 7 if A5 -$1BCA were clear (@15056). Items placed by the game get flags 7. |
| `-$1526` (5414) | word | `view_proj_v` | View record +$1C, trunc(5H/6), the vertical projection factor; JT 133 multiplies the floor and ceiling by it (CODE 3 @14876, @14898). |
| `-$1524` (5412) | word | `view_half_fov` | View record +$1E, half the field of view in 512ths plus 1 (55); JT 134 passes it to JT 194 (CODE 3 @15074). |
| `-$151E` (5406) | long | `view_floor_scaled` | View record +$24, (floor + jitter) x +$1C, written by JT 133 (CODE 3 @14886). |
| `-$151A` (5402) | long | `view_ceiling_scaled` | View record +$28, (ceiling + jitter) x +$1C, written by JT 133 (CODE 3 @14908). |
| `-$1516` (5398) | long | `view_reach` | View record +$2C, the view triangle's reach; JT 134 passes it to JT 194 (CODE 3 @15082). |
| `-$1502` (5378) | long | `view_eye_x` | View record +$40, the eye X: JT 134 copies the player position (player +$56, 8 bytes) into +$40/+$44 (CODE 3 @14934) and adds the shake X (@15038). |
| `-$14FE` (5374) | long | `view_eye_y` | View record +$44, the eye Y: copied with +$40 from player +$5A, plus the shake Y (CODE 3 @15048). |
| `-$14FA` (5370) | word | `view_facing` | View record +$48, the facing: JT 134 copies player +$5E (CODE 3 @14950) and adds the shake facing, wrapped by JT 144 (CODE 3 @15028). |
| `-$14F8` (5368) | byte | `view_window_open` | The View window exists: set by create\_view\_window (CODE 3 @13600), cleared when it closes (CODE 3 @14656); rebuild\_offscreen, JT 137 and apply\_view\_size do nothing to the view without it. |
| `-$14F0` (5360) | byte | `save_name_edited` | Save dialog: a slot name has been edited. save\_dialog clears it on opening (CODE 3 @22514) and sets it when ModalDialog returns a name field, items 3-10 (@22632); save\_dialog\_filter passes its address to slot\_list\_key, and step\_slot\_selection clears it. Save (item 1) is enabled only while it is set and the name (A5 -$650) is not empty. |
| `-$14EE` (5358) | 5x(v,h) | `ending_frame_offsets` | Placement of the winning sequence's explosion frames $DD81-$DD85 (collection 59): JT 143 (CODE 3 @24286) draws frame k at frame $DD80's top-left plus the k-th (v, h): (148, 190), (148, 190), (139, 176), (129, 178), (87, 148). |
| `-$14DA` (5338) | ptr (156 bytes) | `ending_window` | Storage for the winning sequence's full-screen window: JT 143 allocates 156 bytes (CODE 3 @24298), opens a colour window over the whole screen on it (refCon $87), and closes and frees it at the end. |
| `-$9AE` (2478) | word | `flood_bars_sw` | Entry 2 of the automap flood's starting barred-direction sets (8 words at A5 -$9B0, one per facing octant; mark\_seen\_flood reads each through a switch, CODE 7 @10238): facing south-west bars y - 1 and x + 1 (3). |
| `-$9AC` (2476) | word | `flood_bars_w` | Entry 3 of the flood start table at A5 -$9B0 (CODE 7 @10246): facing west bars x + 1 (2). |
| `-$9AA` (2474) | word | `flood_bars_nw` | Entry 4 of the flood start table at A5 -$9B0 (CODE 7 @10254): facing north-west bars x + 1 and y + 1 (6). |
| `-$9A8` (2472) | word | `flood_bars_se` | Entry 0 of the flood start table at A5 -$9B0 (CODE 7 @10222): facing south-east bars y - 1 and x - 1 (9). |
| `-$9A6` (2470) | word | `flood_bars_e` | Entry 7 of the flood start table at A5 -$9B0 (CODE 7 @10278): facing east bars x - 1 (8). |
| `-$9A4` (2468) | word | `flood_bars_ne` | Entry 6 of the flood start table at A5 -$9B0 (CODE 7 @10270): facing north-east bars y + 1 and x - 1 (12). |
| `-$9A2` (2466) | word | `flood_bars_n` | Entry 5 of the flood start table at A5 -$9B0 (CODE 7 @10262): facing north bars y + 1 (4). |
| `-$8EC` (2284) | byte | `level_change_guard` | Set while a level change is under way: enter\_cell sets it around take\_level\_change for a nibble-3 cell and skips the change while it is set (CODE 7 @9864, @9910); the level-arrival code sets it while it runs enter\_cell on the arrival cell (CODE 2 @9164), so arriving on a level-change cell does not change level again. |
| `-$8E4` (2276) | long | `clock_drawn_at` | Game clock (player +$06) at the last clock redraw, rounded down to a whole 3,600-tick minute (draw\_clock, CODE 3 @10676); clock\_tick redraws through JT 113 once 3,600 ticks have passed since (CODE 7 @13368). |
| `-$6E6` (1766) | 6 bytes | `rest_pattern_rgb` | RGB ($CCCC, $CCCC, $FFFF), pale blue: rest\_dialog copies it into 'ppat' 128 at +$78 (CODE 2 @10912) before \_GetPixPat(128). |
| `-$650` (1616) | 256 bytes | `scratch_string` | Shared Str255: JT 271 (CODE 8 @884) puts STR# entries here, and dialog code reads item text into it (\_GetDialogItemText, e.g. save\_dialog). About 60 functions use it for alerts, window titles, panel text and messages. |
| `-$64F` (1615) | byte | `scratch_string_first` | First character of the scratch string at A5 -$650: press\_button\_by\_initial (CODE 8 @5048) compares it, upper-cased, with the typed key after reading a button title there. |
| `-$550` (1360) | word | `gworld_qderr` | QDErr (low memory $220) after the last offscreen call: new\_gworld\_shim (CODE 9 @536) and update\_gworld\_shim (CODE 9 @1370, @1550) store it, and update\_gworld\_shim stops when it is non-zero. |
| `-$548` (1352) | handle | `saved_gray_rgn` | GrayRgn (low memory $9EE) saved by hide\_menu\_bar (CODE 8 @2812) and put back by restore\_menu\_bar (CODE 8 @2874). |
| `-$544` (1348) | word | `saved_mbar_height` | MBarHeight (low memory $BAA) saved by hide\_menu\_bar (CODE 8 @2802) before it zeroes it; restore\_menu\_bar puts it back (CODE 8 @2862). |
| `-$53A` (1338) | long | `rt_argc` | argc for main: \_RTInit fills it through a pointer (CODE 1 @6520) and rt\_start passes it to JT 72 (@6564). |
| `-$536` (1334) | ptr | `rt_argv` | argv for main, filled by \_RTInit (CODE 1 @6516) and passed to JT 72 (@6560). |
| `-$532` (1330) | ptr | `rt_envp` | envp for main, filled by \_RTInit (CODE 1 @6512) and passed to JT 72 (@6556). |
| `-$4D6` (1238) | word | `qd_screen_left` | qd.screenBits.bounds.left (the QuickDraw globals end at thePort, A5 -$464); do\_print\_alert and do\_read\_alert centre their box on the screen with it (CODE 13 @2282, @2856). |
| `-$4D4` (1236) | word | `qd_screen_bottom` | qd.screenBits.bounds.bottom; read by the console alerts (CODE 13 @2286, @2860). |
| `-$4D2` (1234) | word | `qd_screen_right` | qd.screenBits.bounds.right; read by the console alerts (CODE 13 @2278, @2852). |
| `-$4D0` (1232) | 68 bytes | `qd_arrow` | qd.arrow, the standard arrow cursor, for \_SetCursor: steering\_cursor outside the view (CODE 1 @2086), handle\_event on a resume (CODE 2 @1190), menu\_dispatch (CODE 2 @1902) and saved\_games\_events (CODE 3 @22270, @22310). |
| `-$47C` (1148) | 8 bytes | `qd_gray` | qd.gray pattern, used as the pen pattern for the inventory drag outline (CODE 3 @3876), draw\_stat\_bar (CODE 3 @8240, @8628), the View drag and resize outlines (CODE 3 @15654, @16262) and draw\_dialog\_group\_frames (CODE 8 @4728). |
| `-$474` (1140) | 8 bytes | `qd_black` | qd.black pattern: rest\_dialog\_filter (CODE 2 @16142), draw\_stat\_bar (CODE 3 @8252, @8640) and draw\_dialog\_group\_frames (CODE 8 @4806). |
| `-$464` (1124) | ptr | `qd_the_port` | qd.thePort, the end of the QuickDraw globals, whose address CODE 2 @2192 passes to \_InitGraf at start-up; the console driver's co\_read and co\_write do the same if QuickDraw is not yet set up (CODE 13 @3380, @3432). |
| `-$460` (1120) | Str (41 bytes) | `ctor_resource_name` | Pascal string '%\_Static\_Constructor\_Destructor\_Pointers', the CODE resource cplus\_init looks up with \_Get1NamedResource (CODE 1 @6646). PID has no such resource. |
| `-$436` (1078) | Str (41 bytes) | `dtor_resource_name` | A second copy of the same name, for cplus\_dtors' \_GetNamedResource (CODE 1 @6870). |
| `-$40C` (1036) | word | `ctor_table_header` | Header size of the static-constructor table: cplus\_init sets 40 if bit 0 of the resource's first word is set, else 4 (CODE 1 @6700, @6708), and indexes entries past it; cplus\_dtors reads it too. Never set in PID. |
| `-$404` (1028) | word ('SH') | `rt_shell_block` | Start of the runtime's shell interface block: 'SH' ($5348) in DATAINIT, then argc (A5 -$402), argv (-$3FE) and envp (-$3FA). Under the MPW shell (low memory $316 'MPGM'), \_RTInit checks the shell block's first word against it (CODE 1 @7188) and stores the block's own address at shell block +$24. |
| `-$402` (1026) | long | `rt_shell_argc` | argc copied from the MPW shell block +2 (CODE 1 @7242) and returned to rt\_start (@7328). Outside the shell \_RTInit returns 1 instead. |
| `-$3FE` (1022) | ptr | `rt_shell_argv` | argv: DATAINIT points it (relocated) at a two-entry array at A5 -$3D0; outside the MPW shell \_RTInit puts the application name (A5 -$334) in entry 0 (CODE 1 @7106); under the shell it is copied from shell block +6 (@7256). |
| `-$3FA` (1018) | ptr | `rt_shell_envp` | envp: DATAINIT points it (relocated) at an empty array at A5 -$3C8; under the MPW shell it is copied from shell block +$A (CODE 1 @7270). |
| `-$3F2` (1010) | ptr | `signal_state_ptr` | Pointer to the signal state at A5 -$224 (handler masks), set on first use by whichever of atexit (CODE 1 @7510), sig\_dfl (CODE 1 @8062), init\_io\_ptable, signal or raise runs first; signal and raise read through it. |
| `-$3EA` (1002) | word | `io_table_bytes` | Size in bytes of the descriptor table at A5 -$3E8 (20 bytes per descriptor): init\_io\_ptable sets 400 (CODE 12 @1122), get\_io\_port grows it by 400 when full (CODE 12 @1064), and get\_io\_port and core\_io\_exit count descriptors from it. |
| `-$3E4` (996) | ptr | `device_table_ptr` | The device table faccess walks: under the MPW shell, \_RTInit copies the shell's five 24-byte entries into a new 120-byte block (CODE 1 @7378); otherwise faccess points it at the built-in FSYS/CONS/SYST table at A5 -$2DC on first use (CODE 12 @1994). |
| `-$334` (820) | 34 bytes | `app_name` | The application name for argv[0]: outside the MPW shell, \_RTInit copies 34 bytes from CurApName (low memory $910) here and converts it to a C string in place (CODE 1 @7084, ptocstr\_pascal). |
| `-$2FA` (762) | long | `rt_jmpbuf_pc` | The saved return address in the jmp\_buf at A5 -$312 (+$18), non-zero once rt\_start has called setjmp. rt\_exit (CODE 1 @7652) longjmps back to rt\_start if it is set, else calls the exit record's first procedure. |
| `-$1E0` (480) | Rect | `console_text_rect` | Rect (12, 46)-(411, 125), left, top, right, bottom: the message text item of the console alerts, set with \_SetRect and copied into item 3 (CODE 13 @1986, @2230; @2600). |
| `-$1D8` (472) | Rect | `console_title_rect` | Rect (12, 8)-(411, 44): the heading text item of the console alerts, copied into item 2 (CODE 13 @1964, @2172; @2578). |
| `-$1D0` (464) | Rect | `console_ok_rect` | Rect (322, 138)-(382, 158): the OK button of the console alerts, copied into item 1 (CODE 13 @1946, @2080; @2560). |
| `-$1C8` (456) | ptr | `ctype_table_ptr` | C library ctype table pointer, relocated by DATAINIT to A5 -$1D7D: one byte per character, 1 upper, 2 lower, 4 digit, 8 space, $10 punctuation, $20 control, $40 blank, $80 hex digit. handle\_event (CODE 2 @992) and slot\_list\_key (CODE 3 @24066) test $57 (printable), match\_typed\_code $20 (CODE 3 @17450); CODE 15 @4 reads it too. |
| `-$1BC` (444) | ptr | `stdio_files_end` | End of the FILE table: DATAINIT 0, relocated to A5 itself, which is A5 -$1B8 + 20 x 22. The FILE loops in CODE 15 (@2302, @2450, @2930) stop at it. |
| `-$1B8` (440) | 20x22 bytes | `stdio_files` | The C library's 20 FILE records, 22 bytes each (+$10 size, +$12 flags, +$14 descriptor). DATAINIT sets stdin (flags 1, descriptor 0), stdout (2, 1) and stderr ($42, 2). CODE 15 @2248, @2426 and @2786 walk it. |

**Not globals.** The function inventory lists eleven more A5
displacements. Ten are positive: A5 + `$22` + 8n is the address of
jump-table entry n, taken as a function pointer. JT 26 goes into the
exit record (CODE 1 @6678); signal compares handlers with JT 34, the
default handler (CODE 12 @2256, @2366); JT 73 is the Saved Games draw
callback (CODE 3 @22164); JT 180 and JT 181 are the shape callbacks
(CODE 4 @1542, @1514); JT 286, the standard dialog filter, is passed
at 13 sites; JT 72 hands JT 305 to `_UnloadSeg` to drop CODE 11 after
start-up (CODE 2 @12); JT 311 and JT 346 go into exit records (CODE 12
@1262, CODE 15 @2488); JT 319 is the console alerts’ user-item
procedure (CODE 13 @2120, @2706). Displacement 0 is A5 used as an
ordinary register: the six sprite and decal drawers (CODE 5 @8346,
@8470, @8624, @8746, @8908, @9054) save A5 and load it with the source
pixel pointer. `tools/doc_coverage.py` counts neither as a global.

## Disproven

| Claim | Why it fails |
|---|---|
| `dpin` 128 is a directory of file-size offsets (`0x000c0b3c` as u32) | That u32 exceeds the resource. It is `u16be 12, 2876`. |
| `dpin` is 409×564 records | Divides the file but stride score ~0.0045; blockmap is diagonal. |
| `scri 128+N` is level N’s script | `scri` is corpse dialogue. Level names never appear. Mapping is `scri 128+TypeAddl`. |
| `clut` 256 is the game palette | It is the About box’s credits script (41 CR-terminated lines: an empty one, then the copyright notice, …, `#E`). Palettes are `clut` 128–135. |
| `Sector.Item` values restart per sector type / are a shape class | Same 0..399 range is shared by pillars, corpses, ladders, saves. 324 values appear with more than one sector type. |
| Descriptions `Ni` (“29i”, “40i”) is the count of `Item != -1` or of Type==1 items | No level matches (Ground Floor 116 / 66 vs 29i). |
| `unknown1` is u16-sum, XOR-fold, byte-sum, CRC-16 CCITT, or CRC-16 IBM of the sector array, whole record (ex-field), name, or header | 0/25 matches on every combination tested. |
| `.256` has a 23-byte packed header | Artifact of reading the first literal run of the compressed stream as a header. Packed offset 0 is only the u32be size; offset 4 is the first opcode. |
| `.256` packed offset 4 is a format tag | Same artifact. That byte is the first opcode (b<0x80 = run, else literal). |
| `.256` colour-table stride is 5 / 7 / 8 selected by that tag | Same artifact. Decompressed s0 is ColorSpec stride 8 on 50/50. |
| `.256` colour tables begin raw at packed offset 29 | Same artifact. First stride-8 run in decompressed space starts at offset 24. |
| `.256` has a RAWEND raw/compressed boundary after the first table | Same artifact. The whole payload after the size word is one compressed stream. |
| `.256` 161 / 162 / 167 / 189 have malformed directories | Same artifact: those four were short first literal runs, not a second directory format. |
| `.256` offset 8 is a raw `u32be` chunk directory | Packed offset 8 is inside the first opcodes, not a directory. The four u32be values live at decompressed 0x02. |
| `.256` bytes 4–5 are a `u16be` | Packed 4–5 are opcode bytes. There are no packed u8 fields at 4, 5, 6. |
| `.256` `v1`/`v2`/`v3` partition the packed stream | `v4 < packed` on 0/50 and `packed - v3 == v4` on 0/50. 195–202 share one decompressed header while packed sizes run 18545–32727. |
| `.256` `v4` is a fourth decompressed offset | On 50/50 `v4 == decompressed_size - v3`. It is the length of s3. |
| `.256` resources share one 256-entry palette | Each resource has its own s0 tables; overlapping indices are normal reuse. Do not union into a master palette. Petrich “128 sets overall color table” is approximate. |
| Byte 6 of packed `.256` is a colour count or tile count | Packed byte 6 is inside the first opcodes. Tile count is decompressed u16be at 0x00. |
| `.256` s1 holds width, height, and s3 offsets | Geometry is not in s1. Brute-force of every u16 pair as dimensions and every u16/u32 column as an offset: 0 passing layouts. Those fields are in s2. |
| `.256` tile rectangles pack s3 with no padding / s2 count equals tile_count | Raw `sum(w×h)` leaves 1–3 byte gaps (and 192’s extra s2 record). Iterate s2 by `(v3-v2)/16`; pad is `align4(w×h)` after each tile. 50/50 with that model. |
| `.256` pixels are PackBits | 0/50 exact, 49/50 truncated. Failed identically from three different start offsets. The real loop was read from CODE 8 @2206; it is not PackBits. |
| `.256` pixels are literal-default RLE keyed on the high bit (`>= 0x80` = run) | All five variants 0/50 exact. The high bit is not an escape flag. The real rule is the opposite: `b < 0x80` is a run of length `b+3`. |
| `.256` “a byte already present in the colour table is a literal” | 189 distinct out-of-range values spanning 0–255. The stream is opcodes, not a palette-aware filter. |
| `.256` sections 1–3 are stored uncompressed | Compressed-looking bytes begin before v1. The whole payload after the size word is one CODE 8 @2206 stream. |
| `.256` rows are padded to a stride other than the declared width | A stride sweep of width ±4 found no control-like vertical-correlation peak. Padding is per tile (`align4(w×h)`), not per row. |
| `.256` `s1.u16[0]` is a palette selector | Its range does not fit `0..(table_count-1)` under any 0-based, 1-based, or modulo reading. It is the class tag that selects s2 field order. |
| The L0 packed list shrinks when a floor item is taken | AAA/AAB file and the mid-game save both have the same 85 L0 records. Pickup appends inventory only. |
| `save_AAA` / `save_AAB` are two standalone save files | PID 2.0 wrote both names into one `Saved Games` file (276564). |
| The 25 blocks of live world state begin at file offset 39,392 | The **claim** (live world state, 25 × 9,112) is correct. The **offset** is not: homes start at 30,540 (`index * $2398 + $774C`). 39,392 is 8,852 bytes late. |
| `dpin` 128’s purpose is unknown / Semmler’s item-template guess / “2,876 records of 80 bytes” | CODE 2 @9262 writes it into a new save (FSWrite 28,760 at 1,780, 2,876 at record 8 = 24,788, 227,800 from offset 2,876 at 30,540) and releases the handle. Layout is a 2,876-byte header plus 25 world-state blocks. |
| The 2,876-byte player stride is inferred and suspect | **Confirmed**, not inferred. Player record `k` is at `k*2876`. 2,876 is the player-record stride; 9,112 is per-save file growth. They are unrelated. |
| `+0x090C` is the level the game loads | It is player `+$218`, active creature slot 0's t0 index (CODE 7 @5996); writing it does not change the level (confirmed in game). The level loaded is `+0x0748` → A5 `-$1AD8`. |
| `+0x0918` / `+0x091A` are the position the game loads | They are player `+$224` / `+$226`, slot 0's waypoint cell; writing them does not move the player (confirmed in game). Live X/Y are `+0x074A` / `+0x074E`. |
| File `0x06C2` is the block-index authority that selects the world block | It is `table[9][0]`, level 0 in the live row, which loading overwrites from the slot’s row (CODE 2 @10356). CODE 2 @8436 writes a fresh block index into `table[9][level]`, not `-$1AD8`. It is a sink. |
| `+0x074A` is a game clock (u32be, 60ths of a second) | It is live player X, 10-bit fixed point. In-game edit teleports. CODE 2 @8762–@8830 writes object-style `<<10 + $200` into player+0x56 = file `+0x074A`. |
| `height10` gives the world’s vertical scale | The 3D path never reads level-record offset `0x084`. CODE 3 @8762 is a HUD text formatter (`DIVS.W #10`, `_DrawString`). |
| The eye sits at half wall height | CODE 3 @13656 / @13664 store −614 and +409 on the view record at `-$1542(A5)`. Eye = 614/1023 ≈ 60% of the 1,023-unit wall. |
| `+0x091C` is confirmed inert | It was never edited in game, and it is not a flag: it is player `+$228`, active creature slot 1's t0 index. Values 0, 1, 2, 12 on the nine captured records. |
| PID does not persist world state | The engine `FSWrite`s the 9,112-byte block on level exit. The bytes at `0x0840` / `0x0864` that change with a pickup are player `+$14C` (trigger once-bits) and `+$170` (once-per-item points bits), not a pickup map. |
| Pillars are solid map geometry filling the sector | They are objects with continuous 10-bit positions, drawn through CODE 5 @1454, not the wall path @1618. In game they stand at the sector centre and block movement. |
| Wall type and texture are two independent bytes | They are one 16-bit descriptor: bits 0–6 s1 index, 7–12 selector, 13–15 tag. |
| WallList corners (indices 2–5) are barriers | Only edges 0 and 1 isolate regions. Corners never cut a flood. `CutoffCorner` (160) is corner-only. |
| Some other `(i,j)` pair is the true north/west assignment | Slots 2–5 have zero type 32/33. Using them as edges opens secret closets. `(1,0)` fails Ground Floor (178/214). |
| Walls are stored on the south/east (or mixed) faces | S/E, N/E, S/W on (0,1) all increase sealed vs N/W and fail Ground Floor and/or Type 5. |
| Seed a level’s flood from its own Type 3 sectors | Those tiles are departures. Arrival `(x,y)` lives in the *source* level’s `LevelChangeList`. |
| Type 33 (`Wall_FancyCorners`) is a collider | 33 is a drawn face. Treating it as solid shatters 7–15 (L9 → 324 components). Under `{32}` those floors are one component. No level mixes 32 and 33. |
| `SwitchableWallCorner` (type 1) is the L9 / L10 mechanic | Zero type-1 walls on L9 or L10. All 4507 instances sit on L13. Treating type-1 as passable gains 0 tiles on L9 / L10. |
| Texture 127 is a holographic / walk-through marker | 127 is the dominant type-33 face texture on 7–15 (581 on L9, 499 on L10). Treating every 127 wall as passable also opens L7. |
| Crystals open walls | Descriptions and the Guide list crystals as talk / freeze / burn / lightning / earthquake / stone. L10 is reachable from Ground Floor’s SE ladder with no crystal. |
| L9 / L10 are sealed content | Walkthroughs treat both as ordinary maps. The “sealed” reading was type 33 as a collider. Under `{32}` they are 415/415 and 574/574. |
| The stored Labyrinth is 202 tiles with boxed corners | That count treated 33 as solid. Stored L13 is 525/525 connected walkable (499 void, 521 normal, 4 authored change-level). |
| Inventory record word 3 is a catalog instance id assigned lazily from the lowest free slot | It is a next-sibling slot. `$FFFF` ends the chain. The inventory is a tree (CODE 6 @5838 walks `+$4` children then `+$6` siblings). The knife’s `0003` is a sibling index, not an instance number. |
| Catalog w4 is a magazine’s round capacity | A Walther P4 Magazine (id 51) holds 8 (UI and eighteen save records; `dpin` t2 max 8). Catalog w4 for id 51 is 10. Live rounds are the instance record’s +$4. CODE 6 @508 / @616 use w4 as a container-fill contribution. |
| Catalog w6 is a weapon’s round capacity | Same pairing error. Walther w6 = 10 against an 8-round magazine; M-79 (id 50) is single-shot with w6 = 5. w6 is the limit compared to Σ children’s w4 (CODE 6 @616) and the is-container test (JT 207, `w6 > 0`). |
| File `+0x0A00` is a packed / serialised inventory with different slot numbers than the live array | The save blob is a raw dump of the live player buffer at A5 `-$1A8A`. File offset = live offset + `0x06F4` throughout. Inventory is the live tree at file `+0x0A30` = player `+$33C`. `+0x0A00` is player `+$30C` (48 zero bytes on the captured saves). Parsing from `+0x0A00` invents six phantom Map records and makes every sibling chain look cyclic. |
| STR# 2013 is an end-of-game recap / not a live score HUD | It is the live Progress panel (Health / Power / Progress / Weapon Proficiencies). CODE 3 @8762 formats live `+$0A` / `+$0C` with a hardcoded 41-point denominator. Catalog w2 is the per-item point value (Gold Ingot w2=1). |
| The Cedar Box duplicates or transforms its contents on Use | JT 214 class 0 is a no-op stub. Clone is JT 227 on the rest-time pulse, id from player `+$146`. |
| A rest-time fallback creates a Map when the player carries none | JT 88 tests for id 0 and only alerts STR# 1002[7]. The Map in the constructed-save rest test is JT 227 cloning `+$146 == 0`. |
| The Cedar admit list at `-$1066` is 15 words and includes Map | The empty-box loop runs 14 words (d2=`$0E`). The following 0 is the first word of the stride-`$5C` table at `-$104A` (JT 240). |
| Item class runs 2–9 (worn gear is 6–9) | Observed w1 is 0 and 2–8. No class 1, no class 9. Class 0 is 41 of 71 rows (no-use). |
| STR# 2008[0] is the unequipped / “none” suffix for every item | It is the empty-magazine label. Ids below 51 and above 57 branch past that block. |
| JT 209 indexes STR# 2008 as class−3 | Subtract-3 selects a branch; the branch numbers are not the string indices. See **Inventory line**. |
| JT 272 is printf / formats STR# 2016 as `%3.2f kg` | JT 272 copies STR# `[id][index]` as a C string with no format arguments; its caller appends by passing destination + `strlen`. The `sprintf` is JT 348 (CODE 15 @4402). |
| A5 `-$A2C` is eight proficiency-threshold pairs | Seven real entries (indices 0–6). Index 7 is `$000B0000` / `$000B0007` against empty STR# 2006[7], not a threshold. |
| STR# 2008[0] is a nine-character string | Pascal length 8 (` (empty)`); nine bytes on disk including the length byte. |
| Tag 0 is drawn / remapped to tag 1 | CODE 5 @13488’s remap is a placement fallback after the emit gate at CODE 5 @12202 / @12206 has already rejected it. |
| The Labyrinth (L13) is authored and has no generator; JT 164 only rewrites wall words | JT 164 fills L13 with void and carves a new maze from a random seed on every load (CODE 4 @6864), then makes exits, creatures, decoration and the Violet Crystal. The stored map is the maze for seed `$B400`. `tools/check_claims.py labyrinth`. (The two rows this replaces said the opposite.) |
| Containers hide their contents from id lookups as a general rule | The walker at CODE 6 @5838 descends into every container by default. The Lead Box / Alien Gemstone case is hard-coded in callback @6874 (target id 32 AND node id 10 AND state bit 1 clear). A gemstone in a Cedar Box still drains. |
| JT 224’s second argument is a descend flag no caller sets | Polarity is inverted (1 = do **not** descend) and two callers pass 1 (CODE 2 @18434 flashlight/dark, CODE 7 @17936 JT 259). |
| Nibble-5 secret doors are a cut feature: passing needs `type_addl >= 4`, so all six are impassable | The player's step test never reads nibble 5 or wall words (JT 161, CODE 7 @11560, @11914), so the player walks through them, as creatures do. `type_addl < 4` only makes CODE 5 @17146 draw a wall and stops the automap flood. |
| The Cedar Box is rest-gated | It is an arm/disarm countdown on player `+$144` (324). Clone orphaning is via sibling overwrite. |
| Game time runs 60× real time | 1 tick = 1/60 s, 1:1 with real time. |
| A far plane exists in the renderer | No depth test in projection. The cell walk stops at the view triangle (depth `light × 1024`), where shading has already reached black. |
| The cell walk (CODE 5 @12052) is an unbounded BFS, visited bitset at A5 `-$2EA` | It only queues cells inside the view triangle's rows (JT 195), bars stepping back, and keeps the bitset on its own stack frame (`-$2EA(A6)`). `check_claims.py renderer`. |
| Index 2 transparency comes from the shade table's alpha | The load remap (CODE 5 @3670) turns the header `+$12` index (2) into texel 0, which the drawers skip. |
| A door's texture stays pinned to the world as it opens | It slides with the leaf, on both sides: the +768 face takes the mirrored range (CODE 5 @16394–@16438). `check_claims.py door_faces`. |
| The player has a collision radius against the door leaf | The mover contains no radius and no `(1024 − position)` term. JT 161 is `position > $200` (512) (`bgt`, so 513+) or `command == 2`. |
| A5 `-$1BCA` (7114) is runtime state | It is not. DATAINIT 1, no writer. **Hardcode 1.** A port **must run** the SET branches (they always run in the original): creature proximity revert CODE 7 @3242, JT 242 draw wake CODE 7 @190, JT 130 light radius CODE 3 @14134, JT 134 goggles flag and object mask CODE 3 @14964. Opposite of `-$1BCC`. (CODE 1 @940 and CODE 4 @4348 test `-$1BCC`, not this flag; CODE 4 @4348's dead branch would put the Violet Crystal back on every Labyrinth load.) |
| A5 `-$1BCC` (7116) is runtime state | It is not. DATAINIT 0, no writer. **Hardcode 0.** A port **must omit** the CLEAR branch (JT 239 returning `view+$14` (20) = 5) — it is unreachable. Opposite of `-$1BCA`. |
| GPU affine-per-triangle reproduces the engine’s affine-per-column texture mapping | Refuted in game: near walls smear. The supporting measurement used symmetric test cases whose errors cancelled at the sampled midpoint. A triangle interpolator cannot reproduce per-column `u`. |
| Eye height and FOV were fitted to screenshots | Both are derived from the code arithmetic (floor −614, ceiling +409; `tan(HFOV/2) = 0.8`, `tan(VFOV/2) = 0.6`). |
| The two authored viewports are portrait / differ in FOV | `_SetRect` is Pascal order: a long’s high word is the **bottom**, not the right. The immediates are already 4:3 (272×204 / 384×288). The portrait reading (204×272 / 288×384) was the transpose. Measured view at 640×480 is 384×288 at (4, 23). |
| The player walk step is 24 | 24 is backward and strafe with TURBO. Walk forward is 17; with TURBO 34. |
| player `+$134` is an unidentified dt modifier | It is the Red Cloak (catalog id 14). Doubles dt on the JT 248 door/creature/projectile path and selects rest quantum `$3138` (12600) rather than `$6270` (25200). Does not scale JT 145. |
| The sector carries only two wall words | Six: two edges (+0 N, +2 W) and four corners. South/east are the neighbour’s slot 0/1. Emit gates CODE 5 @12188/@12248/@12292/@12336 read current slots 3,5,2,4. |
| Tag 5 is the door slab | Tag 5 is the corner chamfer (dirs 4–7, CODE 5 @13550). Door thickness is CODE 5 @16202. |
| Chamfer UV is world-pinned like a tag span | Both CODE 5 @14006 branches emit `span+$18=0`, `span+$1C=$10000` (65536) for every face; the tile is stretched. Doors are the only `$18`/`$1C` overwrite. |
| The white blocks in Ground Floor walls are a decoder bug | Index-2 placeholder 49×48 at (16,39), 49× `2D 02` repeats. Unconditional overlay blit at CODE 5 @2030/@42 from s1 `+$6`. RLE opcode table is correct. |
| `door_rates` +0 is the per-tick rate | +0 is 0,0,2,2,2,1: the door's wall-art selector (see **Doors**). Rate is at `+$A` (10), duplicated at `+$C` (12): `$0C` (12) / `$11` (17) / `$19` (25). |
| The player has a collision radius | He is a point. `$199` (409) / `$266` (614) is a clamp against nibble-0 faces only. |
| The billboard pitches to face the camera | Yaw-only. |
| Sprites are uniformly floor-anchored | Bottom = `view+$0C` (12) (−614) + per-shape s1 lift; top = bottom + s1 height. |
| The `+$C2` / `+$D6` shots and hits arrays are read with a different index space than they are written with | JT 260 uses the same 5-entry table index fire writes (`d7 = 0..4`). |
| CODE 6 @616’s “already has a child” test is the general one-child rule | The general rule is w6 fill capacity against the sum of children’s w4. The child test is a Cedar Box extra. |
| Closed containers hide their contents from everything | Too strong: the default walker CODE 6 @5838 descends on JT 207 alone. Only the panel and the Lead Box hard case consult the open bit. |
| `+$19A` (410) is a readiness flag | It is the rate-of-fire timer in ticks. |
| Proficiency affects accuracy | It affects **damage** (`base * (5 + rank - cells) / 5`). There is no to-hit roll. |
| The player projectile list is `+$2DA` (730) | That list is the **creature** projectiles. Player fire is hitscan and never touches it. |
| The M-79 has splash damage | All three 40mm types (58 / 59 / 60) are hitscan with no radius. |
| DITL 2013 supplies the REST / SEARCH / MAP labels | Those three strings are STR# 2010 (`00 03` then Pascal REST / SEARCH / MAP). Fetch is CODE 3 @9946 `48 78 07 DA` into @17836 `_GetResource('STR#', 2010)`. DITL 2013 is ALRT 2007’s first-search tutorial. Id 2013 is also STR# 2013 (Progress) — different type. |
| The four Player section headings are literals in the drawing code | STR# 2013[0] `Health` [1] `Power` [2] `Progress` [3] `Weapon Proficiencies`. `pea.l $7DD` + JT 271 at JT 107 / 108 / @8762. |
| Progress is three separate lines (height / score / treasure) | One STR# 2013 entry ([4] or [5]) drawn as one `_TETextBox` paragraph. |
| STR# 2013[4] and [5] are concatenated | `tst.w $84` selects exactly one: ≥ 0 → [4] above, else [5] below. |
| The message ring is fed by STR# 1000, 1002, 1003, 2000, 2001 | Those are `_ParamText` alerts (1000/1002/1003) or `%s` names inside 2005. JT 112 feeds: 2002, 2005[0–19], 2015, 2018, JT 78 C-strings. |
| Clock addend is 6h13m | Raw addend is `$113190` (1126800) = 5h13m. Display hour is `d7+1`, so `+$06=0` shows 6:13. |
| JT 141 draws the Messages REST / SEARCH / MAP controls | CODE 3 @9618 is not a jump-table entry. JT 141 (CODE 3 @22422) pushes 2010 as a **DLOG** id. |
| Catalog `+$50` is the creature’s walk speed / “motion scale, per-tick move via JT 145” | It is **projectile** speed. Walk speed is catalog `+$0E`, stepped by dt through JT 145. Sentinel (11) and Stalker (14) have `+$0E = 0`. |
| Catalog `+$58` / `+$5A` are creature attack cooldowns / “period vs runtime `+$06` / `+$08`” | They are **projectile frame periods** (compared at CODE 7 @354 against the projectile record). The attack period is catalog `+$36`: attack when runtime `+$08 >` `+$36`. |
| The creature state field is 6 bits with up to 64 states | `$2(a4) & $3F` (63) is the mask. Only states 0–4 exist (`cmpi.b #$4` / `bhi` at CODE 7 @1440). Bits 6 (`$40` (64), pain-eligible) and 7 (`$80` (128), path-dirty) are separate flags. |
| CODE 7 @6460 is the creature state dispatch | @6460 is the walk / anim body for states 0 and 1 only. Dispatch is CODE 7 @1434 (`jmp $5B4` (1460) `(pc,d1.w)`, table @1462). |
| Creature detection uses the octile JT 151 metric with a catalog threshold | Wake is Manhattan distance (`abs(dx)+abs(dy)`, two calls to JT 331 `abs`) via @3578 / JT 245. Thresholds are immediates `$2000` (8192) / `$0A00` (2560) / cell Manhattan `<= 2`. JT 151 (`min + (max >> 1)`) is the player-step revert at @3242. Catalog `+$34` is the JT 237 cause. |
| Creatures can open doors / the walk path’s missing door test is permission | No door-command writer on the creature tick. JT 16 @2688 (`cmpi.w #$200` (512)) refuses a closed leaf. Walk steps a previously computed path without a second check — **staleness**, not an open-door capability. |
| w7 (table `+$E` (14)) is an automatic-fire / semi-vs-auto flag | Every weapon fires while the button is held, through the JT 9 latch. `$0100` (256) only gates the random muzzle-flash pick and the early end of the flash. |
| The overlay descriptor has a two-bit tag | The tag is three bits (15..13) and the selector is six (12..7). |
| The r8 exporter shears tiles wider than 256 | It does not. The wordmark looked wrong because `plant_clut` erased resource 128’s chrome run. |
| The tile’s lift field applies to the weapon overlay | It does not. The overlay is bottom-centre of the view, scaled by the view’s own 384×288. Lift is for world billboards. |
| Index 0 is the transparent colour | Index 0 is padding and is discarded (palette 0 is white). Index 2 is the artwork’s see-through colour. |
| JT 343 is the printf | JT 343 (CODE 14 @1246) is `strlen`, checked from the bytes (scan to NUL, subtract, minus one). The `sprintf` is JT 348 (CODE 15 @4402): it builds an output record (destination, limit `$7FFFFFFF`), passes the format and the address of the variadic arguments to CODE 15 @4638, then NUL-terminates. |
| JT 246 pokes `$00FF` into the Stalker’s catalog entry | CODE 7 @3922 writes word `$FFFF` when its byte argument is nonzero, else `$FF3F`, at `-$104A(A5)+$510` (entry 14, field `+$08`). |
| JT 331 computes `abs(dx) + abs(dy)` | JT 331 (CODE 14 @4) is `abs` of one long, checked from the bytes (`link`, `move.l $8(a6),d7`, negate if negative, `rts`). Callers sum two calls. |
| CODE 4 @4 is JT 331 | CODE 4 @4 is JT 144 (inventory). Bytes: wraps a word into 0..511 by `±$200`. The behaviour was described correctly; the entry number was not. |
| The window layout reads the menu-bar height via `_GetMBarHeight` | Trap `$AA2A` is `_GetMainDevice`; GetMBarHeight is not a trap. The inventory’s hand-written trap table mislabelled about 40 traps; names now come from `formats/mac_traps.tsv`. |
| Facing 0 = west, 128 = north | 0 = east (+X), 128 = south (+Y). JT 145 adds `cos[facing]` to X (@78 `D1 94`); JT 147 sets `cos[0] = $400` (@822). The old reading took the sound-pan angle (CODE 4 @3772, `arctan(player − source) − facing`) as “0 = ahead”; it is the bearing + 256. |
| `+0x091C` is a second facing field | By file = live + `$06F4` it is player `+$228`, word 0 of creature runtime slot 1. |
| The timed-effects pulse (CODE 7 @12696) always ends with JT 227 | CODE 7 @13096 skips the Cedar block when `+$144 == 0`; JT 227 runs only on expiry or on rest while armed. |
| What the Cedar Box timer does on expiry is unknown | It calls JT 227 (the clone). `tools/check_claims.py cedar_timer`. |
| Negative weapon damage goes through JT 237 | JT 237 damages the player only. Hits on creatures go through CODE 7 @2536, where a negative amount raises HP. `tools/check_claims.py creature_hit`. |
| Opening a door wakes creatures within 8 cells | JT 245’s callers are the Alien Pipes, JT 242 (draw) and rest. The 8-cell wake is the Pipes’, door or not. |
| Respawn runs only from rest | It also runs on every player step (JT 250 → CODE 7 @14254), except on level 24. |
| STR# 2001 types 8 and 9 are impassable obstacles | Type 8 has no immunities (`+$08 = 0`) and 12000 HP: a killable boss. Type 9 is fully immune. |
| STR# 1000[0] (encumbered) gates movement or pickup | No caller of CODE 3 @3474 passes index 0; it is dead text. Weight is display-only (JT 217). |
| Stepping onto items opens the Search dialog | Stepping takes flagged items silently (CODE 7 @13632); only Search (JT 232) opens DLOG 2002. |
| A “fifth `$1000` bank” exists beside A5 `-$17FA` | The fifth `$1000` allocation **is** `-$17FA`: written by JT 177, filled by JT 179, read only in the CODE 5 @7536 blit (@7698, @7780). |
| JT 143 plays 10710 then 10720 | It plays 10720 (CODE 3 @24604), waits for it to end and 120 ticks, then 10710 (@24676). |
| Damage class 1 flashes the screen ("damage flash type 7") | Type 7 is a view shake (JT 251), not a palette flash. |
| Catalog `+$34` is the JT 237 cause for creature damage | It is the damage class (JT 237's first argument: the flash). The cause (JT 237's fourth argument, kept at player `+$64` for the death message) comes from the projectile (`+$4`, CODE 7 @354) or the attacker's object (@4654), not from `+$34`. |
| Wall texture mapping is affine per column | It is perspective-correct: `u = num / den` per column, both linear in screen x (CODE 5 @5708, set up by @14006). What is screen-linear is the shade band. `tools/check_claims.py wall_texture`. |
| JT 246 runs at level apply only | It runs with 1 on every load (CODE 2 @8546) and with 0 on level 24 when one creature is left after the twelfth wave (CODE 7 @8280). |
| Copy protection runs at startup and quits on failure | Not in this copy: CODE 2 @4292 is a `bra.w`, so the question is never asked. The original `beq.w` asked at most three times (**Copy protection**). |
| `scri` 156 is a stub script | It is the CODE 2 checksum record for the VBL integrity check, which CODE 1 @918 bypasses (**Integrity check**). |
| CODE 1 @940 is a `-$1BCA` branch | It tests `-$1BCC`, inside the bypassed integrity check. |
| The arming code is 2870334 | That is the Bomb Code file’s briefing code. The game accepts only 6580334 (CODE 2 @11598); `scri` 151 explains the change and STR# 1002[10] answers the old code. |
| Every alert goes through JT 289 | The two error alerts, ALRT 128 and 129, are put up by JT 265 itself, and JT 90 and JT 91 (CODE 2 @12260, @12386) call `_Alert` directly for ALRT 2005 and 2006. |
| JT 297 reallocates the view frame after a resize | JT 297 only reads the current port and device. JT 299 (CODE 9 @1172) reallocates the offscreen. |
| JT 178’s table serves a 2D CopyBits snapshot at three sites | It has one caller, CODE 3 @17260, which dims the paused view in place through JT 175. |
| JT 334 is `qsort` | JT 334 is `_cvt` (CODE 14 @134), part of `printf`. `qsort` is JT 337 (CODE 14 @498), the V7 Unix quicksort, not stable. |
| JT 221 is find-parent | It returns a record’s visible inventory row, or −1, the inverse of JT 222: its walker callback (CODE 6 @6962) counts records and skips the children of closed containers. The parent search is CODE 6 @6686. |
| JT 73 draws the Saved Games screen's banner | The Saved Games code clears the draw callback before its filter and `_DialogSelect` (CODE 3 @22122) and restores it after (@22168). JT 73 is the banner of every other dialog and alert that uses the standard filter (**The banner**). Renamed `draw_dialog_banner`. |
| A level change plays sound 10245 twice | It plays once, and only for a teleport (types 2 and 3). The two sites (CODE 2 @8084, @8242) are JT 80's two paths, another level and the same level. |
| Every level change clears the swarm (`+$142`) | Not a change to level 16 or 17 (CODE 2 @7994–@8012), and not a teleport within a level (the same-level path never clears it). |
| Keypad digits go to JT 259 | Main-row digits do. Keypad keys (key codes `$52`–`$5C`) skip JT 259 and go to the code matcher (CODE 3 @14306–@14336). |
| The typed codes are typed as plain letters | The matcher takes only control characters (ctype `$20`, CODE 3 @17450) and adds `$40`: the codes are typed with Control held. |
| JT 187 switches the rest dialog to the true palette | JT 84 calls JT 137(0) but then JT 187(1) once the dialog is shown (CODE 2 @10990), so the rest dialog is on the working palette. |

---

## Credits

Field knowledge used here comes from third-party work. **All parsers
and Kaitai specs in this repo are independently written** and are not
transcriptions of their sources.

| Who | What |
|---|---|
| Loren Petrich | `PIDMapReader.h` / `PID_Level` layout; `.256` resource ident list; `sector_types_sqr` sheet |
| Ben Semmler | Torch 0.9.1 docs: sector types, corpse → `scri`, item-group theory, “duplicate pillar item number crashes” |
| Chuck Gray | Dead Scripts dump; XOR description (counter starts at offset 2, not 4) |
| Alan Earhart | PID Maps folder: Descriptions, Hex reps_notes, heights |
| Alain Roy | Pathways Into Cheating (saved-game editor) DITL/STR# field names; the game’s own credits name him with Jason Jones for the Power Macintosh version |
| Pou Lee, Micah Anderson | item cheat file v3.10 (`ItemCheatFile`): item ids and save offsets, with Gabriele Callari’s elapsed-time offset |
| David Reevely | FAQ / walkthrough (1994): what each level holds |
| W'rkncacnter | AOPID 1.4 (`Shapes.shpA`) used as decoded-art reference only |

---

## Open questions (engine impact, ranked)

Closed: `.256` pixel decoding (CODE 8 @2206); `dpin` 128 as the
save-file initialiser (CODE 2 @9262); `Sector.item` as the object-
table chain head (CODE 5 @17190); live X/Y/facing; the 9,112-byte
block’s role and its start at 30,540; vertical FOV and eye height
(derived, not fitted; both viewports 4:3); the item catalog at A5
`-$14D6` (weight = w3, printed kg = Σw3/28; w4/w6 = container
fill/limit, not rounds; inventory word 3 = next-sibling; save
inventory is the live tree at `+0x0A30`); Think C DATAINIT image
(JT 305, 7592 bytes, mapping `image = 7592 + a5_disp`, proven
by the 14-word Cedar list); item class domain 0 and 2–8; JT 209
inventory line (2008[0] is empty-magazine only; class map is
not class−3); Cedar Box clone (JT 227,
remembered id at player `+$146`; arm/disarm on `+$144`, not
rest-gated); live Progress panel (STR# 2013) and weapon
proficiencies at `+$66` (seven threshold pairs at `-$A2C`); `$217F` (out-of-range s1index; skip);
the L13 maze (generated on every load by JT 164; the stored map is
seed `$B400`’s output); door triggers 130 / 141 / 24 (trigger sectors: Pipes,
gemstone-gated door, level exit via player `+$52` / JT 72 @6106);
CODE 5 @17190 label (per-cell draw dispatcher; billboard extents
@17522–@17650 within it); creature AI (five states CODE 7 @1434; walk
`+$0E`; Manhattan wake (JT 331 is `abs`); no door opening; no kill score /
treasure / drop); the weapon table (15 words, w7 = random flash);
the fire path (JT 8 granularity, autoload on timer expiry, hitscan
including the M-79); the four window rectangles at 640×480; shade
tables (since 3 December 2026 cut from the level palette; see
**Shade table generator**).
Closed 2026-12-01: facing (0 = east, JT 145); the Cedar Box timer’s
expiry (JT 227; `check_claims.py cedar_timer`); negative damage
(heals, CODE 7 @2536; `weapon_damage`, `creature_hit`); use effects
and potions (JT 214); timed hazards (`+$139`..`+$1AE`); trigger
values 7–24 and 140, including cases 18–21 (the `+$142` swarm);
level 24 as a 12-wave arena, JT 246 as the guardian’s immunity
switch, and the Alien Gemstone drop; the Nuclear Device, the
132-hour deadline and the six endings; creature immunity masks
(types 8, 9, 13); wake callers (no wake on doors or gunfire);
respawn on every step; the “fifth bank” (it is `-$17FA`); creature
pathing (JT 16, `check_claims.py creature_path`); corpse
conversations (the `scri` interpreter, JT 21, `scri_interpreter`).
Closed 2026-12-07: t0 / t1 fields (t0 word 2 is always 0 and never
read; see **Saved Games — file layout**); text and dialog rendering
(panel text in font 1 at size 10, `init_panel_record`; the Messages
ring, **Messages window**; the Speak, Examine and Search dialogs, the
About box and every alert, **Dialogs and alerts**); `unknown1` (never
read); the view record’s `+$38`–`+$3F` (unused); the M-16’s
proficiency slot (never written in play); `plant_clut` and resource
128’s chrome run (settled from the code under **Distance shading**);
WDEF 128 (**Layout**); inventory state bits 2–15 (always 0; **State
word**).

Working-state list and methodology: `docs/PID_HANDOFF.md`.
Port mapping: `docs/UNITY_PORT.md`.

Nothing that changes the engine is still open. The last item, the
door-500 clip of September 2026, was settled on 2026-12-12 by running
the game's code. Creatures coming through the half-open door blocked
the player, not the door itself: see **Creature revert** under
**Player movement** (`check_claims.py door_500`). What only play can
confirm is under **Still open** in `docs/PID_HANDOFF.md`.

The catalog, the inventory tree, pickup/drop accumulators, the weapon
table, the fire path, the 640×480 window rectangles, door collision,
door operation, the renderer (projection, shading, floors, door leaf,
weapon overlay), use effects and potions, timed hazards, level 24 and
the endgame are covered, and so is every other game function:
`tools/doc_coverage.py` reports none uncited.

Still open, lower impact. Only play, or the authors, could answer
these:

- Carlos `TypeAddl=200` (no conversation, since Talk needs `< $80`,
  and its own map tile 25; why it exists is open).
- STR# 2001 types 8, 9 and 13 have no name in the game. Placed:
  type 8 on L15 ×1 (HP 12000), type 9 on L19 ×1 (HP 5500), type 13
  on L19 ×6 (HP 240). Their immunity masks are settled (see
  **Catalog fields**); the names are the hint book’s. Not seen in
  game for this project.

Settled in the code, though the code gives no reason. They are kept
here so they are not re-opened:

- `type_addl` 134 and 135 (L15 (8,27), (4,20)) are inert: the
  trigger routine has no case for them, and nothing else reads them.
- 11,372 trailing packed bytes on resource 192, and 11,359 on 191,
  after the declared size. The game never reads them: the decoder
  (CODE 8 @2206) stops at the declared size. Both decode cleanly as
  more of the same RLE (14,806 and 22,356 bytes of pixel-like
  values). Most likely the end of an older packing left in the
  resource.
- The `+$1B8` (440) monster-frequency write (CODE 2 @8710) is settled
  as code: the loop tests each `monster_list` slot but always writes
  slot 0’s frequency. Whether that was meant cannot be known; a port
  should copy it as is.
- Colt .45 (id 47) is **closed as usable content**: no `-$810` (2064)
  row; CODE 7 @18620 would leave a4 = 47 as a pointer, but Use refuses
  to ready the Colt (its only magazine is empty; see **The Colt .45
  bug**). Unusable set dressing; a port should refuse to ready it.
- Class 5’s suffix collides with class 8 on `(on wrist)`.
  Confirmed unreachable in play: no class 5 item is ever seen
  equipped.
- `.256` 195–202 are in no `texture_list`. JT 170 (CODE 4 @6410)
  picks one per level as the floor and ceiling texture, but JT 197
  never draws the textured floor: it clears `d7` at CODE 5 @11222 and
  branches on it at once, so the flat fill always runs (**Floors and
  ceilings**).

---

## Negative results (harvest)

- Demo application resource fork does not contain `STR#` 2018 or 2021.
- `pathways-i-d-11.sit` and the Japanese `.dc42` images are installer
  disks, not a ready-to-parse loose Maps file.
- `Pathways_-_2.0.sit` is patchers, not a standalone v2.0 tree. The
  playable v2.0 tree came from `Pathways_1995.dsk`.

---

## TODO (gaps in the source prompt, not invented)

Nothing open. The view record’s `+$38`–`+$3F` are unused (**View
record fields**); texture 2 is under **Doors**; each crystal’s event
class is the crystal table’s class column (**Damage**); and each STR#
2005 line is given with the code that posts it.
