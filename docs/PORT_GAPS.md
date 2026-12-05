# Gaps in FORMAT for a port

Places where someone writing new code from `docs/FORMAT.md` alone
would have to guess. The port (`Pathways-Into-Darkness-Source`) may
not use decompiled code, so each of these is settled here, against
the original's code, and then written into FORMAT.

**Status (5 December 2026).** All 70 items are settled against the
code and written into FORMAT; each ends with an arrow naming the
FORMAT section. Items 34–70 were settled by reading the code; most
are not yet checked by running it. Items 64–70 came from the port on
5 December 2026 (FORMAT line numbers there are at commit `3806dbf`).

Sources: the port session's list (marked **port**), and a read of
all of FORMAT on 3 December 2026. Line numbers are FORMAT's at commit
`90ebc1e` and will drift. Items marked **checked** were confirmed
against FORMAT's own text. The rest come from reading the doc, and
have not been checked against the code yet; a few may turn out to be
simple once the code is read.

**Blocks** = a port cannot match the original without it.
**Minor** = small visible difference, or a rare case.

---

## 1. FORMAT contradicts itself (fix first)

1. **Player passability.** L406: "`blocks_movement` is true only
   for wall type 32". **Player movement** (L3218 ff.) says the player
   is stopped only by JT 161 cells (closed doors, pillars), active
   Sentinels and void faces, and never reads wall words. The L406
   rule is the old flood model. Also, the player's test for secret
   doors (`type_addl >= 4`, L589) has no code site. **Blocks.**
   **checked**
   → Fixed: **Player movement**, **Secret doors (nibble 5)** under **Doors**.
2. **Points.** L1342 and L1617 say a drop subtracts the item's points
   ("credited while carried"). **Score** (L3921) says points count
   once per item id and are never taken back. **Blocks** (score, max
   HP). **checked**
   → Fixed: **Score**, the `+0x06FE` row, catalog w2.
3. **s1 width and height.** L1162–1164 says `i16[4] == k × height`,
   `i16[5] == k × width`. The data shows the reverse (133 tile 0 is
   305 × 795 = 5 × (61 × 159)), and it contradicts L1160. **Minor**,
   but it could swap a port's sprite axes.
   → Fixed: s1 `i16[4]` / `i16[5]` = k × tile size.
4. **Wall texel layout.** L1200–1216 says texels are row-major,
   `(HEIGHT, WIDTH)`, `src[y × width + x]`; L1121 says a texture's
   first row in memory is its bottom one. The wall drawer reads the
   same bytes as columns. FORMAT should give the drawer's indexing in
   one sentence. **port**
   → Settled: **How the drawers read s3**. Walls are column-major, sprites row-major. `extract_256.py` drew walls transposed; fixed 3 December 2026.
5. **The ending's dialog.** L4994 lists DLOG 2009 as an unused
   leftover; L3437 and L5005 say 2009 shows the ending text. **Minor.**
   → Fixed: ALRT 2009 through JT 289.
6. **Creature damage.** L4349 and L4587 say "JT 150 remainder /
   `+$3E`"; the helper row (L5560) says `random % +$3E`. **Minor.**
   → Fixed: `+$3C` + (JT 150, zero-extended) mod `+$3E`.
7. **Shade fill formulas.** The helper rows for CODE 5 @4332 and
   @4544 (L5515–5516) read differently from the "/14" formula at
   L2255. **Blocks** (shading).
   → Not a contradiction: @4044, @4332 and @4544 fill different banks (**Remap banks**).
8. **Old Unity terms.** L1106 and L1112 name the old Unity port's
   shader passes (`_ClipPadding`, `_Cutout`) as if they were the
   original's rules. **Minor.**
   → Fixed: the Unity terms are gone.

## 2. Rendering (the port's current milestone)

### Palette and colours

9. **Palette collection order.** L2264: colours are "collected by
   CODE 5 @2986 from the unique 6-byte RGB records of every loaded `.256`".
   Missing: which collections are loaded on each level, in what
   order, and how CODE 5 @3884 groups them into runs. The port takes
   the order from `tools/export_256_indices.py`, which nothing checks
   against the game. **Blocks.** **port**
   → Settled: **The level palette**.
