"""Export reference cases for testing a port against the original game's rules.

Every case comes from a model in tools/check_claims.py that the checks there
match against the game's own 68020 code in the emulator. The models are pure
Python, so this script needs the game data (data/) and out/a5_image.bin, but
not Ghidra.

    python tools/export_reference.py               # all files
    python tools/export_reference.py --out DIR     # somewhere else

Writes JSON to reference/port/ (git-ignored: it is derived from your game copy).
Each file is one object with flat int arrays, readable by Unity's JsonUtility;
tools/generated/PidReference.cs has the matching C# classes. Units are the
game's raw integers throughout (1024 per cell, 512 per turn, 16-bit colour
channels). See docs/REFERENCE_DATA.md for what each file holds.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_claims as cc  # noqa: E402
from mac_containers import resources_of_type  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
MAPS = ROOT / "data/hfs/Pathways_1995/Maps"
APP = ROOT / "data/hfs/Pathways_1995/Pathways Into Darkness.rsrc"
A5_IMAGE = ROOT / "out/a5_image.bin"
BELOW_A5 = 7592                 # bytes of A5 image below A5 (tools/ghidra_emulate.py)
LEVEL, WORLD = 16834, 9112


def header(source: str, doc: str, note: str = "") -> dict:
    return {"source": source, "doc": doc, "note": note}


class Game:
    def __init__(self):
        self.maps = MAPS.read_bytes()
        self.dpin = resources_of_type(APP, b"dpin")[128]
        self.a5 = A5_IMAGE.read_bytes()

    def level(self, n: int) -> bytes:
        return self.maps[n * LEVEL:(n + 1) * LEVEL]

    def world(self, n: int) -> bytearray:
        return bytearray(self.dpin[2876 + n * WORLD:2876 + (n + 1) * WORLD])

    def catalog(self) -> list:
        base = BELOW_A5 - 0x14D6
        return [[int.from_bytes(self.a5[base + i * 16 + 2 * k:base + i * 16 + 2 * k + 2], "big", signed=True)
                 for k in range(8)] for i in range(71)]

    def open_cells(self, n: int) -> list:
        lv = self.level(n)
        return [(x, y) for y in range(32) for x in range(32) if cc._sector(lv, x, y)[0] != 0]


def doors_of(world: bytes) -> list:
    return [v for i in range(15) for v in (cc._s16(world, 0x39C + 4 * i), cc._s16(world, 0x39E + 4 * i))]


# ---------------------------------------------------------------- weapons
def weapon_damage(game: Game) -> dict:
    """CODE 7 @17570: damage = base + base * (rank - cells) / 5 (truncating), knife flat 20."""
    bases = [(45, -1, None), (46, 51, 30), (48, 52, 40), (49, 53, 65), (49, 54, 80), (49, 55, 65),
             (50, 58, 600), (50, 59, 200), (50, 60, 400)]
    cases = []
    for weapon, mag, base in bases:
        for rank in range(9):
            dmg = [20 if base is None else base + cc._tdiv(base * (rank - c), 5) for c in range(16)]
            cases.append({"weapon": weapon, "magazine": mag, "rank": rank, "damageByCells": dmg})
    return {**header("CODE 7 @17570 (weapon_damage)", "FORMAT Damage",
                     "damageByCells[c] is the damage at c cells of range; rank = proficiency word."),
            "cases": cases}


# ---------------------------------------------------------------- creatures
def creature_paths(game: Game, per_level: int = 40) -> dict:
    """CODE 1 @2164 (JT 16): routes as direction codes 0..7 (N NE E SE NW W SW S)."""
    rng = random.Random(16)
    cases = []
    for L in range(25):
        level, base = game.level(L), game.world(L)
        opn = [c for c in game.open_cells(L) if cc._sector(level, *c)[0] not in (3, 7)]
        for _ in range(per_level):
            fx, fy = rng.choice(opn)
            tx, ty = max(0, min(31, fx + rng.randint(-7, 7))), max(0, min(31, fy + rng.randint(-7, 7)))
            world = bytearray(base)
            for i in range(15):                          # random door states
                world[0x39C + 4 * i:0x3A0 + 4 * i] = cc.w16(rng.choice([0, 1, 2])) + \
                    cc.w16(rng.choice([0, 512, 513, 1024]))
            creatures = []
            rows = list(range(min(cc._s16(world, 0), 12)))
            for r in rows:
                obj = cc._s16(world, 8 + r * 8)
                cx, cy = rng.choice(opn)
                world[0x3D8 + obj * 16:0x3D8 + obj * 16 + 8] = \
                    (cx * 1024 + 512).to_bytes(4, "big") + (cy * 1024 + 512).to_bytes(4, "big")
                creatures += [cx, cy]
            route = cc.path_model(level, bytes(world), rows, (fx, fy), (tx, ty))
            cases.append({"level": L, "fromX": fx, "fromY": fy, "toX": tx, "toY": ty,
                          "doors": doors_of(world), "creatureCells": creatures,
                          "routed": route is not None, "route": route or []})
    return {**header("CODE 1 @2164 (JT 16 creature pathfinder)", "FORMAT Pathing and movement",
                     "doors = 15 x (command, position); creatureCells = active creatures' cells "
                     "(x, y) pairs, each adding crowd cost; route = direction codes N NE E SE NW W SW S."),
            "cases": cases}


# ---------------------------------------------------------------- automap
def automap(game: Game) -> tuple[dict, dict]:
    rng = random.Random(190)
    floods, tiles = [], []
    for L in range(25):
        level, opn = game.level(L), game.open_cells(L)
        for _ in range(12):
            world = game.world(L)
            for i in range(15):
                world[0x39E + 4 * i:0x3A0 + 4 * i] = cc.w16(rng.choice([0, 512, 513, 1024]))
            cell, facing, light = rng.choice(opn), rng.randrange(512), rng.choice([3, 5, 7])
            seen = cc.explored_model(level, bytes(world), cell, facing, light)
            floods.append({"level": L, "cellX": cell[0], "cellY": cell[1], "facing": facing, "light": light,
                           "doors": doors_of(world), "seen": sorted(x + 32 * y for x, y in seen)})
        world = game.world(L)
        seen = {(x, y) for y in range(32) for x in range(32) if rng.random() < 0.7}
        pos, facing = rng.choice(opn), rng.randrange(512)
        seen.add(pos)
        grid = [cc.map_tile_model(level, bytes(world), seen, pos, facing, x, y)
                for y in range(-1, 33) for x in range(-1, 33)]
        ox, oy = cc.map_offset_model(seen)
        tiles.append({"level": L, "doors": doors_of(world), "seen": sorted(x + 32 * y for x, y in seen),
                      "playerX": pos[0], "playerY": pos[1], "facing": facing,
                      "tiles34x34": grid, "shiftX": ox, "shiftY": oy})
    return ({**header("CODE 7 @10116 (seen-map flood)", "FORMAT The automap (Check Map)",
                      "seen = cells marked, as x + 32 * y; light is view+$14 (3, 5, 7); "
                      "doors = 15 x (command, position)."), "cases": floods},
            {**header("CODE 2 @14962 (tile per cell), @14786 (centring)", "FORMAT The automap (Check Map)",
                      "tiles34x34 = resource-190 tile for cells x, y in -1..32, row-major (y outer); "
                      "shift is added before drawing."), "cases": tiles})


# ---------------------------------------------------------------- palette
def palette(game: Game) -> tuple[dict, dict, dict]:
    rng = random.Random(199)
    edge = [0, 1, 0x3FFF, 0x4000, 0x4001, 0x8000, 0xBFFF, 0xC000, 0xC001, 0xFFFE, 0xFFFF]
    true = [tuple(rng.choice(edge) if rng.random() < 0.3 else rng.randrange(0x10000) for _ in range(3))
            for _ in range(32)]
    flat = [c for rgb in true for c in rgb]
    builds = []
    settings = [(False, None, 0, True), (True, None, 0, True), (False, -1, 5, False), (False, 5, 3, True),
                (True, 6, 5, True)] + [(t % 2 == 1, t, a, True) for t in range(5) for a in (1, 2, 5, 8)] + \
        [(False, 0, 5, False), (True, 3, 2, False)]
    for tint, flash, amount, alive in settings:
        out, steps = cc.palette_build_model(true, tint, flash, amount, alive)
        builds.append({"tint": int(tint), "flashOn": flash is not None, "flashType": -99 if flash is None else flash,
                       "amount": amount, "alive": alive, "colours": [c for rgb in out for c in rgb],
                       "stepsBack": [c for rgb in steps for c in rgb]})
    fades = []
    for fade_in, duration in [(0, 16), (1, 16), (0, 0), (1, 0), (0, 28), (1, 7), (1, 40)]:
        frames = cc.palette_fade_model(true, bool(fade_in), duration)
        fades.append({"fadeIn": bool(fade_in), "duration": duration, "frameCount": len(frames),
                      "frames": [c for f in frames for rgb in f for c in rgb]})
    flashes = []
    for cls in sorted(cc.DAMAGE_FLASH):
        for shield in (False, True):
            t = cc.DAMAGE_FLASH[cls]
            amount = 5
            if shield and cls not in (1, -1):
                t, amount = 4, 2
            flashes.append({"damageClass": cls, "shield": shield, "flashType": t, "amount": amount,
                            "shakeTicks": 40 if cls == 1 else 0})
    note = "16-bit channels; colours and stepsBack are (R, G, B) per entry; stepsBack are 16-bit wrapping."
    return ({**header("CODE 5 @19096 (JT 206 build_palette)", "FORMAT Palette effects", note),
             "truePalette": flat, "cases": builds},
            {**header("CODE 5 @18174 (JT 199 fade)", "FORMAT Palette effects",
                      "frames = every palette shown, frameCount x entries x 3; one frame per 4 ticks, the last "
                      "exact."), "truePalette": flat, "cases": fades},
            {**header("CODE 6 @8682 (JT 237) -> JT 203", "FORMAT Palette effects",
                      "flashType 7 = view shake (no palette change); -1 = none (death fade only when the hit "
                      "kills). shield = the Pale Violet shield up."), "cases": flashes})


# ---------------------------------------------------------------- renderer
def jt145(pos, angle, dist, cos_t, sin_t):
    return pos[0] + (cos_t[angle & 511] * dist >> 10), pos[1] + (sin_t[angle & 511] * dist >> 10)


def renderer(game: Game) -> tuple[dict, dict, dict, dict]:
    cos_t = [round(1024 * math.cos(2 * math.pi * i / 512)) for i in range(512)]
    sin_t = [round(1024 * math.sin(2 * math.pi * i / 512)) for i in range(512)]
    half = int(512 * math.atan(0.8) / (2 * math.pi) + 1)
    reach = {light: int(light * 1024 / math.cos(math.atan(0.8)) + 0.5) for light in (3, 5, 7)}
    rng = random.Random(194)
    rows_cases, walks = [], []
    for L in range(25):
        level, opn = game.level(L), game.open_cells(L)
        for _ in range(8):
            cx, cy = rng.choice(opn)
            eye = (cx * 1024 + rng.randrange(1024), cy * 1024 + rng.randrange(1024))
            facing, light = rng.choice([0, 128, 256, 384, rng.randrange(512)]), rng.choice([3, 5, 7])
            tri = [eye, jt145(eye, facing + half, reach[light], cos_t, sin_t),
                   jt145(eye, facing - half, reach[light], cos_t, sin_t)]
            y_lo, y_hi, rows = cc.view_rows_model(tri)
            rows_cases.append({"corners": [c for p in tri for c in p], "yLo": y_lo, "yHi": y_hi,
                               "rowRanges": [v for r in rows for v in r]})
            calls = cc.cell_walk_model(level, (eye[0] >> 10, eye[1] >> 10), y_lo, y_hi, rows)
            walks.append({"level": L, "eyeX": eye[0], "eyeY": eye[1], "facing": facing, "light": light,
                          "yLo": y_lo, "yHi": y_hi, "rowRanges": [v for r in rows for v in r],
                          "calls": [v for c in calls for v in
                                    ((0, c[1][0], c[1][1], -1) if c[0] == "cell" else (1, c[1][0], c[1][1], c[2]))]})
    occ = []
    for _ in range(200):
        lst = []
        for _ in range(rng.randrange(2, 24)):
            lo = rng.randrange(-30, 384)
            lst.append({"type": rng.choice([0, 0, 0, 1, 2]), "lo": lo, "hi": lo + rng.randrange(0, 200),
                        "depth": rng.randrange(0, 8000)})
        lst.sort(key=lambda d: d["depth"])
        out = cc.occlusion_model(lst, 384)
        occ.append({"width": 384, "spans": [v for d in lst for v in (d["type"], d["lo"], d["hi"], d["depth"])],
                    "result": [v for d in out for v in (d["type"], d["lo"], d["hi"], d["depth"])]})
    walls = []
    for p1, p2 in [((1500, -400), (1500, 400)), ((300, 200), (3000, 900)), ((200, -150), (2600, -1500)),
                   ((400, 300), (8000, 300)), ((2000, -2500), (6000, 900))] + \
            [((rng.randrange(60, 9000), rng.randrange(-4000, 4000)),
              (rng.randrange(60, 9000), rng.randrange(-4000, 4000))) for _ in range(40)]:
        f, cx = 240, 192
        if not all(abs(l * 1280) < z * 1024 for z, l in (p1, p2)):
            continue                                     # the model covers walls fully in view
        xl, xr, cols = cc.wall_columns_model(p1, p2, 384, 128)
        walls.append({"depth1": p1[0], "lateral1": p1[1], "depth2": p2[0], "lateral2": p2[1],
                      "xLeft": xl, "xRight": xr, "textureColumns": cols})
    return ({**header("CODE 5 JT 194 / JT 195 (view triangle, cell rows)", "FORMAT View triangle and cell walk",
                      f"corners = eye then the two far points (x, y); far points are the eye moved view+$2C along "
                      f"facing +/- view+$1E ({half}); view+$2C = {reach[3]} / {reach[5]} / {reach[7]} for light 3 / 5 "
                      f"/ 7 (trig tables round(1024 cos), round(1024 sin)). rowRanges = (xLo, xHi) per row yLo.."
                      f"yHi-1, xHi exclusive."), "cases": rows_cases},
            {**header("CODE 5 @12052 (cell walk)", "FORMAT View triangle and cell walk",
                      "calls = 4 ints per drawer call in order: (0, x, y, -1) draw cell contents (@17190); "
                      "(1, x, y, faceCode) draw a face (@13440)."), "cases": walks},
            {**header("CODE 5 @10836 (JT 196 occlusion)", "FORMAT Occlusion (JT 196)",
                      "spans/result = 4 ints per span (type, left x, right x, mean depth), near first; "
                      "type 3 = removed."), "cases": occ},
            {**header("CODE 5 @14006 + @5708 (wall texture columns)", "FORMAT Texture mapping",
                      "384-wide view, facing 0, 128-texel tile; endpoints in view space (depth, lateral); "
                      "textureColumns[i] is the texel column at screen x = xLeft + i."), "cases": walls})


# ---------------------------------------------------------------- the rest
def sound_mix(game: Game) -> dict:
    cases = []
    for stereo in (False, True):
        for distance in list(range(0, 0x1400, 0x80)) + [0x3FF, 0x400, 0x401, 0xFFF]:
            for angle in range(0, 512, 32):
                loud, left, right = cc.sound_mix_model(distance, angle, stereo)
                cases.append({"stereo": stereo, "distance": distance, "angle": angle, "loudness": loud,
                              "left": -1 if left is None else left, "right": -1 if right is None else right})
    return {**header("CODE 2 @20580 (sound mix)", "FORMAT Distance, direction and mixing",
                     "mono: right = -1. Angle in 512ths relative to facing."), "cases": cases}


def labyrinth(game: Game) -> dict:
    cases = []
    for seed in (1, 2, 3, 100, 12345, 0xB400, 0xFFFF):
        g = cc.labyrinth_model(seed)
        cases.append({"seed": seed, "cells32x32": [g[y][x] for y in range(32) for x in range(32)]})
    return {**header("CODE 4 @6864 (Labyrinth carver)", "FORMAT The Labyrinth generator",
                     "cells32x32 row-major, 1 = floor, 0 = void."), "cases": cases}


def autoload(game: Game) -> dict:
    catalog, rng = game.catalog(), random.Random(225)
    cases = []
    pool = [51, 52, 53, 54, 55, 56, 58, 59, 6, 8, 10, 46, 49, 28]
    for _ in range(200):
        recs = [[rng.choice([46, 49, 48, 50]), 0, -1, -1]]

        def add():
            first, prev = -1, None
            for _ in range(rng.randrange(0, 4)):
                i = len(recs)
                item = rng.choice(pool)
                recs.append([item, 0, -1, -1])
                if catalog[item][6] > 0:
                    if len(recs) < 40:
                        recs[i][2] = add()
                else:
                    recs[i][2] = rng.choice([0, 0, 3, 8])
                if prev is None:
                    first = i
                else:
                    recs[prev][3] = i
                prev = i
            return first
        recs[0][2] = add()
        recs[0][3] = add()
        pick = cc.autoload_pick_model([tuple(r) for r in recs], 0, 0, catalog)
        cases.append({"records": [v for r in recs for v in r], "root": 0, "weapon": 0, "pick": pick})
    return {**header("CODE 6 @4858 (JT 225 magazine pick)", "FORMAT Reload",
                     "records = 4 words per inventory record (id, state, word 2, next); word 2 is the first child "
                     "for containers (catalog w6 > 0, including weapons) and the round count for magazines."),
            "cases": cases}


def mouse_steering(game: Game) -> dict:
    cases = []
    for w, h in ((384, 288), (272, 204)):
        for y in range(-4, h + 5, 8):
            for x in range(-4, w + 5, 8):
                k = cc.mouse_keys_model(x, y, w, h)
                cases.append({"width": w, "height": h, "x": x, "y": y,
                              "keys": sum(b for name, b in (("forward", 1), ("back", 2), ("left", 4), ("right", 8))
                                          if name in k)})
    return {**header("CODE 1 @1618 (mouse steering)", "FORMAT Player movement",
                     "keys bits: 1 forward, 2 back, 4 turn left, 8 turn right; x, y local to the view "
                     "window's portRect."), "cases": cases}


def keys(game: Game) -> dict:
    """CODE 1 @998: the default key table, and what each set of held keys does in one poll."""
    base = BELOW_A5 - 0x1B98
    table = [(int.from_bytes(game.a5[base + 6 * k:base + 6 * k + 2], "big"),
              int.from_bytes(game.a5[base + 6 * k + 2:base + 6 * k + 4], "big")) for k in range(26)]
    cases = []
    for running in (False, True):
        for combo in cc.KEY_COMBOS:
            for facing in cc.KEY_FACINGS:
                for glance in cc.KEY_GLANCES:
                    f, g, moves, fire, crystal = cc.keys_model(combo, table, facing, glance, running)
                    cases.append({"pressed": sorted(combo), "running": running, "facing": facing, "glance": glance,
                                  "facingOut": f, "glanceOut": g, "moves": [v for m in moves for v in m],
                                  "fire": fire, "crystal": crystal})
    return {**header("CODE 1 @998 (keys)", "FORMAT Player movement, Keys",
                     "keyTable = the default table (A5 -$1B98), 26 x (Mac key code, action bit), checked in "
                     "this order; pressed = Mac key codes held. moves = JT 145 calls in order, as (speed, angle) "
                     "pairs; facing and angle in 512ths. fire / crystal = device +$22 / +$23 set. running = A5 "
                     "-$1BCE, the run toggle, which only the typed code TURBO flips (CODE 3 @14402)."),
            "keyTable": [v for t in table for v in t], "cases": cases}


def player_step(game: Game, per_level: int = 120) -> dict:
    """CODE 7 @11560: doors, pillars and Sentinels stop a step at the cell edge, and the player slides."""
    rng, cases = random.Random(3768), []
    for L in range(25):
        lv = game.level(L)
        doors = [v for _ in range(15) for v in (rng.choice([0, 0, 2]), rng.choice([0, 512, 513, 1024]))]
        cells = [(x, y) for y in range(1, 31) for x in range(1, 31)]
        spots = [c for c in cells if cc._sector(lv, *c)[0] == 4 and 0x88 <= cc._sector(lv, *c)[1] <= 0x8B]
        sentinel = spots[0] if spots else None

        def door_blocks(x, y):                           # JT 161
            kind, ta = cc._sector(lv, x, y)
            return kind == 7 or (kind == 2 and (doors[2 * ta + 1] > 512 or doors[2 * ta] == 2))

        def blocks(x, y):
            return door_blocks(x, y) or (x, y) == sentinel

        starts = [c for c in cells if cc._sector(lv, *c)[0] not in (0, 7)]
        targets = [c for c in cells if blocks(*c)]
        n = 0
        while n < per_level:
            if n % 3 == 0 and targets:                   # aim at a blocking cell from beside it
                t = rng.choice(targets)
                c = (t[0] + rng.choice([-1, 0, 1]), t[1] + rng.choice([-1, 0, 1]))
                if c not in starts:
                    continue
                old = (c[0] * 1024 + rng.randrange(1024), c[1] * 1024 + rng.randrange(1024))
                new = (t[0] * 1024 + rng.randrange(1024), t[1] * 1024 + rng.randrange(1024))
            else:
                c = rng.choice(starts)
                old = (c[0] * 1024 + rng.randrange(1024), c[1] * 1024 + rng.randrange(1024))
                new = (old[0] + rng.randrange(-700, 701), old[1] + rng.randrange(-700, 701))
            if (new[0] >> 10, new[1] >> 10) not in cells:
                continue
            out = cc.step_clip_model(blocks, door_blocks, old, new)
            panel = (new[0] >> 10, new[1] >> 10) == sentinel
            cases.append({"level": L, "doors": doors, "sentinelX": sentinel[0] if sentinel else -1,
                          "sentinelY": sentinel[1] if sentinel else -1, "oldX": old[0], "oldY": old[1],
                          "newX": new[0], "newY": new[1], "outX": out[0], "outY": out[1], "shieldPanel": panel,
                          "panelSide": cc._sector(lv, *sentinel)[1] - 0x88 if panel else -1})
            n += 1
    return {**header("CODE 7 @11560 (step clip)", "FORMAT Player movement, Blocked cells",
                     "doors = 15 x (command, position); a door blocks when position > 512 or command = 2, a pillar "
                     "(nibble 7) always. sentinel = one active Sentinel (type 11, not reacting) on that cell, or -1. "
                     "out = the point after this clip only; the void keep-out (CODE 7 @11914) comes after and is "
                     "not applied. shieldPanel: the step lands on the Sentinel's cell, which shows its panel "
                     "(side = type_addl - $88) for 6 ticks."),
            "cases": cases}


def creature_revert(game: Game, n: int = 3000) -> dict:
    """CODE 7 @3242: the player's step is undone when it ends under 340 from an active creature and nearer."""
    cases = []
    for old, new, pts in cc.revert_cases(random.Random(151), n):
        undone = cc.revert_model(old, new, pts)
        out = old if undone else new
        cases.append({"oldX": old[0], "oldY": old[1], "newX": new[0], "newY": new[1],
                      "creatures": [v for p in pts for v in p], "reverted": undone, "outX": out[0], "outY": out[1]})
    return {**header("CODE 7 @3242 (creature revert)", "FORMAT Player movement, Creature revert",
                     "creatures = (x, y) of each active creature slot's object, any state, up to 12. "
                     "distance = JT 151, min + (max >> 1) of |dx| and |dy|. reverted when any creature is < 340 "
                     "from new and nearer to new than to old; then out = old, with no sliding. This is the last "
                     "step of CODE 7 @11914, applied to the point the step clip and the void keep-out leave."),
            "cases": cases}


