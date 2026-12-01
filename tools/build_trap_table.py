#!/usr/bin/env python3
"""Build formats/mac_traps.tsv: Mac OS / Toolbox A-line trap names and stack shapes.

Source: Wolfgang Thaller's multiversal interface definitions (MIT licence),
https://github.com/autc04/multiversal, pinned by commit in the output header.
Point --defs at a checkout's `defs/` directory.

Trap words are canonicalised the way the hardware decodes them:

- OS traps (bit 11 clear): number = low 8 bits; bits 8-10 are flag bits.
  Canonical form `A0nn`.
- Toolbox traps (bit 11 set): number = low 10 bits; bit 10 is auto-pop.
  Canonical form `A8nn`..`ABnn`.

`stack_args` is the bytes of non-register arguments a Pascal-convention
Toolbox call pops. It is DERIVED FROM ARGUMENT TYPES WITH A HEURISTIC
(2 bytes for INTEGER / Boolean / char-sized types, 4 for everything else,
since Pascal passes records over 4 bytes by address). `ret_stack` is the
caller-reserved result space for stack-returning calls. Both are blank
for OS traps (register-based) and for selector dispatchers, whose shape
depends on the selector.

Usage: python tools/build_trap_table.py --defs <multiversal>/defs --commit <sha>
"""
from __future__ import annotations

import argparse
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "formats" / "mac_traps.tsv"

TWO_BYTE = {
    "INTEGER", "Boolean", "BOOLEAN", "bool", "CHAR", "char", "Char", "Byte",
    "SignedByte", "int8_t", "uint8_t", "int16_t", "uint16_t", "short",
    "unsigned short", "OSErr", "Style", "StyleParameter", "CharParameter",
    "ScriptCode", "LangCode", "TruncCode", "INTEGER16", "UInt16", "SInt16",
    "UInt8", "SInt8", "WordBoolean",
}

MIT = """Copyright 2019 Wolfgang Thaller

Permission is hereby granted, free of charge, to any person obtaining a copy of
this software and associated documentation files (the "Software"), to deal in
the Software without restriction, including without limitation the rights to
use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies
of the Software, and to permit persons to whom the Software is furnished to do
so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS
FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR
COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER
IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN
CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE."""


def canonical(word: int) -> int:
    if word & 0x0800:
        return 0xA800 | (word & 0x03FF)
    return 0xA000 | (word & 0x00FF)


def arg_bytes(t: str) -> int:
    t = (t or "").strip()
    if t.endswith("*") or t.startswith("VAR"):
        return 4
    return 2 if t in TWO_BYTE else 4


def entries(defs: Path):
    for path in sorted(defs.glob("*.yaml")):
        for item in yaml.safe_load(path.read_text(encoding="utf-8")) or []:
            if not isinstance(item, dict):
                continue
            for kind in ("function", "dispatcher"):
                body = item.get(kind)
                if isinstance(body, dict) and "trap" in body:
                    yield kind, body, path.stem


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--defs", type=Path, required=True)
    ap.add_argument("--commit", required=True, help="multiversal commit the defs came from")
    args = ap.parse_args()

    table: dict[int, dict] = {}
    for kind, body, src in entries(args.defs):
        raw = body["trap"]
        word = raw if isinstance(raw, int) else int(str(raw), 16)
        key = canonical(word)
        name = str(body["name"])
        rank = (name.startswith(("ROMlib_", "_")), kind == "function")
        prev = table.get(key)
        if prev and prev["rank"] <= rank:
            continue
        is_os = not (key & 0x0800)
        stack = ret = ""
        if kind == "function" and not is_os:
            stack = str(sum(arg_bytes(a.get("type", "")) for a in body.get("args") or []
                            if isinstance(a, dict) and "register" not in a))
            r = body.get("return")
            if r and "returnreg" not in body:
                ret = str(arg_bytes(str(r)))
        arglist = []
        if kind == "function":
            for a in body.get("args") or []:
                if not isinstance(a, dict):
                    continue
                reg = str(a.get("register", ""))
                if reg.startswith("TrapBit"):
                    continue  # encoded in the trap word, not passed
                arglist.append(f"{a.get('name', '')}:{a.get('type', '')}:"
                               f"{'' if reg else arg_bytes(a.get('type', ''))}:{reg}")
        table[key] = {
            "rank": rank, "name": name, "os": is_os, "dispatcher": kind == "dispatcher",
            "stack": stack, "ret": ret, "returnreg": str(body.get("returnreg", "")),
            "src": src, "args": ";".join(arglist),
            "rtype": str(body.get("return", "")) if kind == "function" else "",
        }

    lines = [
        "# Mac A-line trap table. Generated by tools/build_trap_table.py; do not edit.",
        f"# Source: https://github.com/autc04/multiversal commit {args.commit} (defs/*.yaml)",
        "# stack_args / ret_stack are heuristic (see the tool's docstring).",
        "#",
        *("# " + l if l else "#" for l in MIT.splitlines()),
        "# args: name:type:stack_bytes:register, in declaration order (Pascal pushes",
        "# left to right, so the last stack argument sits nearest the return address).",
        "trap\tname\tkind\tdispatcher\tstack_args\tret_stack\treturnreg\tsource\treturn\targs",
    ]
    for key in sorted(table):
        e = table[key]
        lines.append(f"{key:04X}\t{e['name']}\t{'os' if e['os'] else 'toolbox'}\t"
                     f"{'yes' if e['dispatcher'] else ''}\t{e['stack']}\t{e['ret']}\t"
                     f"{e['returnreg']}\t{e['src']}\t{e['rtype']}\t{e['args']}")
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {OUT} ({len(table)} traps)")


if __name__ == "__main__":
    main()
