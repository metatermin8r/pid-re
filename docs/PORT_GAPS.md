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

**Section 11 (10 December 2026)** settles what the port still listed
after that, items 213–224. The port is wrong on 214, 215 and 222.

**Section 10 (5 December 2026)** sorts the port's 142 further
questions, items 71–212: 15 block a faithful port, 13 are already
answered in FORMAT, 11 are FORMAT fixes, 4 are the port's own choices
and 99 are minor. The 15 blocking items, and minor items 170 and 173,
are settled by reading the code and written into FORMAT. On 6 December
2026 the 11 FORMAT fixes and minor items 94, 118 and 196 (three places
where FORMAT contradicted itself) were settled the same way, with the
open part of item 123 (player `+$338`). Of these, only item 72's
reference cases were run through the game's code (`check_claims.py
keys player_step reference`). On 7 December 2026 the other 94 minor
items were settled the same way: the port is wrong, at least in part,
on 34 of them, 15 cannot happen with the shipped code and data, and 12
leave a part to a play check (`docs/PLAYTEST.md`). The 13 items
already answered in FORMAT and the 4 port-only choices needed no more
reading.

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
   → Settled: **Trig tables**, **Arctangent** (checked by `check_claims.py creature_attack`).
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
   → Settled: **Frame pipeline** step 1. Nothing checks the limit, and real views pass it: level 6 makes 105 spans with the goggles on (`check_claims.py span_pool`), and 108 with creatures moving; fights elsewhere stay at 82 or under. A port must not cap the list at 100; this one allows 2048.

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

## 10. The port’s open questions (5 December 2026)

The port’s `CLAUDE.md` lists 142 questions for pid-re, each one a place
where the port made its own choice (marked ACCOMMODATION in its code).
They are numbered 71–212 here in the port’s order, and sorted by reading
FORMAT only. The 15 blocking items, the 11 FORMAT fixes and all 99
minor items were then settled against the code; each ends with an
arrow naming the FORMAT section and saying whether the port is right.
Each gives the area, the line in the port’s `CLAUDE.md` that has the
full question and the port’s choice, why it is in its class, and the
FORMAT sections that bear on it (line numbers at commit `e9e8bad`).

| Class | Items |
|---|---|
| Blocks | 15 |
| Already answered in FORMAT | 13 |
| FORMAT to fix or extend | 11 |
| Port-only choices | 4 |
| Minor | 99 |

### Blocks (15)

The port can be told apart from the original in ordinary play until
these are settled.

- **81. Which exit picture, and where placed.** Labyrinth generator;
  port L463. Seen on every Labyrinth visit. FORMAT names $CF80/$CF81 and
  CODE 4 @5092's flags 7 and centre option, but not which exit gets which, nor
  CODE 4 @5266's position. The port follows the stored level 13 block. FORMAT:
  Labyrinth step 5, L4748–4752; CODE 4 helpers, L7174.
  → Settled: step 5 of **The Labyrinth generator**. By exit index (the
    call sites pass it): exit 1 gets `$CF81`, the others `$CF80`, at the
    cell's centre with flags 7. The port is right.
- **88. Sound 10510 on 0-point first pickups.** Items; port L488. Most
  items are worth 0 (44 points in all; the panel's “of 41” is a constant,
  see FORMAT **Score**); whether their first take plays
  10510 is heard every game. FORMAT says only "when an item scores".
  FORMAT: Pickup, drop and Search, L5101–5111; Which sound plays when,
  L3802.
  → Settled: **Points raise max health**. The id's bit is set first;
    only an item with w2 ≠ 0 plays 10510, adds points and raises max HP.
    The port is right.
- **89. Search take: sound and taken line.** Items; port L491. Sound
  answered: 10330 belongs to auto-pickup (agrees: none). Whether
  Search's take posts "%s taken." is open, and most corpse items come by
  Search. FORMAT: Which sound plays when, L3800; Search, L5113–5118;
  CODE 2 helpers, L7028.
  → Settled: **Taking** and **Search**. JT 216 posts “%s taken.” itself,
    with the bare name; Search adds no sound and no ALRT 2008. The port
    must post the line.
- **97. Immune hits; Sentinel hit's return value.** Creatures; port
  L517. Sentinel non-class-1 return decides whether a shot stops there
  or hits a creature beyond, and its accuracy count. Immune part: FORMAT
  says @2536 "ignores" such hits, likely agreeing. FORMAT: Hitscan
  modes, L5469–5476; Immunity, L5692–5697.
  → Settled: **Hitscan modes** and **Immunity**. A non-class-1 hit on a
    Sentinel becomes class `$40` for 0 and returns true: pain sound
    10600 every time, flinch and panel only when pain starts. Other
    immune creatures take the hit silently (true). A hit taken ends a
    mode 0, 1 or 4 shot and counts for Accuracy. The port is right; it
    should add the Sentinel's sound, flinch and panel.
- **105. Where reload sound w5 plays.** Weapons; port L541. FORMAT names
  w5 but gives no call site. Reloads happen every game, so a wrong site,
  or a sound on a failed autoload, would be heard. FORMAT: The weapon
  table L5200; Which sound plays when L3784.
  → Settled: **Reload**. Only autoload's load plays w5 (CODE 7 @18738);
    a failed autoload, the knife and a magazine put in by hand play
    nothing.
- **117. JT 212 move: linking, codes, fill count.** Interface; port
  L575. FORMAT gives "before the row under the pointer" and codes 2,
  −19, −20, but not whose child the record becomes. Drags happen every
  game and decide where items go. FORMAT: CODE 3 helpers
  `inventory_drag_rows` L7065; Compatibility L5032; Capacity L5002–5005.
  → Settled: **Moving (JT 212)** (new) and the `inventory_drag_rows`
    row. Into: last child of row b's container; otherwise before row b's
    record, under its parent. Return codes 2, −19, −20. CODE 6 @616 runs
    before the unlink, so a record already in the container counts
    twice; the port's “once” is wrong.
- **119. Toggle message: bare name or line.** Interface; port L581.
  FORMAT says @6486 posts "the item's inventory line" but doesn't give
  JT 209's gate byte. The message posts on every ready or toggle, every
  game. FORMAT: CODE 6 helpers `post_toggle_message` L7234; Inventory
  line L4948–4949.
  → Settled: **Inventory line (JT 209)** and the `post_toggle_message`
    row. The toggle message uses the bare name (JT 209 with 0). The port
    is right.
- **123. Player window weapon line: full or bare.** Interface; port
  L591. Crystal part answered: the bare STR# 2000 name, which agrees.
  The weapon line is "the inventory line (JT 209)" with no gate byte
  given, and it shows every game. FORMAT: CODE 3 helpers
  `draw_readied_weapon` L7082; Player window — field to source L6230,
  L6264–6266.
  → Settled: the Weapon name row of **Player window — field to source**,
    and **Bars**. The weapon line is the bare name too, so the port is
    wrong for the weapon and right for the crystal.
  → Settled (6 December 2026): player `+$338` is `+$E` (the shooter's
    slot) of the sixth creature projectile record. It is 0 in a new
    game and written only by a launch while five are in flight (CODE 7
    @9114) and the renumbering (CODE 7 @9176); removal never clears
    it. So a readied gun with no magazine draws grey until the first
    six-projectile volley, then black unless the stored owner is 0.
    See **Player window — field to source** and **Projectiles**.
- **131. Examine text font and placement.** Search and Examine dialogs;
  port L617. FORMAT gives no font, no placement in items 2 and 4, and
  doesn't say whether keys reach JT 286. Every Examine shows this text.
  FORMAT: CODE 2 helpers `examine_dialog` L7021, `examine_dialog_filter`
  L7026.
  → Settled: **Examine** under **Pickup, drop and Search**. Font 1 at
    size 10; the line bold in item 2 and the text plain in item 4, both
    `_TETextBox` flush left; every event goes to JT 286. The port is
    right.
- **149. Winning sequence palette source.** Endings; port L693. FORMAT
  says CODE 3 @24968 rebuilds the palette but not from what. The wrong source
  gives a flat-coloured ending picture on every win. FORMAT: Fades,
  L3596; JT 182 row, L7197; JT 143 row, L7159.
  → Settled: **The winning sequence's palette** under **Fades**.
    Resource 187 alone: its 102 colours at 0–101, the interface colours
    at 102–127, black at 128–255, no planted ramp, the background
    painted in entry 48 so it fades with the picture. The port is wrong.
- **167. New Game sets player +$04 slot.** Saves; port L764. FORMAT has
  Save set +4 = k, not New Game. Left at 0, Restore after an early death
  (or Revert) would read slot 0. FORMAT: Starting a game, New Game,
  L6547-6553; JT 79 row, L7005; Menus, L6884.
  → Settled: **New Game**, **Menus** and **Death and Revert**. New Game
    sets player `+$04` = k (CODE 2 @7262), so a game never saved reverts
    to its start. The port is right.
- **171. Save dialog's first field; edited flag.** Saves; port L781.
  Which name is current at open is unstated, and it decides which slot
  typing overwrites. Arrow keys clear the edited flag (agrees); clicks
  are not stated. FORMAT: Saving, L6771-6773; helper CODE 3 @24112, L7158.
  → Settled: **Saving**. It opens on the game's slot with Save dimmed;
    any click in a name field, or a key the filter passes on, sets the
    edited flag; arrows, Tab and Esc clear it and restore the name. The
    port's “typed in” is wrong: a click on another named slot enables
    Save.
- **172. ALRT 1001's answers and the Quit path.** Saves; port L785.
  FORMAT says closing asks, not what each answer does or whether Quit
  asks. Affects every close or quit; could lose progress. FORMAT: Death
  and Revert, Closing a live game, L4596-4599.
  → Settled: **Closing a live game**. ALRT 1001 asks whether to close
    without saving: No (the default) keeps the game, Yes closes it,
    nothing is saved. Quit asks too, and No cancels it. The port is
    right.
- **180. Where creature sounds are positioned.** Sound; port L813.
  Projectile end "at old" (L5542) and launch at the creature (L7254) are
  stated. Pain, death cry, 10120/10130/10590, fall and attack places are
  not; pan and volume in every fight. FORMAT: Which sound plays when,
  L3810–3813; L5542; L7254.
  → Settled: **Distance, direction and mixing**. Every creature sound
    goes through JT 162 with mode 0 at the creature's world object; a
    projectile's end plays at its step-start point. The port is right.
- **209. Pulse hits: damage class and hurt sound.** Gaps 64–70; port
  L965. Class −1 stated, agrees. The sound is not given, though FORMAT
  says "no sound" for other callers; poison and gemstone ticks are
  common. FORMAT: Palette effects, L3684–3685; The timed-effects pulse,
  L4315–4324; L3814.
  → Settled: **The timed-effects pulse**. All three hits pass class −1
    and sound −1: no hurt sound, no flash unless the hit kills. The port
    is right.

### Already answered in FORMAT (13)

FORMAT already gives the rule. Where it differs from the port’s choice
the item says so; the port should check the rest.

- **76. Pass 1 draws: none on border edges.** Labyrinth generator; port
  L454. FORMAT: every callback call takes one number; no north edge on
  row 0, no west edge on column 0; north, west, then the corner word.
  Agrees. FORMAT: The Labyrinth generator, step 3, L4697–4702.
- **100. Level 24 wave before arrival JT 250.** Creatures; port L525.
  The load path places the wave after its common steps; arrive_on_level
  then runs JT 250. Agrees. FORMAT: Level 24: the arena, L4614–4618;
  Changing level, L3960–3964.
- **101. Sentinel panel's place in CODE 5 @17190.** Creatures; port L528. The
  dispatch table says after the nibble's drawer, before the objects.
  Agrees. FORMAT: Clipping and traversal, L3085.
- **106. JT 216 timer hook: before or after.** Weapons; port L542.
  FORMAT states the outcome: a magazine picked up for an empty gun loads
  on the next poll. Only "before" gives that, so it agrees. The order is
  implied, not stated. FORMAT: Fire path ("Empty gun") L5305–5309.
- **121. Easter Egg change through CODE 6 @7820.** Interface; port L587. FORMAT
  describes CODE 6 @7820. Type 2 posts STR# 2005[17] "Teleporting…" and sets
  the sound flag, so 10245 plays on arrival. Agrees if the port passes
  both to JT 80. The port's note is out of date; check the port against
  it. FORMAT: Changing level L3927–3941; Use effects L4248–4253; Which
  sound plays when L3796 (PORT_GAPS 68).
- **135. Clock while the map is open.** Check Map; port L632. FORMAT:
  the filter never calls the game tick, so time should not pass. Agrees.
  This was read from the code, not checked in play. FORMAT: Check Map,
  Opening it L4803–4805.
- **141. ParamText marks nested inside ^0.** Alerts; port L657. FORMAT
  sets ^0 to STR# text that contains ^1/^2 and sets those separately, so
  nested marks are filled. Implied, not stated as a rule. Agrees.
  FORMAT: Helper index CODE 3 @3474, L7064; CODE 2 @12260, L7023;
  Compatibility, L5033.
- **143. Clock deaths' damage class.** Nuclear Device; port L669.
  FORMAT: timed pulses and deadline deaths are class -1, and the shield
  absorbs no -1 hit. Agrees. FORMAT: Flashes (JT 203) and the view
  shake, L3685, L3688.
- **157. JT 187(1): rebuild or show as was.** Palette effects; port
  L724. FORMAT: JT 187 copies the fade entries into the true palette,
  then animates the working palette as it stands (no JT 206 rebuild).
  Agrees. FORMAT: Flashes, L3633-3636.
- **166. View grow box region.** View's grow and zoom; port L759. FORMAT
  calls the bottom-right 16 x 16 corner, where steering does not start,
  the grow-box corner. Agrees. FORMAT: Player movement, Mouse steering,
  L4113-4114.
- **168. Paths of restored active creatures.** Saves; port L767. FORMAT:
  on a level load, JT 244 marks every active creature path-dirty and
  sets $3 = $FF. Agrees. Dropping slots that name no creature only
  guards against bad data. FORMAT: Pathing and movement, L5897-5899.
- **178. Swarm bite's JT 95 mode.** Swarm; port L804. "Only modes 0 and
  1 are used (doors use 1)" means the bite uses mode 0; agrees with the
  port. Stated by implication, not per call. FORMAT: Playing a sound (JT
  95) step 4, L3730–3731.
- **201. clut 128 at 106–120 under all dialogs.** About box; port L893.
  JT 137(0) calls JT 187(0), which puts clut 128 at 106–120 under every
  such dialog: Search, Examine, Speak, Saved Games, Save, alerts. **The
  port differs.** FORMAT: Palette effects, L3626–3635; L2670–2671; index
  L7119, L7211.

### FORMAT to fix or extend (11)

The port already knows the answer, from the data or its own tests.
FORMAT should say it, or fix wording that contradicts itself.

- **72. No port cases for keys, player_step.** Movement; port L437.
  Reports missing reference/port cases for two existing check_claims.py
  checks; no behaviour is in question. FORMAT: Player movement, L4091,
  L4155.
  → Settled: `tools/export_reference.py` now writes `keys.json` (1,056
    cases: the grid `check_claims.py keys` runs) and
    `player_step.json` (3,000 steps on all 25 levels, with doors and a
    Sentinel). `check_claims.py reference` replays 300 of the steps
    through CODE 7 @11560. C# classes are in
    `tools/generated/PidReference.cs`.
- **75. Wall pass 2 as one loop.** Labyrinth generator; port L451. The
  port's test shows the per-cell order rebuilds stored L13; FORMAT's
  text reads as two loops. Draw order is invisible in play (clock seed).
  FORMAT: The Labyrinth generator, step 3, L4703–4712.
  → Settled: step 3 of **The Labyrinth generator**. Each pass is one
    loop; in pass 2 each cell's corner word is drawn right after its
    own edges (CODE 4 @2334). The edges come out the same either way;
    with the corners in a second loop, 490 cells' corner words differ
    in bit 0. The port is right.
- **77. Stored L13 matches fully with seed 1.** Labyrinth generator;
  port L456. The port's test reproduces bit 0 too with JT 150 seeded 1;
  FORMAT should replace "up to bit 0". FORMAT: The Labyrinth generator,
  step 3, L4737–4740.
  → Settled: step 3 and **The stored level 13 does not include step
    7**. With JT 150 seeded 1, one-loop order and no step 7, all 1,024
    sector records and all 294 live objects of the stored level 13
    match byte for byte, bit 0 included. Two leftovers in the block
    (five drawn bits, stale free slots) are not the generator's. The
    port is right.
- **80. JT 173 missing from CODE 4 index.** Labyrinth generator; port
  L462. A missing helper-index row; JT 173 appears only in step 2's
  text. FORMAT: CODE 4 helpers, L7161–7188; Labyrinth step 2, L4684.
  → Settled: a new Helper index row, CODE 4 @6614 (`step_relative`),
    and step 2 names it. The port is right.
- **82. Step 8 draws a number per cell.** Labyrinth generator; port
  L467. The port has the draw pattern from the stored block and asks for
  it in FORMAT; it changes only RNG use, which is clock-seeded. FORMAT:
  Labyrinth step 8, L4766–4767.
  → Settled: step 8. One JT 150 number for every cell; scenery when `r
    & 7 < 5` on an empty floor cell, then the picture, x and y draws
    (CODE 4 @5092 with centre flag 0). The port is right.
- **91. Other four bytes of −$9A0 records.** Items; port L495. FORMAT
  gives the three fields auto-pickup reads and the port reads them;
  naming the remaining four bytes is documentation. FORMAT: Pickup, drop
  and Search, L5089–5090; CODE 7 helpers, L7267.
  → Settled: **Auto-pickup**, a new paragraph on the table's records,
    and the CODE 7 @13632 row. `+0` is the selector as the drawer
    computes it, `+2` the first s1 index, `+4` the count; `+6` and
    `+8` are 0 in all 18 records and nothing reads or writes them (the
    only reference is CODE 7 @13640). The port is right.
- **92. In-use t2 records no t1 reaches.** Items; port L498. A question
  about how dpin 128 was made; the game counts any record whose word 0
  is not $FFFF as used, so play follows the data. FORMAT: Per-level
  world state, L1704; Tree mutation, L5056–5058; CODE 6 helpers, L7238.
  → Settled: **Unreached t2 records** (new, under **Per-level world
    state**). 53 such records on 12 levels; nothing points at them and
    the game never reaches them, but every free-slot test counts them
    as used. So a new game's L14 has all 40 t2 slots in use and
    refuses every drop until something there is taken, and L9 has one
    free slot. The port is right to keep them as used. **Tree
    mutation** now says JT 228 compacts the player array after every
    read (CODE 2 @9858); t2 is never compacted.
- **136. Body Count total; 16-bit damage ratio.** Statistics; port L637.
  pid-re's `statistics` cases already show both. FORMAT just needs to
  say them. FORMAT: Statistics (DLOG 2004) L6696–6708.
  → Settled: **Statistics (DLOG 2004)**. The total line appears only
    when the total is not 0 (CODE 7 @4122); the ratio is cut to 16
    signed bits (CODE 2 @16742) and shown as `r / 100` and `r % 100`.
    The port is right.
- **146. DITL 2003 code and delay item numbers.** Nuclear Device; port
  L680. The port read the item numbers from the DITL layout. FORMAT
  should name them. FORMAT: The Nuclear Device, L4514.
  → Settled: a new **The dialog** bullet under **The Nuclear Device**.
    DLOG 2003's items are DITL 2006, not DITL 2003: 1 Arm, 2 Cancel, 3
    code, 4 delay, 5–8 static text. Arm is dimmed until both fields
    hold text, and a hit on 3 or 4 only re-tests that. The port is
    right; if it reads the DITL, it must read 2006.
- **179. JT 185 index row's "+64 for tag 6".** Swarm; port L805. The
  section and the data (collection 34 = resource 162) agree with the
  port. The index row has the tag test backwards and needs fixing.
  FORMAT: Shape descriptor, L767–770; index CODE 5 @1306, L7199.
  → Settled: the Helper index row now says +64 unless the tag is 6
    (CODE 5 @1352), as **Shape descriptor** does. The port is right.
- **190. Script decode XOR wording.** Conversations; port L854. The
  decrypt paragraph and example (XOR with i − 2) decode the scripts and
  agree with the port; the "Decoded layout" sentence needs rewording.
  FORMAT: Derived decrypt, L896–902; Decoded layout, L926–927.
  → Settled: **Decoded layout** now says the byte at offset i is XOR'd
    with `(i − 2) & $FF` (CODE 1 @4212: the key is 0 at offset 2). The
    port is right.

### Port-only choices (4)

The port’s own design; nothing for pid-re to answer.

- **84. Arrival with no exit leading back.** Labyrinth generator; port
  L475. Only a developer start or jump; a normal arrival comes from L12,
  L14, L15 or L16, each of which has an exit. FORMAT: Transition
  semantics, L483–490; Labyrinth step 5, L4751–4752.
- **142. JT 91's answer deferred to a callback.** Alerts; port L662.
  FORMAT: JT 91 calls _Alert and returns the answer, so the rule goes on
  at once. The port departs by design; only same-tick ordering differs.
  FORMAT: Use effects (JT 214), L4272-4274.
- **165. JT 114 memory limit dropped.** View's grow and zoom; port L757.
  FORMAT gives the FreeMem formula. The port drops it by design; only
  low-memory Macs differ. FORMAT: The view window, L6451-6456.
- **189. Sounds stop a pass after View deactivates.** Sound; port L840.
  Port-only timing note, a pass late; asks pid-re nothing. FORMAT says
  leaving the View stops all sound. FORMAT: Leaving the View window,
  L6479–6481.

### Minor (99)

Rare or edge cases (a table full, off the grid, two events on one tick),
or small differences few players would see.

- **71. Mouse steering zone boundaries.** Movement; port L434. FORMAT
  gives thirds but not how each boundary rounds; a zone shifts by a
  pixel at most, and only in Mouse movement mode. FORMAT: Player
  movement, Mouse steering, L4117–4121.
  → Settled: **Mouse steering (CODE 1 @1618)** and the
    `steering_cursor` row. tw and th are a third of the portRect's
    width and height, truncated: left if h < tw, right if h > 2·tw,
    forward if v < th or in the centre square, back if v ≥ 2·th, so in
    the middle band the columns h = tw and h = 2·tw press nothing. The
    port is wrong: replace its accommodation with this rule, exact to
    the pixel.
- **73. Door sound for an order mid-motion.** Doors and triggers; port
  L443. FORMAT names the open and close sounds but not what counts as
  closed or open; only a door already moving differs, and only by a
  sound. FORMAT: Doors, L540–542.
  → Settled: the door sound table (A5 `-$8E0`) under **Doors**. JT 253
    writes the new command over the old one; command 1 plays `+6` only
    at position exactly `$400`, command 2 plays `+8` only at exactly
    0, at the door cell's centre. Anywhere between, the door turns
    round in silence. The port is right.
- **74. Trigger 23 door timer's place in clock.** Doors and triggers;
  port L446. FORMAT orders god before bomb but does not place the door
  timer; the order matters only when two of them fire on one tick.
  FORMAT: Level 24 and the endgame, L4528–4530; Timed hazards, L4295.
  → Settled: **Timed hazards** (the clock's steps, now one list) and
    **Trigger 23 (L18)**. The clock runs the god, the bomb, the
    `+$1AE` door timer, the watch, the shake and the swarm, in that
    order, with no early return; the timer opens doors 4 and 5 of
    whatever level is loaded. The port is right.
- **78. Loop check reading outside the grid.** Labyrinth generator; port
  L458. Only a run cut short against the border on rows 1 or 30; the
  maze is new and random on every load. FORMAT: The Labyrinth generator,
  step 2, L4690–4693.
  → Settled: **The Labyrinth generator**, step 2. CODE 4 @7470 carves
    only when the next cell is not on the border, and only then reads
    the cell beyond. Cannot happen: neither test reads outside the
    grid, and the port's "outside is solid" gives the same mazes.
- **79. Exit scan: floorless row, exit as floor.** Labyrinth generator;
  port L460. Edge case: FORMAT says the scans stop at the four corners
  in every seed checked, so a row with one or no floor cell is rare.
  FORMAT: Transition semantics, L483–490; Labyrinth step 5, L4748–4752.
  → Settled: **The Labyrinth generator**, step 5, and **Transition
    semantics**. The scans have no stop and count a placed exit
    (nibble 3) as solid. Cannot happen: in all 65,536 mazes the four
    corner cells are floor, so every scan stops there.
- **83. Labyrinth steps 5–8 with full object table.** Labyrinth
  generator; port L473. Step 4 frees all 500 slots just before; filling
  the table would need an unusually dense maze. JT 241 already handles a
  refusal. FORMAT: Labyrinth steps 4–7, L4744–4765; CODE 7 helpers,
  L7250.
  → Settled: **The Labyrinth generator**, step 8. Steps 5–8 make 263
    to 368 objects whatever the JT 150 state, so JT 157 never refuses
    there. Cannot happen: step 4 has just freed all 500 slots.
- **85. JT 156 call sites and chain order.** Items; port L481. Chain
  membership is the same either way; only object order within a cell
  changes, e.g. the order of "You see" lines. The port matches every
  stored chain. FORMAT: Object table, L1742–1753; CODE 4 helpers, L7170.
  → Settled: **Object table** and the `rebuild_object_chains` row. JT
    156 rebuilds every chain from object 0 to 499, each put at the
    head, so a chain runs from the highest index down; it runs only in
    the level load (New Game, Open, Revert, another level, every load
    of level 24). Between loads JT 157 and JT 159 put the object at
    the head of its new cell's chain. The port is right for loads; it
    is wrong if it re-sorts after an insert or a move within a level.
- **86. JT 157 slot choice; full table.** Items; port L484. The slot
  index is not visible in play, and a full table is an edge case. JT
  241's row says the table can refuse, matching "makes nothing". FORMAT:
  Object table, L1767–1769; CODE 7 helpers, L7250.
  → Settled: **Object table** and new Helper index rows for JT 157,
    158 and 159. JT 157 takes the lowest free slot and, with all 500
    in use, writes nothing and returns −1; JT 241 and Drop test for
    it, the creature projectile and the armed device's drop do not.
    The port is right.
- **87. JT 216 copy's inventory slot order.** Items; port L486. Partly
  answered: a free slot is found by linear scan (lowest first),
  agreeing. Copy order changes only record indices, not the tree shown.
  FORMAT: Tree mutation, L5050–5055.
  → Settled: **Tree mutation**. A copy goes depth-first in tree order,
    each record taking the lowest free slot at that moment, and JT 229
    links the copied root last in the top-level chain. The port is
    right.
- **90. JT 168 t1 overflow at 31.** Items; port L493. FORMAT states
  there is no count check (agrees); overflow needs 30 ground items when
  a trigger makes one, an edge case. FORMAT: Items the game makes,
  L5149–5156.
  → Settled: **Items the game makes (JT 168, CODE 4 @5570)**. A 31st
    t1 entry lands on t2 slot 0's id and word 1, since t1 ends where
    t2 begins; it needs 30 ground items on L17 when trigger 22 fires,
    or on L24 when wave 12 ends. The port is wrong, strictly: it
    leaves the entry out, which avoids the corruption in a case a
    player must build on purpose; keep that as a noted difference.
- **93. Cause passed for the violet pod.** Items; port L500. Only the
  death message differs, and only when a pod's 20 damage kills the
  player. FORMAT: Trigger values, L697–701.
  → Settled: **Trigger values** (the violet pod). The pod's JT 237
    passes cause `$14` (20), so a pod that kills shows STR# 1003[20],
    its own death message. The port is wrong: pass cause 20.
- **94. JT 237 order, cause, dead hits, shield.** Creatures; port L505.
  Class 1 answered in the palette section (agrees; the Timed hazards row
  contradicts it). Damage taken counts living hits only. The rest are
  same-tick or dead-player edges. FORMAT also contradicts itself here:
  the `+$140` row of **Timed hazards** says the shield takes a hit of
  any class but −1, so class 1 too. FORMAT: Who flashes what,
  L3683–3686; Timed hazards, L4290; Statistics, L6709–6712.
  → Settled: **Who flashes what** (a new JT 237 step list), the
    `+$140` row of **Timed hazards**, and a new Helper index row. A
    hit on a dead player does nothing (the port is right). HP or the
    shield changes before the sound, and the sound before the flash;
    the cause is written on every hit that reaches HP. The shield is
    not clamped and still absorbs below 0 until the pulse clears it,
    and it absorbs class 1 too, which still shakes (CODE 6
    @8798–@8852). The palette section was wrong, and the port is wrong
    on both points.
- **95. Waypoint test timing and axis.** Creatures; port L512. A turn
  comes one tick sooner or later; with no east–west heading the creature
  is already near the waypoint's centre column, which passes either
  sub-cell test. FORMAT: Pathing and movement, L5950–5954.
  → Settled: **Following the route.** The walk tests the waypoint on
    the point just reached, in the same call, and a refused step tests
    nothing; re-path aims at once (CODE 7 @7284). The axis test passes
    either way for a cardinal heading. The port is wrong on timing:
    advance and re-aim in the tick of the step, not the next one.
- **96. Step refusal edges at 340, 425.** Creatures; port L516. Differs
  only at exactly octile 340 or 425. FORMAT: Pathing and movement,
  L5944–5948.
  → Settled: **Following the route.** @7392 measures octile distance
    from the point the step would reach: another creature under 340
    refuses unless the step moves away from it, and the player refuses
    at 425 or less (`< $1AA`; FORMAT's `$1A9` was wrong). The port is
    right at 340 and wrong at 425: refuse at exactly 425 too.
- **98. How CODE 7 @8280 closes the t0 gap.** Creatures; port L520.
  Partly answered: route freed, missile owners renumbered (CODE 7
  @9176), slots shift down in order. How t0 closes up only changes
  record order, invisible in play. FORMAT: Death and respawn,
  L6032–6037; The world tick, L3875–3879.
  → Settled: **Death** and the projectile record's `+$E` row. CODE 7
    @8280 frees the route, renumbers the slots naming later t0
    records, counts the kill, renumbers missile owners (CODE 7 @9176),
    then moves later t0 records and active slots down. The port is
    right, provided it also renumbers missile owners.
- **99. @6134 route free and owner renumbering.** Creatures; port L523.
  FORMAT gives only the mark and compaction; L5515 says @9176 renumbers
  when a slot goes, which may disagree. Matters only with a missile in
  flight. FORMAT's projectile record (`+$E`) says CODE 7 @9176 renumbers
  owners when a slot goes, which the port does not do here. FORMAT:
  Detection, L5884–5886; Projectiles, L5515.
  → Settled: **Detection** (deactivation) and the projectile record's
    `+$E` row. CODE 7 @6134 frees the route, marks the object asleep,
    renumbers missile owners through CODE 7 @9176 (the same as a
    death) and moves the later slots down; the t0 record stays. The
    port is wrong: renumber missile owners here too, or a missile in
    flight skips the wrong creature.
- **102. Launch when object table is full.** Creatures; port L530. A
  full object table is an edge case; FORMAT gives JT 157 at launch but
  not its refusal. FORMAT: Projectiles, L5517–5522.
  → Settled: **Projectiles** (Launch). CODE 7 @8964 does not test JT
    157's −1: the missile is added with object `$FFFF`, and its steps
    corrupt the 16 bytes before the object table and the cell chains.
    The port differs on purpose by launching nothing; keep that as a
    noted difference.
- **103. Sight ray off grid; zero divisor.** Creatures; port L532. The
  ray runs between two cells on the grid, and a 0 catalog divisor is an
  edge case; both rarely if ever arise. FORMAT: Detection, L5839–5856;
  Catalog fields, L5677.
  → Settled: **Detection** (the sight ray) and a new **Zero divisors**
    paragraph. Both ends of the ray are always on the grid and every
    step moves toward the end cell; no divisor reached is 0 (the
    Sentinel and Stalker refuse every attack first). Cannot happen,
    either of them.
- **104. Why the knife never autoloads.** Weapons; port L538. FORMAT
  gives the pieces (word 2 is 0; JT 225 returns record 0) but not the
  step-1 test that skips it. The knife works every game; only the
  mechanism is open. FORMAT: Fire path L5261–5265; Reload L5594–5601;
  CODE 7 helpers `shot_mode` L7275.
  → Settled: **Fire path**, step 1. For the knife, step 1 reads record
    0's word 2 and may call autoload, which returns at once for item
    45 before touching anything. The port is right: never autoloading
    the knife gives the same result.
- **107. Crystal ready sets state bit 0.** Weapons; port L545. Not
  stated. Class 4 maps to " (ready)", and @6486 posts ready/put away for
  classes 3–4. Both imply yes, which agrees with the port. FORMAT: Use
  effects L4234; Inventory line L4966–4975; CODE 6 helpers L7234.
  → Settled: the bit 0 row of **State word**, and Use's refusals under
    **Use effects (JT 214)**. Readying a crystal toggles its state bit
    0 (and the old one's), as for a weapon. The port is right.
- **108. Crystal roll: per creature or hit.** Weapons; port L547. FORMAT
  says "rolled again for each creature" but not whether a refusal uses
  up a roll. Only the random stream differs; the damage spread is the
  same. FORMAT: Accuracy ("Hitscan modes") L5469–5476.
  → Settled: **Damage** (crystals) and **Hitscan modes**. One JT 150
    draw per creature tried, before CODE 7 @2536 is asked, so a
    refusal still uses one; mode 3 draws for every active slot, and
    non-creatures draw nothing. The port is right.
- **109. CODE 7 @17570 base: Colt, odd AK/M-79 child.** Weapons; port L549.
  FORMAT says d7 is left unset. The Colt is refused, and a wrong child
  in an AK or M-79 is rare. The port's 0 stands in for leftover data.
  FORMAT: Damage L5406–5421; The Colt .45 bug L5612–5624.
  → Settled: **Damage** (the @17570 switch) and **The Colt .45 bug**.
    The unset d7 is the caller's: the target's active slot. Cannot
    happen: the Colt cannot be readied, and an AK-47 or M-79 takes
    only its own cartridges.
- **110. JT 198 span words and edge rules.** Weapons; port L551. FORMAT
  doesn't say whether the test reads +0/+2 or +4/+6. It differs only for
  wall-trimmed creatures in the wide window, or by one edge pixel.
  FORMAT: CODE 5 helpers `aim_target` L7218; Frame pipeline (Span
  record) L3305.
  → Settled: the `aim_target` row. JT 198 reads the emitted ends `+0`
    / `+2`, not the trimmed `+4` / `+6`, and every compare is strict,
    the left edge too. The port is wrong: read `+0` / `+2` and use
    strictly less than W/n.
- **111. @4332 tint sign, one-colour run, overflow.** Weapons; port
  L555. The one-colour run is answered: it never fires. The sign is
  unstated, but only "toward the dark end" stays in the window. Entries
  past the count are unstated. FORMAT: Distance shading L2536–2548; CODE
  5 helpers `fill_shade_bank` L7209.
  → Settled: the `fill_shade_bank` row and **Distance shading**. Each
    band moves an entry toward origin + W − 1, the window's dark end.
    The one-colour run and entries past d6 cannot happen: the shortest
    run is 8 entries and no texel reads past d6. The port is right on
    the sign.
- **112. Typed code table layout at −$156C.** Weapons; port L558. FORMAT
  lists five codes but not the table layout. It matters only if the
  table holds other codes, and only someone typing cheat codes would
  notice. FORMAT: Typed codes L6830–6844; A5 globals `typed_letters`
  L7472.
  → Settled: **Typed codes**. Six 6-byte records: the number CODE 3
    @14360 switches on and a C string, tried in order against the last
    letters; there are no other codes. The port is right.
- **113. Hotkey "already readied": id or record.** Weapons; port L560.
  FORMAT says "unless that weapon is already readied (+$198)" without
  saying what is compared. It differs only when the player carries two
  of the same weapon. FORMAT: CODE 7 helpers `weapon_hotkey` L7273.
  → Settled: the `weapon_hotkey` row. It compares the readied record's
    item id, so with two Walthers the hotkey does nothing while either
    is readied. The port is right.
- **114. Guards for w9 0, w13 ≤ 1.** Weapons; port L561. No shipped
  weapon has these values, so neither guard ever runs. FORMAT: Fire path
  L5273–5274, L5287–5290.
  → Settled: **Fire path**, steps 4 and 6. w9 is at least 6 on every
    weapon, and only the MP-41 and AK-47 set w7, both with w13 = 3.
    Cannot happen: neither guard ever runs.
- **115. What enables MENU 131 and 132.** Interface; port L567. FORMAT
  gives @1282's per-item enables but not the menu titles. It only
  changes whether the two titles look grey with no game open. FORMAT:
  Menus L6881–6888.
  → Settled: **Menus**. MENU 131 and 132 are stored with their titles
    disabled; JT 76 enables them when a game opens and disables them
    when it closes, and nothing else touches them. The port is right.
- **116. Menu dispatch item mapping.** Interface; port L571. Answered
  and agreeing: Actions (L6875–6876; Rest item 3 L2020; Drop/Examine
  items 5/6 L6350), Windows 1–4 (L6121, L6319), Apple 1 About (L6886).
  Only File's Quit is unstated. FORMAT: Menus L6874–6888; Interface
  windows L6121.
  → Settled: **Menus** (Dispatch). The File, Actions, Windows and
    Apple items as given; Open… and Save As… and the Edit menu are
    stored disabled and never enabled, and with the screen depth wrong
    only desk accessories work. The port is right.
- **118. Selected Red Velvet Bag's weight.** Interface; port L578. L1830
  supports the port (the record's w3 plus its children), but L1839 and
  L5043 say the bag weighs nothing. Display only, one item. The wording
  needs fixing. FORMAT's two Red Velvet Bag paragraphs need one wording
  either way. FORMAT: Item catalog ("Weight display") L1828–1841; Weight
  L5041–5043.
  → Settled: **Weight display (JT 217)** and **Weight**. The total
    leaves out the bag and its contents; a selected bag shows its own
    w3 (2) plus its contents (CODE 6 @4058, no id test); a selected
    container holding the bag leaves both out. The port is right;
    FORMAT's “weighs nothing” held only for the total.
- **120. Drop unreadies equipped items: scope, messages.** Interface;
  port L583. FORMAT says only "an equipped item is unreadied first". The
  whole tree versus only the root, the toggle lines and a full table
  matter only when dropping equipped gear. FORMAT: Pickup, drop and
  Search ("Drop") L5133–5147.
  → Settled: **Drop (JT 215, CODE 6 @3010)**. Drop runs Use on an
    equipped root and ignores the result, so Use posts its own line
    before “%s dropped.”; only the root is tested, which is
    equivalent. With the object table full the item is lost, with no
    refusal. The port is wrong on both: post the Use line, and lose
    the item rather than refuse.
- **122. Cedar Box clone, no free record.** Interface; port L590. FORMAT
  has JT 227 take a free slot and checks nothing else. All 256 records
  being full is an edge case. FORMAT: Item catalog (Cedar Box)
  L2096–2106.
  → Settled: **Item catalog** (the Cedar Box). With no free record JT
    227 makes nothing and that clone is lost; the next arming tries
    again. The port is right.
- **124. Panel numbers: double-click, repeat, buttons.** Interface; port
  L593. Two parts answered. Double-click uses the Mac's DoubleTime
  (L7470; the port fixes 30 ticks), and a zoomed panel stays on screen
  inset 3 (L7297). The rest is unstated and cosmetic. FORMAT: A5 globals
  L7470; CODE 8 helpers L7297; CODE 3 helpers L7146–7148; Interface
  windows L6146–6157.
  → Settled: **Behaviour common to the panels** and the
    `set_zoom_std_state` row. Double-click time is the user's
    DoubleTime; arrows repeat with no delay of the game's own; buttons
    end 2 pixels from the right edge, 2 apart, labels black up or
    pressed. The port is wrong on the repeat throttle, the margin (2,
    not 4) and the pressed label (black, not white). Playtest: how
    fast a held scroll arrow repeats.
- **125. Inventory arrows, no selection; drag below.** Interface; port
  L598. FORMAT states this only for the Search list (L5119–5120), not
  the Inventory. A drop below the last row is unstated. Keyboard-only or
  edge drags. FORMAT: Inventory window L6314–6322; CODE 3 helpers L7065.
  → Settled: **Inventory window** (Keys, Clicks). With nothing
    selected Up selects the first row and Down the last; a drag let go
    below the last row moves the item to the end of the top level. The
    port is wrong on the keys (it swaps them) and right on the drag;
    it should ignore Up with no rows.
- **126. Interface colour past entry 255.** Interface; port L601. Never
  reached: levels have 175 to 227 colours (d6), so the 26 interface
  colours end at entry 252 at most. FORMAT: The level palette
  L2592–2593, L2604.
  → Settled: **The level palette**, step 5. d6 is at most 227 on the
    shipped levels, so the interface colours end at entry 252 at most.
    Cannot happen.
- **127. Dialog auto-position arithmetic.** Search and Examine dialogs;
  port L606. FORMAT gives centre, or alert position ("a third of the way
  down", JT 275), but not the exact sums. A few pixels of dialog
  placement. FORMAT: CODE 8 helpers `position_rect` L7299,
  `auto_position_rect` L7317.
  → Settled: the `position_rect` and `auto_position_rect` rows. The
    game places dialogs only before System 7, with signed truncating
    divides; on System 7 the Dialog Manager does it. The port is right
    for one screen. Playtest: where System 7 puts an alert.
- **128. Search filter: other keys, which frame.** Search and Examine
  dialogs; port L609. FORMAT sends keys to CODE 2 @12904 but doesn't say what
  happens to the rest or which frame is drawn. Affects only Return and
  the ring round Done. FORMAT: CODE 2 helpers L7024–7025; Dialogs and
  alerts ("Keys in dialogs") L6662–6671.
  → Settled: the `search_dialog_filter` row. Keys @12904 does not take
    go to JT 286, so Return, Enter and Command-period press Done; list
    clicks go to LClick; the update frames the list and passes to JT
    286, which rings Done. The port is right.
- **129. Search list indent, highlight, empty click.** Search and
  Examine dialogs; port L612. Cosmetic List Manager details. FORMAT
  gives 13-pixel rows and a single selection only. FORMAT: CODE 2
  helpers `search_dialog` L7022; Pickup, drop and Search L5117–5121.
  → Settled: the `search_dialog` and `search_dialog_filter` rows. The
    game sets LDEF 0, rows 13 high with the baseline 10 down, and
    `lOnlyOne`; the highlight and an empty click are the List
    Manager's. The port is probably right. Playtest: the highlight, a
    click below the last row, and a single click right after Take.
- **130. JT 274 picture scaling pixel choice.** Search and Examine
  dialogs; port L615. FORMAT says CopyBits repeats or drops whole
  pixels, with no filtering. Which pixel it picks is up to QuickDraw, a
  pixel-level difference. FORMAT: Running a conversation L968–971; CODE
  8 helpers `fit_rect_centred` L7298.
  → Settled: the `draw_dialog_picture` row. The whole image is the
    source rect and the fitted rect the destination; which pixels
    repeat or drop is QuickDraw's. Not settled. Playtest: an Examine
    picture at a scale that is not a whole number.
- **132. True palette switch for dialogs.** Search and Examine dialogs;
  port L623. FORMAT says the switch changes only entries 106–120, which
  supports the port. It differs only when a dialog opens during a flash.
  FORMAT: Flashes (JT 203) and the view shake L3626–3636.
  → Settled: **Flashes (JT 203) and the view shake**. JT 187 stores
    the flag, plants `clut` 128 (flag 0) at true entries 106–120 and
    animates the whole true palette, so dialogs show untinted,
    unflashed colours and the banner's chrome in blue. The port has
    done this since its PR #27.
- **133. Map flood off the grid.** Check Map; port L627. FORMAT: no
  range check; the flood relies on the void border round every level. No
  level reaches the edge. FORMAT: Check Map, What gets marked as seen
  L4846–4847.
  → Settled: **What gets marked as seen** (the flood). Rows and
    columns 0 and 31 are void on all 25 levels and in every Labyrinth,
    and nothing changes them. Cannot happen: the flood marks those
    cells at most and never leaves the grid; the port is right in
    effect.
- **134. Compass over map column 33.** Check Map; port L629. FORMAT's
  numbers imply the one-pixel overlap: the compass sits 9 pixels from
  the right and is drawn over the grid. Agrees. Only an in-game look
  remains. FORMAT: Check Map, Drawing L4866–4868, L4888–4890.
  → Settled: **Drawing** (the automap), steps 2 and 4. Seen cells fill
    columns 1–32 (not 33) and rows 0–31; the compass is drawn over the
    grid and covers only the last pixel column of map column 33, which
    is always blank. The port is right.
- **137. Accuracy overall line's leading return.** Statistics; port
  L641. FORMAT doesn't say how the value pairs with STR# 2017[7]. It
  moves one line on the end screen; pid-re's `statistics` check probably
  holds the exact string. FORMAT: Statistics (DLOG 2004) L6700–6705.
  → Settled: **Statistics (DLOG 2004)**, Accuracy. The labels are
    `%s\r`; the overall line is STR# 2017[7] used as the format and
    `\r%d%%\r`, so both columns get a blank line first and an empty
    line after. The port is right.
- **138. How statistics boxes are framed.** Statistics; port L644. Pen
  and colour unstated. Cosmetic, end screen only. FORMAT: Statistics
  (DLOG 2004) L6688–6694.
  → Settled: **Statistics (DLOG 2004)** and **Group frames**. The
    frames are JT 286's, drawn in grey `$5555` on the box's edges,
    bottom and right included, broken for the title. The port is
    wrong: draw them in `$5555`, not black, one pixel further right
    and down.
- **139. Stand-in for font 1 size 9.** Statistics; port L646. FORMAT
  gives font 1 at size 9. The stand-in font and line height are the
  port's choice. Cosmetic, end screen only. FORMAT: Statistics (DLOG
  2004) L6688–6689.
  → Settled: **Statistics (DLOG 2004)**. The game asks only for font
    1, size 9 (the application font); the line pitch is TextEdit's.
    The stand-in font is the port's choice. Playtest: the line pitch
    on the original and whether a 16-line Body Count fits.
- **140. Alert icon item: cicn or ICON.** Alerts; port L653. FORMAT is
  silent. The port does what the Color Dialog Manager does (cicn first).
  Only the alert icon's colours could differ.
  → Settled: **Dialogs and alerts** (Icon items). The game draws no
    icon; the Dialog Manager draws icon 128 or 129, `cicn` before
    `ICON`. The port is right if the Toolbox does that. Playtest:
    whether ALRT 2000's icon is in colour.
- **144. Bomb dialog: both wrong; code compare.** Nuclear Device; port
  L671. Alert order is not stated (delay CODE 2 @11474, code CODE 2 @11506 only). Both
  wrong at once is rare. On digits, IUCompString equals a character
  compare. FORMAT: The Nuclear Device, L4515-4518; helper JT 68, L6979.
  → Settled: **The Nuclear Device** (the dialog) and **Bomb Code**.
    Arm reads the delay only when the code is right, so with both
    wrong only [10] shows; the code must match exactly. The port is
    wrong on the order: test the code first. It is right on the
    compare.
- **145. How the armed device drops; bit 0.** Nuclear Device; port L675.
  FORMAT says it drops at the player, not how, or where bit 0 is set.
  Matters only on a later use or a full object table. FORMAT: Use
  effects, L4258-4261; The Nuclear Device, L4520-4521.
  → Settled: **Use effects (JT 214)** and **The Nuclear Device**. The
    armed device becomes a bare object at the player's point and its
    record is freed: no t1 or t2 entry, no placement, score or
    message, never offered again, and gone if the table is full. Bit 0
    is never set, so STR# 1002[13] never shows. The port is wrong:
    drop it this way, not through JT 215.
- **147. Shift-Tab and disabled edit-text items.** Nuclear Device; port
  L683. FORMAT says it wraps to the last item, not whether disabled
  fields count. DLOG 2003 has only two fields. FORMAT: CODE 8 helpers
  @5178, L7322.
  → Settled: the `select_previous_edit_text` row. Shift-Tab steps back
    to the first enabled edit-text item, wrapping; back at the current
    field it changes nothing. The disabled case cannot happen. The
    port is right for DLOG 2003; in a one-field dialog Shift-Tab must
    leave the selection alone.
- **148. Mac edit-text behaviour in dialogs.** Nuclear Device; port
  L685. Mac Dialog Manager defaults (caret, selection, keys, I-beam).
  Only small look-and-feel differences. FORMAT: Dialogs and alerts,
  keys, L6662-6671 (JT 286 only).
  → Settled: **Keys in dialogs**. The rest of text entry is the Dialog
    Manager's; the filter shows the I-beam only over the current
    field. The port is right on the field, Tab and blink, and wrong on
    the pointer. Playtest: Command keys and control characters in a
    field, and the highlight colour.
- **150. Copy mode for ending picture and frames.** Endings; port L700.
  No texel of 187 is 0, so transparency is moot. JT 182's flag only
  moves white between entries 0 and 1. FORMAT: JT 182 row, L7197;
  Reserved indices, L1272.
  → Settled: **The winning sequence's palette (JT 143)**. The picture
    and frames are copied index for index; collection 59 is remapped
    with flag 0, so its colour at entry 0 shows entry 1 (ANOMALY). The
    port is right on the copy; it must also remap collection 59 with
    flag 0.
- **151. Ending steps' tick offsets.** Endings; port L702. FORMAT gives
  six 5-tick steps after 10710, but not whether step 1 comes at 0 or 5
  ticks. At most 5 ticks. FORMAT: Fades, L3598-3600.
  → Settled: **Fade to white**. Step k comes 5 × (k − 1) ticks after
    10710 starts; JT 143 then waits for 10710 to finish (about 234
    ticks from its start) before it erases the window and shows the
    statistics. The port is right on the steps and wrong on the
    statistics: wait for 10710 to end.
- **152. Backdrop behind statistics after white fade.** Endings; port
  L704. FORMAT is silent on the palette and backdrop behind DLOG 2004
  after the fade. Seen only after a win. Needs an in-game check. FORMAT:
  Statistics (DLOG 2004), L6687.
  → Settled: **The winning sequence's palette (JT 143)**. The window
    is erased to white, then resource 128 comes back, then the cursor
    and the statistics; the menu bar stays hidden until OK. The port
    is right. Playtest: the statistics after a win.
- **153. JT 204's 8-tick phase.** Palette effects; port L710. FORMAT
  counts 8 ticks from the last step but not whether a new flash resets
  the count. Up to 8 ticks of timing. FORMAT: Flashes, L3617-3620.
  → Settled: **Flashes**. A5 `-$1754` holds the tick of the last turn
    and only JT 204 writes it, so after a quiet spell a new flash
    takes its first step at once, and a replacing flash keeps the old
    phase. The port is wrong on the phase: count from the last turn,
    not on a free-running 8-tick clock.
- **154. Blue ramp rounding.** Palette effects; port L714. FORMAT says
  linear between $4000 and $C000 but gives no rounding. One-step colour
  differences. FORMAT: Building the working palette, L3571-3572.
  → Settled: **Building the working palette (JT 206)**.
    `dark + ((v − $4000) × (light − dark) >> 15)` per channel, 32-bit,
    truncated. The port is right.
- **155. JT 237 odd classes; HP/sound/flash order.** Palette effects;
  port L716. Class -1 is answered (no flash; death fade if killed;
  agrees). No listed caller passes another class. The order within one
  hit is unstated and invisible. FORMAT: Flashes, L3659-3661,
  L3683-3687.
  → Settled: **Who flashes what**. No caller passes a class outside
    the switch, and nothing passes 128; a survived class −1 hit does
    not touch a running flash. Odd classes cannot happen; the port is
    right.
- **156. Shake re-roll counter A5 -$8E6.** Palette effects; port L720.
  FORMAT: re-rolls every 6 ticks. Its start value, whether it counts
  when idle and its place in the clock are unstated. Jitter timing only.
  FORMAT: Flashes, the shake, L3638-3652.
  → Settled: **The shake** and **Timed hazards**. JT 251 sets A5
    `-$8E6` to 6 at each start; the clock counts it with the adjusted
    delta m, after the god, bomb, door timer and watch. The port is
    wrong: start at 6, not 0, and place the shake after the god and
    bomb tests.
- **158. World tick while dead, during the fade.** Palette effects; port
  L726. The main loop runs until the effects end; whether JT 248 and
  input run while dead is unstated. Under a second; the game then closes
  or reverts. FORMAT: Death and Revert, L4577; Player movement,
  L4007-4008.
  → Settled: **Death and Revert**. Until the alert every pass is
    ordinary: the dead player can move, fire, pick up and take
    triggers, and creatures and the clock run. The port is right.
- **159. Busy-wait fades: input and tick split.** Palette effects; port
  L729. FORMAT: fades busy-wait and nothing else runs. Queued clicks and
  keys, and the tick split at a level change, are unstated. Edge timing.
  FORMAT: Fades, L3586, L3590.
  → Settled: **Fades (JT 199)**. The fade polls only TickCount; the
    VBL fills to its cap, clicks and keys wait in the event queue, and
    a level change's load resets the VBL position. The port is right
    on the VBL with the 14 cap and wrong to drop clicks and keys:
    queue them for after the fade.
- **160. Animated entries; desktop colours.** Palette effects; port
  L734. FORMAT gives the window palette's layout but not its Palette
  Manager use. Only the desktop, frame and menu colours are affected.
  FORMAT: The level palette, L2591-2593.
  → Settled: **The level palette**, step 5. Usage and tolerance per
    entry; the palette is set on every game window, none on dialogs;
    the Palette Manager reserves 1 to d6 − 1 (Toolbox). The port is
    partly right: its matching pool leaves out the device's other
    unreserved entries. Playtest: the desktop and menu colours on two
    levels.
- **161. View zoom box standard state.** View's grow and zoom; port
  L741. FORMAT has CODE 3 @15474 call _ZoomWindow but gives no standard state.
  The zoom box is rarely used. Needs an in-game check. FORMAT: The view
  window, L6457; JT 273 row, L7297.
  → Settled: **The view window** (the zoom box). The game writes a 4:3
    standard state when it makes the View, 576 × 432 at (32, 44) on
    640 × 480, so the View is never stretched. The port is wrong: use
    this standard state, not the Window Manager's default.
- **162. Zoom in or out test.** View's grow and zoom; port L747. Window
  Manager behaviour, not stated. Only matters when the zoom box is used.
  FORMAT: The view window, L6457.
  → Settled: **The view window** (the zoom box). The game passes
    `_FindWindow`'s part straight to `_ZoomWindow` and keeps no zoom
    flag; the Window Manager tells in from out. The port is right if
    the Toolbox does that. Playtest: zoom out, grow one step, zoom
    again.
- **163. What the corner drags are measured from.** View's grow and
  zoom; port L750. FORMAT gives the averaging but not the origin. A few
  pixels, rounded to 16. FORMAT: The view window, L6446-6450.
  → Settled: **Dragging the corner**. The drags are the content size
    at the press plus the pointer's move; width
    `(dx + dy × 16 / 12) / 2`, at least 128, at most the limit, then
    down to 16. The port is right.
- **164. Screen-edge limit on View growth.** View's grow and zoom; port
  L753. FORMAT says the screen edges limit it (rounded to 16 and 12) but
  gives no formula. Only the largest view size differs. FORMAT: The view
  window, L6453-6455.
  → Settled: **The limit.** The room is measured from the content's
    top-left to the screen's right and bottom edges; the frame and
    shadow are not counted. The port is wrong: stop counting the frame
    and shadow.
- **169. Repair scope and error code.** Saves; port L771. L848-850
  implies only named slots' rows are read (agrees). The ID shown with
  STR# 128[15] is not stated. Only matters for a damaged file. FORMAT:
  Repair on open, L1682-1686; dpin L128, L848-850.
  → Settled: **Repair on open** and the `repair_saved_games` row.
    Only named slots are checked, and the alert's code is −1 (“ID=
    -1”). The port is right on the scope and wrong on the code: show
    −1, not 0.
- **170. Saved Games screen details.** Saves; port L775. 188's colours
  are all in 128 (agrees). Empty focus moves to the first name (agrees).
  Unhandled keys reach JT 286, so Return/Enter press Begin (agrees).
  Item 11's drawing is still open. FORMAT: The level palette,
  L2610-2613; helpers CODE 3 @22852 L7152, CODE 3 @23368 L7155, JT 286 L7310.
  → Settled (with item 167): Saved Games opens on slot player `+$04`
    and moves to the first named slot only if that name is empty (CODE
    3 @22852). After a game is closed it opens on that game's slot;
    the port differs there. Item 11 is drawn as a group frame: a
    1-pixel #555555 line round the eight name fields, open where its
    label “Saved Games” (item 12) crosses the top edge (**Dialogs and
    alerts**, Group frames, CODE 8 @4548).
- **173. Does Revert reset the last-save tick.** Saves; port L788.
  FORMAT names A5 -$1BDE but not whether Revert sets it. Differs only
  when closing within 120 ticks of a Revert. FORMAT: Closing a live
  game, L4596-4598.
  → Settled (with item 172): only a Save that succeeds and the endings
    set `-$1BDE`; Revert does not, so closing just after a Revert still
    asks. The port's “yes” is wrong.
- **174. Swarm 30-tick counter: start and reset.** Swarm; port L793.
  FORMAT says only "every 30 ticks (A5 −$8E8)". Start value and
  reset-versus-carry move the first check, or a later bite, by a few
  ticks. FORMAT: Timed hazards, L4291.
  → Settled: the `+$142` row of **Timed hazards**. A5 `-$8E8` is 30 at
    launch, counts only while `+$142` ≠ 0, is reset to 30 with the
    excess lost, and is never reset or saved otherwise. The port is
    wrong: start it at 30 once per launch, carry it across swarms and
    games, and count only while the swarm runs.
- **175. Flashlight test and swarm order in clock.** Swarm; port L797.
  FORMAT says level 9 without the flashlight clears it, not where in the
  clock. Differs only for same-tick events or a flashlight toggle under
  30 ticks. FORMAT: Timed hazards, L4291.
  → Settled: **Timed hazards** (the clock's steps) and the `+$142`
    row. The swarm is the clock's last step; level 9's flashlight test
    runs only when the 30-tick count runs out, after the reset and
    before the roll. The port is right on the order and wrong on the
    flashlight: test it only at the check.
- **176. Swarm roll draws random while swarm 0.** Swarm; port L800.
  Changes only the JT 150 sequence, which is seeded from the time; no
  outcome a player can see. FORMAT: Timed hazards, L4291.
  → Settled: the `+$142` row. With `+$142` = 0 nothing is drawn; a
    check that has just cleared the swarm on level 9 still draws one
    number, and the roll is `(r >> 8) & 7`. The port is right for a
    swarm already 0; the level 9 clearing check must still draw.
- **177. Swarm frame timer: > or ≥ period.** Swarm; port L802. "Passes"
  is ambiguous. Kind 0's two frames flip every 10 or 11 ticks; kind 1
  has one frame, so nothing changes. FORMAT: Screen overlays (the
  swarm), L3050.
  → Settled: **Screen overlays (the swarm)**, JT 23. The frame
    advances when the timer is above the period (`>`), the excess
    lost. The port is right.
- **181. Door and arena-exit sound position.** Sound; port L818. Cell
  centre versus the door's edge changes loudness and pan by at most half
  a cell; few would hear it. FORMAT: Which sound plays when, L3798,
  L3808.
  → Settled: **Which sound plays when** (the door and arena-exit
    rows). Both play at the centre of a cell: the door's from
    `door_list`, the exit's (14, 13). The port is right.
- **182. Shared header rate, one sound on two channels.** Sound; port
  L820. Needs the same sound on two channels at once with pitch on;
  rare. FORMAT: Playing a sound, L3732–3739.
  → Settled: **Playing a sound** (after step 6). The rate is patched
    in the resource's own header and written back when the channel is
    next used; no id plays on two channels at once. Cannot happen as
    asked; the port is right.
- **183. 22 kHz rate overflow when doubled twice.** Sound; port L824. An
  overflow: needs a 22 kHz sound on channel 1 or 2 with the Red Cloak
  and running at once. FORMAT: Playing a sound step 6, L3737–3742.
  → Settled: **Playing a sound**, step 6. Halving and doubling are
    `lsr.l` / `lsl.l` on 32 bits, so a 22 kHz sound doubled twice
    wraps to 23,482 Hz. The port is wrong: keep only the low 32 bits.
- **184. Pitch: channel asked for or used.** Sound; port L827. Matters
  only with the One Channel preference plus the Red Cloak or Bubbling
  Red Potion. FORMAT: Playing a sound, L3727, L3737–3741.
  → Settled: **Playing a sound**, step 6. Pitch tests the channel
    asked for, not the record used, so with one channel a sound asked
    for on 1 or 2 is still pitched; TURBO doubles on every channel.
    The port is wrong: use the channel asked for.
- **185. How _Random picks a sound variant.** Sound; port L830. Random
  either way; only a biased original mapping would show. _Random is
  apart from JT 150. FORMAT: Playing a sound step 2, L3717–3718.
  → Settled: **Playing a sound**, step 2, and **Global RNG**. One
    `_Random` r per play that passes step 4, variant
    `(r & $7FFF) mod count`; the game never seeds `randSeed`. The port
    is right.
- **186. Deadline death sound repeating after death.** Sound; port L832.
  Only the 132-hour and in-pyramid bomb deaths, both rare, and only in
  the ticks before the death alert. FORMAT: Timed hazards, L4296–4297;
  Level 24 and the endgame, L4522–4529.
  → Settled: **Level 24 and the endgame**. Each world tick through the
    death fade plays the deadline sound again, so it stutters, and the
    death alert's deactivate silences it. The port is wrong: it plays
    the sound once. Playtest: listen for the stutter.
- **187. Chain's 10210 order within the pull.** Sound; port L836. Every
  step lands in the same tick after Yes; order against the door move and
  the message cannot be perceived. FORMAT: Trigger values, L682; Which
  sound plays when, L3794.
  → Settled: **Trigger values**, rows 7 and 8. On Yes: sound 10210,
    then door 0's position, then STR# 2005[6]. The port is right.
- **188. Winning sequence's wait with sound off.** Sound; port L838.
  Only with sound off, once at the ending. FORMAT does not say what JT
  96 returns with no channels. FORMAT: Fade to white, L3596–3598; Which
  sound plays when, L3809.
  → Settled: **Channels**. JT 96 reads the busy byte with no channel
    check; switching sound off clears it, so the waits end at once;
    off since launch it is undefined. The port is right (not busy).
- **191. Text field after Speak.** Conversations; port L859. FORMAT is
  silent. Selected versus cleared is a small UI difference; only a caret
  left at the end would make new words append. FORMAT: Matching what the
  player types, L1006–1008.
  → Settled: **Matching what the player types**, step 1. The field is
    emptied when the prompt starts and after Speak, and Speak is
    dimmed while it is empty. The port is wrong: empty the field and
    dim Speak, rather than select the old text. Playtest: the field
    and Speak after a line is spoken.
- **192. Speak filter keys; line's colours.** Conversations; port L861.
  Keys answered: other events go to JT 286, so Return presses Speak and
  Command-period Bye; agrees. Colours unstated; dctb defaults suggest
  black on white. FORMAT: Running a conversation, L975–976; Keys in
  dialogs, L6662–6664; L6610–6612; index L7033.
  → Settled: **Running a conversation** and the `speak_dialog_filter`
    row. Every event goes to JT 286, so Return presses Speak only
    while it is lit; the line is drawn black on white. The port is
    right; it should also ignore Return while Speak is dimmed.
- **193. _Random to one of n strings.** Conversations; port L864. 24
  says pick from 2 or 3; random either way, only a biased original
  mapping would differ. FORMAT: Instructions, L986.
  → Settled: **Instructions** (op 2). The line is string
    `ii + abs(r) mod nn`; every say draws one, and nn is 1, 2 or 3.
    The port is right.
- **194. Op 3's k in keyword and offset.** Conversations; port L866.
  Strings at ii + k stated, agrees. The offset entry is not, but k is 0
  in every script, so it never matters. FORMAT: Instructions, L987,
  L991.
  → Settled: **Instructions** (op 3). Keyword j is string `ii + k + j`
    and jumps through offset entry `k + j`. The port is right.
- **195. Corpse state word ≥ 50 overlaps creatures.** Conversations;
  port L869. Unreachable: JT 92 gets only type_addl below $80, and the
  corpses are 0–27. FORMAT: Running a conversation, L933, L943;
  L884–887.
  → Settled: **Running a conversation**, step 3. n is below `$80` and
    0–27 in the shipped maps, so the words stop at `+$1E8`. Cannot
    happen.
- **196. About box window frame.** About box; port L880. FORMAT
  contradicts itself: **The About box** says borderless, the CODE 3 @342
  index row a dialog-frame window (procID 1). The port draws the dialog
  frame. FORMAT: Index CODE 3 @342, L7048; The About box, L6675.
  → Settled: **The About box**: `_NewCWindow` with procID 1, the
    `dBoxProc` frame, no title (CODE 3 @526); “borderless” was wrong.
    The port is right.
- **197. About box centring bounds.** About box; port L882. Counting the
  menu bar or not moves the box about 10 pixels; About box only. FORMAT:
  Index CODE 3 @342, L7048; JT 275, L7299.
  → Settled: **The About box** and the `create_about_window` row. The
    content is the logo's rect grown by 30 and 48 more at the bottom,
    centred on the game screen's whole gdRect, menu bar included. The
    port is right.
- **198. Credits' first baseline; CR position.** About box; port L884.
  Data: each line starts with CR (section); index says CR-terminated.
  Baseline unstated. Shifts the credits 12 pixels, About box only.
  FORMAT: Palettes (clut), L1056–1060; index CODE 3 @1062, L7052.
  → Settled: **The About box** and **Palettes (`clut`)**. Line 0 is
    empty; line k's baseline is strip top + 12k − s + 10, so the
    copyright starts 22 below the strip's top. The port is wrong:
    baseline 10 below the slot's top, and keep the empty line 0.
- **199. When the credits loop.** About box; port L888. About box only.
  FORMAT gives a 4-second pause at the start and each loop, not whether
  the last line scrolls off first. FORMAT: The About box, L6678–6679;
  index CODE 3 @836, L7051.
  → Settled: **The About box** and the `about_box` and
    `about_draw_credits` rows. One pixel every 6 ticks; the credits
    loop when the `#E` line reaches the strip (s = 433), after the
    last name has left the top, then wait 241 ticks. The port is
    wrong: loop then, not when the last line comes in.
