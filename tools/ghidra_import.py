#!/usr/bin/env python3
"""Build a Ghidra project of the v2.0 68020 application and export decompiled C.

Reads only local, user-supplied game data and generated files:

- reference/docs/code/CODE_00.bin .. CODE_16.bin   (tools/scan_256_loader.py)
- reference/docs/code/inventory/                     (tools/build_code_inventory.py)
- out/a5_image.bin                                   (tools/expand_datainit.py)
- formats/mac_traps.tsv                              (tools/build_trap_table.py)
- formats/symbols.tsv, if present                    (names established in docs/)

Writes the Ghidra project to ghidra/ and decompiled C to
reference/docs/code/decomp/. Both are gitignored: they contain the game's code.

Memory map (all invented for analysis; none of it is a PID fact):

| Range | Contents |
|---|---|
| A5 - 7592 .. A5      | A5 globals, initialised from the DATAINIT image (pre-relocation) |
| A5 .. A5 + $20       | application parameters (zero) |
| A5 + $20 ..          | jump table, 355 entries in the loaded form {seg, JMP abs.L, target} |
| CODE_BASE + n*$10000 | CODE n, whole resource, so address - base = the docs' file offset |
| TRAP_BASE ..         | one RTS stub per A-line trap, named from formats/mac_traps.tsv |

Ghidra's 68020 language does not decode A-line words, so each trap word is
patched in the Ghidra copy to `JSR (A6)` (same length) with a call-override
reference to its stub. The EOL comment keeps the original word. Toolbox stubs
get a stack purge equal to their Pascal argument bytes (heuristic; see
tools/build_trap_table.py). A5 is set as a constant register value over all
code, so A5-relative accesses decompile as named globals.

Default names: functions `cNN_OFF` (decimal file offset, as the docs cite
them), globals `a5_mHHHH` (negative displacement in hex, as the docs cite them).
Names in formats/symbols.tsv override both.

Usage:
    set GHIDRA_INSTALL_DIR=<Ghidra 11.3+ install>   (or pass --ghidra)
    python tools/ghidra_import.py            build the project, then export
    python tools/ghidra_import.py --export   export only, from the saved project
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CODE_DIR = ROOT / "reference" / "docs" / "code"
INV = CODE_DIR / "inventory"
A5_IMAGE = ROOT / "out" / "a5_image.bin"
TRAPS = ROOT / "formats" / "mac_traps.tsv"
SYMBOLS = ROOT / "formats" / "symbols.tsv"
PROJECT_DIR = ROOT / "ghidra"
PROJECT_NAME = "pid"
PROGRAM_NAME = "PathwaysIntoDarkness_2.0"
DECOMP_DIR = CODE_DIR / "decomp"

LANGUAGE = "68000:BE:32:MC68020"
A5 = 0x00100000
BELOW_A5 = 7592
JT_COUNT = 355
CODE_BASE = 0x00800000
TRAP_BASE = 0x00F00000
JSR_A6 = 0x4E96
JMP_ABS_L = 0x4EF9
RTS = 0x4E75


def code_addr(seg: int, off: int) -> int:
    return CODE_BASE + seg * 0x10000 + off


def trap_canonical(word: int) -> int:
    return 0xA800 | (word & 0x03FF) if word & 0x0800 else 0xA000 | (word & 0x00FF)


def trap_addr(canon: int) -> int:
    return TRAP_BASE + (canon - 0xA000) * 2


def load_traps() -> dict[int, dict]:
    out = {}
    for line in TRAPS.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#") or line.startswith("trap\t"):
            continue
        c = line.split("\t") + [""] * 10
        args = []
        for a in filter(None, c[9].split(";")):
            name, typ, size, reg = (a.split(":") + ["", "", "", ""])[:4]
            args.append({"name": name, "type": typ, "size": int(size) if size else None,
                         "reg": reg})
        out[int(c[0], 16)] = {"name": c[1], "kind": c[2], "dispatcher": c[3] == "yes",
                              "stack": int(c[4]) if c[4] else None,
                              "ret_stack": int(c[5]) if c[5] else None,
                              "returnreg": c[6], "rtype": c[8], "args": args}
    return out


def apply_trap_signature(program, fn, info) -> str:
    """Give a trap stub its real parameter storage. Returns a short status word.

    Toolbox (Pascal): arguments pushed left to right, so at entry the LAST
    stack argument sits at SP+4 and earlier ones above it; a stack-returned
    result sits above the first argument. OS traps take registers.
    """
    from ghidra.program.model.data import (PointerDataType, ShortDataType,
                                           Undefined4DataType)
    from ghidra.program.model.listing import (Function, ParameterImpl,
                                              ReturnParameterImpl, VariableStorage)
    from ghidra.program.model.symbol import SourceType

    def dtype(typ: str, size: int):
        if size == 2:
            return ShortDataType()
        if typ.endswith("*") or typ in ("Handle", "Ptr") or typ.endswith(("Ptr", "Handle")):
            return PointerDataType()
        return Undefined4DataType()

    def register(name: str):
        r = program.getRegister(name)
        if r is None and name.endswith(("W", "w", "B", "b")):
            r = program.getRegister(name[:-1])
        return r

    params, ret = [], None
    if info["kind"] == "toolbox":
        stack_args = [a for a in info["args"] if not a["reg"]]
        off = 4
        offsets = {}
        for a in reversed(stack_args):
            offsets[id(a)] = off
            off += a["size"]
        for a in info["args"]:
            if a["reg"]:
                r = register(a["reg"])
                if r is None:
                    return "skip"
                st = VariableStorage(program, [r])
                size = r.getMinimumByteSize()
            else:
                st = VariableStorage(program, offsets[id(a)], a["size"])
                size = a["size"]
            params.append(ParameterImpl(a["name"] or None, dtype(a["type"], size), st, program))
        if info["rtype"] and info["ret_stack"]:
            try:
                ret = ReturnParameterImpl(dtype(info["rtype"], info["ret_stack"]),
                                          VariableStorage(program, off, info["ret_stack"]),
                                          program)
            except Exception:  # noqa: BLE001 - stack returns may be refused
                ret = None
    else:
        for a in info["args"]:
            r = register(a["reg"]) if a["reg"] else None
            if r is None:
                return "skip"
            params.append(ParameterImpl(a["name"] or None,
                                        dtype(a["type"], r.getMinimumByteSize()),
                                        VariableStorage(program, [r]), program))
        if info["rtype"] and info["returnreg"]:
            r = register(info["returnreg"])
            if r is not None:
                ret = ReturnParameterImpl(dtype(info["rtype"], r.getMinimumByteSize()),
                                          VariableStorage(program, [r]), program)
    if ret is None:
        from ghidra.program.model.data import VoidDataType
        ret = ReturnParameterImpl(VoidDataType(), VariableStorage.VOID_STORAGE, program)
    from java.util import ArrayList
    jparams = ArrayList()
    for p in params:
        jparams.add(p)
    fn.updateFunction("__stdcall", ret, jparams,
                      Function.FunctionUpdateType.CUSTOM_STORAGE, True,
                      SourceType.USER_DEFINED)
    return "ok"


def load_symbols() -> tuple[dict, dict]:
    funcs, globs = {}, {}
    if not SYMBOLS.exists():
        return funcs, globs
    lines = SYMBOLS.read_text(encoding="utf-8").splitlines()
    head = lines[0].split("\t")
    for line in lines[1:]:
        if not line.strip() or line.startswith("#"):
            continue
        row = dict(zip(head, line.split("\t")))
        if not row.get("name"):
            continue
        if row["kind"] == "func":
            funcs[(int(row["code"]), int(row["offset"]))] = row
        elif row["kind"] == "global":
            globs[int(row["offset"])] = row
    return funcs, globs


def load_inventory():
    funcs = {}
    for c in range(1, 17):
        for f in json.loads((INV / f"CODE_{c:02d}.json").read_text())["functions"]:
            funcs[(c, f["start_offset"])] = f
    a5 = sorted(int(k) for k in json.loads((INV / "a5globals.json").read_text()))
    return funcs, a5


def default_func_name(seg: int, off: int) -> str:
    return f"c{seg:02d}_{off}"


def default_global_name(disp: int) -> str:
    return f"a5_m{-disp:04X}" if disp < 0 else f"a5_p{disp:04X}"


# ---------------------------------------------------------------- Ghidra
_STARTED = False


def start_ghidra(install: str | None):
    global _STARTED
    if _STARTED:
        return
    import pyghidra
    install = install or os.environ.get("GHIDRA_INSTALL_DIR")
    if not install:
        sys.exit("set GHIDRA_INSTALL_DIR or pass --ghidra")
    pyghidra.start(install_dir=Path(install))
    _STARTED = True


def set_comment(listing, addr, kind: str, text: str) -> None:
    """kind: 'plate' or 'eol'. Ghidra 11.4+ takes CommentType; older takes CodeUnit ints."""
    try:
        from ghidra.program.model.listing import CommentType
        ct = CommentType.PLATE if kind == "plate" else CommentType.EOL
    except ImportError:
        from ghidra.program.model.listing import CodeUnit
        ct = CodeUnit.PLATE_COMMENT if kind == "plate" else CodeUnit.EOL_COMMENT
    listing.setComment(addr, ct, text)


def build(install: str | None) -> None:
    for need in (A5_IMAGE, TRAPS, INV / "index.json", CODE_DIR / "CODE_00.bin"):
        if not need.exists():
            sys.exit(f"missing {need}; see the docstring for the tool that makes it")
    inv, a5_globals = load_inventory()
    traps = load_traps()
    sym_funcs, sym_globs = load_symbols()
    start_ghidra(install)

    from java.math import BigInteger
    from ghidra.app.cmd.disassemble import DisassembleCommand
    from ghidra.app.cmd.function import CreateFunctionCmd
    from ghidra.base.project import GhidraProject
    from ghidra.program.database import ProgramDB
    from ghidra.program.model.lang import LanguageID
    from ghidra.program.model.symbol import RefType, SourceType
    from ghidra.program.util import DefaultLanguageService
    from ghidra.util.task import TaskMonitor

    mon = TaskMonitor.DUMMY
    lang = DefaultLanguageService.getLanguageService().getLanguage(LanguageID(LANGUAGE))
    if PROJECT_DIR.exists():
        shutil.rmtree(PROJECT_DIR)
    PROJECT_DIR.mkdir(parents=True)
    proj = GhidraProject.createProject(str(PROJECT_DIR), PROJECT_NAME, False)
    program = ProgramDB(PROGRAM_NAME, lang, lang.getDefaultCompilerSpec(), proj)
    space = program.getAddressFactory().getDefaultAddressSpace()
    A = lambda v: space.getAddress(v)  # noqa: E731
    mem = program.getMemory()
    listing = program.getListing()
    symtab = program.getSymbolTable()
    refs = program.getReferenceManager()
    fm = program.getFunctionManager()

    tx = program.startTransaction("PID import")
    try:
        # A5 world
        image = A5_IMAGE.read_bytes()
        assert len(image) == BELOW_A5, len(image)
        blk = mem.createInitializedBlock("a5_globals", A(A5 - BELOW_A5), BELOW_A5, 0, mon, False)
        blk.setWrite(True)
        mem.setBytes(A(A5 - BELOW_A5), image)
        mem.createInitializedBlock("a5_params", A(A5), 0x20, 0, mon, False).setWrite(True)

        jt_targets = {f["jump_table_entry"]: (c, off) for (c, off), f in inv.items()
                      if f["jump_table_entry"] is not None}
        jt = bytearray(JT_COUNT * 8)
        for i in range(JT_COUNT):
            seg, off = jt_targets.get(i, (0, 0))
            tgt = code_addr(seg, off) if seg else 0
            jt[i * 8:i * 8 + 8] = (seg.to_bytes(2, "big") + JMP_ABS_L.to_bytes(2, "big")
                                   + tgt.to_bytes(4, "big"))
        jtb = mem.createInitializedBlock("jump_table", A(A5 + 0x20), len(jt), 0, mon, False)
        jtb.setExecute(True)
        mem.setBytes(A(A5 + 0x20), bytes(jt))

        # CODE segments, trap words patched
        ctx = program.getProgramContext()
        a5reg = program.getRegister("A5")
        trap_sites = []
        for seg in range(1, 17):
            data = bytearray((CODE_DIR / f"CODE_{seg:02d}.bin").read_bytes())
            for (c, off), f in inv.items():
                if c != seg:
                    continue
                for t in f["traps"]:
                    o = t["offset"]
                    assert int.from_bytes(data[o:o + 2], "big") == t["word"], (seg, o)
                    data[o:o + 2] = JSR_A6.to_bytes(2, "big")
                    trap_sites.append((seg, o, t["word"]))
            base = code_addr(seg, 0)
            b = mem.createInitializedBlock(f"CODE_{seg:02d}", A(base), len(data), 0, mon, False)
            b.setExecute(True)
            mem.setBytes(A(base), bytes(data))
            ctx.setValue(a5reg, A(base), A(base + len(data) - 1), BigInteger.valueOf(A5))
        ctx.setValue(a5reg, A(A5 + 0x20), A(A5 + 0x20 + JT_COUNT * 8 - 1), BigInteger.valueOf(A5))

        # trap stubs
        sig_status: dict[str, int] = {}
        used = sorted({trap_canonical(w) for _, _, w in trap_sites})
        span = (max(used) - 0xA000) * 2 + 2
        tb = mem.createInitializedBlock("traps", A(TRAP_BASE), span, 0, mon, False)
        tb.setExecute(True)
        for canon in used:
            mem.setShort(A(trap_addr(canon)), RTS)
        for canon in used:
            at = A(trap_addr(canon))
            DisassembleCommand(at, None, False).applyTo(program, mon)
            name = "_" + traps[canon]["name"] if canon in traps else f"_trap_{canon:04X}"
            CreateFunctionCmd(name, at, None, SourceType.USER_DEFINED).applyTo(program, mon)
            fn = fm.getFunctionAt(at)
            info = traps.get(canon)
            status = "unknown"
            if fn and info and not info["dispatcher"]:
                status = apply_trap_signature(program, fn, info)
                fn.setStackPurgeSize(info["stack"] if info["kind"] == "toolbox"
                                     and info["stack"] is not None else 0)
            sig_status[status] = sig_status.get(status, 0) + 1
            if fn:
                fn.setComment(f"A-line trap ${canon:04X}"
                              + (f" ({info['kind']}; stack args {info['stack']} bytes, sizes heuristic)"
                                 if info and info["stack"] is not None else "")
                              + (" Selector dispatcher: stack effect depends on the selector."
                                 if info and info["dispatcher"] else ""))

        # globals
        for disp in sorted(set(a5_globals) | set(sym_globs)):
            row = sym_globs.get(disp)
            name = row["name"] if row else default_global_name(disp)
            symtab.createLabel(A(A5 + disp), name, SourceType.USER_DEFINED)
            if row and row.get("note"):
                set_comment(listing, A(A5 + disp), "plate",
                            f"{row['note']}  [{row.get('doc_ref', '')}]")

        # jump-table thunks and functions
        for i in range(JT_COUNT):
            at = A(A5 + 0x20 + i * 8 + 2)
            DisassembleCommand(at, None, False).applyTo(program, mon)
            CreateFunctionCmd(f"jt_{i}", at, None, SourceType.USER_DEFINED).applyTo(program, mon)
        for (seg, off), f in sorted(inv.items()):
            at = A(code_addr(seg, off))
            DisassembleCommand(at, None, True).applyTo(program, mon)
        for (seg, off), f in sorted(inv.items()):
            at = A(code_addr(seg, off))
            row = sym_funcs.get((seg, off))
            name = row["name"] if row else default_func_name(seg, off)
            CreateFunctionCmd(name, at, None, SourceType.USER_DEFINED).applyTo(program, mon)
            fn = fm.getFunctionAt(at)
            note = [f"CODE {seg} @{off}"]
            if f["jump_table_entry"] is not None:
                note.append(f"JT {f['jump_table_entry']}")
            if row and row.get("note"):
                note.append(f"{row['note']}  [{row.get('doc_ref', '')}]")
            set_comment(listing, at, "plate", "\n".join(note))
            if fn and fn.getName() != name:
                fn.setName(name, SourceType.USER_DEFINED)
            if fn:
                # Think C: caller pops arguments; the callee pops only the return address.
                fn.setCallingConvention("__stdcall")
                fn.setStackPurgeSize(0)

        # cross-segment calls: JSR/JMP d16(A5) lands on a jump-table slot, which the
        # 68000 language models as a load through memory. Point each site at the
        # real target instead (the inventory has already resolved all of them).
        a5_sites = 0
        for (seg, off), f in inv.items():
            for call in f["calls_a5"]:
                if call.get("resolved_code_id") is None:
                    continue
                at = A(code_addr(seg, call["offset"]))
                if listing.getInstructionAt(at) is None:
                    DisassembleCommand(at, None, True).applyTo(program, mon)
                ins = listing.getInstructionAt(at)
                mnem = ins.getMnemonicString().lower() if ins else "jsr"
                rtype = (RefType.JUMP_OVERRIDE_UNCONDITIONAL if mnem.startswith("jmp")
                         else RefType.CALL_OVERRIDE_UNCONDITIONAL)
                ref = refs.addMemoryReference(
                    at, A(code_addr(call["resolved_code_id"], call["resolved_offset"])),
                    rtype, SourceType.USER_DEFINED, -1)
                refs.setPrimary(ref, True)
                a5_sites += 1

        # trap call overrides
        for seg, off, word in trap_sites:
            at = A(code_addr(seg, off))
            if listing.getInstructionAt(at) is None:
                DisassembleCommand(at, None, True).applyTo(program, mon)
            ref = refs.addMemoryReference(at, A(trap_addr(trap_canonical(word))),
                                          RefType.CALL_OVERRIDE_UNCONDITIONAL,
                                          SourceType.USER_DEFINED, -1)
            refs.setPrimary(ref, True)
            set_comment(listing, at, "eol", f"A-line ${word:04X} (patched to JSR (A6))")
    finally:
        program.endTransaction(tx, True)

    from ghidra.program.flatapi import FlatProgramAPI
    print("analysing ...", flush=True)
    tx = program.startTransaction("auto-analysis")
    try:
        program.getOptions("Analyzers").setBoolean("Decompiler Parameter ID", True)
        FlatProgramAPI(program).analyzeAll(program)
        # Analysis can recompute stack purges from the stub bodies (a bare RTS);
        # put the trap and Think C values back.
        for canon in used:
            fn = fm.getFunctionAt(A(trap_addr(canon)))
            info = traps.get(canon)
            if fn and info and not info["dispatcher"]:
                fn.setStackPurgeSize(info["stack"] if info["kind"] == "toolbox"
                                     and info["stack"] is not None else 0)
        for k in inv:
            fn = fm.getFunctionAt(A(code_addr(*k)))
            if fn and fn.getStackPurgeSize() != 0:
                fn.setStackPurgeSize(0)
    finally:
        program.endTransaction(tx, True)
    fns =sum(1 for _ in fm.getFunctions(True))
    missing = [k for k in inv if fm.getFunctionAt(A(code_addr(*k))) is None]

    try:
        proj.saveAs(program, "/", PROGRAM_NAME, True)
    finally:
        proj.close()
    print(f"saved {PROJECT_DIR / PROJECT_NAME}.gpr: {fns} functions "
          f"({len(inv) - len(missing)}/{len(inv)} inventory starts), "
          f"{len(trap_sites)} trap sites, {len(used)} trap stubs {sig_status}, {a5_sites} jump-table calls")
    if missing:
        print("inventory starts without a function:", missing[:20])


def export(install: str | None) -> None:
    inv, _ = load_inventory()
    start_ghidra(install)
    from ghidra.app.decompiler import DecompInterface, DecompileOptions
    from ghidra.base.project import GhidraProject
    from ghidra.util.task import TaskMonitor

    proj = GhidraProject.openProject(str(PROJECT_DIR), PROJECT_NAME, True)
    try:
        program = proj.openProgram("/", PROGRAM_NAME, True)
        space = program.getAddressFactory().getDefaultAddressSpace()
        fm = program.getFunctionManager()
        ifc = DecompInterface()
        ifc.setOptions(DecompileOptions())
        ifc.openProgram(program)
        if DECOMP_DIR.exists():
            shutil.rmtree(DECOMP_DIR)
        DECOMP_DIR.mkdir(parents=True)
        failed, done = [], 0
        for seg in range(1, 17):
            out = [f"/* CODE {seg}: Ghidra decompilation. Reading aid, not evidence. */\n"]
            for (c, off), f in sorted(inv.items()):
                if c != seg:
                    continue
                fn = fm.getFunctionAt(space.getAddress(code_addr(c, off)))
                jt = f" JT {f['jump_table_entry']}" if f["jump_table_entry"] is not None else ""
                out.append(f"\n/* ==== CODE {c} @{off}-{f['end_offset']}{jt} "
                           f"({f['length_bytes']} bytes) ==== */\n")
                if fn is None:
                    out.append("/* no function */\n")
                    failed.append((c, off))
                    continue
                res = ifc.decompileFunction(fn, 120, TaskMonitor.DUMMY)
                dec = res.getDecompiledFunction() if res else None
                if dec is None:
                    out.append(f"/* decompile failed: {res.getErrorMessage() if res else ''} */\n")
                    failed.append((c, off))
                    continue
                out.append(str(dec.getC()))
                done += 1
            (DECOMP_DIR / f"CODE_{seg:02d}.c").write_text("".join(out), encoding="utf-8")
        ifc.dispose()
        print(f"decompiled {done}/{len(inv)} functions -> {DECOMP_DIR}")
        if failed:
            print("failed:", failed[:30])
    finally:
        proj.close()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ghidra", help="Ghidra install dir (default: $GHIDRA_INSTALL_DIR)")
    ap.add_argument("--export", action="store_true", help="export only")
    args = ap.parse_args()
    if not args.export:
        build(args.ghidra)
    export(args.ghidra)


if __name__ == "__main__":
    main()
