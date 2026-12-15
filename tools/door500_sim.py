"""Replay the September 2026 door-500 test with the game's own world tick.

door-500.sav was Saved Games record 0 (live world block 25) with door 0 at (21,6) set to command 0,
position 500, and the player moved to (20,6). This rebuilds it from reference/saves, then runs
JT 248 (the world tick, creatures and all) with a cell walk before each pass, as the main loop
draws (JT 134), while the player waits facing the door and then walks east 34 a tick. It prints
where the first step is undone and the nearest active creature. Slow (about a minute a run);
`check_claims.py door_500` is the fast, fixed part.

Stubbed: the inputs (JT 4 / 5 / 6 / 8 / 9 / 10), sound pitch, the swarm, the watch, fire, the
crystal, the clock and the pulse, and JT 237 (no damage to the player). Everything else runs.

    python tools/door500_sim.py [door position ...]
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_claims import (A5, LEVEL_PTR, ROOT, WORLD_PTR, PidEmulator, code_addr, new_player, s16,  # noqa: E402
                          s32, w16)

RAW = (ROOT / "reference/saves/Saved Games").read_bytes()
MAPS = (ROOT / "data/hfs/Pathways_1995/Maps").read_bytes()


def l32(v: int) -> bytes:
    return (v & 0xFFFFFFFF).to_bytes(4, "big")


def jt151(a, b) -> int:
    dx, dy = abs(a[0] - b[0]), abs(a[1] - b[1])
    return min(dx, dy) + (max(dx, dy) >> 1)


def run(emu: PidEmulator, door_pos: int, wait: int, ticks: int = 200, light: int = 5) -> None:
    level, world, p = emu.alloc(16834), emu.alloc(9112), new_player(emu)
    emu.write(LEVEL_PTR, l32(level))
    emu.write(WORLD_PTR, l32(world))
    cos_t = emu.alloc(b"".join(w16(round(1024 * math.cos(2 * math.pi * i / 512))) for i in range(512)))
    sin_t = emu.alloc(b"".join(w16(round(1024 * math.sin(2 * math.pi * i / 512))) for i in range(512)))
    emu.write(A5 - 0x1A8E, l32(cos_t))
    emu.write(A5 - 0x1A92, l32(sin_t))
    spans, ptrs = emu.alloc(60 * 400), emu.alloc(4 * 400)
    emu.write(A5 - 0x175E, l32(ptrs) + l32(spans))
    view, tri, pos = emu.alloc(0x60), emu.alloc(24), emu.alloc(8)
    emu.call("JT 14")                                     # the 12 path records, as start-up makes them
    emu.call("JT 15")                                     # all free
    emu.write(level, MAPS[:16834])
    wb = bytearray(RAW[30540 + 25 * 9112:30540 + 26 * 9112])
    wb[0x39C:0x3A0] = w16(0) + w16(door_pos)
    emu.write(world, bytes(wb))
    rec = bytearray(RAW[0x6F4:0x6F4 + 2876])
    rec[0x56:0x5E] = l32(0x5200) + l32(0x1A00)
    rec[0x5E:0x60] = w16(0)
    emu.write(p, bytes(rec))

    def xy():
        return s32(emu.u32(p + 0x56)), s32(emu.u32(p + 0x5A))

    def walk_cells():
        x, y = xy()
        W, H = 384, 288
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

    def active():
        w = emu.read(world, 9112)
        out = []
        for i in range(s16(emu.read(p + 0x216, 2))):
            r = s16(emu.read(p + 0x218 + 16 * i, 2))
            obj = s16(w[8 * r + 8:8 * r + 10])                # @3272: world + 8r + 8
            o = 0x3D8 + 16 * obj
            out.append((obj, (s32(int.from_bytes(w[o:o + 4], "big")), s32(int.from_bytes(w[o + 4:o + 8], "big")))))
        return out

    saved, walking = {}, [False]

    def patch(addr, fn):
        saved.setdefault(addr, emu.read(addr, 6))
        emu.write(addr, b"\x4E\xF9" + emu.hook(fn).to_bytes(4, "big"))

    def jt(n):
        return code_addr(*emu.jt[n])

    def vbl_position(e):                                  # JT 4: where the keys moved the player
        x, y = xy()
        emu.write(e.arg(0), l32(x + (34 if walking[0] else 0)) + l32(y))

    patch(jt(8), lambda e: 2)
    patch(jt(4), vbl_position)
    patch(jt(5), lambda e: 0)
    patch(jt(6), lambda e: None)
    for n in (9, 10):
        patch(jt(n), lambda e: 0)
    for n in (238, 23, 113, 237):
        patch(jt(n), lambda e: None)
    for off in (16404, 16002, 13138, 12696):
        patch(code_addr(7, off), lambda e: None)
    first = None
    try:
        for t in range(wait + ticks):
            walking[0] = t >= wait
            walk_cells()
            before = xy()
            emu.call("JT 248")
            got = xy()
            if walking[0] and got == before and first is None:
                near = min(((jt151(got, at), obj, at) for obj, at in active()), default=None)
                first = (t - wait, got, near)
    finally:
        for addr, b in saved.items():
            emu.write(addr, b)
    if first:
        t, got, near = first
        cell = (got[0] >> 10, got[1] >> 10)
        by = f"object {near[1]} at {near[2]}, JT 151 {near[0]}" if near else "nothing active: the door (JT 161)"
        print(f"door {door_pos:4d}, wait {wait:3d}: first undone step after {t} ticks of walking, at {got} "
              f"cell {cell}; nearest active creature {by}")
    else:
        print(f"door {door_pos:4d}, wait {wait:3d}: never stopped; at {xy()}")


def main() -> None:
    doors = [int(a) for a in sys.argv[1:]] or [500, 512, 0, 513]
    with PidEmulator() as emu:
        emu.init_a5()
        for d in doors:
            for wait in (0, 20):
                run(emu, d, wait)


if __name__ == "__main__":
    main()