- **200. About box erase and text colours.** About box; port L892. Not
  stated; About box only; cosmetic. FORMAT: Index CODE 3 @710, L7050.
  → Settled: **The About box** and the `about_box_draw` row. The About
    code sets no colours: erased white, text black. The port is right.
- **202. Entries 106–120 past a level's colours.** About box; port L897.
  Cannot happen: resource 128 is always loaded, so d6 is at least 145
  (levels 175–227). FORMAT: The level palette, L2600–2604.
  → Settled: **The level palette**, step 4. The plant always writes
    entries 106–120; with d6 ≤ 106, which happens in the winning
    sequence (d6 = 102), they reach no table. The port is right.
- **203. Default value at preferences +$3C.** Preferences; port L902.
  Protection is patched out and nothing reads +$3C; only the preferences
  file's bytes differ. FORMAT: Preferences (DLOG 130), L6744–6746; Copy
  protection, L6797–6799.
  → Settled: **Preferences (DLOG 130)**. `+$3C` is a long, 0 by
    default. The port is right.
- **204. Grey group frames in three dialogs.** Preferences; port L904.
  JT 286 runs @4548 on each update (grey $5555). Save and statistics
  reach JT 286, so grey, disagreeing; Saved Games unclear. Cosmetic.
  FORMAT implies grey frames for Save and the statistics; **the port
  differs**. FORMAT: The banner, L6602; index L7318, L7154–7155.
  → Settled: **Group frames** and the `draw_dialog_group_frames` row.
    Preferences, Save, Saved Games and the statistics get #555555
    frames that include the bottom and right edges. The port is wrong:
    draw them in #555555, not black.
