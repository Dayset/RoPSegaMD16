#!/usr/bin/env python3
"""NPC appearance data, keyed by spawn record and its templates.

Data only. No 3D modelling and no invented clothing descriptions.

Proven inputs:
- tribute/assets/entities.json: 202 spawn records at $CECF0, 462
  placement templates at $CF1AC, 396 names at $CD430. Spawn raw is
  name_idx word, portrait byte +2, byte +3, rank byte +4, level
  byte +5. Portrait byte is the speaker picture byte, checked in
  cutscene docs, for example Thalmus $24 and Buc $17.
- tribute/assets/gfx/manifest.json plus sprite palette JSON: the
  $B86AE table has 90 records, each 32 byte palette plus 36 tiles,
  48x48 px. A portrait byte under 90 names that sprite record.
- docs/npc-by-location.csv: template placements and anchors.
- tribute/assets/conversations.json and docs/dialogue-speakers.csv:
  conversation identity up to 201 is a spawn id, above 201 is a
  template id. Text record is conversation record + 96.

Interpretation is kept in its own column. Clothing shape, hair,
face and in-world body figure are not labelled in the text tables,
so they stay unknown with the blocker named, even when the exact
portrait record and its exact palette are known.
"""
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CREATURE_NAMES = {"Wyvern"}
GENERIC = {"Man", "Woman", "Nobody"}


def colour_name(rgb):
    r, g, b = rgb
    if max(rgb) < 40:
        return "black"
    if min(rgb) > 200:
        return "white"
    if max(rgb) - min(rgb) < 45:
        return "grey"
    if r > 150 and g > 120 and b < 90:
        return "yellow"
    if r > 150 and g > 70 and b < 70:
        return "orange"
    if r >= g and r >= b:
        return "red" if g < 90 else "brown"
    if g >= r and g >= b:
        return "green"
    return "blue" if r < 110 else "purple"


