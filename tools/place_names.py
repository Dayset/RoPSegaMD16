#!/usr/bin/env python3
"""Place names for numbered anchors, with candidates kept as candidates.

Sources are docs/npc-by-location.csv, docs/maps.md coordinates,
docs/dialogue-speakers.csv greeting and dialogue texts, and
tribute/assets/locations.json. Greeting msg text is a dest room type
candidate only, it does not name the anchor, see docs/npc-by-location.md.
Town region is the nearest guide city centre when within 35 map cells,
labelled candidate. Unknown anchors stay numbered. No long dashes.
"""
import csv
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Guide city centres, degrees times 10, docs/research/ringsofpower-co-uk-guides.md
# section 6, with exact anchors from docs/maps.md for Mind, Speed and Kaos.
CITIES = {
    "Blood": (150, 180), "Cathedral": (50, 80), "Celestial City": (260, 150),
    "Commerce": (150, 20), "Crystal": (180, 200), "Division": (170, 110),
    "Doggonia": (130, 150), "Kaos": (106, 80), "Magicnia": (310, 30),
    "Mesa": (240, 140), "Mind": (119, 114), "Necropolis": (310, 120),
    "Oxbridge": (250, 50), "Perfection": (40, 140), "Protection": (70, 20),
    "Richii": (210, 40), "Sparta": (110, 210), "Speed": (11, 81),
    "Sunrise": (30, 210), "Thieves Haven": (240, 180),
}

