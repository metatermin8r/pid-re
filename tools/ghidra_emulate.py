#!/usr/bin/env python3
"""Run single PID functions in Ghidra's p-code emulator, with no Mac.

Uses the project built by tools/ghidra_import.py (opened read-only; the
emulator never changes it). Calls use Think C's convention: arguments pushed
right to left, caller pops, result in D0.

Two fixes are applied while running, because Ghidra's 68000 SLEIGH (checked
in 12.1.3's 68000.sinc) models some control transfers wrongly:

- `jsr`/`jmp` with `(d16,An)`, `(d8,An,Xn)` or `(d8,PC,Xn)` effective
  addresses are modelled as a jump through the memory AT the address. A 68k
  jumps TO the address. Every such site gets a breakpoint and the transfer is
  done here. In PID that is the 1,174 jump-table calls (`jsr d16(A5)`) and
  the switch dispatches (`jmp d8(PC,Xn)`).
- A-line traps were patched to `JSR (A6)` in the Ghidra copy. Every trap
  site gets a breakpoint; a Python handler runs the trap, or the run stops
  and names the trap so a handler can be added.

Handlers exist only for Memory Manager basics and _TickCount. Anything that
needs QuickDraw, resources, files, dialogs or SANE stops with an error.

Usage:
    set GHIDRA_INSTALL_DIR=<Ghidra 11.3+ install>
    python tools/ghidra_emulate.py --calibrate
    python tools/ghidra_emulate.py --call "JT 331" -- -5
    python tools/ghidra_emulate.py --call "CODE 4 @4" w:600

In Python:
    from ghidra_emulate import PidEmulator
    with PidEmulator() as emu:
        emu.init_a5()                       # run the real DATAINIT (JT 305)
        buf = emu.alloc(b"...")
        r = emu.call("decode_256_rle", src, dst)
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
INV = ROOT / "reference" / "docs" / "code" / "inventory"
SYMBOLS = ROOT / "formats" / "symbols.tsv"
TRAPS = ROOT / "formats" / "mac_traps.tsv"
PROJECT_DIR = ROOT / "ghidra"
PROJECT_NAME = "pid"
PROGRAM_NAME = "PathwaysIntoDarkness_2.0"

# Must match tools/ghidra_import.py.
A5 = 0x00100000
BELOW_A5 = 7592
CODE_BASE = 0x00800000
HEAP_BASE = 0x00C00000        # grows up and is never freed: a full check_claims.py run takes 1.7 MB
STACK_TOP = 0x01C00000
RET_SENTINEL = STACK_TOP - 0x100
STACK_ROOM = 0x20000


def code_addr(seg: int, off: int) -> int:
    return CODE_BASE + seg * 0x10000 + off


def trap_canonical(word: int) -> int:
    return 0xA800 | (word & 0x03FF) if word & 0x0800 else 0xA000 | (word & 0x00FF)


def sext(v: int, bits: int) -> int:
    v &= (1 << bits) - 1
    return v - (1 << bits) if v & (1 << (bits - 1)) else v


class EmulationError(RuntimeError):
    pass


class PidEmulator:
    def __init__(self, install: str | None = None, timeout_s: int = 120, project_dir: Path | None = None):
        import pyghidra
        install = install or os.environ.get("GHIDRA_INSTALL_DIR")
        if not install:
            sys.exit("set GHIDRA_INSTALL_DIR or pass --ghidra")
        if not pyghidra.started():                 # little Java of its own: several can then run side by side
            launcher = pyghidra.HeadlessPyGhidraLauncher(install_dir=Path(install))
            launcher.add_vmargs("-XX:+UseSerialGC", "-XX:ActiveProcessorCount=2")
            launcher.start()
        from ghidra.app.emulator import EmulatorHelper
        from ghidra.base.project import GhidraProject

        self.timeout_s = timeout_s
        self.proj = GhidraProject.openProject(str((project_dir or PROJECT_DIR).resolve()), PROJECT_NAME, True)
        self.program = self.proj.openProgram("/", PROGRAM_NAME, True)
        self.space = self.program.getAddressFactory().getDefaultAddressSpace()
        self.emu = EmulatorHelper(self.program)
        self.heap = HEAP_BASE
        self.handle_sizes: dict[int, int] = {}
        self.ticks = 0
        self.hooks: dict[int, object] = {}
        self._load_tables()
        self._scan_transfers()
        self.handlers = {
            0xA02E: self._t_blockmove, 0xA01E: self._t_newptr, 0xA022: self._t_newhandle,
            0xA01F: self._t_ok, 0xA023: self._t_ok, 0xA029: self._t_ok, 0xA02A: self._t_ok,
            0xA049: self._t_ok, 0xA04A: self._t_ok, 0xA064: self._t_ok, 0xA06A: self._t_ok,
            0xA069: self._t_hgetstate, 0xA025: self._t_gethandlesize, 0xA975: self._t_tickcount,
        }

    # ------------------------------------------------------------ setup
    def _load_tables(self) -> None:
        self.inv = {}
        for c in range(1, 17):
            for f in json.loads((INV / f"CODE_{c:02d}.json").read_text())["functions"]:
                self.inv[(c, f["start_offset"])] = f
        self.jt = {f["jump_table_entry"]: k for k, f in self.inv.items()
                   if f["jump_table_entry"] is not None}
        self.names = {}
        if SYMBOLS.exists():
            lines = SYMBOLS.read_text(encoding="utf-8").splitlines()
            head = lines[0].split("\t")
            for line in lines[1:]:
                row = dict(zip(head, line.split("\t")))
                if row.get("kind") == "func" and row.get("name"):
                    self.names[row["name"]] = (int(row["code"]), int(row["offset"]))
        self.trap_names = {}
        for line in TRAPS.read_text(encoding="utf-8").splitlines():
            if line and not line.startswith("#") and not line.startswith("trap\t"):
                c = line.split("\t")
                self.trap_names[int(c[0], 16)] = "_" + c[1]

    def _scan_transfers(self) -> None:
        """Find trap sites and the instructions SLEIGH gets wrong; breakpoint them.

        jsr/jmp through (d16,An), (d8,An,Xn) or (d8,PC,Xn) jump through memory instead of to
        the address; 64-bit divs.l/divu.l Dn,Dr:Dq is wrong when the low dividend word has
        bit 31 set. Both are performed in Python instead.
        """
        self.traps: dict[int, int] = {}        # address -> original trap word
        self.fixups: dict[int, tuple] = {}     # address -> (kind, mode, reg, ext, length)
        self.div64: dict[int, tuple] = {}      # address -> (signed, divisor Dn, Dr, Dq)
        self.full_ext: list[int] = []
        for (c, _), f in self.inv.items():
            for t in f["traps"]:
                self.traps[code_addr(c, t["offset"])] = t["word"]
        mem = self.program.getMemory()
        listing = self.program.getListing()
        for blk in mem.getBlocks():
            if not blk.getName().startswith("CODE_"):
                continue
            for ins in listing.getInstructions(blk.getStart(), True):
                if not blk.contains(ins.getAddress()):
                    break
                m = ins.getMnemonicString().lower()
                at = ins.getAddress().getOffset()
                if m.startswith("div") and (self._u16(at) & 0xFFC0) == 0x4C40:
                    op, ext = self._u16(at), self._u16(at + 2)
                    if ext & 0x0400:                     # 64-bit dividend Dr:Dq
                        if (op >> 3) & 7 == 0:
                            self.div64[at] = (bool(ext & 0x0800), op & 7, ext & 7, (ext >> 12) & 7)
                        else:
                            self.full_ext.append(at)     # memory operand: not handled
                    continue
                if m not in ("jsr", "jmp"):
                    continue
                if at in self.traps:
                    continue
                op = self._u16(at)
                mode, reg = (op >> 3) & 7, op & 7
                if mode == 5:
                    self.fixups[at] = (m, mode, reg, self._u16(at + 2), 4)
                elif mode == 6 or (mode == 7 and reg == 3):
                    ext = self._u16(at + 2)
                    if ext & 0x0100:
                        self.full_ext.append(at)   # 68020 full format: not handled
                        continue
                    self.fixups[at] = (m, mode, reg, ext, 4)
        for a in list(self.traps) + list(self.fixups) + list(self.div64) + [RET_SENTINEL]:
            self.emu.setBreakpoint(self.A(a))

    # ------------------------------------------------------------ memory / registers
    def A(self, v: int):
        return self.space.getAddress(v & 0xFFFFFFFF)

    def read(self, addr: int, n: int) -> bytes:
        return bytes(b & 0xFF for b in self.emu.readMemory(self.A(addr), n))

    def write(self, addr: int, data: bytes) -> None:
        self.emu.writeMemory(self.A(addr), bytes(data))

    def _u16(self, addr: int) -> int:
        return int.from_bytes(self.read(addr, 2), "big")

    def u32(self, addr: int) -> int:
        return int.from_bytes(self.read(addr, 4), "big")

    def reg(self, name: str) -> int:
        return self.emu.readRegister(name).longValue() & 0xFFFFFFFF

    def set_reg(self, name: str, value: int) -> None:
        from java.math import BigInteger
        self.emu.writeRegister(name, BigInteger.valueOf(value & 0xFFFFFFFF))

    def hook(self, fn) -> int:
        """Make a code address whose calls run fn(emu) in Python, then return.

        Use it where the game calls through a pointer (callbacks, procs). fn reads its
        long arguments with emu.arg(n) (Think C: pushed right to left, caller pops) and
        returns the value for D0, or None to leave D0 alone.
        """
        addr = self.alloc(b"\x4E\x75")            # an RTS, never executed
        self.hooks[addr] = fn
        self.emu.setBreakpoint(self.A(addr))
        return addr

    def arg(self, n: int) -> int:
        """Long argument n (0-based) of the routine just entered."""
        return self.u32(self.reg("SP") + 4 + 4 * n)

    def alloc(self, data_or_size, align: int = 4, fill: int = 0) -> int:
        """Bump-allocate in the heap region; returns the address."""
        self.heap = (self.heap + align - 1) & ~(align - 1)
        addr = self.heap
        data = bytes(data_or_size) if not isinstance(data_or_size, int) \
            else bytes([fill]) * data_or_size
        if addr + len(data) > STACK_TOP - STACK_ROOM:
            raise EmulationError("the emulator's heap is full")
        if data:
            self.write(addr, data)
        self.heap += max(len(data), 1)
        return addr

    def resolve(self, target) -> int:
        """'CODE 7 @16404' | 'JT 331' | symbol name | int address."""
        if isinstance(target, int):
            return target
        t = target.strip()
        if t.upper().startswith("JT "):
            return code_addr(*self.jt[int(t[3:])])
        if t.upper().startswith("CODE "):
            seg, off = t[5:].split("@")
            return code_addr(int(seg), int(off))
        if t in self.names:
            return code_addr(*self.names[t])
        raise KeyError(f"unknown target {target!r}")

    # ------------------------------------------------------------ running
    def call(self, target, *args, a5: int = A5) -> dict:
        """Call a function. args: int (pushed as a long) or 'w:VAL' / 'l:VAL' / ('w', VAL)."""
        entry = self.resolve(target)
        frame = []
        for a in args:
            if isinstance(a, str) and ":" in a:
                size, val = a.split(":", 1)
                a = (size, int(val, 0))
            if isinstance(a, tuple):
                size, val = a
                n = {"b": 2, "w": 2, "l": 4}[size]   # bytes are pushed as words
                frame.append(int(val & ((1 << (8 * n)) - 1)).to_bytes(n, "big"))
            else:
                frame.append(int(a & 0xFFFFFFFF).to_bytes(4, "big"))
        args_blob = b"".join(frame)
        sp = STACK_TOP - 0x100 - len(args_blob) - 4
        self.write(sp, RET_SENTINEL.to_bytes(4, "big") + args_blob)
        self.set_reg("SP", sp)
        self.set_reg("A5", a5)
        self.set_reg(self.emu.getPCRegister().getName(), entry)
        steps = self._run()
        return {"d0": self.reg("D0"), "a0": self.reg("A0"), "stops": steps}

    def _run(self) -> int:
        from java.util.concurrent import TimeUnit
        from ghidra.util.task import TaskMonitor, TimeoutTaskMonitor
        stops = 0
        while True:
            mon = TimeoutTaskMonitor.timeoutIn(self.timeout_s, TimeUnit.SECONDS, TaskMonitor.DUMMY)
            ok = self.emu.run(mon)
            pc = self.emu.getExecutionAddress().getOffset()
            if not ok and pc not in self.traps and pc not in self.fixups \
                    and pc not in self.hooks and pc not in self.div64 and pc != RET_SENTINEL:
                raise EmulationError(f"stopped at {pc:08X}: {self.emu.getLastError()}"
                                     f" ({self.where(pc)})")
            stops += 1
            if pc == RET_SENTINEL:
                return stops
            if pc in self.hooks:
                ret = self.hooks[pc](self)
                if ret is not None:
                    self.set_reg("D0", ret)
                sp = self.reg("SP")
                self.set_reg(self.emu.getPCRegister().getName(), self.u32(sp))
                self.set_reg("SP", sp + 4)
            elif pc in self.traps:
                self._trap(pc)
            elif pc in self.fixups:
                self._fixup(pc)
            elif pc in self.div64:
                self._div64(pc)
            else:
                raise EmulationError(f"unexpected stop at {pc:08X} ({self.where(pc)})")

    def _div64(self, pc: int) -> None:
        """divs.l / divu.l Dn,Dr:Dq: 64-bit Dr:Dq / Dn -> quotient Dq, remainder Dr."""
        signed, dn, dr, dq = self.div64[pc]
        hi, lo, d = self.reg(f"D{dr}"), self.reg(f"D{dq}"), self.reg(f"D{dn}")
        dividend = hi << 32 | lo
        if signed:
            dividend = sext(dividend, 64)
            d = sext(d, 32)
        if d == 0:
            raise EmulationError(f"divide by zero at {self.where(pc)}")
        q = abs(dividend) // abs(d) * (1 if (dividend < 0) == (d < 0) else -1)   # truncates
        r = dividend - q * d
        fits = -(1 << 31) <= q < (1 << 31) if signed else 0 <= q < (1 << 32)
        if fits:                                   # on overflow the 68020 leaves both alone
            self.set_reg(f"D{dq}", q)
            self.set_reg(f"D{dr}", r)
        self.set_reg(self.emu.getPCRegister().getName(), pc + 4)

    def _fixup(self, pc: int) -> None:
        kind, mode, reg, ext, length = self.fixups[pc]
        if mode == 5:
            ea = self.reg(f"A{reg}") + sext(ext, 16)
        else:
            base = (pc + 2) if mode == 7 else self.reg(f"A{reg}")
            xreg = f"{'A' if ext & 0x8000 else 'D'}{(ext >> 12) & 7}"
            x = self.reg(xreg)
            if not ext & 0x0800:
                x = sext(x, 16)
            ea = base + sext(ext, 8) + (x << ((ext >> 9) & 3))
        ea &= 0xFFFFFFFF
        if kind == "jsr":
            sp = self.reg("SP") - 4
            self.write(sp, (pc + length).to_bytes(4, "big"))
            self.set_reg("SP", sp)
        self.set_reg(self.emu.getPCRegister().getName(), ea)

    def _trap(self, pc: int) -> None:
        word = self.traps[pc]
        canon = trap_canonical(word)
        handler = self.handlers.get(canon)
        if handler is None:
            raise EmulationError(f"unhandled trap {self.trap_names.get(canon, hex(word))} "
                                 f"(${word:04X}) at {self.where(pc)}")
        handler(word)
        self.set_reg(self.emu.getPCRegister().getName(), pc + 2)

    def where(self, addr: int) -> str:
        if CODE_BASE <= addr < CODE_BASE + 17 * 0x10000:
            seg, off = (addr - CODE_BASE) >> 16, (addr - CODE_BASE) & 0xFFFF
            fn = max((s for (c, s) in self.inv if c == seg and s <= off), default=None)
            return f"CODE {seg} @{off}" + (f" in CODE {seg} @{fn}" if fn is not None else "")
        return f"{addr:08X}"

    # ------------------------------------------------------------ trap handlers
    def _t_ok(self, word: int) -> None:
        self.set_reg("D0", 0)

    def _t_blockmove(self, word: int) -> None:
        src, dst, n = self.reg("A0"), self.reg("A1"), self.reg("D0")
        if n:
            self.write(dst, self.read(src, n))
        self.set_reg("D0", 0)

    def _t_newptr(self, word: int) -> None:
        n = self.reg("D0")
        self.set_reg("A0", self.alloc(n))      # heap is zero-filled
        self.set_reg("D0", 0)

    def _t_newhandle(self, word: int) -> None:
        n = self.reg("D0")
        block = self.alloc(n)
        master = self.alloc(block.to_bytes(4, "big"))
        self.handle_sizes[master] = n
        self.set_reg("A0", master)
        self.set_reg("D0", 0)

    def _t_hgetstate(self, word: int) -> None:
        self.set_reg("D0", 0)

    def _t_gethandlesize(self, word: int) -> None:
        self.set_reg("D0", self.handle_sizes.get(self.reg("A0"), 0))

    def _t_tickcount(self, word: int) -> None:
        # Pascal FUNCTION: result long in the caller-reserved slot at (SP).
        self.write(self.reg("SP"), int(self.ticks & 0xFFFFFFFF).to_bytes(4, "big"))

    # ------------------------------------------------------------ conveniences
    def init_a5(self) -> None:
        """Run the game's own DATAINIT (JT 305): expands and relocates the A5 globals."""
        self.call("JT 305")

    def close(self) -> None:
        try:
            self.emu.dispose()
        finally:
            self.proj.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


