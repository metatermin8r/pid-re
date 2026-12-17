# Pathways Into Darkness — session handoff

Companion to `docs/FORMAT.md` (the spec) and `docs/UNITY_PORT.md`
(the port mapping). This file is the project’s state: what the
port does, the disproven list, what this phase settled, and what is
still open.

**State at close-out (2 December 2026).** Reverse engineering of the
game is complete: every gameplay system, dialog and player-visible
part of the Mac shell is read, and every function in the game’s
code (CODE 1–16 less the C runtime in CODE 11 and 15) is cited by
segment and offset or by jump-table entry: the game itself in the
sections, the plumbing and the libraries in FORMAT **Helper index**.
Every function and every A5 global also has a name in
`formats/symbols.tsv`. `tools/check_claims.py`
holds 46 checks that run the game’s own code against models of what
the docs say. `tools/export_reference.py` turns those models into
test data for a port (`docs/REFERENCE_DATA.md`).
`docs/PLAYTEST.md` lists what only playing the original can
confirm.

Do not re-open a closed item without new bytes.

---

## Where the port is

Since December 2026 the port is a new C# / .NET project with SDL3
and a software renderer, `Pathways-Into-Darkness-Source`, written
from FORMAT alone (no decompiled code). `docs/PORT_GAPS.md` lists
what FORMAT left it to guess. All 224 items (71–224 are the port's
own questions) are now answered in FORMAT, most of them settled
from the code. The rest of this section is the retired Unity port.

The 1993 interface is built. Four panels laid out from the
measured rectangles (view 384×288 at (4, 23), messages 384×119
at (4, 336), player 238×184 at (396, 23), inventory 238×223 at
(396, 232)). An inventory tree with selection, expanding
containers, drag and drop, and double-click to use. Modal
dialogs with the real wordmark and item icons. A message log, a
pause veil, and a developer console with commands for items,
proficiency and level warping.

Combat fires, consumes ammunition, reloads, animates and
computes damage. By the end of September 2026 (the last relay
chat, and the user’s own summary on Sep 28) pickup, drop, Search
and corpse looting were done, and creatures woke, moved,
attacked and died, with some problems left (one walked through
walls into the void). Port code lives in the Unity repository,
not here.

---

## Methodology

Several results this phase came from design reasoning and from
contemporary player documentation rather than static analysis:

- the Cedar Box cadence (1993 FAQ) matching `+$144` (324) = 3600 ticks
- the seven-minute rest tick matching `$6270` (25200)
- the fourteen-item admit list matching a separately published
  disassembly
- the twenty-minute beacon window matching `$11940` (72000)
- the crystal wear model predicted from the printed manual and then
  confirmed in the A5 `-$870` (2160) table

In-game observation corrected static analysis twice: the 512/513
door boundary (JT 161 `cmpi.w #$200` / `bgt`, so 513 blocks and 512
passes), and the door leaf’s anchor side (L0 door 0 dir 3 is
high-edge: leaf on high Y / south).

The fire rate was chased three times by feel before anyone read
the routine. Reading CODE 7 @16404 settled every question in one
pass. The two shade-table bugs were found by comparing a
resolved tile against a known-good render and matching on pixel
counts, which are unique per colour and therefore unambiguous.

---

## Disproven