10. **Which colour table a shape uses.** L1091–1094 and L1309 call
    `record_index % table_count` a hypothesis. The runtime rule is
    probably the cache slot's variation (CODE 5 @3586, @3670), but
    nothing says which variation creature, item (128) and weapon
    collections get. **Blocks.**
   → Settled: **Which colour table a shape uses**.
11. **The weapon's colours.** The Helper index row for JT 182
    (L5503) says the readied weapon's art does **not** join the
    palette: its colours are matched to existing entries (@3670). The
    **Weapon overlay** section never mentions this, and the matching
    rule (exact match, nearest colour, which metric) is missing.
    **Blocks.** **port**, **checked**
   → Settled: **Colours** under **Weapon overlay**.

### Geometry and projection

12. **Trig tables.** L1393–1403, L2063, L3210–3213. Only the four
    cardinal entries of the 512-word cos/sin tables are given. Also
    missing: the formula, scale and rounding for the other 508; the
    arctangent table at A5 `-$1A96` (size, contents); and JT 148's
    lookup and octant rule. Every projection, movement step, creature
    heading and sound pan depends on them. Cites JT 147 (CODE 4 @822, @840,
    @878), JT 148 (CODE 4 @1028). **Blocks.**
   → Settled: **Trig tables**, **Arctangent** (run once in the emulator; no `check_claims.py` check yet).
13. **Clipping arithmetic.** L2738: CODE 5 @16030 "moves a clipped
    endpoint onto the side plane and returns the fraction". The
    arithmetic (scale, rounding) is missing. **Blocks.** **port**
   → Settled: **Clipping (CODE 5 @15682)**.
14. **The `+$200` bias on Y.** L2085–2093: Y adds it "only on the
    `d7 < d6` branch". `d7` and `d6` are never defined in terms a
    port has, and the branches' flip of `+$18` / `+$1C` / `+$20` is
    not spelled out. **Blocks.** **port**
   → Settled: the **ANOMALY, PRESERVE** paragraph under projection.
15. **Wall u scale and v stepping.** L2753 and L2767: with `+$1C` =
    `$10000` for a full face, `u >> 16` can only be 0 or 1. Missing:
    where u is multiplied by the tile width, with what rounding; the
    v start, the v step, and v when a column starts above the view.
    Cites @5708, @5990, @8128. **Blocks.**
   → Settled: **Texture mapping** (u checked by `check_claims.py wall_texture`; v read only).
16. **Shade band clamp and step.** L2224 and L2233: does the clamp to
    15 also zero the fraction? If not, band 15 plus a fraction reads
    row 16. Is the step over clipped or unclipped x, and what happens
    when x2 = x1? Cites @5708, @6230–@6312. **Blocks.**
   → Settled: **Distance shading**.

### Draw order and visibility

17. **Spans: types, sort keys, layout.** L2586–2587, L2727–2729.
    - Missing: what makes a span type 1 or type 2, and which emitter
      (door faces, chamfers, secret door, Sentinel panel, billboards,
      weapon) sets which.
    - Is type the major sort key?
    - What "mean depth" is for a wall and for a billboard.
    - What the comparators return on ties (V7 `qsort` is unstable).
    - Whether "left screen x" is `+0` or `+4`.
    - The 16-byte span header is never laid out.

    Cites CODE 5 @15550, @15578, @14006. **Blocks.**
   → Settled: **Span header**, the JT 337 note (qsort read, not yet run).
18. **Occlusion boundaries.** L2595–2601. Missing: whether the inside
    test is inclusive; the exact new end; which depths are compared;
    which way the extra column goes; the overhang case. Cites CODE 5
    @10836. **Blocks.**
   → Settled: **Occlusion (JT 196)** (checked by `check_claims.py renderer`).
