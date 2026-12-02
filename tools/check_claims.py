"""Check documented behaviour by running the game's own code in the emulator.

Each check sets up the smallest state the routine reads, calls the original
68020 code through tools/ghidra_emulate.py, and compares the result with what
docs/FORMAT.md says. Prints PASS or FAIL per check; exits non-zero on a FAIL.

    python tools/check_claims.py              # every check
    python tools/check_claims.py cedar_timer  # one check

Needs the Ghidra project from tools/ghidra_import.py and GHIDRA_INSTALL_DIR.
Screen-redraw and sound routines the checks reach are stubbed with an RTS in
emulator memory only; the project is opened read-only.
"""
from __future__ import annotations

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ghidra_emulate import A5, PidEmulator, code_addr  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PLAYER_PTR = A5 - 0x1A8A      # long: live player record (2876 bytes)
WORLD_PTR = A5 - 0x1A86       # long: live world block (9112 bytes)
LEVEL_PTR = A5 - 0x1A82       # long: live Maps level record (16834 bytes)
PATHS_PTR = A5 - 0x9B4        # long: 12 path records x 32 bytes (JT 14)
RTS = b"\x4E\x75"


def w16(v: int) -> bytes:
    return (v & 0xFFFF).to_bytes(2, "big")


def s16(b: bytes) -> int:
    return int.from_bytes(b, "big", signed=True)


def s32(v: int) -> int:
    v &= 0xFFFFFFFF
    return v - (1 << 32) if v & 0x80000000 else v


def stub(emu: PidEmulator, *sites: tuple[int, int]) -> None:
    for seg, off in sites:
        emu.write(code_addr(seg, off), RTS)


def new_player(emu: PidEmulator) -> int:
    p = emu.alloc(0xC00)
    emu.write(PLAYER_PTR, p.to_bytes(4, "big"))
    return p


def reset_player(emu: PidEmulator, p: int) -> None:
    emu.write(p, b"\x00" * 0x33C + b"\xFF" * (256 * 8))   # inventory slots free
    emu.write(p + 0x192, w16(-1))                          # no ready crystal
    emu.write(p + 0x198, w16(-1))                          # no ready weapon
    emu.write(p + 0x60, w16(600) + w16(600))               # HP / max HP


# ---------------------------------------------------------------- checks
def check_cedar_timer(emu: PidEmulator) -> bool:
    """CODE 7 @12696: the Cedar Box timer +$144 clones via JT 227 on expiry, or at once on rest."""
    stub(emu, (3, 3082), (3, 3286), (6, 8632))   # inventory redraws, heal
    p = new_player(emu)
    cases = [  # label, timer, elapsed, rest flag, remembered id
        ("play, 60 of 3600 ticks", 3600, 60, 0, 51),
        ("play, timer reaches 0", 60, 60, 0, 51),
        ("play, timer overshoots", 30, 60, 0, 51),
        ("rest, timer running", 3600, 0x6270, 1, 51),
        ("rest, Red Cloak quantum", 3600, 0x3138, 1, 51),
        ("rest, timer idle", 0, 0x6270, 1, 51),
        ("play, timer idle", 0, 60, 0, 51),
        ("rest, remembered id 0 (Map)", 3600, 0x6270, 1, 0),
    ]
    ok = True
    for label, t0, dt, rest, rid in cases:
        reset_player(emu, p)
        emu.write(p + 0x33A, w16(0))                                  # walk head
        emu.write(p + 0x33C, w16(8) + w16(0) + w16(1) + w16(-1))      # Cedar Box, child slot 1
        emu.write(p + 0x344, w16(51) + w16(0) + w16(8) + w16(-1))     # Walther magazine x8
        emu.write(p + 0x144, w16(t0) + w16(rid) + w16(8 if rid else 0))
        emu.call("timed_effects_pulse", dt, rest)
        clone = emu.read(p + 0x33C + 2 * 8, 8)
        cloned = clone[:2] != b"\xFF\xFF"
        want = t0 != 0 and (t0 - dt < 1 or rest == 1)
        good = cloned == want and (not cloned or s16(clone[:2]) == rid)
        ok &= good
        print(f"  {'ok ' if good else 'BAD'} {label:30s} timer {t0:5d} -> "
              f"{s16(emu.read(p + 0x144, 2)):5d}  clone: "
              f"{'id ' + str(s16(clone[:2])) if cloned else 'none'}")
    return ok


