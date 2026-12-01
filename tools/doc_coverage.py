#!/usr/bin/env python3
"""How much of the 68020 game code do the docs cite?

Maps every code location cited in the docs onto the function inventory
(`reference/docs/code/inventory/`, built by tools/build_code_inventory.py)
and reports function and byte coverage. A cited function is one that
contains at least one cited site. Citing is not the same as understanding:
one citation marks the whole function.

Doc offsets are CODE-resource file offsets, the same numbers as the
inventory's `start_offset`.

Citation forms, and how a segment is assigned:

- `CODE n @off`, `CODE n +off`, `CODE n file offset off`: explicit.
- `JT n`: the jump-table entry's function. A bare `@off` directly after
  it (`JT 141 (@22422)`) takes that entry's segment.
- bare `@off` / `@a–b`: the last `CODE n` in the same paragraph, else in
  the same section. An inferred segment is kept only if `off` is a function
  start or a recorded instruction site in that segment (explicit citations
  pass that check about 97% of the time). Failing that, `off` is placed
  where it is a function start, or a recorded site, in exactly one segment.
  Anything else is reported as unresolved and not counted.

Game code is CODE 1-16 minus 11 and 15 (C runtime; FORMAT.md).

Usage:
    python tools/doc_coverage.py                 full report
    python tools/doc_coverage.py --summary       one line
    python tools/doc_coverage.py --rev fb010df   docs as of a commit
    python tools/doc_coverage.py --json out.json cited functions and sites
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INV = ROOT / "reference" / "docs" / "code" / "inventory"
DOCS = sorted((ROOT / "docs").glob("*.md")) + [
    ROOT / "README.md", ROOT / "PID_PROJECT_CONTEXT.md", ROOT / "PROJECT.md"]
RUNTIME = {11, 15}

TOKEN = re.compile(
    r"CODE\s+(?P<seg>\d+)(?:\s+(?:@|\+|file offset\s+)(?P<segoff>\d+))?"
    r"|JT\s+(?P<jt>\d+)"
    r"|@(?P<off>\d{1,5})(?:\s*[–-]\s*@?(?P<off2>\d{1,5}))?")
HEADING = re.compile(r"^#{1,6}\s")
A5_DISP = re.compile(r"-\$([0-9A-Fa-f]{1,4})\b")

# Dominant Toolbox family of an uncited function, by trap-name substring.
FAMILIES = {
    "dialogs": ["Dialog", "DItem", "ParamText", "Alert", "IText", "Ctl", "Control"],
    "menus/events": ["Menu", "Event", "SystemClick", "TrackGoAway", "DragWindow",
                     "FindWindow"],
    "windows/drawing": ["Window", "Port", "Rect", "Rgn", "Pen", "Draw", "Text",
                        "CopyBits", "Paint", "Erase", "Frame", "Line", "Move",
                        "Pict", "Cursor", "Color", "Pixel", "GDevice", "Palette",
                        "CTab", "RGB"],
    "files/resources": ["Read", "Write", "FPos", "EOF", "Open", "Close",
                        "Resource", "Vol", "FileInfo", "SFGet", "SFPut",
                        "Create", "Delete"],
    "sound": ["Snd"],
    "memory": ["Handle", "Ptr", "BlockMove", "HLock", "HUnlock", "HPurge",
               "MoveHHi", "HGetState", "HSetState"],
}


# ---------------------------------------------------------------- inventory
def load_inventory():
    if not (INV / "index.json").exists():
        sys.exit(f"no inventory at {INV}; run tools/build_code_inventory.py first")
    funcs = {c: json.loads((INV / f"CODE_{c:02d}.json").read_text())["functions"]
             for c in range(1, 17)}
    starts = {c: {f["start_offset"] for f in fs} for c, fs in funcs.items()}
    insn = {}
    for c, fs in funcs.items():
        s = set(starts[c])
        for f in fs:
            for fld in ("traps", "a5_globals", "immediates", "shifts", "branches",
                        "calls_a5", "calls_pcrel", "calls_absolute", "computed_jumps"):
                for r in f[fld]:
                    s.add(r["offset"])
                    if "target" in r:
                        s.add(r["target"])
            for lp in f["loops"]:
                s.update((lp["start"], lp["end"]))
        insn[c] = s
    return funcs, starts, insn


FUNCS, STARTS, INSN = load_inventory()
SEG_END = {c: max(f["end_offset"] for f in fs) for c, fs in FUNCS.items()}
JT = {f["jump_table_entry"]: (c, f["start_offset"])
      for c, fs in FUNCS.items() for f in fs if f["jump_table_entry"] is not None}
BYKEY = {(c, f["start_offset"]): (c, f) for c, fs in FUNCS.items() for f in fs}
GAME = {k for k, (c, _) in BYKEY.items() if c not in RUNTIME}


def fns_in(c: int, lo: int, hi: int) -> list[tuple[int, int]]:
    return [(c, f["start_offset"]) for f in FUNCS[c]
            if f["start_offset"] <= hi and f["end_offset"] >= lo]


def nbytes(keys) -> int:
    return sum(BYKEY[k][1]["length_bytes"] for k in keys)


def pct(a: float, b: float) -> str:
    return f"{100 * a / b:5.1f}%" if b else "  n/a"


# ---------------------------------------------------------------- docs
def read_doc(doc: Path, rev: str | None) -> str:
    if rev is None:
        return doc.read_text(encoding="utf-8") if doc.exists() else ""
    rel = doc.relative_to(ROOT).as_posix()
    r = subprocess.run(["git", "-C", str(ROOT), "show", f"{rev}:{rel}"],
                       capture_output=True)
    return r.stdout.decode("utf-8", "replace") if r.returncode == 0 else ""


def blocks_of(text: str):
    """Yield (line, block); block is None at a heading. Table rows stand alone."""
    cur, start = [], 1
    for i, line in enumerate(text.splitlines(), 1):
        table = line.lstrip().startswith("|")
        if HEADING.match(line) or not line.strip() or table:
            if cur:
                yield start, "\n".join(cur)
            cur = []
            if HEADING.match(line):
                yield i, None
            elif table:
                yield i, line
            start = i + 1
        else:
            if not cur:
                start = i
            cur.append(line)
    if cur:
        yield start, "\n".join(cur)


def place(lo: int):
    for pool, conf in ((STARTS, "unique-start"), (INSN, "unique-insn")):
        cand = [c for c in FUNCS if lo in pool[c]]
        if len(cand) == 1:
            return cand[0], conf
    return None, None


def collect(texts: dict[str, str]):
    sites, unresolved, jts = [], [], set()
    for name, text in texts.items():
        section_seg = None
        for lineno, block in blocks_of(text):
            if block is None:
                section_seg = None
                continue
            para_seg, jt_end, jt_seg = None, -99, None
            for m in TOKEN.finditer(block):
                if m.group("seg"):
                    s = int(m.group("seg"))
                    para_seg = section_seg = s
                    if m.group("segoff") and s in FUNCS:
                        o = int(m.group("segoff"))
                        sites.append(("explicit", s, o, o, name, lineno))
                elif m.group("jt"):
                    j = int(m.group("jt"))
                    if j in JT:
                        jts.add(j)
                        c, o = JT[j]
                        sites.append(("explicit", c, o, o, name, lineno))
                        jt_end, jt_seg = m.end(), c
                else:
                    lo = int(m.group("off"))
                    hi = max(lo, int(m.group("off2") or lo))
                    if m.start() - jt_end <= 3 and jt_seg:
                        seg, conf = jt_seg, "jt-adjacent"
                    elif para_seg is not None:
                        seg, conf = para_seg, "paragraph"
                    elif section_seg is not None:
                        seg, conf = section_seg, "section"
                    else:
                        seg, conf = None, None
                    if seg is not None and (seg not in FUNCS or hi > SEG_END[seg]
                                            or lo not in INSN[seg]):
                        seg, conf = None, None
                    if seg is None:
                        seg, conf = place(lo)
                    if seg is None:
                        unresolved.append((name, lineno, lo))
                        continue
                    sites.append((conf, seg, lo, hi, name, lineno))
    return sites, unresolved, jts


def cited(sites, confs=None) -> set:
    out = set()
    for conf, c, lo, hi, *_ in sites:
        if confs is None or conf in confs:
            out.update(fns_in(c, lo, hi))
    return out


def trapnames(f) -> list[str]:
    names = []
    for t in f["traps"]:
        n = t.get("name_or_null") or f"A{t['word'] & 0xFFF:03X}"
        if n not in names:
            names.append(n)
    return names


def family(f) -> str:
    names = trapnames(f)
    if not names:
        return "no Toolbox calls"
    score = Counter(fam for n in names for fam, keys in FAMILIES.items()
                    if any(k in n for k in keys))
    return score.most_common(1)[0][0] if score else "other traps"


# ---------------------------------------------------------------- report
def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--rev", help="read the docs as of this git revision")
    ap.add_argument("--summary", action="store_true", help="print one line")
    ap.add_argument("--json", type=Path, help="write cited functions and sites")
    ap.add_argument("--top", type=int, default=25, help="largest uncited to list")
    args = ap.parse_args()

    texts = {d.name: read_doc(d, args.rev) for d in DOCS}
    sites, unresolved, jts = collect(texts)
    strict = cited(sites, {"explicit", "jt-adjacent"}) & GAME
    best = cited(sites) & GAME
    G_FN, G_B = len(GAME), nbytes(GAME)

    if args.json:
        args.json.write_text(json.dumps({
            "cited": sorted([list(k) for k in best]),
            "sites": sites, "unresolved": unresolved}, indent=1))

    if args.summary:
        print(f"rev={args.rev or 'worktree'} sites={len(sites)} jt={len(jts)} "
              f"fns={len(best)}/{G_FN} bytes={nbytes(best)}/{G_B} "
              f"pct={100 * nbytes(best) / G_B:.1f}")
        return

    edges = json.loads((INV / "callgraph.json").read_text())["edges"]
    callees = defaultdict(set)
    for e in edges:
        callees[(e["from"]["code_id"], e["from"]["start_offset"])].add(
            (e["to"]["code_id"], e["to"]["start_offset"]))
    hop = (best | {t for k in best for t in callees[k] if t in BYKEY}) & GAME

    by_conf = Counter(s[0] for s in sites)
    print(f"Docs: {', '.join(n for n, t in texts.items() if t)}"
          + (f"  (as of {args.rev})" if args.rev else ""))
    print(f"Sites: {len(sites)} resolved ("
          + ", ".join(f"{c} {n}" for c, n in by_conf.most_common())
          + f"), {len(unresolved)} unresolved")
    print(f"Jump-table entries cited: {len(jts)} / {len(JT)}")
    a5 = {int(k) for k in json.loads((INV / "a5globals.json").read_text())}
    a5_cited = {-int(h, 16) for t in texts.values() for h in A5_DISP.findall(t)} & a5
    print(f"A5 globals cited: {len(a5_cited)} / {len(a5)}")
    print()
    print(f"Game code (CODE 1-16 minus runtime 11, 15): {G_FN} functions, {G_B} bytes")
    for label, keys in (("explicit citations only", strict),
                        ("best estimate", best),
                        ("plus direct callees", hop)):
        print(f"  {label:24} {len(keys):4} fns {pct(len(keys), G_FN)}"
              f"   {nbytes(keys):6} bytes {pct(nbytes(keys), G_B)}")
    print()
    print(f"  {'CODE':>4} {'fns':>4} {'bytes':>6} {'cited':>5} {'bytes':>6} {'%':>6}"
          f"   uncited: {'Toolbox':>7} {'logic':>6}")
    for c in range(1, 17):
        keys = {(c, f["start_offset"]) for f in FUNCS[c]}
        hit, miss = keys & cited(sites), keys - cited(sites)
        tb = nbytes(k for k in miss if BYKEY[k][1]["traps"])
        lg = nbytes(k for k in miss if not BYKEY[k][1]["traps"])
        print(f"  {c:>4} {len(keys):>4} {nbytes(keys):>6} {len(hit):>5} "
              f"{nbytes(hit):>6} {pct(nbytes(hit), nbytes(keys)):>6}"
              f"   {tb:>16} {lg:>6}" + ("  runtime" if c in RUNTIME else ""))

    uncited = GAME - best
    print()
    print(f"Uncited game code: {len(uncited)} functions, {nbytes(uncited)} bytes")
    fam = defaultdict(list)
    for k in uncited:
        fam[family(BYKEY[k][1])].append(k)
    for name, keys in sorted(fam.items(), key=lambda kv: -nbytes(kv[1])):
        print(f"  {name:20} {len(keys):4} fns {nbytes(keys):6} bytes")

    print()
    print(f"Largest uncited game functions (top {args.top}):")
    for k in sorted(uncited, key=lambda k: -BYKEY[k][1]["length_bytes"])[:args.top]:
        c, f = BYKEY[k]
        jt = f"JT {f['jump_table_entry']}" if f["jump_table_entry"] is not None else "internal"
        tn = trapnames(f)
        traps = ", ".join(tn[:6]) + (" ..." if len(tn) > 6 else "") if tn else "-"
        print(f"  CODE {c:>2} @{f['start_offset']:<6} {f['length_bytes']:>5} B  "
              f"{jt:<9} {traps}")

    if unresolved:
        print()
        print(f"Unresolved bare offsets ({len(unresolved)}), not counted:")
        for name, lineno, lo in unresolved:
            print(f"  {name}:{lineno} @{lo}")


if __name__ == "__main__":
    main()
