# How the Pathways Into Darkness format was solved

Phase 0 of this project was data archaeology: take the shipped Macintosh
files, write a parser that matches the bytes, and draw a level that a
player would recognise. That exit criterion is met. This is the record
of how we got there, in the order the facts arrived. The machine-readable
spec is `docs/FORMAT.md` and `formats/pid_level.ksy`.

All parsers here were written from the byte layout. Loren Petrich, Ben
Semmler, Chuck Gray, Alan Earhart, Alain Roy, Pou Lee and Micah Anderson
named the fields; their code is not in this repository.

---

## What we started with

Pathways Into Darkness (Bungie, 1993) never released source. Classic Mac
files have a data fork and a resource fork; both matter. The application
resource fork holds `STR#` string lists, `scri` corpse scripts, one
`dpin` blob, and the usual Mac chrome. Level geometry lives in a sibling
file named `Maps` that has **no** resource map — it is a raw data fork.

The working copy is v2.0 from `Pathways_1995.dsk`. Demo, v1.1 installer
floppies, and the Japanese disks were harvested for comparison. Fan
notes from the Pathways extras CD (Petrich’s `PIDMapReader.h`, Semmler’s
Torch docs, Gray’s Dead Scripts, Earhart’s Descriptions / height list,
Lee and Anderson’s ItemCheatFile) were read as hypotheses and then checked against
bytes. Aleph One / Marathon formats were not used; they are not
compatible.

---

## Harvest (2026-09-01)

Windows, `unar`, and a small HFS reader (`tools/extract_hfs.py`) pulled
the disk images apart. Resource forks survived as raw `.rsrc` maps or
AppleDouble sidecars. `tools/rsrc.py` lists both.

Playable trees on disk:

- Demo: loose Maps (50502 bytes) + app / Shapes / Sounds.
- v2.0: Maps (420850 bytes) + app (`vers` 1 = v2.0).

`STR#` 2018 in the full app is the published 28-name list. The demo
lacks 2018 and 2021. Demo Maps is three records; v2.0 is twenty-five.

---

## The 16834-byte stride

Level names sit in the Maps data fork at `i * 0x41C2`. 0x41C2 is 16834.
v2.0 is exactly 25 × 16834; the demo is exactly 3 × 16834. That is the
record size. It was not invented from Petrich — the names land on that
period and the file sizes divide evenly.

Each record opens with a Pascal name in a 128-byte slot. Unused tail
bytes are leftover text (record 0 still has `o Darkness…`). `STR#` 2018
and the Maps names disagree on a few spellings (`Feel The Power` vs
`Feel the Power`; a missing ellipsis here and there). Interior of the
record was still unknown.

---

## Reading other people’s notes, then checking them

Petrich’s `PID_Level` is a 450-byte header plus 1024 sectors of 16
bytes. Semmler’s Torch docs name the sector types (Void, Normal, Door,
ChangeLevel, DoorTrigger, SecretDoor, Corpse, Pillar, OtherTrigger,
Save) and say a corpse’s additional info is a global index into `scri`.
Gray published the Dead Scripts dump and an XOR description that was
off by two bytes.

The first 2048 hex of Maps showed one Pascal name at offset 0, then the
rest of the 128-byte slot. Height in metres × 10 sits at 0x84 and
matches Earhart’s list on all 25 records (level 24 is −32768). An
earlier hex reading that put a different field at 0x84 was a misaligned
line, not a field swap.

`formats/pid_level.ksy` and `tools/pid_level.py` were written from that
layout. Zero wall-type or sector-type violations in 25 × 1024 sectors.
Petrich’s `sector_types_sqr` sheet matches 100% at origin 16, 4 pixels
per sector, pitch 144.

---

## What a sector actually is

Sixteen bytes: six `(type, texture)` wall slots, an `i16be` Item, an
`u8` type, an `u8` type_addl.

The six wall slots are **not** six barriers. Slots 0 and 1 are the
north (−Y) and west (−X) edges. Slots 2–5 are decorative corners.
South and east faces belong to the neighbouring sector. Only `Wall`
(32) and `Wall_FancyCorners` (33) on those two edges isolate regions.
Short walls (64 / 96 / 128) sit on the same edges and do not change
reachability on any of the 25 levels. `CutoffCorner` (160) lives only
on corners.

Sector index is row-major, `i = y*32 + x`, x right, y down. Ground
Floor under that rule is a T with the stem south, matching the
published map. Transpose (`i = x*32 + y`) lays the T on its side and
is wrong.

`Sector.Item` is a per-level instance id, unique within each record,
range 0..399 globally, shared across sector types. It is the head of
a chain into the 500-entry object table at world-state `+$03D8`
(CODE 5 @17190). It is not a catalog index and not a dpin row.

---

## Dead ends that looked promising

Several early readings failed cleanly and stayed failed.

**`dpin` as a directory.** The first four bytes look like `0x000c0b3c`
as a u32, which exceeds the resource. They are `u16be 12, 2876`.
409 × 564 divides the file and scores almost nothing on a stride scan;
the blockmap is diagonal. Treating the payload as 2,876 rows of 80 was
a failed model. `dpin` is the save-file initialiser: a 2,876-byte
header plus 25 × 9,112-byte world-state blocks (CODE 2 @9262). Closed.

**`scri 128+N` as level N.** No level-name bytes appear in any `scri`.
Gray and Semmler both call these corpse-dialogue scripts. The working
map is `scri_id = 128 + Sector.TypeAddl` on a Type 6 sector. TypeAddl
values are globally unique: `{0..27}` plus one `200` (Carlos). Dead
Scripts headings skip 129 and 135; both resources exist and decrypt to
real dialogue (Lock&Load’s Cold Guy, Ascension’s Joachim).

**`clut` 256 as the game palette.** It is the 1993 Bungie copyright
notice stored under type `'clut'`. The real palettes are `clut`
128–135, eight 15-colour Mac tables.

**The 25 save blocks at 39,392 as templates.** That filing is
void. The blocks **are** live world state. Only the offset was
wrong: homes start at **30,540**, stride 9,112, indices 0–24. A
second name adding 9,112 bytes is per-save file growth, not
evidence that the 25 homes are immutable. Pickup flag bits on the
player island (`0x0840` / `0x0864`) exist in addition to the
block `FSWrite`, not instead of it.

**The 2,876-byte player stride as unproven.** Confirmed. Record
`k` is at `k*2876`. Bytes `[0, 1780)` of the file are a separate
name and level table read into A5 `-$1ADC`; they overlap record 0
on disk but are not part of it. The live island begins at
`k*2876 + 0x06F4`. 2,876 is the player-record stride; 9,112 is
per-save file growth. They are unrelated.

---

## Corpse talk

Gray’s XOR starts at the wrong offset. Skip the first two bytes (they
are an unencrypted `u16be` length equal to the resource size), then
XOR the rest with `00 01 02 …` wrapping at 256. After that transform,
scri 128 contains the plaintext `Who are you?  Am I dead?`.

Stubs 156 and 157 are 14 bytes and do not share a prefix with the
bodies. The published “Mumble, mumble…” line is not in 156.

---

## Shapes: enough to know we cannot paint them yet

v2.0 `Shapes.rsrc` holds 50 `.256` resources. Most have a 7-byte
header and a four-word offset table at byte 7 into a *decompressed*
buffer whose size is `u32@0`. Floor and ceiling resources 195–202 all
store 33144 and share one offset pattern that looks like two 128×128
8-bit images plus headers.

Each resource carries **its own** colour table. Index spaces overlap
because resources reuse slots. There is no master 256-colour union.

The pixel encoding is still unknown. PackBits, high-bit RLE, 0x90 RLE,
per-row resets, and several discriminator-aware schemes miss 33144 or
leave kilobytes unread. A raw dump from packed offset 258 is a
recognisable mottled gray and is the current viewer stand-in, not the
codec. This is the item that blocks textured rendering.

`texture_list` in the map header (eight i16be) encodes a `.256` id in
the low 12 bits plus 128 and a variation 0–3 in the high nibble. Slot
0 is always walls (192 / 193 / 194). No slot maps to floor/ceiling
resources 195–202. How a level picks its floor and ceiling is unknown.

---

## Saves, briefly

One real `Saved Games` file is 267452 bytes with a single Pascal name.
Two named games live in one file (276564). ItemCheat’s v1.1 offsets
for X / Y / level do not apply. Live X / Y are 10-bit fixed point at
`+0x074A` / `+0x074E`; the integer words at `+0x090C` / `+0x0918` /
`+0x091A` are inert display mirrors (confirmed in game). Inventory is
8-byte records `(id, state, qty, catalog)` starting at `+0x0A00`.
Catalog numbers are a lazy free-list, not an index into another table.

The 32×32 explored-bitmap for Ground Floor sits in a 260-byte header
near the end of the file (156 tiles in the captured save, including
the save rune at (6,2)).

---

## Drawing Ground Floor, then walking it

`tools/level_viewer.py` and later `round17_walls.py` /
`round18_walls.py` draw a 32×32 grid: Void black, Normal tan, thick
lines on edges 0/1, corners as marks. Ground Floor is the published T.
That is Phase 0’s exit picture.

A flood from the southmost non-Void tile reaches **214 / 214** Ground
Floor sectors. All four saves and all four ladders are on that
component. The side wings open through doors. The fan map that omits
those wings is incomplete, not evidence of sealed content.

The same southmost-start rule on later levels is wrong. Levels 7–15
are entered by ladder and have no southern door. A union flood from
every Type 3 and Type 9 still left large sealed regions on those
floors. Short walls were not the cause (variant A = only 32/33 block;
variant B = also 64/96/128; both match, Ground Floor stays 214/214).

---

## Doors start closed

PID does not open a door by walking into it. A Type 4 `DoorTrigger`
sector does, and `TypeAddl` selects the action: 129 open neighbour,
131 silver, 132 gold, 141 flag, 130 Alien Pipes, 6/7 chain, 128 close.
Every `OpenNgbr*` trigger on the 25 levels is 4-adjacent to exactly
one Type 2 door. Opening that door (ignore 32/33 when stepping onto or
off it) and re-flooding to a fixed point grows L11, L12 and L14. It
does not move L7, L8 or L15: those Type 2 tiles sit in already-open
corridors. L9, L10 and L13 have zero Type 2 and zero Type 4.

Silver and gold keys are real progression gates (Welcome, Tasty
Primate; Beware of Low-Flying Nightmares). From the start set they do
not unlock extra *tiles* — the keyed doors we can reach are the
no-op corridor case, and the ones that would matter sit on the sealed
side.

---

## Arrival coordinates live in the other level

`PID_LevelChange` is `{ i16 Type; i16 Level; i16 x; i16 y }`. Petrich
annotates x,y as “the coordinates of the sector to go to.” Semmler:
“The coordinates are where the player is dropped in the level.” A
level’s own Type 3 sectors are **departures**. Arrival tiles for
level N are every live `LevelChangeList` entry, in *any* of the 25
records, whose destination Level is N.