- **205. Preferences OK reruns JT 138.** Preferences; port L907. The
  port sets the view up at the next frame; at most one frame differs.
  FORMAT: The view window, L6459–6462; Preferences, L6736.
  → Settled: **Preferences (DLOG 130)**. OK writes the record and runs
    JT 138 at once, changed or not. The port is right in effect.
- **206. Title-bar extent in saved-rect check.** Preferences; port L909.
  Decides only whether a saved window near the screen edge is accepted.
  FORMAT: Game windows, L6136–6138; index CODE 3 @13054, L7109.
  → Settled: **Interface windows** and the `validated_window_rect`
    row. The View must lie on the game screen's gdRect; the others,
    with 20 pixels added above the content, in GrayRgn. The port is
    wrong by one: 20 above, not 19.
- **207. Game windows' front-to-back order.** Preferences; port L912.
  Creation order is given, not stacking. The default panels do not
  overlap, so it shows only with windows the player moved. FORMAT: Index
  CODE 3 @11162, L7093.
  → Settled: the `open_game_windows` row. Each window is made in front
    of all others, so they stack View, Player, Messages, Inventory.
    The port is right.
- **208. Odd-height row in Low Resolution.** Preferences; port L915.
  Only the zoom box gives odd heights (zoomed View 435); one row.
  FORMAT: Low detail, L3461–3465; The view window, L6457–6458.
  → Settled: **Low detail (Low Resolution)** and **The view window**.
    An odd height would leave the offscreen's last row unwritten, but
    every View height the game makes is a multiple of 12, the zoom
    box's standard state included. Cannot happen: only an edited
    preferences file gives an odd height.