# ---------------------------------------------------------------- calibration
def calibrate_256(emu: PidEmulator, ids: list[int] | None = None) -> bool:
    from decode_256 import decompress, load_256
    res = load_256()
    ids = ids or sorted(res, key=lambda i: len(res[i]))[:3] + [192, max(res, key=lambda i: len(res[i]))]
    ok_all = True
    for rid in ids:
        src = res[rid]
        expect = decompress(src)["out"]
        s = emu.alloc(src)
        d = emu.alloc(len(expect) + 256, fill=0xEE)
        emu.call("JT 279", s, d)
        got = emu.read(d, len(expect))
        ok = got == expect
        ok_all &= ok
        print(f"  .256 {rid}: packed {len(src)}, output {len(expect)} bytes: "
              f"{'MATCH' if ok else 'MISMATCH at ' + str(next(i for i in range(len(expect)) if got[i] != expect[i]))}")
    return ok_all


def calibrate_datainit(emu: PidEmulator) -> bool:
    image = (ROOT / "out" / "a5_image.bin").read_bytes()
    base = A5 - BELOW_A5
    emu.write(base, b"\xAA" * BELOW_A5)          # prove the result is computed
    emu.init_a5()
    got = emu.read(base, BELOW_A5)
    diffs = [i for i in range(BELOW_A5) if got[i] != image[i]]
    # The runtime relocates selected longs by adding A5; tools/expand_datainit.py
    # writes the image before relocation. Every difference must be one of those.
    relocs, unexplained, i = [], [], 0
    while i < len(diffs):
        o = diffs[i] & ~1
        cands = [p for p in (o - 2, o) if 0 <= p <= BELOW_A5 - 4
                 and (int.from_bytes(got[p:p + 4], "big")
                      - int.from_bytes(image[p:p + 4], "big")) & 0xFFFFFFFF == A5]
        if cands:
            p = cands[0]
            relocs.append(p)
            while i < len(diffs) and diffs[i] < p + 4:
                i += 1
        else:
            unexplained.append(diffs[i])
            i += 1
    ok = not unexplained
    print(f"  DATAINIT (JT 305): {BELOW_A5 - len(diffs)}/{BELOW_A5} bytes equal the expander's "
          f"image; {len(relocs)} longs differ by exactly +A5 (relocations); "
          f"{len(unexplained)} unexplained -> {'MATCH' if ok else 'MISMATCH'}")
    if unexplained:
        print("    first unexplained offsets:", [hex(x) for x in unexplained[:10]])
    return ok


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ghidra", help="Ghidra install dir (default: $GHIDRA_INSTALL_DIR)")
    ap.add_argument("--calibrate", action="store_true",
                    help="check the emulator against two independently known results")
    ap.add_argument("--call", help="target: 'JT n', 'CODE n @off' or a symbols.tsv name")
    ap.add_argument("args", nargs="*", help="ints (longs) or w:VAL / l:VAL")
    a = ap.parse_args()
    with PidEmulator(a.ghidra) as emu:
        print(f"{len(emu.traps)} trap sites, {len(emu.fixups)} jsr/jmp fix-ups"
              + (f", {len(emu.full_ext)} full-format sites unhandled" if emu.full_ext else ""))
        if a.calibrate:
            ok = calibrate_256(emu) & calibrate_datainit(emu)
            print("CALIBRATION", "PASS" if ok else "FAIL")
            sys.exit(0 if ok else 1)
        if a.call:
            args = [x if ":" in x else int(x, 0) for x in a.args]
            r = emu.call(a.call, *args)
            d0 = r["d0"]
            print(f"D0 = {d0} (0x{d0:08X}, signed {sext(d0, 32)}, word {sext(d0, 16)}); "
                  f"A0 = 0x{r['a0']:08X}")


if __name__ == "__main__":
    main()