| Claim | How it died |
|---|---|
| Tag 0 is drawn / remapped to tag 1 | CODE 5 @13488’s remap is a placement fallback after the emit gate at @12202 / @12206 has already rejected it. |
| The Labyrinth is authored; JT 164 only rewrites wall words | JT 164 carves a new maze from a random seed on every load. The stored map is the maze for seed `$B400`. (Replaces two rows that said the opposite.) |
| Containers hide their contents from id lookups as a general rule | The walker at CODE 6 @5838 descends into every container by default. The Lead Box / Alien Gemstone case is hard-coded in callback @6874 (target id 32 AND node id 10 AND state bit 1 clear). A gemstone in a Cedar Box still drains. |
| JT 224’s second argument is a descend flag no caller sets | Refuted twice: polarity is inverted (1 = do **not** descend) and two callers pass 1 (CODE 2 @18434 flashlight/dark, CODE 7 @17936 JT 259). |
| Nibble-5 secret doors are a cut feature, permanently impassable | The player walks through them: the step test never reads nibble 5 or wall words (JT 161, CODE 7 @11560, @11914). `type_addl < 4` only draws them as wall (CODE 5 @17146) and stops the automap flood. |
| The Cedar Box is rest-gated | It is an arm/disarm countdown on player `+$144` (324). Also: clone orphaning via sibling overwrite (H2). |
| Game time runs 60× real time | 1 tick = 1/60 s, 1:1 with real time. |
| A far plane exists in the renderer | No depth test in projection; the cell walk stops at the view triangle, `light × 1024` deep, where shading is already black. |
| The cell walk is unbounded | It stays inside the view triangle's cell rows (JT 194/195) and never steps back. Visited bitset is a stack local, not A5 `-$2EA`. `check_claims.py renderer`. |
| The player has a collision radius against the door leaf | The mover contains no radius and no `(1024 − position)` term anywhere. |
| A5 `-$1BCA` (7114) is runtime state | It is not. DATAINIT 1, no writer. **Hardcode 1.** A port **must run** the SET branches: creature proximity revert CODE 7 @3242, JT 164 path CODE 4 @4348. Opposite of `-$1BCC`. |
| A5 `-$1BCC` (7116) is runtime state | It is not. DATAINIT 0, no writer. **Hardcode 0.** A port **must omit** the CLEAR branch (JT 239 returning `view+$14` (20) = 5). Opposite of `-$1BCA`. |
| GPU affine-per-triangle reproduces the engine's affine-per-column texture mapping | Refuted in game: near walls smear. The supporting measurement used symmetric test cases whose errors cancelled at the sampled midpoint. |
| Wall texture mapping is affine per column | It is perspective-correct: CODE 5 @5708 divides per column (`u = u0 + du × num / den`, 64-bit). `check_claims.py wall_texture` draws five walls with the game's code; within one texel of true perspective, up to 81 texels from affine. |
| Eye height and FOV were fitted to screenshots | Both are derived from the code arithmetic. |
| The two authored viewports are portrait / differ in FOV | `_SetRect` high word is the bottom, not the right. The windows are already 4:3 (272×204 / 384×288). The portrait reading was the transpose. |
| The player walk step is 24 | 24 is backward and strafe with TURBO (there is no run key). Walk forward is 17. |
| player `+$134` is an unidentified dt modifier | It is the Red Cloak (id 14). Doubles dt on JT 248 door/creature/projectile; does not scale JT 145. |
| The sector carries only two wall words | Six: two edges, four corners. South/east are the neighbour’s slot 0/1. |
| Tag 5 is the door slab | It is the corner chamfer (dirs 4–7, CODE 5 @13550). Door thickness is @16202. |
| Chamfer UV is world-pinned like a tag span | Both CODE 5 @14006 branches emit 0..`$10000` (65536) for every face; the tile is stretched. |
| The white blocks in Ground Floor walls are a decoder bug | They are index-2 placeholder regions filled by an unconditional overlay blit at CODE 5 @2030. RLE is correct. |
| `door_rates` +0 is the per-tick rate | The rate is at `+$A` (10), duplicated at `+$C` (12). +0 is the collection selector of the door's art (FORMAT **Doors**). |
| The player has a collision radius | He is a point; `$199` (409) / `$266` (614) is a clamp against nibble-0 faces only. |
| The billboard pitches to face the camera | Yaw-only. |
| Sprites are uniformly floor-anchored | Bottom = −614 + per-shape lift. |
| The `+$C2` / `+$D6` shots and hits arrays are read with a different index space than they are written with | JT 260 uses the same 5-entry table index fire writes. |
| CODE 6 @616’s “already has a child” test is the general one-child rule | The general rule is w6 fill capacity against the sum of children’s w4; the child test is a Cedar Box extra. |
| Closed containers hide their contents from everything | Too strong: the default walker descends on JT 207 alone. Only the panel and the Lead Box hard case consult the open bit. |
| `+$19A` is a readiness flag | It is the rate-of-fire timer in ticks. |
| Proficiency affects accuracy | It affects **damage**; there is no to-hit roll. |
| The player projectile list is `+$2DA` | That list is the **creature** projectiles; player fire is hitscan and never touches it. |
| The M-79 has splash damage | All three 40mm types are hitscan with no radius. |
| DITL 2013 supplies REST / SEARCH / MAP | Those labels are STR# 2010. DITL 2013 is ALRT 2007’s first-search tutorial. |
| JT 141 draws the Messages REST / SEARCH / MAP controls | CODE 3 @9618 is not a JT entry. JT 141 (@22422) pushes 2010 as a DLOG id. |
| Catalog `+$50` is the creature’s walk speed | It is projectile speed; walk is `+$0E`. |
| Catalog `+$58` / `+$5A` are creature attack cooldowns | They are projectile frame periods; the attack period is `+$36`. |
| The creature state field is 6 bits with up to 64 states | Only 0–4 exist; bits 6 and 7 are separate flags. |
| CODE 7 @6460 is the creature state dispatch | It is the walk / anim body for states 0 and 1; the dispatch is at @1434. |
| Creature detection uses the octile JT 151 metric with a catalog threshold | It uses Manhattan distance (two calls to JT 331, which is `abs`) with immediate thresholds. |
| Creatures can open doors | No door-command writer on the creature tick. JT 16 @2688 refuses a closed leaf (`cmpi.w #$200` (512)). |
| The four Player headings are literals | STR# 2013[0..3] via `pea.l $7DD` + JT 271. |
| Progress is three lines / [4] and [5] concatenate | One of [4] or [5]; `_TETextBox` one paragraph. |
| Message ring feeds 1000, 1002, 1003, 2000, 2001 | ParamText / `%s` names. Ring: 2002, 2005[0–19], 2015, 2018, JT 78 C-strings. |
| w7 is an automatic-fire flag | It picks a random muzzle flash and ends the flash early. Every weapon fires while the button is held. |
| The overlay descriptor has a two-bit tag | Three-bit tag, six-bit selector (bits 12 to 7). |
| The r8 exporter shears tiles wider than 256 | It does not. The wordmark was a shade-table bug (`plant_clut`). |
| The tile’s lift applies to the weapon overlay | It does not. Overlay is bottom-centre, scaled by the view. |
| Index 0 is the transparent colour | It is padding and is discarded. Index 2 is transparent. |
| STR# 2008[0] is a general unequipped default | Empty-magazine label only. Ids outside 51–57 never reach it. |
| Copy protection runs at startup and quits on failure | Patched out of this copy (CODE 2 @4292 `bra.w`, originally `beq.w` by the checksum); the VBL's CODE 2 checksum is bypassed too (CODE 1 @918). |
| The arming code is 2870334 | The game accepts only 6580334 (CODE 2 @11598). 2870334 is the briefing in the Bomb Code file; `scri` 151 tells the player about the change. |
| JT 221 is find-parent | It returns a record's visible inventory row (the inverse of JT 222). The parent search is CODE 6 @6686. |

