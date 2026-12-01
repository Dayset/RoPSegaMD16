#!/usr/bin/env python3
"""Bribe/dialogue selection decoder for Rings of Power (RoPSegaMD16).

Implements the record/command selection performed by $331A4 (reached
for topic conversations through $32D4C, flag 3 / flag 5, non-0xB mode),
as decoded in docs/logic-audit.md section 25.

$331A4 scans the 1005-entry x 12-byte table at $D3102 and picks the
best-scoring entry for (mode/topic, NPC +0x02 word, NPC +0x17 byte,
partner +0x20 byte, current attitude).  The winning entry i selects
$DDBD8 record i + 0x60, and its words +8/+0xA become the two script
command words $298D2 executes (word +0xA first, then word +8).

Scoring (per entry, bool=0 path -- the Bribe path):
  score1:
    +0x4000  word+2 matches: if signed16(w2) < 0x800, w2 == npc02 and
             npc02 != 0; else (w2 - 0x800) == current NPC's +0x02
             (and npc02 != 1, current != 0xFF)
    +0x10000 word+0 == mode and mode != 0
    +0x2000  both byte flags: b5 == partner +0x20 byte (arg != 0) and
             b4 == NPC +0x17 byte (arg != 0, and b5 outside FA..FD)
    +0x1000  exactly one of those two flags
    +0x8000  byte+5 in FA..FF and its state condition holds:
               FA: flag bit b4 of $FFC326 == 0    FB: == 1
               FC: flag bit b4+0xA1 == 0         FD: == 1
               FE: $2C8F2(leader, w8 & 0xFFF) != 0
               FF: $2C8F2(leader, w8 & 0xFFF) == 0
             (entries with b5 < 0xFA need no condition)
    +0x800   attitude in range: byte+7 == 0x6F skips the test,
             else signed byte+7 <= attitude <= signed byte+6;
             out of range makes the entry ineligible
    + RNG(0..0x3FF) via $12B82(0x400) when score1 > 0 (tie-break only;
             all deterministic bits are multiples of 0x800)
  score2 (specificity measure; winner needs score2 <= score1):
    word+2 != 0 -> 0x4000;  word+0 != 0 -> 0x10000;
    b5 >= 0xFA -> 0x8000;
    0 < b5 < 0xFA -> b4 != 0 ? 0x2000 : 0x1000
    b5 == 0 -> b4 != 0 ? 0x1000 : 0
    b5 in FA..FD and b4 != 0 -> +0 ; b5 in FE..FF and b4 != 0 -> 0x1000
  Winner: eligible entry with score1 >= best-so-far (later index wins
  exact ties), starting from best = 0 / index -1.  If no entry wins,
  $331A4 recurses with mode 0x33 (the generic fallback).

State conditions (b5 >= 0xFA) depend on live RAM, so `select` takes a
`cond` callable: cond(entry) -> True/False/None.  None means "unknown"
and the entry is then treated as conditionally eligible; run with
cond=all-true and all-false to test winner stability.

Usage:
  bribe_selection.py captain          # Doggon tax-post captain case
  bribe_selection.py record140        # who selects record 140
  bribe_selection.py table            # per-template Bribe table
  bribe_selection.py entry N          # dump one $D3102 entry
"""
import re
import struct
import sys

ROM_PATH = "rop-original.gen"
TABLE_OFF = 0xD3102
TABLE_ENTRIES = 1005  # loop bound cmpi.w #$3ED at 0x336C2
RECORD_BASE = 0x60
TEMPLATE_OFF = 0xCF1AC
TEMPLATE_COUNT = 200
TEMPLATE_SIZE = 24

# $298D2 command-word classes that change attitude (docs section 24.2):
# class 1 = +operand, class 11 = -operand, in both dispatch tables.
ATT_CLASSES = {1: +1, 11: -1}


def s16(v):
    return v - 0x10000 if v >= 0x8000 else v


def s8(v):
    return v - 0x100 if v >= 0x80 else v


class Entry:
    __slots__ = ("i", "w0", "w2", "b4", "b5", "b6", "b7", "w8", "wA")

    def __init__(self, i, raw):
        self.i = i
        self.w0, self.w2 = struct.unpack_from(">HH", raw, 0)
        self.b4, self.b5, self.b6, self.b7 = raw[4], raw[5], raw[6], raw[7]
        self.w8, self.wA = struct.unpack_from(">HH", raw, 8)

    def __repr__(self):
        return (f"entry {self.i}: w0={self.w0:#x} w2={self.w2:#x} "
                f"b4={self.b4} b5={self.b5:#x} range=[{s8(self.b7)}.."
                f"{s8(self.b6)}] w8={self.w8:#06x} wA={self.wA:#06x}")