Unused slots are `Type=-1, Level=0, x=0, y=0` (368 of them). A few
Type=-1 slots hold leftover coordinates and are skipped. Live entries
are Type 0–3 with a dest level 0–24 and x,y on the 32-grid (118).
Type 4 is undocumented and appears as a But Wait → Ground Floor
pointer.

Seeding from own Type 3s is why The Labyrinth’s four corners looked
boxed under the old rule: they are exits, not entries. The real drops
are (16,17) (void in the stored template — L12 / L14 / L15) and
(16,18) (walkable, from L16). Descriptions says the Labyrinth reforms
every visit. The stored geometry is a template, not the walkable
floor. Under the real movement rule (type 32 blocks; type 33 is
draw-only) that template is one 525-tile component — the earlier
“202, corners boxed” count treated 33 as solid and is dropped.

The transition graph agrees with Descriptions on the famous
connections: Lock&Load’s two ladders, They May Be Slow’s west/east
teleporters, the Labyrinth’s four corners, Happy Happy’s west/east
ladders and its north/south traps. Happy Happy’s traps both
SecretDownward-drop at L20 (2,2), a void-isolated 3×3 with Items
210–218 and no exit. That “sealed” region is working as designed.

Level 24 (Ok, Who Else Wants Some?) is not a floor plan. Petrich’s
sector-type sheet draws a 1993 / snail credit graphic in that cell.
Arrival is (14,19) from L23, a 33-tile hub among 34 void-separated
islands. Treat it as special.

One-way transitions are teleporters or traps. Bidirectional pairs are
ladders.

---

## L9 and L10 were never sealed

Under the wrong collider (type 33 blocks) two crystal-theme levels
looked almost entirely boxed: L9 12 / 415, L10 4 / 574. Both have
empty DoorLists, no Type 2, no Type 4, no Type 5, no Type 8. Arrival
tiles looked like one-tile closets.

`SwitchableWallCorner` (type 1) is not the answer. It appears 4507
times in the whole file, **all on L13**. Petrich (“everywhere in The
Labyrinth”) and Semmler (“used on The Labyrinth to change the
direction of walls”) are right about the clustering and wrong as an
L9/L10 theory. L9 and L10 have zero type-1 walls.

Every frontier edge of those closets is type 33, texture **127**.
Texture 127 is the dominant type-33 face on 7–15 (581 on L9, 499 on
L10). It is not a holographic marker. Treating every 127 wall as
passable also opens L7, so that shortcut is wrong.

The known walk-through walls in this game are Type 5 `SecretDoor`
sectors. Descriptions marks them as “False Wall” on They May Be Slow,
…But They’re Hungry, Evil Undead Phantasms, and Happy Happy. The
Guide’s line for the Blue Crystal on L3 is “Walk through the wall.”
L9 and L10 have no Type 5.

The actual fix is the movement rule: **type 32 blocks; type 33 is a
drawn face.** No level mixes the two. Levels 7–15 are the crystal
wall theme (`.256` 194) and store only 33. Under `{32}` L9 is
415 / 415 and L10 is 574 / 574. The “sealed content” reading is
disproven.

---

## Crystals do not open those walls

The item table has Yellow (Talk, 0x40), Blue (Freeze, 0x41), Orange
(Burn, 0x42), Mottled / Purple (0x44), Green (0x45), Black (0x46).
Descriptions places them here:

| Crystal | Level | Before L9 / L10? |
|---|---|---|
| Yellow | L1 Never Stop Firing | Yes, if you take the upper path first |
| Blue | L3 They May Be Slow | Yes |
| Orange | L7 Wrong Way! | Yes, on the recommended route |
| Violet | L13 The Labyrinth | After |
| Green | L17 Watch Your Step | After |
| Black | L23 Where Only Fools Dare Tread | After |

L10 is on Ground Floor’s south-east ladder. A player can walk there
with no crystal at all.

The harvested `docs_web` tree does not contain files named
`BasicSurvivalGuide_1_1.txt` or `Walkthrough.txt`. The same text
lives in Pathways Guide v1.1 and in `ItemCheatFile_3_10.txt`:

- Feel the Power — “Problem(s): None / Solution(s): None.” SW ladder
  up to Ground Floor, NW down to A Plague of Demons.
- We Can See in the Dark — “Problem(s): Frenzy rats / Solution(s):
  turn off flashlight.” SW up to Welcome, Tasty Primate; NE down to
  Happy Happy.

Neither walkthrough mentions a sealed wall, a crystal discharge, or a
hidden passage on those floors. They treat both as ordinary
traversable maps.

Decrypted `scri` agrees. L9’s corpse (scri 138, Light Phobic) is
about winged rats and a flashlight: “Get that light away from me!”
L10’s corpse (scri 139, Walter) is about gold ingots and invisible
demons on the level below. The only “walked through the opposite
wall” line is scri 131, on L3 next to the Blue Crystal’s Type 5
secret door — a different mechanic, already identified.

Nothing needed to open those walls. Type 33 was never a collider.
Crystals are talk / freeze / burn / lightning / quake / stone. L10
is on Ground Floor’s south-east ladder; a player can walk there with
no crystal at all.

---

## Phase 0 result table

Movement `{32}`. Reachable = arrivals from other levels’ `LevelChangeList`
plus Type 9, then door-trigger fixed-point. Components counted on
non-Void tiles. Extra components are Type 5 closets (L3/L4), designed
traps / void islands, or the L24 credit graphic — not shattered type-33
walls. Ground Floor 214/214 is Earhart’s T (stem south, bar x=4–28).

| Lv | Name | Non-void | Reach | Comp | Item | Corpse | Trigger |
|---|---|---|---|---|---|---|---|
| 0 | Ground Floor | 214 | 214 | 1 | 116 | 1 | 3 |
| 1 | Never Stop Firing | 478 | 478 | 1 | 175 | 0 | 7 |
| 2 | Lock&Load | 500 | 500 | 1 | 228 | 2 | 19 |
| 3 | They May Be Slow… | 456 | 449 | 8 | 215 | 2 | 0 |
| 4 | …But They’re Hungry | 504 | 503 | 4 | 240 | 1 | 2 |
| 5 | Evil Undead Phantasms Must Die! | 563 | 563 | 2 | 159 | 1 | 0 |
| 6 | Ascension | 195 | 195 | 1 | 109 | 1 | 17 |
| 7 | Wrong Way! | 515 | 515 | 1 | 313 | 1 | 29 |
| 8 | Welcome, Tasty Primate | 459 | 459 | 1 | 316 | 1 | 2 |
| 9 | We Can See In The Dark… Can You? | 415 | 415 | 1 | 289 | 1 | 0 |
| 10 | Feel the Power | 574 | 574 | 1 | 350 | 1 | 0 |
| 11 | A Plague of Demons | 537 | 537 | 1 | 330 | 1 | 10 |
| 12 | Beware of Low-Flying Nightmares | 521 | 521 | 1 | 314 | 1 | 16 |
| 13 | The Labyrinth | 525 | 525 | 1 | 294 | 0 | 0 |
| 14 | Happy Happy, Carnage Carnage | 446 | 446 | 1 | 275 | 5 | 8 |
| 15 | Need a Light? | 505 | 505 | 1 | 300 | 5 | 17 |
| 16 | Lasciate Ogne Speranza, Voi Ch’Intrate | 472 | 472 | 1 | 296 | 0 | 4 |
| 17 | Watch Your Step | 496 | 496 | 1 | 247 | 1 | 52 |
| 18 | I’d Rather Be Surfing | 521 | 521 | 1 | 240 | 1 | 8 |
| 19 | Warning: Earthquake Zone | 172 | 172 | 1 | 138 | 1 | 31 |
| 20 | Don’t Get Poisoned! | 437 | 437 | 5 | 187 | 0 | 0 |
| 21 | Please Excuse Our Dust | 529 | 529 | 4 | 207 | 0 | 0 |
| 22 | But Wait!— That’s Not All! | 496 | 496 | 2 | 255 | 0 | 16 |
| 23 | Where Only Fools Dare Tread | 519 | 519 | 5 | 258 | 2 | 0 |
| 24 | Ok, Who Else Wants Some? | 181 | 33 | 34 | 15 | 0 | 0 |

## What Phase 0 ships

- `docs/FORMAT.md` — standalone spec: Maps layout and enums, the
  two-edge / four-corner sector model, arrival semantics, `scri`
  encryption, corpse mapping, save island, `.256` decompression
  and per-tile layout, per-resource colour tables, Disproven,
  Open questions, credits.
- `formats/pid_level.ksy` — compiles with kaitai-struct-compiler 0.11
  to Python (`tools/generated/pid_maps.py`) and C#
  (`tools/generated/PidMaps.cs`, namespace `Pid.Formats`). The
  generated Python matches `tools/pid_level.py` on all 25 v2.0
  records.
- `tools/export_level.py` — Unity import JSON: 32×32 sectors (type,
  item, type_addl), per-wall `blocks_movement` from `{32}`, doors,
  source/dest level changes, monsters, resolved `.256` ids, arrivals
  into each level, `transition_graph.json` (118 edges),
  `corpses.json` (scri 128+TypeAddl + decrypted dialogue).
- `reference/levels/L00.png` … `L24.png` — final `{32}` renders.
  Ground Floor 214/214 matches Earhart’s T.
- `reference/sounds/snd_*.wav` — all 86 `'snd '` resources.

Phase 0 is closed. Phase 1 can import a level. The `.256` decoder is
no longer the block on textured walls (see below). The Labyrinth
still waits on its load-time generator.

---

## `.256` was a stream of opcodes (2026-09-03)

The “Shapes: enough to know we cannot paint them yet” section above
is the state at Phase 0 close. Four more rounds of statistical
modelling of the packed bytes all failed: PackBits (0/50 exact,
49/50 truncated, identical failure from three start offsets); five
literal-default RLE variants keyed on the high bit (0/50 exact);
“a byte already present in the colour table is a literal” (189
distinct out-of-range values, 0–255); and “sections 1–3 are stored
uncompressed” (compressed-looking bytes begin before v1). Nearest-
neighbour Hamming distance was actively misleading on this format:
it ranked sparse blocks as nearest to everything and produced a
false match against a resource nobody had visited. That trap is
general, not specific to `.256`.

The answer did not come from the packed bytes. The type literal
`2E 32 35 36` sits in CODE 5. Following it to `GetResource`,
resolving the jump-table entry, and reading the 88-byte routine at
CODE 8 offset 2206 gave a two-opcode loop: `b < 0x80` is a run of
length `b+3`, else a literal of length `b-0x7F`. It emits exactly
the declared size on 50/50. The lesson is explicit: the packed
bytes were a stream of opcodes, so every model that treated a
fixed prefix as a header was fitting structure to data that had
none. The 23-byte packed header, the format tag at packed offset
4, colour-table strides 5/7/8, “raw tables at packed offset 29”,
the RAWEND boundary, and the four “malformed directories”
(161/162/167/189) were one artifact — the first literal run of
that stream.

