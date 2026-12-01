#!/usr/bin/env python3
"""Head-to-head C1 check (read-only, /tmp scratch — not part of the repo).

Branch model: tools/bribe_selection.py select_full (full $331A4 scoring).
Main model (docs/logic.md §3.6): base = 0x4000 if entry.w2 == npc02
and npc02 != 0, plus 0x10000 if entry.w0 == mode (8); + RNG(0..0x3FF).
Winner = highest base; ties RNG-picked among the max-base set.

For every kind-1 template (0..199) x attitudes, report:
  - branch winner (entry, delta, RNG-proof margin) under cond True/False
  - main-model max-base set among the 11 Bribe records, and its deltas
  - whether the two models agree on the attitude delta
Live picks checked separately: captain tpl 43 att 64 -> entry 20;
main live test npc02==0 -> entry 20, npc02==1 -> entry 19.
"""
import sys
sys.path.insert(0, "/home/hatch/workspace/RoPSegaMD16/tools")
import bribe_selection as bs

rom = open("/home/hatch/workspace/RoPSegaMD16/rop-original.gen", "rb").read()
entries = bs.load_entries(rom)
bribe = [e for e in entries if e.w0 == 8]
print(f"Bribe records (w0==8): {[e.i for e in bribe]} (count {len(bribe)})")
assert len(bribe) == 11, "expected 11 Bribe records"

def main_model(npc02):
    """Return (max_base, [entries at max base]) under the main-line model."""
    scored = []
    for e in bribe:
        base = 0
        if npc02 != 0 and e.w2 == npc02:
            base |= 0x4000
        if e.w0 == 8:
            base |= 0x10000
        scored.append((base, e))
    mx = max(b for b, _ in scored)
    return mx, [e for b, e in scored if b == mx]

def branch_winner(tpl_idx, grp17, p20, att, cond_val):
    r = bs.select_full(entries, 8, tpl_idx, grp17, p20 & 0xFF, att,
                       tpl_idx, cond=lambda e, v=cond_val: v, rng=0)
    if r is None:
        return None
    e, s1, margin, condflag, fell_back = r
    return e, s1, margin, fell_back

atts = [-100, -50, 0, 50, 64, 100]
n_templates = 0
n_cases = 0
branch_rngproof = 0
main_singleton = 0
main_rng_dependent = 0
delta_agree = 0
delta_disagree = 0
disagree_cases = []
branch_outside_main_tie = 0
outside_cases = []
fallback_cases = 0

for idx in range(bs.TEMPLATE_COUNT):
    c = bs.template_fields(rom, idx)
    if c["w20"] == 0x24:
        continue  # +0x20 from $FFC408, not template; skip like table mode
    n_templates += 1
    mx, tie = main_model(idx)
    tie_deltas = sorted({bs.attitude_delta(e) for e in tie})
    for att in atts:
        for cval in (True, False):
            n_cases += 1
            bw = branch_winner(idx, c["grp17"], c["w20"], att, cval)
            if bw is None:
                fallback_cases += 1
                continue
            e, s1, margin, fell_back = bw
            if fell_back:
                fallback_cases += 1
            if margin > 0x3FF:
                branch_rngproof += 1
            bd = bs.attitude_delta(e)
            if len(tie) == 1:
                main_singleton += 1
            else:
                main_rng_dependent += 1
            if e.i not in [t.i for t in tie]:
                branch_outside_main_tie += 1
                outside_cases.append((idx, c["grp17"], c["w20"], att, cval,
                                      e.i, bd, [t.i for t in tie]))
            # delta agreement: branch delta must be one of main's possible
            # deltas; strong agreement = main tie set has a single delta
            # equal to branch delta
            if len(tie_deltas) == 1 and tie_deltas[0] == bd:
                delta_agree += 1
            elif bd in tie_deltas:
                # weak: branch pick is among main's RNG possibilities
                delta_agree += 1
            else:
                delta_disagree += 1
                disagree_cases.append((idx, c["grp17"], c["w20"], att, cval,
                                       e.i, bd, tie_deltas))

print(f"templates covered: {n_templates} (of {bs.TEMPLATE_COUNT})")
print(f"cases (template x attitude x cond): {n_cases}")
print(f"branch winner RNG-proof (margin>0x3FF): {branch_rngproof}/{n_cases}")
print(f"main model singleton winner: {main_singleton}; RNG-dependent tie: {main_rng_dependent}")
print(f"branch winner outside main tie set: {branch_outside_main_tie}")
print(f"delta agreement (branch delta in main's possible deltas): {delta_agree}; disagreement: {delta_disagree}")
print(f"mode-0x33 fallback cases: {fallback_cases}")
print("--- disagree cases (first 20) ---")
for d in disagree_cases[:20]:
    print(f"  tpl {d[0]} grp={d[1]} +0x20={d[2]} att={d[3]} cond={d[4]}: branch entry {d[5]} delta {d[6]:+d}; main possible deltas {d[7]}")
print("--- branch-outside-main-tie cases (first 20) ---")
for d in outside_cases[:20]:
    print(f"  tpl {d[0]} grp={d[1]} +0x20={d[2]} att={d[3]} cond={d[4]}: branch entry {d[5]} delta {d[6]:+d}; main tie entries {d[7]}")

# Merchant range 0..39 separately
print("--- merchant templates 0..39 ---")
m_cases = m_proof = m_disagree = 0
m_winners = {}
for idx in range(40):
    c = bs.template_fields(rom, idx)
    if c["w20"] == 0x24:
        continue
    mx, tie = main_model(idx)
    tie_deltas = sorted({bs.attitude_delta(e) for e in tie})
    for att in atts:
        for cval in (True, False):
            m_cases += 1
            bw = branch_winner(idx, c["grp17"], c["w20"], att, cval)
            e, s1, margin, fell_back = bw
            if margin > 0x3FF:
                m_proof += 1
            bd = bs.attitude_delta(e)
            m_winners.setdefault((e.i, bd), 0)
            m_winners[(e.i, bd)] += 1
            if bd not in tie_deltas:
                m_disagree += 1
print(f"merchant cases: {m_cases}, branch RNG-proof: {m_proof}, delta disagreements: {m_disagree}")
print(f"branch winners in merchant range (entry, delta): count -> {sorted(m_winners.items(), key=lambda kv: -kv[1])}")

# Live picks
print("--- live picks ---")
for label, npc02, grp17, p20, att, cur02, expect in [
    ("captain (session #7, att 64->100)", 43, 64, 14, 64, 43, 20),
    ("main live test npc02==0", 0, 0, 0, 0, 0, 20),
    ("main live test npc02==1", 1, 0, 0, 0, 1, 19),
]:
    r = bs.select_full(entries, 8, npc02, grp17, p20, att, cur02,
                       cond=lambda e: True, rng=0)
    e, s1, margin, cf, fb = r
    mx, tie = main_model(npc02)
    print(f"{label}: branch -> entry {e.i} delta {bs.attitude_delta(e):+d} margin {margin:#x} "
          f"{'RNG-proof' if margin > 0x3FF else 'RNG-flippable'}; "
          f"main tie set {[t.i for t in tie]} deltas {sorted({bs.attitude_delta(t) for t in tie})}; "
          f"expected entry {expect} -> {'MATCH' if e.i == expect else 'MISMATCH'}")