def load_entries(rom):
    return [Entry(i, rom[TABLE_OFF + i * 12: TABLE_OFF + (i + 1) * 12])
            for i in range(TABLE_ENTRIES)]


def load_records():
    recs = {}
    try:
        lines = open("disasm/text/records_ddbd8.txt").read().splitlines()
    except FileNotFoundError:
        return recs
    for n, line in enumerate(lines):
        m = re.match(r"rec\s+(\d+) ", line)
        if m and n + 1 < len(lines):
            recs[int(m.group(1))] = lines[n + 1].strip()
    return recs


def score_entry(e, mode, npc02, grp17, p20, attitude, cur02, cond):
    """Return (eligible, score1, score2, conditional) for one entry.

    cond(e) -> True/False/None gives the b5>=0xFA state condition.
    """
    conditional = False
    elig = True
    # word+2 identity match -> score1 bit 0x4000
    s1 = 0
    if s16(e.w2) < 0x800:
        if npc02 != 0 and e.w2 == npc02:
            s1 |= 0x4000
    else:
        if npc02 != 1 and cur02 != 0xFF and (e.w2 - 0x800) & 0xFFFF == cur02:
            s1 |= 0x4000
    # word+0 topic match -> 0x10000
    if mode != 0 and e.w0 == mode:
        s1 |= 0x10000
    # byte flags
    flag_e = p20 != 0 and e.b5 == p20
    flag_c = (grp17 != 0 and e.b4 == grp17
              and (e.b5 < 0xFA or e.b5 > 0xFD))
    if flag_e and flag_c:
        s1 |= 0x2000
    elif flag_e or flag_c:
        s1 |= 0x1000
    # b5 >= 0xFA state condition -> 0x8000
    if e.b5 >= 0xFA:
        c = cond(e)
        if c is None:
            conditional = True
            c = True  # optimistic; caller reruns with False to check
        if c:
            s1 |= 0x8000
        else:
            elig = False
    # attitude range -> 0x800, else ineligible
    if e.b7 != 0x6F:
        att = s8(attitude & 0xFF)
        if s8(e.b7) <= att <= s8(e.b6):
            s1 |= 0x800
        else:
            elig = False
    # score2
    s2 = 0
    if e.w2 != 0:
        s2 |= 0x4000
    if 0 < e.b5 < 0xFA:
        s2 |= 0x2000 if e.b4 != 0 else 0x1000
    elif e.b5 == 0:
        s2 |= 0x1000 if e.b4 != 0 else 0
    elif e.b5 >= 0xFE and e.b4 != 0:
        s2 |= 0x1000
    if e.w0 != 0:
        s2 |= 0x10000
    if e.b5 >= 0xFA:
        s2 |= 0x8000
    return elig, s1, s2, conditional


def select(entries, mode, npc02, grp17, p20, attitude, cur02,
           cond=lambda e: True, rng=0):
    """Reproduce $331A4 (bool=0).  Returns (entry, score1, margin,
    conditional_winner) or None if the mode-0x33 fallback fired
    (caller should re-run with mode 0x33)."""
    best_i, best_s1 = -1, 0
    scored = []
    for e in entries:
        elig, s1, s2, condflag = score_entry(
            e, mode, npc02, grp17, p20, attitude, cur02, cond)
        eff = s1 + (rng if s1 > 0 else 0)
        scored.append((e.i, elig, eff, s2, condflag))
        if elig and eff >= best_s1 and s2 <= eff:
            best_i, best_s1 = e.i, eff
    if best_i < 0:
        return None
    rivals = [s for (i, el, s, s2, cf) in scored
              if i != best_i and el and s2 <= s]
    margin = best_s1 - max(rivals) if rivals else best_s1
    return entries[best_i], best_s1, margin, scored[best_i][4]


def select_full(entries, *args, **kw):
    """select() plus the mode-0x33 fallback recursion of $331A4."""
    r = select(entries, *args, **kw)
    if r is not None:
        return r + (False,)
    mode, rest = 0x33, args[1:]
    r = select(entries, mode, *rest, **kw)
    return r + (True,)


def attitude_delta(e):
    """Net attitude delta $298D2 applies for the winning entry.

    Word +0xA executes first; if it is an attitude class the second
    word is suppressed (-$C(a6) stop flag, 0x29C68/0x29C8C -> test at
    0x29FCA).  Otherwise word +8 runs in the tail dispatch, whose
    attitude classes sit at 0x2A04C (+) / 0x2A076 (-).
    """
    for w in (e.wA, e.w8):
        cls, op = w >> 12, w & 0xFFF
        if op >= 0x800:
            op -= 0x1000
        if cls in ATT_CLASSES:
            return ATT_CLASSES[cls] * op
    return 0