Decompressed space then fell out: an 18-byte header, s0 colour
tables (ColorSpec stride 8, first index 3), s1 32-byte records
counted by `tile_count`, s2 16-byte geometry records counted by
`(v3-v2)/16`, s3 pixels. Index 2 is transparent. `s1.u16[0]` is a
class tag: 1–5 walls (`offset, HEIGHT, WIDTH`, row-major), 6
everything else (`offset, WIDTH, HEIGHT`, row-major). Geometry is
not in s1. Padding is `align4(w×h)` between tiles, 50/50.

Rendered content identified art that published fan sprite rips do
not contain — 128 (HUD and inventory), 187 and 191 (title
landscape and chrome logo), 190 (automap glyphs and compass).
That is consistent with those rips having been captured from
gameplay rather than extracted from the file.

What remains is selection, not pixels: which of 192’s descending
tiles the engine draws for a given wall; how floors and ceilings
(195–202) are chosen, since no `texture_list` slot names them;
and whether s1 `i16[4]` / `i16[5]` / `i16[6]` are world-space
size and a draw origin.

---

## The same method, one more time (2026-09-03, later)

The `.256` decoder was the first time this project stopped
modelling bytes and read the instruction stream. That same
sequence — type literal, jump table, linear disassembly — then
answered the descriptor, the object table, and the 9,112-byte
save block.

The `.256` type literal `2E 32 35 36` sits in CODE 5. Following
it to `GetResource` and through the jump table landed on CODE 8
@2206. Four rounds of statistical modelling of the packed stream
had failed (PackBits; five high-bit RLE variants; “a colour-table
byte is a literal”; “sections 1–3 are stored uncompressed”).
Hamming nearest-neighbour ranked sparse blocks as nearest to
everything. The disassembly answered the codec in two rounds:
the 88-byte loop, then the decompressed header.

The jump table had to be resolved first. CODE 0 holds 355 entries
of 8 bytes from offset 16, base `A5+0x20`. The table’s segment
field is +4 versus every segment header; trusting the headers
mis-targets every JSR. The binary also contains 68020
instructions (`EXTB.L`, `MULU.L`, scaled index extensions). A
68000 decoder silently wrecks those sites.

From the same cache the loader fills, CODE 5 @1618 unpacks a
16-bit wall word: bits 0–6 s1 index, 7–12 selector, 13–15 tag.
A `PID_Sector` `{u8 wall_type, u8 texture}` pair is that word,
not two independent bytes. Tag 0 is never drawn. Pillars never
enter @1618. They enter @12052 when `(type & 0x0F) != 0`, call
@17190, and reach the sibling unpacker @1454. `Sector.item` is
the index: `rec = [-$1A86(A5)] + $03D8 + item*16`.

`-$1A86(A5)` is a 9,112-byte buffer (`NewPtr $2398` at CODE 4
@1466, JT 152). CODE 2 @10066 `SetFPos` to `index*9112 + 30540`
then `FSRead`; @10174 is the matching `FSWrite`. The 25 home
blocks start at file offset **30,540**. An earlier window at
39,392 was 8,852 bytes late — the live-state claim was right,
the offset was not. The object table is 500 × 16 bytes at
+0x03D8: X/Y as 10-bit fixed point with a `$200` centre, a
packed descriptor, flags, unused `+0x0C` (zero on 27,904 live
objects), and a next-index link (`$FFFE` free, `$FFFF` end).
JT 157/159/158/164 insert, update, free, and wipe.

`dpin` 128 is the save-file initialiser. CODE 2 @9262
`GetResource`s it, `HLock`s, writes 28,760 + 2,876 @ position 8
+ 227,800 from offset 2,876, and `ReleaseResource`s. The handle
is never stored. Semmler’s item-template guess, and this
project’s long “purpose unknown”, are closed.

The lesson is the same as `.256` and is now load-bearing:
several long-standing open items were data questions only in
appearance. They were code questions. Static analysis of Maps,
saves, and `dpin` could not have closed them, because the
answers are displacements, trap numbers, and bit fields in the
68020 stream. Four modelling rounds on `.256` produced
confidence and nothing else. Reading CODE 8 @2206 produced the
decoder.

The 100% `Sector.item` position miss was the tool using
`(raw − $200) >> 10`. With `raw >> 10`, all 5,866 map refs on
the 25 home blocks resolve directly (zero failures) on all four
unique saves. Homes 0–24 are byte-identical to `dpin` 128 at
`2,876 + N*9,112`. That — not a clock — is why the captured
saves are a pristine corpus.

Still open after this pass: the `$217F` anomaly; what CODE 5
@17190 uses as an object’s vertical extents; the four smaller
tables inside the 9,112-byte block; the L13 maze generator.

---

## The vertical constants, and the inventory (2026-09-05)

The rest of this arc is the same method applied past the
object table.

`.256` was solved by disassembly after four statistical models
failed. The descriptor format (CODE 5 @1618 / @1454) and the
object table (CODE 5 @17190, world block `+$03D8`) came next.
World state is the 9,112-byte block at file offset 30,540, not
a template bank at 39,392. `dpin` 128 is that save file’s
initial image: 2,876-byte header plus 25 blocks.

`+0x074A` had been decoded correctly from the first save pass
and labelled wrongly for months. It is live X, 10-bit fixed
point, not a game clock. The derived “113–119 seconds into
play” is void. Confirmed in game: editing it teleports,
including into a wall — the load path applies it without
validation. CODE 2 @8546 builds X and Y at @8762–8788 with
`LSL.L #10` then `ADD.L #$200` and copies eight bytes to
player+0x56 at @8830. `+0x074E` is Y. `+0x0752` is facing on a
512-unit circle (CODE 4 @1028 returns 0..511; CODE 4 @4 / JT
144 wraps by `±$200` [corrected 2026-12-01: was JT 331]; 0 = west, 128 = north, 256 = east, 384 =
south). Writing `+0x0748` together with those two longs warps
level: a save written for level 7 arrived on a crystal-walled
floor populated with ghouls (in-game test).

Proven inert in game: `+0x090C` (level), `+0x0918` / `+0x091A`
(integer X/Y), and file `0x06C2` (CODE 2 @8436 writes it FROM
`-$1AD8` — a sink). `+0x091C` was written up as confirmed inert
without ever being tested; it holds 0, 1, 2, 12 across the nine
records and is UNTESTED.

Vertical geometry was measured from screenshots three times and
got 1,080 raw units for wall height. One disassembly got the
constants exactly. CODE 3 @13656 stores −614 and @13664 stores
+409 on the view record at A5 `-$1542`. Wall height is 1,023 —
one short of a sector; 614 + 410 would be 1,024. The eye sits
at 614/1023 ≈ 60% of wall height, not half. Vertical FOV is
fixed at `2*atan(0.6)` = 61.9275° (CODE 5 @9856,
`view+$1C = trunc(5*H/6)`). Horizontal is `2*atan(0.8)` =
77.3196° (CODE 5 @9806, 5/8). The tangent ratio is 4/3.
`height10` at level `+0x084` is the HUD depth readout (CODE 3
@8762, `DIVS.W #10`, `_DrawString`), not the world’s vertical
scale. The player has no stored Z.

The 68020 function inventory is at
`reference/docs/code/inventory/`: 771 functions, 355
jump-table entries, 46,024 instructions, 13 unknowns, 2,249
call-graph edges, 232 A5 globals. Trap counts match an
independent scan on all 17 CODE resources. CODE 11 and CODE 15
are C runtime (`_doprnt`, `ZEROBUFFER`, `DATAINIT`) and contain
no game logic.

Two methodological traps are worth keeping. Nearest-neighbour
Hamming distance ranks sparse blocks as nearest to everything;
that produced a false `.256` match against a resource nobody
had visited. And a field can be decoded correctly and labelled
wrongly for months, as `+0x074A` was.

The recurring lesson is now load-bearing: several long-standing
open items looked like data questions and were code questions.
Static analysis of Maps, saves, and `dpin` could not have
closed them. The answers were displacements, trap numbers, and
immediates in the 68020 stream.

The behavioural layer — combat, monster AI, most item effects,
door triggers — is still unread. The catalog, the inventory
tree, and the fire → magazine path are not.
**[later:]** the fire path (CODE 7 @16404), damage switch
(@17570), hitscan, RoF timer, and the four `_NewCWindow` panels
are now in `docs/FORMAT.md`. **[later:]** creature AI (state
@1434, detection, pathing, attack, death, L13/L24 spawn) is in
`docs/FORMAT.md` **Creature AI**. Most item effects remain open.
It is searchable:
225 functions have zero traps and exceed 100 bytes; 89 A5
globals are written in exactly one place.

---

## Two fields equal is not a name (2026-09-05)

The item catalog at A5 `-$14D6` is 71 × 16 bytes, installed by
Think C `_DATAINIT` (JT 305, CODE 11 @4) from a packed block in
CODE 11. JT 217 formats STR# 2016 (`Total Weight: %3.2f kg.`)
from a sum of catalog w3 divided by 28 (`MOVEQ #$1C`, `_FP68K`
`$0006`). That is the weight field. w5 is a different
accumulator: pickup adds it to player `+$0C`, drop subtracts it.
w4 and w6 are the per-item fill and the container limit in
CODE 6 @508 / @616.

A previous pass named w4 and w6 “magazine capacity” and “weapon
capacity” because every weapon/magazine pair held the same
number. Two fields being equal shows they hold the same *kind*
of quantity. It does not identify the quantity. The pairing was
written up as a clean cross-check when nothing had been checked
against the running game. A Walther magazine holds eight rounds
(UI, saves, `dpin` t2: max 8, 155/180 authored as 8). Catalog
w4 for that id is 10. The M-79 is single-shot and its w6 is 5.
The live round count is the instance record’s +$4, authored per
world item and copied on pickup. Fire decrements player `+$19A`
and then the magazine’s +$4; JT 257 sets `+$19A` to 1 on ready.
**[later:]** `+$19A` is the rate-of-fire timer in ticks, not
ammo. The decrement is the magazine **child’s word 2** (that
record’s +$4) at CODE 7 @16730, reached as `+$198` → weapon →
word 2 child slot. JT 257 still sets `+$19A` = 1 on ready.

The error survived because the numbers looked plausible (10
rounds in a Walther, 5 in a grenade launcher) and no independent
observation was sought until the game contradicted them. The
inventory’s fourth word was the same class of mistake: small
integers in a hole-filled array were named “catalog instance
ids” when CODE 6 @5838 uses them as next-sibling slots. Equality
and plausibility are not a code site.

File `+0x0A00` was the same class of leftover: an earlier brief
called player `+$30C` the live inventory, so the save editor
parsed 48 bytes of zeros as six Maps and concluded the
serialised form used different slot numbers. The I/O blob is a
raw dump. Inventory is at `+$33C` = file `+0x0A30`. The tree
is coherent there; it is not a second format.