- **210. Gemstone 10-tick count not saved.** Gaps 64–70; port L969.
  Moves the first gemstone tick after a load by up to 10 ticks. FORMAT:
  Timed hazards, L4287; The timed-effects pulse, L4315–4316.
  → Settled: the Alien Gemstone step under **Timed hazards**. A5
    `-$8EA` is 10 at launch and is neither saved nor reset; a new
    game, a load and Revert continue it. The port is wrong in letter:
    keep the count for the whole run and set 10 only at start-up.
- **211. Arrival facing: off-grid neighbour.** Gaps 64–70; port L971.
  Off the grid: every level has a void border, so no arrival cell is on
  the edge. FORMAT: Changing level, L3983–3988; index L7456; L4847.
  → Settled: **Facing**. The neighbours are read with no bounds test,
    but no arrival cell is on the grid's edge. Cannot happen: every
    border is void, every `level_change_list` cell is in 1..30, and
    level 13 arrives on a carved exit.
- **212. Same-level teleport keeps swarm and routes.** Gaps 64–70; port
  L973. Only levels 20–23 have same-level teleports, and the swarm is
  always 0 there; JT 250 re-paths awake creatures on arrival. FORMAT:
  Changing level, L3971–3981; Entering a cell, L3895–3897.
  → Settled: the same-level bullet of **Changing level**. On the same
    level the load skips JT 15, 22, 156, 244 and 154: active creatures
    keep their routes and the swarm list keeps its entries. The port
    is right.