Full historical table, including earlier harvest dead ends:
`docs/FORMAT.md` **Disproven**.

---

## Corrections to the open-items list

| Was | Now |
|---|---|
| Object vertical extents at CODE 5 @17190 | The routine is the **per-cell draw dispatcher**. Billboard extents are @17522–@17650 within it. |
| L13 maze generator | **REVERSED, then CLOSED.** There is a generator: JT 164 fills L13 with void and carves a new maze (randomised depth-first, 2–3 cell runs, loops 7 in 16) on every load, with four exits, 20 Shocking Spheres, scenery and the Violet Crystal until taken. The stored map is its output for seed `$B400`. `check_claims.py labyrinth`. FORMAT **The Labyrinth generator**. |
| Door triggers 130 / 141 / 24 on Ground Floor are not `door_list` indices | **CLOSED.** They are trigger sectors, not door sectors. 130 = Alien Pipes, 141 = gemstone-gated door, 24 = the level exit (sets player `+$52` (82), read by JT 72 to run the ending at CODE 2 @6106). |
| `$217F` | **CLOSED** as an out-of-range s1index (tag 1, selector 66, s1index 127, 4101 faces, 4064 bytes into the blob). Harmless; skip. |
| Cedar Box clone gate | **CLOSED.** Arm/disarm on `+$144` (324); not rest-gated. Sibling overwrite orphans clones (H2). |
| Creature door behaviour: whether an actively pursuing creature walks through a door at position `<= 512` | **RESOLVED.** Creatures cannot open doors: no door-command writer on the creature tick, and JT 16 @2688 (`cmpi.w #$200` (512), `$2(a2)`) refuses to route through a closed leaf. The walk-versus-path asymmetry is real but is **not** permission: a path computed while the leaf was passable is stepped without a second check, so a creature already moving through an open door keeps going as it closes. That is **staleness**, not an open-door capability. |
| Creature AI | **CLOSED.** Five states (0–4) dispatched at CODE 7 @1434; walk `+$0E`; projectile `+$50`; Manhattan wake (JT 331 is `abs`); no kill score / treasure / drop. `docs/FORMAT.md` **Creature AI**. |
| Shade tables differ per level | **CLOSED.** Every `(resource, variation)` table is identical across levels. The merge made them look level-dependent. Palette variation is the variation field. |
| Window rectangles at 640×480 | **CLOSED.** View 384×288 at (4, 23); messages 384×119 at (4, 336); player 238×184 at (396, 23); inventory 238×223 at (396, 232). High word of a SetRect long is the bottom. |
| w7 as semi vs automatic | **CLOSED.** Random muzzle flash. |
| Class 5 `(on wrist)` collision | **CLOSED as unreachable.** No class 5 item is ever seen equipped. |
| Cedar Box `+$144` expiry | **CLOSED.** Expiry, or a rest while armed, runs JT 227 (the clone). Settled once in the Sep 10 chat and re-opened by mistake later. `tools/check_claims.py cedar_timer`. |
| JT 246 Stalker poke | **CLOSED.** The level-24 guardian’s immunity switch: `$FFFF` on every load, `$FF3F` (guns hurt) when it is the last creature of the twelfth wave. FORMAT **Level 24 and the endgame**. |
| STR# 2001 blanks 8, 9, 13 | **Masks settled.** 8 has no immunities (killable boss, not an obstacle); 9 and 13 are fully immune. Names are the hint book’s. |
| A5 `-$17FA` fifth bank | **CLOSED.** There is no separate bank; the fifth `$1000` allocation is `-$17FA`, used only by the floor/ceiling blit. |
| Negative damage / JT 237 | **CLOSED.** JT 237 is player damage. Creature hits (CODE 7 @2536) subtract the amount, so long shots heal. `check_claims.py weapon_damage`, `creature_hit`. |
| Trigger cases 18–21 | **CLOSED.** All four add 3 to the `+$142` swarm counter. FORMAT **Timed hazards**. |
| Level 24 and the endgame | **CLOSED** from the code: a 12-wave arena, the Nuclear Device (trigger 22 on L17; armable only on L24), the 132-hour deadline and six endings. Not yet played through. |
| Potions and use effects | **CLOSED.** JT 214, FORMAT **Use effects**. |
| Facing 0 = west | **Wrong by 180°.** 0 = east (+X), 128 = south. FORMAT `+0x0752`. |
| Respawn only on rest | **Wrong.** Also every player step (CODE 7 @14254), except on level 24. |
| Creature pathing (“8-cell flood”) | **CLOSED.** JT 16 is a breadth-first search in an 8 × 8 window over cell types only (no walls), with a crowd cost, diagonals split into two steps, ≤ 28 steps and 12 path records; re-run for every creature on each player cell change. Movement (@7392) tests only creatures and the player. `check_claims.py creature_path` matches the code route for route. FORMAT **Pathing and movement**. Port note: the original only enters blocked cells at the 31 diagonal pinches and walks through the six cut secret doors, so the Unity Headless walking through walls into the void is most likely a port issue (the port code was not read here). |
| Ground Floor mesh 390 / 22 against 250 / 20 | **Explained** (Sep 10 chat): the mesher patch that added tag spans and corner chamfers raised the counts on purpose. 250 / 20 is the older baseline. |