# anchor: place_name, building, town_region, evidence, confidence
NAMED = {
    30: ("Academy classroom", "Academy of Sorcery", "Mind", "known name in docs/npc-by-location.md, Thalmus and Roakus placements, Mind cluster key (116,113)", "high"),
    42: ("City of the Mind", "unknown building (candidate)", "Mind", "docs/maps.md coordinate 11'9 11'4 key (119,114) anchor 42", "high"),
    47: ("Mind large room (candidate)", "large room dest 155 (candidate)", "Mind (candidate)", "key (107,123) in Mind cluster, dest 155, Roakus, Larry and Mean Dean placements", "low"),
    49: ("Belmont Residence (candidate)", "Belmont Residence (candidate)", "Division (candidate)", "msg 71 greeting Keep out Belmont Residence, Rashiid placement, dest 29", "medium"),
    57: ("Division large room (candidate)", "large room dest 157 (candidate)", "Division (candidate)", "key (170,108), dest 157, Hack and Slash placements, msg 24 greeting is a room type candidate only", "low"),
    91: ("City of Speed", "unknown building (candidate)", "Speed", "docs/maps.md coordinate 1'1 8'1 key (11,81) anchor 91", "high"),
    100: ("Citadel room (candidate)", "Citadel type dest 61 (candidate)", "Speed (candidate)", "msg 33 Citadel greeting, Feather and Quill placements, nibbles 0 to 2", "low"),
    125: ("Kaos", "Conjurors Guild and Library type dest 88 (candidate)", "Kaos", "docs/maps.md Kaos 10'6 8'0 key (106,80) anchor 125, known name in docs/npc-by-location.md", "high"),
    136: ("Belmont Residence (candidate)", "Belmont Residence (candidate)", "Mind (candidate)", "msg 71 greeting Keep out Belmont Residence, Dry placement, dest 29", "medium"),
    137: ("Cathedral temple room (candidate)", "Great Cathedral type dest 77 (candidate)", "Perfection (candidate)", "msg 32 Great Cathedral greeting, Alexi placement, nibbles 3 to 5, key (36,139)", "low"),
    170: ("Belmont Residence (candidate)", "Belmont Residence (candidate)", "Celestial City (candidate)", "msg 71 greeting, two Rashiid placements by branch 1 and branch 2, dest 29, docs/cutscene-final-animation.md anchor 170", "medium"),
    195: ("Conjurors Guild and Library of Perfection", "large room dest 159", "Cathedral (candidate)", "docs/maps.md loc 195 Conjurors Guild and Library of Perfection, Ak Thul and Yoppa placements, nearest guide city is Cathedral, guide Perfection coordinate conflicts", "medium"),
    213: ("Tower of Kaos", "tower dest 66 (candidate)", "Cathedral (candidate)", "docs/maps.md Tower of Kaos anchor 213 key (77,106), msg 26 greeting", "medium"),
    214: ("Doggon palace (candidate)", "large room dest 153 (candidate)", "Doggonia (candidate)", "Doggon XXIV placement, dest 153, key (131,156) near Doggonia guide centre", "medium"),
    249: ("Fiver gate (candidate)", "unknown building (candidate)", "Commerce (candidate)", "Fiver placement, docs/cutscene-tutu.md anchor 249 key (152,19) dest 69", "medium"),
    255: ("Fen Ho room (candidate)", "large room dest 154 (candidate)", "Perfection (candidate)", "Fen Ho placement, dest 154, key (81,167)", "low"),
    267: ("Richii palace (candidate)", "large room dest 161 (candidate)", "Richii (candidate)", "Richileau IXX placement, dest 161, key (219,41) near Richii guide centre", "medium"),
    298: ("Oxbridge university room (candidate)", "large room dest 162 (candidate)", "Oxbridge (candidate)", "Aristotle placement, dest 162, key (254,54) near Oxbridge guide centre", "medium"),
    303: ("Belmont upper room (candidate)", "room dest 100 (candidate)", "Crystal (candidate)", "MR. Belmont placement at nibble 4, dest 100, key (204,117)", "medium"),
    308: ("Thieves Haven, Keef room (candidate)", "room dest 104 (candidate)", "Thieves Haven (candidate)", "Keef placement at nibble 1, docs/cutscene-yoppa-ring-of-will.md anchor 308, key (243,180) at Thieves Haven guide centre", "medium"),
    321: ("Belmont and Lenny room (candidate)", "large room dest 164 (candidate)", "Necropolis (candidate)", "MR. Belmont and Lenny placements, dest 164, key (307,181), msg 24 greeting is a room type candidate only", "medium"),
    322: ("Sparta large room (candidate)", "large room dest 166 (candidate)", "Sparta (candidate)", "dest 166, key (115,215) near Sparta guide centre, Nobody placements only", "low"),
    347: ("Mesa inn, 2nd floor", "inn dest 43", "Mesa", "known name in docs/npc-by-location.md, Woman template 398 nibble 4, key (241,143)", "high"),
    356: ("Belmont Residence (candidate)", "Belmont Residence (candidate)", "Mesa (candidate)", "msg 71 greeting, Rashiid placement by branch 2, dest 29", "medium"),
    357: ("Bile ring site, trap room (candidate)", "large room dest 172", "Necropolis (candidate)", "docs/maps.md traps loc 357 key (308,123) dest 172, docs/cutscene-final-animation.md ring holder site loc 357 Bile", "medium"),
    366: ("Belmont Residence (candidate)", "Belmont Residence (candidate)", "Necropolis (candidate)", "msg 71 greeting, Rashiid placement by branch 2, dest 29", "medium"),
    367: ("Magic B Us", "large room dest 169", "Magicnia (candidate)", "docs/maps.md Magic B Us 24'3 2'5 key (243,25) anchor 367, Lucius placement", "high"),
    390: ("Lunatic Asylum", "large room dest 171", "Necropolis (candidate)", "docs/maps.md Lunatic Asylum key (312,82) anchor 390 dest 171", "high"),
    391: ("Tutu tower", "tower dest 122 (candidate)", "Necropolis (candidate)", "docs/cutscene-tutu.md Tutu tower anchor 391, Tutu placements at nibbles 5 and 6", "medium"),
    392: ("Fount of Heaven interior", "large room dest 170", "Sunrise (candidate)", "known name in docs/npc-by-location.md, Darius placement, docs/maps.md loc 392 key (12,184)", "high"),
    393: ("Temple of Variation", "large room dest 158", "Magicnia (candidate)", "docs/maps.md Temple of Variation loc 393 key (330,62) dest 158 lava room, no placements", "high"),
    398: ("Enchanters Guild (candidate)", "room dest 132 (candidate)", "Richii (candidate)", "unique msg 5 greeting An Enchanters Guild, four Man placements, key (185,40), no building door tile at anchor cell", "medium"),
    399: ("New Sparta (candidate)", "room dest 39 (candidate)", "Magicnia (candidate)", "msg 73 greeting New Sparta, Nobody placement, key (301,54)", "medium"),
    401: ("Citadel of Nexus", "large room dest 174", "Sunrise (candidate)", "docs/maps.md Citadel of Nexus loc 401 key (7,192) dest 174 sensor room, msg 33 greeting, no placements", "high"),
    403: ("Thought ring site, Citadel room (candidate)", "room dest 139 (candidate)", "Celestial City (candidate)", "docs/cutscene-final-animation.md ring holder site loc 403 Thought, Guardian placements nibbles 1 to 3, msg 33 greeting", "medium"),
    405: ("Chamber of Perfection (candidate)", "room dest 131 (candidate)", "unknown region", "docs/cutscene-final-animation.md loc 405 Perfctin Chamber of Perfection, Fezzik placement nibble 2, docs/cutscene-fezzik.md trap room anchor 405", "medium"),
    409: ("New Sparta (candidate)", "room dest 39 (candidate)", "Speed (candidate)", "msg 73 greeting New Sparta, no placements, key (38,88), same dest 39 as anchor 399", "low"),
    451: ("Belmont Residence (candidate)", "Belmont Residence (candidate)", "Commerce (candidate)", "msg 71 greeting, Rashiid placement by branch 2, dest 29", "medium"),
}

