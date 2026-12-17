"""Check documented behaviour by running the game's own code in the emulator.

Each check sets up the smallest state the routine reads, calls the original
68020 code through tools/ghidra_emulate.py, and compares the result with what
docs/FORMAT.md says. Prints PASS or FAIL per check; exits non-zero on a FAIL.

    python tools/check_claims.py              # every check, several at a time
    python tools/check_claims.py cedar_timer  # one check
    python tools/check_claims.py --jobs 4     # at most 4 at a time (about 450 MB each)

Needs the Ghidra project from tools/ghidra_import.py and GHIDRA_INSTALL_DIR.
Screen-redraw and sound routines the checks reach are stubbed with an RTS in
emulator memory only; the project is opened read-only. Every check starts on a
fresh emulator, so none depends on what ran before it. Only one process can
open a Ghidra project, so each parallel worker opens its own temporary copy.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import math
import multiprocessing
import os
import random
import shutil
import sys
import tempfile
import time
import traceback
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ghidra_emulate import A5, PROJECT_DIR, PidEmulator, code_addr  # noqa: E402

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


class Report:
    """One line per group of cases, with the first that differ; ok stays true while none do."""

    def __init__(self) -> None:
        self.ok = True

    def __call__(self, wrong: list, text: str) -> None:
        self.ok &= not wrong
        print(f"  {'BAD' if wrong else 'ok '} {text}; {len(wrong)} differ")
        for w in wrong[:5]:
            print("      ", w)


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


def check_door_timer(emu: PidEmulator) -> bool:
    """JT 248 / JT 249: trigger 23's door timer and death timer running out together."""
    p = new_player(emu)
    saved, calls, n_now = {}, [], [1]

    def patch(addr, fn):
        saved.setdefault(addr, emu.read(addr, 6))
        emu.write(addr, b"\x4E\xF9" + emu.hook(fn).to_bytes(4, "big"))

    def jt(n):
        return code_addr(*emu.jt[n])

    def args(e, k):
        return [s32(e.arg(i)) for i in range(k)]

    # Everything in the tick and the rest step but the clock (CODE 7 @13138) and the pulse (@12696).
    patch(jt(8), lambda e: n_now[0])                                  # tick_delta gives n
    for n in (9, 10):
        patch(jt(n), lambda e: 0)                                     # no fire, no crystal latch
    for n in (238, 23, 113):
        patch(jt(n), lambda e: None)                                  # pitch, swarm, watch
    for seg, off in ((7, 9982), (7, 16404), (7, 16002), (7, 15230), (7, 1188), (7, 354), (7, 3578),
                     (7, 14300), (3, 3082), (3, 3286), (6, 8632)):
        patch(code_addr(seg, off), lambda e: None)
    patch(jt(253), lambda e: calls.append(("door", *args(e, 2))))
    patch(jt(237), lambda e: calls.append(("hit", *args(e, 4))))
    DOORS = [("door", 4, 1), ("door", 5, 1)]
    DEATH = [("hit", -1, 600, -1, 0x12)]                              # the player's HP, cause $12
    cases = [  # label, routine, n, +$1AA, +$1AE, Red Cloak, calls in order
        ("play, both run out on one tick", "JT 248", 1, 1, 1, 0, DOORS),
        ("play, door timer one tick behind", "JT 248", 1, 1, 2, 0, DEATH),
        ("play, Red Cloak (m = 2n)", "JT 248", 1, 1, 2, 1, DOORS),
        ("rest, both run out in one step", "JT 249", 0, 1, 1, 0, DEATH + DOORS),
        ("rest, death timer has 4,800 left", "JT 249", 0, 30000, 20000, 0, DOORS),
        ("rest, Red Cloak (pulse 12,600)", "JT 249", 0, 20000, 20000, 1, DOORS),
    ]
    ok = True
    try:
        for label, routine, n, aa, ae, cloak, want in cases:
            reset_player(emu, p)
            emu.write(p + 0x1AA, aa.to_bytes(4, "big") + ae.to_bytes(4, "big"))
            emu.write(p + 0x134, bytes([cloak]))
            n_now[0] = n
            calls.clear()
            emu.call(routine)
            left = (s32(emu.u32(p + 0x1AA)), s32(emu.u32(p + 0x1AE)))
            good = calls == want and left[1] == (ae - 1 if want == DEATH else 0)
            ok &= good
            shown = ", ".join("death" if c[0] == "hit" else f"door {c[1]} opens" for c in calls) or "nothing"
            print(f"  {'ok ' if good else 'BAD'} {label:34s} {shown}; +$1AA {left[0]}, +$1AE {left[1]}")
    finally:
        for addr, b in saved.items():
            emu.write(addr, b)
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


# ---------------------------------------------------------------- corpse conversations
SCRI_EXIT = "bye"


def scri_decode(raw: bytes) -> bytes:
    """JT 19 (CODE 1 @4212): bytes from offset 2 XOR (i & $FF), i counting from 0."""
    return raw[:2] + bytes(c ^ (i & 0xFF) for i, c in enumerate(raw[2:]))


def scri_string(d: bytes, n: int) -> bytes:
    """String n of the table at header +4 (JT 20 skips n NUL-terminated strings)."""
    o = int.from_bytes(d[4:6], "big")
    for _ in range(n):
        o = d.index(b"\0", o) + 1
    return d[o:d.index(b"\0", o)]


def scri_similarity(a: bytes, b: bytes) -> int:
    """CODE 1 @6152: Ratcliff/Obershelp matched-character count, ASCII case folded (JT 333)."""
    fold = lambda c: c + 32 if 0x41 <= c <= 0x5A else c          # noqa: E731
    best = bi = bj = 0
    for i in range(len(a)):
        for j in range(len(b)):
            k = 0
            while i + k < len(a) and j + k < len(b) and fold(a[i + k]) == fold(b[j + k]):
                k += 1
            if best < k:
                best, bi, bj = k, i, j
    if best == 0:
        return 0
    total = best
    if bi and bj:
        total += scri_similarity(a[:bi], b[:bj])
    if best + bi < len(a) and best + bj < len(b):
        total += scri_similarity(a[bi + best:], b[bj + best:])
    return total


def scri_tokens(text: bytes) -> list[bytes]:
    """C strtok: first token split on ' \\r\\t', later tokens on ' ' only (CODE 1 @4744, @4822)."""
    out, pos, delims = [], 0, b" \r\t"
    while True:
        while pos < len(text) and text[pos] in delims:
            pos += 1
        if pos >= len(text):
            return out
        start = pos
        while pos < len(text) and text[pos] not in delims:
            pos += 1
        out.append(text[start:pos])
        pos += 1
        delims = b" "


def scri_model(d: bytes, inputs: list[bytes], test, state: int) -> tuple[list, int]:
    """docs/FORMAT.md's reading of the interpreter, JT 21 (CODE 1 @4290)."""
    w = lambda o: int.from_bytes(d[o:o + 2], "big")                 # noqa: E731
    sw = lambda o: int.from_bytes(d[o:o + 2], "big", signed=True)   # noqa: E731
    pc, out, inputs = 4 + w(8), [], list(inputs)
    for _ in range(200000):
        op = d[pc]
        if op == 0:                                    # test, jump if true
            code = d[pc + 2:pc + 6]
            r = test(code)
            out.append(("test", code.decode(), r))
            pc += sw(pc + 6) if r else 8
        elif op == 1:                                  # jump if (state & mask) == value
            pc += sw(pc + 6) if (state & w(pc + 2)) == w(pc + 4) else 8
        elif op == 2:                                  # say one of N strings from n
            out.append(("say", w(pc + 2), d[pc + 1]))
            pc += 4
        elif op == 3:                                  # prompt and match the last word
            kk, cc, p = d[pc + 1], d[pc + 2], w(pc + 4)
            out.append(("prompt", p))
            if not inputs:
                break                                  # Done button
            text = inputs.pop(0)
            if text == SCRI_EXIT.encode():
                break
            best_i = best = 0
            for tok in scri_tokens(text):
                best_i, best = -1, 0
                for k in range(cc):
                    s = scri_similarity(tok, scri_string(d, p + kk + k)) * 200 \
                        // (len(tok) + len(scri_string(d, p + kk + k)))
                    if best < s:
                        best, best_i = s, k
            pc += sw(pc + 6 + (best_i + kk) * 2) if best > 80 else (kk + cc) * 2 + 6
        elif op == 4:                                  # state = state & ~mask | value
            state = (state & ~w(pc + 2) & 0xFFFF) | w(pc + 4)
            pc += 6
        elif op == 5:                                  # event; 'STOP' ends
            ev = d[pc + 2:pc + 6]
            out.append(("event", ev.decode()))
            pc += 6
            if ev == b"STOP":
                break
        else:
            raise ValueError(f"opcode {op} at {pc}")
    return out, state


def scri_keywords(d: bytes) -> list[bytes]:
    """Every keyword of every prompt, in script order (linear walk of the code)."""
    w = lambda o: int.from_bytes(d[o:o + 2], "big")                 # noqa: E731
    pc, end, words = 4 + w(8), w(4), []
    size = {0: 8, 1: 8, 2: 4, 4: 6, 5: 6}
    while pc < end:
        op = d[pc]
        if op == 3:
            kk, cc, p = d[pc + 1], d[pc + 2], w(pc + 4)
            words += [scri_string(d, p + kk + k) for k in range(cc)]
            pc += 6 + (kk + cc) * 2
        else:
            pc += size[op]
    return list(dict.fromkeys(words))


SCRI_CASES = [(rid, k) for rid in range(128, 156) for k in (0, 1)]     # 156, 157 are 14-byte stubs no corpse uses


def scri_case(emu: PidEmulator, rid: int, player: int) -> tuple[bool, int]:
    """One corpse script with one set of answers: (as documented, prompts answered)."""
    from mac_containers import resources_of_type
    raw = resources_of_type(ROOT / "data/hfs/Pathways_1995/Pathways Into Darkness.rsrc", b"scri")[rid]
    run = {}

    def index_of(ptr: int) -> int:
        d, base = run["d"], run["addr"]
        return d[int.from_bytes(d[4:6], "big"):ptr - base].count(b"\0")

    def on_input(e):
        run["out"].append(("prompt", index_of(e.arg(0))))
        if not run["inputs"]:
            e.write(e.arg(3), b"\x01")             # Done
            return 0
        e.write(e.arg(2), run["inputs"].pop(0) + b"\0")
        return 0xFFFFFFFF                          # -1: text typed

    def on_say(e):
        run["out"].append(("say", index_of(e.arg(0)), e.arg(1)))

    def on_event(e):
        run["out"].append(("event", e.arg(0).to_bytes(4, "big").decode()))

    def on_test(e):
        code = e.arg(0).to_bytes(4, "big")
        r = run["test"](code)
        run["out"].append(("test", code.decode(), r))
        return int(r)

    cbs = [emu.hook(on_input), emu.hook(on_say), emu.hook(on_event), emu.hook(on_test)]
    ctx, buf = emu.alloc(28), emu.alloc(8192)
    emu.write(buf, raw)
    emu.call("JT 19", buf)                          # the game's decoder, in place
    d = emu.read(buf, len(raw))
    good = d == scri_decode(raw)
    kws = scri_keywords(d)
    extras = [kws[0].upper(), b"tell me about " + kws[0], kws[0] + b" please",
              kws[0][:-1], b"xyzzy", b"Bye"] if kws else []
    dark, lock, state0, inputs = [(True, False, 0, kws + extras + [b"bye"]),         # every keyword once, then variants
                                  (False, True, 3, extras + kws[::-1][:5])][player]
    test = (lambda c: {b"dark": dark, b"lock": lock}.get(c, True))
    want, want_state = scri_model(d, inputs, test, state0)
    hdr = lambda o: int.from_bytes(d[o:o + 2], "big")                                    # noqa: E731
    emu.write(ctx, (buf + 4 + hdr(8)).to_bytes(4, "big") + d[2:4]
              + (buf + hdr(4)).to_bytes(4, "big") + w16(state0)
              + b"".join(a.to_bytes(4, "big") for a in cbs))
    run.update(d=d, addr=buf, inputs=list(inputs), out=[], test=test)
    emu.call("JT 21", ctx)
    got_state = int.from_bytes(emu.read(ctx + 10, 2), "big")
    if run["out"] != want or got_state != want_state:
        good = False
        diff = next((i for i, (a, b) in enumerate(zip(run["out"], want)) if a != b), min(len(run["out"]), len(want)))
        print(f"  BAD scri {rid}: step {diff}: code {run['out'][diff:diff + 2]}"
              f" model {want[diff:diff + 2]}; state {got_state} / {want_state}")
    return good, sum(1 for ev in want if ev[0] == "prompt")


def scri_verdict(results: list) -> bool:
    ok = all(good for good, _ in results)
    print(f"  {len(results)} runs of 28 scripts, {sum(n for _, n in results)} prompts answered; decoder and interpreter"
          f" {'match' if ok else 'DIFFER from'} the model")
    return ok


def check_scri_interpreter(emu: PidEmulator) -> bool:
    """JT 19 / JT 21 (CODE 1 @4212, @4290): every corpse script decodes and runs as documented."""
    return scri_verdict([scri_case(emu, *case) for case in SCRI_CASES])


# ---------------------------------------------------------------- the Labyrinth (L13)
def _lab_step(p: tuple[int, int], d: int, fwd: int, side: int) -> tuple[int, int]:
    """JT 173 (CODE 4 @6614): move along direction d (0 W, 1 S, 2 E, 3 N) and sideways."""
    x, y = p
    return [(x - fwd, y - side), (x - side, y + fwd), (x + fwd, y + side), (x + side, y - fwd)][d]


def labyrinth_model(seed: int, like: list | None = None) -> list[list[int]] | None:
    """docs/FORMAT.md's reading of the carver (CODE 4 @6864): 1 = floor, 0 = void.

    With like, gives up (None) at the first floor cell that like does not have.
    """
    g = [[0] * 32 for _ in range(32)]
    st = [seed & 0xFFFF]

    def rnd() -> int:                                   # CODE 4 @7990
        st[0] = (st[0] >> 1) ^ 0xB400 if st[0] & 1 else st[0] >> 1
        return st[0] & 0x7FFF

    solid = lambda p: g[p[1]][p[0]] != 1                          # noqa: E731
    border = lambda p: p[0] in (0, 31) or p[1] in (0, 31)         # noqa: E731

    def can(p, d):                                      # CODE 4 @7618
        if border(_lab_step(p, d, 1, 0)):
            return False
        q = _lab_step(p, d, 2, 0)
        return all(solid(_lab_step(q, d, a, b)) for a, b in [(0, 0), (0, 1), (0, -1), (-1, 0)])

    pos, stack = (16, 16), []
    g[16][16] = 1
    while True:
        d = rnd() & 3
        for _ in range(4):
            if can(pos, d):
                break
            d = (d + 1) & 3
        else:
            if not stack:
                return g
            pos = _lab_step(pos, stack.pop(), -1, 0)
            continue
        n = 2 + rnd() % 2
        while True:
            stack.append(d)
            pos = _lab_step(pos, d, 1, 0)
            if like and not like[pos[1]][pos[0]]:
                return None
            g[pos[1]][pos[0]] = 1
            n -= 1
            if n == 0 or not can(pos, d):
                break
        if n and (rnd() & 0xF) < 7:                     # CODE 4 @7470
            p1 = _lab_step(pos, d, 1, 0)
            if not border(p1) and not solid(_lab_step(p1, d, 1, 0)):
                if like and not like[p1[1]][p1[0]]:
                    return None
                g[p1[1]][p1[0]] = 1


LAB_CASES = [(i, seed) for i, seed in enumerate((0x1234, 0xBEEF, 0x0001, 0x7FFF, 0x5A5A, 0xC0DE))]


def lab_nibble(lv: bytes, x: int, y: int) -> int:
    return lv[450 + (y * 32 + x) * 16 + 14] & 15


def lab_floor(lv: bytes) -> list[list[int]]:
    return [[int(lab_nibble(lv, x, y) in (1, 3)) for x in range(32)] for y in range(32)]


def labyrinth_case(emu: PidEmulator, i: int, seed: int) -> tuple[bool, list]:
    """One maze built by the game: (as documented, its floor)."""
    from mac_containers import resources_of_type
    maps = (ROOT / "data/hfs/Pathways_1995/Maps").read_bytes()
    dpin = resources_of_type(ROOT / "data/hfs/Pathways_1995/Pathways Into Darkness.rsrc", b"dpin")[128]
    stored = maps[13 * 16834:14 * 16834]
    rng = A5 - 0x1A98
    player = new_player(emu)
    world, level, arrival = emu.alloc(9112), emu.alloc(16834), emu.alloc(8)
    emu.write(WORLD_PTR, world.to_bytes(4, "big"))
    emu.write(LEVEL_PTR, level.to_bytes(4, "big"))
    from_level = (12, 14, 15, 16)[i % 4]
    emu.write(rng, w16(seed))
    maze_seed = emu.call("JT 150")["d0"] & 0xFFFF                       # JT 164's first random()
    emu.write(rng, w16(seed))
    emu.write(level, stored)
    emu.write(world, dpin[2876 + 13 * 9112: 2876 + 14 * 9112])
    emu.write(player, b"\x00" * 0x400)
    if i % 2:
        emu.write(player + 0x172, b"\x10")                             # Violet Crystal already scored
    emu.call("JT 164", from_level, arrival)
    lv, wb = emu.read(level, 16834), emu.read(world, 9112)
    floor = lab_floor(lv)
    exits = sorted((x, y) for y in range(32) for x in range(32) if lab_nibble(lv, x, y) == 3)
    want_exits = sorted([next((x, 1) for x in range(32) if floor[1][x]),
                         next((x, 1) for x in range(31, -1, -1) if floor[1][x]),
                         next((x, 30) for x in range(32) if floor[30][x]),
                         next((x, 30) for x in range(31, -1, -1) if floor[30][x])])
    arr = (int.from_bytes(emu.read(arrival, 2), "big"), int.from_bytes(emu.read(arrival + 2, 2), "big"))
    k = next(k for k in range(4) if int.from_bytes(stored[0x118 + k * 8:0x11A + k * 8], "big") == from_level)
    want_arr = next(e for e in exits if lv[450 + (e[1] * 32 + e[0]) * 16 + 15] == k)
    creatures = [_s16(wb, 2 + r * 8) for r in range(_s16(wb, 0))]
    t2_ids = [_s16(wb, 0x25C + s * 8) for s in range(40)]
    crystal = 68 in t2_ids
    is_stored = floor == lab_floor(stored)
    good = (floor == labyrinth_model(maze_seed) and exits == want_exits and arr == want_arr
            and creatures == [7] * 20 and crystal == (i % 2 == 0) and is_stored == (seed == 1))
    print(f"  {'ok ' if good else 'BAD'} seed {seed:#06x} (maze {maze_seed:#06x}) from L{from_level}:"
          f" {sum(map(sum, floor))} floor cells, exits {exits}, arrive {arr},"
          f" {len(creatures)} creatures of type {set(creatures)}, Violet Crystal {'yes' if crystal else 'no'}"
          + (", identical to the stored L13" if is_stored else ""))
    return good, floor


def labyrinth_verdict(results: list) -> bool:
    stored = lab_floor((ROOT / "data/hfs/Pathways_1995/Maps").read_bytes()[13 * 16834:14 * 16834])
    distinct = len({str(floor) for _, floor in results})
    print(f"  {distinct} different layouts from {len(results)} seeds")
    seeds = [s for s in range(65536) if labyrinth_model(s, stored) == stored]
    print(f"  maze seeds that reproduce the stored L13 floor: {[hex(s) for s in seeds]}")
    return all(good for good, _ in results) and distinct == len(results) and seeds == [0xB400]


def check_labyrinth(emu: PidEmulator) -> bool:
    """JT 164 (CODE 4 @3884): level 13 is carved afresh from a random seed on every load."""
    return labyrinth_verdict([labyrinth_case(emu, *case) for case in LAB_CASES])


# ---------------------------------------------------------------- sound mixing
def sound_mix_model(distance: int, angle: int, stereo: bool) -> tuple[int, int | None, int | None]:
    """docs/FORMAT.md's reading of CODE 2 @20580: (loudness, left, right)."""
    if distance < 0x400:
        loud = 0x100
    else:
        loud = max(0x20, int((0x1000 - distance) * 0x100 / 0x1000))   # divs truncates
    if not stereo:
        loud = 0xFF if loud == 0x100 else loud              # mono clamps the result too
        return loud, loud, None
    s = (angle + 0x80) & 0x1FF                          # CODE 4 @4 (JT 144) wraps to 0..511
    if s > 0x100:
        s = 0x200 - s
    right = loud if s < 0x81 else (loud * (0x100 - s)) >> 7
    left = (s * loud) >> 7 if s < 0x80 else loud
    return loud, left, right


def check_sound_mix(emu: PidEmulator) -> bool:
    """CODE 2 @20580: loudness from distance, left/right levels from the relative angle."""
    stereo_flag = A5 - 0x1AAA
    out = emu.alloc(4)
    ok, cases = True, 0
    for stereo in (False, True):
        emu.write(stereo_flag, b"\x01" if stereo else b"\x00")
        for distance in (0, 512, 1023, 1024, 1500, 2048, 3000, 3583, 3584, 4096, 8192, 30000):
            for angle in range(-512, 513, 32):
                emu.write(out, b"\xAA\xAA\xAA\xAA")
                loud = s16(emu.call("CODE 2 @20580", distance, angle, out, out + 2)["d0"].to_bytes(4, "big")[2:])
                left, right = s16(emu.read(out, 2)), s16(emu.read(out + 2, 2))
                want = sound_mix_model(distance, angle, stereo)
                got = (loud, left, right if stereo else None)
                cases += 1
                if got != want:
                    ok = False
                    if cases < 400:
                        print(f"  BAD stereo={stereo} d={distance} a={angle}: code {got}, model {want}")
    for d, a in [(0, 0), (2048, 0), (2048, 128), (2048, 384), (2048, 256), (9000, 64)]:
        loud, left, right = sound_mix_model(d, a, True)
        print(f"  distance {d:5d}, angle {a:3d}: loudness {loud:3d}, left {left:3d}, right {right:3d}")
    print(f"  {cases} cases, mono and stereo: {'all match' if ok else 'DIFFER'}")
    return ok


# ---------------------------------------------------------------- wall texture mapping
def _tdiv(a: int, b: int) -> int:
    """C / 68020 division: truncate toward zero."""
    q = abs(a) // abs(b)
    return q if (a < 0) == (b < 0) else -q


def wall_columns_model(p1, p2, view_w: int, tex_w: int) -> tuple[int, int, list[int]]:
    """docs/FORMAT.md's reading of @14006 (unclipped, facing 0) and @5708's per-column u.

    p1, p2 are (depth, lateral). Returns (x_left, x_right, texture column per screen column).
    """
    f, cx = 5 * view_w // 8, view_w // 2
    (z1, l1), (z2, l2) = p1, p2
    s1 = _tdiv(l1 * f + 0x200, z1) + cx
    s2 = _tdiv(l2 * f + 0x200, z2) + cx
    if s2 < s1:
        xl, xr, zl, num_step = s2, s1, z2, -z2
        den0, den_step = (z1 - z2) * (s2 - cx) - (l1 - l2) * f, z1 - z2
    else:
        xl, xr, zl, num_step = s1, s2, z1, -z1
        den0, den_step = (z2 - z1) * (s1 - cx) - (l2 - l1) * f, z2 - z1
    u0, du = 0, 0x10000 * tex_w                       # unclipped: span+$18 = 0, +$1C = $10000
    cols = []
    for i in range(xr - xl):
        num, den = i * num_step, den0 + i * den_step
        if den < 0 and den < num:
            u = (u0 + _tdiv(num * du, den)) >> 16
        else:
            u = (u0 + du - 1) >> 16
        cols.append(u)
    return xl, xr, cols


def check_wall_texture(emu: PidEmulator) -> bool:
    """CODE 5 @14006 + @5708: wall texture columns are perspective-correct (u = num/den per column)."""
    import math
    W, H, TW, TH = 384, 288, 128, 128
    v = bytearray(0x60)

    def put(o, val, n):
        v[o:o + n] = (val & ((1 << (8 * n)) - 1)).to_bytes(n, "big")
    for o, val, n in [(0x08, W, 2), (0x0A, H, 2), (0x0C, -614, 4), (0x10, 409, 4), (0x14, 7, 2),
                      (0x16, 1, 1), (0x1A, 5 * W // 8, 2), (0x1C, 5 * H // 6, 2), (0x20, W // 2, 2),
                      (0x22, H // 2, 2), (0x24, (5 * H // 6) * -614, 4), (0x28, (5 * H // 6) * 409, 4),
                      (0x30, 1024 * (5 * W // 8) // (W // 2), 4), (0x34, 7 * 1024, 4)]:
        put(o, val, n)
    view = emu.alloc(bytes(v))
    # JT 147 builds the trig tables with SANE, which is not emulated; facing 0 uses only the
    # exact cardinals the game itself stores (cos[0] = $400, sin[0] = 0).
    for disp, fn in ((-0x1A8E, math.cos), (-0x1A92, math.sin)):
        t = emu.alloc(b"".join(w16(round(1024 * fn(2 * math.pi * i / 512))) for i in range(512)))
        emu.write(A5 + disp, t.to_bytes(4, "big"))
    spans = emu.alloc(0x10 + 480)
    emu.write(A5 - 0x175A, spans.to_bytes(4, "big"))
    tex = emu.alloc(bytes(c for c in range(TW) for _ in range(TH)))   # each texel = its column
    shade = emu.alloc(bytes(range(256)) * 16)                         # identity in every band
    l32 = lambda x: (x & 0xFFFFFFFF).to_bytes(4, "big")              # noqa: E731
    desc = emu.alloc(w16(TW) + w16(TH) + l32(tex) + w16(0) + l32(shade) + b"\0" * 12)
    fb = emu.alloc(W * H)
    screen = emu.alloc(w16(W) + w16(H) + w16(W) + l32(fb) + b"\0" * 8)
    pts = emu.alloc(16)
    ok = True
    for label, a, b in [("square-on", (1500, -400), (1500, 400)),
                        ("grazing, right", (300, 200), (3000, 900)),
                        ("steep, left", (200, -150), (2600, -1500)),
                        ("long corridor wall", (400, 300), (8000, 300)),     # inside the view: unclipped
                        ("far and angled", (4000, -2500), (6000, 1200))]:
        emu.write(A5 - 0x1756, w16(0))
        emu.write(A5 - 0x17A0, w16(1))
        emu.write(fb, b"\xFF" * (W * H))
        emu.write(pts, l32(a[0]) + l32(a[1]) + l32(b[0]) + l32(b[1]))
        emu.call("project_face_span", view, (5 * H // 6) * -614, (5 * H // 6) * 409, pts, pts + 8)
        emu.call("draw_wall_span", desc, screen, spans + 0x10, 0, 0)
        row = emu.read(fb + (H // 2) * W, W)
        xl, xr, model = wall_columns_model(a, b, W, TW)
        drawn = [row[x] for x in range(max(0, xl), min(W, xr))]
        want = model[max(0, xl) - xl: max(0, xl) - xl + len(drawn)]
        f, cx = 5 * W // 8, W // 2
        (zl, ll), (zr, lr) = (a, b) if _tdiv(a[1] * f + 512, a[0]) <= _tdiv(b[1] * f + 512, b[0]) else (b, a)
        err_p = err_a = 0.0
        for x, got in zip(range(max(0, xl), min(W, xr)), drawn):
            t = ((x - cx) * zl - ll * f) / ((lr - ll) * f - (x - cx) * (zr - zl))
            err_p = max(err_p, abs(got - min(max(t, 0), 1) * TW))
            err_a = max(err_a, abs(got - (x - xl) / (xr - xl) * TW))
        good = drawn == want and len(drawn) > 0
        ok &= good
        print(f"  {'ok ' if good else 'BAD'} {label:20s} x {xl:4d}..{xr:4d}:"
              f" drawn {'=' if drawn == want else '!='} model;"
              f" off true perspective by <= {err_p:5.1f} texels, affine would be off by {err_a:5.1f}")
    return ok


def check_door_faces(emu: PidEmulator) -> bool:
    """CODE 5 @16202: both door faces run moving edge to fixed edge; the texture moves with the leaf."""
    W, H = 384, 288
    f, vh = 5 * W // 8, 5 * H // 6
    level, world = emu.alloc(0x4200), emu.alloc(0x2400)
    old_level, old_world = emu.read(LEVEL_PTR, 4), emu.read(WORLD_PTR, 4)
    emu.write(LEVEL_PTR, level.to_bytes(4, "big"))
    emu.write(WORLD_PTR, world.to_bytes(4, "big"))
    trig_c = emu.alloc(b"".join(w16(v) for k in range(512) for v in [{0: 1024, 256: -1024}.get(k, 0)]))
    trig_s = emu.alloc(b"".join(w16(v) for k in range(512) for v in [{128: 1024, 384: -1024}.get(k, 0)]))
    emu.write(A5 - 0x1A8E, trig_c.to_bytes(4, "big"))
    emu.write(A5 - 0x1A92, trig_s.to_bytes(4, "big"))
    spans = emu.alloc(60 * 8)
    emu.write(A5 - 0x175A, spans.to_bytes(4, "big"))
    view, pts = emu.alloc(0x60), emu.alloc(16)
    l32 = lambda x: (x & 0xFFFFFFFF).to_bytes(4, "big")              # noqa: E731
    REC = 0x10
    CX, CY = 5, 5
    bad = tried = clipped = reversed_differs = mirrored = 0

    def face(a, b) -> bytes | None:
        emu.write(A5 - 0x1756, w16(0))
        emu.write(pts, l32(a[0]) + l32(a[1]) + l32(b[0]) + l32(b[1]))
        emu.call("project_face_span", view, vh * -614, vh * 409, pts, pts + 8)
        return emu.read(spans + REC, 0x2C) if s16(emu.read(A5 - 0x1756, 2)) else None

    for direction in range(4):
        along_y, high = direction & 1, (direction >> 1) & 1
        for pos in (206, 409, 615, 1000):
            for side in (-1, 1):                          # seen from the +256 side, the +768 side
                for dist, off in ((2300, 512), (3100, 200), (1500, 1400), (900, -700)):
                    across0 = (CX if along_y else CY) << 10
                    slide0 = (CY if along_y else CX) << 10
                    eye = (across0 + 512 + side * dist, slide0 + off)
                    xy = (lambda ac, sl: (ac, sl)) if along_y else (lambda ac, sl: (sl, ac))
                    facing = (0 if side < 0 else 256) if along_y else (128 if side < 0 else 384)
                    v = bytearray(0x60)
                    for o, val, n in [(0x08, W, 2), (0x0A, H, 2), (0x0C, -614, 4), (0x10, 409, 4), (0x14, 7, 2),
                                      (0x1A, f, 2), (0x1C, vh, 2), (0x20, W // 2, 2), (0x22, H // 2, 2),
                                      (0x24, vh * -614, 4), (0x28, vh * 409, 4), (0x30, 1280, 4),
                                      (0x40, xy(*eye)[0], 4), (0x44, xy(*eye)[1], 4), (0x48, facing, 2)]:
                        v[o:o + n] = (val & ((1 << (8 * n)) - 1)).to_bytes(n, "big")
                    emu.write(view, bytes(v))
                    emu.write(level + 0x9E, w16(CX) + w16(CY) + w16(direction) + w16(0))
                    emu.write(world + 0x39C, w16(0) + w16(pos))
                    fixed = slide0 + (1024 if high else 0)
                    moving = fixed - pos if high else fixed + pos
                    differ = along_y != high
                    want = []
                    for across, flip in ((across0 + 256, False), (across0 + 768, True)):
                        base = face(xy(across, moving), xy(across, fixed))
                        if base is None:
                            continue
                        back = face(xy(across, fixed), xy(across, moving))
                        reversed_differs += base[:0x18] != back[:0x18]
                        start, length = s32(int.from_bytes(base[0x18:0x1C], "big")), s32(int.from_bytes(base[0x1C:0x20], "big"))
                        clipped += (start, length) != (0, 0x10000)
                        lo = 1024 - pos if differ != flip else 0
                        want.append(base[:0x18] + l32((lo + (pos * start >> 16)) << 6) + l32(pos * length >> 10) + base[0x20:])
                    cap = face(xy(across0 + 256, moving), xy(across0 + 768, moving))
                    if cap is not None:
                        want.append(cap)
                    emu.write(A5 - 0x1756, w16(0))
                    emu.call("draw_door", view, 0)
                    n = s16(emu.read(A5 - 0x1756, 2))
                    got = [emu.read(spans + 60 * k + REC, 0x2C) for k in range(n)]
                    tried += 1
                    bad += got != want
                    if len(got) == 3 and got[0][0x18:0x1C] != got[1][0x18:0x1C]:
                        mirrored += 1
    emu.write(LEVEL_PTR, old_level)
    emu.write(WORLD_PTR, old_world)
    ok = bad == 0 and clipped > 0 and reversed_differs > 0 and mirrored > 0
    print(f"  {'ok ' if ok else 'BAD'} {tried} door views, 4 directions, both sides: {bad} differ; "
          f"{clipped} faces clipped, {reversed_differs} would differ with the ends swapped, "
          f"{mirrored} views whose two faces take different texture ranges")
    return ok


def check_backdrop(emu: PidEmulator) -> bool:
    """CODE 5 @7282, @7536: the backdrop fills every row a wall column leaves, at least, at both detail settings."""
    W, H = 96, 60
    STRIDE = W + 16
    table = emu.alloc(b"".join(bytes([1 + r] * 4) for r in range(H)))
    emu.write(A5 - 0x17FA, table.to_bytes(4, "big"))
    fb = emu.alloc(STRIDE * H)
    surf = emu.alloc(w16(W) + w16(H) + w16(STRIDE) + fb.to_bytes(4, "big") + b"\0" * 8)
    rec = emu.alloc(0x2C)
    rng = random.Random(7282)
    bad = missed = 0
    for _ in range(120):
        x0 = rng.randrange(0, W - 8)                        # spans start on the screen (@15682 clips them)
        x1 = rng.randrange(x0 + 4, W + 8)
        lo, hi = x0 + rng.randrange(3), x1 - rng.randrange(2)
        tl, tr = rng.randrange(-30, H // 2), rng.randrange(-30, H // 2)
        bl, br = rng.randrange(H // 2, H + 30), rng.randrange(H // 2, H + 30)
        emu.write(rec, b"".join(map(w16, (x0, x1, lo, hi, tl, tr, bl, br))) + b"\0" * 0x1C)
        emu.write(fb, b"\0" * (STRIDE * H))
        emu.call("fill_floor_ceiling_span", surf, rec, 0)
        image = emu.read(fb, STRIDE * H)
        got = [image[r * STRIDE:r * STRIDE + W] for r in range(H)]
        left = lo & ~3
        right = left + ((min(hi, W) - left + 3) & ~3)
        top, bottom = max(tl, tr, 0), min(bl, br, H)
        for r in range(H):
            row = bytes([1 + r]) * W if r < top or r >= bottom else b"\0" * W
            bad += got[r] != bytes(row[x] if left <= x < right else 0 for x in range(W))
        for x in range(lo, min(hi, W)):                    # the wall's own top and bottom, per column (@7806)
            yt, yb = (((yl << 16) + (x - x0) * _tdiv((yr - yl) << 16, x1 - x0) + 0x8000) >> 16
                      for yl, yr in ((tl, tr), (bl, br)))
            missed += sum(got[r][x] == 0 for r in range(H) if r < yt or r >= yb)
    ok = bad == 0 and missed == 0
    print(f"  {'ok ' if ok else 'BAD'} 120 random walls: {bad} rows differ from the model "
          f"(rows above the lower top end and below the higher bottom end); {missed} pixels left unfilled")
    bad = 0
    for trial in range(600):                               # the fill alone: clipped to the view, whole groups of 4 pixels
        low = trial % 2                                    # at half size every pixel is a 2 x 2 block, the table is not
        w, h = W >> low, H >> low
        emu.write(surf, w16(w) + w16(h))
        x0, y0 = rng.randrange(-20, w), rng.randrange(-20, h)
        x1, y1 = rng.randrange(max(x0, 0) + 1, w + 20), rng.randrange(max(y0, 0) + 1, h + 20)
        emu.write(fb, b"\0" * (STRIDE * H))
        emu.call("CODE 5 @7536", surf, x0, x1, y0, y1, low)
        image, group = emu.read(fb, STRIDE * H), 4 >> low
        left = max(x0, 0) // group * group
        right = left + (min(x1, w) - left + group - 1) // group * group
        rows, cols = range(max(y0, 0) << low, min(y1, h) << low), range(left << low, right << low)
        bad += any(image[r * STRIDE:r * STRIDE + W] != bytes(1 + r if r in rows and x in cols else 0 for x in range(W)) for r in range(H))
    emu.write(surf, w16(W) + w16(H))
    ok &= bad == 0
    print(f"  {'ok ' if bad == 0 else 'BAD'} 600 fills, half of them in Low Resolution, reaching past every side of the view: {bad} differ")
    return ok


# ---------------------------------------------------------------- span pool
# Each level's busiest view found by a sweep of the game's own walk (JOURNAL, 2026-12-12): every
# open cell at 16 facings, then a climb kept to points the player can stand on. Level as first
# entered (dpin 128), light 7 (the goggles), no readied weapon; level 13 is JT 164's maze for seed
# $1234. (level, eye, facing, spans, walls, objects drawn, objects hidden).
SPAN_POOL_VIEWS = [
    (0, (15744, 2688), 160, 73, 38, 29, 6), (1, (8704, 19968), 90, 71, 58, 13, 0),
    (2, (17728, 2304), 24, 68, 52, 16, 0), (3, (18400, 2624), 224, 69, 41, 20, 8),
    (4, (3104, 6624), 92, 70, 45, 25, 0), (5, (18944, 28160), 294, 96, 84, 12, 0),
    (6, (13248, 6848), 256, 105, 78, 21, 6), (7, (18304, 24064), 256, 61, 31, 30, 0),
    (8, (17280, 18944), 256, 58, 30, 28, 0), (9, (9856, 2560), 64, 54, 26, 28, 0),
    (10, (8640, 16896), 232, 48, 17, 31, 0), (11, (28544, 25088), 256, 63, 29, 34, 0),
    (12, (7776, 29280), 280, 64, 29, 35, 0), (13, (9728, 14912), 92, 52, 30, 22, 0),
    (14, (12800, 2560), 40, 90, 26, 47, 17), (15, (16896, 19328), 384, 68, 32, 36, 0),
    (16, (23968, 24928), 0, 82, 52, 30, 0), (17, (6720, 28544), 480, 90, 71, 19, 0),
    (18, (7520, 31328), 471, 83, 68, 15, 0), (19, (20992, 3328), 28, 90, 61, 29, 0),
    (20, (30208, 4608), 216, 93, 78, 15, 0), (21, (23584, 24000), 0, 80, 60, 20, 0),
    (22, (22016, 10624), 144, 95, 77, 18, 0), (23, (13920, 18144), 260, 89, 74, 15, 0),
    (24, (16896, 19968), 346, 44, 28, 16, 0),
]


def can_stand(level: bytes, x: int, y: int) -> bool:
    """Where the player can be: not void, a door or a pillar (JT 161), and 409 clear of void (CODE 7 @11914)."""
    cell = lambda cx, cy: _sector(level, cx, cy)[0] if 0 <= cx < 32 and 0 <= cy < 32 else 0  # noqa: E731
    cx, cy, ox, oy = x >> 10, y >> 10, x & 1023, y & 1023
    if cell(cx, cy) in (0, 2, 7):
        return False
    void = lambda dx, dy: cell(cx + dx, cy + dy) == 0                                        # noqa: E731
    if (ox < 409 and void(-1, 0)) or (ox > 614 and void(1, 0)) or (oy < 409 and void(0, -1)) or \
       (oy > 614 and void(0, 1)):
        return False
    return not ((ox < 409 and oy < 409 and void(-1, -1) and ox + oy < 409) or
                (ox > 614 and oy < 409 and void(1, -1) and ox - oy > 615) or
                (ox < 409 and oy > 614 and void(-1, 1) and oy - ox > 615) or
                (ox > 614 and oy > 614 and void(1, 1) and ox + oy > 1639))


def check_span_pool(emu: PidEmulator) -> bool:
    """JT 192 / CODE 5 @12052: the 100-span pool has no guard, and level 6 needs 105."""
    from mac_containers import resources_of_type
    import math
    maps = (ROOT / "data/hfs/Pathways_1995/Maps").read_bytes()
    dpin = resources_of_type(ROOT / "data/hfs/Pathways_1995/Pathways Into Darkness.rsrc", b"dpin")[128]
    old = {a: emu.read(a, 4) for a in (LEVEL_PTR, WORLD_PTR, A5 - 0x1A8E, A5 - 0x1A92, A5 - 0x175E, A5 - 0x175A)}
    level, world = emu.alloc(16834), emu.alloc(9112)
    emu.write(LEVEL_PTR, level.to_bytes(4, "big"))
    emu.write(WORLD_PTR, world.to_bytes(4, "big"))
    player = new_player(emu)
    cos_t = emu.alloc(b"".join(w16(round(1024 * math.cos(2 * math.pi * i / 512))) for i in range(512)))
    sin_t = emu.alloc(b"".join(w16(round(1024 * math.sin(2 * math.pi * i / 512))) for i in range(512)))
    emu.write(A5 - 0x1A8E, cos_t.to_bytes(4, "big"))
    emu.write(A5 - 0x1A92, sin_t.to_bytes(4, "big"))
    room = 200                                            # room past the original's 100, so nothing is lost
    spans, ptrs = emu.alloc(60 * room), emu.alloc(4 * room)
    emu.write(A5 - 0x175E, ptrs.to_bytes(4, "big") + spans.to_bytes(4, "big"))
    view, tri, pos = emu.alloc(0x60), emu.alloc(24), emu.alloc(8)
    half = int(512 * math.atan(0.8) / (2 * math.pi) + 1)

    def count(eye, facing, light=7, size=(384, 288)):
        W, H = size
        f, vh = 5 * W // 8, 5 * H // 6
        v = bytearray(0x60)
        for o, val, n in [(0x08, W, 2), (0x0A, H, 2), (0x0C, -614, 4), (0x10, 409, 4), (0x14, light, 2),
                          (0x18, 2 if light == 7 else 1, 2), (0x1A, f, 2), (0x1C, vh, 2), (0x20, W // 2, 2),
                          (0x22, H // 2, 2), (0x24, vh * -614, 4), (0x28, vh * 409, 4), (0x30, 1280, 4),
                          (0x40, eye[0], 4), (0x44, eye[1], 4), (0x48, facing, 2)]:
            v[o:o + n] = (val & ((1 << (8 * n)) - 1)).to_bytes(n, "big")
        emu.write(view, bytes(v))
        emu.write(pos, eye[0].to_bytes(4, "big") + eye[1].to_bytes(4, "big"))
        emu.write(A5 - 0x1756, w16(0))
        emu.call("JT 194", tri, pos, int(light * 1024 / math.cos(math.atan(0.8)) + 0.5), half, facing)
        emu.call("JT 195", tri, view)
        n = s16(emu.read(A5 - 0x1756, 2))
        heads = [emu.read(spans + 60 * k, 6) for k in range(n)]
        walls = sum(s16(h[0:2]) not in (1, 2) for h in heads)
        hidden = sum(s16(h[0:2]) in (1, 2) and h[4:6] == b"\xFF\xFF" for h in heads)
        sorted_ok = [int.from_bytes(emu.read(ptrs + 4 * k, 4), "big") for k in range(n)]
        return n, walls, n - walls - hidden, hidden, sorted(sorted_ok) == [spans + 60 * k for k in range(n)]

    ok = True
    try:
        for L, eye, facing, want, w_walls, w_drawn, w_hidden in SPAN_POOL_VIEWS:
            reset_player(emu, player)
            if L == 13:
                emu.write(A5 - 0x1A98, w16(0x1234))
                emu.write(level, maps[13 * 16834:14 * 16834])
                emu.write(world, dpin[2876 + 13 * 9112:2876 + 14 * 9112])
                emu.write(player, b"\x00" * 0x400)
                emu.call("JT 164", 12, emu.alloc(8))
                reset_player(emu, player)
            else:
                emu.write(level, maps[L * 16834:(L + 1) * 16834])
                emu.write(world, dpin[2876 + L * 9112:2876 + (L + 1) * 9112])
            lv = emu.read(level, 16834)
            n, walls, drawn, hidden, ptrs_ok = count(eye, facing)
            good = (n, walls, drawn, hidden) == (want, w_walls, w_drawn, w_hidden) and ptrs_ok and can_stand(lv, *eye)
            line = (f"  {'ok ' if good else 'BAD'} L{L:<2} at {eye} facing {facing:3}: {n} spans "
                    f"({walls} walls, {drawn} objects drawn, {hidden} hidden)")
            if L == 6:
                lights = [count(eye, facing, light)[0] for light in (5, 3)]
                small = count(eye, facing, 7, (272, 204))[0]
                good &= lights == [63, 32] and small == 105
                line += f"; flashlight {lights[0]}, no light {lights[1]}, 272 x 204 view {small}"
            ok &= good
            print(line)
        print(f"  {sum(v[3] > 100 for v in SPAN_POOL_VIEWS)} of {len(SPAN_POOL_VIEWS)} levels pass 100; "
              f"the walk wrote all {max(v[3] for v in SPAN_POOL_VIEWS)} spans and pointers (no guard)")
    finally:
        for a, b in old.items():
            emu.write(a, b)
    return ok


# ---------------------------------------------------------------- automap
MAP_STEP = [(0, -1), (1, -1), (1, 0), (1, 1), (-1, -1), (-1, 0), (-1, 1), (0, 1)]  # A5 -$9C4 / -$9D4
MAP_AWAY = [1, 3, 2, 6, 9, 8, 12, 4]   # A5 -$9B0: bit 0 = y-1, 1 = x+1, 2 = y+1, 3 = x-1
MAP_BEHIND = [4, 0, 1, 2, 3, 7, 6, 5]  # facing octant -> MAP_AWAY row barred at the start (@10202)


def map_octant(facing: int) -> int:
    return ((facing - 32) % 512) >> 6                   # JT 144 wrap, then >> 6


def map_door_pos(world: bytes, i: int) -> int:
    return _s16(world, 0x39C + i * 4 + 2)


def explored_model(level: bytes, world: bytes, cell: tuple[int, int], facing: int,
                   light: int) -> set[tuple[int, int]]:
    """CODE 7 @10116: the cells the player sees on entering `cell`."""
    def blocked(x, y):
        t, addl = _sector(level, x, y)
        return t == 0 or (t == 2 and map_door_pos(world, addl) > 512) or (t == 5 and addl < 4)
    queue, seen, out, i = [(*cell, MAP_AWAY[MAP_BEHIND[map_octant(facing)]], 0)], {cell}, set(), 0
    while i < len(queue):
        x, y, barred, depth = queue[i]
        i += 1
        out.add((x, y))
        if depth >= light - 1 or blocked(x, y):
            continue
        for k, (dx, dy) in enumerate(MAP_STEP):
            n = (x + dx, y + dy)
            if MAP_AWAY[k] & barred or n in seen:
                continue
            seen.add(n)
            queue.append((*n, barred | MAP_AWAY[k ^ 7], depth + 1))
    return out


def map_bits(cells) -> bytes:
    b = bytearray(128)                                   # world +$2318: row y at y*4, bit x & 7 of byte x >> 3
    for x, y in cells:
        b[y * 4 + (x >> 3)] |= 1 << (x & 7)
    return bytes(b)


def map_tile_model(level: bytes, world: bytes, seen: set, player: tuple[int, int], facing: int,
                   x: int, y: int) -> int:
    """CODE 2 @14962: the resource-190 tile for one map cell."""
    def wall(x, y):                                      # @15504
        if (x, y) not in seen:
            return False
        t, addl = _sector(level, x, y)
        return t == 0 or (t == 5 and addl < 4)
    if (x, y) not in seen:
        return 19
    if (x, y) == player:
        return 26 + map_octant(facing)
    t, addl = _sector(level, x, y)
    if t == 2:
        if map_door_pos(world, addl) <= 512:
            return 19
        return 21 if _s16(level, 0x9E + addl * 8 + 4) & 1 else 22
    if t == 3:
        return {0: 17, 1: 16, 2: 20, 3: 20}.get(_s16(level, 0x116 + addl * 8), 19)
    if t == 0 or (t == 5 and addl < 4):
        return wall(x, y - 1) * 1 + wall(x - 1, y) * 2 + wall(x, y + 1) * 4 + wall(x + 1, y) * 8
    return {6: 25 if addl >= 128 else 23, 7: 18, 9: 24}.get(t, 19)


def map_offset_model(seen: set) -> tuple[int, int]:
    """CODE 2 @14786: shift that centres the explored cells' bounding box in 32 x 32."""
    xs, ys = [x for x, _ in seen], [y for _, y in seen]
    lo_x, hi_x, lo_y, hi_y = min(xs + [32]), max(xs + [0]), min(ys + [32]), max(ys + [0])
    return (32 - (hi_x - lo_x)) // 2 - lo_x, (32 - (hi_y - lo_y)) // 2 - lo_y


def check_automap(emu: PidEmulator) -> bool:
    """CODE 7 @10116, CODE 2 @14962 and @14786: what the map marks seen, which tile each cell gets, how it is centred."""
    from mac_containers import resources_of_type
    maps = (ROOT / "data/hfs/Pathways_1995/Maps").read_bytes()
    dpin = resources_of_type(ROOT / "data/hfs/Pathways_1995/Pathways Into Darkness.rsrc", b"dpin")[128]
    player = new_player(emu)
    reset_player(emu, player)
    world_addr, level_addr, cell, out = emu.alloc(9112), emu.alloc(16834), emu.alloc(8), emu.alloc(4)
    emu.write(WORLD_PTR, world_addr.to_bytes(4, "big"))
    emu.write(LEVEL_PTR, level_addr.to_bytes(4, "big"))
    lights = {3: (0, 0), 5: (0, 1), 7: (1, 0)}           # player +$132 IR goggles, +$135 flashlight

    def setup(L, world, pos, facing, light=3):
        emu.write(level_addr, maps[L * 16834:(L + 1) * 16834])
        emu.write(world_addr, world)
        emu.write(player + 0x56, (pos[0] * 1024 + 512).to_bytes(4, "big") + (pos[1] * 1024 + 512).to_bytes(4, "big"))
        emu.write(player + 0x5E, w16(facing))
        emu.write(player + 0x132, bytes([lights[light][0]]))
        emu.write(player + 0x135, bytes([lights[light][1]]))

    def doors(world, rng):
        for i in range(15):
            world[0x39C + i * 4 + 2: 0x39C + i * 4 + 4] = w16(rng.choice([0, 512, 513, 1024]))

    def flood(L, world, pos, facing, light):
        setup(L, world, pos, facing, light)
        emu.write(world_addr + 0x2318, bytes(128))
        emu.write(cell, w16(pos[0]) + w16(pos[1]))
        emu.call("CODE 7 @10116", cell)
        got = emu.read(world_addr + 0x2318, 128)
        want = map_bits(explored_model(maps[L * 16834:(L + 1) * 16834], world, pos, facing, light))
        return got, want

    ok = True
    named = [  # (label, level, cell, facing, light, door (index, position) or None)
        ("L0 (16,24) facing east, no light", 0, (16, 24), 0, 3, None),
        ("L0 (16,24) facing east, flashlight", 0, (16, 24), 0, 5, None),
        ("L0 (16,24) facing east, IR goggles", 0, (16, 24), 0, 7, None),
        ("L0 (10,6) east, door 1 closed", 0, (10, 6), 0, 7, (1, 1024)),
        ("L0 (10,6) east, door 1 at 513", 0, (10, 6), 0, 7, (1, 513)),
        ("L0 (10,6) east, door 1 at 512", 0, (10, 6), 0, 7, (1, 512)),
    ]
    for label, L, pos, facing, light, door in named:
        world = bytearray(dpin[2876 + L * 9112: 2876 + (L + 1) * 9112])
        if door:
            world[0x39C + door[0] * 4 + 2: 0x39C + door[0] * 4 + 4] = w16(door[1])
        got, want = flood(L, bytes(world), pos, facing, light)
        n = sum(bin(b).count("1") for b in got)
        ok &= got == want
        print(f"  {'ok ' if got == want else 'BAD'} {label:38s} {n} cells marked seen")
    rng = random.Random(190)
    total = mism = 0
    for L in range(25):
        level = maps[L * 16834:(L + 1) * 16834]
        base = dpin[2876 + L * 9112: 2876 + (L + 1) * 9112]
        opn = [(x, y) for y in range(32) for x in range(32) if _sector(level, x, y)[0] != 0]
        for _ in range(12):
            world = bytearray(base)
            doors(world, rng)
            got, want = flood(L, bytes(world), rng.choice(opn), rng.randrange(512), rng.choice([3, 5, 7]))
            total += 1
            if got != want:
                mism += 1
                if mism <= 5:
                    print(f"  BAD flood on L{L}")
    print(f"  flood: {total} random cells, facings, lights and doors on 25 levels; {mism} differ from the model")
    ok &= mism == 0

    tiles = tmism = offsets = omism = 0
    for L in range(25):
        level = maps[L * 16834:(L + 1) * 16834]
        world = bytearray(dpin[2876 + L * 9112: 2876 + (L + 1) * 9112])
        doors(world, rng)
        seen = {(x, y) for y in range(32) for x in range(32) if rng.random() < 0.7}
        opn = [(x, y) for y in range(32) for x in range(32) if _sector(level, x, y)[0] != 0]
        pos, facing = rng.choice(opn), rng.randrange(512)
        seen.add(pos)
        setup(L, bytes(world), pos, facing)
        emu.write(world_addr + 0x2318, map_bits(seen))
        for y in range(-1, 33):
            for x in range(-1, 33):
                emu.write(cell, w16(x) + w16(y))
                got = emu.call("CODE 2 @14962", cell)["d0"] & 0xFFFF
                want = map_tile_model(level, bytes(world), seen, pos, facing, x, y)
                tiles += 1
                if got != want:
                    tmism += 1
                    if tmism <= 5:
                        print(f"  BAD tile L{L} ({x},{y}): code {got}, model {want}")
        for sub in (seen, {pos}, set(rng.sample(sorted(seen), 40)), set()):
            emu.write(world_addr + 0x2318, map_bits(sub))
            emu.call("CODE 2 @14786", out)
            got = (s16(emu.read(out, 2)), s16(emu.read(out + 2, 2)))
            offsets += 1
            if got != map_offset_model(sub):
                omism += 1
                print(f"  BAD offset L{L}: code {got}, model {map_offset_model(sub)}")
    print(f"  tiles: {tiles} cells (x, y in -1..32) on 25 levels, 70% seen; {tmism} differ from the model")
    print(f"  centring: {offsets} explored sets; {omism} differ from the model")
    return ok and tmism == 0 and omism == 0


# ---------------------------------------------------------------- palette effects
PAL_FADE = (0, 0, 0)                                     # A5 -$656
PAL_DUO = ((0, 0, 0x7530), (0xD6D8, 0xEA60, 0xFFFF))     # A5 -$1750, -$174A (flash type 5)
PAL_TINT_IR = (0xFFFF, 0x3A98, 0)                        # A5 -$1744 (tint mode 1)
PAL_FLASH = [(0xFFFF, 0, 0), (0x6D60, 0xCF08, 0), (0xFFFF, 0xCF08, 0),   # A5 -$173E + 6 * type
             (0x9470, 0, 0xCF08), (0xFFFF, 0xEE48, 0xBB80)]
DAMAGE_FLASH = {-1: -1, 1: 7, 2: 3, 4: 1, 8: 2, 16: 5, 32: 6, 64: 0, 128: 0}  # JT 237 class -> type


def palette_build_model(true: list, tint: bool, flash, amount: int, alive: bool):
    """JT 206 (CODE 5 @19096): the working palette, and the per-step way back when a flash is on."""
    out, deltas = [], []
    for rgb in true:
        v = max(rgb)
        base = tuple(v * t >> 16 for t in PAL_TINT_IR) if tint else rgb
        if flash is None:
            out.append(base)
            continue
        if flash == -1:
            res = base
        elif flash == 5:
            lo, hi = PAL_DUO
            res = lo if v < 0x4000 else hi if v > 0xC000 else \
                tuple((a + ((v - 0x4000) * (b - a) >> 15)) & 0xFFFF for a, b in zip(lo, hi))
        elif flash == 6:
            res = tuple(c ^ 0xFFFF for c in base)
        else:
            res = tuple((c + ((f - c) * amount >> 3)) & 0xFFFF for c, f in zip(base, PAL_FLASH[flash]))
        target = base if alive else PAL_FADE
        deltas.append(tuple(_tdiv(t - r, amount + 1) & 0xFFFF for t, r in zip(target, res)))
        out.append(res)
    return out, deltas


def palette_fade_model(pal: list, fade_in: bool, duration: int) -> list:
    """JT 199 (CODE 5 @18174): the palettes shown, one per 4 ticks, ending exact."""
    steps = _tdiv(duration, 4)
    end = pal if fade_in else [PAL_FADE] * len(pal)
    if steps == 0:
        return [end]
    step = [tuple(_tdiv(c if fade_in else -c, steps) & 0xFFFF for c in rgb) for rgb in pal]
    cur, frames = ([PAL_FADE] * len(pal) if fade_in else pal), []
    for _ in range(steps):
        frames.append(cur)
        cur = [tuple((c + d) & 0xFFFF for c, d in zip(a, b)) for a, b in zip(cur, step)]
    return frames + [end]


def check_palette(emu: PidEmulator) -> bool:
    """CODE 5 JT 199-206 and JT 237: fades, the damage flash and shake, the IR tint."""
    rng = random.Random(199)
    edge = [0, 1, 0x3FFF, 0x4000, 0x4001, 0x8000, 0xBFFF, 0xC000, 0xC001, 0xFFFE, 0xFFFF]
    true = [tuple(rng.choice(edge) if rng.random() < 0.2 else rng.randrange(0x10000) for _ in range(3))
            for _ in range(256)]
    stubs = [(2, 19392), (3, 7354)]                      # JT 95 sound, JT 107 panel redraw
    saved = {s: emu.read(code_addr(*s), 2) for s in stubs}
    old = {k: emu.handlers.get(k) for k in (0xA924, 0xAA9A, 0xA975)}
    old_prefs = emu.read(A5 - 0x1B9C, 4)
    shown = []

    def ctab(entries) -> int:
        block = emu.alloc(8 + 8 * 256)
        emu.write(block, b"\0" * 6 + w16(255) + b"".join(w16(i) + b"".join(w16(c) for c in rgb)
                                                         for i, rgb in enumerate(entries)))
        return emu.alloc(block.to_bytes(4, "big"))

    def entries(handle: int, first: int = 0, n: int = 256) -> list:
        raw = emu.read(emu.u32(handle) + 8 + 8 * first, 8 * n)
        return [tuple(int.from_bytes(raw[i * 8 + 2 + 2 * k:i * 8 + 4 + 2 * k], "big") for k in range(3))
                for i in range(n)]

    def t_front(word):
        emu.write(emu.reg("SP"), (0x00F0F0F0).to_bytes(4, "big"))

    def t_animate(word):
        sp = emu.reg("SP")
        length, dst, src = (int.from_bytes(emu.read(sp + i, 2), "big") for i in (0, 2, 4))
        shown.append(((src, dst, length), entries(emu.u32(sp + 6), src, length), emu.ticks))
        emu.set_reg("SP", sp + 14)

    def t_tick(word):
        emu.ticks += 1
        emu.write(emu.reg("SP"), int(emu.ticks & 0xFFFFFFFF).to_bytes(4, "big"))

    ok = True
    try:
        for s in stubs:
            emu.write(code_addr(*s), RTS)
        emu.handlers.update({0xA924: t_front, 0xAA9A: t_animate, 0xA975: t_tick})
        prefs = emu.alloc(32)
        emu.write(prefs + 0xE, b"\x01")                  # JT 3: game active
        emu.write(A5 - 0x1B9C, prefs.to_bytes(4, "big"))
        player = new_player(emu)
        reset_player(emu, player)
        emu.call("CODE 5 @18076")                        # allocates the effect state at A5 -$171C
        fx = emu.u32(A5 - 0x171C)
        emu.write(A5 - 0x17AE, ctab(true).to_bytes(4, "big"))
        work = ctab([(0, 0, 0)] * 256)
        emu.write(A5 - 0x17B2, work.to_bytes(4, "big"))

        def fx_set(tint, flash, amount):
            emu.write(fx, w16(1 if tint else 0) + b"\0\0" + bytes([flash is not None, 0])
                      + w16(flash if flash is not None else 0) + w16(amount) + w16(8))

        def fx_deltas():
            raw = emu.read(fx + 0xC, 6 * 256)
            return [tuple(int.from_bytes(raw[i * 6 + 2 * k:i * 6 + 2 * k + 2], "big") for k in range(3))
                    for i in range(256)]

        # 1. JT 206 builds the working palette.
        cases = [("no effect", False, None, 0, True), ("IR goggles tint", True, None, 0, True),
                 ("type -1 (no colour)", False, -1, 5, True), ("duotone, type 5", False, 5, 3, True),
                 ("invert, type 6", True, 6, 5, True), ("death fade (HP 0)", False, -1, 5, False),
                 ("red at HP 0", False, 0, 5, False)]
        cases += [(f"flash type {t}, amount {a}", t % 2 == 1, t, a, True) for t in range(5) for a in (1, 2, 5, 8)]
        bad = 0
        for label, tint, flash, amount, alive in cases:
            emu.write(player + 0x60, w16(100 if alive else 0))
            fx_set(tint, flash, amount)
            emu.call("JT 206")
            want, want_d = palette_build_model(true, tint, flash, amount, alive)
            good = entries(work) == want and (flash is None or fx_deltas() == want_d)
            bad += not good
            if not good or flash in (None, 5, 6) or not alive:
                print(f"  {'ok ' if good else 'BAD'} build: {label}")
        print(f"  build: {len(cases)} cases over 256 colours; {bad} differ from the model")
        ok &= bad == 0

        # 2. JT 199 fades.
        emu.write(player + 0x60, w16(100))
        fx_set(False, None, 0)
        for fade_in, duration in [(0, 16), (1, 16), (0, 0), (1, 0), (0, 28), (1, 7)]:
            shown.clear()
            emu.call("JT 199", fade_in, duration)
            want = [f[1:] for f in palette_fade_model(true, bool(fade_in), duration)]
            got = [s[1] for s in shown]
            # The test clock moves 1 per TickCount call: one call starts a frame's wait, the rest poll.
            held = sorted({b[2] - a[2] - 1 for a, b in zip(shown, shown[1:-1])}) if len(shown) > 2 else []
            good = got == want and all(s[0] == (1, 1, 255) for s in shown) and held in ([], [4])
            ok &= good
            print(f"  {'ok ' if good else 'BAD'} fade {'in ' if fade_in else 'out'} over {duration:2d} ticks:"
                  f" {len(shown)} palettes shown" + (", each held 4 ticks" if held else ""))

        # 3. JT 237: damage class -> flash, shake, shield, killing blow.
        for cls, hp, shield, label in ([(c, 100, 0, "") for c in DAMAGE_FLASH]
                                       + [(2, 100, 600, " with the Pale Violet shield"),
                                          (1, 100, 600, " with the Pale Violet shield"),
                                          (2, 1, 0, ", killing blow"), (1, 1, 0, ", killing blow")]):
            reset_player(emu, player)
            emu.write(player + 0x60, w16(hp))
            emu.write(player + 0x140, w16(shield))
            fx_set(False, None, 0)
            emu.write(fx + 4, b"\0")
            emu.call("JT 237", cls, 1, -1, 0)
            active, ftype, amount = emu.read(fx + 4, 1)[0], s16(emu.read(fx + 6, 2)), s16(emu.read(fx + 8, 2))
            shake = s16(emu.read(player + 0x13C, 2))
            want_t = 4 if shield and cls != 1 else DAMAGE_FLASH[cls]
            want_a = 2 if shield and cls != 1 else 5
            if hp == 1 and want_t == 7:
                want_t = -1                              # JT 203: a fatal type 7 becomes the death fade
            want = (0, None, None, 0) if cls == -1 else \
                (0, None, None, 40) if want_t == 7 else (1, want_t, want_a, 40 if cls == 1 else 0)
            got = (active, ftype if active else None, amount if active else None, shake)
            good = got == want
            ok &= good
            what = "no flash" if not active else f"flash type {ftype}, amount {amount}"
            print(f"  {'ok ' if good else 'BAD'} damage class {cls:3d}{label}: {what}"
                  + (f", shake {shake} ticks" if shake else ""))

        # 4. JT 204 eases a flash back, one step per 8 ticks.
        for flash, amount, alive in [(0, 5, True), (3, 2, True), (6, 5, True), (-1, 5, False)]:
            emu.write(player + 0x60, w16(100 if alive else 0))
            fx_set(False, flash, amount)
            emu.call("JT 206")
            res, d = palette_build_model(true, False, flash, amount, alive)
            want = [[tuple((c + k * x) & 0xFFFF for c, x in zip(r, s)) for r, s in zip(res, d)][1:]
                    for k in range(1, amount + 2)]
            if alive:
                want.append(true[1:])
            shown.clear()
            for _ in range(amount + 4):
                emu.ticks += 8
                emu.call("JT 204")
            got = [s[1] for s in shown]
            good = got == want and emu.read(fx + 4, 1)[0] == 0
            ok &= good
            print(f"  {'ok ' if good else 'BAD'} flash type {flash:2d} amount {amount}{'' if alive else ' (dead)'}:"
                  f" {len(shown)} palettes, then {'back to normal' if alive else 'left at black'}")
    finally:
        for s, b in saved.items():
            emu.write(code_addr(*s), b)
        for k, h in old.items():
            if h is None:
                emu.handlers.pop(k, None)
            else:
                emu.handlers[k] = h
        emu.write(A5 - 0x1B9C, old_prefs)
    return ok


# ---------------------------------------------------------------- view triangle, cell walk, occlusion
WALK_DX, WALK_DY = [0, 1, -1, 0], [-1, 0, 0, 1]          # A5 -$1786 / -$178E: N, E, W, S
WALK_BIT = [1, 2, 4, 8]                                   # A5 -$1796
WALK_FACE = [3, 2, 0, 1]                                  # A5 -$179E: face drawn toward a void neighbour
WALK_DIAG = [(2, 1, 2, 1), (8, 2, 0, 3), (4, 1, 0, 3), (8, 4, 2, 1)]  # A5 -$177E: bit1, bit2, dir1, dir2
WALK_CORNERS = [(6, 4, 8), (0xA, 6, 2), (4, 5, 4), (8, 7, 1)]       # wall word, face code, corner bit


def _w16(v: int) -> int:
    v &= 0xFFFF
    return v - 0x10000 if v & 0x8000 else v


def view_rows_model(tri: list) -> tuple[int, int, list]:
    """JT 195 (CODE 5 @10340, @14962, @14858): the cell rows and x ranges the walk may visit."""
    p = sorted(tri, key=lambda q: q[1])
    if p[0][1] == p[1][1]:
        a, b = (p[0], p[1]) if p[0][0] < p[1][0] else (p[1], p[0])
        left, right = [a, p[2]], [b, p[2]]
    elif p[1][1] == p[2][1]:
        a, b = (p[1], p[2]) if p[1][0] < p[2][0] else (p[2], p[1])
        left, right = [p[0], a], [p[0], b]
    elif p[1][0] < p[0][0]:
        left, right = [p[0], p[1], p[2]], [p[0], p[2]]
    else:
        left, right = [p[0], p[2]], [p[0], p[1], p[2]]

    def edge_x(chain, y):                                 # @14858: 16-bit products, 32-bit divide
        for k in range(1, len(chain)):
            if y <= chain[k][1]:
                (x0, y0), (x1, y1) = chain[k - 1], chain[k]
                return x0 + _tdiv(_w16(y - y0) * _w16(x1 - x0), y1 - y0)
        raise ValueError("row below the triangle")
    y_lo = max(0, ((p[0][1] - 1) >> 10) + 1)
    y_hi = min(32, p[2][1] >> 10)
    lines = [(min(max(edge_x(left, r << 10) >> 10, 0), 32),
              min(max(((edge_x(right, r << 10) - 1) >> 10) + 1, 0), 32)) for r in range(y_lo, y_hi + 1)]
    rows = [lines[0]] if y_lo > 0 else []
    rows += [(min(a[0], b[0]), max(a[1], b[1])) for a, b in zip(lines, lines[1:])]
    if y_hi < 32:
        rows.append(lines[-1])
        y_hi += 1
    if y_lo > 0:
        y_lo -= 1
    rows = [list(r) for r in rows]
    for x, y in p:                                        # the triangle's own corner cells
        cx, cy = x >> 10, y >> 10
        if y_lo <= cy < y_hi:
            r = rows[cy - y_lo]
            if cx < r[0]:
                r[0] = cx
            if cx >= r[1]:
                r[1] = cx + 1
    return y_lo, y_hi, [tuple(r) for r in rows]


def cell_walk_model(level: bytes, eye: tuple[int, int], y_lo: int, y_hi: int, rows: list) -> list:
    """CODE 5 @12052: the cells and faces handed to the drawers, in order."""
    def inside(x, y):
        return y_lo <= y < y_hi and rows[y - y_lo][0] <= x < rows[y - y_lo][1]

    def word(x, y, off):
        return int.from_bytes(level[450 + (y * 32 + x) * 16 + off:][:2], "big")
    out, seen, queue, i = [], {eye}, [(eye, 0)], 0
    while i < len(queue):
        (x, y), barred = queue[i]
        i += 1
        for off, code, _ in WALK_CORNERS:
            if word(x, y, off) >> 13 & 7:
                out.append(("face", (x, y), code))
        if _sector(level, x, y)[0] == 0:
            continue
        out.append(("cell", (x, y)))
        for d in range(4):
            if WALK_BIT[d] & barred:
                continue
            n, nb = (x + WALK_DX[d], y + WALK_DY[d]), WALK_BIT[d ^ 3] | barred
            if inside(*n) and n not in seen:
                seen.add(n)
                queue.append((n, nb))
            if not inside(*n) or _sector(level, *n)[0] != 0:
                continue
            out.append(("face", (x, y), WALK_FACE[d]))
            corners = sum(bit for off, _, bit in WALK_CORNERS if word(*n, off) >> 13 & 7)
            b1, b2, d1, d2 = WALK_DIAG[d]
            for bit, dr in ((b1, d1), (b2, d2)):
                if bit & corners and not WALK_BIT[dr] & nb:
                    c = (n[0] + WALK_DX[dr], n[1] + WALK_DY[dr])
                    if inside(*c) and c not in seen:
                        seen.add(c)
                        queue.append((c, WALK_BIT[dr ^ 3] | nb))
    return out


def occlusion_model(spans: list, width: int) -> list:
    """JT 196 (CODE 5 @10836): later (farther) spans trimmed to the columns outside each nearer wall."""
    s = [dict(t) for t in spans]
    for i, a in enumerate(s):
        if a["type"] != 0:
            continue
        for b in s[i + 1:]:
            if b["type"] == 3:
                continue
            far = b["depth"] - a["depth"] > 1024
            if a["lo"] <= b["lo"] < a["hi"]:
                b["lo"] = a["hi"] + far
            if a["lo"] < b["hi"] <= a["hi"]:
                b["hi"] = a["lo"] - far
            if b["lo"] < a["lo"] and b["hi"] > a["hi"]:
                keep_left = (b["hi"] - a["hi"] < a["lo"] - b["lo"] and b["lo"] > 0) or b["hi"] > width
                if keep_left:
                    b["hi"] = a["lo"] - far
                else:
                    b["lo"] = a["hi"] + far
            if b["hi"] - b["lo"] <= 1:
                b["type"] = 3
    return s


def check_renderer(emu: PidEmulator) -> bool:
    """CODE 5 JT 194-196 and @12052: the view triangle, the cells it lets the walk visit, and occlusion trimming."""
    from mac_containers import resources_of_type  # noqa: F401  (Maps is a plain data fork)
    import math
    maps = (ROOT / "data/hfs/Pathways_1995/Maps").read_bytes()
    level_addr = emu.alloc(16834)
    emu.write(LEVEL_PTR, level_addr.to_bytes(4, "big"))
    player = new_player(emu)
    reset_player(emu, player)
    emu.write(player + 0x198, w16(-1))                   # no weapon overlay span
    cos_t = emu.alloc(b"".join(w16(round(1024 * math.cos(2 * math.pi * i / 512))) for i in range(512)))
    sin_t = emu.alloc(b"".join(w16(round(1024 * math.sin(2 * math.pi * i / 512))) for i in range(512)))
    old_trig = emu.read(A5 - 0x1A92, 8)
    emu.write(A5 - 0x1A8E, cos_t.to_bytes(4, "big"))
    emu.write(A5 - 0x1A92, sin_t.to_bytes(4, "big"))
    view, tri, pos = emu.alloc(0x60), emu.alloc(24), emu.alloc(8)
    spans, ptrs = emu.alloc(60 * 64), emu.alloc(4 * 64)
    old_spans = emu.read(A5 - 0x175E, 8)
    emu.write(A5 - 0x175E, ptrs.to_bytes(4, "big") + spans.to_bytes(4, "big"))
    emu.write(view + 8, w16(384) + w16(288))
    sites = {"walk": (5, 12052), "face": (5, 13440), "cell": (5, 17190)}
    saved = {k: emu.read(code_addr(*s), 6) for k, s in sites.items()}
    got_rows, calls = [], []

    def jump_to(site, fn):
        emu.write(code_addr(*sites[site]), b"\x4E\xF9" + emu.hook(fn).to_bytes(4, "big"))

    def on_walk(e):
        y_lo, y_hi, table = s32(e.arg(0)), s32(e.arg(1)), e.arg(2)
        raw = e.read(table, 4 * max(0, y_hi - y_lo))
        got_rows.append((y_lo, y_hi, [(s16(raw[i:i + 2]), s16(raw[i + 2:i + 4])) for i in range(0, len(raw), 4)]))

    def at(entry):
        return s16(emu.read(entry, 2)), s16(emu.read(entry + 2, 2))

    def on_face(e):
        calls.append(("face", at(e.arg(1)), s32(e.arg(2))))

    def on_cell(e):
        calls.append(("cell", at(e.arg(1))))

    ok = True
    try:
        # Half-angle view+$1E and depth reach view+$2C, as the view setup (SANE) computes them.
        half = int(512 * math.atan(0.8) / (2 * math.pi) + 1)
        reach = {light: int(light * 1024 / math.cos(math.atan(0.8)) + 0.5) for light in (3, 5, 7)}
        print(f"  view+$1E = {half}; view+$2C = {reach[3]} / {reach[5]} / {reach[7]} (light 3 / 5 / 7)")
        rng = random.Random(194)
        cases = rmis = wmis = cells = 0
        for L in range(25):
            level = maps[L * 16834:(L + 1) * 16834]
            emu.write(level_addr, level)
            opn = [(x, y) for y in range(32) for x in range(32) if _sector(level, x, y)[0] not in (0,)]
            for _ in range(8):
                cx, cy = rng.choice(opn)
                eye = (cx * 1024 + rng.randrange(1024), cy * 1024 + rng.randrange(1024))
                facing = rng.choice([0, 128, 256, 384, rng.randrange(512)])
                light = rng.choice([3, 5, 7])
                emu.write(pos, eye[0].to_bytes(4, "big") + eye[1].to_bytes(4, "big"))
                emu.write(view + 0x40, eye[0].to_bytes(4, "big") + eye[1].to_bytes(4, "big"))
                emu.call("JT 194", tri, pos, reach[light], half, facing)
                corners = [(s32(emu.u32(tri + 8 * k)), s32(emu.u32(tri + 8 * k + 4))) for k in range(3)]
                got_rows.clear()
                jump_to("walk", on_walk)
                emu.call("JT 195", tri, view)
                emu.write(code_addr(*sites["walk"]), saved["walk"])
                want_rows = view_rows_model(corners)
                cases += 1
                if got_rows != [want_rows]:
                    rmis += 1
                    if rmis <= 3:
                        print(f"  BAD rows L{L} eye {eye} facing {facing}: code {got_rows}, model {want_rows}")
                    continue
                y_lo, y_hi, rows = want_rows
                table = emu.alloc(b"".join(w16(a) + w16(b) for a, b in rows) or b"\0\0\0\0")
                calls.clear()
                jump_to("face", on_face)
                jump_to("cell", on_cell)
                emu.write(A5 - 0x1756, w16(0))
                emu.call("CODE 5 @12052", y_lo, y_hi, table, view)
                emu.write(code_addr(*sites["face"]), saved["face"])
                emu.write(code_addr(*sites["cell"]), saved["cell"])
                want = cell_walk_model(level, (eye[0] >> 10, eye[1] >> 10), y_lo, y_hi, rows)
                cells += sum(c[0] == "cell" for c in want)
                if calls != want:
                    wmis += 1
                    if wmis <= 3:
                        print(f"  BAD walk L{L} eye {eye} facing {facing}: {len(calls)} calls, model {len(want)}")
        print(f"  triangle rows: {cases} eyes on 25 levels (random facings and lights); {rmis} differ from the model")
        print(f"  cell walk: {cells} cells drawn in those views; {wmis} walks differ from the model")
        ok &= rmis == 0 and wmis == 0

        # Triangles with two corners on one line, which a real view seldom gives.
        fmis = level_sides = 0
        for t in range(600):
            a = (rng.randrange(1024, 31000), rng.randrange(1024, 31000))
            b, c = ([v + rng.randrange(-8000, 8000) for v in a] for _ in range(2))
            if rng.random() < 0.8:
                c[1] = rng.choice((a[1], b[1]))
            corners = [a, tuple(b), tuple(c)]
            ys = sorted(y for _, y in corners)
            if ys[2] - ys[0] < 2048 or max(0, ((ys[0] - 1) >> 10) + 1) > min(32, ys[2] >> 10):
                continue                                   # a real one is at least 3 cells deep and starts on the map
            level_sides += ys[1] in (ys[0], ys[2])
            rng.shuffle(corners)
            emu.write(tri, b"".join(l32(v) for q in corners for v in q))
            got_rows.clear()
            jump_to("walk", on_walk)
            emu.call("JT 195", tri, view)
            emu.write(code_addr(*sites["walk"]), saved["walk"])
            if got_rows != [view_rows_model(corners)]:
                fmis += 1
                if fmis <= 3:
                    print(f"  BAD rows of {corners}: code {got_rows}, model {view_rows_model(corners)}")
        print(f"  made-up triangles, {level_sides} with a level side: {fmis} differ from the model")
        ok &= fmis == 0

        # JT 196 on random span lists.
        omis = 0
        for t in range(300):
            n = rng.randrange(2, 24)
            lst = []
            for k in range(n):
                lo = rng.randrange(-30, 384)
                lst.append({"type": rng.choice([0, 0, 0, 1, 2]), "lo": lo, "hi": lo + rng.randrange(0, 200),
                            "depth": rng.randrange(0, 8000)})
            lst.sort(key=lambda d: d["depth"])
            for k, d in enumerate(lst):
                e = spans + 60 * k
                emu.write(e, w16(d["type"]) + b"\0" * 10 + d["depth"].to_bytes(4, "big") + b"\0" * 4
                          + w16(d["lo"]) + w16(d["hi"]) + b"\0" * 36)
                emu.write(ptrs + 4 * k, e.to_bytes(4, "big"))
            emu.write(A5 - 0x1756, w16(n))
            emu.call("JT 196", view)
            got = [{"type": s16(emu.read(spans + 60 * k, 2)), "lo": s16(emu.read(spans + 60 * k + 0x14, 2)),
                    "hi": s16(emu.read(spans + 60 * k + 0x16, 2)), "depth": d["depth"]} for k, d in enumerate(lst)]
            if got != occlusion_model(lst, 384):
                omis += 1
        print(f"  occlusion: 300 random span lists; {omis} differ from the model")
        ok &= omis == 0
    finally:
        for k, s in sites.items():
            emu.write(code_addr(*s), saved[k])
        emu.write(A5 - 0x1A92, old_trig)
        emu.write(A5 - 0x175E, old_spans)
        emu.write(A5 - 0x1756, w16(0))
    return ok


def l32(v: int) -> bytes:
    return (v & 0xFFFFFFFF).to_bytes(4, "big")


FLOOR_TEXTURE = {**{L: 195 for L in range(6)}, 6: 196, **{L: 197 for L in range(7, 13)}, 13: 198,
                 14: 202, 15: 202, **{L: 199 for L in range(16, 20)}, **{L: 201 for L in range(20, 24)}, 24: 200}


def _l32(v: int) -> int:
    return s32(v & 0xFFFFFFFF)


def floor_rows_model(v: dict, cos_t: list, sin_t: list, height: int, first: int, last: int,
                     tex: bytes, shade: bytes) -> dict:
    """CODE 5 @19976 (switched off in JT 197): perspective-correct floor or ceiling rows."""
    W, H, half_w, half_h, f = v["W"], v["H"], v["W"] // 2, v["H"] // 2, v["1C"]
    c, s = _l32(cos_t[v["facing"]] * height), _l32(sin_t[v["facing"]] * height)
    cf, sf, hf = _l32(f * c), _l32(f * s), _l32(f * height)
    rows = {}
    r = half_h - first
    while r > half_h - last:
        u = _l32((v["x"] << 10) + _tdiv(_l32(cf - _l32(s * -half_w)), r))   # world x << 10
        du = _tdiv(-s, r)
        w = _l32((v["y"] << 10) + _tdiv(_l32(sf + _l32(c * -half_w)), r))
        dw = _tdiv(c, r)
        u, du, w, dw = (_l32(q << 12) for q in (u, du, w, dw))
        dist = min(_tdiv(hf, r), 0x7FFF)
        band = _l32(_tdiv(dist * 15, v["light"]) << 6) >> 16
        row = shade[(band if band < 16 else 15) * 256:][:256]
        out = bytearray()
        for _ in range(W):
            out.append(row[tex[((w & 0xFFFFFFFF) >> 25 << 7) + ((u & 0xFFFFFFFF) >> 25)]])
            u, w = _l32(u + du), _l32(w + dw)
        rows[half_h - r] = bytes(out)
        r -= 1
    return rows


def check_floor_texture(emu: PidEmulator) -> bool:
    """CODE 5 @19976: the switched-off textured floor and ceiling, against a per-row perspective model."""
    import math
    W, H = 384, 288
    cos_l = [round(1024 * math.cos(2 * math.pi * i / 512)) for i in range(512)]
    sin_l = [round(1024 * math.sin(2 * math.pi * i / 512)) for i in range(512)]
    old_trig = emu.read(A5 - 0x1A92, 8)
    emu.write(A5 - 0x1A8E, emu.alloc(b"".join(w16(c) for c in cos_l)).to_bytes(4, "big"))
    emu.write(A5 - 0x1A92, emu.alloc(b"".join(w16(c) for c in sin_l)).to_bytes(4, "big"))
    rng = random.Random(170)
    tex = bytes(rng.randrange(16) for _ in range(128 * 128))
    shade = bytes((t + 16 * b) & 0xFF for b in range(16) for t in range(256))   # output encodes (band, texel)
    tex_a, shade_a = emu.alloc(tex), emu.alloc(shade)
    desc = emu.alloc(b"\0" * 4 + tex_a.to_bytes(4, "big") + b"\0\0" + shade_a.to_bytes(4, "big") + b"\0" * 6)
    fb = emu.alloc(W * H)
    screen = emu.alloc(w16(W) + w16(H) + w16(W) + fb.to_bytes(4, "big") + b"\0" * 8)
    view = emu.alloc(0x60)
    ok = True
    try:
        for x, y, facing, light in [(16 * 1024 + 512, 24 * 1024 + 512, 384, 3), (5000, 9000, 0, 7),
                                    (20000, 3000, 137, 5), (777, 31000, 300, 7)]:
            v = {"W": W, "H": H, "1C": 5 * H // 6, "x": x, "y": y, "facing": facing, "light": light}
            emu.write(view, b"\0" * 8 + w16(W) + w16(H) + l32(-614) + l32(409) + w16(light) + b"\0" * 6
                      + w16(5 * H // 6) + b"\0\0" + w16(W // 2) + w16(H // 2) + b"\0" * 0x1C
                      + l32(x) + l32(y) + w16(facing))
            for label, height, first, last in [("floor", -614, H // 2 + 1, H), ("ceiling", 409, 0, H // 2)]:
                emu.write(fb, bytes([255]) * (W * H))
                emu.call("CODE 5 @19976", view, desc, screen, height, first, last)
                want = floor_rows_model(v, cos_l, sin_l, height, first, last, tex, shade)
                got = {r: emu.read(fb + r * W, W) for r in want}
                good = got == want
                ok &= good
                bands = sorted({b >> 4 for row in got.values() for b in row})
                print(f"  {'ok ' if good else 'BAD'} {label:7s} facing {facing:3d}, light {light}: rows "
                      f"{min(want)}..{max(want)}, bands {bands[0]}..{bands[-1]}")
    finally:
        emu.write(A5 - 0x1A92, old_trig)
    return ok


# ---------------------------------------------------------------- autoload's magazine pick
CATALOG = A5 - 0x14D6                                     # 16-byte item records, w6 capacity, w7 accepts


def autoload_pick_model(recs: list, root: int, weapon: int, catalog: list) -> int:
    """JT 225 (CODE 6 @4858): the magazine autoload loads into `weapon`."""
    def container(i):
        return catalog[recs[i][0]][6] > 0                 # JT 207
    if not container(weapon):
        return 0
    loaded = recs[weapon][2]
    if loaded != -1 and recs[loaded][2] != 0:
        return loaded
    accepts = catalog[recs[weapon][0]][7] & 0xFFFF

    def fits(i):                                          # CODE 6 @794 with the callback's rounds test
        item = recs[i][0]
        ok = accepts in (item, 0xFFFF) or (accepts == 0xFFFA and 53 <= item <= 55) \
            or (accepts == 0xFFFB and 58 <= item <= 60)
        return ok and recs[i][2] != 0

    def walk(i):                                          # CODE 6 @5838: node, its children, then siblings
        while i != -1:
            if fits(i):
                return i
            if container(i) and recs[i][2] != -1:
                found = walk(recs[i][2])
                if found is not None:
                    return found
            i = recs[i][3]
        return None
    found = walk(root)
    return -1 if found is None else found


def check_autoload_pick(emu: PidEmulator) -> bool:
    """CODE 6 JT 225: which magazine autoload picks, through the game's own tree walker."""
    player = new_player(emu)
    raw = emu.read(CATALOG, 71 * 16)
    catalog = [[s16(raw[i * 16 + 2 * k:i * 16 + 2 * k + 2]) for k in range(8)] for i in range(71)]

    def run(recs, root=0, weapon=0):
        reset_player(emu, player)
        emu.write(player + 0x33A, w16(root))
        emu.write(player + 0x33C, b"".join(b"".join(w16(v) for v in r) for r in recs))
        got = s16(emu.call("JT 225", player + 0x33C + 8 * weapon)["d0"].to_bytes(4, "big")[2:])
        return got, autoload_pick_model(recs, root, weapon, catalog)

    W, MAG, MP41MAG, BAG, AK, KNIFE = 46, 51, 52, 6, 49, 45
    named = [   # records: (id, state, word 2, next); word 2 = first child for containers, rounds for magazines
        ("empty Walther; full magazine inside a bag after an MP-41 magazine",
         [(W, 0, 1, 2), (MAG, 0, 0, -1), (MP41MAG, 0, 8, 3), (BAG, 0, 4, 6), (MAG, 0, 0, 5), (MAG, 0, 7, -1),
          (MAG, 0, 8, -1)], 5),
        ("a second Walther, loaded, carried before the spare magazines",
         [(W, 0, 1, 2), (MAG, 0, 0, -1), (W, 0, 3, 4), (MAG, 0, 9, -1), (BAG, 0, 5, -1), (MAG, 0, 7, -1)], 3),
        ("the loaded magazine still has rounds", [(W, 0, 1, 2), (MAG, 0, 5, -1), (MAG, 0, 8, -1)], 1),
        ("nothing compatible", [(W, 0, 1, 2), (MAG, 0, 0, -1), (MP41MAG, 0, 8, -1)], -1),
        ("AK-47: any of ids 53-55 ($FFFA)", [(AK, 0, 1, 2), (53, 0, 0, -1), (54, 0, 5, -1)], 2),
        ("a knife is not a container: returns 0", [(KNIFE, 0, -1, 1), (MAG, 0, 8, -1)], 0),
    ]
    ok = True
    for label, recs, want in named:
        got, model = run(recs)
        good = got == model == want
        ok &= good
        print(f"  {'ok ' if good else 'BAD'} {label}: record {got}")
    rng = random.Random(225)
    mism = 0
    for _ in range(300):
        recs = [(rng.choice([W, AK, 48, 50]), 0, -1, -1)]
        pool = [MAG, MP41MAG, 53, 54, 55, 56, 58, 59, BAG, 8, 10, W, AK, 28]

        def add(parent_slot):
            first, prev = -1, None
            for _ in range(rng.randrange(0, 4)):
                i = len(recs)
                item = rng.choice(pool)
                recs.append([item, 0, -1, -1])
                if catalog[item][6] > 0:
                    if len(recs) < 40:
                        recs[i][2] = add(i)
                else:
                    recs[i][2] = rng.choice([0, 0, 3, 8])
                if prev is None:
                    first = i
                else:
                    recs[prev][3] = i
                prev = i
            return first
        recs[0] = list(recs[0])
        recs[0][2] = add(0)
        recs[0][3] = add(None)
        recs = [tuple(r) for r in recs]
        got, model = run(recs)
        if got != model:
            mism += 1
            if mism <= 3:
                print(f"  BAD random tree {recs}: code {got}, model {model}")
    print(f"  random: 300 inventories; {mism} differ from the model")
    return ok and mism == 0


# ---------------------------------------------------------------- mouse steering
def mouse_keys_model(h: int, v: int, width: int, height: int) -> set:
    """CODE 1 @1618: the arrow keys the mouse position holds down (key-table entries 2-5)."""
    tw, th = _tdiv(width, 3), _tdiv(height, 3)
    keys = set()
    if h < tw:
        keys.add("left")
    if h > 2 * tw:
        keys.add("right")
    if v < th or (tw < h < 2 * tw and v < 2 * th):
        keys.add("forward")
    if v >= 2 * th:
        keys.add("back")
    return keys


def check_mouse_steering(emu: PidEmulator) -> bool:
    """CODE 1 @1618: with mouse control on, the pointer's place in the view window holds arrow keys."""
    names = {2: "forward", 3: "back", 4: "left", 5: "right"}
    table = A5 - 0x1B98
    old_table, old_prefs, old_win = emu.read(table, 26 * 6), emu.read(A5 - 0x1B9C, 4), emu.read(A5 - 0x1586, 4)
    prefs, win, keymap = emu.alloc(0x60), emu.alloc(0x20), emu.alloc(16)
    ok, bad, n = True, 0, 0
    try:
        for k in range(26):                               # runtime form: +0 byte index, +5 bit mask
            emu.write(table + 6 * k, w16(k if k < 16 else 15) + b"\0\0\0" + bytes([1 if k < 16 else 0]))
        emu.write(A5 - 0x1B9C, prefs.to_bytes(4, "big"))
        emu.write(A5 - 0x1586, win.to_bytes(4, "big"))
        for width, height in [(384, 288), (272, 204)]:
            emu.write(win + 0x10, w16(0) + w16(0) + w16(height) + w16(width))
            for v in range(-10, height + 11, 7):
                for h in range(-10, width + 11, 9):
                    emu.write(prefs + 0x46, w16(v) + w16(h))
                    emu.write(keymap, b"\0" * 16)
                    emu.call("CODE 1 @1618", keymap)
                    got = {names[k] for k in names if emu.read(keymap + k, 1)[0]}
                    n += 1
                    if got != mouse_keys_model(h, v, width, height):
                        bad += 1
                        if bad <= 3:
                            print(f"  BAD {width}x{height} at ({h},{v}): code {sorted(got)}")
        print(f"  {n} pointer positions over both view sizes; {bad} differ from the model")
        ok = bad == 0
    finally:
        emu.write(table, old_table)
        emu.write(A5 - 0x1B9C, old_prefs)
        emu.write(A5 - 0x1586, old_win)
    return ok


# ---------------------------------------------------------------- statistics dialog
def stats_model(kills: list, dealt: int, taken: int, points: int, treasure: int, clock: int,
                escaped: bool, hp: int, accuracy: int) -> dict:
    """JT 247, CODE 2 @16600 and @16860: the Body Count, Damage and Score panels (value columns)."""
    def w(v):
        return _w16(v)
    out = {}
    body, total = "", 0
    for t in range(17):
        if kills[t] and t not in (8, 9, 14):
            body += "%d\r" % kills[t]
            total += kills[t]
    if total:
        body += "\r%d\r" % total
    out["body"], body_total = body, w(total)
    dmg = "%d\r%d\r" % (_tdiv(dealt, 3), taken)
    if taken:
        r = w(_tdiv(_tdiv(dealt * 100, 3), taken))
        dmg += "\r%d.%02d" % (_tdiv(r, 100), r - _tdiv(r, 100) * 100)
    out["damage"] = dmg
    carnage = _tdiv(body_total, 250)
    acc_bonus = 0 if accuracy < 60 else _tdiv(accuracy - 40, 10)
    score = w(points + carnage + acc_bonus)
    s = "+%d\r+%d\r" % (carnage, acc_bonus)
    if escaped:
        tb, time_b = _tdiv(treasure, 1000), _tdiv(0x1B30F00 - clock, 0x20F580)
        s += "+%d\r+%d\r+5\r" % (tb, time_b)
        score = w(score + tb + time_b + 5)
        if hp:
            s += "+10\r"
            score = w(score + 10)
    out["score"] = s + "\r%d" % score
    return out


def check_statistics(emu: PidEmulator) -> bool:
    """CODE 2 @16600, @16860 and CODE 7 JT 247: the end-of-game statistics panels."""
    player = new_player(emu)
    site = code_addr(*emu.jt[272])                       # STR# fetch: _GetResource is not emulated
    saved = emu.read(site, 6)
    labels, vals = emu.alloc(1024), emu.alloc(1024)

    def on_str(e):                                       # (dest, STR# id, index) -> dest, a C string
        dest = e.arg(0)
        e.write(dest, f"S{e.arg(1) & 0xFFFF}.{e.arg(2) & 0xFFFF}".encode() + b"\0")
        return dest

    def cstr(addr):
        raw = emu.read(addr, 400)
        return raw[:raw.index(0)].decode("latin-1")
    ok, bad, n = True, 0, 0
    rng = random.Random(87)
    try:
        emu.write(site, b"\x4E\xF9" + emu.hook(on_str).to_bytes(4, "big"))
        cases = [dict(kills=[0] * 17, dealt=0, taken=0, points=0, treasure=0, clock=0, escaped=False, hp=600, accuracy=0)]
        cases.append(dict(kills=[3, 0, 5, 0, 0, 0, 0, 0, 2, 4, 0, 0, 7, 1, 9, 0, 1], dealt=12345, taken=678,
                          points=31, treasure=123456, clock=1_000_000, escaped=True, hp=0, accuracy=59))
        for _ in range(150):
            cases.append(dict(kills=[rng.choice([0, 0, rng.randrange(1, 400)]) for _ in range(17)],
                              dealt=rng.randrange(0, 200000), taken=rng.choice([0, rng.randrange(1, 20000)]),
                              points=rng.randrange(0, 42), treasure=rng.randrange(0, 900000),
                              clock=rng.randrange(0, 0x1B30F00), escaped=rng.random() < 0.5,
                              hp=rng.choice([0, 300]), accuracy=rng.randrange(0, 101)))
        for c in cases:
            reset_player(emu, player)
            emu.write(player + 0x60, w16(c["hp"]))
            emu.write(player + 0xEA, b"".join(k.to_bytes(4, "big") for k in c["kills"]))
            emu.write(player + 0xBA, c["taken"].to_bytes(4, "big") + c["dealt"].to_bytes(4, "big"))
            emu.write(player + 0x0A, w16(c["points"]) + c["treasure"].to_bytes(4, "big"))
            emu.write(player + 0x06, c["clock"].to_bytes(4, "big"))
            emu.write(player + 0x52, bytes([1 if c["escaped"] else 0]))
            want = stats_model(**c)
            total = emu.alloc(4)
            emu.call("JT 247", labels, vals, total)
            body, body_total = cstr(vals), s16(emu.read(total, 2))
            emu.call("CODE 2 @16600", labels, vals)
            dmg = cstr(vals)
            emu.call("CODE 2 @16860", labels, vals, body_total, c["accuracy"])
            score = cstr(vals)
            got = {"body": body, "damage": dmg, "score": score}
            n += 1
            if got != want:
                bad += 1
                if bad <= 3:
                    print(f"  BAD {c}\n    code  {got}\n    model {want}")
        print(f"  {n} players (kills, damage, points, treasure, clock, escape, survival, accuracy); {bad} differ")
        ok = bad == 0
    finally:
        emu.write(site, saved)
    return ok


# ---------------------------------------------------------------- exported reference data
def check_reference_export(emu: PidEmulator) -> bool:
    """reference/port/*.json from tools/export_reference.py: a sample of each file replayed through the game's code."""
    import json
    from mac_containers import resources_of_type
    folder = ROOT / "reference/port"
    if not (folder / "creature_paths.json").exists():
        print("  reference/port/ is empty: run tools/export_reference.py first (nothing to check)")
        return True
    load = (lambda n: json.loads((folder / f"{n}.json").read_text(encoding="utf-8"))["cases"])
    maps = (ROOT / "data/hfs/Pathways_1995/Maps").read_bytes()
    dpin = resources_of_type(ROOT / "data/hfs/Pathways_1995/Pathways Into Darkness.rsrc", b"dpin")[128]
    rng = random.Random(1)
    player = new_player(emu)
    reset_player(emu, player)
    world_addr, level_addr, cells = emu.alloc(9112), emu.alloc(16834), emu.alloc(8)
    emu.write(WORLD_PTR, world_addr.to_bytes(4, "big"))
    emu.write(LEVEL_PTR, level_addr.to_bytes(4, "big"))
    bad = {}

    def world_of(L, doors):
        w = bytearray(dpin[2876 + L * 9112: 2876 + (L + 1) * 9112])
        for i in range(15):
            w[0x39C + 4 * i:0x3A0 + 4 * i] = w16(doors[2 * i]) + w16(doors[2 * i + 1])
        return w

    # Creature routes (JT 16).
    emu.call("JT 14")
    for c in rng.sample(load("creature_paths"), 60):
        w = world_of(c["level"], c["doors"])
        rows = list(range(min(_s16(w, 0), 12)))
        for r in rows:
            obj = _s16(w, 8 + r * 8)
            x, y = c["creatureCells"][2 * r], c["creatureCells"][2 * r + 1]
            w[0x3D8 + obj * 16:0x3D8 + obj * 16 + 8] = (x * 1024 + 512).to_bytes(4, "big") + (y * 1024 + 512).to_bytes(4, "big")
        emu.write(level_addr, maps[c["level"] * 16834:(c["level"] + 1) * 16834])
        emu.write(world_addr, bytes(w))
        emu.write(player + 0x216, w16(len(rows)))
        for i, r in enumerate(rows):
            emu.write(player + 0x218 + i * 16, w16(r) + b"\x00" * 14)
        emu.call("JT 15")
        emu.write(cells, w16(c["fromX"]) + w16(c["fromY"]) + w16(c["toX"]) + w16(c["toY"]))
        idx = s16(emu.call("JT 16", cells, cells + 4)["d0"].to_bytes(4, "big")[2:])
        got = None if idx == -1 else list(emu.read(emu.u32(PATHS_PTR) + idx * 32 + 4,
                                                   s16(emu.read(emu.u32(PATHS_PTR) + idx * 32 + 2, 2))))
        bad["creature_paths"] = bad.get("creature_paths", 0) + (got != (c["route"] if c["routed"] else None))

    # Seen-map flood (CODE 7 @10116).
    reset_player(emu, player)
    for c in rng.sample(load("automap_flood"), 60):
        w = world_of(c["level"], c["doors"])
        emu.write(level_addr, maps[c["level"] * 16834:(c["level"] + 1) * 16834])
        emu.write(world_addr, bytes(w))
        emu.write(player + 0x5E, w16(c["facing"]))
        emu.write(player + 0x132, bytes([c["light"] == 7]))
        emu.write(player + 0x135, bytes([c["light"] == 5]))
        emu.write(world_addr + 0x2318, bytes(128))
        emu.write(cells, w16(c["cellX"]) + w16(c["cellY"]))
        emu.call("CODE 7 @10116", cells)
        raw = emu.read(world_addr + 0x2318, 128)
        got = sorted(x + 32 * y for y in range(32) for x in range(32) if raw[y * 4 + (x >> 3)] >> (x & 7) & 1)
        bad["automap_flood"] = bad.get("automap_flood", 0) + (got != c["seen"])

    # Magazine pick (JT 225).
    for c in rng.sample(load("autoload"), 60):
        reset_player(emu, player)
        emu.write(player + 0x33A, w16(c["root"]))
        emu.write(player + 0x33C, b"".join(w16(v) for v in c["records"]))
        got = s16(emu.call("JT 225", player + 0x33C + 8 * c["weapon"])["d0"].to_bytes(4, "big")[2:])
        bad["autoload"] = bad.get("autoload", 0) + (got != c["pick"])

    # Mouse steering (CODE 1 @1618).
    table = A5 - 0x1B98
    old = emu.read(table, 26 * 6), emu.read(A5 - 0x1B9C, 4), emu.read(A5 - 0x1586, 4)
    prefs, win, keymap = emu.alloc(0x60), emu.alloc(0x20), emu.alloc(16)
    for k in range(26):
        emu.write(table + 6 * k, w16(min(k, 15)) + b"\0\0\0" + bytes([1 if k < 16 else 0]))
    emu.write(A5 - 0x1B9C, prefs.to_bytes(4, "big"))
    emu.write(A5 - 0x1586, win.to_bytes(4, "big"))
    for c in rng.sample(load("mouse_steering"), 300):
        emu.write(win + 0x10, w16(0) + w16(0) + w16(c["height"]) + w16(c["width"]))
        emu.write(prefs + 0x46, w16(c["y"]) + w16(c["x"]))
        emu.write(keymap, b"\0" * 16)
        emu.call("CODE 1 @1618", keymap)
        got = sum(b for k, b in ((2, 1), (3, 2), (4, 4), (5, 8)) if emu.read(keymap + k, 1)[0])
        bad["mouse_steering"] = bad.get("mouse_steering", 0) + (got != c["keys"])
    emu.write(table, old[0])
    emu.write(A5 - 0x1B9C, old[1])
    emu.write(A5 - 0x1586, old[2])

    # Step clip (CODE 7 @11560), as check_player_step sets it up, on all 25 levels.
    if (folder / "player_step.json").exists():
        code7 = (ROOT / "reference/docs/code/CODE_07.bin").read_bytes()
        panel = code_addr(7, 4214)
        saved_panel = emu.read(panel, 74)
        emu.write(panel, code7[4214:4288])                 # creature_hit stubs it; run the real one
        old_ptr, new_ptr = emu.alloc(8), emu.alloc(8)
        reset_player(emu, player)
        try:
            for c in rng.sample(load("player_step"), 300):
                wb = bytearray(9112)
                for i in range(15):
                    wb[0x39C + 4 * i:0x3A0 + 4 * i] = w16(c["doors"][2 * i]) + w16(c["doors"][2 * i + 1])
                sx, sy = c["sentinelX"], c["sentinelY"]
                if sx >= 0:                                # one active Sentinel (type 11), state 1
                    wb[0:2] = w16(1)
                    wb[2:10] = w16(11) + w16(100) + w16(0) + w16(0)
                    wb[0x3D8:0x3E0] = (sx * 1024 + 512).to_bytes(4, "big") + (sy * 1024 + 512).to_bytes(4, "big")
                emu.write(player + 0x216, w16(1 if sx >= 0 else 0))
                emu.write(player + 0x218, w16(0) + b"\x01\x00" + b"\x00" * 12)
                emu.write(level_addr, maps[c["level"] * 16834:(c["level"] + 1) * 16834])
                emu.write(world_addr, bytes(wb))
                emu.write(player + 0x18A, b"\x00" * 8)
                emu.write(old_ptr, c["oldX"].to_bytes(4, "big") + c["oldY"].to_bytes(4, "big"))
                emu.write(new_ptr, c["newX"].to_bytes(4, "big") + c["newY"].to_bytes(4, "big"))
                emu.call("CODE 7 @11560", old_ptr, new_ptr)
                got = (s32(emu.u32(new_ptr)), s32(emu.u32(new_ptr + 4)))
                shown = s16(emu.read(player + 0x190, 2)) == 6
                side = s16(emu.read(player + 0x18E, 2)) if shown else -1
                want = ((c["outX"], c["outY"]), c["shieldPanel"], c["panelSide"])
                bad["player_step"] = bad.get("player_step", 0) + ((got, shown, side) != want)
        finally:
            emu.write(panel, saved_panel)
            emu.write(player + 0x216, w16(0))

    # Creature revert (CODE 7 @3242).
    if (folder / "creature_revert.json").exists():
        a, b = emu.alloc(8), emu.alloc(8)
        try:
            for c in rng.sample(load("creature_revert"), 300):
                pts = list(zip(c["creatures"][0::2], c["creatures"][1::2]))
                got = run_revert(emu, player, world_addr, a, b, (c["oldX"], c["oldY"]), (c["newX"], c["newY"]), pts)
                out = (c["oldX"], c["oldY"]) if got else (c["newX"], c["newY"])
                bad["creature_revert"] = bad.get("creature_revert", 0) + ((got, out) != (c["reverted"], (c["outX"], c["outY"])))
        finally:
            emu.write(player + 0x216, w16(0))

    ok = True
    for name, n in bad.items():
        ok &= n == 0
        print(f"  {'ok ' if n == 0 else 'BAD'} {name}.json: sample replayed through the game's code, {n} differ")
    print("  the other files come from models the other checks match against the code")
    return ok


# ---------------------------------------------------------------- the leftovers (helper index)
APP_RSRC = ROOT / "data/hfs/Pathways_1995/Pathways Into Darkness.rsrc"


def check_integrity_checksum(emu: PidEmulator) -> bool:
    """CODE 1 @5866 / @6000: CODE 2 fails its own checksum (scri 156) as shipped, and passes with beq.w back at @4292."""
    from mac_containers import resources_of_type
    code2 = (ROOT / "reference/docs/code/CODE_02.bin").read_bytes()
    ref = emu.alloc(resources_of_type(APP_RSRC, b"scri")[156])
    ok = code2[4292:4294] == b"\x60\x00"
    print(f"  {'ok ' if ok else 'BAD'} CODE 2 @4292 holds {code2[4292:4294].hex(' ')} (bra.w)")

    def summed(data: bytes, per_tick: bool = False) -> tuple[int, int]:
        buf, ctx = emu.alloc(data), emu.alloc(14)          # kind +4 = 0, sum +6 = 0
        if per_tick:                                       # as the VBL does: one word per call (@690)
            for i in range(len(data) // 2):
                emu.call("CODE 1 @5866", ctx, buf + 2 * i, 2)
        else:
            emu.call("CODE 1 @5866", ctx, buf, len(data))
        return int.from_bytes(emu.read(ctx + 6, 2), "big"), emu.call("CODE 1 @6000", ctx, ref)["d0"] & 0xFF

    head = code2[:1024]
    tick, block = summed(head, True)[0], summed(head)[0]
    good = tick == block == sum(int.from_bytes(head[i:i + 2], "big") for i in range(0, 1024, 2)) & 0xFFFF
    ok &= good
    print(f"  {'ok ' if good else 'BAD'} one word per tick sums the same as one call: ${tick:04X} over 512 words")
    restored = code2[:4292] + b"\x67\x00" + code2[4294:]
    for label, data, want_sum, want_eq in [("as shipped", code2, 0x38C9, 0),
                                           ("with beq.w at @4292", restored, 0x3FC9, 1)]:
        s, eq = summed(data)
        good = s == want_sum and eq == want_eq
        ok &= good
        print(f"  {'ok ' if good else 'BAD'} {label:20s} sum ${s:04X}; matches scri 156: {'yes' if eq else 'no'}")
    return ok


def step_clip_model(blocks, side_blocks, old: tuple[int, int], new: tuple[int, int]) -> tuple[int, int]:
    """CODE 7 @11560 as FORMAT **Blocked cells** describes it."""
    ocx, ocy, ncx, ncy = old[0] >> 10, old[1] >> 10, new[0] >> 10, new[1] >> 10
    if not blocks(ncx, ncy):
        return new
    bx = by = False
    if ncx == ocx:
        by = True
    elif ncy == ocy:
        bx = True
    elif not side_blocks(ocx, ncy):
        bx = True
    else:
        by = True
        bx = side_blocks(ncx, ocy)
    x, y = new
    if bx:
        x = (old[0] & ~0x3FF) | (0 if ncx < ocx else 0x3FF)
    if by:
        y = (old[1] & ~0x3FF) | (0 if ncy < ocy else 0x3FF)
    return x, y


def octile(a, b) -> int:
    """JT 151 (CODE 4 @1362): min + (max >> 1) of |dx| and |dy|."""
    dx, dy = abs(a[0] - b[0]), abs(a[1] - b[1])
    return min(dx, dy) + (max(dx, dy) >> 1)


def revert_model(old, new, points) -> bool:
    """CODE 7 @3242: undo the step when, for any active creature, the new point is < 340 away and nearer."""
    return any(octile(new, p) < 0x154 and octile(old, p) > octile(new, p) for p in points)


def revert_cases(rng: random.Random, n: int) -> list:
    """(old, new, creature points) with every boundary of the rule hit often: 339 / 340, and old = new distance."""
    out = []
    while len(out) < n:
        old = (rng.randrange(1024, 31 * 1024), rng.randrange(1024, 31 * 1024))
        k = rng.randrange(6)
        if k == 0:                                         # a walking or running step, creatures near it
            ang = rng.random() * 2 * math.pi
            run = rng.randrange(2, 15) * rng.choice([17, 34])
            new = (old[0] + round(run * math.cos(ang)), old[1] + round(run * math.sin(ang)))
            pts = [(new[0] + rng.randrange(-700, 701), new[1] + rng.randrange(-700, 701))
                   for _ in range(rng.randrange(1, 13))]
        elif k in (1, 2):                                  # one creature at 339 / 340 / 341 from the new point
            new = (old[0] + rng.randrange(-240, 241), old[1] + rng.randrange(-240, 241))
            d = rng.choice([338, 339, 340, 341])
            small = rng.randrange(0, d // 2 + 1) if k == 1 else 0
            big = 2 * (d - small) + rng.randrange(2)       # min + (max >> 1) = d
            if big < small:
                continue
            dx, dy = (big, small) if rng.random() < 0.5 else (small, big)
            p = (new[0] + rng.choice([-1, 1]) * dx, new[1] + rng.choice([-1, 1]) * dy)
            pts = [p] + [(rng.randrange(1024, 31 * 1024), rng.randrange(1024, 31 * 1024))
                         for _ in range(rng.randrange(0, 4))]
        elif k == 3:                                       # old and new mirrored about the creature: equal distance
            p = (old[0] + rng.randrange(-200, 201), old[1] + rng.randrange(-200, 201))
            new = (2 * p[0] - old[0], old[1]) if rng.random() < 0.5 else (old[0], 2 * p[1] - old[1])
            pts = [p]
        else:                                              # anything, up to 12 creatures
            new = (old[0] + rng.randrange(-400, 401), old[1] + rng.randrange(-400, 401))
            pts = [(old[0] + rng.randrange(-900, 901), old[1] + rng.randrange(-900, 901))
                   for _ in range(rng.randrange(0, 13))]
        out.append((old, new, pts))
    return out


def run_revert(emu: PidEmulator, player: int, world: int, old_ptr: int, new_ptr: int, old, new, pts) -> bool:
    """Call CODE 7 @3242 with one active slot per point; True when it undoes the step (returns 0)."""
    wb = bytearray(0x3D8 + 16 * 12)
    wb[0:2] = w16(len(pts))
    for r, (x, y) in enumerate(pts):                       # t0 record r -> object r at the point
        wb[2 + 8 * r:10 + 8 * r] = w16(3) + w16(100) + w16(0) + w16(r)
        wb[0x3D8 + 16 * r:0x3E0 + 16 * r] = (x & 0xFFFFFFFF).to_bytes(4, "big") + (y & 0xFFFFFFFF).to_bytes(4, "big")
    emu.write(world, bytes(wb))
    emu.write(player + 0x216, w16(len(pts)))
    for i in range(len(pts)):
        emu.write(player + 0x218 + 16 * i, w16(i) + b"\x80\xff" + b"\x00" * 12)
    emu.write(old_ptr, (old[0] & 0xFFFFFFFF).to_bytes(4, "big") + (old[1] & 0xFFFFFFFF).to_bytes(4, "big"))
    emu.write(new_ptr, (new[0] & 0xFFFFFFFF).to_bytes(4, "big") + (new[1] & 0xFFFFFFFF).to_bytes(4, "big"))
    return emu.call("CODE 7 @3242", old_ptr, new_ptr)["d0"] & 0xFFFF == 0


def check_door_500(emu: PidEmulator) -> bool:
    """CODE 7 @11914 / @3242: the revert rule, and the September door-500 block was the revert, not the door."""
    maps = (ROOT / "data/hfs/Pathways_1995/Maps").read_bytes()
    raw = (ROOT / "reference/saves/Saved Games").read_bytes()
    # door-500.sav: Saved Games record 0 (live world block 25), door 0 at (21,6) set to command 0 and a
    # position, the player at (20,6), $5200 / $1A00. Record 0 has the flashlight on: light 5.
    l32 = lambda v: (v & 0xFFFFFFFF).to_bytes(4, "big")                # noqa: E731
    old = {a: emu.read(a, 4) for a in (LEVEL_PTR, WORLD_PTR, A5 - 0x1A8E, A5 - 0x1A92, A5 - 0x175E, A5 - 0x175A)}
    level, world = emu.alloc(16834), emu.alloc(9112)
    emu.write(LEVEL_PTR, l32(level))
    emu.write(WORLD_PTR, l32(world))
    p = new_player(emu)
    cos_t = emu.alloc(b"".join(w16(round(1024 * math.cos(2 * math.pi * i / 512))) for i in range(512)))
    sin_t = emu.alloc(b"".join(w16(round(1024 * math.sin(2 * math.pi * i / 512))) for i in range(512)))
    emu.write(A5 - 0x1A8E, l32(cos_t))
    emu.write(A5 - 0x1A92, l32(sin_t))
    spans, ptrs = emu.alloc(60 * 200), emu.alloc(4 * 200)
    emu.write(A5 - 0x175E, l32(ptrs) + l32(spans))
    view, tri, pos, a, b = emu.alloc(0x60), emu.alloc(24), emu.alloc(8), emu.alloc(8), emu.alloc(8)
    GHOUL = 88                                                            # t0 19, type 3, at (23072, 6829) in (22,6)

    def load(door_pos, y):
        emu.write(level, maps[:16834])
        wb = bytearray(raw[30540 + 25 * 9112:30540 + 26 * 9112])
        wb[0x39C:0x3A0] = w16(0) + w16(door_pos)
        emu.write(world, bytes(wb))
        rec = bytearray(raw[0x6F4:0x6F4 + 2876])
        rec[0x56:0x5E] = l32(0x5200) + l32(y)
        rec[0x5E:0x60] = w16(0)                                           # facing the door (0 = east)
        emu.write(p, bytes(rec))

    def wake():                                                           # one frame's cell walk (JT 194 / 195)
        x, y = s32(emu.u32(p + 0x56)), s32(emu.u32(p + 0x5A))
        W, H, light = 384, 288, 5
        f, vh = 5 * W // 8, 5 * H // 6
        v = bytearray(0x60)
        for o, val, n in [(0x08, W, 2), (0x0A, H, 2), (0x0C, -614, 4), (0x10, 409, 4), (0x14, light, 2),
                          (0x18, 1, 2), (0x1A, f, 2), (0x1C, vh, 2), (0x20, W // 2, 2), (0x22, H // 2, 2),
                          (0x24, vh * -614, 4), (0x28, vh * 409, 4), (0x30, 1280, 4), (0x40, x, 4), (0x44, y, 4)]:
            v[o:o + n] = (val & ((1 << (8 * n)) - 1)).to_bytes(n, "big")
        emu.write(view, bytes(v))
        emu.write(pos, l32(x) + l32(y))
        emu.write(A5 - 0x1756, w16(0))
        emu.call("JT 194", tri, pos, int(light * 1024 / math.cos(math.atan(0.8)) + 0.5),
                 int(512 * math.atan(0.8) / (2 * math.pi) + 1), 0)
        emu.call("JT 195", tri, view)
        wb = emu.read(world, 9112)
        return [_s16(wb, 8 * _s16(emu.read(p + 0x218 + 16 * i, 2), 0) + 8) for i in range(_s16(emu.read(p + 0x216, 2), 0))]

    def walk():                                                           # 34 east a tick until a step is undone
        for _ in range(140):
            x, y = s32(emu.u32(p + 0x56)), s32(emu.u32(p + 0x5A))
            emu.write(a, l32(x) + l32(y))
            emu.write(b, l32(x + 34) + l32(y))
            emu.call("CODE 7 @11914", a, b)
            got = (s32(emu.u32(b)), s32(emu.u32(b + 4)))
            emu.write(p + 0x56, l32(got[0]) + l32(got[1]))
            if got[0] == x or got[0] >> 10 >= 24:
                return got
        return got

    ok = True
    try:
        # The rule itself, against the model (the port's creature_revert.json comes from it).
        cases = revert_cases(random.Random(3242), 2000)
        a, b = emu.alloc(8), emu.alloc(8)
        differ = sum(run_revert(emu, p, world, a, b, *c) != revert_model(*c) for c in cases)
        undone = sum(revert_model(*c) for c in cases)
        good = differ == 0
        ok &= good
        print(f"  {'ok ' if good else 'BAD'} @3242 on {len(cases)} steps ({undone} undone; 339 / 340 and equal "
              f"distances among them): {differ} differ from the model")
        emu.write(p + 0x216, w16(0))
        rows = []
        for door_pos in (0, 200, 350, 500, 512, 513):                     # nobody active: the save as loaded
            load(door_pos, 0x1A00)
            rows.append((door_pos, walk()))
        want = [(d, (24596, 6656)) for d in (0, 200, 350, 500, 512)] + [(513, (21503, 6656))]
        good = rows == want
        ok &= good
        print(f"  {'ok ' if good else 'BAD'} nobody awake: door at 0, 200, 350, 500, 512 the player walks through to "
              f"{rows[0][1]}; at 513 the door stops it at x {rows[-1][1][0]} (JT 161)")
        for yo, want_stop in ((512, (22726, 6656)), (614, (22522, 6758))):
            stops = set()
            for door_pos in (0, 500, 512):
                load(door_pos, 6 * 1024 + yo)
                woken = wake()
                stops.add(walk())
            stop = stops.pop() if len(stops) == 1 else None
            gx, gy = s32(emu.u32(world + 0x3D8 + 16 * GHOUL)), s32(emu.u32(world + 0x3DC + 16 * GHOUL))
            nxt = (stop[0] + 34, stop[1]) if stop else None
            d = lambda q: min(abs(q[0] - gx), abs(q[1] - gy)) + (max(abs(q[0] - gx), abs(q[1] - gy)) >> 1)  # noqa: E731
            good = stop == want_stop and GHOUL in woken and d(nxt) < 0x154 and d(nxt) < d(stop)
            ok &= good
            where = "inside the door cell" if stop and stop[0] >> 10 == 21 else "just past the door cell"
            print(f"  {'ok ' if good else 'BAD'} the view wakes {len(woken)} (the Ghoul in (22,6) among them); on y "
                  f"offset {yo} the player stops at {stop}, {where}, with the door at 0, 500 or 512 alike: the next "
                  f"step is {d(nxt) if nxt else '?'} from the Ghoul (JT 151, < 340 and closer)")
    finally:
        for addr, v in old.items():
            emu.write(addr, v)
    return ok


def check_player_step(emu: PidEmulator) -> bool:
    """CODE 7 @11560 and @3768: doors, pillars and Sentinels stop a step at the cell edge, and the player slides."""
    maps = (ROOT / "data/hfs/Pathways_1995/Maps").read_bytes()
    code7 = (ROOT / "reference/docs/code/CODE_07.bin").read_bytes()
    panel = code_addr(7, 4214)
    saved_panel = emu.read(panel, 74)
    emu.write(panel, code7[4214:4288])                     # creature_hit stubs it; run the real one
    p = new_player(emu)
    reset_player(emu, p)
    world, level = emu.alloc(0x2398), emu.alloc(16834)
    emu.write(WORLD_PTR, world.to_bytes(4, "big"))
    emu.write(LEVEL_PTR, level.to_bytes(4, "big"))
    old_ptr, new_ptr = emu.alloc(8), emu.alloc(8)
    rng = random.Random(11560)
    ok = True
    try:
        for L in (0, 7, 16):
            lv = maps[L * 16834:(L + 1) * 16834]
            emu.write(level, lv)
            wb = bytearray(0x2398)
            for i in range(15):                            # door list: 15 x (command, position)
                wb[0x39C + 4 * i:0x3A0 + 4 * i] = w16(rng.choice([0, 0, 2])) + w16(rng.choice([0, 512, 513, 1024]))
            cells = [(x, y) for y in range(1, 31) for x in range(1, 31)]
            sentinel = None
            spots = [c for c in cells if _sector(lv, *c)[0] == 4 and 0x88 <= _sector(lv, *c)[1] <= 0x8B]
            if spots:                                      # one active Sentinel (type 11) on a shield cell
                sentinel = spots[0]
                wb[0:2] = w16(1)
                wb[2:10] = w16(11) + w16(100) + w16(0) + w16(0)
                wb[0x3D8:0x3E0] = (sentinel[0] * 1024 + 512).to_bytes(4, "big") + (sentinel[1] * 1024 + 512).to_bytes(4, "big")
                emu.write(p + 0x216, w16(1))
                emu.write(p + 0x218, w16(0) + b"\x01\x00" + b"\x00" * 12)
            else:
                emu.write(p + 0x216, w16(0))
            emu.write(world, bytes(wb))

            def door_blocks(x, y):                         # JT 161
                kind, ta = _sector(lv, x, y)
                if kind == 7:
                    return True
                if kind == 2:                              # read where JT 161 reads, past the list too
                    cmd, pos = _s16(wb, 0x39C + 4 * ta), _s16(wb, 0x39E + 4 * ta)
                    return pos > 512 or cmd == 2
                return False

            def blocks(x, y):
                return door_blocks(x, y) or (x, y) == sentinel

            starts = [c for c in cells if _sector(lv, *c)[0] not in (0, 7)]
            targets = [c for c in cells if blocks(*c)]
            bad = n = n_blocked = n_panel = 0
            for k in range(1500):
                if k % 3 == 0 and targets:                 # aim at a blocking cell from beside it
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
                emu.write(p + 0x18A, b"\x00" * 8)
                if sentinel:                               # a fresh Sentinel each time (state 1)
                    emu.write(p + 0x218, w16(0) + b"\x01\x00" + b"\x00" * 12)
                emu.write(old_ptr, old[0].to_bytes(4, "big") + old[1].to_bytes(4, "big"))
                emu.write(new_ptr, new[0].to_bytes(4, "big") + new[1].to_bytes(4, "big"))
                emu.call("CODE 7 @11560", old_ptr, new_ptr)
                got = (s32(emu.u32(new_ptr)), s32(emu.u32(new_ptr + 4)))
                want = step_clip_model(blocks, door_blocks, old, new)
                n += 1
                n_blocked += got != new
                hit = (new[0] >> 10, new[1] >> 10) == sentinel
                if hit:
                    n_panel += 1
                    cell = emu.read(p + 0x18A, 4)
                    side, timer = s16(emu.read(p + 0x18E, 2)), s16(emu.read(p + 0x190, 2))
                    if cell != w16(sentinel[0]) + w16(sentinel[1]) or timer != 6 \
                            or side != _sector(lv, *sentinel)[1] - 0x88:
                        want = None                        # the shield panel did not show
                if got != want:
                    bad += 1
                    if bad <= 3:
                        print(f"  BAD L{L} {old} -> {new}: code {got}, model {want}")
            if sentinel:                                   # a second bump while it reacts to the first
                x, y = sentinel
                old, new = ((x - 1) * 1024 + 900, y * 1024 + 512), (x * 1024 + 100, y * 1024 + 512)
                emu.write(p + 0x218, w16(0) + b"\x01\x00" + b"\x00" * 12)
                seen = []
                for _ in range(2):
                    emu.write(p + 0x18A, b"\x00" * 8)
                    emu.write(old_ptr, old[0].to_bytes(4, "big") + old[1].to_bytes(4, "big"))
                    emu.write(new_ptr, new[0].to_bytes(4, "big") + new[1].to_bytes(4, "big"))
                    emu.call("CODE 7 @11560", old_ptr, new_ptr)
                    seen.append((s32(emu.u32(new_ptr)), s16(emu.read(p + 0x190, 2)), emu.read(p + 0x21A, 1)[0] & 0x3F))
                edge = (x - 1) * 1024 + 0x3FF
                good2 = seen == [(edge, 6, 3), (edge, 0, 3)]
                ok &= good2
                print(f"  {'ok ' if good2 else 'BAD'} bumping it twice: both stop at x {edge}; panel timer "
                      f"{seen[0][1]} then {seen[1][1]} (no new panel while it reacts, state 3)")
            good = bad == 0 and n > 500
            ok &= good
            extra = f", {n_panel} into the Sentinel at {sentinel} (shield panel shown)" if sentinel else ""
            print(f"  {'ok ' if good else 'BAD'} level {L:2d}: {n} steps, {n_blocked} stopped{extra}")
    finally:
        emu.write(panel, saved_panel)
        emu.write(p + 0x216, w16(0))
    return ok


def keys_model(pressed: set, table: list, facing: int, glance: int, running: bool):
    """CODE 1 @998 as FORMAT **Keys** describes it: (facing, glance, moves, fire, crystal)."""
    shift = strafe = False
    latch, done, moves, fire, crystal = 1, 0, [], False, False
    turn, side = (4, 24) if running else (2, 12)
    for code, action in table:
        if code not in pressed or action & done:
            continue
        done |= action
        if action in (2, 512, 4, 1024):
            left = action in (2, 512)
            strafe |= action in (512, 1024)
            if strafe:
                done |= 0x200 if left else 0x400
                moves.append((side, (facing + (-128 if left else 128)) & 511))
            elif shift:
                latch = 2 if left else 4
            else:
                facing = (facing + (-turn if left else turn)) & 511
        elif action == 8:
            shift, strafe = True, False
        elif action == 64:
            strafe = True
        elif action == 16:
            moves.append((34 if running else 17, facing))
        elif action == 32:
            moves.append((-24 if running else -12, facing))
        elif action == 128:
            fire = True
        elif action == 256:
            crystal = True
    if latch == 1 and glance:
        latch = 4 if glance < 0 else 2
    if latch == 2 and glance > -128:
        glance -= 8
    elif latch == 4 and glance < 128:
        glance += 8
    return facing, glance, moves, fire, crystal


# The key states check_keys runs (Mac key codes); tools/export_reference.py exports the same grid.
KEY_COMBOS = [set(), {0x7B}, {0x7C}, {0x7E}, {0x7D}, {0x38, 0x7B}, {0x38, 0x7C}, {0x37, 0x7B}, {0x37, 0x7C},
              {0x06}, {0x07}, {0x37, 0x06}, {0x37, 0x38, 0x7B}, {0x38}, {0x7E, 0x7B}, {0x37, 0x7E, 0x7C},
              {0x7B, 0x7C}, {0x38, 0x7B, 0x7C}, {0x06, 0x07}, {0x31}, {0x30}, {0x38, 0x7E}]
KEY_FACINGS = (0, 3, 130, 510)
KEY_GLANCES = (0, -8, 64, -128, 128, -120)


class VblModel:
    """CODE 1 @642: the mouse button and the waiting steps, which decide whether a tick reads the keys."""

    def __init__(self):
        self.steering = self.was_down = False
        self.waiting = 0

    def tick(self, mouse_mode: bool, down: bool, h: int, v: int, width: int, height: int, live: bool, turbo: bool) -> bool:
        if not (mouse_mode and down):
            self.steering = False
        elif not self.was_down:                            # only the first tick of a press looks at the pointer
            corner = width - 16 <= h and height - 16 <= v
            self.steering = 0 <= h < width and 0 <= v < height and not corner
        self.was_down = down
        if not live or down and not self.steering or self.waiting >= (7 if turbo else 14):
            return False
        self.waiting += 1
        return True


def check_keys(emu: PidEmulator) -> bool:
    """CODE 1 @998 and @642: turn keys turn, Shift makes them glance, Command (or Z / X) strafes, and the mouse adds keys."""
    table_addr = A5 - 0x1B98
    old_table, old_dev, old_run = emu.read(table_addr, 26 * 6), emu.read(A5 - 0x1B9C, 4), emu.read(A5 - 0x1BCE, 1)
    table = [(int.from_bytes(old_table[6 * k:6 * k + 2], "big"), int.from_bytes(old_table[6 * k + 2:6 * k + 4], "big"))
             for k in range(26)]                           # DATAINIT form: (Mac key code, action bit)
    move = code_addr(*emu.jt[145])
    saved_move = emu.read(move, 6)
    dev, pos, glance_p, facing_p = emu.alloc(0x60), emu.alloc(8), emu.alloc(2), emu.alloc(2)
    keymap = bytearray(16)
    moves = []

    def get_keys(word):                                    # GetKeys(VAR KeyMap): fill it, pop the pointer
        sp = emu.reg("SP")
        emu.write(emu.u32(sp), bytes(keymap))
        emu.set_reg("SP", sp + 4)

    def on_move(e):                                        # JT 145 (pos, speed, angle)
        moves.append((s32(e.arg(1)), s32(e.arg(2)) & 511))

    names = {0x37: "Cmd", 0x38: "Shift", 0x7E: "Up", 0x7D: "Down", 0x7B: "Left", 0x7C: "Right",
             0x06: "Z", 0x07: "X", 0x31: "Space", 0x30: "Tab"}
    ok, bad, n, old_handler = True, 0, 0, None
    try:
        for k, (code, action) in enumerate(table):         # runtime form: +0 byte index, +4 mask
            emu.write(table_addr + 6 * k, w16(code >> 3) + w16(action) + w16(1 << (code & 7)))
        emu.write(A5 - 0x1B9C, dev.to_bytes(4, "big"))
        emu.write(move, b"\x4E\xF9" + emu.hook(on_move).to_bytes(4, "big"))
        old_handler = emu.handlers.get(0xA976)
        emu.handlers[0xA976] = get_keys
        for running in (False, True):
            emu.write(A5 - 0x1BCE, bytes([running]))
            for combo in KEY_COMBOS:
                for facing in KEY_FACINGS:
                    for glance in KEY_GLANCES:
                        keymap[:] = bytes(16)
                        for code in combo:
                            keymap[code >> 3] |= 1 << (code & 7)
                        emu.write(dev, bytes(0x60))
                        emu.write(facing_p, w16(facing))
                        emu.write(glance_p, w16(glance))
                        moves.clear()
                        emu.call("CODE 1 @998", pos, glance_p, facing_p)
                        got = (s16(emu.read(facing_p, 2)) & 511, s16(emu.read(glance_p, 2)), list(moves),
                               bool(emu.read(dev + 0x22, 1)[0]), bool(emu.read(dev + 0x23, 1)[0]))
                        want = keys_model(combo, table, facing, glance, running)
                        n += 1
                        if got != want:
                            bad += 1
                            if bad <= 3:
                                print(f"  BAD {'+'.join(names[c] for c in sorted(combo))} run={running} "
                                      f"facing {facing} glance {glance}: code {got}, model {want}")
        for label, combo in [("Shift+Left", {0x38, 0x7B}), ("Cmd+Left", {0x37, 0x7B}), ("Z", {0x06})]:
            print(f"  {label:10s} at facing 0, glance 0, walking: {keys_model(combo, table, 0, 0, False)[:3]}")
        print(f"  {n} key states (keys x running x facing x glance); {bad} differ from the model")
        ok = bad == 0

        # the timer task itself, with the mouse: a press that starts in the view holds arrow keys until it ends
        rng, model, wrong, n, steered, held = random.Random(642), VblModel(), [], 0, 0, 0
        arrows = dict(zip(("forward", "back", "left", "right"), (table[k][0] for k in (2, 3, 4, 5))))
        win, mouse, h, v = emu.alloc(0x20), {"down": False}, 0, 0

        def button(word):                                  # Button(): a Boolean in the caller's slot
            emu.write(emu.reg("SP"), bytes([mouse["down"], 0]))

        def pt_in_rect(word):                              # PtInRect(pt, VAR r): Boolean; the right and bottom edges are out
            sp = emu.reg("SP")
            (top, left, bottom, right), r = [s16(emu.read(emu.u32(sp) + 2 * k, 2)) for k in range(4)], emu.read(sp + 4, 4)
            emu.write(sp + 8, bytes([left <= _s16(r, 2) < right and top <= _s16(r, 0) < bottom, 0]))
            emu.set_reg("SP", sp + 8)

        traps = {w: emu.handlers.get(w) for w in (0xA974, 0xA8AD)}
        emu.handlers[0xA974], emu.handlers[0xA8AD] = button, pt_in_rect
        with Patched(emu) as pt:
            pt.keep(A5 - 0x1586, 4)
            emu.write(A5 - 0x1586, win.to_bytes(4, "big"))
            pt.hook("CODE 1 @5866")                        # the running checksum of CODE 2, under integrity_checksum
            pt.hook("CODE 1 @5800")
            emu.write(dev, bytes(0x60))
            emu.write(dev + 0x10, A5.to_bytes(4, "big"))
            for at in (0x24, 0x28):
                emu.write(dev + at, emu.alloc(emu.alloc(16).to_bytes(4, "big")).to_bytes(4, "big"))
            for _ in range(6000):
                if not n % 500:
                    width, height = rng.choice([(384, 288), (272, 204)])
                    emu.write(win + 0x10, w16(0) + w16(0) + w16(height) + w16(width))
                if rng.random() < 0.15:
                    mouse["down"] = not mouse["down"]
                if rng.random() < 0.3:
                    h, v = rng.choice([(rng.randrange(-20, width + 20), rng.randrange(-20, height + 20)),
                                       (width - 16 + rng.randrange(-2, 3), height - 16 + rng.randrange(-2, 3)),
                                       (rng.choice((0, -1, width - 1, width)), rng.choice((0, -1, height - 17, height)))])
                if rng.random() < 0.3:                     # JT 8 has taken the steps
                    model.waiting = 0
                    emu.write(dev + 0x20, w16(0))
                live, turbo, mode = rng.random() < 0.95, rng.random() < 0.3, rng.random() < 0.95
                combo, facing, glance = rng.choice(KEY_COMBOS), rng.choice(KEY_FACINGS), rng.choice(KEY_GLANCES)
                keymap[:] = bytes(16)
                for code in combo:
                    keymap[code >> 3] |= 1 << (code & 7)
                emu.write(A5 - 0x1BCE, bytes([turbo]))
                emu.write(dev + 0x0E, bytes([live]))
                emu.write(dev + 0x1C, w16(glance) + w16(facing))
                emu.write(dev + 0x22, b"\0\0")
                emu.write(dev + 0x42, bytes([mode]))
                emu.write(dev + 0x46, w16(v) + w16(h))
                moves.clear()
                emu.set_reg("A0", dev)
                emu.call("CODE 1 @642")
                want, n = (facing, glance, [], False, False), n + 1
                if model.tick(mode, mouse["down"], h, v, width, height, live, turbo):
                    add = {arrows[k] for k in mouse_keys_model(h, v, width, height)} if model.steering else set()
                    steered += bool(add - combo)
                    want = keys_model(combo | add, table, facing, glance, turbo)
                else:
                    held += 1
                want += (model.steering, model.was_down, model.waiting)
                got = (s16(emu.read(dev + 0x1E, 2)) & 511, s16(emu.read(dev + 0x1C, 2)), list(moves), *(bool(emu.read(dev + k, 1)[0]) for k in (0x22, 0x23, 0x43, 0x45)),
                       s16(emu.read(dev + 0x20, 2)))
                if got != want:
                    wrong.append((sorted(names[c] for c in combo), mouse["down"], (h, v), got, want))
        for w, handler in traps.items():
            if handler is None:
                del emu.handlers[w]
            else:
                emu.handlers[w] = handler
        for row in wrong[:3]:
            print("  BAD", row)
        print(f"  {n} timer ticks with the mouse: {steered} moved by it, {held} that read no keys; {len(wrong)} differ from the model")
        ok &= not wrong
    finally:
        emu.write(table_addr, old_table)
        emu.write(A5 - 0x1B9C, old_dev)
        emu.write(A5 - 0x1BCE, old_run)
        emu.write(move, saved_move)
        if old_handler is None:
            emu.handlers.pop(0xA976, None)
        else:
            emu.handlers[0xA976] = old_handler
    return ok


def check_helpers(emu: PidEmulator) -> bool:
    """Small exact helpers: max HP from points, level clut, prefs checksum, save offsets, file errors, crystals."""
    p = new_player(emu)
    reset_player(emu, p)
    ok = True

    def report(good, text):
        nonlocal ok
        ok &= good
        print(f"  {'ok ' if good else 'BAD'} {text}")

    bad = 0                                                # CODE 6 @8580
    for points in range(0, 46):
        for prior in (0, 60, 140, 260, 600):
            emu.write(p + 0x0A, w16(points))
            emu.write(p + 0x62, w16(prior))
            emu.call("CODE 6 @8580")
            bad += s16(emu.read(p + 0x62, 2)) != max(prior, 60 + 20 * (points // 4))
    report(bad == 0, "CODE 6 @8580: max HP = max(old, 60 + 20 x (points / 4)), 230 cases")

    clut = []                                              # CODE 4 @6294
    for level in range(25):
        emu.write(p + 0x54, w16(level))
        clut.append(129 + (emu.call("CODE 4 @6294")["d0"] & 0xFFFF))
    want = [129] * 6 + [130] + [131] * 3 + [133] * 3 + [132] + [134] * 2 + [130] * 8 + [135]
    report(clut == want, "CODE 4 @6294: clut by level " + " ".join(map(str, clut)))

    rng = random.Random(6062)                              # CODE 2 @6062 / @5996
    prefs = emu.alloc(0x60)
    old_prefs = emu.read(A5 - 0x1BC6, 4)
    emu.write(A5 - 0x1BC6, prefs.to_bytes(4, "big"))
    bad = 0
    for k in range(40):
        rec = bytearray(rng.randrange(256) for _ in range(0x52))
        total = sum(rec[4:0x52]) & 0xFFFF
        rec[2:4] = w16(total if k % 2 else total ^ 0x0101)
        emu.write(prefs, bytes(rec))
        bad += emu.call("CODE 2 @6062", prefs)["d0"] & 0xFFFF != total
        emu.call("CODE 2 @5996", prefs)
        bad += emu.read(prefs + 0x4A, 1)[0] != (rec[0x4A] if k % 2 else rec[0x4A] ^ 0xFF)
    emu.write(A5 - 0x1BC6, old_prefs)
    report(bad == 0, "CODE 2 @6062 / @5996: checksum = byte sum of +4..+$51; a wrong one inverts +$4A")

    good = all(emu.call("CODE 2 @10300", k)["d0"] == k * 2876 + 0x6F4 for k in range(10)) and \
        all(emu.call("CODE 2 @10328", i)["d0"] == i * 9112 + 30540 for i in range(40))
    report(good, "CODE 2 @10300 / @10328: player record k*2876 + $6F4, world block i*9112 + 30540")

    errs = {-61: 9, -46: 9, -45: 9, -44: 9, -34: 7, -33: 7, -43: 6, -39: 6, -36: 6, -35: 6, 0: 6}
    got = {e: emu.call("CODE 2 @10790", e)["d0"] & 0xFFFF for e in errs}
    report(got == errs, "CODE 2 @10790: locked or write-protected -> STR# 128[9], full -> [7], else [6]")

    weapons = emu.read(A5 - 0x810, 5 * 0x1E)
    slot = {s16(weapons[r * 0x1E:r * 0x1E + 2]): s16(weapons[r * 0x1E + 2:r * 0x1E + 4]) for r in range(5)}
    got = {i: emu.call("CODE 7 @18992", i)["d0"] & 0xFFFF for i in range(40, 70)}
    report(got == {i: slot.get(i, 4) for i in got},
           f"CODE 7 @18992: proficiency slot from the weapon table {slot}, 4 for any other id")

    table = emu.read(A5 - 0x870, 0x70)                     # crystals: 6 x 16 bytes, then the weapon table
    rec = [(s16(table[16 * r:16 * r + 2]), s16(table[16 * r + 6:16 * r + 8]), s16(table[16 * r + 8:16 * r + 10]),
            s16(table[16 * r + 10:16 * r + 12])) for r in range(6)]
    rnd_addr = code_addr(*emu.jt[150])
    saved_rnd = emu.read(rnd_addr, 6)
    roll = [0]
    emu.write(rnd_addr, b"\x4E\xF9" + emu.hook(lambda e: roll[0]).to_bytes(4, "big"))
    bad = 0
    try:
        for cid, base, spread, charge in rec:
            emu.write(p + 0x33C, w16(cid) + w16(0) + w16(-1) + w16(-1))
            emu.write(p + 0x192, w16(0))
            for r in ((0, 1, 7, 100, 4095, 0x7FFF, 0xFFFF) if spread > 0 else ()):
                roll[0] = r
                bad += s16(w16(emu.call("CODE 7 @17466")["d0"])) != base + r % spread
            bad += s16(w16(emu.call("CODE 7 @17820", cid)["d0"])) != charge
    finally:
        emu.write(rnd_addr, saved_rnd)
        emu.write(p + 0x192, w16(-1))
    report(bad == 0, "CODE 7 @17466 / @17820: crystal damage = base + random % range; full charge "
           + ", ".join(f"id {c}: {b}+r%{s}, {ch}" for c, b, s, ch in rec))
    return ok


# ---------------------------------------------------------------- gameplay rules read from the code, now run
class Patched:
    """Hook routines and put back original code for one check; everything is restored on exit."""

    def __init__(self, emu: PidEmulator):
        self.emu, self.saved = emu, []

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        for addr, data in reversed(self.saved):
            self.emu.write(addr, data)

    def keep(self, addr: int, n: int) -> None:
        self.saved.append((addr, self.emu.read(addr, n)))

    def hook(self, target, fn=lambda e: None) -> None:
        addr = self.emu.resolve(target)
        self.keep(addr, 6)
        self.emu.write(addr, b"\x4E\xF9" + self.emu.hook(fn).to_bytes(4, "big"))

    def original(self, seg: int, start: int, n: int) -> None:
        """The shipped bytes, where an earlier check may have left a stub."""
        code = (ROOT / f"reference/docs/code/CODE_{seg:02d}.bin").read_bytes()
        self.keep(code_addr(seg, start), n)
        self.emu.write(code_addr(seg, start), code[start:start + n])


def string_list(number: int) -> list[str]:
    from mac_containers import resources_of_type
    raw = resources_of_type(ROOT / "data/hfs/Pathways_1995/Pathways Into Darkness.rsrc", b"STR#")[number]
    out, at = [], 2
    for _ in range(_s16(raw, 0)):
        out.append(raw[at + 1:at + 1 + raw[at]].decode("mac_roman"))
        at += 1 + raw[at]
    return out


def check_pulse(emu: PidEmulator) -> bool:
    """CODE 7 @12696 / JT 249: the rest heal, the crystal charge and its rings, poison and the Alien Gemstone."""
    p = new_player(emu)
    rng, ok, sounds, flashes = random.Random(12696), True, [], []

    def report(good, text):
        nonlocal ok
        ok &= good
        print(f"  {'ok ' if good else 'BAD'} {text}")

    with Patched(emu) as pt:
        pt.keep(A5 - 0x8EA, 2)
        pt.original(6, 8632, 50)                           # heal_player, stubbed by cedar_timer
        for t in ("JT 105", "JT 107", "JT 108", "JT 113", "JT 238", "JT 23"):
            pt.hook(t)
        pt.hook("JT 95", lambda e: sounds.append(s32(e.arg(0))))
        pt.hook("JT 203", lambda e: flashes.append((s32(e.arg(0)), s32(e.arg(1)))))
        ticks = [1]
        pt.hook("JT 8", lambda e: ticks[0])
        for t in ("JT 9", "JT 10"):
            pt.hook(t, lambda e: 0)
        for off in (9982, 16404, 16002, 15230, 1188, 354, 3578, 14300):
            pt.hook(f"CODE 7 @{off}")

        # 1. Rest: JT 249 with no creature acting. A step heals a sixth of max HP, half that with the Red Cloak.
        bad = n = 0
        for top in [60 + 20 * k for k in range(12)] + [61, 62, 63, 65, 599, 600]:
            for hp in {1, top // 3, top // 2, top - 10, top - 1}:
                for cloak in (0, 1):
                    reset_player(emu, p)
                    emu.write(p + 0x60, w16(hp) + w16(top))
                    emu.write(p + 0x134, bytes([cloak]))
                    steps = 0
                    while True:
                        old = s16(emu.read(p + 0x60, 2))
                        done = emu.call("JT 249")["d0"] & 0xFF
                        steps += 1
                        sixth = (top + 3) // 6
                        want = min(top, old + (sixth // 2 if cloak else sixth))
                        n += 1
                        bad += s16(emu.read(p + 0x60, 2)) != want or bool(done) != (want == top and want != old)
                        if done or steps > 40:
                            break
                    bad += emu.u32(p + 6) != 25200 * steps
        report(bad == 0, f"rest: {n} steps heal (max HP + 3) / 6, half with the Red Cloak, 7 minutes each, "
                         f"and the rest ends at full health; {bad} differ")
        reset_player(emu, p)                               # a rest step adds no charge
        emu.write(p + 0x33C, w16(68) + w16(1) + w16(60) + w16(-1))
        emu.write(p + 0x192, w16(0) + w16(5))
        emu.write(p + 0x60, w16(100) + w16(600))
        emu.call("JT 249")
        report(s16(emu.read(p + 0x194, 2)) == 5, "rest: a step adds nothing to a readied crystal's charge")

        # 2. Crystal charge through the world tick (JT 248): ticks to fill, by ring.
        table = emu.read(A5 - 0x870, 6 * 16)
        fill, bad = {}, 0
        for r in range(6):
            cid, full = _s16(table, 16 * r), _s16(table, 16 * r + 10)
            for ruby, amethyst, cloak, potion in ((0, 0, 0, 0), (1, 0, 0, 0), (0, 1, 0, 0), (1, 1, 0, 0),
                                                  (0, 0, 1, 0), (0, 0, 0, 1)):
                for step in ((2,) if cloak or potion else (2, 3)):
                    reset_player(emu, p)
                    emu.write(p + 0x33C, w16(cid) + w16(1) + w16(full) + w16(-1))
                    emu.write(p + 0x192, w16(0) + w16(0))
                    emu.write(p + 0x134, bytes([cloak]))
                    emu.write(p + 0x136, bytes([ruby, amethyst]))
                    emu.write(p + 0x13A, w16(30000 if potion else 0))
                    ticks[0], charge, spent = step, 0, 0
                    while charge < full and spent < 5000:
                        emu.call("JT 248")
                        c = step >> 1 if amethyst else step
                        charge = min(full, charge + (c << 1 if ruby else c))
                        spent += step
                        got = s16(emu.read(p + 0x194, 2))
                        if got != charge:
                            bad += 1
                            break
                    if step == 2:
                        fill[(cid, ruby, amethyst, cloak, potion)] = spent
        names = string_list(2000)
        ids = [_s16(table, 16 * r) for r in range(6)]
        report(bad == 0 and all(
            abs(fill[(i, 1, 0, 0, 0)] * 2 - fill[(i, 0, 0, 0, 0)]) <= 4 and
            abs(fill[(i, 0, 1, 0, 0)] - fill[(i, 0, 0, 0, 0)] * 2) <= 4 and
            fill[(i, 1, 1, 0, 0)] == fill[(i, 0, 0, 1, 0)] == fill[(i, 0, 0, 0, 1)] == fill[(i, 0, 0, 0, 0)]
            for i in ids), "crystals, ticks to fill plain / Ruby / Amethyst (cloak and red potion as plain): "
               + ", ".join(f"{names[i]} {fill[(i, 0, 0, 0, 0)]}/{fill[(i, 1, 0, 0, 0)]}/{fill[(i, 0, 1, 0, 0)]}"
                           for i in ids) + f"; {bad} differ")

        # 3. Poison and the Alien Gemstone: 1 HP each time, silent, unshielded.
        for label, poison, gem, start in (("poison", 1, 0, 200), ("the Alien Gemstone", 0, 1, 200),
                                          ("both, from 60 HP", 1, 1, 60)):
            for shield in (0, 30000):
                reset_player(emu, p)
                hp, pt_left, gem_left, up, bad = start, 300 * poison, 10, shield, 0
                emu.write(p + 0x60, w16(hp) + w16(600))
                emu.write(p + 0x139, bytes([gem]))
                emu.write(p + 0x13E, w16(pt_left) + w16(shield))
                emu.write(A5 - 0x8EA, w16(gem_left))
                sounds.clear()
                flashes.clear()
                spent = 0
                while spent < 1800 and hp:
                    d = rng.randrange(1, 7)
                    spent += d
                    emu.call("CODE 7 @12696", d, 0)
                    if gem:
                        gem_left -= d
                        if gem_left <= 0:
                            hp, gem_left = hp - 1, 10
                    up = max(0, up - d)
                    if poison:
                        pt_left -= d
                        if pt_left <= 0:
                            hp, pt_left = max(0, hp - 1), 300
                    got = (s16(emu.read(p + 0x60, 2)), s16(emu.read(p + 0x13E, 2)), s16(emu.read(p + 0x140, 2)))
                    bad += got != (hp, pt_left, up)
                good = bad == 0 and set(sounds) == {-1} and flashes == ([(-1, 5)] if hp == 0 else [])
                report(good, f"{label}{', shield up' if shield else ''}: {start - hp} HP lost in {spent} ticks, no sound, "
                             f"{'only the death fade' if flashes else 'no flash'}; {bad} pulses differ")
    return ok


def check_damage_taken(emu: PidEmulator) -> bool:
    """CODE 6 @8682 (JT 237): HP, poison, sound and flash for every damage class, with and without the shield."""
    p = new_player(emu)
    calls, bad, n = [], 0, 0
    rows = [emu.read(A5 - 0x104A + 0x5C * t, 0x5C) for t in range(17)]
    names = string_list(2001)
    with Patched(emu) as pt:
        pt.hook("JT 107")
        pt.hook("JT 95", lambda e: calls.append(("sound", s32(e.arg(0)))))
        pt.hook("JT 203", lambda e: calls.append(("flash", s32(e.arg(0)), s32(e.arg(1)))))

        def hit(cls, amount, sound, cause, hp, shield):
            reset_player(emu, p)
            emu.write(p + 0x60, w16(hp) + w16(600))
            emu.write(p + 0x140, w16(shield))
            calls.clear()
            emu.call("JT 237", cls, amount, sound, cause)
            return (s16(emu.read(p + 0x60, 2)), s16(emu.read(p + 0x140, 2)), s16(emu.read(p + 0x13E, 2)),
                    s16(emu.read(p + 0x64, 2)), s32(emu.u32(p + 0xBA)), list(calls))

        def model(cls, amount, sound, cause, hp, shield):
            if hp == 0:
                return 0, shield, 0, 0, 0, []
            amount, kind, strength = amount or 1, DAMAGE_FLASH[cls], 5
            if shield and cls != -1:
                if sound != -1:
                    sound = 10610
                if cls != 1:
                    kind, strength = 4, 2
                left = _s16(w16(shield - amount * 60), 0)
                return hp, left, 0, 0, 0, [("sound", sound), ("flash", kind, strength)]
            left = max(0, hp - amount)
            flash = [("flash", kind, strength)] if cls != -1 or left == 0 else []
            return left, shield, 300 if cls == 4 else 0, cause, amount, [("sound", sound)] + flash

        for cls in (-1, 1, 2, 4, 8, 16, 32, 64):
            for amount in (0, 1, 7, 50, 600):
                for hp in (0, 1, 40, 600):
                    for shield in (0, 30, 1800, 3600):
                        for sound in (-1, 10000):
                            case = (cls, amount, sound, 7, hp, shield)
                            n += 1
                            bad += hit(*case) != model(*case)
        print(f"  {'ok ' if bad == 0 else 'BAD'} {n} hits (8 classes x amount x HP x shield x sound): {bad} differ")
        ok = bad == 0
        shakers = [names[t] for t in range(14) if _s16(rows[t], 0x34) == 1]
        bare, shielded = hit(1, 40, 10000, 7, 600, 0), hit(1, 40, 10000, 7, 600, 3600)
        good = shakers == ["Ghast"] and bare[0] == 560 and shielded[0] == 600 and shielded[5][1] == bare[5][1] == \
            ("flash", 7, 5)
        ok &= good
        print(f"  {'ok ' if good else 'BAD'} class 1 is {', '.join(shakers)} alone: 40 damage takes {600 - bare[0]} HP, "
              f"{600 - shielded[0]} with the Pale Violet shield up, and shakes the view both times")
    return ok


def check_draw_wake(emu: PidEmulator) -> bool:
    """CODE 5 @17190 / JT 242: a creature wakes when the walk reaches its cell, seen or not."""
    from mac_containers import resources_of_type
    maps = (ROOT / "data/hfs/Pathways_1995/Maps").read_bytes()
    dpin = resources_of_type(ROOT / "data/hfs/Pathways_1995/Pathways Into Darkness.rsrc", b"dpin")[128]
    level, world, p = emu.alloc(16834), emu.alloc(9112), new_player(emu)
    l32 = lambda v: (v & 0xFFFFFFFF).to_bytes(4, "big")                                  # noqa: E731
    cos_t = emu.alloc(b"".join(w16(round(1024 * math.cos(2 * math.pi * i / 512))) for i in range(512)))
    sin_t = emu.alloc(b"".join(w16(round(1024 * math.sin(2 * math.pi * i / 512))) for i in range(512)))
    spans, ptrs, view, tri, pos = emu.alloc(60 * 400), emu.alloc(1600), emu.alloc(0x60), emu.alloc(24), emu.alloc(8)
    half, rng, ok = int(512 * math.atan(0.8) / (2 * math.pi) + 1), random.Random(242), True
    with Patched(emu) as pt:
        for a, n in ((LEVEL_PTR, 4), (WORLD_PTR, 4), (A5 - 0x1A92, 8), (A5 - 0x175E, 8)):
            pt.keep(a, n)
        emu.write(LEVEL_PTR, l32(level))
        emu.write(WORLD_PTR, l32(world))
        emu.write(A5 - 0x1A8E, l32(cos_t))
        emu.write(A5 - 0x1A92, l32(sin_t))
        emu.write(A5 - 0x175E, l32(ptrs) + l32(spans))

        def look(eye, facing, light, mask):
            """One frame's walk: the objects now awake, the corners, and how many objects were masked out."""
            reset_player(emu, p)
            emu.write(p + 0x56, l32(eye[0]) + l32(eye[1]) + w16(facing))
            v = bytearray(0x60)
            for o, val, n in [(0x08, 384, 2), (0x0A, 288, 2), (0x0C, -614, 4), (0x10, 409, 4), (0x14, light, 2),
                              (0x18, mask, 2), (0x1A, 240, 2), (0x1C, 240, 2), (0x20, 192, 2), (0x22, 144, 2),
                              (0x24, 240 * -614, 4), (0x28, 240 * 409, 4), (0x30, 1280, 4), (0x40, eye[0], 4),
                              (0x44, eye[1], 4), (0x48, facing, 2)]:
                v[o:o + n] = (val & ((1 << (8 * n)) - 1)).to_bytes(n, "big")
            emu.write(view, bytes(v))
            emu.write(pos, l32(eye[0]) + l32(eye[1]))
            emu.write(A5 - 0x1756, w16(0))
            emu.call("JT 194", tri, pos, int(light * 1024 / math.cos(math.atan(0.8)) + 0.5), half, facing)
            corners = [(s32(emu.u32(tri + 8 * k)), s32(emu.u32(tri + 8 * k + 4))) for k in range(3)]
            emu.call("JT 195", tri, view)
            wb = emu.read(world, 9112)
            awake = {_s16(wb, 8 * _s16(emu.read(p + 0x218 + 16 * i, 2), 0) + 8)
                     for i in range(_s16(emu.read(p + 0x216, 2), 0))}
            heads = [emu.read(spans + 60 * k, 6) for k in range(_s16(emu.read(A5 - 0x1756, 2), 0))]
            return awake, corners, sum(_s16(h, 0) in (1, 2) and h[4:6] == b"\xFF\xFF" for h in heads)

        # 1. Every level as first entered: the creatures awake are exactly those in walked cells, for either mask.
        wake_near = emu.read(code_addr(7, 3578), 6)
        pt.hook("CODE 7 @3578")                            # the 2560 ring round each woken one, put back below
        views = bad = wrong_hidden = 0
        woken = {2: 0, 6: 0}                               # Phantasm, Invisible Wraith
        flags = {}                                         # (type, level) -> the view bits placed there
        for L in range(25):
            if L == 13:
                continue
            lv, wb = maps[L * 16834:(L + 1) * 16834], bytearray(dpin[2876 + L * 9112:2876 + (L + 1) * 9112])
            emu.write(level, lv)
            beasts = []
            for r in range(_s16(wb, 0)):
                kind, obj = _s16(wb, 2 + 8 * r), _s16(wb, 8 + 8 * r)
                at = 0x3D8 + 16 * obj
                beasts.append((kind, obj, int.from_bytes(wb[at:at + 4], "big"), int.from_bytes(wb[at + 4:at + 8], "big")))
                if kind in woken:
                    flags.setdefault((kind, L), set()).add(_s16(wb, at + 10) & 7)
            special = {b[1]: _s16(wb, 0x3D8 + 16 * b[1] + 10) & 7 for b in beasts if b[0] in woken}
            for obj in range(500):                         # everything else shows at any mask, so hidden = these
                if obj not in special and _s16(wb, 0x3D8 + 16 * obj + 14) != -2:
                    wb[0x3D8 + 16 * obj + 11] |= 7
            aims = [b for b in beasts if b[0] in woken] or beasts
            todo = (24 if special else 4) if beasts else 0
            for _ in range(2000):
                if not todo:
                    break
                _, _, bx, by = rng.choice(aims)
                eye = (bx + rng.randrange(-6000, 6001), by + rng.randrange(-6000, 6001))
                if not (0 < eye[0] < 32768 and 0 < eye[1] < 32768) or not can_stand(lv, *eye):
                    continue
                facing = round(math.atan2(by - eye[1], bx - eye[0]) * 256 / math.pi + rng.randrange(-30, 31)) % 512
                light = rng.choice((3, 5, 7))
                found = []
                masked = []
                for mask in (1, 2):
                    emu.write(world, bytes(wb))
                    awake, corners, hidden = look(eye, facing, light, mask)
                    found.append(awake)
                    masked.append(hidden)
                y_lo, y_hi, rows = view_rows_model(corners)
                cells = {c[1] for c in cell_walk_model(lv, (eye[0] >> 10, eye[1] >> 10), y_lo, y_hi, rows)
                         if c[0] == "cell"}
                want = {obj for _, obj, x, y in beasts if (x >> 10, y >> 10) in cells}
                if len(want) > 12:                         # the active list is full
                    continue
                a = 2 * math.pi * facing / 512
                depth = {b[1]: (b[2] - eye[0]) * math.cos(a) + (b[3] - eye[1]) * math.sin(a) for b in beasts}
                if any(abs(depth[o] - 51) < 8 for o in want):
                    continue                               # too near the near clip to call without the game's tables
                views += 1
                todo -= 1
                bad += found != [want, want]
                wrong_hidden += masked != [sum(not special[o] & m for o in want if o in special and depth[o] > 51)
                                           for m in (1, 2)]
                for kind, obj, *_ in beasts:
                    if kind in woken and obj in want:
                        woken[kind] += 1
        good = bad == 0 and min(woken.values()) > 0
        ok &= good
        print(f"  {'ok ' if good else 'BAD'} {views} views on the shipped levels, goggles off and on: the creatures awake are "
              f"exactly those in walked cells, {woken[6]} Invisible Wraiths and {woken[2]} Phantasms among them; {bad} differ")
        good = wrong_hidden == 0 and flags == {(2, 4): {7}, (2, 5): {7}, (2, 6): {7}, (2, 11): {1}, (6, 11): {2}}
        ok &= good
        print(f"  {'ok ' if good else 'BAD'} hidden by the mask: Wraiths with the goggles off, level 11's Phantasms with them "
              f"on; the Phantasms placed on levels 4-6 (view bits 7) always show; {wrong_hidden} views differ")
        emu.write(code_addr(7, 3578), wake_near)

        # 2. A Wraith behind a shut door: the Ghoul's place in (22, 6) on Ground Floor, door 0 at (21, 6) closed.
        raw = (ROOT / "reference/saves/Saved Games").read_bytes()
        wb = bytearray(raw[30540 + 25 * 9112:30540 + 26 * 9112])
        wb[0x39C:0x3A0] = w16(0) + w16(1024)
        for r in range(_s16(wb, 0)):
            if _s16(wb, 8 + 8 * r) == 88:
                wb[2 + 8 * r:4 + 8 * r] = w16(6)
        wb[0x3D8 + 16 * 88 + 10:0x3D8 + 16 * 88 + 12] = w16(0xE002 - 0x10000)
        emu.write(level, maps[:16834])
        got = {}
        for x in (20992, 19968, 18944, 17920, 16896):      # 2, 3, 4, 5 and 6 cells from the Wraith's
            for light in (3, 5):
                emu.write(world, bytes(wb))
                awake, _, hidden = look((x, 6656), 0, light, 1)
                got[(22 - (x >> 10), light)] = 88 in awake
        good = all(v == (d <= light) for (d, light), v in got.items())
        ok &= good
        print(f"  {'ok ' if good else 'BAD'} behind a shut door, goggles off: a Wraith wakes from "
              f"{max(d for (d, k), v in got.items() if v and k == 3)} cells with no light and "
              f"{max(d for (d, k), v in got.items() if v and k == 5)} with the flashlight")
    return ok


def check_items(emu: PidEmulator) -> bool:
    """CODE 6 JT 215-217, @8206 and JT 250: bag weight, first takes, drops on a full level, the Nuclear Device."""
    import struct
    from mac_containers import resources_of_type
    maps = (ROOT / "data/hfs/Pathways_1995/Maps").read_bytes()
    dpin = resources_of_type(ROOT / "data/hfs/Pathways_1995/Pathways Into Darkness.rsrc", b"dpin")[128]
    raw = emu.read(CATALOG, 71 * 16)
    cat = [[_s16(raw, 16 * i + 2 * k) for k in range(8)] for i in range(71)]
    names, rng, ok = string_list(2000), random.Random(215), True
    level, world, p = emu.alloc(16834), emu.alloc(9112), new_player(emu)
    sounds, lines, kilos, buf = [], [], [], emu.alloc(512)
    cell = emu.alloc(4)

    def report(good, text):
        nonlocal ok
        ok &= good
        print(f"  {'ok ' if good else 'BAD'} {text}")

    def to_ext(v: float) -> bytes:                         # SANE 80-bit extended, for small positive values
        if v == 0:
            return b"\0" * 10
        m, e = math.frexp(v)
        return (e - 1 + 16383).to_bytes(2, "big") + int(m * (1 << 64)).to_bytes(8, "big")

    def from_ext(b: bytes) -> float:
        return math.ldexp(int.from_bytes(b[2:10], "big"), int.from_bytes(b[:2], "big") - 16383 - 63)

    def fp68k(word):                                       # the four _FP68K operations JT 217 uses
        sp = emu.reg("SP")
        op, dst, src = int.from_bytes(emu.read(sp, 2), "big"), emu.u32(sp + 2), emu.u32(sp + 6)
        if op == 0x200E:
            emu.write(dst, to_ext(float(s16(emu.read(src, 2)))))
        elif op == 0x1010:
            emu.write(dst, struct.pack(">d", from_ext(emu.read(src, 10))))
        elif op == 0x100E:
            emu.write(dst, to_ext(struct.unpack(">d", emu.read(src, 8))[0]))
        elif op == 0x0006:
            emu.write(dst, to_ext(from_ext(emu.read(dst, 10)) / from_ext(emu.read(src, 10))))
        else:
            raise ValueError(f"_FP68K {op:04X}")
        emu.set_reg("SP", sp + 10)

    def get_string(e):                                     # JT 272 (dest, list, index): keep which string it was
        lines.append((e.arg(1) & 0xFFFF, e.arg(2) & 0xFFFF))
        e.write(e.arg(0), b"%s\0")
        return e.arg(0)

    def sprintf(e):
        if lines and lines[-1][0] == 2016:
            kilos.append(from_ext(e.read(e.reg("SP") + 12, 10)))
        e.write(e.arg(0), b"x\0")
        return 1

    def put(records):                                      # inventory from (id, state, word 2, sibling)
        reset_player(emu, p)
        emu.write(p + 0x33A, w16(0 if records else -1))
        emu.write(p + 0x33C, b"".join(w16(v) for r in records for v in r))

    def ids_held():
        inv = emu.read(p + 0x33C, 256 * 8)
        return sorted(_s16(inv, 8 * i) for i in range(256) if _s16(inv, 8 * i) != -1)

    def load(L):
        emu.write(level, maps[L * 16834:(L + 1) * 16834])
        emu.write(world, dpin[2876 + L * 9112:2876 + (L + 1) * 9112])
        emu.write(p + 0x54, w16(L))

    def stand(x, y):
        emu.write(cell, w16(x) + w16(y))
        emu.write(p + 0x56, ((x << 10) + 512).to_bytes(4, "big") + ((y << 10) + 512).to_bytes(4, "big"))

    old_fp = emu.handlers.get(0xA9EB)
    with Patched(emu) as pt:
        for a, n in ((LEVEL_PTR, 4), (WORLD_PTR, 4), (A5 - 0x8EC, 2)):
            pt.keep(a, n)
        emu.write(LEVEL_PTR, level.to_bytes(4, "big"))
        emu.write(WORLD_PTR, world.to_bytes(4, "big"))
        emu.handlers[0xA9EB] = fp68k
        pt.original(6, 8632, 50)
        for t in ("JT 75", "JT 91", "JT 100", "JT 101", "JT 105", "JT 107", "JT 108", "JT 110", "JT 112"):
            pt.hook(t)
        pt.hook("JT 95", lambda e: sounds.append(s32(e.arg(0))))
        pt.hook("JT 272", get_string)
        pt.hook("JT 348", sprintf)
        try:
            # 1. JT 217 on random inventories: kg = weight / 28; the Red Velvet Bag and its contents count for nothing.
            bags = [i for i in range(71) if cat[i][6] > 0]
            rest = [i for i in range(71) if cat[i][6] <= 0]
            bad = n = with_bag = 0
            for _ in range(150):
                recs = []

                def grow(depth):                           # a sibling chain; returns its first record
                    first = prev = -1
                    for _ in range(rng.randrange(1, 4)):
                        item = rng.choice([9] * 8 + bags * 2 + rest) if depth < 3 else rng.choice(rest)
                        me = len(recs)
                        recs.append([item, 0, rng.randrange(1, 60), -1])
                        if cat[item][6] > 0:
                            recs[me][2] = grow(depth + 1) if rng.random() < 0.7 else -1
                        if prev >= 0:
                            recs[prev][3] = me
                        first, prev = (me, me) if first < 0 else (first, me)
                    return first

                def weigh(i):                              # a sibling chain as the walk sums it
                    total = 0
                    while i != -1:
                        item, _, inner, nxt = recs[i]
                        if item != 9:
                            total += cat[item][3] + (weigh(inner) if cat[item][6] > 0 else 0)
                        i = nxt
                    return total
                grow(0)
                put(recs)
                tops, i = [], 0
                while i != -1:
                    tops.append(i)
                    i = recs[i][3]
                with_bag += any(r[0] == 9 for r in recs)
                for row in [-1] + list(range(len(tops))):
                    kilos.clear()
                    emu.call("JT 217", row, buf)
                    if row < 0:
                        want = weigh(0)
                    else:
                        item, _, inner, _ = recs[tops[row]]
                        want = cat[item][3] + (weigh(inner) if cat[item][6] > 0 else 0)
                    n += 1
                    bad += len(kilos) != 1 or abs(kilos[0] - want / 28) > 1e-9
            report(bad == 0, f"JT 217: {n} weight lines over 150 inventories ({with_bag} holding a Red Velvet Bag): the total "
                             f"leaves out the bag and its contents, the bag's own line counts them; {bad} differ")

            # 2. Auto-pickup of two of each item: points and the chime once per id, treasure every time.
            load(0)
            scoring, bad = {}, 0
            for item in range(71):
                load(0)
                put([])
                stand(16, 22)
                emu.call("JT 168", cell, item)
                emu.call("JT 168", cell, item)
                sounds.clear()
                emu.call("CODE 7 @13632", cell)
                points, treasure = s16(emu.read(p + 0x0A, 2)), s32(emu.u32(p + 0x0C))
                top = s16(emu.read(p + 0x62, 2))
                good = (ids_held() == [item, item] and points == cat[item][2] and treasure == 2 * cat[item][5]
                        and sounds.count(10510) == (cat[item][2] != 0) and top == 600)
                bad += not good
                if points:
                    scoring[item] = points
            quiet = [i for i in range(71) if "Potion" in names[i] or 51 <= i <= 60]
            panel = emu.read(code_addr(3, 8944), 2)        # moveq #41: the Player window's "of 41"
            good = bad == 0 and not any(i in scoring for i in quiet) and panel == b"\x70\x29"
            report(good, f"pickups: {len(scoring)} of 71 items score, once each, {sum(scoring.values())} points in all "
                         f"(the Player window says of {panel[1]}), with the chime on that take only; potions and ammunition never; {bad} differ")
            print("       " + ", ".join(f"{names[i]} {v}" for i, v in scoring.items()))

            # 3. Dropping one item on each level as first entered, then after one pickup there.
            full, bad, left = [], 0, {}
            for L in range(25):
                load(L)
                wb = emu.read(world, 9112)
                lv = emu.read(level, 16834)
                free = sum(_s16(wb, 0x25C + 8 * i) == -1 for i in range(40))
                left[L] = min(free, 30 - _s16(wb, 0x1E2))
                spot = next((x, y) for y in range(32) for x in range(32)
                            if _sector(lv, x, y)[0] == 1 and _s16(lv, 450 + (y * 32 + x) * 16 + 12) == -1)
                put([(29, 0, -1, -1)])
                stand(*spot)
                code = s16(w16(emu.call("JT 215", 0)["d0"]))
                bad += code != (-20 if left[L] > 0 else 7) or ids_held() != ([] if left[L] > 0 else [29])
                if left[L] <= 0:
                    full.append(L)
                    emu.call("JT 216", 0)                  # take the level's first item, then try again
                    held = ids_held()
                    code = s16(w16(emu.call("JT 215", 0)["d0"]))
                    bad += len(held) < 2 or code != -20
            report(bad == 0 and full == [14], f"drops: refused with STR# 1000[7] only on level {full} as first entered, and "
                                              f"allowed there after one pickup; level 9 has room for {left[9]}; {bad} differ")

            # 4. The Nuclear Device: L17 (29, 11) makes it, and the next entry takes it.
            load(17)
            put([])
            emu.write(p + 0x50, bytes(1))
            emu.write(A5 - 0x8EC, w16(0))
            lv = emu.read(level, 16834)
            beside = next((29 + dx, 11 + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                          if _sector(lv, 29 + dx, 11 + dy)[0] == 1)
            story = []
            for spot in ((29, 11), beside, (29, 11), beside, (29, 11)):
                stand(*spot)
                lines.clear()
                emu.call("JT 250", cell)
                wb = emu.read(world, 9112)
                lying = sum(_s16(wb, 0x25C + 8 * _s16(wb, 0x1E6 + 4 * i)) == 16 for i in range(_s16(wb, 0x1E2)))
                story.append((ids_held().count(16), lying, (2005, 8) in lines, (2005, 14) in lines))
            want = [(0, 1, True, False), (0, 1, False, False), (1, 0, False, True), (1, 0, False, False),
                    (1, 0, False, False)]
            report(story == want, "the Nuclear Device: seen but not taken on the first step, taken on the next entry, and "
                                  f"made once only" + ("" if story == want else f": {story}"))
        finally:
            if old_fp is None:
                emu.handlers.pop(0xA9EB, None)
            else:
                emu.handlers[0xA9EB] = old_fp
    return ok


class InvModel:
    """The inventory as FORMAT describes it: 256 (id, state, word 2, sibling) records and the root link."""

    def __init__(self, cat, recs, root):
        self.cat, self.r, self.root = cat, [list(x) for x in recs], root

    def holds(self, i):                                    # JT 207: catalog w6 > 0
        return self.cat[self.r[i][0]][6] > 0

    def get(self, link):
        return self.root if link is None else self.r[link[0]][link[1]]

    def put(self, link, v):
        if link is None:
            self.root = v
        else:
            self.r[link[0]][link[1]] = v

    def chain(self, i):
        while i != -1:
            yield i
            i = self.r[i][3]

    def visible(self, i=None):
        out = []
        for k in self.chain(self.root if i is None else i):
            out.append(k)
            if self.holds(k) and self.r[k][1] & 2:
                out += self.visible(self.r[k][2]) if self.r[k][2] != -1 else []
        return out

    def every(self, i=None, skip=lambda k: False):
        out = []
        for k in self.chain(self.root if i is None else i):
            out.append(k)
            if self.holds(k) and self.r[k][2] != -1 and not skip(k):
                out += self.every(self.r[k][2], skip)
        return out

    def parent(self, i):                                   # JT 218
        return next((k for k in self.every() if self.holds(k) and i in self.chain(self.r[k][2])), -1)

    def link_to(self, i):                                  # the link holding i; for -1, the end of the top level
        link = None
        if i == -1:
            for k in self.chain(self.root):
                link = (k, 3)
            return link
        if self.root == i:
            return None
        return next((k, w) for k in self.every() for w in (2, 3)
                    if self.r[k][w] == i and (w == 3 or self.holds(k)))

    def unlink(self, i):
        self.put(self.link_to(i), self.r[i][3])
        self.r[i][3] = -1

    def free(self, i):
        self.unlink(i)
        for k in ([i] + (self.every(self.r[i][2]) if self.holds(i) and self.r[i][2] != -1 else [])):
            self.r[k][0] = -1

    def fits(self, box, item):                             # catalog w7
        w7 = self.cat[box][7]
        return w7 in (item, -1) or (w7 == -6 and item in (53, 54, 55)) or (w7 == -5 and item in (58, 59, 60))

    def admits(self, box, i):                              # CODE 6 @616
        item, bulk = self.r[i][0], lambda k: self.cat[self.r[k][0]][4]
        if self.r[box][0] == 8:
            return self.r[box][2] == -1 and item in (2, 45, 46, *range(51, 62))
        return self.fits(self.r[box][0], item) and \
            self.cat[self.r[box][0]][6] >= sum(bulk(k) for k in self.chain(self.r[box][2])) + bulk(i)

    def magazine(self, gun):                               # JT 225
        if not self.holds(gun):
            return 0
        child = self.r[gun][2]
        if child != -1 and self.r[child][2] != 0:
            return child
        return next((k for k in self.every() if self.fits(self.r[gun][0], self.r[k][0]) and self.r[k][2] != 0), -1)

    def gem_drains(self):                                  # player +$139
        return any(self.r[k][0] == 32 for k in self.every(skip=lambda k: self.r[k][0] == 10 and not self.r[k][1] & 2))


class GearModel(InvModel):
    """Use (JT 214), open / close (JT 213) and move (JT 212) on top of the tree."""

    def __init__(self, cat, recs, root, device=0, cell=(1, 0)):
        super().__init__(cat, recs, root)
        self.f = {k: 0 for k in ("poison", "red", "violet", "charge", "box", "box_id", "box_w2", "gem")}
        self.f.update(hp=600, crystal=-1, weapon=-1)
        self.worn = {3: 0, 1: 0, 14: 0, 2: 0, 29: 0, 30: 0}
        self.log, self.device, self.cell = [], device, cell

    def say(self, i):                                      # CODE 6 @6486: STR# 2015, by class and state bit 0
        off = not self.r[i][1] & 1
        self.log.append(("line", 2000, self.r[i][0]))
        self.log.append(("line", 2015, {3: 0, 4: 0, 6: 2, 7: 4, 8: 4}[self.cat[self.r[i][0]][1]] + off))

    def toggle(self, i):                                   # JT 213
        before = len(self.visible())
        self.r[i][1] ^= 2
        self.moved_rows = len(self.visible()) - before
        if self.r[i][1] & 2 and i == self.f["weapon"]:
            self.use(i)
        self.f["gem"] = int(self.gem_drains())
        if self.f["gem"] and self.cell == (4, 141):
            self.log.append(("trigger",))

    def ready(self, i):                                    # JT 257
        self.f["weapon"] = i

    def use(self, i):                                      # JT 214: the code returned
        item, f = self.r[i][0], self.f
        kind, on, inside = self.cat[item][1], self.r[i][1] & 1, self.parent(i) != -1
        if kind == 2:
            if item in (18, 19, 20, 21):
                self.log += [("sound", 10550), ("line", 2005, item - 17)]
            if item == 18:
                f["hp"], f["poison"] = (f["hp"], 0) if f["poison"] else (600, 0)
            elif item == 19:
                f["red"] = s16(w16(f["red"] + 7200))
            elif item == 20:
                f["poison"] = 300
            elif item == 21:
                f["violet"] = s16(w16(f["violet"] + 7200))
            elif item == 24:
                self.log += [("line", 2005, 17), ("warp", 24, 14, 19)]
            self.free(i)
            return -20
        if kind in (3, 4):
            if inside and not on:
                return 5
            if kind == 3 and not on and self.magazine(i) == -1:
                return 6
            slot = "weapon" if kind == 3 else "crystal"
            old = f[slot]
            if old not in (-1, i):
                self.r[old][1] ^= 1
                self.say(old)
            self.r[i][1] ^= 1
            if kind == 4:
                self.say(i)
                f["charge"] = 0
                f[slot] = -1 if old == i else i
            else:
                if self.r[i][1] & 2 and not on:            # readying an open gun closes it first
                    self.toggle(i)
                self.ready(-1 if on else i)
                self.say(i)
            return -19
        if kind in (6, 7, 8):
            if inside and not on:
                return 5
            self.r[i][1] ^= 1
            if item == 2 and self.r[i][2] == 0:
                return 3
            if item in self.worn:
                self.worn[item] ^= 1
            self.say(i)
            return -19
        if kind == 5:
            if item == 0:
                self.log.append(("map",))
            elif item == 17:
                self.log.append(("alert", 14))
            elif item == 33:
                self.log.append(("sound", 10250))
                if self.cell == (4, 130):
                    self.log += [("door", 0, 1), ("door", 1, 1)]
                self.log.append(("wake", 8192, 1))
            elif item == 16 and on:
                self.log.append(("alert", 13))
            elif item == 16:
                self.log.append(("arm",))
                if self.device:
                    self.log.append(("scenery", 0xC019, 7))
                    self.free(i)
                    return -20
            return -19
        return 3 if kind in (0, 1) else -19

    def move(self, i, b, into):                            # JT 212: record b, or -1 past the last row
        new = b if into or b == -1 else self.parent(b)
        old = self.parent(i)
        if into or new != old:
            if new != -1 and not self.admits(new, i):
                return 2
            if self.r[i][1] & 1:
                self.use(i)
        if new != old:                                     # CODE 6 @7314
            if old != -1 and self.r[old][0] == 8 and self.f["box"] == 0:
                self.f["box"] = 3600
            if new != -1 and self.r[new][0] == 8:
                self.f.update(box=3600, box_id=self.r[i][0], box_w2=self.r[i][2])
        self.unlink(i)
        if into:
            link = (b, 2)
            for k in self.chain(self.r[b][2]):
                link = (k, 3)
        else:
            link = self.link_to(b)
        self.r[i][3] = self.get(link)
        self.put(link, i)
        self.f["gem"] = int(self.gem_drains())
        return -20 if into and not self.r[b][1] & 2 else -19


def random_tree(rng, cat, pool, n=3, depth=0):
    """Nested (id, state, word 2 or children) lists; what fits where does not matter to the routines."""
    out = []
    for _ in range(rng.randrange(1, n + 1)):
        item = rng.choice(pool)
        if cat[item][6] > 0:
            inner = random_tree(rng, cat, pool, n, depth + 1) if depth < 2 and rng.random() < 0.6 else []
            if 46 <= item <= 50 or 25 <= item <= 28:       # a gun holds one magazine at most
                mags = [m for m in range(51, 61) if cat[item][7] in (m, -1) or
                        (cat[item][7] == -6 and m in (53, 54, 55)) or (cat[item][7] == -5 and m in (58, 59, 60))]
                inner = [[rng.choice(mags), 0, rng.choice((0, 0, 5, 8))]] if rng.random() < 0.6 else []
            out.append([item, rng.choice((0, 2)), inner])
        else:
            out.append([item, 0, rng.choice((0, 1, 9, 60))])
    return out


def lay_out(tree, cat, rng):
    """Put a nested list into random slots of a 256-record array; returns (records, root)."""
    recs, slots = [[-1, -1, -1, -1] for _ in range(256)], rng.sample(range(256), 256)

    def chain(items):
        first = prev = -1
        for item, state, inner in items:
            me = slots.pop()
            recs[me] = [item, state, (chain(inner) if cat[item][6] > 0 else inner), -1]
            if prev >= 0:
                recs[prev][3] = me
            first, prev = (me, me) if first < 0 else (first, me)
        return first
    return recs, chain(tree)


def flip_row(p, cat):
    """A stand-in for JT 98, which opens or closes a row through JT 213 and redraws the panel."""
    def flip(e):
        b = e.read(p + 0x33A, 2 + 256 * 8)
        recs = [[_s16(b, 2 + 8 * i + 2 * k) for k in range(4)] for i in range(256)]
        i = InvModel(cat, recs, _s16(b, 0)).visible()[s32(e.arg(0))]
        e.write(p + 0x33C + 8 * i + 2, w16(recs[i][1] ^ 2))
    return flip


def check_inventory(emu: PidEmulator) -> bool:
    """CODE 6 JT 212-214 and @6098: using, opening and moving items, against a model of the whole inventory."""
    raw = emu.read(CATALOG, 71 * 16)
    cat = [[_s16(raw, 16 * i + 2 * k) for k in range(8)] for i in range(71)]
    rng, report, log = random.Random(212), Report(), []
    level, world, p = emu.alloc(16834), emu.alloc(9112), new_player(emu)
    emu.write(level, bytes(16834))
    emu.write(world, bytes(9112))
    fields = {"hp": 0x60, "poison": 0x13E, "red": 0x13A, "violet": 0x140, "charge": 0x194, "box": 0x144,
              "box_id": 0x146, "box_w2": 0x148, "crystal": 0x192, "weapon": 0x198}
    worn = {3: 0x132, 1: 0x133, 14: 0x134, 2: 0x135, 29: 0x136, 30: 0x137}
    model, out_rows = [None], emu.alloc(4)

    def load(recs, root):
        reset_player(emu, p)
        emu.write(p + 0x33A, w16(root) + b"".join(w16(v) for r in recs for v in r))
        emu.write(p + 0x56, (5 * 1024 + 512).to_bytes(4, "big") * 2)

    def tree_now():
        b = emu.read(p + 0x33A, 2 + 256 * 8)
        return _s16(b, 0), [[_s16(b, 2 + 8 * i + 2 * k) for k in range(4)] for i in range(256)]

    with Patched(emu) as pt:
        for a in (LEVEL_PTR, WORLD_PTR):
            pt.keep(a, 4)
        emu.write(LEVEL_PTR, level.to_bytes(4, "big"))
        emu.write(WORLD_PTR, world.to_bytes(4, "big"))
        pt.original(6, 8632, 50)
        for t in ("JT 104", "JT 105", "JT 107", "JT 108", "JT 112", "JT 113", "JT 130", "JT 348"):
            pt.hook(t)
        pt.hook("JT 95", lambda e: log.append(("sound", s32(e.arg(0)))))
        pt.hook("JT 272", lambda e: e.write(e.arg(0), b"\0") or log.append(("line", e.arg(1) & 0xFFFF, e.arg(2) & 0xFFFF)))
        pt.hook("JT 88", lambda e: log.append(("map",)))
        pt.hook("JT 91", lambda e: log.append(("alert", e.arg(1) & 0xFFFF)))
        pt.hook("JT 85", lambda e: log.append(("arm",)) or model[0].device)
        pt.hook("JT 157", lambda e: log.append(("scenery", e.arg(1) & 0xFFFF, e.arg(2))))
        pt.hook("JT 253", lambda e: log.append(("door", e.arg(0), e.arg(1))))
        pt.hook("JT 245", lambda e: log.append(("wake", e.arg(1), e.arg(2))))
        pt.hook("JT 252", lambda e: log.append(("trigger",)))
        pt.hook("JT 80", lambda e: log.append(("warp", e.arg(0), e.u32(e.arg(1)) >> 10, e.u32(e.arg(1) + 4) >> 10)))
        pt.hook("JT 98", flip_row(p, cat))
        pt.hook("JT 257", lambda e: e.write(p + 0x198, w16(e.arg(0) & 0xFFFF)))

        pools = [list(range(71)), [0, 1, 2, 3, 14, 16, 17, 18, 19, 20, 21, 24, 29, 30, 33],
                 [8, 10, 5, 32, 2, 46, 51, 45], [46, 48, 49, 50, 51, 52, 53, 54, 55, 58, 59, 60, 7, 64, 65, 70]]
        n = {"use": 0, "open": 0, "move": 0}
        codes, wrong, boxes = {}, [], [k for k in range(71) if cat[k][6] > 0]
        for box in boxes:                                  # what each container takes: every id into every empty one
            for item in range(71):
                recs = [[box, 2, -1, 1], [item, 0, -1 if item in boxes else 0, -1]] + [[-1] * 4 for _ in range(254)]
                m = model[0] = GearModel(cat, recs, 0)
                load(recs, 0)
                got, want = s16(w16(emu.call("JT 212", 1, 0, 1)["d0"])), m.move(1, 0, 1)
                if got != want or tree_now()[1][:2] != m.r[:2]:
                    wrong.append((box, item, got, want))
        report(wrong, f"JT 212: all 71 ids into each of the {len(boxes)} containers")

        wrong = []
        for trial in range(240):
            recs, root = lay_out(random_tree(rng, cat, pools[trial % 4], 4), cat, rng)
            cell = rng.choice(((1, 0), (4, 130), (4, 141)))
            emu.write(level + 450 + (5 * 32 + 5) * 16 + 14, bytes(cell))
            m = model[0] = GearModel(cat, recs, root, rng.randrange(2), cell)
            m.f["gem"] = int(m.gem_drains())
            load(recs, root)
            emu.write(p + 0x139, bytes([m.f["gem"]]))
            for _ in range(14):
                rows = m.visible()
                if not rows:
                    break
                op, row = rng.choice(("use", "use", "open", "move", "move")), rng.randrange(len(rows))
                i = rows[row]
                log.clear()
                m.log.clear()
                if op == "use":
                    if m.r[i][0] == 18:                    # something to heal
                        m.f["hp"], m.f["poison"] = 250, rng.choice((0, 400))
                        emu.write(p + 0x60, w16(250))
                        emu.write(p + 0x13E, w16(m.f["poison"]))
                    got, want = emu.call("JT 214", row)["d0"], m.use(i)
                elif op == "open":
                    boxes = [k for k in rows if m.holds(k)]
                    if not boxes:
                        continue
                    i = rng.choice(boxes)
                    got = emu.call("JT 213", rows.index(i), out_rows)["d0"]
                    m.toggle(i)
                    want = -19
                    if s16(emu.read(out_rows, 2)) != m.moved_rows:
                        wrong.append((trial, "rows", m.moved_rows))
                else:
                    inside = set(m.every(m.r[i][2])) if m.holds(i) and m.r[i][2] != -1 else set()
                    spots = [k for k in rows if k != i and k not in inside] + [-1]
                    b = rng.choice(spots)
                    into = int(b != -1 and m.holds(b) and rng.random() < 0.7)
                    got = emu.call("JT 212", row, rows.index(b) if b != -1 else len(rows), into)["d0"]
                    want = m.move(i, b, into)
                n[op] += 1
                codes.setdefault(op, {}).setdefault(want, 0)
                codes[op][want] += 1
                live_root, live = tree_now()
                f = {k: s16(emu.read(p + at, 2)) for k, at in fields.items()}
                f["gem"] = emu.read(p + 0x139, 1)[0]
                w = {k: emu.read(p + at, 1)[0] for k, at in worn.items()}
                used = set(m.every())
                same = live_root == m.root and all(live[k] == m.r[k] for k in used) and \
                    all(live[k][0] == -1 for k in range(256) if k not in used)
                if s16(w16(got)) != want or not same or f != m.f or w != m.worn or log != m.log:
                    wrong.append((trial, op, m.r[i], s16(w16(got)), want, same,
                                  {k: (f[k], m.f[k]) for k in f if f[k] != m.f[k]}, w == m.worn, list(log), list(m.log)))
                    break
        report(wrong, f"{sum(n.values())} steps on 240 random inventories ({n['use']} uses, {n['open']} opened or closed, "
                      f"{n['move']} moves): every record, player field, message and sound")
        print("       codes: " + "; ".join(f"{op} " + ", ".join(f"{c}: {k}" for c, k in sorted(v.items()))
                                           for op, v in codes.items()))
    return report.ok


class HitModel:
    """The active creatures, as CODE 7 @2536 (a hit) and @8280 (removal) change them."""
    CAT = None                                             # 17 catalog rows, set by the check

    def __init__(self, t0, slots, objs, me, owners=()):
        self.t0, self.slots, self.objs = [list(r) for r in t0], [list(s) for s in slots], [list(o) for o in objs]
        self.me, self.log, self.kills, self.owners = me, [], [0] * 17, list(owners)

    def word(self, kind, off):
        return _s16(self.CAT[kind], off)

    def set_state(self, slot, state):                      # CODE 7 @8076
        s = self.slots[slot]
        s[1] = s[1] & 0x80 | state
        s[3] = s[4] = 0
        self.objs[self.t0[s[0]][3]][3] &= 0xFF0F

    def remove(self, slot):                                # CODE 7 @8280
        row, _, route = self.slots[slot][:3]
        if route != 255:
            self.log.append(("free route", route))
        for s in self.slots:
            s[0] -= s[0] > row
        self.kills[self.t0[row][0]] += 1
        self.owners = [12 if o == slot else o - (o > slot) for o in self.owners]
        del self.t0[row], self.slots[slot]

    def hit(self, slot, cls, amount):                      # CODE 7 @2536: (taken, damage reported)
        s = self.slots[slot]
        rec = self.t0[s[0]]
        kind, obj, gun, state = rec[0], self.objs[rec[3]], cls & 0xC0, s[1] & 63
        sentinel = kind == 11 and cls != 1
        if sentinel:
            amount, cls, gun = 0, 64, 64
        if state == 4:
            return False, amount
        if cls & self.word(kind, 8) & 0xFFFF:
            return (False, amount) if gun and self.CAT[kind][0] else (True, 0)
        if cls & self.word(kind, 10) & 0xFFFF:
            amount = s16(w16(amount * 2))
        if cls == 32:
            if rec[1] <= amount:
                self.log.append(("sound", rec[3], 10590, 2))
                obj[3] = obj[3] & 0xBF0F | 0x30
                self.remove(slot)
            return True, amount
        rec[1] = s16(w16(rec[1] - amount))
        if rec[1] < 0:
            self.log.append(("sound", rec[3], self.word(kind, 0x16), 2))
            self.set_state(slot, 4)
            if self.word(kind, 0x12) and octile(obj, self.me) < 768:
                self.log.append(("splash", 64, self.word(kind, 0x12), -1, 21))
        else:
            self.log.append(("sound", rec[3], {4: 10130, 8: 10120}.get(cls, self.word(kind, 0x14)),
                             2 if cls in (4, 8) else 1))
            easy = self.CAT[kind][0x0C] and state != 3 and not s[1] & 64
            if easy or not gun:
                self.set_state(slot, 3)
                if cls == 8:
                    s[4] = 90
                else:
                    obj[2] = 0xC000 | (self.word(kind, 4) & 63) << 7 | self.word(kind, 0x1E) & 127
                    s[4] = 45 if cls == 4 else 6
                    if sentinel:
                        self.log.append(("panel", rec[3]))
        if cls in (4, 8):
            obj[3] = obj[3] & 0xFF0F | (0x20 if cls == 4 else 0x10)
        return True, amount

    def slot_of(self, obj):
        return next((i for i, s in enumerate(self.slots) if self.t0[s[0]][3] == obj), -1)


def aim_model(spans, objs, depth, width, centre, view_w):
    """JT 198: the nearest span past depth that the centre column, or the window, meets: (object or -1, depth)."""
    half = int(view_w / width) if width else 0
    lo, hi, best, far = centre - half, centre + half, -1, 32768
    for kind, mode, obj, key, left, right in spans:
        if not depth < key < far or not (lo < left < hi or lo < right < hi or left < centre < right):
            continue
        if kind == 0 and not width or kind == 2 and mode < 4 and obj == -1:
            best, far = -1, key
        elif kind == 2 and mode < 4 and objs[obj][3] & 0x4000:
            best, far = obj, key
    return best, far


def hitscan_model(m, spans, cls, mode, gun_damage, roll, centre, view_w):
    """CODE 7 @2002: (hit anything, damage reported), changing m."""
    aim = lambda depth, width: aim_model(spans, m.objs, depth, width, centre, view_w)     # noqa: E731
    if mode == 4:
        obj, depth = aim(0, 0)
        slot = m.slot_of(obj) if obj != -1 else -1
        if slot == -1 or depth >= 853:
            return False, 0
        taken, dealt = m.hit(slot, cls, gun_damage(depth))
        return taken, dealt if taken else 0
    if mode == 0:
        depth = 0
        while True:
            obj, depth = aim(depth, 0)
            slot = m.slot_of(obj) if obj != -1 else -1
            if slot == -1:
                return False, 0
            taken, dealt = m.hit(slot, cls, gun_damage(depth))
            if taken:
                return True, dealt
    hit, total = False, 0
    if mode == 3:
        slot = 0
        while slot < len(m.slots):
            taken, dealt = m.hit(slot, cls, roll())
            if taken:
                hit, total = True, total + dealt
            slot += 1
        return hit, total
    depth = 0
    while mode in (1, 2):
        obj, depth = aim(depth, 4)
        if obj == -1:
            break
        slot = m.slot_of(obj)
        if slot == -1:
            continue
        taken, dealt = m.hit(slot, cls, gun_damage(depth) if cls & 0xC0 else roll())
        if taken:
            hit, total = True, total + dealt
            if mode == 1:
                break
    return hit, s16(w16(total))


def check_hitscan(emu: PidEmulator) -> bool:
    """CODE 7 @2536, @8280, @2002 and JT 198: what a shot finds, what it does, and how a creature is removed."""
    HitModel.CAT = [emu.read(A5 - 0x104A + 0x5C * t, 0x5C) for t in range(17)]
    crystals = [[_s16(emu.read(A5 - 0x870 + 16 * r, 16), 2 * k) for k in range(8)] for r in range(6)]
    rng, report, log, p = random.Random(2002), Report(), [], new_player(emu)
    world, out, ptrs, heads = emu.alloc(9112), emu.alloc(4), emu.alloc(4 * 40), emu.alloc(60 * 40)
    draws = []

    def setup(n):
        """n active creatures among n + 3 placed ones, as records, slots and objects."""
        total = n + 3
        objs = [[rng.randrange(4000, 28000), rng.randrange(4000, 28000), 0xC000 | rng.randrange(0x2000),
                 rng.choice((0xE007, 0xC007, 0xE017, 0xE002)), rng.randrange(8) << 10, -1] for _ in range(total + 4)]
        for o in objs[total:]:                             # the rest are items and bodies
            o[3] &= 0x3FFF
        where = rng.sample(range(total), total)
        t0 = [[rng.choice((0, 1, 2, 3, 4, 5, 6, 7, 10, 11, 12, 15, 16, rng.randrange(17))), rng.randrange(0, 120), 0, where[i]]
              for i in range(total)]
        slots = [[r, rng.choice((0, 0, 1, 2, 3, 4)) | rng.choice((0, 0, 64, 128, 192)), rng.choice((255, rng.randrange(12))),
                  rng.randrange(8), rng.randrange(40), rng.randrange(60), rng.randrange(512)]
                 for r in rng.sample(range(total), n)]
        me = objs[t0[slots[0][0]][3]][:2] if slots and rng.random() < 0.5 else [2000, 2000]
        m = HitModel(t0, slots, objs, [me[0] + rng.randrange(-900, 900), me[1] + rng.randrange(-900, 900)],
                     [rng.randrange(13) for _ in range(rng.randrange(7))])
        reset_player(emu, p)
        emu.write(p + 0x56, b"".join(v.to_bytes(4, "big") for v in (max(0, m.me[0]), max(0, m.me[1]))))
        m.me = [max(0, v) for v in m.me]
        emu.write(p + 0x54, w16(5))
        emu.write(p + 0x216, w16(n) + b"".join(w16(s[0]) + bytes(s[1:3]) + b"".join(w16(v) for v in s[3:]) + bytes(4) for s in slots))
        emu.write(p + 0x2D8, w16(len(m.owners)) + b"".join(bytes(14) + w16(o) for o in m.owners))
        emu.write(world, bytes(9112))
        emu.write(world, w16(total) + b"".join(b"".join(w16(v) for v in r) for r in t0))
        emu.write(world + 0x3D8, b"".join(o[0].to_bytes(4, "big") + o[1].to_bytes(4, "big") + (o[2] << 16 | o[3]).to_bytes(4, "big")
                                          + w16(o[4]) + w16(o[5]) for o in objs))
        log.clear()
        return m

    def state(m):
        wb, pb = emu.read(world, 0x3D8 + 16 * len(m.objs)), emu.read(p, 0x340)
        n = _s16(pb, 0x216)
        return ([[_s16(wb, 2 + 8 * i + 2 * k) for k in range(4)] for i in range(_s16(wb, 0))],
                [[_s16(pb, 0x218 + 16 * i), pb[0x21A + 16 * i], pb[0x21B + 16 * i]] +
                 [_s16(pb, 0x21C + 16 * i + 2 * k) for k in range(4)] for i in range(n)],
                [[int.from_bytes(wb[a:a + 4], "big"), int.from_bytes(wb[a + 4:a + 8], "big"), int.from_bytes(wb[a + 8:a + 10], "big"),
                  int.from_bytes(wb[a + 10:a + 12], "big"), _s16(wb, a + 12), _s16(wb, a + 14)]
                 for a in range(0x3D8, 0x3D8 + 16 * len(m.objs), 16)],
                [int.from_bytes(pb[0xEA + 4 * k:0xEE + 4 * k], "big") for k in range(17)],
                [_s16(pb, 0x2DA + 16 * k + 14) for k in range(_s16(pb, 0x2D8))])

    def differs(m, got, want):
        live = state(m)
        mine = (m.t0, m.slots, m.objs, m.kills, m.owners)
        return [name for name, a, b in zip(("records", "slots", "objects", "kills", "owners"), live, mine) if a != b] + \
            (["log"] if log != m.log else []) + ([f"result {got} / {want}"] if got != want else [])

    with Patched(emu) as pt:
        for a, k in ((WORLD_PTR, 4), (A5 - 0x1542, 0x40), (A5 - 0x175E, 4), (A5 - 0x1756, 2)):
            pt.keep(a, k)
        emu.write(WORLD_PTR, world.to_bytes(4, "big"))
        emu.write(A5 - 0x175E, ptrs.to_bytes(4, "big"))
        emu.write(ptrs, b"".join((heads + 60 * k).to_bytes(4, "big") for k in range(40)))
        obj_no = lambda a: (a - world - 0x3D8) // 16                                     # noqa: E731
        pt.hook("JT 162", lambda e: log.append(("sound", obj_no(e.arg(0)), s32(e.arg(1)), e.arg(2))))
        pt.hook("JT 18", lambda e: log.append(("free route", e.arg(0) & 0xFF)))
        pt.hook("JT 237", lambda e: log.append(("splash", *(s32(e.arg(k)) for k in range(4)))))
        pt.hook("CODE 7 @4214", lambda e: log.append(("panel", obj_no(e.arg(0)))))
        pt.hook("JT 150", lambda e: draws.append(rng.randrange(65536)) or draws[-1])

        pt.keep(A5 - 0x104A, 17 * 0x5C)
        rows, wrong, n, kills, doubled = HitModel.CAT, [], 0, 0, 0
        for trial in range(3000):
            if trial == 2500:                              # no shipped type has a weakness (+$0A), so give each one some
                HitModel.CAT = [r[:10] + w16(rng.randrange(256)) + r[12:] for r in rows]
                emu.write(A5 - 0x104A, b"".join(HitModel.CAT))
            m = setup(rng.randrange(1, 7))
            slot, cls = rng.randrange(len(m.slots)), rng.choice((1, 4, 8, 16, 32, 64, 64, 128))
            before = [list(m.t0[m.slots[slot][0]]), list(m.slots[slot])]
            amount = rng.choice((0, rng.randrange(-40, 200), before[0][1]))
            emu.write(out, w16(amount))
            taken = emu.call("CODE 7 @2536", slot, cls, out)["d0"] & 0xFF
            want = m.hit(slot, cls, amount)
            bad = differs(m, (bool(taken), s16(emu.read(out, 2))), want)
            kills += sum(m.kills)
            doubled += trial >= 2500 and amount and want[1] == 2 * amount
            n += 1
            if bad:
                wrong.append((before, cls, amount, bad, list(log), list(m.log)))
        HitModel.CAT = rows
        emu.write(A5 - 0x104A, b"".join(rows))
        report(wrong, f"CODE 7 @2536: {n} hits on all 17 types, {kills} removed at once by the Black Crystal's class, "
                      f"{doubled} doubled by weaknesses made up for the test")

        wrong, n, landed, stabs = [], 0, 0, 0
        for trial in range(2500):
            m = setup(rng.randrange(1, 9))
            spans = []
            for obj in rng.sample(range(len(m.objs)), rng.randrange(1, len(m.objs) + 1)):
                left = rng.randrange(-40, 420)
                spans.append((2 if rng.random() < 0.9 else 1, rng.choice((0, 0, 1, 5)) if rng.random() < 0.2 else 0, obj,
                              rng.choice((rng.randrange(52, 9000), rng.randrange(52, 1300), 2048)), left, left + rng.randrange(0, 260)))
            for _ in range(rng.randrange(5)):
                left = rng.randrange(-40, 420)
                spans.append((0, 0, -1, rng.randrange(52, 12000), left, left + rng.randrange(0, 200)))
            rng.shuffle(spans)
            emu.write(heads, b"".join(w16(k) + w16(mode) + w16(0) + w16(obj) + bytes(4) + key.to_bytes(4, "big") + w16(a) + w16(b)
                                      + bytes(40) for k, mode, obj, key, a, b in spans))
            emu.write(A5 - 0x1756, w16(len(spans)))
            view_w, centre = rng.choice(((384, 192), (320, 160), (256, 128)))
            emu.write(A5 - 0x1542 + 8, w16(view_w))
            emu.write(A5 - 0x1542 + 0x20, w16(centre))
            rank = rng.randrange(4)
            if trial % 2:
                gun, mag, base, cls, mode = rng.choice(((46, 51, 30, 64, 0), (48, 52, 40, 64, 0), (49, 53, 65, 64, 0), (49, 55, 65, 128, 0),
                                                        (50, 58, 600, 128, 0), (50, 59, 200, 64, 2), (50, 60, 400, 128, 0), (45, 0, 20, 64, 4)))
                slot_no = {45: 0, 46: 2, 48: 3, 49: 5, 50: 6}[gun]
                emu.write(p + 0x33C, w16(gun) + w16(1) + w16(1 if mag else rng.choice((0, -1))) + w16(-1) + w16(mag) + w16(0) + w16(9) + w16(-1))
                emu.write(p + 0x198, w16(0))
                emu.write(p + 0x66 + 6 * slot_no, w16(rank))
                if (s16(w16(emu.call("CODE 7 @18376")["d0"])), s16(w16(emu.call("CODE 7 @18510")["d0"]))) != (cls, mode):
                    wrong.append((gun, mag, "class or mode"))
                damage = (lambda d: 20) if gun == 45 else (lambda d: base + int((rank - (d >> 10)) * base / 5))
                roll = None
            else:
                cid, cls, mode, low, span = rng.choice(crystals[1:])[:5]
                emu.write(p + 0x33C, w16(cid) + w16(1) + w16(60) + w16(-1))
                emu.write(p + 0x192, w16(0))
                queue = iter(draws)
                damage, roll = None, (lambda: low + next(queue) % span)
            draws.clear()
            hit = emu.call("CODE 7 @2002", cls, mode, out)["d0"] & 0xFF
            got = (bool(hit), s16(emu.read(out, 2)))
            want = hitscan_model(m, spans, cls, mode, damage, roll, centre, view_w)
            left_over = roll is not None and next(queue, None) is not None
            bad = differs(m, got, want) + (["draws"] if left_over else [])
            n += 1
            landed += want[0]
            stabs += want[0] and mode == 4
            if bad:
                wrong.append((cls, mode, bad, list(log)[:4], m.log[:4]))
        report(wrong, f"CODE 7 @2002: {n} shots from every gun load and crystal at random views, {landed} hit something, "
                      f"{stabs} of them the knife")
    return report.ok


class GunModel(GearModel):
    """The fire path (CODE 7 @16404), autoload (@18678), the hotkeys (JT 259) and crystals (@16002) over the inventory."""
    GUNS = CRYSTALS = STEPS = None                         # A5 -$810, -$870 and -$A2C, set by the check

    def __init__(self, cat, recs, root, script):
        super().__init__(cat, recs, root)
        self.g = dict(timer=0, state=0, column=0, ticks=0, dealt=0)
        self.shots, self.hits, self.skill = [0] * 5, [0] * 5, [[3, 0], [3, 0], [0, 0], [0, 0], [3, 0], [0, 0], [0, 0]]
        self.script = script                               # the hitscan's results and JT 150's draws, in order

    def ready(self, i):                                    # JT 257
        if self.f["weapon"] != -1:
            self.log.append(("drop art", self.gun(self.f["weapon"])[2]))
        if i != -1:
            self.g.update(timer=1, state=0)
            self.log.append(("load art", self.gun(i)[2]))
        self.f["weapon"] = i

    def gun(self, i):
        return next(g for g in self.GUNS if g[0] == self.r[i][0])

    def autoload(self, i):
        if self.r[i][0] == 45:
            return
        new, old = self.magazine(i), self.r[i][2]
        if new == -1:
            if old != -1:
                self.r[i][2] = self.r[old][0] = -1
            return
        self.log.append(("sound", self.gun(i)[5]))
        if old != -1:
            self.r[i][2] = self.r[old][0] = -1
        box = self.parent(new)
        if box != -1 and self.r[box][0] == 8:
            self.f["box"] = 3600
        self.unlink(new)
        self.r[i][2] = new
        self.g.update(timer=self.gun(i)[8], state=2)

    def learn(self, skill, damage):                        # JT 235
        s = self.skill[skill]
        s[1] += damage
        rank = 1 if s[1] < self.STEPS[skill][0] else 2 if s[1] < self.STEPS[skill][1] else 3
        if rank > s[0]:
            s[0] = rank
            if rank > 1:
                self.log += [("sound", 10180), ("line", 2005, 5)]

    def poll(self, dt, held):
        i, g = self.f["weapon"], self.g
        if i == -1:
            return
        w, mag = self.gun(i), self.r[i][2]
        rounds = lambda: self.r[self.r[i][2]][2] if self.r[i][2] != -1 else 0            # noqa: E731
        if g["timer"]:
            g["timer"] -= dt
            if g["timer"] <= 0:
                if g["state"] == 2:
                    g["state"] = 0
                if rounds() == 0:
                    self.autoload(i)
        if g["state"] == 1:
            g["ticks"] += dt
            if g["ticks"] > w[14]:
                g["ticks"] = 0
                g["column"] += 1
                if g["column"] >= w[13] or w[7]:
                    g["state"] = 0
        if not held or g["timer"] > 0:
            g["timer"] = max(0, g["timer"])
            return
        owed = 0
        while g["timer"] <= 0:
            g["timer"] += w[9]
            owed += 1
        mag = self.r[i][2]
        if w[0] != 45:
            if rounds() == 0:
                self.log.append(("sound", w[6]))
                return
            owed = min(owed, self.r[mag][2])
            self.r[mag][2] -= owed
        self.log.append(("sound", w[4]))
        if g["state"] != 1:
            g.update(state=1, timer=w[9])
        pick = 0
        while w[7]:
            pick = self.script["draw"]() % w[13]
            if pick != g["column"]:
                break
        g.update(column=pick, ticks=0)
        k = [x[0] for x in self.GUNS].index(w[0])
        load = self.r[mag][0] if w[0] != 45 else -1
        kind = (128 if (w[0], load) in ((49, 55), (50, 58), (50, 60)) else 64, 4 if w[0] == 45 else 2 if load == 59 else 0)
        for _ in range(owed):
            self.shots[k] += 1
            self.log.append(("shot", *kind))
            hit, damage = self.script["shot"]()
            if hit:
                self.learn(w[1], damage)
                self.hits[k] += 1
                g["dealt"] += damage
        if w[0] != 45 and rounds() == 0:
            self.r[i][2] = self.r[mag][0] = -1

    def hotkey(self, char):                                # JT 259: a top-level gun only
        w = next((g for g in self.GUNS if g[3] == char), None)
        if w is None or self.f["weapon"] != -1 and self.r[self.f["weapon"]][0] == w[0]:
            return
        i = next((k for k in self.chain(self.root) if self.r[k][0] == w[0]), -1)
        if i != -1:
            self.use(i)

    def discharge(self, pressed):
        i = self.f["crystal"]
        if i == -1 or not pressed or self.f["charge"] != self.r[i][2]:
            return
        c = next(x for x in self.CRYSTALS if x[0] == self.r[i][0])
        self.r[i][2] += c[6]
        if c[6] and self.r[i][2] - c[5] > c[6] * c[7]:
            self.log += [("sound", 10310), ("line", 2005, 10)]
            self.free(i)
            self.f["crystal"], good = -1, True
        elif c[0] == 64:
            self.log.append(("speak",))
            good = self.script["speak"]()
        else:
            self.log += [("glow", c[0]), ("shot", c[1], c[2])]
            good = self.script["shot"]()[0]
        self.f["charge"] = 0
        if not good and c[0] not in (68, 69):
            self.log += [("sound", 10312), ("line", 2005, 11)]


def check_player_fire(emu: PidEmulator) -> bool:
    """CODE 7 @16404, @18678, @16002, JT 235, 257, 259: guns, magazines, reloading, hotkeys, crystals and skill."""
    raw = emu.read(CATALOG, 71 * 16)
    cat = [[_s16(raw, 16 * i + 2 * k) for k in range(8)] for i in range(71)]
    GunModel.GUNS = [[_s16(emu.read(A5 - 0x810 + 30 * r, 30), 2 * k) for k in range(15)] for r in range(5)]
    GunModel.CRYSTALS = [[_s16(emu.read(A5 - 0x870 + 16 * r, 16), 2 * k) for k in range(8)] for r in range(6)]
    GunModel.STEPS = [[s32(emu.u32(A5 - 0xA2C + 8 * r + 4 * k)) for k in range(2)] for r in range(7)]
    rng, report, log, p, world = random.Random(16404), Report(), [], new_player(emu), emu.alloc(9112)
    results, draws, talks = [], [], []
    fields = {"box": 0x144, "crystal": 0x192, "charge": 0x194, "weapon": 0x198}
    guns = {"timer": 0x19A, "state": 0x19C, "column": 0x19E, "ticks": 0x1A0}

    def shot(e):
        log.append(("shot", e.arg(0), e.arg(1)))
        results.append((rng.random() < 0.6, rng.choice((20, 48, 65, 600, -12, 30, 4000))))
        e.write(e.arg(2), w16(results[-1][1]))
        return int(results[-1][0])

    with Patched(emu) as pt:
        pt.keep(WORLD_PTR, 4)
        emu.write(WORLD_PTR, world.to_bytes(4, "big"))
        for t in ("JT 103", "JT 104", "JT 105", "JT 106", "JT 108", "JT 109", "JT 112", "JT 130", "JT 348"):
            pt.hook(t)
        pt.hook("JT 98", flip_row(p, cat))
        pt.hook("CODE 7 @2002", shot)
        pt.hook("CODE 7 @19054", lambda e: log.append(("glow", _s16(e.read(e.arg(0), 2), 0))))
        pt.hook("JT 95", lambda e: log.append(("sound", s32(e.arg(0)))))
        pt.hook("JT 272", lambda e: e.write(e.arg(0), b"\0") or log.append(("line", e.arg(1) & 0xFFFF, e.arg(2) & 0xFFFF)))
        pt.hook("JT 182", lambda e: log.append(("load art", e.arg(0))))
        pt.hook("JT 183", lambda e: log.append(("drop art", e.arg(0))))
        pt.hook("JT 150", lambda e: draws.append(rng.randrange(65536)) or draws[-1])
        pt.hook("JT 234", lambda e: log.append(("speak",)) or talks.append(rng.randrange(2)) or talks[-1])
        script = {"shot": lambda: results.pop(0), "draw": lambda: draws.pop(0), "speak": lambda: talks.pop(0)}
        wrong, n, total, reloads, broken, fed = [], {"poll": 0, "key": 0, "crystal": 0, "away": 0}, [0] * 5, 0, 0, 0
        for trial in range(300):
            pool = [45, 46, 48, 49, 50, 46, 48, 49, 50, 51, 52, 53, 54, 55, 58, 59, 60, 5, 8] + [64, 65, 66, 68, 69, 70]
            tree = random_tree(rng, cat, pool, 6)
            for t in tree:
                if 64 <= t[0] <= 70:                       # crystals carry their own charge, sometimes nearly worn out
                    c = next(x for x in GunModel.CRYSTALS if x[0] == t[0])
                    t[2] = c[5] + c[6] * rng.choice((0, 1, c[7] - 1, c[7]))
            recs, root = lay_out(tree, cat, rng)
            m = GunModel(cat, recs, root, script)
            reset_player(emu, p)
            emu.write(p + 0x33A, w16(root) + b"".join(w16(v) for r in recs for v in r))
            emu.write(p + 0x66, b"".join(w16(a) + b.to_bytes(4, "big") for a, b in m.skill))
            stone = next((k for k in m.chain(root) if 64 <= recs[k][0] <= 70), -1)
            if stone != -1:
                m.f["crystal"], m.r[stone][1] = stone, 1
                emu.write(p + 0x192, w16(stone))
                emu.write(p + 0x33C + 8 * stone + 2, w16(1))
            keys = [m.gun(k)[3] for k in m.chain(root) if 45 <= m.r[k][0] <= 50]
            slow = rng.random() < 0.3
            for step in range(60):
                log.clear(), m.log.clear()
                op = "key" if step == 0 and keys or rng.random() < 0.04 else "crystal" if rng.random() < 0.08 else "poll"
                if op == "key":
                    arg = rng.choice(keys * 3 + [49, 50, 51, 52, 53, 54])
                    emu.call("JT 259", arg)
                    m.hotkey(arg)
                elif op == "crystal":
                    full = m.r[m.f["crystal"]][2] if m.f["crystal"] != -1 else 0
                    m.f["charge"] = full if rng.random() < 0.8 else max(0, full - 1)
                    emu.write(p + 0x194, w16(m.f["charge"]))
                    broken += m.f["crystal"] != -1
                    arg = int(rng.random() < 0.9)
                    emu.call("CODE 7 @16002", arg)
                    m.discharge(arg)
                    broken -= m.f["crystal"] != -1
                elif step == 59:
                    op, arg = "away", -1
                    emu.call("JT 257", -1)
                    m.ready(-1)
                else:
                    gun = m.f["weapon"]
                    if gun != -1 and m.r[gun][0] != 45 and m.r[gun][2] == -1 and rng.random() < 0.2:
                        k = next(k for k in range(256) if m.r[k][0] == -1)          # an empty magazine, moved in by hand
                        m.r[k], m.r[gun][2], m.g["timer"] = [next(x for x in range(51, 61) if m.fits(m.r[gun][0], x)), 0, 0, -1], k, 0
                        for j in (k, gun):
                            emu.write(p + 0x33C + 8 * j, b"".join(w16(v) for v in m.r[j]))
                        emu.write(p + 0x19A, w16(0))
                        fed += 1
                    arg = (rng.randrange(2, 70) if slow else rng.choice((2, 2, 3, 4)), int(rng.random() < 0.75))
                    emu.call("CODE 7 @16404", *arg)
                    m.poll(*arg)
                    reloads += m.g["state"] == 2 and bool(m.log)
                n[op] += 1
                b = emu.read(p, 0x33C + 2048)
                live = [[_s16(b, 0x33C + 8 * i + 2 * k) for k in range(4)] for i in range(256)]
                used = set(m.every())
                bad = [k for k, at in fields.items() if _s16(b, at) != m.f[k]] + \
                    [k for k, at in guns.items() if _s16(b, at) != m.g[k]]
                long = lambda at: s32(int.from_bytes(b[at:at + 4], "big"))               # noqa: E731
                if [long(0xC2 + 4 * k) for k in range(5)] != m.shots or [long(0xD6 + 4 * k) for k in range(5)] != m.hits \
                        or long(0xBE) != m.g["dealt"]:
                    bad.append("counts")
                if [[_s16(b, 0x66 + 6 * k), long(0x68 + 6 * k)] for k in range(7)] != m.skill:
                    bad.append("skill")
                if _s16(b, 0x33A) != m.root or any(live[k] != m.r[k] for k in used) or \
                        any(live[k][0] != -1 for k in range(256) if k not in used):
                    bad.append("inventory")
                if log != m.log or results or draws or talks:
                    bad.append(("log", list(log), list(m.log)))
                if bad:
                    wrong.append((trial, step, op, arg, bad))
                    results.clear(), draws.clear(), talks.clear()
                    break
            total = [a + b for a, b in zip(total, m.shots)]
        report(wrong, f"{n['poll']} polls, {n['key']} hotkeys and {n['crystal']} crystal presses on 300 "
                      f"inventories: timer, bursts, rounds, reloads ({reloads}), {fed} empty magazines, counts, skill, sounds")
        print(f"       shots by knife, Walther, MP-41, AK-47, M-79: {total}; {broken} crystals shattered")
    return report.ok


def trig_tables() -> tuple[list, list, list]:
    """JT 147's cosine, sine and tangent tables."""
    cos_t = [int(1024 * math.cos(2 * math.pi * i / 512) + 0.5) for i in range(512)]
    for i, v in ((0, 1024), (128, 0), (256, -1024), (384, 0)):
        cos_t[i] = v
    sin_t = [cos_t[(i - 128) % 512] for i in range(512)]
    return cos_t, sin_t, [_tdiv(s * 1024, c) if c else -2 ** 31 for c, s in zip(cos_t, sin_t)]


def arctan_model(dx: int, dy: int, tan_t: list) -> int:
    """JT 148: the angle of (dx, dy), 512 to the circle."""
    if dx == 0:
        return 384 if dy < 0 else 128
    t = _tdiv(dy * 1024, dx)
    if t == 0:
        return 256 if dx < 0 else 0
    k = (1 if dy > 0 else 257) + (128 if t < 0 else 0)
    e0 = t - tan_t[k - 1]
    for _ in range(127):
        e1 = s32((t - tan_t[k]) & 0xFFFFFFFF)
        if not (e0 > 0 and e1 > 0) and not (e0 < 0 and e1 < 0):
            return k if abs(e1) <= abs(e0) else k - 1
        e0, k = e1, k + 1
    return k % 512


def sight_model(level: bytes, a, b) -> bool:
    """CODE 7 @5450: is the ray from a to b blocked by a void or pillar cell?"""
    cell, end = [a[0] >> 10, a[1] >> 10], [b[0] >> 10, b[1] >> 10]
    if cell == end:
        return False
    d, step, edge = [b[0] - a[0], b[1] - a[1]], [1, 1], [0, 0]
    for k in (0, 1):
        edge[k] = 1024 - (a[k] & 1023)
        if d[k] < 0:
            step[k], edge[k], d[k] = -1, a[k] & 1023, -d[k]
    tx, ty = edge[0] * d[1], edge[1] * d[0]
    while cell != end:
        if ty > tx:
            cell[0] += step[0]
            tx += d[1] << 10
        else:
            cell[1] += step[1]
            ty += d[0] << 10
        if _sector(level, *cell)[0] in (0, 7):
            return True
    return False


class MissileModel(HitModel):
    """Creature attacks and their missiles: CODE 7 @4288, @4654, @8964, @354 and @4878."""
    cos_t = sin_t = tan_t = None

    def __init__(self, level, *a):
        super().__init__(*a)
        self.level, self.flying, self.poison = level, [], 0

    def move(self, at, heading, dist):                     # JT 145
        return [at[0] + (self.cos_t[heading] * dist >> 10), at[1] + (self.sin_t[heading] * dist >> 10)]

    def angle(self, a, b):                                 # from a to b
        return arctan_model(b[0] - a[0], b[1] - a[1], self.tan_t)

    def origin(self, at, offset):                          # CODE 7 @8868
        return self.move(at, (self.angle(at, self.me) + 128) & 511, offset)

    def sweep(self, old, new, cls, owner, mask):           # CODE 7 @4878: the slot hit, -1 the player, None nothing
        for slot in [*range(len(self.slots) - 1, -1, -1), -1]:
            if slot == owner:
                continue
            if slot == -1:
                at, half = self.me, 256 << 16
            else:
                if self.slots[slot][1] & 63 == 4:
                    continue
                row = self.t0[self.slots[slot][0]]
                at, half = self.objs[row[3]], 113 << 16
            r = [s32((at[k] - old[k] << 16) & 0xFFFFFFFF) for k in (0, 1)]
            if slot != -1 and all(-half <= v <= half for v in r):
                continue
            first, last = 0, 65536
            for k in (0, 1):
                m = new[k] - old[k]
                if m == 0:
                    if not -half <= r[k] <= half:
                        break
                    continue
                t = sorted((_tdiv(r[k] - half, m), _tdiv(r[k] + half, m)))
                if t[0] > last or t[1] < first:
                    break
                first, last = max(first, t[0]), min(last, t[1])
            else:
                if slot == -1:
                    return -1
                if not (cls & 0xC0 and self.CAT[row[0]][0]) and self.word(row[0], 0x10) & mask:
                    return slot
        return None

    def launch(self, kind, owner, at, offset, parallel):   # CODE 7 @8964
        if len(self.flying) >= 6:
            return
        start = self.origin(at, offset)
        self.flying.append([self.angle(at if parallel else start, self.me), 0, kind, 0, 0, start, None, owner, 0xC000, 7])

    def land(self, slot, roll):                            # CODE 7 @4654
        kind, obj = self.t0[self.slots[slot][0]][0], self.t0[self.slots[slot][0]][3]
        self.log.append(("sound", obj, self.word(kind, 0x42), 1))
        if self.CAT[kind][0x38]:
            self.log.append(("splash", self.word(kind, 0x34), self.word(kind, 0x3C) + roll() % self.word(kind, 0x3E), -1, kind))
        elif kind == 8:
            self.launch(kind, slot, self.objs[obj], 128, 1)
            self.launch(kind, slot, self.objs[obj], -128, 1)
        else:
            self.launch(kind, slot, self.objs[obj], self.word(kind, 0x54), 0)

    def attack(self, slot, roll):                          # CODE 7 @4288
        s = self.slots[slot]
        kind, obj = self.t0[s[0]][0], self.t0[s[0]][3]
        start = self.origin(self.objs[obj], self.word(kind, 0x54))
        melee, close = self.CAT[kind][0x38], self.CAT[kind][0x3A]
        go = not sight_model(self.level, start, self.me) and self.word(kind, 0x34) != -1 and not (kind == 13 and self.poison)
        if go and not melee:
            go = len(self.flying) < 6 and \
                self.sweep(start, self.me, self.word(kind, 0x34), slot, self.word(kind, 0x52)) in (None, -1)
        if go and close:
            go = octile(start, self.me) <= 1024
        if not go:
            s[5] >>= 1
            return
        self.set_state(slot, 2)
        s[5] = roll() % (self.word(kind, 0x36) // 2)
        if self.CAT[kind][0x39] or self.word(kind, 0x4A) == 1:
            self.land(slot, roll)
        else:
            self.log.append(("sound", obj, self.word(kind, 0x40), 1))

    def fly(self, dt, roll, crossings):                    # CODE 7 @354
        k = 0
        while k < len(self.flying):
            f = self.flying[k]
            kind, old = f[2], f[5]
            w = lambda off: self.word(kind, off)                                         # noqa: E731
            f[4] += dt
            if f[4] > w(0x5A):
                f[4], f[3] = 0, (f[3] + 1) % w(0x58)
            b = self.angle(self.me, old)
            if self.CAT[kind][0x3B]:
                f[0] = (f[0] + (dt if (b - f[0]) % 512 > 256 else -dt)) % 512
            v = 0 if self.CAT[kind][0x4E] else [-1, -2, -1, 0, 1, 2, 1, 0][((b - f[0] - 32) % 512) >> 6]
            f[8] = 0xC000 | (w(4) & 63) << 7 | w(0x56) + v * w(0x58) + f[3] & 127
            new = self.move(old, f[0], w(0x50) * dt)
            hit = self.sweep(old, new, w(0x34), f[7], w(0x52))
            if hit not in (None, -1):
                owners = [x[7] for x in self.flying]
                self.owners = owners
                self.hit(hit, 64, s16(w16(2 * (w(0x3C) + roll() % w(0x3E)))))
                for x, o in zip(self.flying, self.owners):
                    x[7] = o
                del self.flying[k]
                continue
            if hit == -1:
                f[1], f[6] = 1, octile(old, self.me)
            if sight_model(self.level, old, new) and not f[1]:
                self.log.append(("wall", w(0x44), 2))
                del self.flying[k]
                continue
            if f[1]:
                d = octile(old, self.me)
                if not f[9] & 0x2000 or d > f[6]:
                    self.log.append(("splash", w(0x34), w(0x3C) + roll() % w(0x3E), w(0x46), kind))
                    del self.flying[k]
                    continue
                f[6] = d
                crossings.append(1)
            f[9] &= 0xDFFF
            f[5] = new
            k += 1


def check_creature_attack(emu: PidEmulator) -> bool:
    """CODE 7 @4288, @4654, @8964, @354, @4878, @5450 and JT 148: creature attacks, missiles and sight."""
    HitModel.CAT = [emu.read(A5 - 0x104A + 0x5C * t, 0x5C) for t in range(17)]
    cos_t, sin_t, tan_t = trig_tables()
    MissileModel.cos_t, MissileModel.sin_t, MissileModel.tan_t = cos_t, sin_t, tan_t
    maps = (ROOT / "data/hfs/Pathways_1995/Maps").read_bytes()
    rng, report, log, draws, p = random.Random(4288), Report(), [], [], new_player(emu)
    level, world, a, b = emu.alloc(16834), emu.alloc(9112), emu.alloc(8), emu.alloc(8)
    blobs = [emu.alloc(b"".join(w16(v) for v in t)) for t in (cos_t, sin_t)] + [emu.alloc(b"".join(l32(v) for v in tan_t))]

    def floor_near(lv, x, y, reach):                       # a point on open floor near (x, y)
        for _ in range(200):
            q = [x + rng.randrange(-reach, reach + 1), y + rng.randrange(-reach, reach + 1)]
            if 1024 < q[0] < 31000 and 1024 < q[1] < 31000 and _sector(lv, q[0] >> 10, q[1] >> 10)[0] not in (0, 7):
                return q
        return [x, y]

    with Patched(emu) as pt:
        for at, n in ((WORLD_PTR, 4), (LEVEL_PTR, 4), (A5 - 0x1A96, 12)):
            pt.keep(at, n)
        emu.write(WORLD_PTR, world.to_bytes(4, "big"))
        emu.write(LEVEL_PTR, level.to_bytes(4, "big"))
        emu.write(A5 - 0x1A8E, blobs[0].to_bytes(4, "big"))
        emu.write(A5 - 0x1A92, blobs[1].to_bytes(4, "big"))
        emu.write(A5 - 0x1A96, blobs[2].to_bytes(4, "big"))
        point = lambda q: l32(q[0]) + l32(q[1])                                          # noqa: E731

        wrong = []
        for k in range(700):
            reach = rng.choice((3, 60, 3000, 30000))
            d = (rng.randrange(-reach, reach + 1), rng.randrange(-reach, reach + 1))
            got = s16(w16(emu.call("JT 148", *d)["d0"]))
            if got != arctan_model(*d, tan_t):
                wrong.append((d, got, arctan_model(*d, tan_t)))
        report(wrong, "JT 148: 700 angles")

        wrong, stopped = [], 0
        for k in range(700):
            if k % 100 == 0:
                lv = maps[16834 * rng.choice((0, 4, 5, 9, 11, 14, 17, 20, 23)):][:16834]
                emu.write(level, lv)
            frm = floor_near(lv, 16000, 16000, 12000)
            to = floor_near(lv, *frm, rng.choice((900, 3000, 9000)))
            emu.write(a, point(frm))
            emu.write(b, point(to))
            got = bool(emu.call("CODE 7 @5450", a, b)["d0"] & 0xFF)
            stopped += got
            if got != sight_model(lv, frm, to):
                wrong.append((frm, to, got))
        report(wrong, f"CODE 7 @5450: 700 sight rays on 9 levels, {stopped} blocked")

        index = lambda at: (at - world - 0x3D8) // 16                                    # noqa: E731
        def noise(e):                                      # a missile's object is not in the model: name it "wall"
            o, snd, ch = index(e.arg(0)), s32(e.arg(1)), e.arg(2)
            log.append(("sound", o, snd, ch) if o in placed else ("wall", snd, ch))
        pt.hook("JT 162", noise)
        pt.hook("JT 18", lambda e: log.append(("free route", e.arg(0) & 0xFF)))
        pt.hook("JT 237", lambda e: log.append(("splash", *(s32(e.arg(k)) for k in range(4)))))
        pt.hook("CODE 7 @4214", lambda e: log.append(("panel", index(e.arg(0)))))
        pt.hook("JT 150", lambda e: draws.append(rng.randrange(65536)) or draws[-1])
        roll = lambda: draws.pop(0)                                                      # noqa: E731
        shooters = [t for t in range(17) if not HitModel.CAT[t][0x38] and _s16(HitModel.CAT[t], 0x34) != -1]
        wrong, n, crossings, hurt, struck, walls, steps = [], {"attack": 0, "go": 0}, [], 0, 0, 0, 0
        for trial in range(170):
            lv = bytearray(maps[16834 * rng.choice((0, 4, 5, 9, 11, 14, 17, 20, 23)):][:16834])
            for c in range(1024):                          # empty every cell's object chain
                lv[450 + 16 * c + 12:450 + 16 * c + 14] = b"\xFF\xFF"
            lv = bytes(lv)
            emu.write(level, lv)
            emu.write(world, bytes(0x3D8) + (bytes(14) + w16(-2)) * 500)
            reset_player(emu, p)
            me = floor_near(lv, 16000, 16000, 12000)
            emu.write(p + 0x56, point(me))
            emu.write(p + 0x54, w16(5))
            t0, objs, placed = [], [], set()
            for k in range(rng.randrange(1, 8)):
                at = floor_near(lv, *me, rng.choice((700, 2500, 5000))) if k < 2 or rng.random() < 0.5 else \
                    floor_near(lv, (me[0] + objs[0][0]) // 2, (me[1] + objs[0][1]) // 2, 300)
                emu.write(a, point(at))
                placed.add(emu.call("JT 157", a, 0xC000, 0xE007)["d0"] & 0xFFFF)
                t0.append([rng.choice(shooters * 2 + [2, 7, 12, 11, 14]), rng.randrange(1, 300), 0, k])
                objs.append([*at, 0xC000, 0xE007, 0, 0])
            slots = [[r, rng.choice((0, 1, 1, 4, 3)), 255, 0, 0, rng.randrange(400), 0] for r in range(len(t0))]
            m = MissileModel(lv, t0, slots, objs, me)
            m.poison = rng.choice((0, 0, 50))
            emu.write(p + 0x13E, w16(m.poison))
            emu.write(world, w16(len(t0)) + b"".join(b"".join(w16(v) for v in r) for r in t0))
            emu.write(p + 0x216, w16(len(slots)) + b"".join(w16(s[0]) + bytes(s[1:3]) + b"".join(w16(v) for v in s[3:]) + bytes(4)
                                                             for s in slots))
            for step in range(26):
                log.clear(), m.log.clear(), draws.clear()
                if step < 6 and m.slots:
                    slot = rng.randrange(len(m.slots))
                    kind, obj = m.t0[m.slots[slot][0]][0], m.t0[m.slots[slot][0]][3]
                    if m.slots[slot][1] & 63 == 4:
                        continue
                    what, cat = "attack", A5 - 0x104A + 0x5C * kind + 0x34
                    n["attack"] += 1
                    emu.call("CODE 7 @4288", slot, p + 0x218 + 16 * slot, world + 0x3D8 + 16 * obj, cat)
                    before = len(m.log)
                    m.attack(slot, roll)
                    n["go"] += len(m.log) > before
                    if rng.random() < 0.6 and m.slots[slot][1] & 63 == 2 and not m.CAT[kind][0x39] and m.word(kind, 0x4A) != 1:
                        emu.call("CODE 7 @4654", slot, p + 0x218 + 16 * slot, world + 0x3D8 + 16 * obj, cat)
                        m.land(slot, roll)
                else:
                    what, dt = "fly", rng.choice((2, 3, 4, 6, 12))
                    for k, f in enumerate(m.flying):       # the last frame drew some of them
                        if rng.random() < 0.6:
                            f[9] |= 0x2000
                            o = _s16(emu.read(p + 0x2DA + 16 * k + 10, 2), 0)
                            emu.write(world + 0x3D8 + 16 * o + 10, w16(f[9]))
                    if rng.random() < 0.3:                 # the player steps
                        m.me = floor_near(lv, *m.me, rng.choice((120, 120, 120, 6000)))
                        emu.write(p + 0x56, point(m.me))
                    steps += len(m.flying)
                    emu.call("CODE 7 @354", dt)
                    m.fly(dt, roll, crossings)
                    hurt += sum(e[0] == "splash" for e in m.log)
                    walls += sum(e[0] == "wall" for e in m.log)
                    struck += sum(e[0] == "sound" for e in m.log)
                pb, wb = emu.read(p, 0x340), emu.read(world, 9112)
                long = lambda q, at: int.from_bytes(q[at:at + 4], "big", signed=True)    # noqa: E731
                live = []
                for k in range(_s16(pb, 0x2D8)):
                    r = [_s16(pb, 0x2DA + 16 * k + 2 * j) for j in range(8)]
                    o = 0x3D8 + 16 * r[5]
                    live.append([r[0], r[1] & 1, r[2], r[3], r[4], [long(wb, o), long(wb, o + 4)], r[6] if r[1] & 1 else None, r[7],
                                 _s16(wb, o + 8) & 0xFFFF, _s16(wb, o + 10) & 0xFFFF])
                want = [[*f[:6], f[6] if f[1] else None, f[7], *f[8:]] for f in m.flying]
                if what == "attack":                       # the descriptor is first written by the step
                    for x, y in zip(live, want):
                        x[8] = y[8] = 0
                bad = []
                if live != want:
                    bad.append(("missiles", live, want))
                got = [[_s16(pb, 0x218 + 16 * i), pb[0x21A + 16 * i], pb[0x21B + 16 * i]] +
                       [_s16(pb, 0x21C + 16 * i + 2 * k) for k in range(4)] for i in range(_s16(pb, 0x216))]
                if got != m.slots or [[_s16(wb, 2 + 8 * i + 2 * k) for k in range(4)] for i in range(_s16(wb, 0))] != m.t0:
                    bad.append(("creatures", got, m.slots))
                if log != m.log or draws:
                    bad.append(("log", list(log), list(m.log), list(draws)))
                if bad:
                    wrong.append((trial, step, what, bad))
                    break
        report(wrong, f"{n['attack']} attacks ({n['go']} went ahead) and {steps} missile steps on 9 levels: {hurt} hit the player, "
                      f"{walls} a wall, {struck} another creature, {len(crossings)} steps flew on through the player's box")
    return report.ok


class SaveModel:
    """The Saved Games file, the live game and every way between them: CODE 2 @7204-@10846."""

    def __init__(self, maps: bytes, dpin: bytes, waves: list, facing: list, names: list):
        self.maps, self.dpin, self.waves, self.facing, self.names = maps, dpin, waves, facing, names
        self.level = -1                                    # A5 -$1AD8
        self.file, self.head = bytearray(), bytearray(1780)
        self.p, self.w, self.lv = bytearray(2876), bytearray(9112), bytearray(16834)
        self.log = []

    # words and the block table
    def blk(self, row, level, value=None):
        at = 0x500 + 50 * row + 2 * level
        if value is None:
            return _s16(self.head, at)
        self.head[at:at + 2] = w16(value)

    def put(self, buf, at, *values):
        for k, v in enumerate(values):
            buf[at + 2 * k:at + 2 * k + 2] = w16(v)

    def write(self, at, data):
        if len(self.file) < at + len(data):
            self.file.extend(bytes(at + len(data) - len(self.file)))
        self.file[at:at + len(data)] = data

    def create(self):                                      # @9262
        self.head[:1280] = b"".join(b"\0" + bytes(self.head[128 * k + 1:128 * k + 128]) for k in range(10))
        for k in range(25):
            self.blk(8, k, k)
        self.file = bytearray()
        self.write(0, self.head)
        self.write(1780, self.dpin[:0x7058])
        self.write(8 * 2876 + 0x6F4, self.dpin[:2876])
        self.write(30540, self.dpin[2876:2876 + 0x379D8])

    def copy_row(self, src, dst):
        self.head[0x500 + 50 * dst:0x532 + 50 * dst] = self.head[0x500 + 50 * src:0x532 + 50 * src]

    def set_name(self, k, text):                           # 128 bytes, whatever follows the string
        self.head[128 * k:128 * k + 128] = text

    def free_block(self):                                  # @10670
        rows = [k for k in range(10) if self.head[128 * k] or k >= 8]
        used, n = {self.blk(k, j) for k in rows for j in range(25)}, 25
        while n in used:
            n += 1
        return n

    def store_world(self):                                 # @8436
        if self.level != 24:
            self.blk(9, self.level, self.free_block())
            self.write(30540 + 9112 * self.blk(9, self.level), self.w)

    def read_player(self, k):                              # @9788, with JT 228
        self.p[:] = self.file[2876 * k + 0x6F4:2876 * k + 0x6F4 + 2876]
        keep, todo = set(), [_s16(self.p, 0x33A)]
        while todo:
            at = todo.pop()
            while at != -1 and at not in keep:
                keep.add(at)
                r = [_s16(self.p, 0x33C + 8 * at + 2 * j) for j in range(4)]
                if r[0] in self.boxes:
                    todo.append(r[2])
                at = r[3]
        for k in range(256):
            if k not in keep:
                self.p[0x33C + 8 * k:0x344 + 8 * k] = b"\xFF\xFF" + self.scratch
        todo = [_s16(self.p, 0x33A)]                       # the first Cedar Box, inside bags too (JT 224)
        while todo:
            at = todo.pop()
            if at == -1:
                continue
            item, _, inner, after = (_s16(self.p, 0x33C + 8 * at + 2 * j) for j in range(4))
            if item == 8:
                if inner == -1 and _s16(self.p, 0x146):
                    self.put(self.p, 0x144, 3600)
                break
            todo += [after, inner] if item in self.boxes else [after]

    def read_level(self, level):                           # @10066, @9968
        at = 30540 + 9112 * self.blk(9, level)
        self.w[:] = self.file[at:at + 9112]
        self.lv[:] = self.maps[16834 * level:16834 * level + 16834]

    def cell(self, x, y):
        return 450 + 16 * (32 * y + x)

    def enter(self, level, point, facing):                 # @8546
        new = level != self.level or level == 24
        if new:
            if level == 24:
                if _s16(self.p, 0x1A8) > 11:
                    self.put(self.p, 0x1A8, 0)
                self.put(self.lv, 0x1BA, self.waves[_s16(self.p, 0x1A8)][0], 256)
            for c in range(1024):                          # JT 156
                self.put(self.lv, 450 + 16 * c + 12, -1)
            for k in range(500):
                o = 0x3D8 + 16 * k
                if _s16(self.w, o + 14) != -2:
                    x, y = (int.from_bytes(self.w[o + j:o + j + 4], "big") >> 10 for j in (0, 4))
                    self.put(self.w, o + 14, _s16(self.lv, self.cell(x, y) + 12))
                    self.put(self.lv, self.cell(x, y) + 12, k)
            for k in range(_s16(self.p, 0x216)):           # JT 244
                self.p[0x21A + 16 * k] |= 128
                self.p[0x21B + 16 * k] = 255
            self.log.append(("shapes",))
        if _s16(self.p, 0x1A8) == 12 and level != 13 and any(_s16(self.lv, 0x1B6 + 4 * k) not in (11, -1) for k in range(3)):
            self.put(self.lv, 0x1B8, 15)
        if level == 13:
            self.log.append(("labyrinth", self.level))
            point = [(v << 10) + 512 for v in self.exit]
        elif level == 24:
            kind, count = self.waves[_s16(self.p, 0x1A8)]
            for y in range(14, 20):
                for x in range(12, 17):
                    if count:
                        if (x, y) != (14, 16):
                            self.log.append(("spawn", (x << 10) + 512, (y << 10) + 512, kind))
                        count -= 1
            self.put(self.p, 0x1A8, _s16(self.p, 0x1A8) + 1)
            self.lv[self.cell(14, 13) + 14:self.cell(14, 13) + 16] = bytes((1, _s16(self.p, 0x1A8) == 12))
        self.p[0x56:0x5E] = l32(point[0]) + l32(point[1])
        if facing == -1:
            x, y = point[0] >> 10, point[1] >> 10
            near = ((x, y - 1), (x, y + 1), (x + 1, y), (x - 1, y))
            facing = self.facing[sum(1 << k for k, c in enumerate(near) if self.lv[self.cell(*c) + 14] & 15 not in (0, 7))]
        if facing != -1:
            self.put(self.p, 0x5E, facing)
        self.level, self.device = level, [point[0], point[1], 0, _s16(self.p, 0x5E)]

    def arrive(self, line):                                # @9078
        name = self.names[_s16(self.p, 0x54)]
        if line:
            self.log.append(("post", line.replace("%P", name)))
        self.log += [("cell", *self.here(), 1), ("title", name), ("row", 1), ("draw",)]

    def here(self):
        return [int.from_bytes(self.p[k:k + 4], "big") >> 10 for k in (0x56, 0x5A)]

    def resume(self, line):                                # the end that New Game, Begin and Revert share
        level = _s16(self.p, 0x54)
        self.read_level(level)
        at = [int.from_bytes(self.p[k:k + 4], "big") for k in (0x56, 0x5A)]
        self.enter(level, at, _s16(self.p, 0x5E))
        self.log.append(("windows",))
        self.arrive(line)

    # the six commands
    def new_game(self, title, credits):                    # JT 78
        k = next((k for k in range(8) if not self.head[128 * k]), 8)
        self.read_player(8)
        self.put(self.p, 4, k)
        self.set_name(k, title)
        self.copy_row(8, k)
        self.copy_row(8, 9)
        self.write(0, self.head)
        self.write(2876 * k + 0x6F4, self.p)
        self.resume(None)
        self.log += [("post", line) for line in credits]

    def load(self, k):                                     # JT 77
        self.read_player(k)
        self.copy_row(k, 9)
        self.resume(self.lines[18])

    def revert(self):                                      # @6976
        self.log += [("release",), ("close windows",)]
        self.level = -1
        k = _s16(self.p, 4)
        self.read_player(k)
        self.copy_row(k, 9)
        self.resume(self.lines[19])

    def save(self, k, name):                               # JT 79
        self.store_world()
        self.copy_row(9, k)
        self.set_name(k, name)
        self.write(0, self.head)
        self.put(self.p, 4, k)
        self.write(2876 * k + 0x6F4, self.p)

    def change(self, level, point, facing, line, sound):   # JT 80
        fade = lambda way, ticks: self.log.append(("fade", way, ticks))                  # noqa: E731
        if level == self.level:
            self.w[0x2318:0x2398] = bytes(128)
        fade(0, 16)
        self.log.append(("black",))
        if level == self.level != 24:
            self.enter(level, point, facing)
            self.log += [("cell", *self.here(), 0), ("draw",)]
        else:
            if self.level != -1:
                while (n := _s16(self.p, 0x216)):          # JT 243, last slot first
                    s = 0x218 + 16 * (n - 1)
                    if self.p[s + 3] != 255:
                        self.log.append(("free route", self.p[s + 3]))
                    o = 0x3E2 + 16 * _s16(self.w, 8 * _s16(self.p, s) + 8)
                    self.w[o] |= 128
                    for j in range(_s16(self.p, 0x2D8)):   # its missiles lose their shooter (@9176)
                        owner = _s16(self.p, 0x2E8 + 16 * j)
                        self.put(self.p, 0x2E8 + 16 * j, 12 if owner == n - 1 else owner - (owner > n - 1))
                    self.put(self.p, 0x216, n - 1)
                while (n := _s16(self.p, 0x2D8)):
                    self.log.append(("remove object", _s16(self.p, 0x2E4 + 16 * (n - 1))))
                    self.put(self.p, 0x2D8, n - 1)
            self.store_world()
            if self.level != -1:
                self.log.append(("release",))
            self.read_level(level)
            if level not in (16, 17):
                self.put(self.p, 0x142, 0)
            self.put(self.p, 0x54, level)
            self.enter(level, point, facing)
            self.arrive(line)
        fade(0, 0)
        self.log.append(("blit",))
        if sound:
            self.log.append(("sound", 10245, 2, 0, 0, 0))
        fade(1, 16)

    def repair(self):                                      # @10492
        blocks, bad = _tdiv(len(self.file) - 30540, 9112), False
        for k in range(8):
            if self.head[128 * k] and any(self.blk(k, j) >= blocks for j in range(25)):
                self.head[128 * k], bad = 0, True
        if bad:
            self.log.append(("alert", 1, 128, 15, -1))
            self.write(0, self.head)


def check_saved_games(emu: PidEmulator) -> bool:
    """CODE 2 @7204-@10846: New Game, Begin, Save, Revert, level changes and the Saved Games file they share."""
    from mac_containers import resources_of_type
    rng, report, log, p = random.Random(7204), Report(), [], new_player(emu)
    maps = (ROOT / "data/hfs/Pathways_1995/Maps").read_bytes()
    dpin = resources_of_type(ROOT / "data/hfs/Pathways_1995/Pathways Into Darkness.rsrc", b"dpin")[128]
    words = lambda at, n: [s16(emu.read(at + 2 * k, 2)) for k in range(n)]              # noqa: E731
    waves, facing = words(A5 - 0x1862, 24), words(A5 - 0x1AFC, 16)
    m = SaveModel(maps, dpin, list(zip(waves[::2], waves[1::2])), facing, string_list(2018))
    m.lines, m.boxes = string_list(2005), {k for k in range(71) if s16(emu.read(CATALOG + 16 * k + 12, 2)) > 0}
    code = (ROOT / "reference/docs/code/CODE_02.bin").read_bytes()
    credits = [code[at:code.index(0, at)].decode("mac_roman") for at in (7696, 7652, 7612, 7576, 7552, 7550)]
    level, world, head, device, routes = emu.alloc(16834), emu.alloc(9112), emu.alloc(1780), emu.alloc(64), emu.alloc(12 * 32)
    disk, at, steps, wrong, moves, fault = bytearray(), [0], {}, [], [], [0, 0]

    def pascal(size, fn):
        """A hook for a Pascal function of `size` argument bytes: drops them and leaves the word result on the stack."""
        def run(e):
            sp = e.reg("SP")
            result, back = fn(e, sp + 4), e.read(sp, 4)
            e.write(sp + size, back + w16(result))
            e.set_reg("SP", sp + size)
        return run

    def set_pos(e, a):
        at[0] = e.u32(a)
        return 0

    def transfer(e, a):                                    # refNum 77 is Maps, 88 Saved Games
        n, buf, file = e.u32(e.u32(a + 4)), e.u32(a), maps if s16(e.read(a + 8, 2)) == 77 else disk
        moves.append(("write" if e.reg("D1") & 0xFF else "read", "Maps" if file is maps else "Saved Games", at[0], n))
        if len(moves) == fault[0]:
            return fault[1]
        if not e.reg("D1") & 0xFF:
            e.write(buf, bytes(file[at[0]:at[0] + n]))
        else:
            if len(disk) < at[0] + n:
                disk.extend(bytes(at[0] + n - len(disk)))
            disk[at[0]:at[0] + n] = e.read(buf, n)
        at[0] += n
        return 0

    def create_file(e, a):
        disk.clear()
        at[0] = 0
        return 0

    def open_file(e, a):
        e.write(e.u32(a), w16(88))
        at[0] = 0
        return 0

    def end_of_file(e, a):
        e.write(e.u32(a), len(disk).to_bytes(4, "big"))
        return 0

    def text(e, ptr):
        return e.read(ptr, 160).split(b"\0")[0].decode("mac_roman")

    def labyrinth(e):
        log.append(("labyrinth", s32(e.arg(0))))
        e.write(e.arg(1), w16(m.exit[0]) + w16(m.exit[1]))

    def get_resource(word):
        sp = emu.reg("SP")
        emu.write(sp + 6, emu.alloc(resource.to_bytes(4, "big")).to_bytes(4, "big"))
        emu.set_reg("SP", sp + 6)

    def release_resource(word):
        emu.set_reg("SP", emu.reg("SP") + 4)

    resource, traps = emu.alloc(dpin), {w: emu.handlers.get(w) for w in (0xA9A0, 0xA9A3)}
    emu.handlers[0xA9A0], emu.handlers[0xA9A3] = get_resource, release_resource
    long = lambda e, k: s32(e.arg(k))                                                    # noqa: E731
    with Patched(emu) as pt:
        for a, n in ((WORLD_PTR, 4), (LEVEL_PTR, 4), (A5 - 0x1ADC, 4), (A5 - 0x1AD8, 6), (A5 - 0x1B9C, 4), (A5 - 0x9B4, 4),
                     (A5 - 0x650, 256), (A5 - 0x8EC, 1), (A5 - 0x6FA, 2), (A5 - 0x104A + 0x510, 2)):
            pt.keep(a, n)
        for a, ptr in ((WORLD_PTR, world), (LEVEL_PTR, level), (A5 - 0x1ADC, head), (A5 - 0x1B9C, device), (A5 - 0x9B4, routes)):
            emu.write(a, ptr.to_bytes(4, "big"))
        emu.write(A5 - 0x1AD8, w16(-1) + w16(77) + w16(88))
        pt.hook("JT 57", pascal(8, set_pos))
        pt.hook("CODE 1 @8422", pascal(10, transfer))      # JT 46 and JT 47 meet here, D1 = 0 to read
        pt.hook("JT 54", pascal(6, end_of_file))
        pt.hook("JT 50", pascal(14, create_file))
        pt.hook("JT 44", pascal(10, open_file))
        pt.hook("JT 277", lambda e: 0)
        pt.hook("JT 199", lambda e: log.append(("fade", long(e, 0), long(e, 1))))
        pt.hook("JT 135", lambda e: log.append(("black",)))
        pt.hook("JT 132", lambda e: log.append(("blit",)))
        pt.hook("JT 134", lambda e: log.append(("draw",)))
        pt.hook("JT 153", lambda e: log.append(("release",)))
        pt.hook("JT 154", lambda e: log.append(("shapes",)))
        pt.hook("JT 117", lambda e: log.append(("close windows",)))
        pt.hook("JT 116", lambda e: log.append(("windows",)))
        pt.hook("CODE 2 @4134", lambda e: 0)
        pt.hook("JT 110", lambda e: log.append(("row", long(e, 0))))
        pt.hook("JT 131", lambda e: log.append(("title", e.read(e.arg(0) + 1, e.read(e.arg(0), 1)[0]).decode("mac_roman"))))
        pt.hook("JT 112", lambda e: log.append(("post", text(e, e.arg(0)))))
        pt.hook("JT 250", lambda e: log.append(("cell", *(s16(e.read(e.arg(0) + k, 2)) for k in (0, 2)), e.read(A5 - 0x8EC, 1)[0])))
        pt.hook("CODE 2 @19392", lambda e: log.append(("sound", *(long(e, k) for k in range(5)))))
        pt.hook("JT 265", lambda e: log.append(("alert", *(long(e, k) for k in range(4)))))
        pt.hook("JT 164", labyrinth)
        pt.hook("JT 241", lambda e: log.append(("spawn", e.u32(e.arg(0)), e.u32(e.arg(0) + 4), long(e, 1))))
        pt.hook("JT 18", lambda e: log.append(("free route", e.arg(0) & 0xFF)))
        pt.hook("JT 162", lambda e: None)
        pt.hook("JT 158", lambda e: log.append(("remove object", long(e, 0))))
        strings = {}

        def string(e):                                     # JT 271 Pascal into a buffer, JT 272 C likewise
            s = string_list(e.arg(1)) if e.arg(1) not in strings else strings[e.arg(1)]
            strings[e.arg(1)] = s
            return s[long(e, 2)].encode("mac_roman")

        pt.hook("JT 271", lambda e: (e.write(e.arg(0), bytes((len(string(e)),)) + string(e) + b"\0"), e.arg(0))[1])
        pt.hook("JT 272", lambda e: (e.write(e.arg(0), string(e) + b"\0"), e.arg(0))[1])
        pt.hook("JT 348", lambda e: e.write(e.arg(0), text(e, e.arg(1)).replace("%P", e.read(
            e.arg(2) + 1, e.read(e.arg(2), 1)[0]).decode("mac_roman")).encode("mac_roman") + b"\0"))
        point = emu.alloc(8)

        emu.call("CODE 2 @9262")
        m.create()
        if disk != m.file or len(disk) != 258340:
            wrong.append(("a new file", len(disk), len(m.file), [k for k in range(min(len(disk), len(m.file))) if disk[k] != m.file[k]][:6]))
        live = False
        for step in range(400):
            if wrong:
                break
            log.clear(), m.log.clear(), moves.clear()
            named = [k for k in range(8) if m.head[128 * k]]
            what = rng.choice(["change"] * 8 + ["save", "save", "revert", "load", "new", "delete", "repair"]) if live else "new"
            m.exit = (rng.randrange(1, 31), rng.randrange(1, 31))
            m.scratch = b"\0" * 6
            if live:                                       # play a little: scribble on the world, the player and the automap
                for _ in range(6):
                    k = rng.randrange(500)
                    o = 0x3D8 + 16 * k
                    m.w[o + 8:o + 14] = rng.randbytes(6)
                    m.w[o:o + 8] = l32(rng.randrange(1024, 31000)) + l32(rng.randrange(1024, 31000))
                    m.put(m.w, o + 14, rng.choice((-2, -1, -1)))
                m.w[0x2318 + rng.randrange(128)] = rng.randrange(256)
                m.put(m.p, 0x60, rng.randrange(1, 500))
                m.put(m.p, 0x142, rng.choice((0, 30)))
                m.put(m.p, 0x1A8, rng.choice((0, 3, 11, 12, _s16(m.p, 0x1A8))))
                m.put(m.p, 0x144, 5, rng.choice((0, 7)))
                n = min(rng.randrange(0, 13), _s16(m.w, 0))
                m.put(m.p, 0x216, n)
                for k in range(n):
                    m.put(m.p, 0x218 + 16 * k, k)
                    m.p[0x21A + 16 * k:0x21C + 16 * k] = bytes((1, rng.choice((255, k))))
                m.put(m.p, 0x2D8, rng.randrange(0, 4) if n else 0)
                for k in range(_s16(m.p, 0x2D8)):
                    m.put(m.p, 0x2DA + 16 * k + 10, 480 + k)
                    m.put(m.p, 0x2DA + 16 * k + 14, rng.randrange(n))
                emu.write(p, bytes(m.p))
                emu.write(world, bytes(m.w))
            if what == "new":
                live = True
                emu.call("JT 78")
                title = emu.read(head + 128 * _s16(emu.read(p + 4, 2), 0), 128)
                if not title.startswith(b"\x0DUntitled Game"):
                    wrong.append(("the new game's name", title[:20]))
                m.new_game(title, credits)
            elif what == "load" and named:
                k = rng.choice(named)
                emu.call("CODE 2 @7854")                    # JT 76 forgets the level before it loads
                m.level = -1
                emu.call("JT 77", k)
                m.load(k)
            elif what == "revert":
                emu.call("CODE 2 @6976")
                m.revert()
            elif what == "save":
                k, name = rng.randrange(8), bytes((9,)) + rng.randbytes(127)
                emu.call("JT 79", k, emu.alloc(name))
                m.save(k, name)
            elif what == "delete" and len(named) > 1:
                k = rng.choice(named)
                emu.call("JT 82", k)
                m.set_name(k, emu.read(head + 128 * k, 128))
                if m.head[128 * k]:
                    wrong.append(("a deleted name", k))
                m.write(0, m.head)
            elif what == "repair":
                if rng.random() < 0.6:                     # lose the end of the file
                    cut = 30540 + 9112 * rng.randrange(25, (len(disk) - 30540) // 9112 + 1) + rng.choice((0, 100))
                    del disk[cut:], m.file[cut:]
                emu.call("CODE 2 @10492")
                m.repair()
                if not any(m.head[128 * k] for k in range(8)) or _tdiv(len(disk) - 30540, 9112) <= max(
                        m.blk(9, j) for j in range(25)):
                    live = False                           # the live game's own blocks went too: start again
            elif what == "change":
                to = rng.choice((m.level, 24, 13, 16, 17, *[rng.randrange(25)] * 4))
                q = [(rng.randrange(1, 31) << 10) + 512, (rng.randrange(1, 31) << 10) + 512]
                face, line, snd = rng.choice((-1, -1, -1, 320)), m.lines[rng.choice((15, 16, 17))], rng.random() < 0.5
                emu.write(point, l32(q[0]) + l32(q[1]))
                what = "stay" if to == m.level != 24 else "change"
                emu.call("JT 80", to, point, face, emu.alloc(line.encode("mac_roman") + b"\0"), int(snd))
                m.change(to, q, face, line, snd)
            else:
                continue
            steps[what] = steps.get(what, 0) + 1
            bad = []
            for name, got, want in (("the file", disk, m.file), ("the table", emu.read(head, 1780), m.head),
                                    ("the player", emu.read(p, 2876), m.p), ("the world", emu.read(world, 9112), m.w),
                                    ("the level", emu.read(level, 16834), m.lv)):
                if what == "repair" and name != "the table" and name != "the file":
                    continue
                if name == "the player":                   # a freed record's last three words are stack leftovers
                    got, want = bytearray(got), bytearray(want)
                    for k in range(256):
                        for b in (got, want):
                            if b[0x33C + 8 * k:0x33E + 8 * k] == b"\xFF\xFF":
                                b[0x33E + 8 * k:0x344 + 8 * k] = bytes(6)
                if name == "the file" and bytes(got) != bytes(want):
                    for k in range(9):                     # so are the copies saved to the file
                        for j in range(256):
                            o = 2876 * k + 0x6F4 + 0x33C + 8 * j
                            if got[o:o + 2] == b"\xFF\xFF":
                                want[o + 2:o + 8] = got[o + 2:o + 8]
                if bytes(got) != bytes(want):
                    diff = [k for k in range(min(len(got), len(want))) if got[k] != want[k]]
                    bad.append((name, len(got), len(want), len(diff), [(hex(k), got[k], want[k]) for k in diff[:6]]))
            if what not in ("save", "delete", "repair"):
                dev = emu.read(device + 0x14, 12)
                got = [int.from_bytes(dev[:4], "big"), int.from_bytes(dev[4:8], "big"), _s16(dev, 8), _s16(dev, 10)]
                if got != m.device or _s16(emu.read(A5 - 0x1AD8, 2), 0) != m.level:
                    bad.append(("the input record", got, m.device))
            if log != m.log:
                bad.append(("log", list(log), list(m.log)))
            if bad:
                wrong.append((step, what, bad))
        # every read and write of every command failing in turn: what is shown, and where the command stops
        faults, lost, tried = [], [], 0
        index = {-61: 9, -46: 9, -45: 9, -44: 9, -34: 7, -33: 7}
        for code in range(-130, 2):
            if s16(w16(emu.call("CODE 2 @10790", code)["d0"])) != index.get(code, 6):
                faults.append(("STR# 128 index", code))
        back = emu.alloc(b"Back\0")
        for what in ("new", "load", "revert", "save", "change", "old version"):
            usual = None
            for nth in range(12):
                fault[0] = 0
                emu.write(A5 - 0x1AD8, w16(-1))
                emu.call("CODE 2 @9262")
                emu.call("JT 78")                          # a game in slot 0, on level 0
                if what == "old version":
                    disk[0x6F4:0x6F6] = w16(11)
                    emu.call("CODE 2 @7854")
                log.clear(), moves.clear()
                fault[:] = nth, rng.choice((-34, -36, -44, -61))
                emu.write(point, l32(5632) + l32(5632))
                name = emu.alloc(bytes((4,)) + b"Full" + bytes(123))
                was = emu.read(p + 4, 2)
                got = {"new": lambda: emu.call("JT 78"), "load": lambda: emu.call("CODE 2 @7854") and emu.call("JT 77", 0),
                       "old version": lambda: emu.call("JT 77", 0), "revert": lambda: emu.call("CODE 2 @6976"),
                       "save": lambda: emu.call("JT 79", 3, name), "change": lambda: emu.call("JT 80", 5, point, -1, back, 1)}[what]()
                fault[0], done, calls = 0, got["d0"] & 0xFF, moves[:]
                alerts = [x for x in log if x[0] == "alert"]
                if what == "old version":                  # a player record that does not start with 12
                    if alerts != [("alert", 1, 128, 6, -1)] or done or len(calls) != 1:
                        faults.append((what, alerts, done, calls))
                    break
                if nth == 0:
                    usual = calls
                    if alerts or what in ("new", "load", "save") and not done:
                        faults.append((what, "without a fault", alerts, done))
                    continue
                if nth > len(usual):
                    break
                tried += 1
                side, file = usual[nth - 1][:2]
                fatal = file == "Maps" or what == "revert" or what == "change" and side == "read"
                want = ("alert", 0 if fatal else 1, 128, 10 if file == "Maps" else index.get(fault[1], 6), fault[1])
                good = alerts[:1] == [want]
                if not fatal:                              # ALRT 128 only offers Quit, so nothing after it matters
                    world_block = what == "save" and nth == 1
                    good &= len(alerts) == 1 and calls == (usual if world_block else usual[:nth])
                    if what in ("new", "load", "save"):
                        good &= bool(done) == world_block
                    if what == "change":                   # faded out and black, and the player still on level 0
                        good &= log[:2] == [("fade", 0, 16), ("black",)] and log[-1] == want and s16(emu.read(A5 - 0x1AD8, 2)) == 0
                    if what == "save":
                        good &= s16(emu.read(p + 4, 2)) == (s16(was) if nth == 2 else 3)
                    if world_block:                        # the save goes on without its world block; the next start removes it
                        kept = emu.read(head + 3 * 128, 5)
                        log.clear()
                        emu.call("CODE 2 @10492")
                        lost.append(kept == b"\4Full" and emu.read(head + 3 * 128, 1) == b"\0" and log == [("alert", 1, 128, 15, -1)])
                if not good:
                    faults.append((what, nth, usual[nth - 1], want, log[-6:], done, len(calls), len(usual)))
        report(faults, f"{tried} reads and writes failing in turn, and all codes: which alert, and where each command stops")
        report([] if lost == [True] else [lost], "a save whose world block cannot be written is kept, reported as saved, and removed at the next start")

        # the first start, with no Saved Games file yet: each step of making one failing in turn
        ops, made, exists = [], [0, 0], [False]

        def step_of(name, fn):
            def run(e, a=None):
                ops.append(name)
                return made[1] if len(ops) == made[0] else fn(e, a)
            return run

        def open_either(e, a):                             # OpenDF: Maps is there, Saved Games only once it is made
            maps_file = e.u32(a) == A5 - 0x1AD6
            if not maps_file and not exists[0]:
                return -43
            e.write(e.u32(a), w16(77 if maps_file else 88))
            at[0] = 0
            return 0

        def make(e, a):
            exists[0] = True
            return create_file(e, a)

        def delete(e, a):
            log.append(("delete", e.read(e.u32(a + 2) + 1, e.read(e.u32(a + 2), 1)[0]).decode("mac_roman")))
            exists[0] = False
            return 0

        for target, size, name, fn in (("JT 57", 8, "seek", set_pos), ("CODE 1 @8422", 10, "write", transfer),
                                       ("JT 50", 14, "create", make), ("JT 44", 10, "open", open_either)):
            pt.hook(target, pascal(size, step_of(name, fn)))
        pt.hook("JT 277", step_of("flush", lambda e, a: 0))
        pt.hook("JT 45", pascal(2, lambda e, a: log.append(("close", s16(e.read(a, 2)))) or 0))
        pt.hook("JT 51", pascal(6, delete))
        pt.hook("JT 27")
        fault[0], bad, tried = 0, [], 0
        usual = ["open", "open", "create", "open", "seek", "write", "flush", "write", "seek", "write", "seek", "write", "flush"]
        for nth in range(len(usual) + 1):
            for code in (-33, -34, -36, -44, -45, -46, -49, -61) if nth else (0,):
                ops.clear(), log.clear(), moves.clear()
                made[:], exists[0] = (nth, code), False
                emu.write(A5 - 0x1AD8, w16(-1) * 3)
                emu.call("CODE 2 @6458")
                got = (ops[:], log[:], s16(emu.read(A5 - 0x1AD4, 2)), exists[0])
                tried += nth > 0
                alert = ("alert", 0, 128, 16 if code in (-44, -45, -46, -61) else 8, code)
                if nth in (1, 2):                          # Maps, or a Saved Games file that is there but will not open
                    want = ("alert", 0, 128, 11 if nth == 1 else index.get(code, 6), code)
                    good = log[0] == want and (nth == 1 or "create" not in ops)
                elif nth in (0, 8):                        # the second write's result is not looked at
                    good = got == (usual, [], 88, True) and len(disk) == 258340
                elif nth == 3:
                    good = got == (usual[:3], [alert], -1, False)
                else:                                      # closed and deleted, then the fatal alert
                    ref = -1 if nth == 4 else 88
                    good = log == [("close", ref), ("delete", "Saved Games"), alert] and got[2:] == (-1, False)
                    good &= ops[:nth] == usual[:nth] and (len(ops) == nth)
                if not good:
                    bad.append((nth, code, *got))
        report(bad, f"making the Saved Games file at the first start: its 13 steps failing in turn, {tried} cases: which alert, "
                    f"and the half-made file closed and deleted")
    for w, h in traps.items():
        if h is None:
            del emu.handlers[w]
        else:
            emu.handlers[w] = h
    report(wrong, f"a new Saved Games file, then {sum(steps.values())} commands "
                  f"({', '.join(f'{n} {w}' for w, n in sorted(steps.items()))}): file, table, player, world, level and calls")
    return report.ok


def check_small_rules(emu: PidEmulator) -> bool:
    """Door commands, level exits, save runes, crystal speech, the arena's way out, record copies and the swarm."""
    rng, report, log, draws, p = random.Random(15020), Report(), [], [], new_player(emu)
    maps = (ROOT / "data/hfs/Pathways_1995/Maps").read_bytes()
    level, world, text = emu.alloc(16834), emu.alloc(9112), string_list(2005)
    long = lambda e, k: s32(e.arg(k))                                                    # noqa: E731
    cell = lambda x, y: level + 450 + 16 * (32 * y + x)                                  # noqa: E731

    def point(e, at):
        return e.u32(at), e.u32(at + 4)

    with Patched(emu) as pt:
        for at, n in ((WORLD_PTR, 4), (LEVEL_PTR, 4), (A5 - 0xA2E, 1), (A5 - 0x75A, 0x62)):
            pt.keep(at, n)
        emu.write(WORLD_PTR, world.to_bytes(4, "big"))
        emu.write(LEVEL_PTR, level.to_bytes(4, "big"))
        pt.hook("JT 163", lambda e: log.append(("sound at", *point(e, e.arg(0)), *(long(e, k) for k in (1, 2, 3)))))
        pt.hook("JT 80", lambda e: log.append((long(e, 0), *point(e, e.arg(1)), long(e, 2),
                                               e.read(e.arg(3), 99).split(b"\0")[0].decode("mac_roman"), long(e, 4) & 0xFF)))
        pt.hook("JT 272", lambda e: (e.write(e.arg(0), text[long(e, 2)].encode("mac_roman") + b"\0"), e.arg(0))[1])
        pt.hook("JT 95", lambda e: log.append(("sound", *(long(e, k) for k in range(5)))))
        pt.hook("JT 92", lambda e: log.append(("talk", long(e, 0))))
        pt.hook("JT 237", lambda e: log.append(("hit", *(long(e, k) for k in range(4)))))
        pt.hook("JT 150", lambda e: draws.append(rng.randrange(65536)) or draws[-1])
        busy = [0]
        pt.hook("JT 96", lambda e: busy.pop() if len(busy) > 1 else busy[0])
        reset_player(emu, p)

        # door commands: CODE 7 @15020
        rates, wrong, n = [[s16(emu.read(A5 - 0x8E0 + 16 * t + 2 * k, 2)) for k in range(8)] for t in range(7)], [], 0
        for lv in range(25):
            data = maps[16834 * lv:16834 * lv + 16834]
            emu.write(level, data)
            for d in range(-1, 15):
                door = [_s16(data, 0x9E + 8 * d + 2 * k) for k in range(4)] if d >= 0 else None
                if door and (door[2] == -1 or not 0 <= door[3] < 7):
                    continue
                for state in (0, 1, 2):
                    for gap in (0, 500, 1024):
                        for order in (0, 1, 2):
                            log.clear()
                            emu.write(world + 0x39C, (w16(state) + w16(gap)) * 15)
                            emu.call("CODE 7 @15020", d, order)
                            want = [state, gap] * 15
                            heard = []
                            if d >= 0:
                                want[2 * d] = order
                                at = [(v << 10) + 512 for v in door[:2]]
                                if order == 1 and gap == 1024:
                                    heard = [("sound at", *at, rates[door[3]][3], 2, 1)]
                                elif order == 2 and gap == 0:
                                    heard = [("sound at", *at, rates[door[3]][4], 2, 1)]
                            got = [s16(emu.read(world + 0x39C + 2 * k, 2)) for k in range(30)]
                            n += 1
                            if got != want or log != heard:
                                wrong.append((lv, d, state, gap, order, log[:], heard))
        report(wrong, f"CODE 7 @15020: {n} door commands on every level's doors")

        # the way to another level: CODE 6 @7820; may the game be saved here: CODE 6 @7452
        wrong, n, runes, yes = [], 0, [], 0
        for lv in range(25):
            data = maps[16834 * lv:16834 * lv + 16834]
            emu.write(level, data)
            emu.write(p + 0x54, w16(lv))
            for k in range(20):
                way = [_s16(data, 0x116 + 8 * k + 2 * j) for j in range(4)]
                if way[0] not in (0, 1, 2, 3):
                    continue
                log.clear()
                x, y = rng.randrange(1, 31), rng.randrange(1, 31)
                emu.write(p + 0x56, l32((x << 10) + rng.randrange(1024)) + l32((y << 10) + rng.randrange(1024)))
                old = emu.read(cell(x, y) + 14, 2)
                emu.write(cell(x, y) + 15, bytes((k,)))
                emu.call("CODE 6 @7820")
                emu.write(cell(x, y) + 14, old)
                n += 1
                want = [(way[1], (way[2] << 10) + 512, (way[3] << 10) + 512, -1, text[(15, 16, 17, 17)[way[0]]], int(way[0] > 1))]
                if log != want:
                    wrong.append((lv, k, log[:], want))
            marks = [(x, y) for y in range(32) for x in range(32) if _sector(data, x, y)[0] == 9]
            for _ in range(24):
                x, y = rng.choice(marks) if marks and rng.random() < 0.7 else (rng.randrange(2, 30), rng.randrange(2, 30))
                x, y = (min(30, max(1, v + rng.randrange(-2, 3))) for v in (x, y))
                code = rng.random() < 0.2
                emu.write(A5 - 0xA2E, bytes((code,)))
                emu.write(p + 0x56, l32((x << 10) + rng.randrange(1024)) + l32((y << 10) + rng.randrange(1024)))
                got = bool(emu.call("CODE 6 @7452")["d0"] & 0xFF)
                want = code and lv not in (13, 24) or any(abs(x - a) < 2 and abs(y - b) < 2 for a, b in marks)
                yes += want
                if got != want:
                    runes.append((lv, x, y, code, got))
        report(wrong, f"CODE 6 @7820: all {n} level_change_list entries")
        report(runes, f"CODE 6 @7452: {25 * 24} places to save, {yes} allowed")

        # the crystal's first word: CODE 6 @8056
        wrong = []
        for _ in range(300):
            kind, body, playing = rng.randrange(16), rng.choice((0, 5, 127, 128, 200)), rng.choice((0, 0, 1))
            emu.write(p + 0x56, l32(5 << 10) + l32(6 << 10))
            emu.write(cell(5, 6) + 14, bytes((kind | rng.randrange(16) << 4, body)))
            log.clear()
            busy[:] = [0, *([1] * rng.randrange(1, 4) if playing else [])]
            got = emu.call("CODE 6 @8056")["d0"] & 0xFF
            talks = kind == 6 and body < 128
            want = [("sound", 10540, 0, 0, 0, 0)] * (not playing) + [("talk", body)] if talks else []
            if log != want or got != talks:
                wrong.append((kind, body, playing, got, log[:], want))
        report(wrong, "CODE 6 @8056: 300 uses of the Yellow Crystal in cells of every type")

        # the arena's way out: JT 167
        wrong = []
        for wave in range(13):
            for out in (0, 1):
                log.clear()
                emu.write(p + 0x1A8, w16(wave))
                emu.write(p + 0x13A, w16(7) + w16(8) + w16(9) + w16(10))
                emu.call("JT 167", out)
                got = emu.read(cell(14, 13) + 14, 2), emu.read(p + 0x13A, 8), log[:]
                want = (bytes((3 if out else 1, wave == 12)), (w16(0) + w16(8) + w16(9) + w16(0)) if out else w16(7) + w16(8) + w16(9) + w16(10),
                        [("sound at", 14 * 1024 + 512, 13 * 1024 + 512, 10680, 1, 0)] if out else [])
                if got != want:
                    wrong.append((wave, out, got, want))
        report(wrong, "JT 167: the arena exit, opened and closed after each wave")

        # copying records between the player and the world: CODE 6 @6098
        wrong, moved, a = [], 0, p + 0x33C
        boxes = [k for k in range(71) if s16(emu.read(CATALOG + 16 * k + 12, 2)) > 0]
        others = [k for k in range(71) if k not in boxes]

        def grow(recs, depth):                             # a sibling chain with contents; returns its first record
            first = prev = -1
            for _ in range(rng.randrange(1, 4)):
                free = [k for k, r in enumerate(recs) if r[0] == -1]
                if len(free) < 4:
                    break
                k = rng.choice(free)
                box = depth < 3 and rng.random() < 0.5
                recs[k] = [rng.choice(boxes if box else others), rng.randrange(4), -1, -1]
                if box:
                    if rng.random() < 0.8:
                        recs[k][2] = grow(recs, depth + 1)
                else:
                    recs[k][2] = rng.randrange(-1, 40)
                if prev == -1:
                    first = k
                else:
                    recs[prev][3] = k
                prev = k
            return first

        def copy(src, dst, at, alone):
            first = prev = -1
            while at != -1:
                k, r = next(k for k, x in enumerate(dst) if x[0] == -1), src[at]
                dst[k] = r[:]
                if prev == -1:
                    first = k
                else:
                    dst[prev][3] = k
                if r[0] in boxes and r[2] != -1:
                    dst[k][2] = copy(src, dst, r[2], False)
                src[at] = [-1, *r[1:]]
                prev, at = k, r[3]
                if alone:
                    break
            return first

        for _ in range(500):
            mine = [[-1, 0, 0, 0] for _ in range(256)]
            theirs = [[-1, 0, 0, 0] for _ in range(40)]
            up = rng.random() < 0.5                        # world to player
            src, dst = (theirs, mine) if up else (mine, theirs)
            for k in rng.sample(range(len(dst)), rng.randrange(0, 9)):
                dst[k] = [12, 1, 2, -1]
            start = grow(src if up else src, 0)
            if sum(r[0] != -1 for r in src) + sum(r[0] != -1 for r in dst) > 38:
                continue
            for base, recs in ((a, mine), (world + 0x1E4, theirs)):
                emu.write(base, b"".join(w16(v) for r in recs for v in r))
            alone, same = rng.random() < 0.5, rng.random() < 0.05
            ends = (world + 0x1E4, a) if up else (a, world + 0x1E4)
            got = s16(w16(emu.call("CODE 6 @6098", start, ends[0], ends[0] if same else ends[1], int(alone))["d0"]))
            want = start if same else copy(src, dst, start, alone)
            moved += 1
            after = [[s16(emu.read(base + 8 * k + 2 * j, 2)) for j in range(4)] for base, recs in ((a, mine), (world + 0x1E4, theirs))
                     for k in range(len(recs))]
            if got != want or after != mine + theirs:
                bad = [(k, x, y) for k, (x, y) in enumerate(zip(after, mine + theirs)) if x != y]
                wrong.append((up, alone, same, got, want, bad[:4]))
        report(wrong, f"CODE 6 @6098: {moved} items and chains moved between the player and the world")

        # the swarm: JT 25 and JT 23
        kinds = [[s16(emu.read(A5 - 0x77A + 16 * k + 2 * j, 2)) for j in range(7)] for k in (0, 1)]
        emu.write(A5 - 0x6FA, w16(0))
        flies, wrong, bites, gone = [], [], 0, 0
        for step in range(900):
            log.clear(), draws.clear()
            if rng.random() < 0.3:
                kind = rng.randrange(2)
                emu.call("JT 25", kind)
                bites += 1
                side = draws[1] & 1
                want = [("sound", kinds[kind][4], 1, 0, 0, 128 if side else -128), ("hit", 64, kinds[kind][6], -1, 22 + kind)]
                used = 2
                if len(flies) < 6:
                    flies.append([kind, side, 0 if side else 65536, ((draws[2] >> 8 | draws[3]) & 255) << 8, 0, 0])
                    used = 4
                if len(draws) != used:
                    wrong.append((step, "draws", len(draws), used))
            else:
                dt, want, left = rng.choice((1, 2, 3, 5, 8, 20)), [], []
                emu.call("JT 23", dt)
                for f in flies:
                    rec = kinds[f[0]]
                    f[2] += dt * rec[5] * (1 if f[1] else -1)
                    if not 0 <= f[2] <= 65536:
                        gone += 1
                        continue
                    f[5] += dt
                    if f[5] > rec[3]:
                        f[5], f[4] = 0, (f[4] + 1) % rec[2]
                    left.append(f)
                flies = left
            raw = emu.read(A5 - 0x75A, 0x62)
            got = [[_s16(raw, 16 * k), raw[16 * k + 2], s32(int.from_bytes(raw[16 * k + 4:16 * k + 8], "big")),
                    int.from_bytes(raw[16 * k + 8:16 * k + 12], "big"), _s16(raw, 16 * k + 12), _s16(raw, 16 * k + 14)]
                   for k in range(_s16(raw, 0x60))]
            if got != flies or log != want:
                wrong.append((step, got, flies, log[:], want))
                break
        report(wrong, f"JT 25 and JT 23: {bites} swarm bites and {900 - bites} moves, {gone} flew off")

        # doors move: CODE 7 @15230; a trigger's four neighbours: JT 252; each level's floor texture: JT 170
        wrong, n, asked, odd = [], 0, 0, []
        for lv in range(25):
            data = maps[16834 * lv:16834 * lv + 16834]
            emu.write(level, data)
            emu.write(p + 0x54, w16(lv))
            tex = emu.call("JT 170")["d0"] & 0xFFFF
            art = next(k for top, k in ((5, 0), (6, 1), (12, 2), (13, 3), (15, 7), (19, 4), (23, 6), (24, 5)) if lv <= top)
            if tex != 0x1043 + art:                        # resource 195 + art
                odd.append((lv, hex(tex)))
            doors = [[_s16(data, 0x9E + 8 * d + 2 * k) for k in range(4)] for d in range(15)]
            for _ in range(12):
                t3 = [[rng.choice((0, 1, 2, 2, 1, 5)), rng.choice((0, 1, 12, 512, 1000, 1023, 1024, rng.randrange(1025)))] for _ in range(15)]
                emu.write(world + 0x39C, b"".join(w16(v) for r in t3 for v in r))
                for _ in range(6):
                    dt = rng.choice((1, 2, 3, 4, 4, 6, 14))
                    emu.call("CODE 7 @15230", dt)
                    for d, r in zip(doors, t3):
                        if d[2] == -1:
                            continue
                        rate = rates[d[3]]
                        if r[0] == 1:
                            r[1] -= rate[5] * dt
                            if r[1] < 0:
                                r[:] = [0, 0]
                        elif r[0] == 2:
                            r[1] += rate[6] * dt
                            if r[1] > 1024:
                                r[:] = [0, 1024]
                    n += 1
                    got = [s16(emu.read(world + 0x39C + 2 * k, 2)) for k in range(30)]
                    if got != [v for r in t3 for v in r]:
                        wrong.append((lv, dt, got, t3))
        report(wrong, f"CODE 7 @15230: {n} steps of every level's doors")
        report(odd, "JT 170: the unused floor texture chosen on 25 levels")
        wrong, both, at = [], 0, emu.alloc(4)
        orders = []
        pt.hook("CODE 7 @15020", lambda e: orders.append((long(e, 0), long(e, 1))))
        for lv in range(25):
            data = maps[16834 * lv:16834 * lv + 16834]
            emu.write(level, data)
            for c in range(1024):
                x, y = c & 31, c >> 5
                if _sector(data, x, y)[0] != 4 or not (0 < x < 31 and 0 < y < 31):
                    continue
                asked += 1
                orders.clear()
                emu.write(at, w16(x) + w16(y))
                emu.call("JT 252", at, 1 + lv % 2)
                want = [(a, 1 + lv % 2) for t, a in (_sector(data, x + i, y + j) for i, j in ((-1, 0), (0, 1), (1, 0), (0, -1))) if t == 2]
                both += len(want) > 1
                if orders != want:
                    wrong.append((lv, x, y, orders[:], want))
        report(wrong, f"JT 252: {asked} trigger cells send their command to the doors beside them ({both} to two doors)")

        # Rest's refusals (JT 231), the light after a switch (JT 130) and the step's plumbing (CODE 7 @9982)
        say = [1]
        pt.hook("JT 91", lambda e: log.append(("alert", long(e, 0), long(e, 1))) or say[0])
        for name in ("JT 108", "JT 105", "JT 84"):
            pt.hook(name, lambda e, name=name: log.append((name,)))
        wrong = []
        for k in range(64):
            reset_player(emu, p)
            gem, shots, swarm, poison, full, say[0] = k & 1, k & 2, k & 4, k & 8, k & 16, k >> 5
            emu.write(p + 0x139, bytes((gem,)))
            emu.write(p + 0x2D8, w16(shots))
            emu.write(p + 0x142, w16(swarm))
            emu.write(p + 0x13E, w16(poison))
            emu.write(p + 0x60, w16(50 if full else 49) + w16(50))
            emu.write(p + 0x194, w16(333))
            log.clear()
            emu.call("JT 231")
            n = 3 if poison else 12 if swarm else 1 if shots else 11 if gem else -1
            rest = [("JT 108",), ("JT 105",), ("JT 84",)]
            want = [("alert", 0, n)] if n != -1 else [("alert", 1, 2)] * bool(full) + rest * (not full or say[0])
            if log != want or s16(emu.read(p + 0x194, 2)) != (0 if rest[0] in want else 333):
                wrong.append((k, log[:], want))
        report(wrong, "JT 231: Rest allowed or refused in all 64 states")

        wrong, show = [], lambda what: lambda e: log.append((what,))                     # noqa: E731
        for at_, what in (("JT 138", "size"), ("JT 134", "draw"), ("JT 132", "show")):
            pt.hook(at_, show(what))
        pt.hook("JT 202", lambda e: log.append(("tint", long(e, 0))))
        pt.keep(A5 - 0x152E, 2)
        for was in (3, 5, 7):
            for goggles in (0, 1):
                for torch in (0, 1):
                    reset_player(emu, p)
                    emu.write(p + 0x132, bytes((goggles,)))
                    emu.write(p + 0x135, bytes((torch,)))
                    emu.write(A5 - 0x152E, w16(was))
                    log.clear()
                    emu.call("JT 130")
                    light = 7 if goggles else 5 if torch else 3
                    off = was == 7 and not goggles
                    want = [("size",), ("draw",)] + ([("show",), ("tint", goggles)] if off else [("tint", goggles), ("show",)])
                    if log != want or s16(emu.read(A5 - 0x152E, 2)) != light:
                        wrong.append((was, goggles, torch, log[:], want))
        report(wrong, "JT 130: the light and tint after 12 switches")

        wrong, dev = [], {}
        put = lambda e, at, q: e.write(at, l32(q[0]) + l32(q[1]))                        # noqa: E731
        pt.hook("JT 5", lambda e: dev["turn"])
        pt.hook("JT 4", lambda e: put(e, e.arg(0), dev["to"]))
        pt.hook("CODE 7 @11914", lambda e: (log.append(("step", *point(e, e.arg(0)), *point(e, e.arg(1)))), put(e, e.arg(1), dev["end"]))[1])
        pt.hook("JT 6", lambda e: log.append(("vbl", *point(e, e.arg(0)))))
        pt.hook("JT 250", lambda e: log.append(("cell", e.u32(e.arg(0)) >> 16, e.u32(e.arg(0)) & 0xFFFF)))
        for _ in range(60):
            old = [rng.randrange(2000, 30000) for _ in range(2)]
            dev = {"turn": rng.randrange(512), **{k: [v + rng.randrange(-400, 401) for v in old] for k in ("to", "end")}}
            put(emu, p + 0x56, old)
            log.clear()
            emu.call("CODE 7 @9982")
            new = [v >> 10 for v in dev["end"]]
            want = [("step", *old, *dev["to"]), ("vbl", *dev["end"])] + [("cell", *new)] * (new != [v >> 10 for v in old])
            if log != want or emu.read(p + 0x56, 10) != l32(dev["end"][0]) + l32(dev["end"][1]) + w16(dev["turn"]):
                wrong.append((old, dev, log[:], want))
        report(wrong, "CODE 7 @9982: 60 player steps, constrained, handed back, and the new cell entered")
    return report.ok


def lfsr_step(s: int) -> int:
    return s >> 1 ^ (0xB400 if s & 1 else 0)


class SceneModel:
    """JT 197's drawing loop and its three drawers: CODE 5 @11164, @5038, @5708, @6398."""

    def __init__(self, s1, s2, pixels, banks, width, height, low):
        self.s1, self.s2, self.px, self.banks = s1, s2, pixels, banks      # s1, s2: lists of dicts and lists
        self.w, self.h, self.low, self.seed, self.drawn = width, height, low, 1, {}
        self.fb = [bytearray(width) for _ in range(height)]                # one entry per block in low detail

    def rows(self, bank, shade):                           # the band's two remap rows and the fraction
        b = shade >> 16
        near = min(b, 15)
        far = min(near + 1, 15) if b < 15 else 15
        return self.banks[bank][256 * near:256 * near + 256], self.banks[bank][256 * far:256 * far + 256], shade & 0xFFFF

    def shape(self, desc):
        s = self.s1[desc & 127]
        if s["class"] != 6 and not s["flags"] & 0x8000 and s["over"] and self.s2[s["shape"]][3] != s["over"]:
            main, patch = self.s2[s["shape"]], self.s2[s["over"]]           # pasted into the wall once (@42)
            for c in range(patch[1]):
                at, frm = main[0] + s["at"] + c * main[2], patch[0] + c * patch[2]
                self.px[at:at + (patch[2] & ~3)] = self.px[frm:frm + (patch[2] & ~3)]
            main[3] = s["over"]
        return s, self.s2[s["shape"]]

    def sprite(self, r, s, main, bank):
        left, right, x0, x1, top, bottom = r[0], r[1], max(r[2], 0), min(r[3], self.w), r[4], r[5]
        if x0 >= x1 or top >= self.h or bottom <= 0 or top >= bottom:
            return
        near, far, part = self.rows(bank, r[8])
        du, dv = _tdiv(main[1] << 16, right - left), _tdiv(main[2] << 16, bottom - top)
        v, state = max(0, -top) * dv, self.seed
        for y in range(max(top, 0), min(bottom, self.h)):
            row = main[0] + (v >> 16) * main[1]
            for x in range(x0, x1):
                t = self.px[row + ((right - 1 - x if s["flags"] & 0x4000 else x - left) * du >> 16)]
                if t and t < 16 and s["flags"] & 0x8000:
                    self.fb[y][x] = self.banks[bank][256 * t + self.fb[y][x]]
                elif t:
                    state = lfsr_step(state)
                    self.fb[y][x] = (far if state < part else near)[t]
            v += dv

    def wall(self, r, s, main, bank, tint):
        left, right, x0, x1, tl, tr, bl, br, shade, dshade, start, length, dnum, den, dden = r
        x0, x1, layer = max(x0, 0), min(x1, self.w), not tint and s["class"] != 6 and s["flags"] & 0x8000
        if not layer and (x0 >= x1 or tl >= bl or tr >= br):
            return
        slope = [_tdiv(a - b << 16, left - right) for a, b in ((tl, tr), (bl, br))]
        state = self.seed
        for i in range(x1 - left):
            x = left + i
            if x >= x0:
                top, bottom = ((y << 16) + i * m + 0x8000 >> 16 for y, m in zip((tl, bl), slope))
                if tint:
                    for y in range(max(top, 0), min(bottom, self.h)):
                        self.fb[y][x] = self.banks[bank][self.fb[y][x]]
                    continue
                near, far, part = self.rows(bank, shade + i * dshade)
                n, d, tw, th = i * dnum, den + i * dden, main[1], main[2]
                u = tw * start + (_tdiv(tw * length * n, d) if d < 0 and d < n else tw * length - 1)
                col, dv = main[0] + (u >> 16) * th, _tdiv(th << 16, bottom - top)
                v, two = max(0, -top) * dv, None
                if layer:
                    y1, x1b, y2, x2b = s["box"]
                    if x1b <= u >> 16 < x2b:
                        over = self.s2[s["over"]]
                        two = over[0] + (over[1] * _tdiv(u - (x1b << 16), x2b - x1b) >> 16) * over[2]
                        dv2, v2 = _tdiv(over[2] - 1 << 16, _tdiv((y2 - y1) * (bottom - top), tw)), 0
                        if top < 0 and v >> 16 >= y1:
                            v2 = over[2] * _tdiv(v - (y1 << 16), y2 - y1)
                for y in range(max(top, 0), min(bottom, self.h)):
                    state = lfsr_step(state)
                    t = self.px[col + (v >> 16)]
                    v += dv
                    if t == 0 and two is not None:
                        t = self.px[two + (v2 >> 16)]
                        v2 += dv2
                    self.fb[y][x] = (far if state < part else near)[t]
        if not tint and not layer:
            self.seed = state

    def draw(self, spans, goggles):
        order = sorted(spans, key=lambda e: (e["type"], e["rec"][2] if e["type"] == 0 else -e["key"] if e["type"] < 3 else 0))
        count = 0
        for e in order:
            if e["type"] == 3 and e["desc"] != 0xFFFF:     # the descriptor is tested first
                break
            count += 1
            if not goggles:
                self.seed = 1
            if e["desc"] == 0xFFFF:
                continue
            if e["type"] and e["mode"] > 3:
                self.wall(e["rec"], None, None, e["mode"], True)
            else:
                s, main = self.shape(e["desc"])
                (self.sprite if e["type"] else self.wall)(e["rec"], s, main, e["mode"], *(() if e["type"] else (False,)))
                kind = "sprite" if e["type"] else "layered wall" if s["flags"] & 0x8000 else "pasted wall" if s["over"] else "wall"
                if e["type"] and s["flags"] & 0x8000:
                    kind = "see-through sprite"
                self.drawn[kind] = self.drawn.get(kind, 0) + 1
                continue
            self.drawn["tint"] = self.drawn.get("tint", 0) + 1
        return count


def check_drawing(emu: PidEmulator) -> bool:
    """CODE 5 @11164: sorting, sprites, walls, layered walls, tints, both details and the goggles' dither."""
    rng, report = random.Random(11164), Report()
    traps = {0xA055: emu.handlers.get(0xA055)}
    emu.handlers[0xA055] = lambda word: None               # StripAddress: 32-bit clean already
    total, wrong, scenes = {}, [], 0
    with Patched(emu) as pt:
        for at, n in ((A5 - 0x17B6, 4), (A5 - 0x17CE, 24), (A5 - 0x17A0, 2), (A5 - 0x175E, 4), (A5 - 0x175A, 6), (A5 - 0x1814, 8)):
            pt.keep(at, n)
        pt.hook("CODE 5 @7536")                            # the floor and ceiling fills: check_backdrop
        pt.hook("CODE 5 @7282")
        banks = [bytes(rng.randrange(256) for _ in range(4096)) for _ in range(6)]
        for at, bank in zip((0x17BA, 0x17C2, 0x17BE, 0x17C6, 0x17CA, 0x17CE), banks):
            emu.write(A5 - at, emu.alloc(bank).to_bytes(4, "big"))
        cache, view, screen = emu.alloc(1024), emu.alloc(0x60), emu.alloc(32)
        emu.write(A5 - 0x17B6, cache.to_bytes(4, "big"))
        pool, order, fb = emu.alloc(0x3C * 24), emu.alloc(4 * 24), emu.alloc(160 * 120)
        emu.write(A5 - 0x175A, pool.to_bytes(4, "big"))
        emu.write(A5 - 0x175E, order.to_bytes(4, "big"))
        for group in range(12):
            # two collections over one set of pixels: 12 sprites in 5 (tag 6), 12 walls in 69 (any other tag)
            s2, pixels = [], bytearray()
            for k in range(14):
                w, h = (rng.choice((8, 12, 20)), 8) if k > 10 else (rng.randrange(9, 60), rng.randrange(24, 60))
                s2.append([len(pixels), w, h, 0])
                kind = rng.randrange(3)
                pixels += bytes(rng.choice((0, 0, rng.randrange(1, 16), rng.randrange(256))) if kind else rng.randrange(256)
                                for _ in range(w * h))
            pixels += rng.randbytes(8192)                  # a layer read past its end lands here
            s1 = []
            for k in range(24):
                base = rng.randrange(11)
                r = {"class": 6 if k < 12 else rng.randrange(1, 6), "shape": base, "over": 0, "at": 0, "box": (0, 0, 0, 0),
                     "flags": rng.choice((0, 0x4000, 0x8000, 0xC000, 0x2000)) if k < 12 else 0}
                if k >= 18:
                    over, (_, w, h, _) = rng.randrange(11, 14), s2[base]
                    r["over"] = over
                    if k < 21:                             # a patch pasted into the wall; 4 walls share shapes 11 to 13
                        if any(x["shape"] == base and x["class"] != 6 for x in s1) or s2[over][1] > w:
                            r["over"] = 0
                        else:
                            r["at"] = h * rng.randrange(w - s2[over][1] + 1) + rng.randrange(h - 8)
                    else:                                  # a window onto the second layer
                        y1, x1 = rng.randrange(h // 2), rng.randrange(w // 2)
                        r.update(flags=0x8000, box=(y1, x1, rng.randrange(y1 + 4, h + 1), rng.randrange(x1 + 2, w + 1)))
                s1.append(r)
            raw1 = b"".join(w16(r["class"]) + w16(r["flags"] - 0x10000 if r["flags"] > 0x7FFF else r["flags"]) + w16(r["shape"]) +
                            w16(r["over"]) + bytes(6) + l32(r["at"]) + b"".join(map(w16, r["box"])) + bytes(6) for r in s1)
            raw2 = b"".join(l32(at) + w16(w) + w16(h) + bytes(8) for at, w, h, _ in s2)
            blob = emu.alloc(w16(0) + l32(16) + l32(16 + len(raw1)) + l32(16 + len(raw1) + len(raw2)) + bytes(2) + raw1 + raw2 + bytes(pixels))
            handle = emu.alloc(blob.to_bytes(4, "big"))
            emu.write(cache + 8 * 5, handle.to_bytes(4, "big"))
            emu.write(cache + 8 * 69, handle.to_bytes(4, "big"))
            for _ in range(9):
                low, goggles = rng.random() < 0.4, rng.random() < 0.3
                W, H, scale = (48, 36, 2) if low else (80, 60, 1)
                m = SceneModel(s1, s2, pixels, banks, W, H, low)
                m.seed = rng.randrange(1, 65536)
                emu.write(A5 - 0x17A0, w16(m.seed - 0x10000 if m.seed > 0x7FFF else m.seed))
                for y in range(H):
                    m.fb[y][:] = rng.randbytes(W)
                emu.write(fb, b"".join(bytes(m.fb[y // scale][x // scale] for x in range(W * scale)) + b"\xEE" * (160 - W * scale)
                                       for y in range(H * scale)))
                emu.write(screen, w16(W) + w16(H) + w16(160) + l32(fb))
                emu.write(view, bytes(0x16) + bytes((goggles, low)) + bytes(0x20))
                spans, keys, lefts = [], rng.sample(range(1, 30000), 24), rng.sample(range(-21, W, 3), 12)
                for k in range(rng.randrange(1, 12)):
                    kind = rng.choice((0, 0, 0, 1, 1, 2, 2))
                    if k == 0 and rng.random() < 0.3:      # at most one: equal keys have no defined order
                        kind = 3
                    left = lefts[k]
                    right = left + rng.randrange(4, 60)
                    top, bottom = rng.randrange(-40, H + 4), rng.randrange(-4, H + 40)
                    shade = rng.randrange(17 << 16)
                    if kind in (1, 2):
                        mode = rng.choice((0, 0, 1, 2, 3, *((4, 5) if kind == 2 else ())))
                        desc = 0xC000 | 5 << 7 | rng.randrange(12)
                        rec = [left, right, left + rng.randrange(3), right - rng.randrange(3), top, bottom if mode < 4 else rng.randrange(-40, H // 2),
                               rng.randrange(H // 2, H + 40), rng.randrange(H // 2, H + 40), shade, 0, 0, 0, 0, 0, 0]
                    else:
                        mode, desc = rng.choice((0, 0, 0, 1, 3)), 0x2000 | 5 << 7 | rng.randrange(12, 24)
                        start = rng.choice((0, rng.randrange(1 << 15)))
                        near, deep, side = rng.randrange(60, 4000), rng.randrange(60, 4000), rng.randrange(20, 3000)
                        rec = [left, right, left + rng.randrange(3), right - rng.randrange(3), rng.randrange(-40, H // 2 - 1),
                               rng.randrange(-40, H // 2 - 1), rng.randrange(H // 2 + 1, H + 40), rng.randrange(H // 2 + 1, H + 40), shade,
                               _tdiv(rng.randrange(17 << 16) - shade, right - left), start, 0x10000 - start, -near,
                               -side * 50 * (right - left) // 60, deep - near]
                    if rng.random() < 0.05:
                        desc = 0xFFFF
                    spans.append({"type": kind, "mode": mode, "desc": desc, "key": keys[k], "rec": rec})
                for k, e in enumerate(spans):
                    emu.write(pool + 0x3C * k, w16(e["type"]) + w16(e["mode"]) + e["desc"].to_bytes(2, "big") + w16(-1) + bytes(4) +
                              l32(e["key"]) + b"".join(map(w16, e["rec"][:8])) + b"".join(map(l32, e["rec"][8:])))
                    emu.write(order + 4 * k, (pool + 0x3C * k).to_bytes(4, "big"))
                emu.write(A5 - 0x1756, w16(len(spans)))
                emu.call("CODE 5 @11164", view, screen)
                count = m.draw(spans, goggles)
                scenes += 1
                for kind, n in m.drawn.items():
                    total[kind] = total.get(kind, 0) + n
                got = emu.read(fb, 160 * H * scale)
                want = b"".join(bytes(m.fb[y // scale][x // scale] for x in range(W * scale)) + b"\xEE" * (160 - W * scale)
                                for y in range(H * scale))
                seed, left = int.from_bytes(emu.read(A5 - 0x17A0, 2), "big"), _s16(emu.read(A5 - 0x1756, 2), 0)
                if got != want or left != count or goggles and seed != m.seed:
                    diff = [(k % 160, k // 160) for k in range(len(got)) if got[k] != want[k]]
                    wrong.append((group, low, goggles, len(diff), diff[:3], (left, count), (seed, m.seed),
                                  [(e["type"], e["mode"], hex(e["desc"]), e["rec"][:8], s1[e["desc"] & 127]["flags"] if e["desc"] != 0xFFFF else 0,
                                    s1[e["desc"] & 127]["over"] if e["desc"] != 0xFFFF else 0) for e in spans]))
    for w, h in traps.items():
        if h is None:
            del emu.handlers[w]
        else:
            emu.handlers[w] = h
    report(wrong, f"{scenes} random scenes at both details, with and without the goggles "
                  f"({', '.join(f'{n} {k}s' for k, n in sorted(total.items()))})")
    return report.ok


def check_shading(emu: PidEmulator) -> bool:
    """CODE 5 @4044, @3670, @546 and the extra spans: shade banks, colour remap, floor rows, panel, swarm."""
    rng, report = random.Random(4044), Report()

    def palette(size):                                     # runs of 2 to 20, each falling on every channel
        out = []
        while len(out) < size:
            c = [rng.randrange(20000, 65536) for _ in range(3)]
            for _ in range(min(rng.randrange(2, 21), size - len(out))):
                out.append(tuple(c))
                c = [max(0, v - rng.randrange(0, 900)) for v in c]
            if len(out) == size - 1:                       # no run of one: CODE 5 @4332 would divide by 0
                out.append(tuple(c))
        return out

    def runs(colours):
        at = 0
        while at < len(colours):
            n = 1
            while at + n < len(colours) and all(a >= b for a, b in zip(colours[at + n - 1], colours[at + n])):
                n += 1
            yield at, n
            at += n

    with Patched(emu) as pt:
        for at, n in ((A5 - 0x17CE, 24), (A5 - 0x17FA, 4), (A5 - 0x175A, 6), (A5 - 0x17B6, 4), (A5 - 0x77A, 0x82)):
            pt.keep(at, n)
        where, spots = {}, (0x17BA, 0x17C2, 0x17BE, 0x17C6, 0x17CA, 0x17CE)
        for at in spots:
            where[at] = emu.alloc(4096, fill=0x77)
            emu.write(A5 - at, where[at].to_bytes(4, "big"))
        wrong, most = [], 0
        for k in range(30):
            size = rng.randrange(40, 228)
            colours = palette(size)
            if size > 125 and k % 2:                       # a planted ramp, as on every level: the run at 106
                for j in range(15):
                    colours[106 + j] = (15000 - 900 * j,) * 3
                colours[105], colours[121] = (0, 0, 0), (60000, 60000, 60000)
                colours[104], colours[122] = (1, 1, 1), (59999, 59999, 59999)
                if any(n == 1 for _, n in runs(colours)):
                    continue
            want = {at: bytearray(b"\x77" * 4096) for at in spots}
            want[0x17BA][:] = b"\x0F" * 4096
            for at, n in runs(colours):
                most = max(most, n)
                for j in range(n):
                    for band in range(15):
                        want[0x17BA][256 * band + at + j] = at + j + (n - 1 - j) * band // 14
                        for spot, first in ((0x17C2, 16), (0x17BE, 31), (0x17C6, 0)):
                            part = 14 * (n - 1 - j) // (n - 1)
                            want[spot][256 * band + at + j] = first + 14 - part + part * band // 15
                    for spot in (0x17C2, 0x17BE, 0x17C6):
                        want[spot][3840 + at + j] = 15
                    for spot, wide, first in ((0x17CA, 13, 76), (0x17CE, 14, 46)):
                        want[spot][at + j] = first + wide - 1 if at == 106 else first + (wide - 1) * j // (n - 1)
            for at in spots:
                emu.write(where[at], b"\x77" * 4096)
            emu.call("CODE 5 @4044", emu.alloc(b"".join(v.to_bytes(2, "big") for c in colours for v in c)), size)
            for at in spots:
                got = emu.read(where[at], 4096)
                if got != bytes(want[at]):
                    wrong.append((k, hex(at), size, [(i, got[i], want[at][i]) for i in range(4096) if got[i] != want[at][i]][:4]))
        report(wrong, f"CODE 5 @4044: the six shade banks for 30 palettes, runs up to {most} colours")

        wrong = []
        for k in range(40):                                # CODE 5 @3670: one shape's texels onto the level's list
            colours = palette(60)
            colours[0] = (65535, 65535, 65535)
            n, tables, pick, clear, tolerant = rng.randrange(4, 30), 3, rng.randrange(3), rng.randrange(4), rng.random() < 0.3
            entries = [[rng.randrange(60) if rng.random() < 0.9 else 0 for _ in range(n)] for _ in range(tables)]
            pixels = bytes(rng.randrange(n) for _ in range(500))
            table = b"".join(w16(e if t == 0 else 99) + b"".join(v.to_bytes(2, "big") for v in colours[entries[t][e]])
                             for t in range(tables) for e in range(n))
            start = 0x18 + len(table)
            head = bytearray(0x18)
            head[0x0A:0x0E], head[0x0E:0x12] = l32(start), l32(len(pixels))
            head[0x12], head[0x16:0x18] = clear, w16(n)
            blob = emu.alloc(bytes(head) + table + pixels)
            colour_list = emu.alloc(b"".join(v.to_bytes(2, "big") for c in colours for v in c))
            emu.call("CODE 5 @3670", colour_list, 60, emu.alloc(blob.to_bytes(4, "big")), pick, int(tolerant))
            to = [next(i for i, c in enumerate(colours) if c == colours[entries[pick][e]]) for e in range(n)]
            to = [t or (0 if tolerant else 1) for t in to]
            want_first = [to[e] for e in range(n)]
            to[clear] = 0
            got = emu.read(blob, start + len(pixels))
            if got[start:] != bytes(to[t] for t in pixels) or got[0x12] or \
                    [_s16(got, 0x18 + 8 * e) for e in range(n)] != want_first:
                wrong.append((k, n, pick, clear, tolerant))
        report(wrong, "CODE 5 @3670: 40 shapes' texels and colour tables mapped onto the palette list")

        rows, wrong = emu.alloc(4 * 1200), []
        emu.write(A5 - 0x17FA, rows.to_bytes(4, "big"))
        dither = [int.from_bytes(emu.read(A5 - 0x17F6 + 2 * i, 2), "big") for i in range(16)]
        for n, low, lit in [(h, low, lit) for h in (288, 384, 216, 180, 96, 372) for low in (0, 1) for lit in (0, 1)]:
            emu.write(rows, b"\x77" * 4800)
            emu.call("JT 179", n, low, lit)
            full = n * 2 if low else n
            d4, d5 = (2 * full // 5, 3 * full // 5) if lit else (3 * full // 10, 7 * full // 10)
            want = b""
            for r in range(full):
                if d4 <= r < d5:
                    want += b"\x0F" * 4
                    continue
                phase = 239 * r // (d4 - 1) if r < d4 else 239 * (full - 1 - r) // (full - 1 - d5)
                bits = dither[phase % 16] >> 4 * (r % 4)
                want += bytes((0x6B + phase // 16 if phase < 224 else 15) if bits >> k & 1 else 0x6A + phase // 16 for k in range(4))
            if emu.read(rows, 4800) != want + b"\x77" * (4800 - len(want)):
                wrong.append((n, low, lit))
        report(wrong, "JT 179: the floor and ceiling rows at 6 heights, both details, lit and unlit")

        # spans that other code adds: the Sentinel panel (CODE 5 @16648) and the swarm (JT 24)
        pool, view, at = emu.alloc(0x3C * 10), emu.alloc(0x60), emu.alloc(4)
        emu.write(A5 - 0x175A, pool.to_bytes(4, "big"))
        faces, wrong = [], []
        pt.hook("CODE 5 @14006", lambda e: faces.append((e.arg(0), s32(e.arg(1)), s32(e.arg(2)),
                                                         *(e.u32(e.arg(k) + o) for k in (3, 4) for o in (0, 4)))))
        emu.write(view + 0x24, l32(-147360) + l32(98160))
        for _ in range(40):
            x, y, side, k = rng.randrange(32), rng.randrange(32), rng.randrange(4), rng.randrange(6)
            faces.clear()
            emu.write(pool, b"\x55" * 600)
            emu.write(A5 - 0x1756, w16(k))
            emu.write(at, w16(x) + w16(y))
            emu.call("CODE 5 @16648", view, at, side)
            X, Y = x << 10, y << 10
            a, b = {0: ((X + 256, Y), (X + 256, Y + 1024)), 2: ((X + 768, Y), (X + 768, Y + 1024)),
                    1: ((X, Y + 768), (X + 1024, Y + 768)), 3: ((X, Y + 256), (X + 1024, Y + 256))}[side]
            head = [_s16(emu.read(pool + 0x3C * k, 8), o) for o in (0, 2, 4, 6)]
            if [f[:3] for f in faces] != [(view, -147360, 98160)] or {faces[0][3:5], faces[0][5:]} != {a, b} or head != [2, 5, 0, -1]:
                wrong.append((x, y, side, faces[:], (a, b), head))
        report(wrong, "CODE 5 @16648: 40 Sentinel panels, every side")

        cache, sizes = emu.alloc(1024), {}
        emu.write(A5 - 0x17B6, cache.to_bytes(4, "big"))
        for slot in (34, 38):                              # JT 185 reads the frame's size from s1 +8 and +$A
            sizes[slot] = [(rng.randrange(100, 700), rng.randrange(100, 700)) for _ in range(4)]
            blob = emu.alloc(w16(0) + l32(16) + bytes(10) + b"".join(bytes(8) + w16(w) + w16(h) + bytes(20) for w, h in sizes[slot]))
            emu.write(cache + 8 * slot, emu.alloc(blob.to_bytes(4, "big")).to_bytes(4, "big"))
        kinds, wrong = [[s16(emu.read(A5 - 0x77A + 16 * k + 2 * j, 2)) for j in range(7)] for k in (0, 1)], []
        for _ in range(60):
            W, H = rng.choice(((384, 288), (192, 144), (512, 384)))
            emu.write(view + 8, w16(W) + w16(H))
            flies = [(kind, rng.randrange(2), rng.randrange(65537), rng.randrange(256) << 8, rng.randrange(kinds[kind][2]))
                     for kind in (rng.randrange(2) for _ in range(rng.randrange(7)))]
            emu.write(A5 - 0x75A, b"".join(w16(f[0]) + bytes((f[1], 0)) + l32(f[2]) + l32(f[3]) + w16(f[4]) + w16(0) for f in flies))
            emu.write(A5 - 0x6FA, w16(len(flies)))
            emu.write(A5 - 0x1756, w16(1))
            emu.call("JT 24", view)
            for k, (kind, side, x, y, frame) in enumerate(flies):
                coll, first, count = kinds[kind][:3]
                f = first + frame + count * side
                w, h = sizes[coll][f][0] * W >> 10, sizes[coll][f][1] * H >> 10
                left, top = ((W + 2 * w) * x >> 16) - w, (H * y >> 16) - (h >> 1)
                r = emu.read(pool + 0x3C * (k + 1), 0x3C)
                got = [_s16(r, o) for o in (0, 2, 6)] + [_s16(r, 4) & 0xFFFF] + [_s16(r, o) for o in (16, 18, 20, 22, 24, 26)] + \
                    [int.from_bytes(r[o:o + 4], "big") for o in (12, 32, 40, 44)]
                want = [2, 0, -1, 0xC000 | coll << 7 | f, left, left + w, left, left + w, top, top + h, 0, 0, 0, 65536]
                if got != want:
                    wrong.append((k, flies[k], got, want))
            if s16(emu.read(A5 - 0x1756, 2)) != 1 + len(flies):
                wrong.append(("count", len(flies)))
        report(wrong, "JT 24: 60 swarms turned into spans, three view sizes")
    return report.ok


class TickModel(MissileModel):
    """The creature tick, CODE 7 @1188: routes, walking, animation, pain and death. Slots add the waypoint at 7 and 8."""

    def __init__(self, level, doors, *a):
        super().__init__(level, *a)
        self.doors, self.routes, self.bodies = doors, [None] * 12, 0     # a route: [next step, steps]

    def remove(self, slot):                                # removal and deactivation free the route themselves
        n = len(self.log)
        super().remove(slot)
        for e in self.log[n:]:
            self.routes[e[1]] = None
        del self.log[n:]

    def route(self, s, at):                                # JT 16 into a free record
        world = bytearray(9112)
        world[0x39C:0x3D8] = self.doors
        for r, rec in enumerate(self.t0):
            x, y = self.objs[rec[3]][:2]
            world[8 + 8 * r:10 + 8 * r] = w16(r)
            world[0x3D8 + 16 * r:0x3E0 + 16 * r] = l32(x) + l32(y)
        steps = path_model(self.level, bytes(world), [x[0] for x in self.slots], (at[0] >> 10, at[1] >> 10),
                           (self.me[0] >> 10, self.me[1] >> 10))
        if steps is None or None not in self.routes:
            return 255
        k = self.routes.index(None)
        self.routes[k] = [0, steps]
        return k

    def aim(self, s, at):                                  # CODE 7 @7284 with JT 17
        if s[2] == 255:
            return
        r = self.routes[s[2]]
        if r[0] >= len(r[1]):
            self.routes[s[2]], s[2] = None, 255
            return
        s[7] += PATH_DX[r[1][r[0]]]
        s[8] += PATH_DY[r[1][r[0]]]
        r[0] += 1
        s[6] = self.angle(at, [(s[7] << 10) + 512, (s[8] << 10) + 512])

    def may_go(self, slot, old, new):                      # CODE 7 @7392
        near = lambda d: min(d) + (max(d) >> 1)                                          # noqa: E731
        if self.t0[self.slots[slot][0]][0] == 13 and self.poison:
            return False
        step = [abs(old[k] - new[k]) for k in (0, 1)]
        for j, other in enumerate(self.slots):
            if j == slot:
                continue
            at = self.objs[self.t0[other[0]][3]]
            d, was = [at[k] - new[k] for k in (0, 1)], [at[k] - old[k] for k in (0, 1)]
            if near([abs(v) for v in d]) >= 340:
                continue
            if not any(step[k] >= step[1 - k] and abs(d[k]) > abs(was[k]) and d[k] * was[k] >= 0 for k in (0, 1)):
                return False
        return near([abs(self.me[k] - new[k]) for k in (0, 1)]) >= 426

    def walk(self, slot, dist):                            # CODE 7 @6976
        s = self.slots[slot]
        obj = self.objs[self.t0[s[0]][3]]
        new = self.move(obj, s[6], dist)
        if not self.may_go(slot, obj, new):
            return False
        obj[:2] = new
        there = []
        for k, up in ((0, not 128 <= s[6] <= 384), (1, s[6] < 256)):
            cell, sub = new[k] >> 10, new[k] & 1023
            there.append((sub > 256 if up else sub < 768) if cell == s[7 + k] else cell > s[7 + k] if up else cell < s[7 + k])
        if all(there):
            self.aim(s, new)
        return True

    def strut(self, slot, dt, roll):                       # CODE 7 @6460: states 0 and 1; returns the frame
        s = self.slots[slot]
        kind, _, _, obj = self.t0[s[0]]
        w = lambda off: self.word(kind, off)                                             # noqa: E731
        state, tri, stepped, dist = s[1] & 63, 0x28 if s[1] & 63 == 0 else 0x22, False, dt * w(0x0E)
        lurch = self.CAT[kind][0x1B] and state == 0
        s[4] += dt
        s[5] += dt
        if s[4] >= w(tri + 4):
            if lurch:
                dist, stepped = s[4] * w(0x0E), True
            s[3], s[4] = (s[3] + 1) % w(tri + 2), 0
        if lurch and not stepped:
            moved = True
        else:
            moved = s[2] != 255 and self.walk(slot, dist)
        if moved:
            if state == 1:
                self.set_state(slot, 0)
            base, n = w(0x28), w(0x2A)
            if not self.CAT[kind][0x1A] and s[2] != 255:
                base += {1: -2, 2: -1, 4: 1, 5: 2}.get((self.angle(self.me, self.objs[obj]) - s[6] - 32) % 512 >> 6, 0) * n
        else:
            s[5] += dt
            if state == 0:
                self.set_state(slot, 1)
            base = w(0x22)
        if s[5] > w(0x36):
            self.attack(slot, roll)
        return w(0x48) if s[1] & 63 == 2 else base + s[3]

    def play(self, s, kind, tri, dt):                      # CODE 7 @6328: (frame, reached the last one, over)
        first, count, period = (self.word(kind, tri + k) for k in (0, 2, 4))
        s[4] += dt
        last = False
        if s[4] >= period:
            s[3], s[4] = s[3] + 1, 0
            if s[3] >= count:
                return first + count - 1, False, True
            last = s[3] == count - 1
        return first + s[3], last, False

    def tick(self, dt, roll):                              # CODE 7 @1188
        i, routed = 0, False
        while i < len(self.slots):
            s = self.slots[i]
            s[1] &= 0xBF
            kind, _, _, o = self.t0[s[0]]
            obj = self.objs[o]
            if s[1] & 0x80 and (not routed or s[2] == 255):
                s[7:9] = [obj[0] >> 10, obj[1] >> 10]
                s[1] &= 0x3F
                if s[2] != 255:
                    self.routes[s[2]] = None
                s[2] = self.route(s, obj)
                if s[2] == 255:                            # back to sleep: CODE 7 @6134
                    obj[3] |= 0x8000
                    self.owners = [12 if v == i else v - (v > i) for v in self.owners]
                    for f in self.flying:
                        f[7] = 12 if f[7] == i else f[7] - (f[7] > i)
                    del self.slots[i]
                    continue
                self.aim(s, obj)
                routed = True
            state = s[1] & 63
            if state < 2:
                frame = self.strut(i, dt, roll)
            elif state == 2:
                frame, last, over = self.play(s, kind, 0x48, dt)
                if last and not self.CAT[kind][0x39]:
                    self.land(i, roll)
                if over:
                    self.set_state(i, 0)
            elif state == 3:
                s[4] -= dt
                if s[4] < 0:
                    self.set_state(i, 0)
                if roll() & 1:
                    s[1] |= 0x40
                i += 1
                continue
            else:
                frame, _, over = self.play(s, kind, 0x2E, dt)
                if over:
                    self.log.append(("sound", o, self.word(kind, 0x18), 2))
                    obj[3] &= 0xBF0F
                    self.owners = [f[7] for f in self.flying]
                    self.remove(i)
                    for f, v in zip(self.flying, self.owners):
                        f[7] = v
                    self.bodies += 1
                    if self.CAT[kind][0x1C]:
                        self.log.append(("gone", o))
                        continue
                    frame = self.word(kind, 0x2E) + self.word(kind, 0x30) + roll() % self.word(kind, 0x20)
                    i -= 1
            obj[2] = 0xC000 | (self.word(kind, 4) & 63) << 7 | frame & 127
            i += 1


def check_creature_tick(emu: PidEmulator) -> bool:
    """CODE 7 @1188: crowds of creatures on the shipped levels, with their missiles, against the model."""
    HitModel.CAT = [emu.read(A5 - 0x104A + 0x5C * t, 0x5C) for t in range(17)]
    cos_t, sin_t, tan_t = MissileModel.cos_t, MissileModel.sin_t, MissileModel.tan_t = trig_tables()
    maps = (ROOT / "data/hfs/Pathways_1995/Maps").read_bytes()
    rng, report, log, draws, p = random.Random(1188), Report(), [], [], new_player(emu)
    level, world, a, routes = emu.alloc(16834), emu.alloc(9112), emu.alloc(8), emu.alloc(12 * 32)
    point = lambda q: l32(q[0]) + l32(q[1])                                              # noqa: E731

    def floor_near(lv, x, y, reach):
        for _ in range(200):
            q = [x + rng.randrange(-reach, reach + 1), y + rng.randrange(-reach, reach + 1)]
            if 1024 < q[0] < 31000 and 1024 < q[1] < 31000 and _sector(lv, q[0] >> 10, q[1] >> 10)[0] not in (0, 2, 3, 7):
                return q
        return [x, y]

    wrong, steps, seen, crossings = [], 0, {}, []
    with Patched(emu) as pt:
        for at, n in ((WORLD_PTR, 4), (LEVEL_PTR, 4), (A5 - 0x1A96, 12), (A5 - 0x9B4, 4)):
            pt.keep(at, n)
        for at, ptr in ((WORLD_PTR, world), (LEVEL_PTR, level), (A5 - 0x9B4, routes), (A5 - 0x1A8E, emu.alloc(b"".join(map(w16, cos_t)))),
                        (A5 - 0x1A92, emu.alloc(b"".join(map(w16, sin_t)))), (A5 - 0x1A96, emu.alloc(b"".join(map(l32, tan_t))))):
            emu.write(at, ptr.to_bytes(4, "big"))
        index = lambda at: (at - world - 0x3D8) // 16                                    # noqa: E731

        def noise(e):
            o, snd, ch = index(e.arg(0)), s32(e.arg(1)), e.arg(2)
            log.append(("sound", o, snd, ch) if o < placed else ("wall", snd, ch))

        def free_object(e):                                # JT 158, real for missiles; a body's only logged
            o = s32(e.arg(0))
            if o < placed:
                log.append(("gone", o))
                return
            row = world + 0x3D8 + 16 * o
            x, y = (s32(emu.u32(row + k)) >> 10 for k in (0, 4))
            link = level + 450 + 16 * (32 * y + x) + 12
            while s16(emu.read(link, 2)) != o:
                link = world + 0x3D8 + 16 * s16(emu.read(link, 2)) + 14
            emu.write(link, emu.read(row + 14, 2))
            emu.write(row + 14, w16(-2))
        pt.hook("JT 162", noise)
        pt.hook("JT 158", free_object)
        pt.hook("JT 237", lambda e: log.append(("splash", *(s32(e.arg(k)) for k in range(4)))))
        pt.hook("CODE 7 @4214", lambda e: log.append(("panel", index(e.arg(0)))))
        pt.hook("JT 150", lambda e: draws.append(rng.randrange(65536)) or draws[-1])
        roll = lambda: draws.pop(0)                                                      # noqa: E731
        for trial in range(25):
            lv = bytearray(maps[16834 * rng.choice([k for k in range(25) if k != 13]):][:16834])
            for c in range(1024):
                lv[450 + 16 * c + 12:450 + 16 * c + 14] = b"\xFF\xFF"
            lv = bytes(lv)
            emu.write(level, lv)
            doors = b"".join(w16(rng.choice((0, 0, 1, 2))) + w16(rng.choice((0, 300, 512, 513, 1024))) for _ in range(15))
            emu.write(world, bytes(0x3D8) + (bytes(14) + w16(-2)) * 500)
            emu.write(world + 0x39C, doors)
            emu.write(routes, (w16(0) + w16(-1) + bytes(28)) * 12)
            reset_player(emu, p)
            me = floor_near(lv, 16000, 16000, 12000)
            t0, objs, placed = [], [], rng.randrange(1, 13)
            for k in range(placed):
                at = floor_near(lv, *me, rng.choice((600, 1500, 3000, 7000)))
                emu.write(a, point(at))
                emu.call("JT 157", a, 0xC000, 0xE007 & 0x7FFF)
                t0.append([rng.randrange(17), rng.randrange(1, 300), 0, k])
                objs.append([*at, 0xC000, 0x6007])
            slots = [[r, 0x80 | rng.choice((0, 0, 0, 1, 2, 3, 3 if t0[r][0] == 9 else 4)), 255, 0, 0,
                      rng.randrange(60), rng.randrange(512), 0, 0] for r in range(placed)]
            rng.shuffle(slots)
            m = TickModel(lv, doors, t0, slots, objs, me)
            m.poison = rng.choice((0, 0, 0, 40))
            emu.write(p + 0x13E, w16(m.poison))
            emu.write(world, w16(len(t0)) + b"".join(w16(v) for r in t0 for v in r))
            emu.write(p + 0x216, w16(len(slots)) + b"".join(w16(s[0]) + bytes(s[1:3]) + b"".join(w16(v) for v in s[3:]) for s in slots))
            for step in range(60):
                log.clear(), m.log.clear(), draws.clear()
                dt = rng.choice((1, 2, 3, 4, 5, 6, 12))
                if rng.random() < 0.4:
                    old, m.me = m.me, floor_near(lv, *m.me, rng.choice((100, 300, 300, 2500)))
                    if [v >> 10 for v in old] != [v >> 10 for v in m.me]:
                        for k, s in enumerate(m.slots):    # JT 250 marks them dirty in a new cell
                            s[1] |= 0x80
                            emu.write(p + 0x21A + 16 * k, bytes((s[1],)))
                if rng.random() < 0.1 and m.slots:         # a death, a wound
                    k, state = rng.randrange(len(m.slots)), rng.choice((3, 4))
                    if m.t0[m.slots[k][0]][0] == 9:        # its corpse count is 0: the game would divide by it
                        state = 3
                    m.set_state(k, state)
                    m.slots[k][4] = 8 if state == 3 else 0
                    s = m.slots[k]
                    emu.write(p + 0x21A + 16 * k, bytes((s[1],)))
                    emu.write(p + 0x21C + 16 * k, w16(0) + w16(s[4]))
                emu.write(p + 0x56, point(m.me))
                for s in m.slots:
                    seen[s[1] & 63] = seen.get(s[1] & 63, 0) + 1
                steps += len(m.slots)
                emu.call("CODE 7 @1188", dt)
                m.tick(dt, roll)
                emu.call("CODE 7 @354", dt)
                m.fly(dt, roll, crossings)
                pb, wb, rb = emu.read(p, 0x340), emu.read(world, 9112), emu.read(routes, 384)
                bad = []
                got = [[_s16(pb, 0x218 + 16 * i), pb[0x21A + 16 * i], pb[0x21B + 16 * i]] +
                       [_s16(pb, 0x21C + 16 * i + 2 * k) for k in range(6)] for i in range(_s16(pb, 0x216))]
                if got != m.slots:
                    bad.append(("slots", [(k, x, y) for k, (x, y) in enumerate(zip(got, m.slots)) if x != y][:2], len(got), len(m.slots)))
                if [[_s16(wb, 2 + 8 * i + 2 * k) for k in range(4)] for i in range(_s16(wb, 0))] != m.t0:
                    bad.append(("records",))
                for k, x in enumerate(m.objs):
                    o = 0x3D8 + 16 * k
                    got = [int.from_bytes(wb[o + j:o + j + 4], "big") for j in (0, 4)] + [_s16(wb, o + j) & 0xFFFF for j in (8, 10)]
                    if got != x[:4]:
                        bad.append(("object", k, got, x))
                have = [[_s16(rb, 32 * k), list(rb[32 * k + 4:32 * k + 4 + _s16(rb, 32 * k + 2)])] if _s16(rb, 32 * k + 2) != -1 else None
                        for k in range(12)]
                if have != m.routes:
                    bad.append(("routes", [(k, x, y) for k, (x, y) in enumerate(zip(have, m.routes)) if x != y][:2]))
                owners = [(_s16(pb, 0x2DA + 16 * k), _s16(pb, 0x2E8 + 16 * k)) for k in range(_s16(pb, 0x2D8))]
                if owners != [(f[0], f[7]) for f in m.flying]:
                    bad.append(("missiles", owners, [(f[0], f[7]) for f in m.flying]))
                if log != m.log or draws:
                    bad.append(("log", list(log), list(m.log), len(draws)))
                if bad:
                    wrong.append((trial, step, dt, bad))
                    break
                if not m.slots:
                    break
            seen["bodies"] = seen.get("bodies", 0) + m.bodies
    names = ("walking", "standing", "attacking", "in pain", "dying")
    report(wrong, f"25 crowds on the shipped levels, {steps} creature ticks "
                  f"({', '.join(f'{seen.get(k, 0)} {n}' for k, n in enumerate(names))}; {seen['bodies']} removed): slots, records, "
                  "objects, routes, missiles, sounds")
    return report.ok


def trigger_model(value: int, spent: bool, yes: bool, held: set, gem: bool):
    """FORMAT **Trigger values**: (calls in order, player and door changes, the once-bit after)."""
    calls, change = [], {}
    doors = lambda cmd, *ds: calls.extend(("door", d, cmd) for d in ds)                  # noqa: E731
    if value < 128 and spent:
        return calls, change, True
    if value in (7, 8):
        calls.append(("ask", 1, 0))
        if not yes:
            return calls, change, False
        calls += [("sound", 10210, 2, 0, 0, 0), ("post", 6)]
        change["door 0"] = -409
    elif value == 12:
        doors(2, 2, 3)
        doors(1, 0, 1, 4)
    elif value == 13:
        doors(1, 2, 3)
    elif value in (14, 17, 128):
        calls.append(("beside", 2))
    elif 18 <= value <= 21:
        change["swarm"] = 3
    elif value == 22:
        calls += [("make", 16), ("post", 8), ("pod",)]
    elif value == 23:
        doors(2, 4, 5)
        calls.append(("post", 7))
        change["timers"] = (432000, 648000)
    elif value == 24:
        change["exit"] = 1
    elif value == 129 or value == 131 and 34 in held or value == 132 and 36 in held or value == 141 and gem:
        calls.append(("beside", 1))
    elif value == 140:
        calls.append(("pod",))
    return calls, change, value < 128


def check_triggers(emu: PidEmulator) -> bool:
    """CODE 7 @10634 and JT 250: what each trigger value does, and what entering a cell runs, in order."""
    rng, report, log, p = random.Random(10634), Report(), [], new_player(emu)
    maps = (ROOT / "data/hfs/Pathways_1995/Maps").read_bytes()
    level, world, at, lines = emu.alloc(16834), emu.alloc(9112), emu.alloc(4), string_list(2005)
    long = lambda e, k: s32(e.arg(k))                                                    # noqa: E731
    here = lambda e, k: tuple(s16(e.read(e.arg(k) + o, 2)) for o in (0, 2))              # noqa: E731
    yes, draws = [1], []

    def outputs(pt):                                       # what the player sees and hears
        for addr, n in ((WORLD_PTR, 4), (LEVEL_PTR, 4), (A5 - 0x8EC, 1), (A5 - 0x650, 256)):
            pt.keep(addr, n)
        emu.write(WORLD_PTR, world.to_bytes(4, "big"))
        emu.write(LEVEL_PTR, level.to_bytes(4, "big"))
        pt.hook("JT 91", lambda e: log.append(("ask", long(e, 0), long(e, 1))) or yes[0])
        pt.hook("JT 95", lambda e: log.append(("sound", *(long(e, k) for k in range(5)))))
        pt.hook("JT 272", lambda e: (e.write(e.arg(0), w16(long(e, 2)) + b"\0"), e.arg(0))[1])
        pt.hook("JT 112", lambda e: log.append(("post", s16(e.read(e.arg(0), 2)))))
        pt.hook("JT 150", lambda e: draws.append(rng.randrange(65536)) or draws[-1])

    with Patched(emu) as pt:                               # every value alone, its helpers logged
        outputs(pt)
        pt.hook("CODE 7 @15020", lambda e: log.append(("door", long(e, 0), long(e, 1))))
        pt.hook("JT 252", lambda e: log.append(("beside", long(e, 1)) if here(e, 0) == (9, 8) else ("where?",)))
        pt.hook("JT 168", lambda e: log.append(("make", long(e, 1)) if here(e, 0) == (9, 8) else ("where?",)))
        pt.hook("CODE 7 @14860", lambda e: log.append(("pod",) if here(e, 0) == (9, 8) else ("where?",)))
        wrong, n = [], 0
        emu.write(at, w16(9) + w16(8))
        for value in range(256):
            for k in range(12 if value in (7, 8, 131, 132, 141) else 4):
                spent, yes[0], gem, held = k & 1, k >> 1 & 1, rng.random() < 0.5, set()
                reset_player(emu, p)
                bits = bytearray(rng.randbytes(16))
                if value < 128:
                    bits[value >> 3] = bits[value >> 3] & ~(1 << (value & 7)) | spent << (value & 7)
                emu.write(p + 0x14A, bytes(bits))
                emu.write(p + 0x139, bytes((gem,)))
                emu.write(p + 0x142, w16(rng.choice((0, 3, 9))))
                swarm, rows, tops = s16(emu.read(p + 0x142, 2)), [], []
                for item in (34, 36):                      # each key: not held, on its own, or in a closed or open bag
                    place = rng.randrange(4)
                    if place:
                        held.add(item)
                        tops.append(len(rows))
                        rows.append([item, 0, -1, -1])
                        if place > 1:
                            rows.append([9, 2 * (place - 2), tops[-1], -1])
                            tops[-1] += 1
                for a, b in zip(tops, tops[1:]):
                    rows[a][3] = b
                emu.write(p + 0x33A, w16(tops[0] if tops else -1))
                emu.write(p + 0x33C, b"".join(w16(v) for r in rows for v in r))
                emu.write(world + 0x39C, (w16(0) + w16(1024)) * 15)
                before, log[:] = bytearray(emu.read(p, 0x1B4)), []
                emu.call("CODE 7 @10634", at, value)
                calls, change, after = trigger_model(value, bool(spent) and value < 128, yes[0], held, gem)
                if value < 128:
                    bits[value >> 3] = bits[value >> 3] & ~(1 << (value & 7)) | after << (value & 7)
                before[0x14A:0x15A] = bits
                before[0x142:0x144] = w16(swarm + change.get("swarm", 0))
                before[0x52] = change.get("exit", before[0x52])
                if "timers" in change:
                    before[0x1AA:0x1B2] = b"".join(map(l32, change["timers"]))
                n += 1
                if log != calls or emu.read(p, 0x1B4) != before or \
                        s16(emu.read(world + 0x39E, 2)) != 1024 + change.get("door 0", 0):
                    wrong.append((value, spent, yes[0], held, gem, log[:], calls))
        report(wrong, f"CODE 7 @10634: all 256 trigger values, {n} cases of the once-bits, the answer and the items held")

    with Patched(emu) as pt:                               # every trigger cell in the game, entered with nothing logged but output
        outputs(pt)
        for off in (11344, 10116, 13632, 14254):
            pt.hook(f"CODE 7 @{off}")
        pt.hook("JT 163", lambda e: log.append(("at", long(e, 1))))
        pt.hook("JT 237", lambda e: log.append(("hit", *(long(e, k) for k in range(4)))))
        wrong, n, moved, popped = [], 0, 0, 0
        yes[0] = 1
        for lv in range(25):
            data = maps[16834 * lv:16834 * lv + 16834]
            for c in range(1024):
                x, y = c & 31, c >> 5
                kind, value = _sector(data, x, y)
                if kind != 4:
                    continue
                reset_player(emu, p)
                emu.write(p + 0x54, w16(lv))
                emu.write(p + 0x56, l32((x << 10) + 512) + l32((y << 10) + 512))
                emu.write(p + 0x33A, w16(0))               # both keys and the Alien Gemstone
                emu.write(p + 0x33C, w16(34) + w16(0) + w16(-1) + w16(1) + w16(36) + w16(0) + w16(-1) + w16(-1))
                emu.write(p + 0x139, b"\x01")
                emu.write(p + 0x142, w16(5))
                lone = bytearray(data)
                for k in range(1024):
                    lone[450 + 16 * k + 12:450 + 16 * k + 14] = b"\xFF\xFF"
                emu.write(level, bytes(lone))
                doors = [[rng.randrange(3), rng.choice((0, 300, 1024))] for _ in range(15)]
                emu.write(world, bytes(0x3D8) + (bytes(14) + w16(-2)) * 500)
                emu.write(world + 0x25C, b"\xFF\xFF\0\0\0\0\xFF\xFF" * 40)
                emu.write(world + 0x39C, b"".join(w16(v) for d in doors for v in d))
                emu.write(at, w16(x) + w16(y))
                pod = value == 140 and rng.random() < 0.7
                if pod:
                    q = emu.alloc(l32((x << 10) + 512) + l32((y << 10) + 512))
                    emu.call("JT 157", q, 0xD302, 7)
                log.clear()
                emu.call("JT 250", at)
                calls, change, _ = trigger_model(value, False, 1, {34, 36}, True)
                want, orders = [], []
                for c_ in calls:
                    if c_[0] == "beside":
                        orders += [(a, c_[1]) for t, a in (_sector(data, x + i, y + j) for i, j in ((-1, 0), (0, 1), (1, 0), (0, -1))) if t == 2]
                    elif c_[0] == "door":
                        orders.append(c_[1:])
                for d, cmd in orders:
                    doors[d][0] = cmd
                if "door 0" in change:
                    doors[0][1] -= 409
                moved += len(orders)
                got = [[s16(emu.read(world + 0x39C + 4 * d + k, 2)) for k in (0, 2)] for d in range(15)]
                want = [c_ for c_ in calls if c_[0] in ("ask", "sound", "post")]
                if pod:
                    want += [("sound", 10570, 0, 0, 0, 0), ("hit", 2, 20, -1, 20), ("post", 9)]
                    popped += 1
                heard = [v for v in log if v[0] != "at"]     # the doors' own sounds are `small_rules`'
                kind_after = int.from_bytes(emu.read(world + 0x3D8 + 8, 2), "big")
                things = s16(emu.read(world + 0x1E2, 2)), s16(emu.read(world + 0x25C, 2))
                swarm = 0 if pod else 5 + change.get("swarm", 0)
                n += 1
                if got != doors or heard != want or s16(emu.read(p + 0x142, 2)) != swarm or \
                        pod and kind_after != 0xD303 or things != ((1, 16) if value == 22 else (0, -1)) or \
                        (emu.read(p + 0x52, 1)[0] == 1) != (value == 24):
                    wrong.append((lv, x, y, value, log[:], want, [d for d in range(15) if got[d] != doors[d]], things))
        report(wrong, f"JT 250: all {n} trigger cells on the 25 levels entered; {moved} doors ordered, {popped} pods burst")

    with Patched(emu) as pt:                               # the order of everything else in JT 250
        outputs(pt)
        for off, name in ((11344, "range"), (10116, "map"), (13632, "pickup")):
            pt.hook(f"CODE 7 @{off}", lambda e, name=name: log.append((name, *here(e, 0))))
        pt.hook("CODE 7 @14254", lambda e: log.append(("respawn",)))
        pt.hook("CODE 7 @10634", lambda e: log.append(("trigger", *here(e, 0), long(e, 1))))
        pt.hook("JT 233", lambda e: log.append(("change", e.read(A5 - 0x8EC, 1)[0])))
        pt.hook("JT 75", lambda e: log.append(("first time", long(e, 0))))
        wrong, changed, joined = [], 0, 0
        for k in range(1500):
            lv, x, y = rng.choice((9, 9, *range(25))), rng.randrange(1, 31), rng.randrange(1, 31)
            kind, value = rng.choice((3, 3, 3, 4, 6, 6, *range(16))), rng.randrange(256)
            if kind == 3:
                value = rng.randrange(20)
            data = bytearray(maps[16834 * lv:16834 * lv + 16834])
            data[450 + 16 * (32 * y + x) + 14:450 + 16 * (32 * y + x) + 16] = bytes((rng.randrange(16) << 4 | kind, value))
            way = rng.choice((-1, 0, 1, 2, 3, 4))
            data[0x116 + 8 * (value % 20):0x118 + 8 * (value % 20)] = w16(way)
            emu.write(level, bytes(data))
            torch, busy, met, swarm = rng.randrange(2), rng.random() < 0.3, rng.randrange(2), rng.randrange(4)
            reset_player(emu, p)
            emu.write(p + 0x54, w16(lv))
            emu.write(p + 0x135, bytes((torch,)))
            emu.write(p + 0x142, w16(swarm))
            emu.write(p + 0x14B, bytes((0x2A | met << 7,)))
            emu.write(A5 - 0x8EC, bytes((busy,)))
            emu.write(at, w16(x) + w16(y))
            log.clear(), draws.clear()
            emu.call("JT 250", at)
            want = [("range", x, y), ("map", x, y), ("pickup", x, y), ("respawn",)]
            if kind == 3 and 0 <= way <= 3 and not busy:
                want += [("sound", 10240, 2, 0, 0, 0)] * (way > 1) + [("change", 1)]
                changed += 1
            elif kind == 4:
                want.append(("trigger", x, y, value))
            elif kind == 6 and not met:
                want.append(("first time", 1))
            rolled = lv == 9 and torch
            more = rolled and len(draws) == 1 and not draws[0] & 3
            joined += bool(more)
            got = s16(emu.read(p + 0x142, 2)), emu.read(p + 0x14B, 1)[0], emu.read(A5 - 0x8EC, 1)[0], len(draws)
            if log != want or got != (swarm + bool(more), 0x2A | (met or kind == 6) << 7, int(busy), int(rolled)):
                wrong.append((lv, kind, value, way, torch, busy, met, log[:], want, got))
        report(wrong, f"JT 250: 1500 cells entered, {changed} level changes, {joined} times the dark level's swarm grew")
    return report.ok


def clock_model(s: dict, m: int, roll) -> list:
    """FORMAT **Timed hazards**, CODE 7 @13138: the calls in order, changing the state s."""
    calls = []
    s["clock"] = s["clock"] + m

    def die(sound, cause):
        calls.extend([("sound", sound, 2, 0, 0, 0), ("hit", -1, s["hp"], -1, cause)])
        s["hp"] = 0

    if s["clock"] >= 0x1B30F00:
        die(0x29A4, 0x19)
    if s["armed"] and s["clock"] > s["bomb"]:
        die(0x29D6, 0x18)
    if s["reopen"]:
        s["reopen"] -= m
        if s["reopen"] <= 0:
            calls += [("door", 4, 1), ("door", 5, 1)]
            s["reopen"] = s["death"] = 0
    if s["clock"] - s["drawn"] >= 3600:
        calls.append(("watch",))
    if s["shake"]:
        s["shake"] = s16(w16(s["shake"] - m))
        if s["shake"] <= 0:
            s["shake"] = 0
            calls.append(("offsets", 1))
        else:
            s["wobble"] = s16(w16(s["wobble"] - m))
            if s["wobble"] <= 0:
                calls.append(("offsets", 0))
                s["wobble"] = 6
    if s["swarm"]:
        s["next"] = s16(w16(s["next"] - m))
        if s["next"] <= 0:
            s["next"] = 30
            if s["level"] == 9 and not s["torch"]:
                s["swarm"] = 0
            if (roll() >> 8) & 7 < s["swarm"]:
                calls.append(("bite", 0 if s["level"] == 9 else 1))
    return calls


def check_clock(emu: PidEmulator) -> bool:
    """CODE 7 @13138, JT 248, JT 249 and the potions' end: the god, the bomb, the shake, the swarm and the tick's order."""
    rng, report, log, draws, p = random.Random(13138), Report(), [], [], new_player(emu)
    long = lambda e, k: s32(e.arg(k))                                                    # noqa: E731
    places = {"clock": (p + 6, 4), "armed": (p + 0x1A2, 1), "bomb": (p + 0x1A4, 4), "death": (p + 0x1AA, 4), "reopen": (p + 0x1AE, 4),
              "drawn": (A5 - 0x8E4, 4), "shake": (p + 0x13C, 2), "wobble": (A5 - 0x8E6, 2), "swarm": (p + 0x142, 2),
              "next": (A5 - 0x8E8, 2), "level": (p + 0x54, 2), "torch": (p + 0x135, 1), "hp": (p + 0x60, 2)}

    def load(s):
        for k, (at, n) in places.items():
            emu.write(at, (s[k] & (1 << 8 * n) - 1).to_bytes(n, "big"))

    def hit(e):                                            # JT 237 on a class no shield takes
        log.append(("hit", *(long(e, k) for k in range(4))))
        emu.write(p + 0x60, w16(max(0, s16(emu.read(p + 0x60, 2)) - long(e, 1))))

    with Patched(emu) as pt:
        for at in (A5 - 0x8E4, A5 - 0x8E8, A5 - 0x1548, A5 - 0x1546, A5 - 0x1544, A5 - 0x151E, A5 - 0x151A):
            pt.keep(at, 4)
        pt.hook("JT 95", lambda e: log.append(("sound", *(long(e, k) for k in range(5)))))
        pt.hook("JT 237", hit)
        pt.hook("CODE 7 @15020", lambda e: log.append(("door", long(e, 0), long(e, 1))))
        pt.hook("JT 113", lambda e: log.append(("watch",)))
        pt.hook("JT 25", lambda e: log.append(("bite", long(e, 0))))
        pt.hook("JT 150", lambda e: draws.append(rng.randrange(65536)) or draws[-1])
        with Patched(emu) as inner:
            inner.hook("JT 133", lambda e: log.append(("offsets", long(e, 0))))
            wrong, n, seen = [], 0, {}
            for run in range(400):
                end = 0x1B30F00
                s = {"clock": rng.choice((0, 5000, end - 40, end - 20000)), "armed": rng.randrange(2), "hp": rng.choice((1, 60, 455)),
                     "reopen": rng.choice((0, 0, 30, 648000)), "death": rng.choice((0, 432000)), "drawn": 0,
                     "shake": rng.choice((0, 0, 10, 48)), "wobble": rng.randrange(1, 7), "swarm": rng.choice((0, 0, 1, 3, 7, 9, 12)),
                     "next": rng.randrange(1, 31), "level": rng.choice((9, 9, 17, 0)), "torch": rng.randrange(2)}
                s["bomb"] = s["clock"] + rng.choice((-1, 0, 7, 40, 900))
                s["drawn"] = s["clock"] - rng.choice((0, 3590, 3599))
                load(s)
                for _ in range(25):
                    m = rng.choice((1, 2, 3, 4, 6, 12)) if rng.random() < 0.97 else 25200
                    log.clear(), draws.clear()
                    emu.call("CODE 7 @13138", m)
                    want = clock_model(s, m, lambda: draws.pop(0) if draws else 1 << 20)
                    got = {k: int.from_bytes(emu.read(at, n_), "big", signed=n_ > 1) for k, (at, n_) in places.items()}
                    n += 1
                    for c in want:
                        seen[c[0]] = seen.get(c[0], 0) + 1
                    if log != want or got != s or draws:
                        wrong.append((run, m, log[:], want, {k: (got[k], s[k]) for k in s if got[k] != s[k]}, len(draws)))
                        break
            report(wrong, f"CODE 7 @13138: {n} clock ticks: {seen.get('hit', 0)} deadline and bomb deaths, {seen.get('offsets', 0)} new shake "
                          f"offsets, {seen.get('bite', 0)} bites, {seen.get('door', 0)} doors reopened, {seen.get('watch', 0)} redraws")

        wrong, at = [], A5 - 0x1538                        # JT 133: the shake's own offsets
        pt.keep(A5 - 0x1538, 0x20)
        for _ in range(200):
            low, high, scale, over = rng.choice((-614, -700)), rng.choice((409, 500)), rng.choice((240, 192, 320)), rng.randrange(2)
            emu.write(A5 - 0x1536, l32(low) + l32(high))
            emu.write(A5 - 0x1526, w16(scale))
            draws.clear()
            emu.call("JT 133", over)
            j = 0 if over else (draws[3] & 63) - 32
            want = [(draws[0] & 15) - 7, (draws[1] & 63) - 32, (draws[2] & 63) - 32, (low + j) * scale, (high + j) * scale]
            got = [s16(emu.read(A5 - k, 2)) for k in (0x1548, 0x1544, 0x1546)] + [s32(emu.u32(A5 - k)) for k in (0x151E, 0x151A)]
            if got != want or len(draws) != 4 - over:
                wrong.append((got, want, len(draws)))
        report(wrong, "JT 133: 200 sets of shake offsets")

        # the tick's order and its two deltas: JT 248
        steps = ((9982, "step", 0), (16404, "fire", 2), (16002, "crystal", 1), (15230, "doors", 1), (1188, "creatures", 1),
                 (354, "missiles", 1), (13138, "clock", 1), (12696, "pulse", 2))
        wrong = []
        with Patched(emu) as inner:
            for off, name, k in steps:
                inner.hook(f"CODE 7 @{off}", lambda e, name=name, k=k: log.append((name, *(long(e, j) for j in range(k)))))
            inner.hook("JT 23", lambda e: log.append(("swarm", long(e, 0))))
            inner.hook("JT 238", lambda e: log.append(("pitch",)))
            ticks = [0]
            inner.hook("JT 8", lambda e: ticks[0])
            inner.hook("JT 9", lambda e: ticks[0] & 1)
            inner.hook("JT 10", lambda e: ticks[0] >> 1 & 1)
            for k in range(600):
                ticks[0], cloak, potion, panel = rng.choice((0, 1, 2, 3, 5, 8)), rng.randrange(2), rng.choice((0, 0, 900)), rng.randrange(7)
                reset_player(emu, p)
                emu.write(p + 0x134, bytes((cloak,)))
                emu.write(p + 0x13A, w16(potion))
                emu.write(p + 0x190, w16(panel))
                log.clear()
                emu.call("JT 248")
                t = ticks[0]
                m = 2 * t if cloak and not potion else t >> 1 if potion and not cloak else t
                want = [("pitch",), ("step",), ("fire", t, t & 1), ("crystal", t >> 1 & 1), ("doors", m), ("swarm", m),
                        ("creatures", m), ("missiles", m), ("clock", m), ("pulse", t, 0)] if t else []
                if log != want or s16(emu.read(p + 0x190, 2)) != (max(0, panel - m) if t else panel):
                    wrong.append((t, cloak, potion, panel, log[:], want))
        report(wrong, "JT 248: 600 ticks, every step in order with its delta, and the Sentinel panel's timer")

        # one rest step, JT 249: hits cut it short, and what ends the rest
        wrong, ended = [], {}
        with Patched(emu) as inner:
            hurt = {}
            change = lambda d: emu.write(p + 0x60, w16(max(0, min(s16(emu.read(p + 0x62, 2)), s16(emu.read(p + 0x60, 2)) + d))))  # noqa: E731
            for off, name, k in (*steps[3:], (14300, "respawn", 2)):
                inner.hook(f"CODE 7 @{off}", lambda e, name=name, k=k: (log.append((name, *(long(e, j) for j in range(k)))),
                                                                        change(hurt.get((name, sum(v[0] == name for v in log)), 0)))[2:] or None)
            inner.hook("JT 245", lambda e: log.append(("wake", e.arg(0) - p, long(e, 1), long(e, 2))))
            for k in range(300):
                reset_player(emu, p)
                hp, top, cloak = rng.choice((30, 99, 100)), 100, rng.randrange(2)
                emu.write(p + 0x60, w16(hp) + w16(top))
                emu.write(p + 0x134, bytes((cloak,)))
                hurt.clear()
                kind = rng.choice(("none", "heal", "full", "hit", "hit", "timer", "both"))
                if kind in ("heal", "full", "both"):
                    hurt[("pulse", 1)] = {"heal": 5, "full": 100, "both": 10}[kind]
                if kind in ("timer", "both"):
                    hurt[("clock", 1)] = -25
                stop = (rng.choice(("doors", "creatures", "missiles")), rng.randrange(1, 421)) if kind == "hit" else None
                if stop:
                    hurt[stop] = -3
                log.clear(), draws.clear()
                done = emu.call("JT 249")["d0"] & 0xFF
                want = [("wake", 0x56, 8192, 0), ("respawn", (draws[0] ^ draws[0] >> 8) & 255, 1)]
                for j in range(stop[1] if stop else 420):
                    want += [("doors", 4), ("creatures", 4), ("missiles", 4)]
                now = s16(emu.read(p + 0x60, 2))
                if not stop:
                    want += [("pulse", 12600 if cloak else 25200, 1), ("clock", 25200)]
                over = bool(stop) or now < hp or now != hp and now == top
                ended[kind] = ended.get(kind, 0) + bool(done)
                if log != want or bool(done) != over or s32(emu.u32(p + 0x12E)) != (0 if stop else 25200):
                    wrong.append((kind, stop, hp, now, done, over, len(log), len(want)))
        report(wrong, "JT 249: 300 rest steps; a hit in any sub-step, a full heal or lost health ends the rest "
                      f"({', '.join(f'{v} after {k}' for k, v in sorted(ended.items()) if v)})")

        # the Bubbling Red and Pale Violet potions wear off in the pulse, or at once on a rest
        wrong = []
        for _ in range(400):
            reset_player(emu, p)
            was, dt, rest = [rng.choice((0, 0, 1, 50, 900, 3600)) for _ in range(2)], rng.choice((1, 2, 5, 60)), rng.randrange(2)
            if rest:
                dt = rng.choice((12600, 25200))
            for off, v in zip((0x13A, 0x140), was):
                emu.write(p + off, w16(v))
            emu.write(p + 0x60, w16(0))
            emu.call("CODE 7 @12696", dt, rest)
            got = [s16(emu.read(p + off, 2)) for off in (0x13A, 0x140)]
            if got != [0 if rest else max(0, v - dt) for v in was]:
                wrong.append((was, dt, rest, got))
        report(wrong, "CODE 7 @12696: both potions' timers in 400 pulses, half of them on a rest")
    return report.ok


def respawn_model(level: bytes, objs: list, lv: int, me, light: int, roll: int, flag: int, draw):
    """FORMAT **Death and respawn**, CODE 7 @14300: (type, cell) or None."""
    for slot in range(3):
        kind, freq = _s16(level, 0x1B6 + 4 * slot), _s16(level, 0x1B8 + 4 * slot)
        if kind == -1:
            continue
        if roll < freq and (lv != 24 or flag):
            break
        roll -= freq
    else:
        return None
    reach, tries = 2 if flag and lv in (13, 24) else light, 16
    while tries:
        a, b, c = draw(), draw(), draw()
        d = [reach if a & 1 else -reach, b % (2 * reach + 1) - reach]
        if c & 1:
            d.reverse()
        x, y = me[0] + d[0], me[1] + d[1]
        if not (0 <= x < 32 and 0 <= y < 32):
            continue
        tries -= 1
        if _sector(level, x, y)[0] != 1:
            continue
        at = _s16(level, 450 + 16 * (32 * y + x) + 12)
        while at != -1 and not objs[at][0] & 0x4000:
            at = objs[at][1]
        if at == -1:
            return kind, (x, y)
    return None


def check_respawn(emu: PidEmulator) -> bool:
    """CODE 7 @14300, @8280 and JT 245: where a new creature comes from, the arena's last deaths and the wake on a rest."""
    HitModel.CAT = [emu.read(A5 - 0x104A + 0x5C * t, 0x5C) for t in range(17)]
    maps = (ROOT / "data/hfs/Pathways_1995/Maps").read_bytes()
    rng, report, log, draws, p = random.Random(14300), Report(), [], [], new_player(emu)
    level, world, spot = emu.alloc(16834), emu.alloc(9112), emu.alloc(8)
    long = lambda e, k: s32(e.arg(k))                                                    # noqa: E731
    with Patched(emu) as pt:
        for at, n in ((WORLD_PTR, 4), (LEVEL_PTR, 4)):
            pt.keep(at, n)
        emu.write(WORLD_PTR, world.to_bytes(4, "big"))
        emu.write(LEVEL_PTR, level.to_bytes(4, "big"))
        pt.hook("JT 150", lambda e: draws.append(rng.randrange(65536)) or draws[-1])
        with Patched(emu) as inner:
            room = [1]
            inner.hook("JT 241", lambda e: log.append(("place", e.u32(e.arg(0)), e.u32(e.arg(0) + 4), long(e, 1))) or room[0])
            inner.hook("CODE 7 @5886", lambda e: log.append(("wake", long(e, 0))))
            wrong, came, gave_up, redrawn = [], 0, 0, 0
            for k in range(3000):
                lv = rng.choice((13, 24, 24, *range(25)))
                data = bytearray(maps[16834 * lv:16834 * lv + 16834])
                if rng.random() < 0.6:                     # fuller lists than the shipped levels have
                    data[0x1B6:0x1C2] = b"".join(w16(v) for _ in range(3) for v in (rng.choice((-1, *range(17))), rng.choice((0, 5, 40, 120, 256))))
                for c in range(1024):
                    data[450 + 16 * c + 12:450 + 16 * c + 14] = b"\xFF\xFF"
                floor = [c for c in range(1024) if data[450 + 16 * c + 14] & 15 == 1]
                me = divmod(rng.choice(floor), 32)[::-1] if rng.random() < 0.8 else (rng.randrange(32), rng.randrange(32))
                objs = []
                for y in range(max(0, me[1] - 7), min(32, me[1] + 8)):
                    for x in range(max(0, me[0] - 7), min(32, me[0] + 8)):
                        head = 450 + 16 * (32 * y + x) + 12
                        for _ in range(rng.choice((0, 0, 1, 2) if k % 3 else (0, 1, 2, 3))):
                            if len(objs) < 500:
                                objs.append((rng.choice((0, 7, 0x2007, 0x8000, 0x4007, 0xC007)), _s16(data, head)))
                                data[head:head + 2] = w16(len(objs) - 1)
                goggles, torch, flag, count = rng.random() < 0.2, rng.random() < 0.5, rng.randrange(2), rng.randrange(61)
                reset_player(emu, p)
                emu.write(p + 0x54, w16(lv))
                emu.write(p + 0x56, l32((me[0] << 10) + rng.randrange(1024)) + l32((me[1] << 10) + rng.randrange(1024)))
                emu.write(p + 0x132, bytes((goggles,)))
                emu.write(p + 0x135, bytes((torch,)))
                emu.write(level, bytes(data))
                emu.write(world, w16(count))
                emu.write(world + 0x3D8, b"".join(bytes(10) + w16(a) + bytes(2) + w16(b) for a, b in objs))
                room[0] = rng.random() < 0.8
                log.clear(), draws.clear()
                if flag or k % 2:
                    roll = rng.randrange(256)
                    emu.call("CODE 7 @14300", roll, flag)
                else:                                      # the way JT 250 calls it
                    emu.call("CODE 7 @14254")
                    r = draws.pop(0)
                    roll = (r ^ r >> 8) & 255
                total = len(draws)
                try:
                    got, short = respawn_model(bytes(data), objs, lv, me, 7 if goggles else 5 if torch else 3, roll, flag,
                                               lambda: draws.pop(0)), False
                except IndexError:                         # the rules ask for more random numbers than the game took
                    got, short = None, True
                want = []
                if got:
                    want = [("place", (got[1][0] << 10) + 512, (got[1][1] << 10) + 512, got[0])] + [("wake", count - 1)] * room[0]
                    came += 1
                gave_up += total >= 48 and not got
                redrawn += total > 48
                if log != want or draws or short:
                    wrong.append((lv, me, roll, flag, log[:], want, total, len(draws), short))
            report(wrong, f"CODE 7 @14300: 3000 rolls, {came} creatures placed, {gave_up} gave up after 16 tries")

            wrong, woken = [], 0                           # JT 245: a rest leaves creatures in type 8 cells asleep
            for _ in range(400):
                data = bytearray(16834)
                for c in range(1024):
                    data[450 + 16 * c + 14] = rng.randrange(16) << 4 | rng.choice((1, 1, 8, rng.randrange(16)))
                me, rows, objs = [rng.randrange(3000, 29000) for _ in range(2)], [], []
                reach, flag = rng.choice((2560, 8192)), rng.randrange(2)
                for k in range(rng.randrange(1, 20)):
                    d = rng.choice((reach - 1, reach, reach + 1, rng.randrange(12000)))
                    dx = rng.randrange(-d, d + 1)
                    at = [me[0] + dx, me[1] + rng.choice((-1, 1)) * (d - abs(dx))]
                    if not all(0 <= v < 32768 for v in at):
                        at = [v % 32768 for v in at]
                    rows.append((rng.randrange(17), 50, 0, k))
                    objs.append((at, rng.choice((0x4007, 0xC007, 0xC007))))
                emu.write(level, bytes(data))
                emu.write(world, w16(len(rows)) + b"".join(w16(v) for r in rows for v in r))
                emu.write(world + 0x3D8, b"".join(l32(at[0]) + l32(at[1]) + bytes(2) + w16(f) + bytes(4) for at, f in objs))
                emu.write(spot, l32(me[0]) + l32(me[1]))
                log.clear()
                emu.call("JT 245", spot, reach, flag)
                want = [("wake", k) for k, (at, f) in enumerate(objs) if f & 0x8000 and abs(at[0] - me[0]) + abs(at[1] - me[1]) < reach
                        and (flag or data[450 + 16 * (32 * (at[1] >> 10) + (at[0] >> 10)) + 14] & 15 != 8)]
                woken += len(want)
                if log != want:
                    wrong.append((flag, reach, log[:], want))
            report(wrong, f"JT 245: 400 wakes by distance, {woken} creatures woken, those in type 8 cells only with the flag")

        wrong, ways, gems = [], 0, 0                       # the arena: a death on level 24
        pt.hook("JT 18", lambda e: log.append(("free route", e.arg(0) & 0xFF)))
        pt.hook("CODE 7 @3922", lambda e: log.append(("shield", long(e, 0) & 0xFF)))
        pt.hook("JT 167", lambda e: log.append(("way out", long(e, 0) & 0xFF)))
        pt.hook("JT 168", lambda e: log.append(("make", *(s16(e.read(e.arg(0) + k, 2)) for k in (0, 2)), long(e, 1))))
        for wave in range(13):
            for left in (0, 1, 2, 5):
                for last in (14, 14, 11, 0):
                    for lv in (24, 23):
                        t0 = [[rng.choice((14, 0, 5)), 10, 0, k] for k in range(left + 1)]
                        dead = rng.randrange(left + 1)
                        t0[dead][0] = last
                        slots = [[k, 4, rng.choice((255, k)), 0, 0] for k in range(left + 1)]
                        m = HitModel(t0, slots, [[0, 0, 0, 0]] * 6, (0, 0))
                        reset_player(emu, p)
                        emu.write(p + 0x54, w16(lv))
                        emu.write(p + 0x1A8, w16(wave))
                        emu.write(world, w16(len(t0)) + b"".join(w16(v) for r in t0 for v in r))
                        emu.write(p + 0x216, w16(len(slots)) + b"".join(w16(s[0]) + bytes(s[1:3]) + bytes(12) for s in slots))
                        log.clear()
                        emu.call("CODE 7 @8280", dead)
                        m.remove(dead)
                        if lv == 24 and left < 2:
                            if wave != 12 or left == 0:
                                m.log.append(("way out", 1))
                                ways += 1
                                if wave == 12 and last == 14:
                                    m.log.append(("make", 14, 16, 32))
                                    gems += 1
                            else:
                                m.log.append(("shield", 0))
                        now = s16(emu.read(world, 2)), s16(emu.read(p + 0x216, 2))
                        rest = [[s16(emu.read(world + 2 + 8 * k + 2 * j, 2)) for j in range(4)] for k in range(now[0])]
                        if log != m.log or now != (left, left) or rest != m.t0:
                            wrong.append((wave, left, last, lv, log[:], m.log, now))
        report(wrong, f"CODE 7 @8280: {13 * 4 * 4 * 2} deaths on levels 23 and 24; the way out opened {ways} times, the Alien Gemstone left {gems} times")
        for mode, want in ((1, 0xFFFF), (0, 0xFF3F)):      # JT 246 itself: type 14's immunity
            at = A5 - 0x104A + 14 * 0x5C + 8
            pt.keep(at, 2)
            pt.original(7, 3922, 48)
            emu.write(at, b"\0\0")
            emu.call("JT 246", mode)
            report([] if int.from_bytes(emu.read(at, 2), "big") == want else [(mode, emu.read(at, 2).hex())],
                   f"JT 246 with {mode}: type 14's immunity is ${want:04X}")
    return report.ok


def keep_out_model(void, x: int, y: int) -> tuple[int, int]:
    """FORMAT **Void keep-out**, CODE 7 @11914: the offsets in the cell after it. void(dx, dy) tells a neighbour's type."""
    side = -1 if x < 409 else 1 if x > 614 else 0
    end = -1 if y < 409 else 1 if y > 614 else 0
    nx = (409 if side < 0 else 614) if side and void(side, 0) else x
    ny = (409 if end < 0 else 614) if end and void(0, end) else y
    if (side and void(side, 0)) or (end and void(0, end)):
        return nx, ny
    if side and end and void(side, end):
        if (side, end) == (-1, -1) and x + y < 409:
            return (x - y + 409) // 2, (y - x + 409) // 2
        if (side, end) == (1, -1) and x - y > 615:
            return (x + y + 615) // 2, (x + y - 615) // 2
        if (side, end) == (-1, 1) and y - x > 615:
            return (x + y - 615) // 2, (x + y + 615) // 2
        if (side, end) == (1, 1) and x + y > 1639:
            return (x - y + 1639) // 2, (y - x + 1639) // 2
    return x, y


def check_keep_out(emu: PidEmulator) -> bool:
    """CODE 7 @11914: the void keeps the player 409 away from its faces and cuts its corners."""
    maps = (ROOT / "data/hfs/Pathways_1995/Maps").read_bytes()
    rng, report, p, seen = random.Random(11914), Report(), new_player(emu), []
    level, old, new = emu.alloc(16834), emu.alloc(8), emu.alloc(8)
    point = lambda e, at: (s32(e.u32(at)), s32(e.u32(at + 4)))                           # noqa: E731
    put = lambda at, q: emu.write(at, l32(q[0]) + l32(q[1]))                             # noqa: E731
    edges = (0, 1, 204, 205, 408, 409, 410, 511, 613, 614, 615, 616, 818, 819, 1022, 1023)
    with Patched(emu) as pt:
        pt.keep(LEVEL_PTR, 4)
        emu.write(LEVEL_PTR, level.to_bytes(4, "big"))
        moved, undo = {}, [0]
        pt.hook("CODE 7 @11560", lambda e: seen.append((point(e, e.arg(0)), point(e, e.arg(1)))) or ("to" in moved and put(e.arg(1), moved["to"]) or None))
        pt.hook("CODE 7 @3242", lambda e: seen.append((point(e, e.arg(0)), point(e, e.arg(1)))) or 1 - undo[0])
        wrong, cut, stopped = [], 0, 0
        around = [(i, j) for j in (-1, 0, 1) for i in (-1, 0, 1) if i or j]
        for mask in range(256):                            # every ring of void and open cells
            data = bytearray(16834)
            for c in range(1024):
                data[450 + 16 * c + 14] = 0x31
            for k, (i, j) in enumerate(around):
                data[450 + 16 * (32 * (9 + j) + 12 + i) + 14] = rng.randrange(16) << 4 | (0 if mask >> k & 1 else rng.randrange(1, 10))
            emu.write(level, bytes(data))
            void = lambda i, j, mask=mask: mask >> around.index((i, j)) & 1              # noqa: E731
            for _ in range(24):
                x, y = (rng.choice(edges) if rng.random() < 0.5 else rng.randrange(1024) for _ in range(2))
                if rng.random() < 0.3:                     # close to a corner's cut
                    x = rng.randrange(0, 409)
                    y = max(0, min(1023, 409 - x + rng.randrange(-2, 3)))
                    x, y = (1023 - x if rng.random() < 0.5 else x), (1023 - y if rng.random() < 0.5 else y)
                a = [12 * 1024 + rng.randrange(1024), 9 * 1024 + rng.randrange(1024)]
                b = [12 * 1024 + x, 9 * 1024 + y]
                moved.clear()
                if rng.random() < 0.2:                     # the blocked-cell step changed the point first
                    moved["to"] = b
                    start = [v + rng.randrange(-300, 300) for v in b]
                else:
                    start = b
                undo[0] = rng.random() < 0.1
                put(old, a), put(new, start)
                seen.clear()
                emu.call("CODE 7 @11914", old, new)
                nx, ny = keep_out_model(void, x, y)
                want = (12 * 1024 + nx, 9 * 1024 + ny)
                diagonal = (nx != x and ny != y) and not (nx in (409, 614) and ny in (409, 614))
                cut += diagonal
                stopped += (nx, ny) != (x, y) and not diagonal
                if seen != [(tuple(a), tuple(start)), (tuple(a), want)] or point(emu, new) != (tuple(a) if undo[0] else want) \
                        or point(emu, old) != tuple(a):
                    wrong.append((bin(mask), (x, y), seen[:], want, undo[0]))
        report(wrong, f"CODE 7 @11914: 256 rings of cells, {256 * 24} steps: {stopped} stopped at a face, {cut} at a cut corner")

        wrong, n, held = [], 0, 0                          # and on the shipped levels, with the cells each has
        moved.clear()
        undo[0] = 0
        for lv in range(25):
            data = maps[16834 * lv:16834 * lv + 16834]
            emu.write(level, data)
            open_ = [c for c in range(1024) if data[450 + 16 * c + 14] & 15 and 0 < c & 31 < 31 and 0 < c >> 5 < 31]
            for c in rng.sample(open_, min(90, len(open_))):
                i, j = c & 31, c >> 5
                x, y = rng.randrange(1024), rng.randrange(1024)
                put(old, (i * 1024 + 512, j * 1024 + 512)), put(new, (i * 1024 + x, j * 1024 + y))
                emu.call("CODE 7 @11914", old, new)
                nx, ny = keep_out_model(lambda a, b: _sector(data, i + a, j + b)[0] == 0, x, y)
                n += 1
                held += (nx, ny) != (x, y)
                if point(emu, new) != (i * 1024 + nx, j * 1024 + ny):
                    wrong.append((lv, i, j, x, y, point(emu, new), (nx, ny)))
        report(wrong, f"CODE 7 @11914: {n} points on the 25 levels, {held} kept off a wall")
    return report.ok


def check_floor_items(emu: PidEmulator) -> bool:
    """CODE 7 @13632 and CODE 6 @7066: the bodies and things the player is told of, and where a dropped item lands."""
    cos_t, sin_t, _ = trig_tables()
    rng, report, log, draws, p = random.Random(13632), Report(), [], [], new_player(emu)
    level, world, at = emu.alloc(16834), emu.alloc(9112), emu.alloc(8)
    names, lines, things = string_list(2001), string_list(2005), string_list(2002)
    cat = [emu.read(A5 - 0x104A + 0x5C * t, 0x5C) for t in range(17)]
    table = [[s16(emu.read(A5 - 0x9A0 + 10 * k + 2 * j, 2)) for j in range(3)] for k in range(18)]
    with Patched(emu) as pt:
        for a, n in ((WORLD_PTR, 4), (LEVEL_PTR, 4), (A5 - 0x1A8E, 8), (A5 - 0x650, 256)):
            pt.keep(a, n)
        for a, ptr in ((WORLD_PTR, world), (LEVEL_PTR, level), (A5 - 0x1A8E, emu.alloc(b"".join(map(w16, cos_t)))),
                       (A5 - 0x1A92, emu.alloc(b"".join(map(w16, sin_t))))):
            pt.keep(a, 4)
            emu.write(a, ptr.to_bytes(4, "big"))
        lists = {2001: names, 2002: things, 2005: lines}
        pt.hook("JT 272", lambda e: (e.write(e.arg(0), lists[e.arg(1)][s32(e.arg(2))].encode("mac_roman") + b"\0"), e.arg(0))[1])
        pt.hook("JT 112", lambda e: log.append(e.read(e.arg(0), 160).split(b"\0")[0].decode("mac_roman")))
        pt.hook("JT 150", lambda e: draws.append(rng.randrange(65536)) or draws[-1])

        wrong, dead, seen = [], 0, 0
        for _ in range(1500):
            kinds = [rng.choice((-1, *range(17), *range(17))) for _ in range(3)]
            data = bytearray(16834)
            data[0x1B6:0x1C2] = b"".join(w16(k) + w16(10) for k in kinds)
            chain = []
            for _ in range(rng.randrange(0, 5)):
                k = rng.choice([v for v in kinds if v != -1] or [0])
                word = lambda off: _s16(cat[k], off)                                     # noqa: E731, B023
                if rng.random() < 0.5:                     # a body, or just off either end of its frames
                    d = 0xC000 | (word(4) & 63) << 7 | (word(0x2E) + word(0x30) + rng.randrange(-1, word(0x20) + 1)) & 127
                    if rng.random() < 0.15:
                        d = d & 0x1FFF | rng.choice((0x2000, 0xE000))
                elif rng.random() < 0.8:                   # something named in the table, or just past it
                    sel, first, count = rng.choice(table)
                    d = 0xC000 | sel << 7 | (first + rng.randrange(-1, count + 1)) & 127
                    if rng.random() < 0.15:
                        d = d & 0x1FFF | 0x4000
                else:
                    d = rng.randrange(65536)
                chain.append(d)
            rows = rng.sample(range(500), len(chain))
            x, y = rng.randrange(32), rng.randrange(32)
            data[450 + 16 * (32 * y + x) + 12:450 + 16 * (32 * y + x) + 14] = w16(rows[0] if rows else -1)
            emu.write(level, bytes(data))
            emu.write(world + 0x1E2, w16(0))
            for k, d in enumerate(chain):
                emu.write(world + 0x3D8 + 16 * rows[k], l32(x << 10) + l32(y << 10) + w16(d) + w16(0) + w16(0) + w16((rows + [-1])[k + 1]))
            emu.write(at, w16(x) + w16(y))
            log.clear()
            emu.call("CODE 7 @13632", at)
            want = []
            for d in chain:
                sel, frame, body = (d >> 7 & 63) + (0 if d >> 13 == 6 else 64), d & 127, None
                for k in kinds:
                    if k != -1 and _s16(cat[k], 4) & 0xFFF == sel and 0 <= frame - _s16(cat[k], 0x2E) - _s16(cat[k], 0x30) < _s16(cat[k], 0x20):
                        body = k
                if body is not None:
                    want.append(lines[12].replace("%s", names[body]))
                    dead += 1
                    continue
                row = next((i for i, (s, f, n) in enumerate(table) if s == sel and f <= frame < f + n), None)
                if row is not None:
                    want.append(things[row])
                    seen += 1
            if log != want:
                wrong.append((kinds, [hex(d) for d in chain], log[:], want))
        report(wrong, f"CODE 7 @13632: 1500 cells, {dead} bodies and {seen} other things named")

        wrong, landed, tried = [], {}, 0                   # where a dropped item lands
        for _ in range(1500):
            data = bytearray(16834)
            x, y = rng.randrange(1, 31), rng.randrange(1, 31)
            for c in range(1024):
                data[450 + 16 * c + 14] = 1
            exit_ = rng.random() < 0.08
            data[450 + 16 * (32 * y + x) + 14] = rng.randrange(16) << 4 | (3 if exit_ else rng.choice((1, 2, 4, 6, 8, 9)))
            me = [(x << 10) + rng.randrange(1024), (y << 10) + rng.randrange(1024)]
            spread, items = rng.choice((90, 170, 230, 400)), []
            for _ in range(rng.choice((0, 1, 3, 8, 16, 29))):
                a = rng.randrange(512)
                r = rng.choice((0, 84, 85, 86, 170, rng.randrange(spread)))
                items.append([me[0] + (cos_t[a] * r >> 10), me[1] + (sin_t[a] * r >> 10)])
            rows = rng.sample(range(500), len(items))
            emu.write(level, bytes(data))
            emu.write(world + 0x1E2, w16(len(items)) + b"".join(w16(r) + w16(0) for r in rows))
            for r, q in zip(rows, items):
                emu.write(world + 0x3D8 + 16 * r, l32(q[0]) + l32(q[1]))
            emu.write(at, l32(me[0]) + l32(me[1]))
            draws.clear()
            got = emu.call("CODE 6 @7066", at)["d0"] & 0xFF
            want, used = None, 0
            for k in range(0 if exit_ else 16):
                q = me
                if k:
                    a = draws[used] & 511 if used < len(draws) else 0
                    q, used = [me[0] + (cos_t[a] * 170 >> 10), me[1] + (sin_t[a] * 170 >> 10)], used + 1
                if [v >> 10 for v in q] == [x, y] and all(octile(i, q) >= 85 for i in items):
                    want = q
                    break
            tried += used
            how = "at the player" if want is me else "beside" if want else "nowhere"
            landed[how] = landed.get(how, 0) + 1
            after = [s32(emu.u32(at + k)) for k in (0, 4)]
            if bool(got) != bool(want) or after != (want or me) or used != len(draws):
                wrong.append((exit_, me, len(items), got, after, want, used, len(draws)))
        report(wrong, f"CODE 6 @7066: 1500 drops ({', '.join(f'{v} {k}' for k, v in sorted(landed.items()))}), {tried} second tries")
    return report.ok


def check_leftovers(emu: PidEmulator) -> bool:
    """CODE 7 @11344, @6976, @4878, CODE 6 @3010, JT 228 and CODE 5 @17190: ranges, waypoints, missiles, drops and cell drawers."""
    HitModel.CAT = [emu.read(A5 - 0x104A + 0x5C * t, 0x5C) for t in range(17)]
    raw = emu.read(CATALOG, 71 * 16)
    cat = [[_s16(raw, 16 * i + 2 * k) for k in range(8)] for i in range(71)]
    rng, report, log, p = random.Random(11344), Report(), [], new_player(emu)
    level, world, a, b, out = emu.alloc(16834), emu.alloc(9112), emu.alloc(8), emu.alloc(8), emu.alloc(2)
    long = lambda e, k: s32(e.arg(k))                                                    # noqa: E731
    with Patched(emu) as pt:
        for at, n in ((WORLD_PTR, 4), (LEVEL_PTR, 4), (A5 - 0x650, 256)):
            pt.keep(at, n)
        emu.write(WORLD_PTR, l32(world))
        emu.write(LEVEL_PTR, l32(level))

        def creatures(n, total, near, reach):
            """total creatures round a point, the first n of a random order active; (objects, t0 to object, slots)."""
            where = rng.sample(range(total), total)
            objs = [[near[k] + rng.randrange(-reach, reach) for k in (0, 1)] for _ in range(total)]
            order = rng.sample(range(total), total)[:n]
            emu.write(world, w16(total) + b"".join(w16(rng.randrange(17)) + w16(9) + w16(0) + w16(where[k]) for k in range(total)))
            emu.write(world + 0x3D8, b"".join(l32(o[0]) + l32(o[1]) + w16(0) + w16(7 if where.index(k) in order else -0x7FF9) + l32(-1)
                                              for k, o in enumerate(objs)))
            emu.write(p + 0x216, w16(n) + b"".join(w16(k) + bytes((1, 255)) + bytes(12) for k in order))
            return objs, where, order

        # who wakes and who goes back to sleep when the player enters a cell
        fns = [(code_addr(7, o), emu.read(code_addr(7, o), 6)) for o in (5886, 6134, 7392, 7284)]
        pt.hook("CODE 7 @5886", lambda e: log.append(("wake", long(e, 0))))
        pt.hook("CODE 7 @6134", lambda e: log.append(("sleep", long(e, 0))))
        wrong, woken, slept = [], 0, 0
        for _ in range(500):
            reset_player(emu, p)
            total = rng.randrange(1, 30)
            cell = (rng.randrange(10, 22), rng.randrange(10, 22))
            objs, where, order = creatures(min(total, rng.randrange(13)), total, [(v << 10) + 512 for v in cell], rng.choice((4000, 9500)))
            emu.write(a, w16(cell[0]) + w16(cell[1]))
            log.clear()
            emu.call("CODE 7 @11344", a)
            want = []
            for k in range(total):
                far = sum(abs((objs[where[k]][j] >> 10) - cell[j]) for j in (0, 1))
                if k not in order and far <= 2:
                    want.append(("wake", k))
                elif k in order and far >= 8:
                    want.append(("sleep", order.index(k)))
            woken, slept = woken + sum(x[0] == "wake" for x in want), slept + sum(x[0] == "sleep" for x in want)
            flags = [emu.read(p + 0x21A + 16 * k, 1)[0] for k in range(len(order))]
            if log != want or flags != [0x81] * len(order):
                wrong.append((cell, log[:], want, flags))
        report(wrong, f"CODE 7 @11344: 500 cells entered: {woken} creatures woken within 2 cells, {slept} put to sleep 8 or more away")

        # when a walking creature has reached its waypoint
        allowed = [True]
        pt.hook("CODE 7 @7392", lambda e: int(allowed[0]))
        pt.hook("CODE 7 @7284", lambda e: log.append(("next",)))
        pt.hook("JT 159", lambda e: e.write(world + 0x3D8 + 16 * long(e, 0), e.read(e.arg(1), 8)))
        cos_t, sin_t, _ = trig_tables()
        pt.keep(A5 - 0x1A92, 8)
        emu.write(A5 - 0x1A92, l32(emu.alloc(b"".join(map(w16, sin_t)))) + l32(emu.alloc(b"".join(map(w16, cos_t)))))
        wrong, reached, past = [], 0, 0
        for _ in range(1500):
            at, heading, dist = [rng.randrange(8000, 24000) for _ in range(2)], rng.randrange(512), rng.randrange(0, 1500)
            allowed[0] = rng.random() < 0.9
            objs, where, order = creatures(1, 1, at, 1)
            emu.write(world + 0x3D8, l32(at[0]) + l32(at[1]))
            to = [at[0] + (cos_t[heading] * dist >> 10), at[1] + (sin_t[heading] * dist >> 10)]
            way = [(v >> 10) + rng.choice((-1, 0, 0, 0, 1)) for v in to]
            emu.write(p + 0x218 + 10, w16(heading) + w16(way[0]) + w16(way[1]))
            log.clear()
            moved = emu.call("CODE 7 @6976", p + 0x218, 0, dist)["d0"] & 0xFF
            there = []
            for k, back in ((0, 128 <= heading <= 384), (1, heading >= 256)):
                c, sub = to[k] >> 10, to[k] & 1023
                there.append((sub < 0x300 if back else sub > 0x100) if c == way[k] else (c < way[k]) == back)
            want = [("next",)] if all(there) and allowed[0] else []
            reached, past = reached + len(want), past + bool(want and way != [v >> 10 for v in to])
            now = [s32(emu.u32(world + 0x3D8 + 4 * k)) for k in (0, 1)]
            if log != want or bool(moved) != allowed[0] or now != (to if allowed[0] else at):
                wrong.append((at, heading, dist, way, log[:], want, moved, now, to))
        report(wrong, f"CODE 7 @6976: 1500 steps: {reached} reach the waypoint, {past} of them past its cell")

        # a missile's path against creatures and the player, straight along an axis too
        wrong, hits, straight = [], {"creature": 0, "player": 0, "nothing": 0}, 0
        for _ in range(3000):
            me = [rng.randrange(8000, 24000) for _ in range(2)]
            n = rng.randrange(0, 8)
            objs, where, order = creatures(n, n, me, 1500)
            kinds = [_s16(emu.read(world + 2 + 8 * k, 2), 0) for k in range(n)]
            states = [rng.choice((0, 1, 2, 4)) for _ in range(n)]
            for k in range(n):
                emu.write(p + 0x21A + 16 * k, bytes((states[k],)))
            emu.write(p + 0x56, l32(me[0]) + l32(me[1]))
            old = [v + rng.randrange(-1500, 1500) for v in me]
            new = [v + rng.randrange(-1200, 1200) for v in old]
            for k in (0, 1):
                if rng.random() < 0.25:
                    new[k] = old[k]
            m = MissileModel(None, [[kinds[k], 9, 0, where[k]] for k in range(n)], [[order[k], states[k], 255, 0, 0, 0, 0] for k in range(n)],
                             [o + [0, 7] for o in objs], me)
            cls, owner, mask = rng.choice((1, 4, 64, 128)), rng.choice((12, *range(n))), rng.choice((1, 2))
            emu.write(a, l32(old[0]) + l32(old[1]))
            emu.write(b, l32(new[0]) + l32(new[1]))
            emu.write(out, w16(99))
            hit = emu.call("CODE 7 @4878", cls, a, b, owner, mask, out)["d0"] & 0xFF
            want = m.sweep(old, new, cls, owner, mask)
            hits["nothing" if want is None else "player" if want == -1 else "creature"] += 1
            straight += want is not None and (new[0] == old[0] or new[1] == old[1])
            if bool(hit) != (want is not None) or hit and s16(emu.read(out, 2)) != want:
                wrong.append((old, new, me, cls, owner, mask, hit, s16(emu.read(out, 2)), want))
        report(wrong, f"CODE 7 @4878: 3000 missile moves ({hits['creature']} hit a creature, {hits['player']} the player); "
                      f"{straight} of the hits came straight along an axis")

        # dropping something that is in use, with Alien Gemstones about
        for addr, code in fns:
            emu.write(addr, code)
        room = [True]
        pt.hook("CODE 6 @7066", lambda e: int(room[0]))
        pt.hook("CODE 6 @1534", lambda e: log.append(("use", long(e, 0))))
        pt.hook("CODE 6 @8206", lambda e: log.append(("score", long(e, 1))))
        pt.hook("JT 112", lambda e: log.append(("post",)))
        for t in ("JT 100", "JT 101", "JT 103", "JT 104", "JT 105", "JT 107", "JT 108"):
            pt.hook(t)
        pt.hook("JT 272", lambda e: (e.write(e.arg(0), b"%s\0"), e.arg(0))[1])
        pt.hook("JT 348", lambda e: 1)
        pt.hook("JT 157", lambda e: log.append(("object", e.arg(1) & 0xFFFF, e.arg(2) & 0xFFFF)) or 77)
        wrong, codes, in_use, gems = [], {}, 0, 0
        pool = [32, 32, 10, 8, 6, 0, 29, 45, 51, 16, 33]
        for _ in range(800):
            recs, root = lay_out(random_tree(rng, cat, pool, 4), cat, rng)
            m = InvModel(cat, recs, root)
            rows = m.visible()
            row = rng.randrange(len(rows))
            i = rows[row]
            m.r[i][1] |= int(rng.random() < 0.4)
            used, t1, free, room[0] = m.r[i][1] & 1, rng.choice((0, 5, 29, 30)), rng.choice((40, 40, 6, 1)), rng.random() < 0.85
            reset_player(emu, p)
            emu.write(p + 0x33A, w16(root) + b"".join(w16(v) for r in m.r for v in r))
            emu.write(p + 0x139, b"\5")
            emu.write(world, bytes(9112))
            emu.write(world + 0x1E2, w16(t1) + w16(-1) * 60)
            emu.write(world + 0x25C, b"".join(w16(-1 if k < free else 1) + w16(0) * 2 + w16(-1) for k in range(40)))
            size = 1 + (len(m.every(m.r[i][2])) if m.holds(i) and m.r[i][2] != -1 else 0)
            log.clear()
            got = s16(w16(emu.call("JT 215", row)["d0"]))
            want = 7 if t1 >= 30 or size > free else -20 if room[0] else 4
            codes[want] = codes.get(want, 0) + 1
            gem, calls = 5, []
            if want == -20:
                calls = [("use", row)] * used + [("score", -1), ("post",), ("object", 0xC000 | 0, 7)]
                m.free(i)
                gem = int(m.gem_drains())
                in_use, gems = in_use + used, gems + gem
            live = [[_s16(v, 2 * j) for j in range(4)] for v in (emu.read(p + 0x33C + 8 * k, 8) for k in range(256))]
            same = all(live[k] == m.r[k] if m.r[k][0] != -1 else live[k][0] == -1 for k in range(256))
            heard = [x if x[0] != "object" else ("object", x[1] & 0xC000, x[2]) for x in log]
            lying = s16(emu.read(world + 0x1E2, 2))
            if got != want or heard != calls or emu.read(p + 0x139, 1)[0] != gem or not same or lying != t1 + (want == -20):
                wrong.append((m.r[i], t1, free, size, room[0], got, want, log[:], calls, emu.read(p + 0x139, 1)[0], gem, same, lying))
        report(wrong, f"JT 215: 800 drops (codes {', '.join(f'{c}: {k}' for c, k in sorted(codes.items()))}): {in_use} put out of use first, "
                      f"{gems} leave a gem that drains")

        # the Cedar Box when a saved game is read: JT 228
        wrong, armed = [], 0
        for _ in range(300):
            recs, root = lay_out(random_tree(rng, cat, [8, 8, 6, 10, 0, 51], 4), cat, rng)
            m = InvModel(cat, recs, root)
            clone, timer = rng.choice((0, 0, 51, 7)), rng.randrange(1, 3000)
            reset_player(emu, p)
            emu.write(p + 0x33A, w16(root) + b"".join(w16(v) for r in m.r for v in r))
            emu.write(p + 0x144, w16(timer) + w16(clone))
            emu.call("JT 228")
            box = next((k for k in m.every() if m.r[k][0] == 8), -1)   # JT 224 looks inside bags too
            go = box != -1 and m.r[box][2] == -1 and clone != 0
            armed += go
            if s16(emu.read(p + 0x144, 2)) != (3600 if go else timer):
                wrong.append((m.r[box], clone, timer, s16(emu.read(p + 0x144, 2))))
        report(wrong, f"JT 228: 300 inventories from a save: {armed} set the Cedar Box's timer again")

        # which extra faces a cell draws
        for name, at in (("door", 16202), ("exit", 16912), ("secret door", 17146), ("panel", 16648)):
            pt.hook(f"CODE 5 @{at}", lambda e, name=name: log.append((name, *(long(e, k) & 0xFFFFFFFF for k in (0, 1, 2)))))
        view, wrong, panels = emu.alloc(0x60), [], 0
        for nibble in range(16):
            for _ in range(60):
                x, y, addl, side = rng.randrange(32), rng.randrange(32), rng.randrange(256), rng.randrange(4)
                glow, lit = [x, y] if rng.random() < 0.6 else [rng.randrange(32), y], rng.choice((0, 1, 6))
                emu.write(level + 450 + 16 * (32 * y + x) + 12, w16(-1) + bytes((rng.randrange(16) << 4 | nibble, addl)))
                emu.write(p + 0x18A, b"".join(w16(v) for v in (*glow, side, lit)))
                emu.write(a, w16(x) + w16(y))
                log.clear()
                emu.call("CODE 5 @17190", view, a)
                want = {2: [("door", view, addl)], 3: [("exit", view, a, addl)], 5: [("secret door", view, a, addl)]}.get(nibble, [])
                if lit and glow == [x, y]:
                    want = want + [("panel", view, a, side)]
                    panels += 1
                if [v[:len(w)] for v, w in zip(log, want)] != want or len(log) != len(want):
                    wrong.append((nibble, x, y, addl, side, glow, lit, log[:], want))
        report(wrong, f"CODE 5 @17190: 960 cells of all 16 types: doors, exits, secret doors, and {panels} with the Sentinel's panel")
    return report.ok


class SoundModel:
    """FORMAT **Playing a sound** and **Channels**: the sound groups, three channel records and the pitch."""

    def __init__(self, sizes, rates):
        self.sizes, self.fresh = sizes, rates              # id: bytes, id: the sample rate in the resource
        self.groups, self.loads = [], 0                    # [id, last used, [load number per variant]], oldest first
        self.rate, self.name = {}, {}                      # load number: the rate in memory now, the resource id
        self.ch = [[False, None, 0, 0] for _ in range(3)]  # busy, load number, loudness, saved rate
        self.count, self.stereo, self.pitch, self.turbo, self.volume, self.log = 0, False, 1, False, 7, []

    def total(self):
        return sum(self.sizes[self.name[h]] for g in self.groups for h in g[2])

    def evict(self):                                       # CODE 2 @19986: the least recently used, the first of equals
        g = min(self.groups, key=lambda g: g[1])
        self.log += [("release", self.name[h]) for h in g[2]]
        self.groups.remove(g)

    def group(self, sound, now):                           # CODE 2 @20388, @20192
        g = next((g for g in self.groups if g[0] == sound), None)
        if g is None:
            if len(self.groups) == 64:
                self.evict()
            g = [sound, now, []]
            for k in range(5):
                if sound + k not in self.sizes:
                    break
                self.loads += 1
                self.rate[self.loads], self.name[self.loads] = self.fresh[sound + k], sound + k
                g[2].append(self.loads)
            self.groups.append(g)
            while self.total() > 256000:
                self.evict()
        return g

    def quiet(self, k):                                    # CODE 2 @20496, @20440
        c = self.ch[k]
        self.log += [("now", k, 4, 0, 0), ("now", k, 3, 0, 0)]
        if c[1] is not None:
            self.rate[c[1]] = c[3]
        c[0], c[1] = False, None

    def play(self, sound, channel, mode, distance, angle, now, draw):
        if not self.count or sound == -1 or not self.volume:
            return
        g = self.group(sound, now)
        loud, left, right = sound_mix_model(distance, angle, self.stereo)
        k = 0 if self.count == 1 else channel
        c = self.ch[k]
        if c[0] and not (mode == 0 and loud > c[2] - 64 or mode == 1 and loud > c[2] + 64):
            return
        self.quiet(k)
        h, g[1] = g[2][(draw() & 0x7FFF) % len(g[2])], now
        self.log.append(("do", k, 46, 0, right << 16 | left) if self.stereo else ("do", k, 43, left, 0))
        c[3] = self.rate[h]
        if channel and self.pitch == 0:
            self.rate[h] >>= 1
        if channel and self.pitch == 2:
            self.rate[h] = self.rate[h] << 1 & 0xFFFFFFFF
        if self.turbo:
            self.rate[h] = self.rate[h] << 1 & 0xFFFFFFFF
        c[:3] = True, h, loud
        self.log += [("do", k, 81, 0, ("sound", self.name[h])), ("do", k, 13, 0, 0)]


def check_play_sound(emu: PidEmulator) -> bool:
    """CODE 2 @19392 and the channels: groups and their eviction, who may interrupt whom, levels, pitch and the commands sent."""
    from mac_containers import resources_of_type
    raw = resources_of_type(ROOT / "data/hfs/Pathways_1995/Sounds.rsrc", b"snd ")
    rng, report, log, draws = random.Random(19392), Report(), [], []
    sizes = {k: len(v) for k, v in raw.items()}
    rates = {k: int.from_bytes(v[0x1C:0x20], "big") for k, v in raw.items()}
    starts = sorted(k for k in raw if k - 1 not in raw)
    for k in range(80):                                    # small made-up ones, to pass 64 groups
        sizes[20000 + 10 * k], rates[20000 + 10 * k] = 600, 0x2B7745D1
    groups, records, chans = emu.alloc(0x800), emu.alloc(0x30), [emu.alloc(0x424) for _ in range(3)]
    names, load, loads, fail = {}, {}, [0], set()          # handle: id, handle: load number

    def take(size):                                        # a Pascal call: read the arguments, drop them
        sp = emu.reg("SP")
        emu.set_reg("SP", sp + size)
        return sp

    def get_resource(word):
        sp = take(6)
        k = s16(emu.read(sp, 2))
        if k not in sizes:
            emu.write(sp + 6, bytes(4))
            return
        block = emu.alloc(bytes(0x1C) + rates[k].to_bytes(4, "big") + bytes(16))
        handle = emu.alloc(block.to_bytes(4, "big"))
        loads[0] += 1
        emu.handle_sizes[handle], names[handle], load[handle] = sizes[k], k, loads[0]
        emu.write(sp + 6, handle.to_bytes(4, "big"))

    def command(kind, skip):
        def run(word):
            sp = take(8 + skip)
            at = emu.u32(sp + skip)
            c = emu.read(at, 8)
            long = int.from_bytes(c[4:], "big")
            if _s16(c, 0) == 81:
                long = next((("sound", names[h]) for h in names if emu.u32(h) + 0x14 == long), long)
            log.append((kind, chans.index(emu.u32(sp + skip + 4)), _s16(c, 0), _s16(c, 2), long))
            emu.write(sp + 8 + skip, w16(0))
        return run

    def random_trap(word):
        draws.append(rng.randrange(-32768, 32768))
        emu.write(emu.reg("SP"), w16(draws[-1]))

    def new_channel(word):
        sp = take(14)
        k = (emu.u32(sp + 10) - records) // 16
        log.append(("open", k, s16(emu.read(sp + 8, 2)), emu.u32(sp + 4), s16(emu.read(emu.u32(records + 16 * k + 12) + 0x1E, 2))))
        emu.write(sp + 14, w16(-201 if k in fail else 0))

    def dispose(word):
        sp = take(6)
        log.append(("close", chans.index(emu.u32(sp + 2))))
        emu.write(sp + 6, w16(0))

    mine = {0xA9A0: get_resource, 0xA9A3: lambda w: log.append(("release", names[emu.u32(take(4))])), 0xA861: random_trap,
            0xA803: command("do", 2), 0xA804: command("now", 0), 0xA807: new_channel, 0xA801: dispose}
    before = {w: emu.handlers.get(w) for w in mine}
    emu.handlers.update(mine)
    with Patched(emu) as pt:
        pt.keep(0x260, 1)
        for at, n in ((A5 - 0x1ABA, 0x1E), (A5 - 0x1BCE, 1)):
            pt.keep(at, n)
        pt.original(2, 19392, 524)
        caps = [1, 1]                                      # several channels, stereo
        pt.hook("CODE 2 @18718", lambda e: (e.write(e.arg(0), bytes((caps[0],))), e.write(e.arg(1), bytes((caps[1],))))[2:] or None)
        pt.hook("JT 265", lambda e: log.append(("alert", *(s32(e.arg(k)) for k in range(4)))))

        def fresh(choice=0, stereo=0):
            emu.write(A5 - 0x1AA6, groups.to_bytes(4, "big") + bytes(4) + w16(0))        # groups, total, count
            emu.write(A5 - 0x1AB4, records.to_bytes(4, "big"))
            emu.write(records, b"".join(bytes(12) + c.to_bytes(4, "big") for c in chans))
            emu.write(A5 - 0x1AAE, w16(0) + w16(choice) + bytes((stereo, 0, 1, 0)))
            emu.write(0x260, b"\x07")
            emu.call("JT 93", 1)                           # DATAINIT leaves 0, half speed, until the first tick

        # choosing the channels: CODE 2 @18830, @18948
        wrong = []
        for choice, stereo, many, two in ((a, b, c, d) for a in (0, 1, 2) for b in (0, 1) for c in (0, 1) for d in (0, 1)):
            for broken in ((), (0,), (1,), (2,)):
                fresh()
                caps[:], fail = [many, two], set(broken)
                log.clear()
                emu.write(A5 - 0x1AAC, w16(9))             # whatever it was, it changes
                emu.write(A5 - 0x1AA8, b"\0")
                emu.call("CODE 2 @18830", choice, stereo)
                kind = 1 if choice == 2 and not many else choice
                sound_stereo = int(stereo and two)
                want, n, k = [], {0: 0, 1: 1, 2: 3}[kind], 0
                while k < n:
                    want.append(("open", k, 5, 0xC0 if sound_stereo else 0x80, 128))
                    if k in fail:
                        if k == 2:
                            want.append(("close", 1))
                        want.append(("alert", 1, 128, 13 if k == 0 else 14, -201 if k < 2 else 0))
                        n = 0 if k == 0 else 1
                    k += 1
                got = [s16(emu.read(A5 - at, 2)) for at in (0x1AAE, 0x1AAC)] + [emu.read(A5 - 0x1AAA, 1)[0]]
                if log != want or got != [n, kind, sound_stereo]:
                    wrong.append((choice, stereo, many, two, broken, log[:], want, got, n))
        report(wrong, "CODE 2 @18830, @18948: channels and stereo for 96 settings, machines and failures")
        wrong, changes = [], 0                             # changing the setting in play: silence, close, open again
        fresh(), fail.clear()
        emu.write(A5 - 0x1AA8, b"\0")
        now, n = (0, 0), 0
        for _ in range(200):
            choice, stereo = rng.randrange(3), rng.randrange(2)
            caps[:] = rng.choice(((1, 1), (1, 1), (0, 1), (1, 0)))
            kind = 1 if choice == 2 and not caps[0] else choice
            to, want = (kind, int(stereo and caps[1])), []
            if to != now:
                changes += 1
                want = [("now", k, c, 0, 0) for k in range(n) for c in (4, 3)] + [("close", k) for k in range(n)]
                now, n = to, {0: 0, 1: 1, 2: 3}[kind]
                want += [("open", k, 5, 0xC0 if now[1] else 0x80, 128) for k in range(n)]
            log.clear()
            emu.call("CODE 2 @18830", choice, stereo)
            if log != want or s16(emu.read(A5 - 0x1AAE, 2)) != n:
                wrong.append((choice, stereo, caps[:], to, log[:], want))
        report(wrong, f"the same in play: {changes} of 200 settings really change it, and each stops and closes the old channels first")

        wrong, n, played, kept_out, evicted = [], 0, 0, 0, 0
        for run in range(24):
            caps[:], fail = [1, 1], set()
            fresh()
            choice, stereo = rng.choice((1, 2, 2, 2)), rng.randrange(2)
            emu.write(A5 - 0x1AA8, b"\0")
            emu.write(A5 - 0x1AAC, w16(9))
            emu.call("CODE 2 @18830", choice, stereo)
            m = SoundModel(sizes, rates)
            m.count, m.stereo, m.loads = {1: 1, 2: 3}[choice], bool(stereo), loads[0]
            emu.ticks = rng.randrange(1 << 20)
            pool = [20000 + 10 * k for k in range(80)] if run % 4 == 3 else starts if run % 4 else rng.sample(starts, 8)
            for step in range(150):
                emu.ticks += rng.choice((0, 1, 5, 40))
                log.clear(), m.log.clear(), draws.clear()
                op = rng.random()
                if op < 0.06:
                    m.pitch = rng.randrange(3)
                    emu.call("JT 93", m.pitch)
                elif op < 0.08:
                    m.turbo = not m.turbo
                    emu.write(A5 - 0x1BCE, bytes((m.turbo,)))
                elif op < 0.10:
                    m.volume = rng.choice((0, 7, 1))
                    emu.write(0x260, bytes((m.volume,)))
                elif op < 0.25:                            # a sound ends: its callback
                    k = rng.randrange(m.count)
                    emu.write(chans[k] + 12, (records + 16 * k).to_bytes(4, "big"))
                    emu.call("CODE 2 @19954", emu.alloc(8), chans[k])
                    m.ch[k][0] = False
                elif op < 0.27:
                    emu.call("JT 94")
                    for k in range(m.count):
                        m.quiet(k)
                else:
                    sound = rng.choice(pool) if rng.random() < 0.98 else -1
                    if run % 4 == 3 and rng.random() < 0.8:
                        sound = pool[step % 80]            # more kinds than there are groups
                    args = (sound, rng.randrange(3), rng.choice((0, 0, 1, 1, 2)), rng.choice((0, 900, 1024, 1500, 2048, 2500, 3072, 3300, 9000)), rng.randrange(-512, 512))
                    at = len(m.groups)
                    emu.call("JT 95", *args)
                    m.play(*args, emu.ticks, lambda: draws.pop(0) if draws else 0)
                    played += any(v[:3:2] == ("do", 81) for v in m.log)
                    kept_out += bool(m.groups) and sound != -1 and bool(m.volume) and not any(v[0] == "do" for v in m.log)
                    evicted += at and any(v[0] == "release" for v in m.log)
                n += 1
                count = s16(emu.read(A5 - 0x1A9E, 2))
                table = []
                for k in range(count):
                    g = emu.read(groups + 32 * k, 32)
                    table.append([_s16(g, 6), int.from_bytes(g[2:6], "big"), [load[int.from_bytes(g[10 + 4 * j:14 + 4 * j], "big")] for j in range(_s16(g, 8))]])
                recs = []
                for k in range(3):
                    r = emu.read(records + 16 * k, 12)
                    h = int.from_bytes(r[2:6], "big")
                    recs.append([bool(r[0]), load.get(h), _s16(r, 6), int.from_bytes(r[8:12], "big")])
                busy = [bool(emu.call("JT 96", k)["d0"] & 0xFF) for k in range(3)]
                now = {load[h]: emu.u32(emu.u32(h) + 0x1C) for h in load if load[h] in m.rate}
                if log != m.log or draws or table != m.groups or recs != m.ch or busy != [c[0] for c in m.ch] or \
                        emu.u32(A5 - 0x1AA2) != m.total() or now != m.rate:
                    wrong.append((run, step, log[:], m.log[:]) if log != m.log else
                                 (run, step, recs == m.ch, table == m.groups, busy, emu.u32(A5 - 0x1AA2), m.total(),
                                  {k: (now.get(k), m.rate[k]) for k in m.rate if now.get(k) != m.rate[k]}, len(draws)))
                    break
            emu.write(A5 - 0x1BCE, b"\0")
        report(wrong, f"JT 93-96: {n} steps: {played} sounds started, {kept_out} kept out by a louder one, {evicted} times old groups released")
    for w, h in before.items():
        if h is None:
            del emu.handlers[w]
        else:
            emu.handlers[w] = h
    return report.ok


def check_item_lines(emu: PidEmulator) -> bool:
    """CODE 6 @106, CODE 7 @17102, JT 216 and JT 227: item names and suffixes, the weapon overlay, and an empty gun's new chance."""
    raw = emu.read(CATALOG, 71 * 16)
    cat = [[_s16(raw, 16 * i + 2 * k) for k in range(8)] for i in range(71)]
    guns = [[_s16(emu.read(A5 - 0x810 + 30 * r, 30), 2 * k) for k in range(15)] for r in range(5)]
    rng, report, log, p = random.Random(106), Report(), [], new_player(emu)
    level, world, rec, text = emu.alloc(16834), emu.alloc(9112), emu.alloc(8), emu.alloc(256)
    lists = {k: string_list(k) for k in (2000, 2005, 2008)}
    with Patched(emu) as pt:
        for a in (WORLD_PTR, LEVEL_PTR):
            pt.keep(a, 4)
        pt.keep(A5 - 0x650, 256)
        pt.original(6, 5098, 268)
        emu.write(WORLD_PTR, world.to_bytes(4, "big"))
        emu.write(LEVEL_PTR, level.to_bytes(4, "big"))
        pt.hook("JT 272", lambda e: (e.write(e.arg(0), lists[e.arg(1)][s32(e.arg(2))].encode("mac_roman") + b"\0"), e.arg(0))[1])

        wrong, n, shown = [], 0, set()                     # the inventory line
        suffix = {0: 0, 2: 2, 3: 2, 4: 3, 5: 5, 6: 1, 7: 4, 8: 5}
        for item in range(71):
            if cat[item][1] not in suffix:
                continue
            for state in (0, 1, 2, 3, 0x8001):
                for word2 in (0, 1, 8, 250, -1):
                    for full in (0, 1):
                        emu.write(rec, w16(item) + w16(state) + w16(word2) + w16(-1))
                        emu.write(text, b"\x7F" * 256)
                        emu.call("JT 209", rec, text, full)
                        want = lists[2000][item]
                        if full and 51 <= item <= 57:
                            want += f" (x{word2})" if word2 else lists[2008][0]
                        if full and state & 1:
                            want += lists[2008][suffix[cat[item][1]]]
                            shown.add(suffix[cat[item][1]])
                        got = emu.read(text, 256).split(b"\0")[0].decode("mac_roman")
                        n += 1
                        if got != want:
                            wrong.append((item, state, word2, full, got, want))
        report(wrong, f"JT 209: {n} lines for all 71 items, with {len(shown)} different state suffixes")

        wrong, n = [], 0                                   # the weapon overlay's frame
        for g in guns:
            for state in (0, 1, 2):
                for left in (0, 1):
                    for column in range(max(1, g[13])):
                        reset_player(emu, p)
                        emu.write(p + 0x51, bytes((left,)))
                        emu.write(p + 0x33C + 8 * 7, w16(g[0]) + w16(1) + w16(-1) + w16(-1))
                        emu.write(p + 0x198, w16(7) + w16(0) + w16(state) + w16(column))
                        got = emu.call("JT 256")["d0"] & 0xFFFF
                        frame = (g[10] + left, g[12] + column + left * g[13], g[11] + left)[state]
                        n += 1
                        if got != 0xC000 | g[2] << 7 | frame:
                            wrong.append((g[0], state, left, column, hex(got), frame))
        report(wrong, f"JT 256: {n} overlay frames: 5 weapons, idle, firing and reloading, right- and left-handed")

        # an empty gun's timer after something is taken (JT 216) or cloned (JT 227)
        pt.hook("JT 112", lambda e: log.append(("post",)))
        pt.hook("JT 348", lambda e: 0)
        pt.hook("JT 158", lambda e: log.append(("free", s32(e.arg(0)))))
        pt.hook("JT 100", lambda e: log.append(("rows", s32(e.arg(0)), s32(e.arg(1)))))
        pt.hook("CODE 6 @8206", lambda e: log.append(("score", s32(e.arg(1)))))
        wrong, set_off, refused, helped = [], 0, 0, 0
        pool = [46, 48, 49, 50, 45, 51, 52, 53, 54, 58, 59, 8, 9, 27]
        for trial in range(1200):
            recs, root = lay_out([[rng.choice((46, 48, 49, 50, 45)), 1, []]] + random_tree(rng, cat, pool, 4), cat, rng)
            m = InvModel(cat, recs, root)
            gun = root
            if m.r[gun][0] != 45 and rng.random() < 0.6:   # an empty magazine, or a loaded one
                k = next(k for k in range(256) if m.r[k][0] == -1)
                m.r[k], m.r[gun][2] = [next(i for i in range(51, 61) if m.fits(m.r[gun][0], i)), 0, rng.choice((0, 0, 4)), -1], k
            if m.r[gun][0] == 45:
                m.r[gun][2] = -1
            ready, timer, clone = rng.random() < 0.9, rng.choice((0, 0, 0, 1, 7)), trial % 2
            fill = rng.random() < 0.1
            if fill:                                       # a nearly full inventory: rows hung on the top level
                free = [k for k in range(256) if m.r[k][0] == -1]
                last = [*m.chain(root)][-1]
                for k in free[rng.randrange(3):]:
                    m.r[k], m.r[last][3], last = [12, 0, 0, -1], k, k
            reset_player(emu, p)
            emu.write(p + 0x33A, w16(root) + b"".join(w16(v) for r in m.r for v in r))
            emu.write(p + 0x198, w16(gun if ready else -1) + w16(timer))
            chance = lambda: ready and timer == 0 and m.magazine(gun) == -1              # noqa: E731
            log.clear()
            if clone:
                item, word2 = rng.choice((51, 52, 53, 58, 0)), 6
                emu.write(p + 0x146, w16(item) + w16(word2))
                box = next((k for k in m.every() if m.r[k][0] == 8), -1)
                slot = next((k for k in range(256) if m.r[k][0] == -1), -1)
                emu.call("JT 227")
                want, go = [], False
                if box != -1 and slot != -1:
                    m.r[slot] = [item, 0, word2, -1]
                    if m.r[box][2] == -1:
                        m.r[box][2] = slot
                    else:
                        m.r[m.r[box][2]][3] = slot
                    if slot in m.visible():
                        want = [("rows", m.visible().index(slot), 1)]
                        was = chance
                        go = was()                         # asked with the clone already in the box
                        helped += ready and timer == 0 and not go and m.magazine(gun) == slot
                set_off += go
            else:
                things = [[52, 0, 30, -1]] + [[9, 0, 2, -1], [51, 0, 8, -1]]
                first = rng.randrange(2)                   # a magazine, or a bag with one in it
                emu.write(world + 0x1E2, w16(1) + w16(33) + w16(first))
                emu.write(world + 0x25C, b"".join(w16(v) for r in things for v in r) + b"\xFF\xFF\0\0\0\0\xFF\xFF" * 37)
                room = sum(r[0] == -1 for r in m.r)
                fits, go = room >= 1 + first, chance()     # asked before the thing is in the bag
                got = emu.call("JT 216", 0)["d0"] & 0xFFFF
                go = go and fits
                refused += not fits
                set_off += go
                want = [("post",), ("score", 1), ("free", 33)] if fits else []
                if bool(got) != fits:
                    wrong.append((trial, "taken?", got, fits))
            after = s16(emu.read(p + 0x19A, 2))
            live = [[s16(emu.read(p + 0x33C + 8 * k + 2 * j, 2)) for j in range(4)] for k in range(256)] if clone else m.r
            if log != want or after != (1 if go else timer) or any(live[k] != m.r[k] for k in range(256) if m.r[k][0] != -1):
                wrong.append((trial, "clone" if clone else "take", log[:], want, after, go, timer))
        report(wrong, f"JT 216 and JT 227: 600 things taken ({refused} with no room) and 600 cloned; {set_off} gave an empty gun another try, "
                      f"{helped} clones that fit it did not")
    return report.ok


CHECKS = {
    "cedar_timer": check_cedar_timer,
    "door_timer": check_door_timer,
    "weapon_damage": check_weapon_damage,
    "creature_hit": check_creature_hit,
    "creature_path": check_creature_path,
    "scri_interpreter": check_scri_interpreter,
    "labyrinth": check_labyrinth,
    "sound_mix": check_sound_mix,
    "wall_texture": check_wall_texture,
    "door_faces": check_door_faces,
    "backdrop": check_backdrop,
    "span_pool": check_span_pool,
    "automap": check_automap,
    "palette": check_palette,
    "renderer": check_renderer,
    "floor_texture": check_floor_texture,
    "autoload_pick": check_autoload_pick,
    "mouse_steering": check_mouse_steering,
    "statistics": check_statistics,
    "integrity_checksum": check_integrity_checksum,
    "player_step": check_player_step,
    "door_500": check_door_500,
    "keys": check_keys,
    "helpers": check_helpers,
    "pulse": check_pulse,
    "damage_taken": check_damage_taken,
    "draw_wake": check_draw_wake,
    "items": check_items,
    "inventory": check_inventory,
    "hitscan": check_hitscan,
    "player_fire": check_player_fire,
    "creature_attack": check_creature_attack,
    "creature_tick": check_creature_tick,
    "saved_games": check_saved_games,
    "small_rules": check_small_rules,
    "drawing": check_drawing,
    "shading": check_shading,
    "triggers": check_triggers,
    "clock": check_clock,
    "respawn": check_respawn,
    "keep_out": check_keep_out,
    "floor_items": check_floor_items,
    "play_sound": check_play_sound,
    "item_lines": check_item_lines,
    "leftovers": check_leftovers,
    "reference": check_reference_export,
}


# Checks made of independent cases, which a parallel run spreads out: the cases, one case, the verdict on all results.
PARTS = {"scri_interpreter": (SCRI_CASES, scri_case, scri_verdict),
         "labyrinth": (LAB_CASES, labyrinth_case, labyrinth_verdict)}
# Started first, so that none is left running alone at the end.
SLOW = ("pulse", "draw_wake", "creature_attack", "saved_games", "clock", "creature_tick", "automap", "player_fire",
        "floor_texture", "shading", "drawing", "item_lines", "span_pool", "creature_path")
_project = PROJECT_DIR


def start_worker(folder: str) -> None:
    """Give this worker process its own copy of the Ghidra project, and drop Ghidra's log lines."""
    global _project
    _project = Path(folder) / str(os.getpid())
    shutil.copytree(PROJECT_DIR, _project, ignore=shutil.ignore_patterns("*.lock*"))
    os.dup2(os.open(os.devnull, os.O_WRONLY), 1)


def run(name: str, case: int | None = None) -> tuple:
    """Run a check, or one of its cases, on a fresh emulator: (name, case, result, what it printed, seconds)."""
    began, out, result = time.time(), io.StringIO(), None
    try:
        with contextlib.redirect_stdout(out), PidEmulator(timeout_s=300, project_dir=_project) as emu:
            emu.init_a5()
            result = CHECKS[name](emu) if case is None else PARTS[name][1](emu, *PARTS[name][0][case])
    except Exception:                                      # one that stops short fails; the others still run
        out.write(traceback.format_exc())
    return name, case, result, out.getvalue(), time.time() - began


def show(name: str, passed: bool, text: str, seconds: float) -> bool:
    print(f"{name}: {CHECKS[name].__doc__.strip()}\n{text}{name}: {'PASS' if passed else 'FAIL'} ({seconds:.0f} s)\n", flush=True)
    return bool(passed)


def run_parallel(names: list, jobs: int) -> dict:
    """Run checks in several processes; print each as it finishes. Returns name: passed."""
    units = [(n, k) for n in names if n in PARTS for k in range(len(PARTS[n][0]))] + [(n, None) for n in names if n not in PARTS]
    units.sort(key=lambda u: SLOW.index(u[0]) if u[0] in SLOW else len(SLOW) + (u[0] not in PARTS))
    passed, parts = {}, {n: {} for n in names if n in PARTS}
    with tempfile.TemporaryDirectory(prefix="pid_checks_", ignore_cleanup_errors=True) as folder:
        with ProcessPoolExecutor(min(jobs, len(units)), multiprocessing.get_context("spawn"), start_worker, (folder,)) as pool:
            for done in as_completed([pool.submit(run, *u) for u in units]):
                name, case, result, text, seconds = done.result()
                if case is not None:
                    parts[name][case] = (result, text, seconds)
                    if len(parts[name]) < len(PARTS[name][0]):
                        continue
                    rows, out = [parts[name][k] for k in sorted(parts[name])], io.StringIO()
                    text, seconds, result = "".join(r[1] for r in rows), sum(r[2] for r in rows), False
                    if all(r[0] is not None for r in rows):
                        with contextlib.redirect_stdout(out):
                            result = PARTS[name][2]([r[0] for r in rows])
                    text += out.getvalue()
                passed[name] = show(name, result, text, seconds)
    return passed


def main() -> None:
    ap = argparse.ArgumentParser(description="Check documented behaviour by running the game's own code.")
    ap.add_argument("names", nargs="*", metavar="check", help=f"default: all of {', '.join(CHECKS)}")
    ap.add_argument("-j", "--jobs", type=int, default=max(1, min(16, (os.cpu_count() or 2) // 2)),
                    help="checks to run at a time (default: half the processors, at most 16)")
    args = ap.parse_args()
    unknown = [n for n in args.names if n not in CHECKS]
    if unknown:
        sys.exit(f"unknown check(s): {', '.join(unknown)}; choose from {', '.join(CHECKS)}")
    names, began = list(dict.fromkeys(args.names)) or list(CHECKS), time.time()
    if args.jobs > 1 and (len(names) > 1 or names[0] in PARTS):
        passed = run_parallel(names, args.jobs)
    else:
        passed = {n: show(n, *run(n)[2:]) for n in names}
    failed = [n for n in names if not passed[n]]
    print(f"{len(names) - len(failed)} of {len(names)} checks passed in {time.time() - began:.0f} s")
    if failed:
        sys.exit(f"FAILED: {', '.join(failed)}")


if __name__ == "__main__":
    main()