def template_fields(rom, idx):
    """Kind-1 spawn fields from the $CF1AC template (spawner $23B84):
    +0x02 = template index, +0x17 = template byte+3,
    +0x20 = template word+0xC (0x24 means 'take $FFC408 instead')."""
    t = rom[TEMPLATE_OFF + idx * TEMPLATE_SIZE:
            TEMPLATE_OFF + (idx + 1) * TEMPLATE_SIZE]
    return {
        "idx": idx,
        "grp17": t[3],
        "w20": struct.unpack_from(">H", t, 0xC)[0],
        "name_word": struct.unpack_from(">H", t, 0)[0],
    }


def describe(entries, records, mode, npc02, grp17, p20, attitude, cur02,
             cond, label):
    e, s1, margin, condflag, fell_back = select_full(
        entries, mode, npc02, grp17, p20, attitude, cur02, cond=cond)
    rec = e.i + RECORD_BASE
    stable = "RNG-proof" if margin > 0x3FF else f"margin {margin:#x} (RNG can flip ties)"
    print(f"{label}: winner {e} -> record {rec} "
          f"score1={s1:#x} [{stable}]"
          f"{' CONDITIONAL' if condflag else ''}"
          f"{' via mode-0x33 fallback' if fell_back else ''}")
    print(f"    record text: {records.get(rec, '?')!r}")
    d = attitude_delta(e)
    print(f"    commands: wA class {e.wA >> 12} op {e.wA & 0xFFF}, "
          f"w8 class {e.w8 >> 12} op {e.w8 & 0xFFF} -> attitude delta {d:+d}")
    return e, d


def main():
    rom = open(ROM_PATH, "rb").read()
    entries = load_entries(rom)
    records = load_records()
    cmd = sys.argv[1] if len(sys.argv) > 1 else "captain"

    if cmd == "entry":
        print(entries[int(sys.argv[2])])
        return

    if cmd == "captain":
        # Session #7 section 12.10: Doggon tax-post captain, slot 6,
        # own +0x20 word = 14, attitude 64 -> 100 on one Bribe.
        # Kind-1 candidates: templates whose word+0xC == 14.
        cands = [template_fields(rom, i) for i in range(TEMPLATE_COUNT)]
        cands = [c for c in cands if c["w20"] == 14]
        print(f"{len(cands)} kind-1 templates with +0x20 word == 14")
        for c in cands:
            for att in (64, 100):
                for cval in (True, False):
                    describe(entries, records, 8, c["idx"], c["grp17"],
                             14, att, c["idx"],
                             cond=lambda e, v=cval: v,
                             label=f"tpl {c['idx']} grp={c['grp17']} "
                                   f"att={att} cond={cval}")
        return

    if cmd == "record140":
        # Record 140 = entry 44.  Find which (template, attitude)
        # inputs select it on topic Bribe (mode 8).
        target = 140 - RECORD_BASE
        print(f"target: {entries[target]}")
        hits = []
        for i in range(TEMPLATE_COUNT):
            c = template_fields(rom, i)
            if c["w20"] == 0x24:
                continue  # +0x20 comes from $FFC408, not the template
            for att in (-100, -50, 0, 50, 64, 100):
                for cval in (True, False):
                    r = select_full(entries, 8, i, c["grp17"],
                                    c["w20"] & 0xFF, att, i,
                                    cond=lambda e, v=cval: v)
                    if r and r[0].i == target:
                        hits.append((i, c["grp17"], c["w20"], att, cval))
        for h in hits:
            print(f"  template {h[0]} grp={h[1]} +0x20={h[2]} "
                  f"attitude={h[3]} cond={h[4]} selects record 140")
        if not hits:
            print("  no kind-1 template input selects record 140 "
                  "on Bribe; see section 25 for the direct-key analysis")
        return

    if cmd == "table":
        seen = {}
        for i in range(TEMPLATE_COUNT):
            c = template_fields(rom, i)
            if c["w20"] == 0x24:
                continue
            r = select_full(entries, 8, i, c["grp17"], c["w20"] & 0xFF,
                            0, i, cond=lambda e: True)
            e, s1, margin, condflag, fb = r
            key = (c["grp17"], e.i, attitude_delta(e))
            seen.setdefault(key, []).append(i)
        for (grp, ei, d), idxs in sorted(seen.items()):
            print(f"grp {grp:3d} -> entry {ei:4d} (record {ei + 96}) "
                  f"delta {d:+4d}  templates: {idxs}")
        return

    print(__doc__)


if __name__ == "__main__":
    main()