STR# 2013 formats player `+$0A` / `+$0C` as “scored %d of %d
points and recovered $%d.%d%s in treasure.” That is a recap
drawn into a GrafPort (CODE 3 @8762 `_TETextBox`), not a live
HUD. Calling it a score system overstated what the call sites
show.
**[later:]** it *is* the live Progress panel on the Player
window (Health / Power / Progress / Weapon Proficiencies), not
an end-of-game recap. The Cedar Box’s class-0 Use path is a no-op stub; calling
it a puzzle container overstated the insert gate.

---

## The catalog was already in the A5 image (2026-09-10)

The item catalog was assumed to need an emulator dump: seventy-one
records of initialised globals, compressed by a Think C runtime
nobody had read because CODE 11 was labelled “no game logic” and
skipped. The location was already in the notes — A5 `-$14D6`,
installed by JT 305 — but the bytes had never been expanded.

The expander was read from CODE 11 at file offset 4 (68020) and
reimplemented in `tools/expand_datainit.py` from those
instructions, not from MPW `%_DATAINIT` docs and not from the
`.256` RLE. The packed stream is 4447 bytes at CODE 11 +454; it
terminates on its own and emits 7592 bytes, matching CODE 0’s
below-A5 size. Mapping is `image_offset = 7592 + a5_displacement`.

The mapping was proven by prediction: the fourteen-value Cedar
Box admit list at A5 `-$1066` was known before the image was
cut, and the expanded bytes at image +3394 were exactly
`2, 45, 46, 51, 52, 53, 54, 55, 56, 57, 58, 59, 60, 61`.

Three values withheld from the extraction prompt as a blind
test all matched: the proficiency thresholds at `-$A2C`
(indices 0–6), the sum of catalog w2 across 71 rows (44), and
the identity of item id 9 (Red Velvet Bag, w3 = 2).

The first pass at JT 209 (CODE 6 +106) omitted eight bytes
between the `and.w $2(a3), d0` and the `bne` — the
compare-to-1 idiom — and annotated that branch backwards as a
result. A second pass printed every offset. Cost of an
incomplete listing: one extra round, and a published suffix
rule that had the empty-magazine string as a general default
and the sense of state bit 0 flipped.

---

## Reading the fire routine, and two shade-table bugs (2026-09-12)

The fire rate was chased three times by feel before anyone read
the routine. Reading CODE 7 @16404 to @17100 settled every
question in one pass: the table at A5 `-$810` is five records
of fifteen words; w7 is a random muzzle-flash flag, not
semi-versus-automatic; w13 is both the frame count and the
mirror offset because the mirrored tiles sit next to the
unmirrored ones; the poll is coarse (JT 8 returns 0 under two
ticks) but the timer counts down at the full rate; reload
happens when that timer expires, not when you fire; a new
burst overwrites the rounds just counted with w9; damage is
`base + (rank - cells) * base / 5` with no roll; player shots
including the M-79 are hitscan.

The overlay is tag 6, resource `128 + w2`, drawn bottom centre
of a 384×288 view. Index 0 is padding and must be discarded;
index 2 is the artwork’s transparent colour. The tile lift is
not used on the gun.

The two shade-table bugs were found by comparing a resolved
tile against a known-good render and matching on pixel counts,
which are unique per colour and therefore unambiguous.
`plant_clut` overwrote `unique[106..120]` without advancing its
index and erased resource 128’s blue chrome; `force_nonzero`
remapped later whites to 238 238 238. Both are fixed in
`build_own_lut_arrays`. All 216 tables were re-emitted from
each resource’s own ColorSpecs; 210 changed. The tables were
never level-dependent — the merge made them look that way.

The four window rectangles had been transposed. `_SetRect` is
Pascal order, so a long’s high word is the bottom. At 640×480
the view is 384×288 at (4, 23), and the composition closes
exactly.

---

## Dated log (compressed)

The experiments that produced the paragraphs above, in the order they
were run. Reports live under `reference/docs/`.

- **2026-09-01** — Toolchain, harvest, `STR#` decode, Maps stride,
  dpin / scri first pass, Petrich / Semmler / Gray read, first
  parser, sheet compare, clut 256 identified as copyright, corpse
  TypeAddl global, Item ≠ dpin group.
- **2026-09-01 (later)** — `.256` offset table at byte 7, per-resource
  palettes, PackBits and friends fail, raw-from-258 viewer.
- **2026-09-01 / 02** — Saves: templates vs player island, 8-byte
  inventory, flag bits. `+0x0750` later identified as the low 16
  bits of live Y. `+0x0752` still unidentified. 2876 is the I/O
  blob, not a fully parsed struct. `+0x074A` was labelled a clock
  from this pass; that label is void.
- **2026-09-02 r17** — Row-major confirmed. Ground Floor 214/214.
- **2026-09-02 r18** — Corners are not walls. Short walls do not seal.
- **2026-09-02 r19** — DoorTrigger adj4 fixed-point. L11/L12/L14 grow.
  L9/L10/L13 have no doors.
- **2026-09-02 r20** — Arrivals from source `LevelChangeList`. L13
  4→202. L20 trap identified. L24 marked special.
- **2026-09-02 r21** — Type-1 is Labyrinth-only. L9/L10 frontier is
  ordinary type-33 / tex-127. Crystals and walkthroughs do not open
  those walls. Phase 0 deliverables written.
- **2026-09-02 r22** — Brute-forced all 30 WallList edge pairs.
  Slots 0 and 1 are the only slots that ever hold type 32/33.
  Slots 2–5 are corners (CutoffCorner only). `(0,1)` is the only
  assignment that passes GF 214/214, the T shape, L13 centre, and
  L3/L4 secret-closet gates. `(1,0)` breaks Ground Floor. Opening
  L9/L10 by using corner slots as edges also opens hidden Type 5
  closets — those pairs are “no walls,” not a correct layout.
  The L9/L10 mechanic is elsewhere.
- **2026-09-02 r23** — Four direction conventions on (0,1) and on the
  mixed slot pairs. Only N/W (0,1) passes every gate. L9 is the
  densest 32/33 level (0.890) and is ringed; L10 is mid-pack. Sealed
  masses hold the corpses and almost all loot, are geometrically one
  blob, and are *not* walkable under stored walls. Item ids are not
  contiguous. Connectivity unexplained under every wall reading.
- **2026-09-02 r24** — Type 32 vs 33 is a perfect band split (0–6/16–24
  all 32; 7–15 all 33, no shorts). 33-as-solid shatters 7–15.
  Winner: 32 blocks, 33 is drawn only. L9/L10 become 1 component and
  fully reachable. L13 stored maze also becomes 1×525 (no 32s).
  Sector types untouched (Petrich sheet still 100%).
- **2026-09-02 closeout** — Dropped the L13=202 gate (artifact of 33
  as collider). 32/33 recorded as a hard per-level partition
  (authoring-tool signature; 7–15 = crystal theme). Final `{32}`
  renders, Unity JSON + 118-edge graph + corpses.json, 86 `'snd '`
  WAVs. Phase 0 result table below.
- **2026-09-03** — `.256` decoder read from CODE 8 @2206, not
  inferred. Four statistical models of the packed stream had
  failed; Hamming nearest-neighbour had ranked sparse blocks as
  nearest to everything. Decompressed layout 50/50; index 2
  transparent; s2 field order class-dependent; s3 partition with
  align-4 between tiles 50/50. 128 / 187 / 190 / 191 are file-only
  art, absent from published gameplay rips.
- **2026-09-03 (later)** — Same method past `.256`: jump table
  (355 × 8, segment field +4), 68020 decode required. Descriptor
  bit fields; pillars via CODE 5 @1454 not CODE 5 @1618; `Sector.item` is an
  object-table index; `-$1A86(A5)` is the 9,112-byte world-state
  block, FSRead/FSWrite by level; `dpin` 128 initialises the save
  file. Several “data” open items were code questions. The
  later `raw >> 10` pass resolved all 5,866 `Sector.item` refs.
- **2026-09-03 (position)** — `+0x074A` had been decoded and
  mislabelled as a game clock from the first save pass. Three
  rounds searched `0x0000–0x0749` for a live pose that was
  already in the table. The in-game test that found it was one
  edit of `+0x074A`: the player teleported, including into a
  wall. Companion `+0x074E` is Y. Same 10-bit fixed encoding as
  the object table (`raw >> 10`; writer adds `$200`). CODE 2
  @8546 / @8762–8788 / @8830 writes those two longs to
  player+0x56 = file `k*2876 + 0x074A`. The “113–119 seconds
  into play” reading is void. The corpus is still pristine
  because home blocks 0–24 are byte-identical to `dpin` 128.
- **2026-09-05** — World-state offset corrected to 30,540; object
  table 5,866/5,866 with `raw >> 10`; `dpin` layout is header plus
  25 blocks. Vertical constants from CODE 3 @13656 / @13664 and
  CODE 5 @9856 / @9806; screenshot 1,080 and half-height eye are
  void. Level warp via `+0x0748` plus live X/Y confirmed in game.
  `+0x091C` marked untested. Function inventory 771 / 355 JT.