## 11. The port's remaining questions (10 December 2026)

What the port's `CLAUDE.md` still listed as open for pid-re after
`b7a9c6a`, and the marked choices in its code that no item above
answers. All are settled against the code.

- **213. Which rows CODE 5 @7282 fills.** The port fills the whole view
  and draws the walls over it (`Backdrop.Fill`).
  → Settled: **What the backdrop covers** under **Frame pipeline**. All
    of it is painted before any wall, and between them the fills reach
    every pixel no wall covers. The port is right.
- **214. The order of a door face's two ends.** It decides which faces
  take the `+$200` y bias (`ViewRenderer.AddDoor`).
  → Settled: **Door geometry**. Moving edge first, fixed edge second, on
    both faces; the cap runs from the +256 side to the +768 side. The
    port is wrong on the faces: it runs them from fixed to moving.
- **215. A door face's texture range.** The port uses the same range on
  both faces; FORMAT said the art stays pinned to the world.
  → FORMAT was wrong: **Door geometry**. The +768 face takes the
    mirrored range (`$400` − E to `$400` − S), so the art slides with
    the leaf on both sides. The port is wrong on the +768 face, which
    shows whenever a door is part open.
- **216. Whether a clip scales a leaf's texture range.** The port
  scales it.
  → Settled: **Door geometry**. @16202 multiplies its range by the
    fractions the clip left in the span. The port is right; the
    truncations are given there.
