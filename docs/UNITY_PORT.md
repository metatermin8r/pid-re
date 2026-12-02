# Pathways Into Darkness — Unity port mapping

To test the port against the original rules case by case, see
`docs/REFERENCE_DATA.md` (reference JSON plus `tools/generated/PidReference.cs`).

How `docs/FORMAT.md` maps onto the Unity port. Each item is marked
**DERIVED** (matches the original’s rule) or **ACCOMMODATION**
(chosen to look right). The spec is implementation-neutral; this
file is not.

---

## Units

**DERIVED** scale.

| quantity | raw | Unity |
|---|---|---|
| 1 cell | `$400` (1024) | `PidConst.SectorSize` = 3.0 |
| metres | — | `RawToMetres` = 3/1024 |
| wall height | 1023 | `WallHeight` = 3 × 1023/1024 = 2.997 |
| eye height | 614 | `EyeHeight` = 3 × 614/1024 = 1.799 |

Keep all game logic in integer raw units; convert only at the
transform.

---

## Camera

**DERIVED, already correct.**

Game view locked 4:3. Camera vertical FOV = 61.927513. Because
`tan(HFOV/2) = tan(VFOV/2) * 4/3` exactly, this reproduces PID’s
horizontal 77.3196 degrees exactly. No change needed.

Both authored original viewports (272 × 204 and 384 × 288) are 4:3
and both give `tan(HFOV/2) = 0.8`, `tan(VFOV/2) = 0.6`.

---

## Movement

`walkSpeed` 3.0 units/sec is **DERIVED-EQUIVALENT**: 17 units per
VBL at 60 Hz = 1020 units/sec = 0.996 cells/sec. Running should be
6.0 (34 units/VBL).

24 is **not** the walk step; it is run-backward and run-strafe.
Red Cloak (`+$134`) does not scale the JT 145 step.

---

## Implemented (DERIVED)

These were accommodations or “planned” when this file was first
written. They now follow the original’s rule.

| item | port | original |
|---|---|---|
| textures | R8 index (point, no mips, no sRGB) | `.256` palette index |
| shade LUTs | one 256×16 per `(level, resource, variation)` | `out[band][i] = i + ((N-1-off)*band)/14`; band 15 = `$0F` (15) |
| wall texture `u` | perspective-correct (GPU default); `_AffineUV` stays OFF | CODE 5 @5708: `u = u0 + du × num / den` per column, linear `v`; `check_claims.py wall_texture` |
| shader | `PID/Indexed`: band + hash dither | octagonal metric + Galois LFSR (`#$B400` (46080)) |
| `PidShade` | `view+$14` 3/5/7 | JT 239 |
| floors / ceilings | collision mesh only; not in the render mesh | no floor/ceiling geometry |
| `PidBackdrop` | full-screen gradient, knots 2/5+3/5 lit, 3/10+7/10 unlit | JT 179 / A5 `-$17FA` (6138) |
| tag spans | 1: 0..1024; 2: 256..1024; 3: 0..768; 4: 256..768 | CODE 5 @13440 / @13722 |
| corner chamfers | tag 5, dirs 4–7 | @13550 |
| `PidDoor` | position 0..1024; three-quad slab in two submeshes; texture-driven rates; collide at 512 | @16202; A5 `-$8E0` (2272) `+$A`; JT 161 `cmpi.w #$200` / `bgt` |
| billboard lift | bottom = −614 + s1 lift; top = bottom + s1 height | CODE 5 @1454 / @17522 |

Band formula (octagonal metric; interpolate `(depth + |lateral|/2)`
at the vertex, not per-fragment Euclidean):

```
band = ((15 * (depth + |lateral|/2)) / view+$14) >> 10, clamped to 15
```

`view+$14` is 7 (IR), 5 (flashlight), or 3 (else). A5 `-$1BCC` (7116)
is dead (always 0); do not implement its branch.

Interpolate the band **screen-linearly** (`noperspective`), not with
the default perspective-correct interpolation. The original computes
the band at each end of a wall span and steps it linearly in screen
x (FORMAT **Texture mapping: walls are perspective-correct**). True
depth along an oblique wall is not linear in screen x (1/depth is),
so the original's middle of an oblique wall is darker than its real
distance; perspective-correct band interpolation loses that. Texture
`u` is the opposite: it **is** perspective-correct in the original.

