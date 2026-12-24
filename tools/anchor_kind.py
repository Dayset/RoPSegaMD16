#!/usr/bin/env python3
"""Classify placement anchors whose map cell has no building door tile.

Door tiles are the overworld cells with terrain type 12 to 16 in
tribute/assets/terrain.json. Those tile types occur almost only at
anchor keys in tribute/assets/locations.json, which is the check used
here. Anchors are taken from docs/npc-by-location.csv placement rows,
branch 1 and branch 2. Kinds are outdoor, upper/subroom, unreachable.
No long dashes are written.
"""
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOOR_TYPES = {12, 13, 14, 15, 16}


def load_chunks():
    chunks = []
    for n in range(252):
        path = ROOT / "tribute/assets/gfx/chunks" / f"chunk_rec{n:03d}.json"
        chunks.append([e["tile"] for e in json.loads(path.read_text())["entries"]])
    return chunks


def main():
    locations = json.loads((ROOT / "tribute/assets/locations.json").read_text())["locations"]
    terrain = json.loads((ROOT / "tribute/assets/terrain.json").read_text())
    props = {p["tile"]: p for p in terrain["props"]}
    chunks = load_chunks()
    npc = list(csv.DictReader(open(ROOT / "docs/npc-by-location.csv")))

    def cell_tile(x, y):
        if not (0 <= x < 352 and 0 <= y < 224):
            return None
        return chunks[(y // 32) * 11 + (x // 32)][(y % 32) * 32 + (x % 32)]

    def is_door(anchor):
        loc = locations[anchor]
        tile = cell_tile(loc["key_x"], loc["key_y"])
        return tile is not None and props[tile & 511]["terrain_type"] in DOOR_TYPES

    by_anchor = defaultdict(list)
    template_anchor = {}
    for row in npc:
        by_anchor[int(row["anchor"])].append(row)
        if row["branch"] == "1":
            template_anchor[int(row["tmpl"])] = int(row["anchor"])

    hosts = defaultdict(set)
    for row in npc:
        if row["branch"] == "2":
            hosts[template_anchor[int(row["tmpl"])]].add(int(row["anchor"]))

    same_dest = defaultdict(list)
    for loc in locations:
        same_dest[loc["dest"]].append(loc["record"])

    rows = []
    for anchor in sorted(by_anchor):
        if is_door(anchor):
            continue
        loc = locations[anchor]
        placements = by_anchor[anchor]
        tile = cell_tile(loc["key_x"], loc["key_y"])
        tile_text = "no map cell" if tile is None else f"tile {tile & 511} type {props[tile & 511]['terrain_type']}"
        nibbles = sorted({r["nibble"] for r in placements}, key=int)
        names = sorted({r["name"] for r in placements})
        dest_doors = sum(1 for t in chunks[loc["chunk"]] if (t & 511) in (282, 283))
        branch1 = [r for r in placements if r["branch"] == "1"]
        evidence = [
            f"key ({loc['key_x']},{loc['key_y']}) {tile_text}, not door type 12 to 16",
            f"dest {loc['dest']} chunk {loc['chunk']} msg {loc['raw_b5']}",
            f"{len(placements)} placement rows, nibbles {','.join(nibbles)}, names {','.join(names)}",
            f"dest chunk door tiles 282/283 count {dest_doors}",
        ]
        parent = ""
        if loc["key_x"] == 999:
            kind = "unreachable"
            host_list = sorted(hosts.get(anchor, []))
            parent = ";".join(str(h) for h in host_list)
            evidence.append("placeholder key (999,999), unreachable as a location in normal play, docs/npc-by-location.md")
            if host_list:
                evidence.append(f"templates spawn by branch 2 at host anchors {','.join(str(h) for h in host_list)}")
            elif anchor in (2, 4):
                evidence.append("world_tick random pool anchor, templates spawn by pool, not by entry")
            else:
                evidence.append("no branch 2 host anchor in docs/npc-by-location.csv")
        elif not branch1:
            kind = "upper/subroom"
            parents = [a for a in same_dest[loc["dest"]] if a != anchor and any(r["branch"] == "1" for r in by_anchor.get(a, []))]
            parent = str(parents[0]) if parents else ""
            evidence.append(f"branch 2 only at this anchor, same dest {loc['dest']} as branch 1 anchor {parent or 'none'}")
            evidence.append("shared room stack, not a separate building door")
        elif any(n != "3" for n in nibbles) or dest_doors:
            kind = "upper/subroom"
            if "3" in nibbles:
                parent = str(anchor)
                evidence.append("same anchor also has nibble 3 placements, so this is a floor or subroom of the same anchor")
            else:
                evidence.append(f"only non-3 nibble placements, dest {loc['dest']} is reached as a floor or subroom, door graph room {loc['dest'] - 1} or {loc['dest'] + 1}")
        else:
            kind = "outdoor"
            evidence.append("real map key, nibble 3 placements, no dest chunk door tile, entry cell is not a building door")
        rows.append({
            "anchor": anchor,
            "kind": kind,
            "map_col": loc["key_x"],
            "map_row": loc["key_y"],
            "parent_anchor": parent,
            "evidence": "; ".join(evidence),
        })

    out = ROOT / "docs/anchor-kind.csv"
    with open(out, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["anchor", "kind", "map_col", "map_row", "parent_anchor", "evidence"])
        writer.writeheader()
        writer.writerows(rows)
    counts = Counter(r["kind"] for r in rows)
    placement_rows = sum(len(by_anchor[r["anchor"]]) for r in rows)
    print(f"anchors {len(rows)} placement_rows {placement_rows} kinds {dict(counts)}")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
