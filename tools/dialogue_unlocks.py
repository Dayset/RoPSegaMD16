#!/usr/bin/env python3
"""Dialogue unlock map for conversation entries gated by byte+5 $FA to $FF.

Gate semantics, from docs/logic-audit.md section 25.2 (shop_record_score
$0331A4, dispatch table $0334CA): byte+4 is the group byte, byte+5 is the
partner or state byte. $FA needs event bit group clear, $FB needs it set,
$FC needs bit group+161 clear, $FD needs it set, $FE needs the leader to
hold item code word+8 and $0FFF, $FF needs the leader to lack it. A failed
condition makes the entry ineligible. Note the item code is word+8, the
second command word, not word+10.

Setters and granters are joined from four sources. Conversation command
words: first dispatch type 12 sets, 13 clears and 5 toggles an event bit,
second dispatch type 12 sets and 13 clears, first dispatch type 6 gives an
item code and type 7 in either dispatch takes one. A type 12 or 13 operand
under 256 is the bit directly, an operand of 256 or more maps to operand
minus 95 in npc_attitude_event_apply $02B6E0 (docs/cutscene-yoppa-ring-of-
will.md, entry 465 operand 139 sets bit 139, entry 324 operand 269 sets
bit 174). Cutscene scripts: op 11 or op -11 writes bit w4 with value b3
(tribute/assets/scripts.json, docs/cutscenes.md). Shop actions and entry
grants are the hardcoded sites cited in docs/npc-by-location.md and
docs/cutscene-thespian-false-mustache.md. The $D601E event table, 161
records of 6 bytes, is read from rop-original.gen when present: initial
bit i is the top bit of event i word 0 for i under 161 and clear for bits
161 to 183 (shop_merchant_scan $02B5F4), kind is bits 11 to 14 of word 0,
code is word 0 and $7FF. Kind 3 spawns a ground item at an anchor, kind 4
and 5 grant their code against a template, kind 6 is a tile pickup at an
anchor cell (leaf event 141, docs/cutscene-yoppa-ring-of-will.md). Kind 4,
5 and 6 grants clear their own event bit, so they also appear as clearers
of that bit. Without the ROM, initial bits under 161 and event table
granters are reported as unknown blockers instead of guessed.

Outputs docs/dialogue-unlocks.csv with columns record, gate_type,
bit_or_item, initial, set_by, evidence, and docs/dialogue-unlocks.md with
counts. Record is the text record, conversation entry plus 96.
"""
import csv
import json
import struct
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

SHOP_ACTIONS = {
    143: ("set", "shop action $02DE46 sets bit 143 (Holy Seal door tile, docs/npc-by-location.md)"),
    62: ("clear", "shop action $02DFDC clears bits 62 and 63 (docs/npc-by-location.md)"),
    63: ("clear", "shop action $02DFDC clears bits 62 and 63 (docs/npc-by-location.md)"),
    180: ("set", "shop action $02E0C4 sets bit 180 (docs/npc-by-location.md)"),
}
ENTRY_GRANTS = {
    852: "cutscene case 3 entry grant, thespian false mustache item bit 20, code 852 (docs/cutscene-thespian-false-mustache.md)",
}
SHOP_STOCK_CATS = {1, 2, 3, 4, 5, 6, 14}


def clean(text):
    return " ".join(str(text).replace("\u2014", ",").replace("\u2013", ",").split())


def eff_bit(operand):
    return operand if operand < 256 else operand - 95


def load_json(rel):
    return json.loads((ROOT / rel).read_text())


def event_table():
    rom_path = ROOT / "rop-original.gen"
    if not rom_path.exists():
        return {}
    rom = rom_path.read_bytes()
    if len(rom) != 1048576:
        return {}
    events = {}
    for i in range(161):
        a = 0xD601E + 6 * i
        w0, w1 = struct.unpack(">HH", rom[a:a + 4])
        events[i] = {
            "init": (w0 >> 15) & 1,
            "kind": (w0 >> 11) & 0xF,
            "code": w0 & 0x7FF,
            "w1": w1,
            "anchor": w1 & 0x3FF,
            "nibble": (w1 >> 12) & 0xF,
            "b4": rom[a + 4],
            "b5": rom[a + 5],
        }
    return events