def check_weapon_damage(emu: PidEmulator) -> bool:
    """CODE 7 @17570: damage = base + base*(rank - cells)/5, no clamp; knife flat 20."""
    p = new_player(emu)
    ok = True
    for weapon, mag, base, label in [(46, 51, 30, "Walther P4"), (48, 52, 40, "MP-41"),
                                     (49, 54, 80, "AK-47 + HE"), (45, None, None, "Survival Knife")]:
        for rank in (0, 3):
            reset_player(emu, p)
            emu.write(p + 0x33C, w16(weapon) + w16(1) + w16(1 if mag else -1) + w16(-1))
            if mag:
                emu.write(p + 0x344, w16(mag) + w16(0) + w16(8) + w16(-1))
            emu.write(p + 0x198, w16(0))
            for i in range(8):
                emu.write(p + 0x66 + i * 6, w16(rank) + b"\x00" * 4)
            got = [s32(emu.call("weapon_damage", c * 1024 + 512)["d0"]) for c in range(15)]
            want = [20] * 15 if base is None else \
                [base + int(base * (rank - c) / 5) for c in range(15)]   # divs truncates
            good = got == want
            ok &= good
            print(f"  {'ok ' if good else 'BAD'} {label:15s} rank {rank}: "
                  + " ".join(f"{v:4d}" for v in got))
    print("  cells:                    " + " ".join(f"{c:4d}" for c in range(15)))
    return ok


def check_creature_hit(emu: PidEmulator) -> bool:
    """CODE 7 @2536: HP -= damage, alive while HP >= 0, no sign test; immunity mask +$08."""
    stub(emu, (4, 3730), (7, 4214))   # creature sound/animation helpers
    p = new_player(emu)
    world = emu.alloc(0x2398)
    emu.write(WORLD_PTR, world.to_bytes(4, "big"))
    dmg = emu.alloc(2)
    cases = [  # label, creature type, HP, damage, hit class, expected HP, expected state
        ("Headless, 30 damage", 1, 100, 30, 0x40, 70, None),
        ("Headless, -6 damage (long shot)", 1, 100, -6, 0x40, 106, None),
        ("Headless, -48 damage", 1, 100, -48, 0x40, 148, None),
        ("Headless, exactly to 0", 1, 30, 30, 0x40, 0, None),
        ("Headless, below 0", 1, 10, 30, 0x40, -20, 4),
        ("Phantasm, bullet (mask $C1)", 2, 100, 30, 0x40, 100, None),
    ]
    ok = True
    for label, ctype, hp, amount, kind, want_hp, want_state in cases:
        reset_player(emu, p)
        emu.write(p + 0x56, (0).to_bytes(8, "big"))                    # player far from it
        emu.write(world, b"\x00" * 0x2398)
        emu.write(world, w16(1))                                       # one t0 record
        emu.write(world + 2, w16(ctype) + w16(hp) + w16(0) + w16(0))   # type, HP, -, object 0
        obj = world + 0x3D8
        emu.write(obj, (20 * 1024).to_bytes(4, "big") + (20 * 1024).to_bytes(4, "big"))
        emu.write(obj + 8, b"\x00" * 8)
        emu.write(p + 0x216, w16(1))
        emu.write(p + 0x218, w16(0) + b"\x01\x00" + b"\x00" * 12)    # runtime slot 0, state 1
        emu.write(dmg, w16(amount))
        emu.call("creature_apply_hit", 0, kind, dmg)
        got_hp = s16(emu.read(world + 4, 2))
        state = emu.read(p + 0x21A, 1)[0] & 0x3F
        good = got_hp == want_hp and (want_state is None or state == want_state)
        ok &= good
        print(f"  {'ok ' if good else 'BAD'} {label:32s} HP {hp:4d} -> {got_hp:4d}"
              f"  state {state}")
    return ok


# ---------------------------------------------------------------- creature pathing
PATH_DX = [0, 1, 1, 1, -1, -1, -1, 0]     # A5 -$9C4, by direction code
PATH_DY = [-1, -1, 0, 1, -1, 0, 1, 1]     # A5 -$9D4
PATH_VERT = [11, 0, 11, 7, 0, 11, 7, 11]  # A5 -$9F4: vertical part of a diagonal (11 = none)
PATH_HORZ = [11, 2, 11, 2, 5, 11, 5, 11]  # A5 -$9E4: horizontal part of a diagonal
PATH_ORDER = [(0, -1, 0), (-1, 0, 5), (1, 0, 2), (0, 1, 7),      # N W E S
              (-1, -1, 4), (1, -1, 1), (-1, 1, 6), (1, 1, 3)]    # NW NE SW SE
DIR_NAME = ["N", "NE", "E", "SE", "NW", "W", "SW", "S"]