19. **Chamfer diagonal in the cell walk.** L2581–2583: the table at A5
    `-$177E` is not listed. Missing: which corners go with each step,
    which diagonal is queued, whether that cell gets the row and seen
    tests, and whether "seen" is set when a cell is queued or when it
    is taken off the queue. Cite @12052. **Blocks.**
   → Settled: **The walk** (checked by `check_claims.py renderer`).
20. **Span pool overflow.** The 100-span limit is only in the Helper
    index (L5522). What CODE 5 @14006 does when the pool is full is
    not given. **Minor.**
   → Settled: **Frame pipeline** step 1. Nothing checks the limit; whether any view reaches 100 is still open.

### Doors, secret doors, secret exits

21. **Door art.** Which collection door descriptors use. On all 25
    levels the door table's "unknown" word `+0` (L513–518) matches
    the level's wall art, so it is very likely the selector. `+$E` is
    undefined too. **Blocks.** **port**
   → Settled: **Doors** (door table).
22. **Secret doors.** L589–593 and L2643 say "drawn as a normal wall
    via CODE 5 @13440", but not which faces or which art CODE 5 @17146
    passes. **Blocks.** **port**
   → Settled: **Doors** (one face on edge `type_addl`), **Wall geometry** (edge order).
23. **Secret exits and the Sentinel panel.** The dispatch table
    (L2642) gives CODE 5 @16912 with no description; the geometry is
    only in the Helper index (L5525). Open questions:
    - What does "descriptor 0" draw on levels whose art is not
      resource 192?
    - Which endpoint comes first?
    - How is a face seen from behind drawn?
    - Does the "last flag" path skip texel 0?

    The Sentinel shield panel (@16648) is not in the table at all.
    **Blocks.**
   → Settled: **Tint spans**, **Screen tints**.

### Sprites and the weapon

24. **Billboard screen rectangle, depth and shade.** L2646–2664.
    Missing: the horizontal extent (centre column and half-width);
    how bottom and top become screen rows (scale, bias, rounding);
    the sort depth; the source of the sprite's single shade band;
    what "no vertical clip" does off screen. Cites CODE 5 @17454,
    @17522–@17650, @1454. **Blocks.**
   → Settled: **Billboards**.
25. **Sprite drawer stepping and clipping.** L2803–2805. Missing: the
    start value and rounding of the texture-x table; on-screen width
    (+1 or not); the offset when JT 196 trims a span or the screen
    clips it; v for rows above the view; the first entry of a
    mirrored table. Cites @5038, @8624. **Blocks.**
   → Settled: **Sprites and translucency**.
26. **Translucency.** L2808–2811. Which of the six remap banks it
    uses; what "the shape's byte `+8`" is (s1 `+8` is the width);
    how any span picks its bank (selectors 1–5 have no stated role,
    L2280–2287). Cites @8908, @4332, @4544. **Blocks.**
   → Settled: **Remap banks**, **Translucency**.
27. **The s1 `$2000` bit.** L740–741, L1197. Set on the save rune
    (128 s1 0) and the stars (163 s1 0/1), all with negative lift.
    Probably drawn flat on the floor; the doc never says. Cite CODE 5
    @1454. **Blocks** for those sprites.
   → Settled: **The s1 `$2000` bit**.
28. **Weapon overlay.** L2699–2704. Do 384 and 288 become 272 and
    204 in the small view? Missing: span type and depth, shade band,
    whether translucency applies, what is drawn when `+$198` =
    `$FFFF`. And `rng % w13` picks the frame, but JT 150's return
    (signed? masked?) is not given (L3363–3371). **Blocks.**
   → Settled: **Weapon overlay**, **Global RNG**.

### Dither