def main():
    conv = load_json("tribute/assets/conversations.json")["records"]
    items = load_json("tribute/assets/items.json")
    scripts = load_json("tribute/assets/scripts.json")
    speakers = {}
    with open(ROOT / "docs/dialogue-speakers.csv", newline="") as f:
        for row in csv.DictReader(f):
            speakers[int(row["record"])] = row
    templates = {}
    with open(ROOT / "docs/npc-by-location.csv", newline="") as f:
        for row in csv.DictReader(f):
            templates.setdefault(int(row["tmpl"]), row)
    events = event_table()

    cats = {c["category"]: c for c in items["categories"]}
    prices = items["prices"]

    def item_label(code):
        cat, minor = code // 64, code % 64
        name = ""
        base = cats.get(cat, {}).get("base_w")
        if base is not None and 0 <= base + minor < len(prices):
            name = prices[base + minor].get("name", "")
        return clean(f"code {code} {name} cat {cat} minor {minor}")

    def speaker_of(entry):
        row = speakers.get(entry + 96, {})
        return clean(row.get("speaker", "speaker not pinned"))

    bit_writers = defaultdict(list)   # bit -> list of (action, label, confidence)
    granters = defaultdict(list)      # code -> list of (label, confidence)
    takers = defaultdict(list)

    for e in conv:
        i = e["record"]
        first, second = e["event_first"], e["event_second"]
        who = speaker_of(i)
        if first["type"] in (12, 13, 5):
            action = {12: "set", 13: "clear", 5: "toggle"}[first["type"]]
            bit_writers[eff_bit(first["delta"])].append((
                action,
                f"conversation entry {i} text {i + 96} speaker {who} first dispatch type {first['type']} operand {first['delta']}",
                "high"))
        if second["type"] in (12, 13):
            action = {12: "set", 13: "clear"}[second["type"]]
            bit_writers[eff_bit(second["delta"])].append((
                action,
                f"conversation entry {i} text {i + 96} speaker {who} second dispatch type {second['type']} operand {second['delta']}",
                "high"))
        if first["type"] == 6:
            granters[first["delta"]].append((
                f"conversation entry {i} text {i + 96} speaker {who} first dispatch type 6 give",
                "high"))
        if first["type"] == 7:
            takers[first["delta"]].append(f"conversation entry {i} text {i + 96} first dispatch type 7 take")
        if second["type"] == 7:
            takers[second["delta"]].append(f"conversation entry {i} text {i + 96} second dispatch type 7 take")

    for case in scripts["cases"]:
        base = int(case["script_addr"], 16)
        for n, raw in enumerate(case["bytes"]):
            b = bytes.fromhex(raw)
            op = b[0] - 256 if b[0] >= 128 else b[0]
            if abs(op) != 11:
                continue
            w4 = (b[4] << 8) | b[5]
            action = "set" if b[3] else "clear"
            bit_writers[w4].append((
                action,
                f"cutscene case {case['case']} script op 11 at ${base + 8 * n:X} value {b[3]}",
                "high"))

    for bit, (action, label) in SHOP_ACTIONS.items():
        bit_writers[bit].append((action, label, "high"))
    for code, label in ENTRY_GRANTS.items():
        granters[code].append((label, "high"))

    for idx, ev in events.items():
        kind, code = ev["kind"], ev["code"]
        if kind == 3:
            granters[code].append((
                f"event {idx} kind 3 ground item spawn at anchor {ev['anchor']} nibble {ev['nibble']} offset ({ev['b4']},{ev['b5']}), initial bit {idx} {'set' if ev['init'] else 'clear'}",
                "medium"))
        elif kind in (4, 5):
            tmpl = templates.get(ev["w1"], {})
            who = clean(f"template {ev['w1']} {tmpl.get('name', '')} anchor {tmpl.get('anchor', 'not pinned')}")
            route = "battle end grant" if kind == 5 else "template grant, exact trigger not pinned in docs"
            granters[code].append((
                f"event {idx} kind {kind} {route} against {who}, initial bit {idx} {'set' if ev['init'] else 'clear'}, grant clears bit {idx}",
                "high" if kind == 5 else "medium"))
            bit_writers[idx].append(("clear", f"event {idx} kind {kind} grant of {item_label(code)} clears its own bit", "medium"))
        elif kind == 6:
            granters[code].append((
                f"event {idx} kind 6 tile pickup at anchor {ev['anchor']} nibble {ev['nibble']} cell ({ev['b4']},{ev['b5']}), initial bit {idx} {'set' if ev['init'] else 'clear'}, pickup clears bit {idx}",
                "high"))
            bit_writers[idx].append(("clear", f"event {idx} kind 6 tile pickup of {item_label(code)} clears its own bit", "high"))

    def initial_bit(bit):
        if bit >= 161:
            return "clear", "bits 161 to 183 start clear in shop_merchant_scan $02B5F4"
        if bit in events:
            state = "set" if events[bit]["init"] else "clear"
            return state, f"event {bit} word 0 top bit in $D601E table, shop_merchant_scan $02B5F4"
        return "unknown", "unknown blocker: rop-original.gen absent, $D601E initial bit not read"

    rows = []
    for e in conv:
        i = e["record"]
        group, partner = e["raw_w2"] >> 8, e["raw_w2"] & 0xFF
        if partner < 0xFA:
            continue
        record = i + 96
        sp = speakers.get(record, {})
        text = clean(sp.get("text", ""))[:140]
        head = (f"entry {i} topic {e['kind']} identity raw {e['raw_w1']} group {group} "
                f"partner/state ${partner:02X} speaker {clean(sp.get('speaker', 'not pinned'))} "
                f"location {clean(sp.get('location', 'not pinned'))}; text: {text}; "
                f"gate semantics docs/logic-audit.md section 25.2")
        if partner in (0xFA, 0xFB, 0xFC, 0xFD):
            bit = group if partner in (0xFA, 0xFB) else group + 161
            need = "clear" if partner in (0xFA, 0xFC) else "set"
            gate_type = f"${partner:02X} event bit {need}"
            initial, initial_src = initial_bit(bit)
            writers = bit_writers.get(bit, [])
            unlockers = [w for w in writers if w[0] == need or w[0] == "toggle"]
            lockers = [w for w in writers if w[0] != need and w[0] != "toggle"]
            if unlockers:
                set_by = "; ".join(w[1] for w in unlockers)
                confidence = "high" if any(w[2] == "high" for w in unlockers) else "medium"
                blocker = ""
            elif initial == need:
                set_by = f"none needed, initial bit {bit} is {need}"
                confidence = "high"
                blocker = ""
            else:
                set_by = "unknown"
                confidence = "unknown"
                blocker = (f"unknown blocker: no conversation, script, shop or event table "
                           f"{need} writer for bit {bit} found")
            extra = f"initial source: {initial_src}"
            if lockers:
                extra += "; locking writers: " + "; ".join(w[1] for w in lockers)
            if initial == need and unlockers:
                extra += f"; eligible at start, initial bit {bit} already {need}"
            rows.append({
                "record": record, "gate_type": gate_type, "bit_or_item": f"bit {bit}",
                "initial": initial, "set_by": clean(set_by),
                "evidence": clean(f"{head}; {extra}; confidence {confidence}; {blocker}"),
                "_confidence": confidence, "_blocker": bool(blocker),
            })
        else:
            code = e["event_second"]["delta"]
            need = "has" if partner == 0xFE else "lacks"
            gate_type = f"${partner:02X} leader {need} item"
            grants = granters.get(code, [])
            if grants:
                set_by = "; ".join(g[0] for g in grants)
                confidence = "high" if any(g[1] == "high" for g in grants) else "medium"
                blocker = ""
            elif code // 64 in SHOP_STOCK_CATS:
                set_by = f"shop purchase, category {code // 64} stock, no event or conversation granter found"
                confidence = "medium"
                blocker = "merchant stock table not enumerated, exact seller unknown"
            else:
                set_by = "unknown"
                confidence = "unknown"
                blocker = (f"unknown blocker: no conversation, script, entry or $D601E event "
                           f"granter for code {code} found, shop stock not enumerated")
            extra = "initial absent, world_reset_supplies clears item bitmaps apart from bit 0 of items and papers"
            if partner == 0xFF:
                extra += "; eligible while lacking, the granter ends eligibility"
            if takers.get(code):
                extra += "; takers: " + "; ".join(takers[code])
            rows.append({
                "record": record, "gate_type": gate_type, "bit_or_item": item_label(code),
                "initial": "absent", "set_by": clean(set_by),
                "evidence": clean(f"{head}; {extra}; confidence {confidence}; {blocker}"),
                "_confidence": confidence, "_blocker": bool(blocker),
            })

    rows.sort(key=lambda r: r["record"])
    fields = ["record", "gate_type", "bit_or_item", "initial", "set_by", "evidence"]
    with open(ROOT / "docs/dialogue-unlocks.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow({k: r[k] for k in fields})

    gates = Counter(r["gate_type"] for r in rows)
    conf = Counter(r["_confidence"] for r in rows)
    bits = sorted({r["bit_or_item"] for r in rows if r["bit_or_item"].startswith("bit ")},
                  key=lambda s: int(s.split()[1]))
    codes = sorted({r["bit_or_item"] for r in rows if r["bit_or_item"].startswith("code ")},
                   key=lambda s: int(s.split()[1]))
    unknown = [r for r in rows if r["_blocker"]]
    lines = [
        "# Dialogue unlock conditions",
        "",
        "Generated by tools/dialogue_unlocks.py. Every conversation entry whose",
        "partner or state byte is $FA to $FF, with the event bit or item code",
        "that gates it, the initial state, who sets or grants it, and evidence",
        "with confidence and any unknown blocker. Full map:",
        "docs/dialogue-unlocks.csv",
        "",
        f"Gated entries: {len(rows)}. " + ". ".join(f"{k}: {v}" for k, v in sorted(gates.items())) + ".",
        f"Distinct gated bits: {len(bits)} ({', '.join(bits)}).",
        f"Distinct gated item codes: {len(codes)}.",
        "Confidence: " + ", ".join(f"{k} {v}" for k, v in sorted(conf.items())) + ".",
        f"Rows with an unknown blocker: {len(unknown)}"
        + (f" (records {', '.join(str(r['record']) for r in unknown)})." if unknown else "."),
        "",
        "## Method",
        "",
        "Gate semantics from docs/logic-audit.md section 25.2: $FA bit group",
        "clear, $FB set, $FC bit group+161 clear, $FD set, $FE leader holds",
        "item code word+8 and $0FFF, $FF leader lacks it. The item code is the",
        "second command word, which corrects the first word reading in",
        "tools/dialogue_speakers.py. Setters join conversation dispatch types",
        "12, 13 and 5 (operand under 256 is the bit, 256 or more is operand",
        "minus 95), cutscene script op 11, shop actions, and $D601E event",
        "grants. Granters join conversation type 6 gives, the thespian entry",
        "grant, and $D601E kind 3 ground spawns, kind 4 and 5 template grants",
        "and kind 6 tile pickups. Initial bits come from the $D601E word 0 top",
        "bit via shop_merchant_scan, bits 161 to 183 start clear. Items start",
        "absent apart from bit 0 of the items and papers bitmaps.",
        "",
        "## Remaining blockers",
        "",
        "Kind 4 template grant trigger and kind 3 ground item pickup clearing",
        "are not pinned in the docs, so those rows carry medium confidence.",
        "Shop stock is not enumerated, so spell and goods codes with no event",
        "granter are labelled shop purchase at medium confidence, and any code",
        "with no granter at all keeps an explicit unknown blocker in the CSV.",
    ]
    (ROOT / "docs/dialogue-unlocks.md").write_text("\n".join(lines) + "\n")
    print(len(rows), dict(sorted(gates.items())), "bits", len(bits), "codes", len(codes),
          "confidence", dict(sorted(conf.items())), "blockers", len(unknown))


if __name__ == "__main__":
    main()