Sprites take one band for the whole sprite (no per-pixel depth). Shapes
with byte `+8` set treat texels 1–15 as translucency: the pixel becomes
`table[texel × 256 + pixel behind]` (CODE 5 @8908). The port does not
do this yet.

View window: the original keeps the view 4:3 when resized (width a multiple of 16, at least
128) and the field of view never changes with size; Low Resolution renders at half size and
scales up (FORMAT **The view window**).

Visibility: the original draws only cells inside the view triangle,
`light × 1024` deep, which is black beyond anyway, and trims sprites
horizontally behind nearer walls (JT 196). A sprite seen past both sides
of a nearer pillar shows on one side only there; a depth buffer shows
both. Textured floors and ceilings (resources 195–202) are in the code
but switched off; enabling them would be a departure from the shipped
game.

Palette effects (FORMAT **Palette effects**) all act on colours after
the index lookup: the IR tint is `max(R, G, B) × orange`, flashes blend
toward a colour by `amount / 8` and step back every 8 ticks, and fades
run in 4-tick steps. A post-process on the final colour reproduces
them; entry 0 (white) is never changed.

Index 2 remains the billboard alpha key. Wall overlays paste
unconditionally over index-2 placeholders (CODE 5 @2030); the R8
export already composites those.

---

## What is currently an accommodation

Honest list. These do **not** match the original’s rule.

- **Hash dither.** The original advances a Galois LFSR (tap
  `#$B400` (46080)) per pixel. Without the IR goggles it restarts at
  1 for every wall and sprite span, so each surface's dither is fixed
  and does not change between frames; with the goggles it runs on
  across spans and frames and shimmers (FORMAT **Dither LFSR**). A
  shader could match the steady case per surface, from the pixel's
  index within the span; the port's hash of screen position and time
  only matches the goggles case.
- **Backdrop `_Edge` colour.** The port picked 0.12 grey by eye.
  On Ground Floor the exact bright end after clut 129 at index 106
  is (30, 30, 30) = 30/255 = 0.1176. Other levels plant other cluts
  (130–135), tinted red, blue, cyan, yellow or green with a bright
  end of 60 on the tinted channels (FORMAT **The planted fade
  colours**); the port should take the colour per level. Dark end dithers (2, 2, 2) vs
  `$0F` black; `$79` (121) is leftover unique (245, 171, 94) and
  is never emitted by CODE 5 @4742.
- **Proximity door auto-open.** PID has no such thing. Doors open
  from the trigger dispatch, not from walking near them.
- **Door initial position hardcoded closed.** The level JSON does
  not carry t3 (`+$3D4` (980), 50 bytes).
- **Door resource hardcoded to 192.** The manifest already has
  `wall_resource` per level (192 / 193 / 194).
- Mouse look; the original turns in `±2` or `±4` steps per VBL of a
  512-unit circle, and Shift glances up to `±128` in steps of 8
  (FORMAT **Player movement**) (0 = east, 128 = south, 256 = west, 384 = north;
  corrected 2026-12-01, FORMAT `+0x0752`). If the port was built
  on the old 0 = west reading, its saves and spawn facings are 180°
  off.

---

## TODO (gaps in the source prompt, not invented)

- **Span order on ties.** The original sorts spans with the V7 Unix
  `qsort`, which is not stable (FORMAT **View triangle and cell
  walk**). A port with a stable sort can order equal-key spans
  differently; only that algorithm reproduces the original exactly.
- **Interface behaviour worth copying** (FORMAT **Interface windows**,
  **Dialogs and alerts**): a click on a panel that is not in front
  also acts; the view dims while paused; the arming code is 6580334;
  Escape does not cancel the original's dialogs.
- **Points raise max health.** Each scoring pickup sets max HP to
  `60 + 20 × ⌊points / 4⌋` when that is higher (FORMAT **Pickup,
  drop and Search**, Score). Check the port does this.
- Creature movers and projectiles-through-doors are not mapped
  here. The automap is in FORMAT **The automap (Check Map)**: mark
  cells only on entering a cell, with the cone flood, not by
  distance or line of sight.