29. **Floor and ceiling dither.** L2406–2440. Missing: which bit of
    the nibble goes to which of the four pixels, set bit → high or low
    index, and the phase formula for the lower range ("phase from the
    far edge"). **Blocks.** **port**
   → Settled: **Floors and ceilings**.
30. **Dither LFSR.** L2821–2825. Missing: XOR only when the shifted-out
    bit is 1; compare before or after the step; signed or unsigned;
    pixel order on walls; whether it steps on skipped and translucent
    texels. Cites CODE 5 @7998, @8118, @8128, @8624, @8908. **Blocks.**
   → Settled: **Dither LFSR**.

### Effects and options

31. **Eye-height jitter in the view shake** (L2959). No formula or
    range. **Minor.**
   → Settled: the view shake's eye-height jitter.
32. **Swarm sprites** (L2610–2611). Height range, start x, size,
    entry layout. **Minor.**
   → Settled: **Screen overlays (the swarm)**.
33. **Low Resolution drawers** (L2816–2817). Which texel and shade
    each 2 × 2 block samples, odd ends, LFSR per block. **Minor**
    (a shipped option).
   → Settled: **Low detail (Low Resolution)**.

## 3. Movement and collisions

34. **When collisions are tested.** L3133, L3218. The VBL moves the
    player unchecked; the world tick (JT 248 → CODE 7 @9982, @11914)
    then tests the step from the old position (`+$56`). Both facts
    are only in the Helper index. Also missing: how often JT 248 runs
    per VBL. **Blocks.**
   → Settled: **When the step is tested** under **Player movement**. The VBL moves the player and tests nothing; JT 248 tests one move per tick, covering 2 to 14 VBL steps.
35. **Key order within one VBL.** L3164–3165. The order of all 26
    key-table entries; turn before or after the move; same action on
    two keys; forward plus back; whether forward and strafe are
    separate JT 145 calls. Cites CODE 1 @998, @1070–@1606, A5
    `-$1B98`. **Blocks.**
   → Settled: **One VBL’s keys** and the key table under **Player movement** (checked by `check_claims.py keys`).
36. **45° corner keep-out.** L3239–3242. When it applies, how the
    point is moved (which axis, rounding), the line forms for
    north-east and south-west. Also "the step moves closer" in the
    @3242 revert (L3247): strict comparison? **Blocks.**
   → Settled: **Void keep-out** and **Creature revert** under **Player movement**. FORMAT had the north-east and south-west lines as `x + y`; they are `x − y = 615` and `y − x = 615`.

## 4. The world tick, doors and triggers

37. **Order of the per-tick update.** L4040–4041, L3892, L4370.
    - The order of the player step (and JT 250), crystal discharge,
      firing, the creature ticks (slot order; a slot removed
      mid-loop), the projectile step, doors, the pulse, the clock,
      the Sentinel countdown and JT 238.
    - Whether the tick runs when JT 8 returns 0.

    Cite CODE 7 @9242. **Blocks** every system.
   → Settled: **The world tick (JT 248)**. TURBO doubles the whole tick, not only the fire rate.
38. **Order of steps on entering a cell** (JT 250, CODE 7 @9670).
    L611, L3639–3641, L3895–3896. The order of the automap mark, the
    trigger, the level change, auto-pickup, creature range, respawn
    and first-time alerts. It decides the order of the messages, and
    whether an item a trigger creates is taken on the same step.
    **Blocks.**
   → Settled: **Entering a cell (JT 250)**. A trigger's item is not taken on the step that makes it; trigger 130 has no case.
39. **Door ticker end conditions.** L505–507. Does command 1 clamp at
    0? Does the command reset to 0 on arrival? Cites CODE 7 @15230,
    @15270–@15280. **Blocks.**
   → Settled: the ticker paragraph under **Doors**.
40. **Key doors.** L555–559. Is the key looked for only at the top of
    the inventory or inside bags too? Does @14142 check that a
    neighbour is a door before passing its `type_addl`? **Blocks.**
   → Settled: mechanism 1 under **Doors**. Keys count inside closed containers; L18 (8,9) and (14,13) each open two doors.
41. **Items a trigger creates.** L3413–3415, L3529–3531,
    L3596–3599: the object flags and in-cell position JT 168 (CODE 4
    @5570) gives the Nuclear Device, the Alien Gemstone and the Violet
    Crystal. The flags decide auto-pickup or Search-only. **Blocks.**
   → Settled: **Items the game makes** under **Pickup, drop and Search**. Flags `$0007`, cell centre: auto-pickup, on a later entry.
42. **Object flags `$2000` and bits 4–7** (L1552). Tested, never
    explained. **Blocks** if a reachable path reads them.
   → Settled: the flags row of the object table, and **Projectiles** (`$2000` delays a missile's hit on the player).

## 5. Creatures

43. **States and attacks.** L4429–4430, L4469, L4585.
    - What moves a creature from state 0 to 1 (CODE 7 @6872) and back
      (@6678).
    - How runtime `+$08` grows, and what it resets to after an
      attack.
    - The order of the attack gates.
    - How the line-of-sight ray (CODE 7 @5450) steps.
    - Whether the animations loop.
    - What `+$3B`, `+$4E` and `+$56` do.

    **Blocks.**
   → Settled: **States 0 and 1**, **Gates**, **Sight ray** under **Creature AI**. FORMAT had states 0 and 1 swapped: 0 walks (`+$28`), 1 stands (`+$22`).
44. **Pain and death.** L4327–4334, L4432–4441, L4599.
    - The pain timer's start value.
    - When the pain roll happens.
    - What `+$0C` gates.
    - When CODE 7 @8280 runs.
    - Whether the object is freed or left as a body, and which body
      frame shows.

    **Blocks.**
   → Settled: **Pain**, **Death** and **Class `$20`** under **Death and respawn**.
45. **Death-proximity splash** (L4330, `+$12`, JT 237). What triggers
    it (distance metric, threshold), what `+$12` is, when it fires.
    It damages the player. **Blocks.**
   → Settled: **Death splash**. It fires at the killing hit, within 768 octile.
46. **Creature projectiles.** L4237–4243.
    - Is damage rolled at launch or at impact?
    - The 16-byte record layout.
    - What the two frame periods animate.
    - What happens when all 6 slots are full.
    - How the step (CODE 7 @354) applies the void and pillar stop.

    **Blocks.**
   → Settled: **Projectiles**. Damage is rolled at impact.
47. **Respawn.** L4605–4610.
    - One RNG draw per slot or per call.
    - Slot order, and whether more than one slot can spawn per call.
    - The placement search (radius, tries, what "empty" means, the
      point in the cell).
    - What "cap 12" counts.
    - How flag 0 and flag 1 differ.

    Runs on every step. **Blocks.**
   → Settled: the respawn paragraph. One roll, a weighted pick of one slot, placed exactly R cells out; 12 is the active list, not a respawn cap.
48. **Level 24 waves.** L3503–3505, L3520–3521.
    - Which of the 29 cells get the 10–19 creatures, in what order,
      and at which point.
    - What happens at the limits.
    - What "fewer than two remain" counts.

    **Blocks.**
   → Settled: the level 24 waves. (14,16) is skipped but counted, so waves of 13 or more place one fewer.
49. **Draw wake order** (L3382, JT 242). Before or after the object
    mask, the near clip and the screen cull? It decides whether an
    Invisible Wraith wakes without the goggles. **Minor.**
   → Settled: **Wake by drawing**. JT 242 runs before every cull, so an unseen Invisible Wraith wakes.

## 6. Weapons

50. **Distance for damage.** L4119–4120, L4250–4251. `cells =
    distance >> 10`. Which distance (span depth, Euclidean, octile),
    measured from where (`+$56` or the shaken view)? The same applies
    to the knife's 853 reach. **Blocks.**
   → Settled: **Depth** under **Damage**. The distance is the target's span depth from the last frame drawn; FORMAT's projection rounding was wrong (each product is shifted before the add).
51. **Crystal hitscan modes.** L4131–4147. The crystal table uses
    modes 1 and 3; `shot_mode` (L5581) defines only 0, 2 and 4.
    Missing: the Violet crystal's column width, and what "a discharge
    that does nothing" means. **Blocks.**
   → Settled: **Hitscan modes** under **Fire path**.
52. **Empty gun.** L4072–4082.
    - Does the rest of the fire step run on a click?
    - Can a later press retry autoload?
    - What happens when the rounds owed exceed the rounds left?
    - What does "end the animation" write?

    **Blocks.**
   → Settled: **Empty gun** under **Fire path**.
53. **Proficiency promotion** (L1951–1956). `>=` or `>`, and the rank a
    first hit below the lower threshold writes. **Minor.**
   → Settled: **Promotion** under **Weapon proficiencies**.

## 7. Interface and endgame

54. **Player window bars and Progress text.** L4728–4732,
    L4814–4819.
    - How the bars are drawn: frame, colours, fill arithmetic, text
      position.
    - The Progress text box's rectangle.
    - The second `%d` of the treasure figure.
    - Which row holds what: L1946 and L5390 disagree.

    **Blocks.**
   → Settled: **Bars**, **Rows** and **Progress sentence** under the player window. Power draws no text; rows 6 and up are the proficiencies.
55. **Statistics screen.** L5042–5049.
    - The Accuracy box's rows and format.
    - How overall accuracy is computed.
    - What writes Damage Taken (`+$BA`).
    - Whether the Carnage count includes types 8, 9 and 14.

    **Blocks.**
   → Settled: **Statistics (DLOG 2004)**. Types 8, 9 and 14 are left out of the Carnage total.
56. **After an ending.** L3437–3451. What follows each ending (does
    the game go on, close, or show the death alert; where JT 143
    comes in), and whether the time comparisons are strict.
    **Blocks.**
   → Settled: **Escape and the six endings**. Every ending closes the game, shows the statistics and opens Saved Games; nothing is saved.
57. **Default window rectangles** (L4682–4696, L4859–4864). Only the
    640 × 480 result is given; the formula from the screen size and
    the `cmpi.l #$200` width test are not. **Minor.**
   → Settled: the window layout. FORMAT's 640 × 480 table left out the menu bar (20 pixels on the main screen).
58. **Messages clock** (L4736–4739, L4839). The 12-hour conversion and
    the day-name index. **Minor.**
   → Settled: the clock paragraph. It shows only while the Digital Watch is worn.
59. **Messages ring** (L4791–4793). Are lines over 79 characters cut?
    Does an append scroll to the newest line? **Minor.**
   → Settled: the Messages ring paragraph.
60. **Labyrinth pass 2** (L3574–3586, "not modelled"). Cell order and
    range; the tables at A5 `-$1A7E` and `-$1832` are not listed.
    **Minor.**
   → Settled: step 3 of **The Labyrinth generator**. Pass 2 rewrites only edge words; it reproduces all 1,984 edge words of the shipped L13.
61. **Corpse word matching** (L900–905). Which run wins when two
    common runs are equally long. **Minor.**
   → Settled: step 4 of **Matching what the player types (op 3)**. The earliest equal run wins.

## 8. Data files and saves

62. **DATAINIT packing** (L203–221). The skip is `(byte & $F0) >> 3`;
    when both nibbles are 0, the count is read before the skip; a
    count read from the stream is not doubled; each repeat copies
    fresh bytes; 14- and 21-bit values are big-endian. Tables FORMAT
    never lists can only come from this expander. Cites CODE 11 @94,
    @190. **Blocks.**
   → Settled: **Packing format**. The skip is `(byte & $F0) >> 3`; `tools/expand_datainit.py` was right.
63. **A new Saved Games file** (L766–777). Where the three writes
    land, the source of the second, and the initial header; the sizes
    add up to 259,436, not 258,340. Cite CODE 2 @9262. **Minor** for
    play; **blocks** a byte-compatible save.
   → Settled: **`dpin` 128**. Four writes; the file is 258,340 bytes.

## 9. Port blockers (5 December 2026)

The port could not guess these, so each feature was missing until
FORMAT gave the rule. **port**

64. **How a readied crystal charges.** L2054 names crystal charge as a
    job of the timed-effects pulse (CODE 7 @12696); **Timed hazards**
    (L4175) had no row for it. Missing: how much `+$194` grows per call
    and from which delta, whether it stops at word 2, whether it needs
    `+$192`, whether it runs on a rest, when JT 108 redraws. **Blocks**
    (crystals, and so the Yellow Crystal's conversations).
   → Settled: **The timed-effects pulse**, block 6, and the `+$194` row
   of **Timed hazards**. The raw delta (not JT 248's), halved by the
   Amethyst Ring and doubled by the Ruby Ring; it stops at word 2; only
   with a crystal readied and never on a rest; JT 108 on every charging
   call, JT 105 when it fills.
65. **Rest.** L2042–2062. Missing: how much JT 249 heals and from
    what; what player `+$12E` is and whether the clock moves; what
    DITL 2000's item 1 draws with `ppat` 128; what ends a rest besides
    Stop and what keys do; the pulse with flag 1 in full. **Blocks**
    (the Rest dialog).
   → Settled: **Rest** and **The timed-effects pulse**. Each step
   heals `((max + 3) / 6) × q / 25200` in the pulse (q 12,600 with the
   Red Cloak), moves the clock 25,200 ticks, and adds 25,200 to
   `+$12E`, a rest-time total nothing reads. Item 1 is a scrolling
   striped bar. A rest ends on Stop (Return, Enter, Command-period,
   S), a hit, full health or a timed death. JT 187's rest-dialog
   palette was wrong in FORMAT (Disproven).
66. **The new-game lines.** L6282: offsets, encoding, beep or not,
    other posters. **Blocks** (the new game's Messages).
   → Settled: step 4 of **New Game** under **Starting a game**. Six
   posts through JT 112: CODE 2 @7696, @7652, @7612, @7576, @7552
   and the empty string at CODE 2 @7550, NUL-terminated Mac Roman;
   only New Game posts them.
67. **The Speak dialog's picture** (DLOG 2001, DITL 2002 item 3).
    L6674 and Open question 3. Missing: what JT 92 writes at A5
    `-$1ABE` `+4`, and how it is drawn. **Blocks** (the picture in
    conversations).
   → Settled: **The picture** under **Running a conversation**. The
   descriptor of the first corpse object (tag 6, selector 28, 32, 33
   or 37) in the player's cell, else `$C000`; drawn by CODE 2 @14010
   on black, fitted and centred in the item inset by 5, srcCopy, no
   shading table.
68. **The level change's arrival, and the message beep.** L3752–3758,
    L3559. Missing: when 10245 plays and what "twice" means; the
    arrival message; the facing; which posts beep; when CODE 3 @14266
    plays 10040. **Blocks** (the level change's sound and message, and
    the beep).
   → Settled: **Changing level** (new), the 10040 and 10245 rows of
   **Which sound plays when**, **The beep** under **Messages window**,
   and **Typed codes**. 10245 once, for types 2 and 3; STR# 2005[15],
   [16] or [17] by type, posted only on a change to another level;
   facing from the arrival-facing table; only Search's nothing-found
   line beeps; H, J, K in the View are a left/centre/right speaker
   test. Also found: the typed codes take Control-letters, and the
   main-row digits (not the keypad's) go to JT 259 (Disproven).
69. **The Saved Games screen's band** (L6263, L6635). Missing: colour,
    width, position, CopyBits mode and colours with no level loaded.
    **Blocks** (the band and wordmark).
   → Settled: **The banner** under **Dialogs and alerts**. FORMAT was
   wrong: Saved Games has no band. JT 73 is every other dialog's
   banner: black, the portRect grown by 4, 30 tall (the top 26 rows
   of content), the wordmark srcCopy at (6, 1), no shading table.
70. **Labyrinth step 7 against the stored level 13.** The stored level
    13 has no creatures and its decoration follows the wall pass's
    draws directly, but FORMAT runs step 7 (20 Shocking Spheres) before
    step 8. Also how step 7 picks a cell. **Minor.** **port**
   → Settled: step 7 and **The stored level 13 does not include step
   7** under **The Labyrinth generator**. The code runs step 7 then
   step 8 (CODE 4 @4368, @4372), both from JT 150, so the stored level
   was made without step 7. The cell is two draws mod 32, redrawn
   until it is empty floor; the sphere goes at the cell's centre.