---

## Settled this phase (Nov–Dec 2026)

Kept for the record; do not re-open without new bytes.

| Item | Outcome |
|---|---|
| `type_addl` 134 and 135 (L15 (8,27), (4,20)) | **CLOSED.** Inert: the trigger switch has no case for them and nothing else reads them. |
| `+$1B8` (440) monster-frequency poke | **CLOSED.** Behaviour exact: the loop tests each `monster_list` slot but always writes slot 0’s frequency (15). Intent unknowable; copy as is. |
| 11,372 trailing packed bytes | **CLOSED.** Never read: the decoder stops at the declared size. The tails of 192 and 191 decode as more RLE pixel data, most likely the end of an older packing. |
| Renderer: span pipeline and texture mapping | **CLOSED.** JT 195 builds the span list, JT 197 sorts it (CODE 5 @15578) and draws; walls perspective-correct per column, shading screen-linear in 16 dithered bands, sprite translucency for texels 1–15. `check_claims.py wall_texture`. FORMAT **Frame pipeline**. Needed an emulator fix: Ghidra's 64-bit `divs.l` is wrong when the low dividend word has bit 31 set. |
| Sprite skip test vs. index 2 | **CLOSED.** The load remap (CODE 5 @3670, via @4) maps the header `+$12` index (2 in all 50) to texel 0 and every other entry to its palette slot. |
| Renderer: visibility and floors | **CLOSED.** View triangle (JT 194/195), the cell walk's rules, depth sort, occlusion trimming (JT 196), the swarm overlays (JT 24). Textured floors/ceilings (@19976, resources 195–202 by level via JT 170) are switched off in JT 197. `check_claims.py renderer`, `floor_texture`. |
| Automap (Check Map) | **CLOSED.** Needs the Map. Seen-bitmap at world `+$2318`, set only on entering a cell by a forward-cone flood (CODE 7 @10116) 2 / 4 / 6 deep by light; drawn from resource 190 tiles by type with joined walls, centred on the seen area; compass and STR# 2003 legend. `check_claims.py automap`. FORMAT **The automap (Check Map)**. |
| Level-change type 4 | **CLOSED.** Inert: every reader skips types outside 0–3. Four cells on L22. |
| Palette effects | **CLOSED.** JT 199 fades (4-tick steps, 16 ticks per level change each way), JT 203–206 flashes by damage class with an 8-tick step back, the IR goggles' orange tint, a fade to white in the winning sequence. Class 1 hits (and the Green Crystal) shake the view (JT 251) instead of flashing. `check_claims.py palette`. FORMAT **Palette effects**. |
| View window and game start | **CLOSED.** Drag-resizing keeps 4:3, width a multiple of 16 from 128 up to a memory-derived limit (JT 114); the field of view is fixed at every size; Low Resolution halves the frame. Start order: Saved Games (JT 139, modeless) → copy protection (patched out in this copy) → main loop; Begin (JT 77), New Game (JT 78: first empty slot, template, credits), Delete (JT 90 / 82). From reading (Toolbox and SANE calls), not emulated. |
| Game-logic leftovers | **CLOSED.** All 127 small uncited functions in CODE 1–8 read and indexed (FORMAT **Helper index**). New behaviour found: points raise max HP (60 + 20 per 4 points); the fade colours use a different `clut` per level; crystals roll damage; Saved Games repair on open; the preferences checksum; Shift glances and Command strafes. Copy protection and the VBL integrity check are patched out of this copy. Checked: `check_claims.py integrity_checksum` (CODE 2 matches `scri` 156 only with `beq.w` back at @4292), `player_step`, `keys`, `helpers`. |
| Toolbox code | **CLOSED.** All 173 uncited functions that call the Toolbox read and indexed (FORMAT **Helper index**): the game windows and panels, the About box, the dialog filter, the preferences file, start-up checks, menus, the offscreen layer (CODE 9) and the libraries (CODE 10, 12, 13, 16). Found: the arming code the game accepts is **6580334**, not the briefing’s 2870334; Escape never cancels a dialog (Command-period does); a click on a background window also acts; the view dims while paused; `clut` 256 is the About box’s credits. Read, not emulated. |
| Library code | **CLOSED.** The last 41 functions (CODE 12, 13, 14, 16) read: the C library's MPW-style I/O core and drivers, strings, `qsort`, `rand`, `time`, a maths helper. Coverage 100 % of the game's code by the doc-coverage tool's best estimate. Found: the span sort is the V7 Unix `qsort` (not stable), JT 337, not JT 334; the game RNG is seeded inside the copy-protection routine. |
| Citation audit | **CLOSED.** Every bare `@offset` in the docs was checked against the code: about 300 had the segment written in. The tool now ignores `@` inside a word (`u32@0`), and one line of save-file offsets was reworded. Eleven functions had been counted as cited only because an offset meant for another segment happened to land in them (for example the wall drawer's CODE 5 @8202, written bare, was credited to JT 38 in CODE 1); they are now read and in FORMAT **Helper index**. `doc_coverage.py` no longer places a bare offset by searching other segments, checks it against every instruction, not only recorded sites, and counts an offset that continues a list after `CODE n @x` as explicit. Coverage of the game's code is 100 % counting explicit citations only. Found: JT 221 is a record's visible row, not find-parent; JT 13 is the Mouse-mode cursor (`crsr` 500–508). |
| Naming pass | **CLOSED.** The 88 functions (16 KB) that were cited but had no name are read and named, each with a row in FORMAT **Helper index**, so `formats/symbols.tsv` names all 751 functions. The 98 A5 globals the docs never mentioned are accounted for: 87 are globals, now in FORMAT **A5 globals**; ten are jump-table addresses and one is A5 used as a register, which `doc_coverage.py` no longer counts. All 221 globals are cited and named. Found: the IR goggles show the Invisible Wraith and hide the Phantasm (view object mask `+$18`); the Fragmentation cartridge’s wide column ignores walls; level 24’s changes are never stored; CODE 2 @8436 writes a fresh block index into the live row, not the level; the crystal table’s wear and shatter fields; the main loop’s first-run welcome and background warning. |
| Port reference data | **DONE.** `tools/export_reference.py` writes 20 JSON files of known-correct cases (all from models the checks match against the code; `check_claims.py reference` replays samples) to git-ignored `reference/port/`; C# classes in `tools/generated/PidReference.cs`. `docs/REFERENCE_DATA.md`. |
| Interface dialogs | **CLOSED.** Every DLOG/ALRT mapped to its opener. Statistics formulas (`check_claims.py statistics`; the accuracy bonus starts at 60 %, not 50 %), preferences and what reads them, the save-rune rule (JT 230), copy protection and the VBL integrity check (both patched out in this copy: CODE 2 @4292 `bra.w`, CODE 1 @918 `bra.b`), the typed codes (CARNAGE, TURBO, ANYWHERE, RESET, LEFT, RIGHT). DLOG 2009, 5000 and ALRT 27309 have no opener. FORMAT **Dialogs and alerts**. |
| Sound engine | **CLOSED.** JT 95: variants (up to 5 consecutive ids), three channels (player / creatures / world) with a loudness-based interrupt rule, linear distance falloff with a floor of 32, left / right pan from the angle, pitch from the speed mode. Event-to-sound table in FORMAT **Sound**. `check_claims.py sound_mix`. |
| Corpse conversations (`scri`) | **CLOSED.** Bytecode for a six-instruction interpreter (JT 21); keyword match by Ratcliff/Obershelp score above 80 on the last typed word; per-corpse state word at player `+$1B2`; `dark` / `lock` tests. `check_claims.py scri_interpreter`. FORMAT `scri` 128–157. |
| State word bits 2–15 | **CLOSED** (Dec 7): always 0. Nothing sets them (only JT 213 and JT 214 toggle bits 1 and 0; the Cedar Box clone and JT 168 write 0; everything else copies whole records), and all shipped records hold 0, 1 or 2. See FORMAT **State word**. |
| Item id 9 (Red Velvet Bag) | **CLOSED.** A bag of holding: capacity 12,000, and the weight walk (CODE 6 @5634) skips id 9 and its contents. One on L16 at (11, 11), holding a Clear Blue Potion. |
| WDEF 128 | **CLOSED**, its code read (Dec 7). The Saved Games dialog’s frame on System 6: JT 139 passes procID `$805` unless System 7 or later (then 5). Variant 5 is an 8-pixel dialog frame (black outline, 2 white, 2 black or gray when inactive, 3 white) under a 19-pixel title bar with a centred system-font title and, when active, six 1-pixel stripes; the bar is inDrag, the rest inContent; no close, zoom or grow box. The other variants are System 6's standard ones and unused. FORMAT **Layout**. |
| Message-ring STR# remainder | **Closed.** JT 112 feeds: STR# 2002, 2005[0–19], 2015, 2018, and JT 78 C-strings. 1000/1002/1003 are `_ParamText`. 2000/2001 only as `%s` inside 2005. `out/PANEL_STRINGS.md`. |
| STR# 2006[4] M-16 | **CLOSED** as absent: a proficiency row and thresholds, no weapon. Nothing in play writes its `+$66` slot (JT 235 is called only with the weapon table's `+2`, never 4), so it keeps the new game's rank 3. Not a Colt-style crash. |
| JT 225 / 218 / 226 | **CLOSED.** First fitting magazine with rounds in inventory order, descending into containers and weapons (a spare loaded gun gives up its magazine). `check_claims.py autoload_pick`. |
| Gap sweep (Dec 1) | **CLOSED.** Body naming (CODE 7 @3358), Labyrinth pass-2 classes (CODE 4 @7204), the Sentinel shield panel (CODE 7 @4214, CODE 5 @16648; `type_addl` 136–139), death and Revert (CODE 2 @5832, @6976, @3906), mouse steering (CODE 1 @1618), inventory keys (CODE 3 @2190), the swarm mover (JT 22/23). `check_claims.py mouse_steering`. |
| Port gaps 1–33 (Dec 3) | **CLOSED.** The contradictions and the renderer gaps in `docs/PORT_GAPS.md`, settled against the code and written into FORMAT: the level palette build, each tile's colour table, the weapon's colours, trig and tangent tables, clipping, the `$200` bias, wall u / v / shade stepping, span header and sort keys (V7 `qsort` read, not yet run), occlusion, the walk's diagonal, door art, secret doors (one face), tint spans, billboards, sprites, translucency, the `$2000` floor-decal bit, the weapon overlay, floor dither, the LFSR, low detail, the swarm. Found and fixed: walls are stored column by column, and `extract_256.py` now draws them that way (its wall images were transposed; a game screenshot confirms the new reading); `export_256_indices.py` now cuts the shade LUTs from the level palette (47 of the 51 pairs other than resource 128 changed; 128 gets one per level). |
| Port gaps 34–63 (Dec 3) | **CLOSED** by reading the code; not yet run. Movement and collision timing, the world tick and entering a cell, doors, trigger items, creature states, pain, death and the splash, missiles, respawn, the level 24 waves, the draw wake, damage depth, hitscan modes, the empty gun, promotion, the player window, statistics, window layout, clock, message ring, endings, the Labyrinth's pass 2, corpse word ties, DATAINIT, a new save file. FORMAT was wrong on the corner lines, creature states 0 / 1, projection rounding, the missile catalog fields, respawn, the wake, the window layout and `dpin` 128's writes; see JOURNAL 2026-12-03. |
| Port questions, the 15 blocking (Dec 5) | **CLOSED** by reading the code; not yet run. `docs/PORT_GAPS.md` §10 sorts the port's 142 open questions; its 15 blocking items (and 170, 173) are written into FORMAT: Labyrinth exit pictures, first-take scoring, Search's take line, Sentinel and immune hits, the reload sound, inventory moves (JT 212), bare names from JT 209, Examine's text, the winning sequence's palette, New Game's slot, the Save dialog, ALRT 1001 and Quit, creature sound positions, the pulse's silent hits. Play checks in `docs/PLAYTEST.md`. |
| Port questions, FORMAT fixes (Dec 6) | **CLOSED** by reading the code; not yet run in play. The 11 FORMAT-fix items of `docs/PORT_GAPS.md` §10, minor items 94, 118 and 196, and player `+$338`: Labyrinth loop order and step 8, the stored level 13 rebuilt from seed 1, JT 173 and JT 185 rows, the −$9A0 table, unreached t2 records (level 14 full), the Red Velvet Bag's weight, JT 237 and the shield, the statistics wrap, the arming dialog (DITL 2006), the decode wording, the About box frame. Reference cases `keys` and `player_step` added. |
| The door-500 clip (Dec 12) | **CLOSED** by running the game's code; not seen again in play. Creatures blocked the player, not the door. Door 0 on Ground Floor at position 500 lets the player through when nothing is awake, and so does 512; 513 stops it. One frame facing the door wakes the creatures in view, among them a Ghoul asleep just past it. With the world tick running they come through the half-open door, and the creature revert (CODE 7 @3242) stops the player, usually inside the door cell. FORMAT **Creature revert**; `check_claims.py door_500`, `tools/door500_sim.py`. |
| Port questions, minor (Dec 7) | **CLOSED** by reading the code; not yet run in play. The other 94 minor items of `docs/PORT_GAPS.md` §10, so every item 71–212 is settled. The port is wrong, at least in part, on 34 (the arming dialog's order, the armed device left as scenery, the About credits, the View's 4:3 zoom standard state, #555555 group frames, the wait for 10710 after a win, the pod's cause 20, a creature's step refused at exactly 425 from the player); 15 cannot happen. FORMAT fixed on the object table (no free list), A5 `-$1BCE` (TURBO, no run key), the Colt .45 (Use refuses it) and Check Map's columns. 13 play checks in `docs/PLAYTEST.md`. |

---

## Still open

Everything here needs the original running, or is not a question
the code can answer. `docs/PLAYTEST.md` lists what to look for.

| Item | One line |
|---|---|
| STR# 2001 types 8, 9, 13 | No in-game names. Masks settled (see Corrections). Not seen in game for this project; see `docs/PLAYTEST.md`. |
| Long-range shots healing | Settled in code (CODE 7 @2536 subtracts a negative amount); not yet seen in game. See `docs/PLAYTEST.md`. |
| Original chrome run | Settled in code: the remap (CODE 5 @3196) runs before the plant (@3214), so the chrome keeps indices 106–120 and shows the level’s fade colours, nearly black on Ground Floor; dialogs show it blue (`clut` 128). Not yet seen in game; see `docs/PLAYTEST.md`. |
| Emulator tick rate | A host question, not a code one: port fire rates match the table and an emulator looked slower. The game drops a VBL that arrives while its accumulator is full (FORMAT **Player movement**), so a host that delivers VBLs in bursts runs it slow. |

The smaller unknown that stays open in `docs/FORMAT.md`: why Carlos’s
corpse has `type_addl` 200 (no conversation, its own map tile 25).