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


def check_scri_interpreter(emu: PidEmulator) -> bool:
    """JT 19 / JT 21 (CODE 1 @4212, @4290): every corpse script decodes and runs as documented."""
    from mac_containers import resources_of_type
    scripts = resources_of_type(ROOT / "data/hfs/Pathways_1995/Pathways Into Darkness.rsrc", b"scri")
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
    ok, runs, prompts = True, 0, 0
    for rid in range(128, 156):                     # 156, 157 are 14-byte stubs no corpse uses
        raw = scripts[rid]
        emu.write(buf, raw)
        emu.call("JT 19", buf)                      # the game's decoder, in place
        d = emu.read(buf, len(raw))
        good = d == scri_decode(raw)
        kws = scri_keywords(d)
        extras = [kws[0].upper(), b"tell me about " + kws[0], kws[0] + b" please",
                  kws[0][:-1], b"xyzzy", b"Bye"] if kws else []
        for dark, lock, state0, inputs in [                 # every keyword once, then variants
                (True, False, 0, kws + extras + [b"bye"]),
                (False, True, 3, extras + kws[::-1][:5])]:
            test = (lambda c, dark=dark, lock=lock: {b"dark": dark, b"lock": lock}.get(c, True))
            want, want_state = scri_model(d, inputs, test, state0)
            hdr = lambda o: int.from_bytes(d[o:o + 2], "big")          # noqa: E731
            emu.write(ctx, (buf + 4 + hdr(8)).to_bytes(4, "big") + d[2:4]
                      + (buf + hdr(4)).to_bytes(4, "big") + w16(state0)
                      + b"".join(a.to_bytes(4, "big") for a in cbs))
            run.update(d=d, addr=buf, inputs=list(inputs), out=[], test=test)
            emu.call("JT 21", ctx)
            got_state = int.from_bytes(emu.read(ctx + 10, 2), "big")
            same = run["out"] == want and got_state == want_state
            good &= same
            runs += 1
            prompts += sum(1 for ev in want if ev[0] == "prompt")
            if not same:
                diff = next((i for i, (a, b) in enumerate(zip(run["out"], want)) if a != b),
                            min(len(run["out"]), len(want)))
                print(f"  BAD scri {rid}: step {diff}: code {run['out'][diff:diff + 2]}"
                      f" model {want[diff:diff + 2]}; state {got_state} / {want_state}")
        ok &= good
    print(f"  {runs} runs of 28 scripts, {prompts} prompts answered; decoder and interpreter"
          f" {'match' if ok else 'DIFFER from'} the model")
    return ok


# ---------------------------------------------------------------- the Labyrinth (L13)
def _lab_step(p: tuple[int, int], d: int, fwd: int, side: int) -> tuple[int, int]:
    """JT 173 (CODE 4 @6614): move along direction d (0 W, 1 S, 2 E, 3 N) and sideways."""
    x, y = p
    return [(x - fwd, y - side), (x - side, y + fwd), (x + fwd, y + side), (x + side, y - fwd)][d]


def labyrinth_model(seed: int) -> list[list[int]]:
    """docs/FORMAT.md's reading of the carver (CODE 4 @6864): 1 = floor, 0 = void."""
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
            g[pos[1]][pos[0]] = 1
            n -= 1
            if n == 0 or not can(pos, d):
                break
        if n and (rnd() & 0xF) < 7:                     # CODE 4 @7470
            p1 = _lab_step(pos, d, 1, 0)
            if not border(p1) and not solid(_lab_step(p1, d, 1, 0)):
                g[p1[1]][p1[0]] = 1


def check_labyrinth(emu: PidEmulator) -> bool:
    """JT 164 (CODE 4 @3884): level 13 is carved afresh from a random seed on every load."""
    from mac_containers import resources_of_type
    maps = (ROOT / "data/hfs/Pathways_1995/Maps").read_bytes()
    dpin = resources_of_type(ROOT / "data/hfs/Pathways_1995/Pathways Into Darkness.rsrc", b"dpin")[128]
    stored = maps[13 * 16834:14 * 16834]
    rng = A5 - 0x1A98
    player = new_player(emu)
    world, level, arrival = emu.alloc(9112), emu.alloc(16834), emu.alloc(8)
    emu.write(WORLD_PTR, world.to_bytes(4, "big"))
    emu.write(LEVEL_PTR, level.to_bytes(4, "big"))
    nib = lambda lv, x, y: lv[450 + (y * 32 + x) * 16 + 14] & 15      # noqa: E731
    stored_floor = [[int(nib(stored, x, y) in (1, 3)) for x in range(32)] for y in range(32)]
    ok, layouts = True, []
    for i, seed in enumerate((0x1234, 0xBEEF, 0x0001, 0x7FFF, 0x5A5A, 0xC0DE)):
        from_level = (12, 14, 15, 16)[i % 4]
        emu.write(rng, w16(seed))
        maze_seed = emu.call("JT 150")["d0"] & 0xFFFF                   # JT 164's first random()
        emu.write(rng, w16(seed))
        emu.write(level, stored)
        emu.write(world, dpin[2876 + 13 * 9112: 2876 + 14 * 9112])
        emu.write(player, b"\x00" * 0x400)
        if i % 2:
            emu.write(player + 0x172, b"\x10")                         # Violet Crystal already scored
        emu.call("JT 164", from_level, arrival)
        lv, wb = emu.read(level, 16834), emu.read(world, 9112)
        floor = [[int(nib(lv, x, y) in (1, 3)) for x in range(32)] for y in range(32)]
        exits = sorted((x, y) for y in range(32) for x in range(32) if nib(lv, x, y) == 3)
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
        is_stored = floor == stored_floor
        good = (floor == labyrinth_model(maze_seed) and exits == want_exits and arr == want_arr
                and creatures == [7] * 20 and crystal == (i % 2 == 0) and is_stored == (seed == 1))
        ok &= good
        layouts.append(floor)
        print(f"  {'ok ' if good else 'BAD'} seed {seed:#06x} (maze {maze_seed:#06x}) from L{from_level}:"
              f" {sum(map(sum, floor))} floor cells, exits {exits}, arrive {arr},"
              f" {len(creatures)} creatures of type {set(creatures)}, Violet Crystal {'yes' if crystal else 'no'}"
              + (", identical to the stored L13" if is_stored else ""))
    distinct = len({str(f) for f in layouts})
    print(f"  {distinct} different layouts from {len(layouts)} seeds")
    seeds = [s for s in range(65536) if labyrinth_model(s) == stored_floor]
    print(f"  maze seeds that reproduce the stored L13 floor: {[hex(s) for s in seeds]}")
    return ok and distinct == len(layouts) and seeds == [0xB400]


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
    """CODE 5 @7282: the backdrop fills every row a wall column leaves, at least."""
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


def check_keys(emu: PidEmulator) -> bool:
    """CODE 1 @998: turn keys turn, Shift makes them glance, Command (or Z / X) makes them strafe."""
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
    "keys": check_keys,
    "helpers": check_helpers,
    "reference": check_reference_export,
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