- **2026-09-05 (catalog)** — Item catalog w3 is weight (printed
  kg = Σw3/28, JT 217 / STR# 2016). w4/w6 are container fill
  and limit, not round counts: Walther magazine holds 8 against
  w4/w6 of 10; M-79 w6 is 5. Inventory word 3 is next-sibling,
  word 2 is overloaded. Method: two fields equal was treated as
  confirmation of what those values meant.
- **2026-09-05 (save inventory)** — File `+0x0A00` is player
  `+$30C`, not a packed serialisation. The live tree is at
  `+0x0A30` (`+$33C`); slot numbers survive I/O unchanged.
  `+0x06FE` is points (`+$0A`), not a flag. STR# 2013 is a
  status-window recap (`_TETextBox` in CODE 3 @8762), not a live
  HUD. **[later:]** live Progress panel, not an end-of-game
  recap. Cedar Box class 0 is a JT 214 no-op; it does not
  duplicate its child. Test saves in `out/item-tests/`.
- **2026-09-10** — Think C DATAINIT image expanded from CODE 11
  (JT 305). Mapping proven by the 14-word Cedar admit list.
  Catalog class domain 0 and 2–8. JT 209 inventory line: 2008[0]
  is empty-magazine only; class map is not class−3. First
  disassembly of that routine dropped eight bytes and reversed
  a branch. See the narrative section above.
- **2026-09-12** — Weapon table named (15 words). Fire path
  read in one pass after three feel-based rate chases. Shade
  tables rebuilt from each resource’s own ColorSpecs; 210 of
  216 changed. Window rectangles un-transposed. See the
  narrative section above.
- **2026-12-01** — Method change: the two-model relay is retired and
  the code is read directly (Ghidra decompilation plus listings).
  Trap names now come from the multiversal definitions; the old
  hand table had about 40 wrong. Reading the decompiler output and
  checking the bytes corrected eight doc claims (JT 331 is `abs`,
  JT 343 is `strlen`, JT 348 is `sprintf`, and others; see
  Disproven). Ghidra’s 68000 SLEIGH mis-models `jsr`/`jmp
  d16(An)`. Single functions now run in Ghidra’s emulator with no
  Mac. Calibration: the `.256` decoder matched `decode_256.py` on
  five resources (up to 339,912 bytes), and the game’s own DATAINIT
  rebuilt `a5_image.bin` exactly, plus 58 relocated longs.
- **2026-12-01 (old chats)** — Read the four relay chats in the
  claude.ai project (Sep 2–20, about 1,400 messages and 118 Grok
  reports) against the open list. Some answers had been reached
  and never written down (Ground Floor mesh, the fifth bank);
  one was reached and later re-opened by a chat that had not seen
  it (the Cedar Box expiry); one chat claim was wrong (respawn
  only on rest). Everything kept was checked again in the code,
  and three claims became runnable checks
  (`tools/check_claims.py`). Reading JT 214 and the trigger
  routine directly then settled what the chats had only touched:
  potions and use effects, the `+$142` swarm behind trigger cases
  18–21, level 24 as a 12-wave arena with an immune guardian
  (JT 246), the Nuclear Device, the 132-hour deadline and the six
  endings. Two doc claims were wrong for a long time: facing was
  180° off (the sound-pan angle had been read as heading), and
  JT 237 was blamed for creature damage it never applies. The
  user’s in-game notes from those chats are recorded where they apply
  (the Cedar Box sequence, the door-500 attempts, no weight limit,
  Ghouls behind the Ground Floor exit).
- **2026-12-01 (pathing)** — Read JT 16 and its four internal
  routines (CODE 1 @2444, @2766, @2926, @3776), the waypoint stepper
  JT 17 and the creature move check CODE 7 @7392. The “8-cell flood” is a
  breadth-first search in an 8 × 8 window over cell types only,
  with a queue-delay cost for crowded cells and diagonals split
  into two straight steps. Nothing in creature pathing or movement
  reads a wall. Rather than trust the reading, the routine itself
  ran in the emulator on the shipped levels against a Python model
  of it: 1,000 random pairs plus eight named cases, no route
  different. The two oddities it predicts (routes through the cut
  secret doors, and through a void corner at a diagonal pinch) are
  in the named cases.
- **2026-12-01 (conversations)** — The `scri` resources were known
  only as XOR-encoded dialogue. Decoded, they are bytecode: a header,
  a few hundred instructions and a string table. JT 92 loads a
  script, JT 19 decodes it, JT 21 runs six opcodes (test, state
  jump, say, prompt, set state, event) with four callbacks for the
  Speak dialog. Typed input is matched by a Ratcliff/Obershelp
  score above 80, case-folded, and because the best score resets
  per word only the last word counts. A per-corpse state word at
  player `+$1B2` is saved with the game. To check the reading, the
  emulator gained Python hooks for routines the game calls through
  pointers, and every script ran through the game’s own decoder and
  interpreter against a model of it.
- **2026-12-01 (Labyrinth)** — Reversed a closed item. The docs said
  L13 had no generator and JT 164 only rewrote wall words. Reading
  JT 164’s callees showed a randomised depth-first carver (CODE 4
  @6864) that fills the level with void and carves a new maze on
  every load, with its own LFSR seeded from the global RNG. Running
  JT 164 in the emulator on the real L13 record gave a different
  maze for each seed, each matching a Python model cell for cell.
  One seed reproduced the stored map exactly: the shipped L13 is
  the generator’s output for maze seed `$B400` (global seed 1), the
  only one of 65,536 that matches. That is why the stored map looked
  authored and fully connected. Earlier readings took it for the
  playfield; the lesson is to follow what the load path does to a
  level before trusting the bytes on disk.
- **2026-12-01 (sound)** — Read the sound engine in CODE 2 and every
  call site (33 calls to JT 95, 9 to JT 162, 2 to JT 163, matching the
  call graph). A sound id is a group of up to five consecutive
  resources played at random; three channels split the player’s
  sounds, creatures’ and the world’s; a busy channel is taken over by
  a louder sound under a ±64 rule; loudness falls linearly to a floor
  of 32 and stereo pans by the relative angle, front and back alike;
  the speed mode changes pitch. The mixing routine ran in the
  emulator for 792 cases against the formulas; the first run caught
  a detail the model had wrong (mono clamps the returned loudness to
  255, not only the level).
- **2026-12-01 (renderer)** — Read CODE 5’s frame pipeline: the span
  list (JT 195, @14006), the sort and rasteriser (JT 197), and the
  three drawers. Wall texture columns are perspective-correct: each
  column’s `u` is `num/den` with both linear in screen x, the Doom
  method; the docs had called it affine. What is screen-linear is the
  shade band, quantised to 16 and dithered. Sprites are row-major with
  a scale table, and one sprite pixel loop treats texels 1–15 as
  translucency over the pixel behind. Running the drawer in the
  emulator first produced walls with runs of blank columns; isolating
  the instructions found a second Ghidra 68020 fault, the 64-bit
  `divs.l` (wrong when the low dividend word has bit 31 set). The
  emulator now performs the game’s two such divides itself, and the
  game’s own projection and drawer then match the model exactly and
  true perspective to within a texel.
- **2026-12-01 (automap)** — Read Check Map end to end: JT 88 needs
  the Map, opens DLOG 2005, and redraws from an update-event filter.
  The seen bitmap (world `+$2318`, the last 128 bytes of the level
  block) is set only by a flood run on entering a cell, 2 / 4 / 6
  steps deep by light. Each step bars its own reverse, starting with
  the half behind the player, so the flood is a forward cone that
  never doubles back. It marks walls and closed doors without
  entering them. The tile per cell comes from resource 190 (shape
  collection 62): walls joined to marked neighbouring walls, doors by
  slide axis, ladders, bodies, the save rune, an arrow per octant.
  Floor is blank. The emulator matched the model on 300 floods and
  28,900 tile choices first time. Two leftovers fell out of it.
  Level-change type 4 is skipped by every reader. Carlos's corpse
  (`type_addl` 200) can't be talked to and has its own map tile.
- **2026-12-01 (palette effects)** — Read CODE 5 JT 199–206, JT 251
  and their callers. Every screen effect rewrites the colour table.
  Fades run in 4-tick steps, 16 ticks each way on a level change. A
  hit's damage class picks a flash colour, blended in by 5/8 and
  stepped back every 8 ticks. The IR goggles turn the palette into
  orange by brightness, and death eases to black. The "damage flash
  type 7" in the sound table turned out to be a view shake: class 1
  hits jolt the camera's facing and position for 40 ticks and change
  no colour. The emulator check needed three trap handlers. One was
  a TickCount that advances on every call, because the fade
  busy-waits on it. Everything matched first time. Side findings: the
  winning sequence plays its two sounds in the opposite order to what
  the sound table said, and its fade to white animates one palette
  entry past the end of the table.
- **2026-12-01 (renderer, part 2)** — Read the rest of CODE 5's
  frame. The cell walk is not unbounded, as the docs said. JT 194
  builds a view triangle reaching `light × 1024` deep, JT 195
  rasterises it into per-row cell ranges, and the walk queues only
  cells inside them, never stepping back. It draws corner faces,
  wall faces toward void neighbours, and cells diagonally past
  chamfers. It ends by sorting spans near to far, and JT 196 trims
  each span against every nearer wall, keeping one side when a sprite
  straddles. CODE 5 @19976 is a complete textured floor and ceiling
  mapper, with the textures picked per level from resources 195–202
  (JT 170). JT 197 switches it off by clearing `d7` just before
  testing it. Last, the sprite "texel 0 vs index 2" question: the
  `.256` load pass (CODE 5 @3670) remaps every pixel to its palette
  slot and the header's see-through index to 0. Two emulator checks
  cover all of it, with hooks standing in for the cell and face
  drawers. The floor model was wrong once (the two view+$1C products
  swapped) and was fixed against the code.
- **2026-12-01 (gap sweep)** — Eight small routines hanging off
  documented systems:
  - Bodies are named by matching the sprite to the level's three
    monster types and their corpse frames (CODE 7 @3358).
  - The Labyrinth's pass-2 pattern classifier is CODE 4 @7204.
  - Hitting a Sentinel with anything but class 1 flashes a
    full-height panel across its cell for 6 ticks. Its cell's
    `type_addl` (137–139) only sets the panel's side.
  - Death shows ALRT 2003 with Restore (Revert, CODE 2 @6976) or OK
    (close the game).
  - Mouse control steers by thirds of the view window. The key
    table's DATAINIT gives the bindings.
  - The inventory window has arrow and Return keys.
  - The swarm mover (JT 23) and its two creature kinds.
  - Autoload's magazine pick (JT 225) was the handoff's open item. It
    takes the first fitting magazine with rounds in inventory order
    and descends into weapons, so a spare loaded gun of the same kind
    can be emptied.

  Two checks: `autoload_pick` and `mouse_steering`.
- **2026-12-01 (interface dialogs)** — Mapped every DLOG and ALRT to
  the code that opens it:
  - The statistics dialog appears after a win (or via CARNAGE). Its
    Score panel's accuracy bonus starts at 60 %, although the label
    implies 50 %. Damage Inflicted is shown divided by 3.
  - Preferences map to fields that JT 11, JT 74, JT 75, JT 72 and the
    sound setup read. Low Resolution is the 2 × 2 drawers, and Mouse
    movement makes the mouse steer.
  - The steering doc from the gap sweep was wrong about where the
    flag lives. Steering engages while the button is held inside the
    view, outside the grow box.
  - Saving needs a save rune within one cell (JT 230), unless the
    typed code ANYWHERE is on. The other typed codes are CARNAGE,
    TURBO, RESET, LEFT and RIGHT.
  - Copy protection picks a page and side, gives three tries, then
    quits, and isn't asked again for 12 hours.
  - The name/sex/handedness dialog, a "Test Script #" dialog and one
    alert have no opener.

  `check_claims.py statistics` matched 152 random players first time.
- **2026-12-01 (port reference data)** — Turned the checked models into
  test data for the port. `tools/export_reference.py` writes 17 JSON
  files (about 1 MB): creature routes on every level, damage tables,
  automap floods and tiles, palette builds and fades, the renderer's
  rows, walk and occlusion, wall texture columns, sound mixing,
  Labyrinth layouts, autoload picks, mouse steering, the statistics
  panels and the keyword score.
  - Every file comes from a model a check already ties to the 68020
    code. A new `reference` check replays samples of four files
    through the emulator.
  - The JSON is flat for Unity's JsonUtility, and
    `tools/generated/PidReference.cs` holds the classes. They were
    compiled and loaded against every file with a System.Text.Json
    stand-in.
  - The output is git-ignored, since it comes from the user's game
    copy.
- **2026-12-02 (shell finale)** — Two player-visible pieces of the Mac
  shell.
  - **The view window.** Dragging its corner keeps it 4:3, in
    16-pixel steps from 128 wide up to a limit JT 114 works out from
    free memory (the largest 4:3 frame that fits above a 1.7 MB
    reserve). The field of view never changes with size, because the
    view setup scales x and y separately.
  - **The start flow.** Launch, then the modeless Saved Games screen,
    then copy protection, then the main loop. New Game takes the
    first empty slot, resets it from the template, names it "Untitled
    Game" and posts the title and credit lines; Begin loads; Delete
    asks first.
  - Both rest on Toolbox and SANE calls the emulator lacks, so they
    are read, not checked. The old `post_credits` name for JT 78
    described only its last few lines and was replaced.
- **2026-12-02 (close-out)** — Settled the open items the code could
  answer:
  - The level-24 `+$1B8` write is exact: the loop tests each slot but
    always writes slot 0's frequency.
  - Resources 191 and 192's tails are never read; they decode as more
    RLE.
  - The Red Velvet Bag is a bag of holding: capacity 12,000, and the
    weight callback skips id 9.
  - WDEF 128 is the Saved Games dialog's frame on System 6.
  - `type_addl` 134/135, state-word bits 2–15 and the M-16 are inert
    or absent.

  Along the way `view+$16`'s meaning turned up: JT 134 copies the IR
  goggles flag into it. The draw loop resets the dither seed per span
  unless it is set, so the dither normally stays still and shimmers
  only with the goggles. That corrects FORMAT's "free-running" claim
  and the port note.

  New `docs/PLAYTEST.md` lists what only playing can confirm. The
  handoff now opens with the project's state, keeps what this phase
  settled in its own table, and leaves five genuinely open items.
- **2026-12-02 (game-logic leftovers)** — Read the 127 small functions
  in CODE 1–8 that no doc cited and that make no Toolbox calls, plus
  CODE 7 @11560, which the list had missed. FORMAT has a new **Helper
  index** with one line for each, and `formats/symbols.tsv` names them
  (440 named functions). Coverage went from 71 % to 78 %; no
  non-Toolbox code in CODE 1–8 is left uncited.

  What the reading turned up:
  - **Copy protection is patched out of this copy.** CODE 2 @4292 is
    a `bra.w`. The game's own CODE 2 checksum (`scri` 156) differs
    from the segment by exactly `beq.w` → `bra.w`, so the shipped
    game asked at most three times and only after 12 hours. A second
    check, a VBL that sums CODE 2 a word per tick, is bypassed too
    (CODE 1 @918). This corrects the 1 December write-up, which had
    the question running and the counter "never acted on".
  - The preferences record carries a checksum; a bad sum, or a new
    disk or machine id, resets the preferences.
  - **Points raise max HP**: `60 + 20 × ⌊points / 4⌋` on each scoring
    pickup.
  - **The fade colours change by level**: `clut` 129–135 (grey, red,
    blue, cyan, yellow, green). `clut` 128 is the blue ramp dialogs
    use. The remap runs before the plant, which settles the chrome
    question in code: nearly black in the world, blue in dialogs.
    `export_256_indices.py`'s per-level diagnostic now does the same.
  - Shift + turn glances up to 90° and springs back; Command + turn,
    or Z / X, strafes. Walking into a closed door, pillar or Sentinel
    stops the step at the cell edge and slides along it.
  - Crystals roll damage (`base + random % range`); Saved Games
    repairs slots that point past the end of the file; Esc, `` ` ``
    and `~` swap View and Inventory from any panel.
- **2026-12-02 (leftovers checked)** — Four new emulator checks, 20 in
  all:
  - `integrity_checksum` runs the game's own checksum code over CODE
    2: `$38C9` as shipped, `$3FC9` (the value in `scri` 156) with
    `beq.w` back at @4292. The copy-protection patch is proven.
  - `player_step` runs about 3,500 steps on levels 0, 7 and 16 through CODE 7
    @11560. New detail: a Sentinel still reacting to a bump (state 3)
    stops the next one without a new panel.
  - `keys` runs the VBL's key handler (CODE 1 @998) over 1,056 states.
    Command and Shift are the first table entries, so they always
    apply before the turn keys.
  - `helpers` covers max HP from points, the level clut table, the
    preferences checksum, save offsets, file errors, proficiency slots
    and the crystal table (now in FORMAT: the Black Crystal does
    10,000–10,999).
- **2026-12-02 (Toolbox code)** — Read all 173 uncited functions that
  call the Toolbox (22.9 KB), in four groups, and folded them into the
  Helper index (now 300 rows). The claims I tested held. Corrections:
  - **The arming code is 6580334.** The Bomb Code file's 2870334 is
    the briefing; the game compares with a string at CODE 2 @11598,
    and a dead teammate (`scri` 151) says the first three digits
    changed from 287 to 658.
  - `clut` 256 is the About box's credits script, not a Pascal string.
    The About box (JT 97) was undocumented.
  - Every alert does not go through JT 289; JT 265 puts up ALRT
    128/129. JT 299, not JT 297, reallocates the offscreen. JT 178's
    table dims the paused view; there is no CopyBits snapshot.
  - The Messages ring is a handle; A5 `-$159A` is a GDevice handle
    (renamed `screen_device`).

  New behaviour: Escape never cancels a dialog (the branch ANDs with
  0); a click on a background panel also acts; no window has a close
  box; the view dims while paused; panel colours follow the Color
  control panel; start-up checks and their messages; the preferences
  file's name and place; the menu enabling rules. CODE 9 is the game's
  own GWorld layer (with two latent bugs), CODE 10 SANE glue, CODE 12
  and 13 the C library's I/O and drivers, CODE 16 maths. The runtime's
  names are MPW-style, so "Think C" may be wrong.
- **2026-12-02 (libraries)** — Read the last 41 uncited functions,
  all library code without Toolbox calls: CODE 12's MPW-style I/O
  core, CODE 13's drivers (files, console, `dev:` pseudo-devices),
  CODE 14's strings, `qsort`, `rand` and `time`, and a CODE 16 maths
  helper. Every function in CODE 1–16 except the runtime segments 11
  and 15 is now cited.
  - FORMAT named the span sort "JT 334 `qsort`"; it is JT 337, the V7
    Unix quicksort, which is not stable. Noted for a port.
  - The game RNG is seeded in the copy-protection routine, before the
    patched branch, from `time()` (seconds since 1904).
  - The arming dialog's `sscanf` is the only path into the C I/O
    layer; it builds the port table and opens the console, but no
    data passes. `signal` / `raise` are dead code.
- **2026-12-02 (citation audit)** — The coverage tool counted 80.7 %
  of the game's code as cited explicitly and the rest through bare
  `@offset`s whose segment it guessed from context, or, failing that,
  from whichever segment had a function or instruction at that
  offset. Checking every bare offset against the code showed the
  guesses were often wrong: a stray `CODE n` earlier in a section
  (CODE 3 in **Distance shading**, CODE 2 in **The Labyrinth
  generator**, CODE 1 in **Integrity check**) misled every offset
  after it.
  - About 300 offsets now carry their segment. Eleven functions had
    been "cited" only by such accidents, so the earlier reading rounds
    skipped them: JT 13 (the Mouse-mode cursor, `crsr` 500–508), JT 38
    `EqualString` glue, JT 44 `OpenDF` glue, JT 185 (a shape frame's
    scaled size), JT 304 (SANE decimal to extended), the event
    dispatcher (CODE 2 @588), the copy-protection dialog's filter
    (CODE 2 @4678), the About window's set-up (CODE 3 @342), the
    inventory selection (CODE 3 @5592), JT 221's walker callback
    (CODE 6 @6962) and a one-line level reset (CODE 2 @7854). All are
    in FORMAT **Helper index**.
  - JT 221 was "find-parent"; it returns a record's visible row, the
    inverse of JT 222.
  - `doc_coverage.py` now checks a bare offset against a full
    instruction sweep of its context segment and never places one by
    searching other segments. An offset that continues a list after
    `CODE n @x` (`CODE 5 @7998, @8230`) counts as explicit. Explicit
    coverage is 100 %.
- **2026-12-02 (naming pass)** — Every function and A5 global now has
  a name. The 88 functions that were cited only inside a section (or
  by a note with no name) were read from the disassembly and given a
  FORMAT **Helper index** row each; 98 globals that no doc mentioned
  were classified (87 globals, now in FORMAT **A5 globals**; ten
  jump-table addresses, A5 + `$22` + 8n; and A5 used as the sprite
  drawers' pixel pointer), and 51 that the docs mentioned without a
  name were named. `symbols.tsv`: 751 functions, 223 globals.
  - New behaviour: the view's object mask (`+$18`) is 2 with the IR
    goggles and 1 without, and creature catalog `+$02` gives the
    Invisible Wraith 2 and the Phantasm 1, so the goggles show one
    and hide the other. With a width (the Fragmentation cartridge)
    JT 198 ignores walls. Level 24's world block is never stored
    (CODE 2 @8446). The main loop shows the first-run welcome (ALRT
    2002) after 300 ticks and the background warning (ALRT 130) when
    more than 14 event waits in 900 ticks took 4 ticks or more.
  - Corrections: CODE 2 @8436 writes a new block index into
    `table[9][level]`, not `-$1AD8` into `0x06C2`; JT 90 and JT 91
    call `_Alert` without JT 289; JT 272 copies its string, the caller
    appends; @9396 is a row index, not scrolling; panel `+$1A` is a
    pointer; CODE 3 @14622 closes the View window; JT 184's level
    call is JT 154; the corner chamfer has four constants; the save
    prompt comes at 120 ticks, not after; the key table is converted
    by JT 1; the crystal table has wear (`+$C`) and discharges
    (`+$E`); creature catalog `+$00`, `+$10`, `+$52` and `+$54` are
    now known.
  - Capstone drops the scale factor of a 68020 indexed operand with a
    displacement (`(d, An, Xn*8)` prints as `(d, An, Xn)`); check the
    extension word before trusting a table stride.
- **2026-12-03 (port gaps, rendering)** — The port (`Pathways-Into-Darkness-Source`)
  is written from FORMAT alone, so the places it would have to guess
  were listed in `docs/PORT_GAPS.md` (63 items) and items 1–33 (the
  contradictions and the renderer) were settled against the code and
  written into FORMAT.
  - Contradictions fixed: secret doors are walls the player walks
    through, drawn as one face on edge `type_addl` of their own cell;
    points are added once per item id and never taken back; s1
    `i16[4]` / `i16[5]` are k × the tile's width / height; the ending
    is ALRT 2009; creature damage is `+$3C` + JT 150 mod `+$3E`.
  - New: the level palette build in order (load set, collect, remap,
    plant, runs); which colour table a tile uses (the cache slot's
    variation, not `record_index % table_count`); the trig and
    tangent tables and JT 148's search; clipping (no near-plane clip;
    a face crossing z = 51 inside the view is dropped); the `$200`
    bias; wall u, v and shade stepping; the span header and sort keys;
    the V7 `qsort` routine (read, not yet run); occlusion; the walk's
    diagonal step; door art; tint spans (secret exits, the Sentinel
    panel); billboards, sprites, translucency, the `$2000` floor-decal
    bit; the weapon overlay at both view sizes; floor dither; the LFSR;
    low detail; the swarm.
  - Walls are stored column by column and sprites row by row (CODE 5
    @5970, @5250). `extract_256.py` read walls as rows, so its wall
    images were the game's walls turned about the diagonal (hieroglyphs
    in rows that the game draws in columns). Fixed the same day: walls
    are now drawn as the game draws them (`game_plane`), and s2 `+4` /
    `+6` are width / height for every class. The data agree: every 192
    wall tile is 113 tall and every 193 / 194 tile 120. The decal
    layer words are renamed to match (`-$1814` `wall_layer_width`,
    `-$1812` `wall_layer_height`). A screenshot of the game (on
    Wikipedia's page) agrees: the mosaic wall, 194 tile 4, has its
    stone jambs down both sides, not across the top and bottom.
  - The extracted per-resource shade tables were not the original's:
    in the game a colour an earlier slot already supplied is shaded
    along that slot's run, and white shows entry 1. Fixed the same
    day: `export_256_indices.py` cuts each pair's LUT from a level's
    palette (`level_lut_arrays`); 47 of the 51 pairs other than
    resource 128 changed. Resource 128 gets one LUT per level, because
    its chrome run shows each level's fade colours.
- **2026-12-03 (port gaps 34–63)** — The rest of `docs/PORT_GAPS.md`
  was settled the same day by reading the code: movement and
  collision, the world tick and entering a cell, doors and triggers,
  creatures, weapons, the interface, the endings, the Labyrinth, the
  corpse word match, DATAINIT and a new save file. Each finding that
  said FORMAT was wrong was checked in the disassembly or the data
  before it went in. Nothing new was run in the emulator.
  - FORMAT was wrong on: the north-east and south-west corner lines
    (`x − y = 615`, not `x + y`); creature states 0 and 1 (0 walks
    with `+$28`, 1 stands with `+$22`); the projection's rounding
    (each product is shifted before the add, CODE 4 @168–@250); the
    catalog fields `+$3B`, `+$4E`, `+$56`, `+$58`, `+$5A` (missile
    fields); respawn (one weighted pick, exactly R cells out, no cap
    of 12); the level 24 waves ((14,16) is skipped but counted); the
    wake (it runs before every cull, so an unseen Invisible Wraith
    wakes); the window layout (20 pixels lower on the main screen,
    for the menu bar); the statistics (after every ending, not only a
    win); `dpin` 128's writes (four, the file is 258,340 bytes);
    TURBO (it doubles the whole world tick); and the `-$1BCA` rows
    (CODE 4 @4348 tests `-$1BCC`).
  - New: the order of the world tick and of entering a cell; the key
    order in one VBL; door end conditions; items a trigger makes
    (flags 7, cell centre, taken on a later entry); the missile
    record and its delayed hit on the player; attack gates; pain,
    death and the death splash; damage depth; the five hitscan
    modes; the empty-gun path; promotion; the bars, rows and
    Progress text; the clock; the Labyrinth's pass 2 (it reproduces
    all 1,984 edge words of the shipped L13).
- **2026-12-05 (port gaps 64–70)** — The port found seven more
  places it could not write from FORMAT; all were settled by reading
  the code and written in as rules (`docs/PORT_GAPS.md` §9). Nothing
  was run in the emulator; the parts only play can show are in
  `docs/PLAYTEST.md` under “From port gaps 64–69”.
  - FORMAT was wrong on: the dialog banner (JT 73 draws a 30-pixel
    band and the wordmark on every dialog that uses the standard
    filter, except Saved Games, which clears the callback); sound
    10245 (once per level change, for teleport types 2 and 3 only,
    not twice); the swarm timer (`+$142` is kept on arrival at 16 and
    17); digits (only main-row digits go to JT 259; keypad keys are
    skipped); typed codes (the matcher sees only control characters,
    so codes are typed with Control held); and the rest dialog's
    palette (JT 187 copies 15 fade entries into 106–120).
  - New: crystal charging (`+$194` grows by the raw delta, by ring);
    Rest end to end (refusals, DITL 2000, the striped bar, JT 249's
    wake, respawn, 420 sub-steps and heal of `(max HP + 3) / 6` per
    full step); **Changing level** (JT 80's two paths, messages,
    facing, save and read order); the message beep (only Search's
    nothing-found line); the six New Game lines; the Speak picture
    (the first corpse in the player's cell, fitted into DITL 2002
    item 3); and the Labyrinth's creature step, which runs before
    decoration — the stored level 13 has its decoration but not its
    creatures, as the port's generator test found.
- **2026-12-05 (port questions sorted)** — The port's `CLAUDE.md` lists
  142 questions for pid-re where it made its own choice. Each was
  checked against FORMAT (not the code) and sorted into
  `docs/PORT_GAPS.md` §10 as items 71–212: 15 blocks, 13 already
  answered, 11 FORMAT fixes, 4 port-only, 99 minor.
  - FORMAT contradicts itself in five places the sort found: the
    Pale Violet shield and class 1 hits (palette section against the
    `+$140` row of **Timed hazards**), the About box's frame, the
    script decode's wording, the JT 185 index row's tag 6, and the
    Red Velvet Bag's selected weight.
  - Two answered items differ from the port: `clut` 128 at 106–120
    under every dialog through JT 137, and grey group frames in the
    Save and statistics dialogs.
- **2026-12-05 (port's blocking questions)** — Settled the 15 blocking
  items of `docs/PORT_GAPS.md` §10, and minor items 170 and 173, by
  reading the code; nothing was run. The checks for play are in
  `docs/PLAYTEST.md` under “From the port's blocking questions”.
  - The port was wrong on: Search's take (JT 216 posts “%s taken.”
    itself), the inventory fill test (CODE 6 @616 runs before the
    unlink, so a record already in the container counts twice), the
    Player window's weapon line (the bare name), the winning
    sequence's palette (resource 187 alone; resource 128 is freed),
    the Save dialog's edited flag (any click in a name sets it),
    Revert and the last-save tick (Revert does not set it), and
    Saved Games' first selection after a game is closed.
  - FORMAT was wrong or silent on: Sentinel hits (every non-class-1
    hit, bumps included, plays its pain sound; the panel shows only
    when pain starts); the shield's 10610 (only when the caller passed
    a sound); ALRT 1001 (close without saving, No or Yes, and Quit
    asks too); New Game setting the slot (so Revert is always
    enabled); the fade to white (entries 1–101, not 1–255); four
    helper rows that said “inventory line” for bare names; a dead
    Flashlight still flipping its state bit; CODE 6 @6098, a record
    mover rather than an unlink (renamed `move_inventory_records`);
    and the Cedar Box skipping the w7 and fill tests.
  - Open: whether anything writes player `+$338`, which decides the
    grey of a readied weapon with no magazine.
- **2026-12-06 (port's FORMAT fixes)** — Settled the 11 FORMAT-fix
  items of `docs/PORT_GAPS.md` §10, the three places where FORMAT
  contradicted itself (94, 118, 196) and player `+$338`, by reading
  the code; three agents read it and their two findings that matter
  in play were checked again by hand. Play checks are in
  `docs/PLAYTEST.md` under “From the port's FORMAT fixes”.
  - The port was wrong on: the Pale Violet shield, which absorbs
    class 1 hits too and is not clamped at 0 (FORMAT's palette
    section was the wrong one; JT 237 now has a step list).
  - New facts: a new game's level 14 starts with all 40 world-item
    slots in use, held by 5 records nothing reaches, so drops there
    fail until something is taken; player `+$338` is the sixth
    creature projectile's owner, so an empty gun's name is grey
    until the first six-shot volley; DLOG 2003's items are DITL
    2006; the shipped level 13 is the generator's output for JT 150
    seeded 1, byte for byte; the potion timers wrap at 32767.
  - Tools: `export_reference.py` writes `keys.json` and
    `player_step.json`, and `check_claims.py reference` replays the
    steps (`keys player_step reference` pass, 16 s). The script
    decode's wording, JT 185's and JT 173's index rows, the
    statistics wrap and the About box's frame are fixed in FORMAT.
- **2026-12-07 (port's minor questions)** — Settled the other 94 minor
  items of `docs/PORT_GAPS.md` §10 by reading the code. Seven agents
  read it in batches; every finding that the port is wrong was checked
  again in the disassembly, and one agent merged the results. Play
  checks are in `docs/PLAYTEST.md` under “From the port's minor
  questions”.
  - The port is wrong, at least in part, on 34. Among them: the arming
    dialog checks the code before the delay; the armed Nuclear Device
    is left as bare scenery, not dropped as an item; the About credits
    sit 10 below their slot, move one pixel every 6 ticks and loop
    only after `#E`; the game sets the View's zoom standard state
    itself (4:3, 576 × 432 on 640 × 480); group frames are #555555;
    after a win the statistics wait for sound 10710 to end; the violet
    pod's death cause is 20; a creature's step is refused at exactly
    425 from the player too.
  - 15 cannot happen with the shipped code and data, among them a full
    object table in the Labyrinth (steps 5–8 make 263 to 368 objects)
    and an odd View height.
  - FORMAT was wrong on: the object table (no free list; JT 157 takes
    the lowest free slot); A5 `-$1BCE`, which is the TURBO toggle
    (there is no run key); the Colt .45, which Use refuses to ready
    because its only magazine is empty (the crash in player reports
    needs an edited save); Check Map's columns (1–32); the credits'
    timing; and the “stretched” View, which the game never makes.
  - Open: whether the Colt is refused in play, and the Toolbox details
    in PLAYTEST.
- **2026-12-07 (last code questions)** — Read the code for the four
  small questions left in FORMAT. The level header's `unknown1`
  (0x86–0x8D) and the view record's `+$38`–`+$3F` are never read or
  written. Nothing in play writes the M-16's proficiency slot: JT 235
  is called only with the weapon table's `+2`, which is never 4, so
  the slot keeps the new game's rank 3; a readied Colt (edited saves
  only) would take that rank. t0 word 2 is always 0 and never read. An
  agent read WDEF 128, the Saved Games dialog's frame on System 6; its
  frame, title bar, stripes and hit parts were checked again in the
  disassembly (the agent's own emulator for the WDEF failed on the
  first FrameRect and was not fixed). `doc_coverage.py` no longer
  counts offsets after `WDEF 128` as CODE citations. Closed in
  FORMAT's open lists: t0 / t1 fields, text and dialog rendering, the
  chrome run, the crystal classes and the STR# 2005 feeds, which
  FORMAT already covered. The save editor and the round-13 / round-15
  scripts now name `+0x090C`, `+0x0918`, `+0x091A` and `+0x091C` as
  creature slot words; the editor's base scan still reads slot 0's
  words as a level and cell.