def _s16(b: bytes, o: int) -> int:
    return int.from_bytes(b[o:o + 2], "big", signed=True)


def _sector(level: bytes, x: int, y: int) -> tuple[int, int]:
    o = 450 + (y * 32 + x) * 16
    return level[o + 14] & 0x0F, level[o + 15]


def path_model(level: bytes, world: bytes, active_rows: list[int],
               frm: tuple[int, int], to: tuple[int, int]) -> list[int] | None:
    """docs/FORMAT.md's reading of JT 16 (CODE 1 @2164: @2444, @2766, @2926, @3776)."""
    (fx, fy), (tx, ty) = frm, to
    spanx, spany = abs(fx - tx), abs(fy - ty)
    if spanx >= 8 or spany >= 8:
        return None
    ox = max(0, min(24, min(fx, tx) - (8 - spanx) // 2))
    oy = max(0, min(24, min(fy, ty) - (8 - spany) // 2))
    g = [[0] * 8 for _ in range(8)]
    for y in range(8):
        for x in range(8):
            t, a = _sector(level, ox + x, oy + y)
            if t in (0, 3, 7):
                g[y][x] = 8
            elif t == 2:
                cmd, pos = _s16(world, 0x39C + a * 4), _s16(world, 0x39E + a * 4)
                g[y][x] = 0x80 if (pos <= 0x200 and cmd != 2) else 8
            else:
                g[y][x] = 0x80
    for row in active_rows:
        obj = _s16(world, 8 + row * 8)
        o = 0x3D8 + obj * 16
        rx = (int.from_bytes(world[o:o + 4], "big", signed=True) >> 10) - ox
        ry = (int.from_bytes(world[o + 4:o + 8], "big", signed=True) >> 10) - oy
        if 0 <= rx < 8 and 0 <= ry < 8 and g[ry][rx] & 0x80:
            g[ry][rx] += 1
    sx, sy, ex, ey = fx - ox, fy - oy, tx - ox, ty - oy
    g[ey][ex], g[sy][sx] = 10, 9
    if (sx, sy) != (ex, ey):
        q, h, found = [(sx, sy, 0)], 0, False
        while h != len(q) and not found:
            x, y, w = q[h]
            if w:
                q.append((x, y, w - 1))
            else:
                for ddx, ddy, code in PATH_ORDER:
                    nx, ny = x + ddx, y + ddy
                    if 0 <= nx < 8 and 0 <= ny < 8:
                        v = g[ny][nx]
                        if v & 0x80:
                            q.append((nx, ny, v & 0x7F))
                            g[ny][nx] = code
                        elif v == 10:
                            g[ny][nx], found = code, True
                            break
            h += 1
        if not found:
            return None
    steps, x, y = [], ex, ey
    d = g[y][x]
    while d != 9 and len(steps) < 28:
        if PATH_HORZ[d] == 11:
            steps.append(d)
        else:
            pair = [PATH_VERT[d], PATH_HORZ[d]] if g[y][x - PATH_DX[d]] == 8 \
                else [PATH_HORZ[d], PATH_VERT[d]]
            steps.append(pair[0])
            if len(steps) < 28:
                steps.append(pair[1])
        x, y = x + PATH_DX[d ^ 7], y + PATH_DY[d ^ 7]
        d = g[y][x]
    return steps[::-1] if d == 9 else None


def check_creature_path(emu: PidEmulator) -> bool:
    """CODE 1 @2164 (JT 16): creature pathfinder equals the documented model, route for route."""
    from mac_containers import resources_of_type
    maps = (ROOT / "data/hfs/Pathways_1995/Maps").read_bytes()
    dpin = resources_of_type(ROOT / "data/hfs/Pathways_1995/Pathways Into Darkness.rsrc", b"dpin")[128]
    player = new_player(emu)
    world_addr, level_addr, cells = emu.alloc(9112), emu.alloc(16834), emu.alloc(8)
    emu.write(WORLD_PTR, world_addr.to_bytes(4, "big"))
    emu.write(LEVEL_PTR, level_addr.to_bytes(4, "big"))
    emu.call("JT 14")                                   # allocate the 12 path records

    def load(L: int, world: bytes) -> list[int]:
        emu.write(level_addr, maps[L * 16834:(L + 1) * 16834])
        emu.write(world_addr, world)
        rows = list(range(min(_s16(world, 0), 12)))
        emu.write(player + 0x216, w16(len(rows)))
        for i, r in enumerate(rows):
            emu.write(player + 0x218 + i * 16, w16(r) + b"\x00" * 14)
        return rows

    def run(frm, to) -> list[int] | None:
        emu.call("JT 15")                               # free every path record
        emu.write(cells, b"".join(w16(v) for v in (*frm, *to)))
        idx = s16(emu.call("JT 16", cells, cells + 4)["d0"].to_bytes(4, "big")[2:])
        if idx == -1:
            return None
        rec = emu.read(emu.u32(PATHS_PTR) + idx * 32, 32)
        return list(rec[4:4 + s16(rec[2:4])])

    ok = True
    # Named cases (cell coordinates on the 32 x 32 map).
    named = [
        ("L3 through the cut secret door (15,6)", 3, (15, 5), (15, 7), None, [7, 7]),
        ("L12 pinch: steps into void (14,15)", 12, (15, 15), (14, 16), None, [5, 7]),
        ("L0 door 1 open (position 0)", 0, (10, 6), (12, 6), (1, 0), [2, 2]),
        ("L0 door 1 closed (position 1024)", 0, (10, 6), (12, 6), (1, 1024), None),
        ("L0 door 1 at position 512", 0, (10, 6), (12, 6), (1, 512), [2, 2]),
        ("L0 door 1 at position 513", 0, (10, 6), (12, 6), (1, 513), None),
        ("L0 eight cells apart", 0, (4, 1), (12, 1), None, None),
        ("L0 same cell", 0, (16, 24), (16, 24), None, []),
    ]
    for label, L, frm, to, door, want in named:
        world = bytearray(dpin[2876 + L * 9112: 2876 + (L + 1) * 9112])
        if door:
            world[0x39C + door[0] * 4: 0x3A0 + door[0] * 4] = w16(0) + w16(door[1])
        rows = load(L, bytes(world))
        got, model = run(frm, to), path_model(maps[L * 16834:(L + 1) * 16834], bytes(world), rows, frm, to)
        good = got == want == model
        ok &= good
        fmt = (lambda p: "no route" if p is None else " ".join(DIR_NAME[d] for d in p) or "(none)")
        print(f"  {'ok ' if good else 'BAD'} {label:40s} {fmt(got)}")
    # Random pairs on every level, with the active creatures moved around both cells.
    rng = random.Random(16)
    total = mism = routed = 0
    for L in range(25):
        level = maps[L * 16834:(L + 1) * 16834]
        base = dpin[2876 + L * 9112: 2876 + (L + 1) * 9112]
        opn = [(x, y) for y in range(32) for x in range(32) if _sector(level, x, y)[0] not in (0, 3, 7)]
        for _ in range(40):
            fx, fy = rng.choice(opn)
            tx, ty = max(0, min(31, fx + rng.randint(-7, 7))), max(0, min(31, fy + rng.randint(-7, 7)))
            world = bytearray(base)
            for r in range(min(_s16(world, 0), 12)):
                obj = _s16(world, 8 + r * 8)
                cx, cy = rng.choice(opn[max(0, opn.index((fx, fy)) - 40): opn.index((fx, fy)) + 40])
                world[0x3D8 + obj * 16: 0x3D8 + obj * 16 + 8] = \
                    (cx * 1024 + 512).to_bytes(4, "big") + (cy * 1024 + 512).to_bytes(4, "big")
            rows = load(L, bytes(world))
            got, model = run((fx, fy), (tx, ty)), path_model(level, bytes(world), rows, (fx, fy), (tx, ty))
            total += 1
            routed += got is not None
            if got != model:
                mism += 1
                if mism <= 5:
                    print(f"  BAD L{L} {(fx, fy)}->{(tx, ty)}: code {got}, model {model}")
    print(f"  random: {total} pairs on 25 levels, {routed} routed, {mism} differ from the model")
    return ok and mism == 0


CHECKS = {
    "cedar_timer": check_cedar_timer,
    "weapon_damage": check_weapon_damage,
    "creature_hit": check_creature_hit,
    "creature_path": check_creature_path,
}


def main() -> None:
    names = sys.argv[1:] or list(CHECKS)
    unknown = [n for n in names if n not in CHECKS]
    if unknown:
        sys.exit(f"unknown check(s): {', '.join(unknown)}; choose from {', '.join(CHECKS)}")
    failed = []
    with PidEmulator() as emu:
        emu.init_a5()
        for name in names:
            print(f"{name}: {CHECKS[name].__doc__.strip()}")
            passed = CHECKS[name](emu)
            print(f"{name}: {'PASS' if passed else 'FAIL'}\n")
            if not passed:
                failed.append(name)
    if failed:
        sys.exit(f"FAILED: {', '.join(failed)}")


if __name__ == "__main__":
    main()
