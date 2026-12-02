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

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ghidra_emulate import A5, PidEmulator, code_addr  # noqa: E402

PLAYER_PTR = A5 - 0x1A8A      # long: live player record (2876 bytes)
WORLD_PTR = A5 - 0x1A86       # long: live world block (9112 bytes)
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


CHECKS = {
    "cedar_timer": check_cedar_timer,
    "weapon_damage": check_weapon_damage,
    "creature_hit": check_creature_hit,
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