BUILDING_BY_MSG = {
    5: "Enchanters Guild type (candidate)", 14: "dark cave type (candidate)",
    15: "inn or waterfall cave type (candidate)", 16: "lighthouse type (candidate)",
    18: "civic government type (candidate)", 19: "jungle temple type (candidate)",
    24: "Necromantic Academy type (candidate)",
    25: "Conjurors Guild and Library type (candidate)",
    26: "Tower of Kaos type (candidate)", 27: "temple type (candidate)",
    28: "Drunken Dragon tavern type (candidate)", 29: "Lobotomy Club type (candidate)",
    30: "Mines of Misery type (candidate)", 31: "restaurant type (candidate)",
    32: "Great Cathedral type (candidate)", 33: "Citadel type (candidate)",
    71: "Belmont Residence type (candidate)", 73: "New Sparta type (candidate)",
    83: "signpost type (candidate)", 85: "signpost type (candidate)",
    86: "signpost type (candidate)", 89: "signpost type (candidate)",
}


def main():
    locations = json.loads((ROOT / "tribute/assets/locations.json").read_text())["locations"]
    npc = list(csv.DictReader(open(ROOT / "docs/npc-by-location.csv")))
    dialogue = list(csv.DictReader(open(ROOT / "docs/dialogue-speakers.csv")))
    greetings = {int(r["record"]): r["text"].strip().replace("--", ",") for r in dialogue if int(r["record"]) < 96}
    by_anchor = defaultdict(list)
    for row in npc:
        by_anchor[int(row["anchor"])].append(row)

    rows = []
    for loc in locations:
        anchor = loc["record"]
        placements = by_anchor.get(anchor, [])
        names = sorted({r["name"] for r in placements if r["name"] not in ("Man", "Woman", "Nobody")})
        greeting = greetings.get(loc["raw_b5"], "")
        if anchor in NAMED:
            place, building, town, evidence, confidence = NAMED[anchor]
            evidence = f"{evidence}; key ({loc['key_x']},{loc['key_y']}) dest {loc['dest']} msg {loc['raw_b5']} greeting: {greeting}"
        elif loc["key_x"] == 999:
            place = f"anchor {anchor} (unknown)"
            building = BUILDING_BY_MSG.get(loc["raw_b5"], "unknown building (candidate)")
            town = "unknown region"
            evidence = f"placeholder key (999,999) dest {loc['dest']} msg {loc['raw_b5']} greeting: {greeting}; {len(placements)} placement rows, names {','.join(names) or 'none'}; blocker: no map cell, name cannot be pinned from greeting"
            confidence = "blocker"
        else:
            dist, city = min((math.hypot(loc["key_x"] - x, loc["key_y"] - y), name) for name, (x, y) in CITIES.items())
            place = f"anchor {anchor} (unknown)"
            building = BUILDING_BY_MSG.get(loc["raw_b5"], "unknown building (candidate)")
            if dist <= 35:
                town = f"{city} (candidate)"
                confidence = "low"
            else:
                town = "unknown region"
                confidence = "blocker"
            evidence = (
                f"key ({loc['key_x']},{loc['key_y']}) dest {loc['dest']} chunk {loc['chunk']} msg {loc['raw_b5']} greeting: {greeting}; "
                f"{len(placements)} placement rows, named NPCs {','.join(names) or 'none'}; "
                f"nearest guide city {city} at {dist:.0f} cells; candidate only, greeting does not name the anchor"
            )
            if confidence == "blocker":
                evidence += "; blocker: no named source and no guide city within 35 cells"
        rows.append({
            "anchor": anchor, "location": loc["dest"], "place_name": place,
            "building": building, "town_region": town, "evidence": evidence,
            "confidence": confidence,
        })

    out = ROOT / "docs/place-names.csv"
    with open(out, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["anchor", "location", "place_name", "building", "town_region", "evidence", "confidence"])
        writer.writeheader()
        writer.writerows(rows)
    counts = Counter(r["confidence"] for r in rows)
    named = sum(1 for r in rows if "(unknown)" not in r["place_name"])
    print(f"anchors {len(rows)} named_or_candidate {named} unknown {len(rows) - named} confidence {dict(counts)}")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