- **2026-12-07 (save editor on the record layout)** — `save_editor.py`
  no longer scans every even offset with gates that read creature slot
  0's words as a level and cell. It takes the 8 slot records at
  `k*2876`, used when the slot is named and the record's first word is
  12, the test `load_game` makes (CODE 2 @6746); record 8, the
  new-game template, is never a target. The header's length and slot
  words, the level loaded (`+0x0748`), HP and the live cell are
  cross-checks, and an edit may not break one that held. Every
  captured save gives the same records as the old scan. `warp` now
  writes the level loaded and the live X/Y, as `set-position` does;
  `set --facing` is refused in favour of `--yaw`; the GUI edits the
  level, cell and facing. No command writes `+0x090C`, `+0x0918`,
  `+0x091A` or `+0x091C`. `set-position`'s yaw note said 0 was west;
  it now says 0 = east, 128 = south. The GUI's Sector label now fills
  when a save is loaded.
- **2026-12-07 (state bits, stale lines)** — Inventory state bits 2–15
  are always 0. Of the 86 stores to a `+2` word in the game code, the
  item ones are JT 213's and JT 214's toggles of bits 1 and 0 and two
  writes of 0 (the Cedar Box clone, `create_world_item`); the rest of
  the item code copies whole 8-byte records (`drop_item`,
  `move_inventory_records`, `copy_record_cb`). The four saves
  (template inventory, 109 world blocks, 1,216 live world items) hold
  only 0, 1 and 2. FORMAT's line counting 225 functions and 89 globals
  as the unread remainder was a September count; every function is now
  cited. PORT_GAPS item 170's answer now says what item 11 draws (the
  group frame round the slot names).