def md_rgb(word):
    # Corrected order from docs/graphics.md: r bits 1-3, g 5-7, b 9-11.
    return [((word >> 1) & 7) * 255 // 7,
            ((word >> 5) & 7) * 255 // 7,
            ((word >> 9) & 7) * 255 // 7]


def main():
    ent = json.loads((ROOT / "tribute/assets/entities.json").read_text())
    names = {x["index"]: x for x in ent["names"]}
    templates = ent["templates"]
    spawns = ent["spawns"]
    figures = json.loads((ROOT / "tribute/assets/figures.json").read_text())
    manifest = json.loads(
        (ROOT / "tribute/assets/gfx/manifest.json").read_text())
    sprite_pal = {}
    for rec in manifest["records"]:
        if rec.get("table") != "B86AE":
            continue
        path = ROOT / "tribute/assets/gfx" / rec["palette"]
        if path.exists():
            sprite_pal[rec["index"]] = json.loads(
                path.read_text())["palette_words"]

    tmpl_by_spawn = defaultdict(list)
    for tmpl in templates:
        for spawn_id in tmpl["spawn_list"]:
            if spawn_id:
                tmpl_by_spawn[spawn_id].append(tmpl["index"])

    anchors_by_spawn = defaultdict(set)
    with open(ROOT / "docs/npc-by-location.csv", newline="") as f:
        for row in csv.DictReader(f):
            for spawn_id in row["spawn_list"].split(";"):
                if int(spawn_id):
                    anchors_by_spawn[int(spawn_id)].add(int(row["anchor"]))

    dialogue_by_spawn = defaultdict(set)
    conv = json.loads(
        (ROOT / "tribute/assets/conversations.json").read_text())["records"]
    tmpl_spawn_list = {t["index"]: t["spawn_list"] for t in templates}
    for entry in conv:
        raw = entry["raw_w1"]
        ident = raw - 0x800 if raw >= 0x800 else raw
        text_record = entry["record"] + 96
        if 1 <= ident <= 201:
            dialogue_by_spawn[ident].add(text_record)
        elif ident > 201 and ident in tmpl_spawn_list:
            for spawn_id in tmpl_spawn_list[ident]:
                if spawn_id:
                    dialogue_by_spawn[spawn_id].add(text_record)

    rows = []
    for spawn in spawns:
        spawn_id = spawn["index"]
        raw = bytes.fromhex(spawn["raw"])
        name = spawn["name"]
        name_rec = names.get(spawn["name_idx"], {})
        portrait = raw[2]
        byte3, rank, level = raw[3], raw[4], raw[5]
        has_sprite = spawn_id != 0 and portrait in sprite_pal
        words = sprite_pal.get(portrait, [])
        rgbs = [md_rgb(w) for w in words]
        colour_words = []
        for rgb in rgbs:
            label = colour_name(rgb)
            if label not in colour_words:
                colour_words.append(label)
        if name == "Man":
            body = "man"
            body_evidence = "spawn name is Man"
        elif name == "Woman":
            body = "woman"
            body_evidence = "spawn name is Woman"
        elif name in CREATURE_NAMES:
            body = "creature"
            body_evidence = "spawn name is a creature name"
        else:
            body = "unknown"
            body_evidence = "no sex or species field in spawn record"
        tmpl_ids = sorted(set(tmpl_by_spawn.get(spawn_id, [])))
        anchors = sorted(anchors_by_spawn.get(spawn_id, []))
        dialogue = sorted(dialogue_by_spawn.get(spawn_id, []))
        proven = (
            f"spawn {spawn_id} raw {spawn['raw']}; name_idx "
            f"{spawn['name_idx']} category {name_rec.get('category', '')}; "
            f"portrait byte +2 ${portrait:02X}; byte +3 {byte3}; "
            f"rank byte +4 {rank}; level byte +5 {level}; "
            f"{len(tmpl_ids)} templates; {len(anchors)} anchors; "
            f"{len(dialogue)} dialogue records")
        if has_sprite:
            proven += (f"; $B86AE record {portrait} is 48x48 px, "
                       "36 tiles, embedded 16 colour palette")
        interpretation = (
            "named NPC, likely humanoid, sex not proven"
            if name not in GENERIC and body == "unknown"
            else "generic role label" if name in GENERIC
            else "body class from name only")
        if has_sprite:
            interpretation += (
                "; palette colour words are nearest basic colour "
                "names for the exact palette RGB values, not a "
                "clothing description")
        blocker = (
            "clothing shape, hair, face and in-world body figure "
            "are not labelled in entities, figures, graphics docs "
            "or sprite palette tables; rendered sprite record "
            "must be inspected or the draw path traced to label them")
        if not has_sprite:
            blocker += ("; portrait byte has no $B86AE palette record "
                        "in the exported manifest")
        if body == "unknown":
            blocker += "; man, woman or creature is not proven"
        confidence = "high for id, name, portrait and palette; "
        confidence += "high for body class" if body != "unknown" \
            else "unknown for body class"
        confidence += "; unknown for clothing and visual traits"
        rows.append({
            "spawn_id": spawn_id,
            "template_ids": ";".join(map(str, tmpl_ids)),
            "template_count": len(tmpl_ids),
            "name": name,
            "name_idx": spawn["name_idx"],
            "name_category": name_rec.get("category", ""),
            "sprite_figure_id": portrait if has_sprite else "unknown",
            "portrait_id": portrait,
            "portrait_hex": f"${portrait:02X}",
            "spawn_byte3": byte3,
            "rank_byte4": rank,
            "level_byte5": level,
            "raw_spawn": spawn["raw"],
            "body_class": body,
            "body_class_evidence": body_evidence,
            "clothing": "unknown",
            "colours_palette_words": ";".join(f"${w:04X}" for w in words),
            "colours_palette_rgb": ";".join(
                "#%02X%02X%02X" % tuple(rgb) for rgb in rgbs),
            "colours_basic_names": ";".join(colour_words),
            "visual_traits": (
                "48x48 portrait sprite record; face, hair and "
                "clothing traits unknown" if has_sprite else "unknown"),
            "dialogue_records": ";".join(map(str, dialogue)),
            "dialogue_count": len(dialogue),
            "placement_anchors": ";".join(map(str, anchors)),
            "anchor_count": len(anchors),
            "proven": proven,
            "interpretation": interpretation,
            "unknown_blocker": blocker,
            "evidence_confidence": confidence,
        })

    out = ROOT / "docs/npc-appearance.csv"
    with open(out, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    body_counts = Counter(r["body_class"] for r in rows)
    print(f"rows {len(rows)} spawns {len(spawns)} templates {len(templates)}")
    print(f"figure pose templates {len(figures['templates'])}")
    print(f"body {dict(body_counts)}")
    print("with sprite palette",
          sum(r["sprite_figure_id"] != "unknown" for r in rows))
    print("distinct portraits", len({r['portrait_id'] for r in rows}))
    print("used in templates", sum(r["template_count"] > 0 for r in rows))
    print("with dialogue", sum(r["dialogue_count"] > 0 for r in rows))
    print("dialogue links", sum(r["dialogue_count"] for r in rows))
    print("clothing known", sum(r["clothing"] != "unknown" for r in rows))


if __name__ == "__main__":
    main()
