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


CHECKS = {
    "cedar_timer": check_cedar_timer,
    "weapon_damage": check_weapon_damage,
    "creature_hit": check_creature_hit,
    "creature_path": check_creature_path,
    "scri_interpreter": check_scri_interpreter,
    "labyrinth": check_labyrinth,
    "sound_mix": check_sound_mix,
    "wall_texture": check_wall_texture,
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