def statistics(game: Game) -> dict:
    rng, cases = random.Random(87), []
    for _ in range(150):
        c = dict(kills=[rng.choice([0, 0, rng.randrange(1, 400)]) for _ in range(17)],
                 dealt=rng.randrange(0, 200000), taken=rng.choice([0, rng.randrange(1, 20000)]),
                 points=rng.randrange(0, 42), treasure=rng.randrange(0, 900000),
                 clock=rng.randrange(0, 0x1B30F00), escaped=rng.random() < 0.5,
                 hp=rng.choice([0, 300]), accuracy=rng.randrange(0, 101))
        out = cc.stats_model(**c)
        cases.append({**c, "bodyCountValues": out["body"], "damageValues": out["damage"],
                      "scoreValues": out["score"]})
    return {**header("CODE 7 JT 247, CODE 2 @16600 / @16860 (statistics)", "FORMAT Statistics (DLOG 2004)",
                     "the value column of each panel, lines separated by \\r; kills by creature type 0..16."),
            "cases": cases}


def scri_similarity(game: Game) -> dict:
    words = [b"dark", b"darkness", b"lock", b"locked", b"key", b"keys", b"bye", b"crystal", b"crystals",
             b"gem", b"gemstone", b"door", b"doors", b"bomb", b"nuclear", b"help", b"hello", b"who", b"what"]
    rng, cases = random.Random(21), []
    for a in words:
        for b in words:
            cases.append({"a": a.decode(), "b": b.decode(), "score": cc.scri_similarity(a, b)})
    for _ in range(100):
        a = bytes(rng.choice(b"abcdeklnorst") for _ in range(rng.randrange(1, 9)))
        b = bytes(rng.choice(b"abcdeklnorst") for _ in range(rng.randrange(1, 9)))
        cases.append({"a": a.decode(), "b": b.decode(), "score": cc.scri_similarity(a, b)})
    return {**header("CODE 2 (JT 21) keyword match", "FORMAT scri",
                     "Ratcliff/Obershelp score 0..100 as the interpreter computes it; a match needs > 80."),
            "cases": cases}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=ROOT / "reference/port")
    args = ap.parse_args()
    game = Game()
    args.out.mkdir(parents=True, exist_ok=True)
    flood, tiles = automap(game)
    build, fade, flash = palette(game)
    rows, walk, occ, walls = renderer(game)
    files = {
        "weapon_damage": weapon_damage(game), "creature_paths": creature_paths(game),
        "automap_flood": flood, "automap_tiles": tiles,
        "palette_build": build, "palette_fade": fade, "damage_flash": flash,
        "view_rows": rows, "cell_walk": walk, "occlusion": occ, "wall_texture": walls,
        "sound_mix": sound_mix(game), "labyrinth": labyrinth(game), "autoload": autoload(game),
        "mouse_steering": mouse_steering(game), "keys": keys(game), "player_step": player_step(game),
        "creature_revert": creature_revert(game), "statistics": statistics(game),
        "scri_similarity": scri_similarity(game),
    }
    total = 0
    for name, doc in files.items():
        text = json.dumps(doc, separators=(",", ":"))
        (args.out / f"{name}.json").write_text(text, encoding="utf-8")
        total += len(text)
        print(f"  {name + '.json':22s} {len(doc['cases']):5d} cases  {len(text) / 1024:8.1f} KB")
    print(f"wrote {len(files)} files, {total / 1024:.0f} KB, to {args.out}")


if __name__ == "__main__":
    main()