- **217. The level palette's other entries.** What the device's other
  unreserved entries hold, and a level with more than 230 colours.
  → Settled: **The level palette**, step 5. The entries are the Palette
    Manager's and the screen's, so the code has no answer. More than 230
    colours cannot happen (126). The port's choice stands.
- **218. The step clip's unwritten cases.** A step inside a blocked
  cell, and which tests the side cells get.
  → Settled: **Blocked cells**. y goes to `$3FF`; the side cells use JT
    161 alone. The port is right.
- **219. Trigger 23's door timer "at 0".** Reaching 0, or passing it.
  → Settled: **Timed hazards**, the clock's step 3: at 0 or less (74).
    The port is right.
- **220. A drop with the object table full.** Whether the line is posted
  and the treasure taken.
  → Settled: **Drop (JT 215, CODE 6 @3010)**. Both, before the object is
    made. The port is right.
- **221. A creature level with the old point.** Whether a step from
  there counts as moving away (`CreatureRules.StepRefused`).
  → Settled: **Following the route**. It does. The port is right.
- **222. A steering press made outside the View.** The port starts
  steering once the held pointer comes inside.
  → Settled: **Mouse steering (CODE 1 @1618)**. Only the first VBL of a
    press tests the pointer. The port is wrong: a press made outside
    never steers.
- **223. JT 168 with the object table full.** The port makes nothing.
  → Settled: **Items the game makes (JT 168, CODE 4 @5570)**. The item
    takes its t2 and t1 slots but has no object, so it is never offered.
    The port differs on purpose; the player sees the same.
- **224. Guards the original lacks.** A face parallel to the side plane
  (`FaceProjector`), and cells off the grid in the walk (`CellWalk`).
  → Settled: **Clipping (CODE 5 @15682)** divides by 0 and traps, so the
    port is right to drop the face. Off the grid cannot happen: see
    **Cell rows (JT 195, CODE 5 @10340)**.