- **2026-12-10 (the port's last questions)** — Read the code for what
  the port still listed as open (PORT_GAPS items 213–224). FORMAT was
  wrong about door art: it said the texture stays pinned to the world,
  but CODE 5 @16202 gives the +768 face the mirrored range, so the art
  slides with the leaf on both sides. Both faces are also projected from
  the moving edge to the fixed one, which the port had reversed. A
  steering press made outside the View and dragged in does not steer.
  The rest matched the port or cannot happen. Two new checks run the
  game's code: `door_faces` (128 views) and `backdrop` (120 walls).
- **2026-12-12 (the span pool)** — Does any view fill the 100-span
  pool? Ran the game's own walk (JT 194 + JT 195) in the emulator on
  every level as first entered (dpin 128), two Labyrinth mazes and the
  nine live Ground Floor blocks in the four saves, with the goggles'
  light. That was every open cell at 16 facings (218,800 views),
  then a climb from each level's eight best. A second pass kept the
  climb to points the player can stand on: void, door and pillar cells
  refused, 409 clear of void. That cut level 5's 100 to 96. Level 6
  (Ascension) makes 105 at (13248, 6848) facing 256: 78 walls and 27
  objects. It drops to 63 with the flashlight and 32 with no light.
  The goggles start on levels 11 and 15, and the exit lists lead from
  11 back up to 6. Every other level stays at or under 96; the saves
  reach 75. Not covered: creatures moving and gathering, dropped items,
  and the weapon and swarm spans (+1, up to +6). New check `span_pool`
  reruns each level's busiest view (25 views, under 30 s).
- **2026-12-12 (three UNTESTED notes)** — Closed three notes FORMAT
  still marked as unknown. Levels 25–27 (STR# 2018's extra names)
  cannot load: no exit leads past 24, the save's block table holds 25
  levels a row, and CODE 2 @9968 reads Maps at `level × 16834`
  unchecked. Maps holds 25 records, so an edited save gets the fatal
  "Maps file" alert. When trigger 23's two timers run out together,
  play opens the doors and the player lives, and a rest step kills
  first. New check `door_timer` runs JT 248 and JT 249 for both. Only
  switching the Red Cloak during the countdown can line them up. The
  s1 class tag is read once, at CODE 5 @1884, as "6 or not": classes
  1–5 are never told apart, so the tag cannot change how a wall is
  drawn.
- **2026-12-12 (the door at 500)** — Ran September's door-500 test
  in the emulator with the game's code. The save was rebuilt from Saved
  Games record 0: door 0 on Ground Floor at command 0, position 500,
  and the player at (20, 6). With no creature awake, the player walks
  through at every position up to 512 and stops at 513, as the code
  says. One frame facing the door wakes the creatures in view (JT 242),
  among them a Ghoul asleep just past the door. From then on the
  creature revert (CODE 7 @3242) stops the player near the Ghoul,
  whatever the door's position. With the world tick running, the
  creatures path to the player and come through the half-open door.
  In four of six runs the player is stopped inside the door cell; in
  the other two a Zombie stops them one cell further on. So creatures blocked
  the player, not the door. For the tick to run, the emulator has to
  allocate the path records and free them (JT 14, JT 15); otherwise
  every creature finds no route and goes back to sleep. New check
  `door_500` covers the fixed part in under a minute, and
  `tools/door500_sim.py` replays the live ticks. One detail is not
  reproduced: in the second attempt the creatures did not seem to move,
  but in the simulation they start walking within a few ticks.
- **2026-12-13 (crowded spans, revert cases)** — Tidied FORMAT's
  "Also unsolved" list. It still listed `type_addl` 134 / 135, the
  trailing packed bytes, the `+$1B8` write and the Colt .45, all
  closed in PID_HANDOFF. Its line on `.256` 195–202 also said they
  were no floor selector, but JT 170 picks one per level for the
  textured floor that JT 197 never draws. The list now separates the
  two open items from the settled ones.

  Then ran the span pool with creatures moving: JT 248 for 150 frames
  of 4 ticks each, a cell walk every frame, and the goggles' light, on
  all 25 levels. At each level's busiest view the creatures the view
  woke walked in, and the count rose by 3 at most: level 6 reaches
  108, and nothing else passes 97. At each level's three most crowded
  standable spots (busiest of 16 facings, with the player turning
  every frame to face the awake creatures), the most was 82, on level
  14. One run each; creature moves vary between runs.

  Last, a port file for the creature revert. A model of CODE 7 @3242
  (`revert_model`) matches the code on 2000 steps in `door_500`. The
  cases hit 339 / 340 and equal distances, and a model off by one at
  either edge differs on over 100 of them. `export_reference.py` now
  writes `creature_revert.json` (3000 cases), and the `reference`
  check replays a sample through the code.
- **2026-12-14 (nine rules run)** — Nine gameplay rules had been read
  from the code but never run. Four new checks run them through the
  game's own routines. `pulse`: the rest heal, crystal charge with both
  rings, poison and the Alien Gemstone. `damage_taken`: JT 237 on 1,280
  hits, the Ghast against the shield among them. `draw_wake`: waking by
  the cell walk, seen or not. `items`: weight with the Red Velvet Bag,
  first takes of all 71 ids, a drop on each level, and the Nuclear
  Device's first step. The rules all hold as written. Two statements
  around them did not:
  - The IR goggles do not hide every Phantasm. The view bits sit on
    each object. The 3 Phantasms on level 11 have 1 (hidden), but the
    11 on levels 4–6 have 7 (always drawn). The catalog's 1 is only
    for respawns.
  - The scoring items add up to 44 points, not 41. The Player window's
    41 is a constant at CODE 3 @8944.
- **2026-12-14 (gameplay code run)** — Wrote models of the gameplay code
  that had been read but never run, and compared each with the game's
  own routines on random cases. Nine new checks, none of which differ:
  - `inventory`: using, opening and moving items (2,812 steps), and all
    71 ids into each of the 13 containers.
  - `hitscan`, `player_fire`: 2,500 shots, 2,500 hits and 15,723 trigger
    polls, with reloads, proficiency and crystals.
  - `creature_attack`, `creature_tick`: sight, attacks, missiles, then
    the whole tick for 25 crowds on the shipped levels.
  - `saved_games`: a new file, then 400 loads, saves, reverts, deletes,
    repairs and level changes.
  - `small_rules`: doors, exits, save runes, the Yellow Crystal, the
    arena's way out, Rest, the light and the swarm.
  - `drawing`, `shading`: 108 scenes of walls and sprites, every pixel,
    and the colour tables under them.

  Every rule held as written, but FORMAT left some things out. Now in:
  readying a weapon closes its row, and opening its row puts it away;
  opening the Lead Box in front of the gemstone's door opens the door;
  worn items also refuse inside a container; the hotkeys never look in
  bags; items and bodies never stop a shot; the wall drawer with a second
  layer (CODE 5 @6398) is never used by the shipped art. Three old
  “unknown” marks were already answered elsewhere and are gone.

  Counting a function as run once it is entered, checks now cover 321 of
  the 749 functions and 50 % of the bytes, up from 31 %: 97 % of CODE 6
  and 7, 83 % of CODE 4 and 5. The rest is mostly windows, dialogs,
  keyboard, files and the sound device, which call the Toolbox. Still
  read only: read and write errors on the Saved Games file.
- **2026-12-16 (the rest of the gameplay code, and a faster check run)**
  — Measured which instructions the checks execute and wrote checks for
  the gameplay code they missed. Eight are new:
  - `triggers`, `clock`: every trigger value, entering a cell in order,
    the world tick, rest steps, the deadline and the bomb.
  - `respawn`, `keep_out`, `floor_items`: where creatures come back, how
    the void holds the player off, and what lies on or lands on a cell.
  - `play_sound`, `item_lines`: the sound channels, run with stand-ins
    for the Sound Manager traps, and the inventory text.
  - `leftovers`: wake and sleep ranges, waypoints, missile hits, drops,
    the Cedar Box after a load, and the cell drawers.

  `saved_games` now makes 17 reads and writes fail, and `hitscan`,
  `player_fire`, `inventory`, `backdrop` and `renderer` reach code they
  had skipped. The models were also given 41 deliberately wrong rules.
  All 41 are caught, after `play_sound` and `respawn` were tightened.

  The rules held, with these corrections in FORMAT: a save whose world
  block cannot be written is still reported as made, and the next start
  deletes it; read errors on a level change or Revert are fatal; when
  two of a level's types share a sprite, the last names the body.

  The checks enter 338 of the 749 functions, 51 % of the bytes. Counted
  by executed bytes, that is 100 % of the creature code (CODE 7), 99 %
  of items and rendering (CODE 6 and 5), and 98 % of all the functions
  entered. Of the 1,124 bytes left in those, about 83 % is code the
  shipped game never reaches: the wall pass's second mode, the textured
  floors, a palette path, and small branches. The rest is tiny branches
  not traced one by one. The other half of the game is windows, dialogs,
  files and start-up, which were mostly read but not run.

  `keys` now also runs the whole VBL task with the mouse, and
  `saved_games` makes the Saved Games file with each step failing in
  turn. One correction came of it: the VBL reads only the mouse button.
  The pointer is read once per main-loop pass, by JT 12.

  A full run took 25 minutes and now takes a little over 4. Checks run
  side by side, each on a fresh emulator, so none depends on the order.
  The two slowest are split into cases. Ghidra's compiling emulator
  (`JitPcodeEmulator`) was tried too, but it hung on the first call and
  was left.
