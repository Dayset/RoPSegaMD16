#!/usr/bin/env python3
"""Dialogue speaker and condition map. Entry i at $D3102 selects text
record i + 96. Fields: topic, identity, group, partner/state,
attitude range, command words. Identity is spawn-table index up to 201, template index above.
Live probe docs/dialogue-dispatch-probe.json captures Academy char
identities 94 and 101 to 105, matching spawn records. A generic spawn
identity that appears as a level variant in the spawn_list of named
placements resolves to that single named candidate, or to a candidate
list at lower confidence when several named placements match. Self
identification in the line is checked on every row and overrides a
table or candidate label, for example Quill at record 247."""
import ast, csv, json, re
from collections import Counter, defaultdict
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
GENERIC = {"Man", "Woman", "Nobody", "Buc"}
TOPICS = {8:"Bribe",9:"TALK Show",10:"first selection greeting",12:"repeat selection greeting",22:"TALK Job",23:"TALK Class",24:"TALK City",25:"TALK Quest",47:"ANSWER Yes",48:"ANSWER No",50:"conversation chain or leave dispatch",51:"generic fallback dispatch"}
MANUAL = {i:("Thalmus","named","high","Academy cutscene, speaker picture $24") for i in range(221,227)}
MANUAL.update({i:("Quill","named","high","self identification at record 247, same identity 114 conversation chain 247 to 253") for i in range(247,254)})
MANUAL.update({1140:("Thalmus","named","high","signed note, Master Thalmus lecture hall"),244:("Lenny","named","high","jail rescue, line self names Lenny"),245:("narrator/system","system","high","stage direction"),664:("Lenny","named","high","treasury favour, saved old Lenny's life")})
SELF_ID = re.compile(r"\b(?:I am|I'm|my name is|this is) ([A-Z][a-z]+(?: [A-Z][a-z]+)?)\b")
ROLE = [("merchant",re.compile(r"\b(I sell|we sell|for sale|buy from|trade goods)\b",re.I)),("priest",re.compile(r"\b(confess|confessional|forgiven|blessing|temple|cathedral|priest)\b",re.I)),("guard",re.compile(r"\b(Halt!|who goes there|jail|prisoner|guard)\b",re.I))]
SYSTEM = re.compile(r"^(An |A |The |You |YOU |<|\[)",re.I)
def rendered(p):
    for line in p.read_text(errors="replace").splitlines():
        if line.startswith("# rendered:"):
            # The rendered field is a Python string literal. Parse it
            # exactly; stripping quote characters damages lines that
            # contain escaped apostrophes or a leading quote.
            value=ast.literal_eval(line.split(":",1)[1].strip())
            if not isinstance(value,str): raise ValueError(f"{p}: rendered field is not a string literal")
            return value
    return ""
def s8(v): return v-256 if v>=128 else v
def command(w):
    cls,op=w>>12,w&0xFFF
    return {0:f"chain to conversation entry {op}, text {op+96}",1:f"attitude +{op}",11:f"attitude -{op}",3:f"subdispatch operand {op}",6:f"item or grant operand {op}",12:f"event operand {op}",13:f"event operand {op}"}.get(cls,"no-op" if w==0xF000 else f"command class {cls} operand {op}")
def portraits():
    found={}; pat=re.compile(r"texts? (\d+)(?:\s*[-]\s*(\d+))?[^.\n]{0,80}?picture `\$([0-9A-Fa-f]{2})`")
    for p in (ROOT/"docs").glob("cutscene*.md"):
        for m in pat.finditer(p.read_text(errors="replace")):
            lo,hi=int(m.group(1)),int(m.group(2) or m.group(1))
            for rec in range(lo,min(hi,lo+20)+1): found.setdefault(rec,"$"+m.group(3).upper())
    return found
def main():
    conv=json.loads((ROOT/"tribute/assets/conversations.json").read_text())["records"]
    npc=list(csv.DictReader(open(ROOT/"docs/npc-by-location.csv")))
    ent=json.loads((ROOT/"tribute/assets/entities.json").read_text())
    spawn_name={x["index"]:x["name"] for x in ent["spawns"]}
    spawn_pic={x["index"]:"$"+x["raw"][4:6].upper() for x in ent["spawns"]}
    tmpl_name={x["index"]:x["spawn_name"] for x in ent["templates"]}
    by_tmpl,by_spawn,greet=defaultdict(list),defaultdict(list),defaultdict(list)
    for r in npc:
        by_tmpl[int(r["tmpl"])].append(r); greet[int(r["msg"])].append(int(r["anchor"]))
        for s in r["spawn_list"].split(";"):
            if int(s): by_spawn[int(s)].append(r)
    pics=portraits(); rows=[]
    for path in sorted((ROOT/"assets/text").glob("rec_*.txt")):
        rec=int(path.stem.split("_")[1]); text=rendered(path)
        speaker,sclass,conf="unresolved speaker","unresolved","unknown"
        trigger,location,template,topic="direct record dispatch, caller not pinned","not pinned","not pinned","none"
        conditions,evidence="caller state not pinned","no conversation entry for this record bank"
        if 96<=rec<=1100:
            e=conv[rec-96]; tid=e["kind"]; topic=f"{tid}: {TOPICS.get(tid,'topic dispatch')}"
            trigger="talk or conversation dispatch through shop_record_score $0331A4"
            raw=e["raw_w1"]; current=raw>=0x800; ident=raw-0x800 if current else raw
            group,partner=e["raw_w2"]>>8,e["raw_w2"]&0xFF
            cond=[f"current conversation NPC identity {ident}" if current else f"target identity {ident}" if ident else "any target identity"]
            if group: cond.append(f"dialogue group {group}")
            if partner>=0xFA:
                cond.append({0xFA:f"event flag bit {group} clear",0xFB:f"event flag bit {group} set",0xFC:f"event flag bit {group+0xA1} clear",0xFD:f"event flag bit {group+0xA1} set",0xFE:f"leader has item or code {e['event_second']['word']&0xFFF}",0xFF:f"leader lacks item or code {e['event_second']['word']&0xFFF}"}[partner])
            elif partner: cond.append(f"partner key {partner}")
            cond.append("attitude any" if (e["raw_w3"]&0xFF)==0x6F else f"attitude {s8(e['raw_w3']&0xFF)} to {s8(e['raw_w3']>>8)}")
            cond += ["first command "+command(e["event_first"]["word"]),"second command "+command(e["event_second"]["word"])]
            conditions="; ".join(cond)
            if ident:
                cand=by_spawn.get(ident,[]) if ident<=201 else by_tmpl.get(ident,[])
                name=spawn_name.get(ident) if ident<=201 else tmpl_name.get(ident)
                template="; ".join(f"anchor {r['anchor']} tmpl {r['tmpl']} {r['name']} spawn {r['spawn_list']} gate {r['kind0_event'] or 'none'} time {r['time_gate']}" for r in cand[:8]) or f"identity {ident}, no placed NPC candidate"
                if len(cand)>8: template+=f"; plus {len(cand)-8} more placements"
                location="anchors "+",".join(sorted({r["anchor"] for r in cand},key=int)[:12]) if cand else "placement not in npc-by-location table"
                if name and name not in GENERIC: speaker,sclass,conf,evidence=name,"named","high",f"identity {ident} spawn-table name, live probe identity semantics"
                elif name:
                    named_candidates=sorted({r["name"] for r in cand if r["name"] not in GENERIC})
                    generic_placements=sum(1 for r in cand if r["name"] in GENERIC)
                    if len(named_candidates)==1:
                        speaker,sclass,conf=named_candidates[0],"named","medium"
                        evidence=f"identity {ident} generic {name} level variant in spawn_list of named placement {named_candidates[0]}, {len(cand)} placement(s) match, {generic_placements} of them generic"
                    elif named_candidates:
                        speaker,sclass,conf="candidate speakers: "+", ".join(named_candidates),"named","low"
                        evidence=f"identity {ident} generic {name} level variant in spawn_list of named placements {', '.join(named_candidates)}, {len(cand)} placement(s) match, {generic_placements} of them generic, speaker not pinned to one candidate"
                    else: speaker,sclass,conf,evidence=f"generic {name} NPC identity {ident}","role","high",f"identity {ident} spawn-table generic name, placement anchors pin instances"
                else: speaker,sclass,conf,evidence="unresolved NPC identity "+str(ident),"unresolved","low","identity outside spawn and template tables"
            else:
                template,location="generic talked NPC, identity key 0","wherever the talked NPC stands"
                speaker={2:"guard or jailer group 2",20:"priest or donation group 20",23:"town authority group 23"}.get(group,"generic talked NPC")
                sclass,conf,evidence="role","medium","conversation identity key 0, topic and group select the line"
            evidence+=f"; conversation entry {rec-96} topic {tid} identity raw ${raw:04X} group {group} partner/state ${partner:02X}"
        elif rec<96:
            anchors=greet.get(rec,[])
            if anchors:
                speaker,sclass,conf="narrator/system","system","high"
                trigger,template="location entry greeting, npc_location_greet $026076","location greeting record, no NPC"
                location="anchors "+",".join(map(str,sorted(set(anchors))[:20]))+(f" plus {len(anchors)-20} more" if len(anchors)>20 else "")
                conditions,evidence="enter location, location mode 2, leader greeting byte $FF","anchor msg byte in docs/npc-by-location.csv"
            else:
                speaker,sclass,conf="narrator/system","system","low"
                trigger="system, location, sign, menu or direct dispatch"
                conditions,evidence="caller state not pinned in static tables","record bank 0 to 95, descriptive or system text"
        else:
            speaker,sclass,conf="narrator/system or document","system","medium"
            trigger="direct record fetch, item, note, sign, save or system dispatch"
            location="wherever the direct caller runs"
            template="direct record, no NPC conversation entry"
            conditions,evidence="caller state selects this fixed record","record bank 1101 to 1183, descriptive, document or system text pattern"
        if rec in MANUAL: speaker,sclass,conf,evidence=MANUAL[rec]
        # Self identification is checked on every row, not only on
        # unresolved rows: record 247 resolves by spawn_list candidate
        # to Darius, but the line itself says "I am Quill".
        if (m:=SELF_ID.search(text)):
            if m.group(1)==speaker: evidence+="; self identification in line corroborates speaker"
            elif rec in MANUAL: evidence+=f"; self identification in line names {m.group(1)}, manual label kept"
            else:
                evidence=f"self identification in line names {m.group(1)}, supersedes table label {speaker}; "+evidence
                speaker,sclass,conf=m.group(1),"named","high"
        elif speaker.startswith("generic"):
            for role,pat in ROLE:
                if pat.search(text): speaker=f"generic {role}"; evidence+=f"; role keywords suggest {role}"; break
        if sclass=="unresolved" and SYSTEM.search(text) and not re.search(r"\b(I|my|me)\b",text):
            speaker,sclass,conf="narrator/system","system","low"; evidence+="; descriptive or system pattern"
        rows.append({"record":rec,"speaker":speaker,"speaker_class":sclass,"confidence":conf,"trigger":trigger,"location":location,"npc_template":template,"topic":topic,"conditions":conditions,"portrait":pics.get(rec,spawn_pic.get(conv[rec-96]["raw_w1"]-0x800 if 96<=rec<=1100 and conv[rec-96]["raw_w1"]>=0x800 else conv[rec-96]["raw_w1"] if 96<=rec<=1100 else -1,"not pinned")),"evidence":evidence,"text":text})
    with open(ROOT/"docs/dialogue-speakers.csv","w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    classes=Counter(r["speaker_class"] for r in rows)
    complete=sum(all(r[k] and "not pinned" not in r[k] for k in ("speaker","trigger","location","topic","conditions")) for r in rows)
    lines=["# Dialogue speaker and condition map","","Generated by tools/dialogue_speakers.py. Every record has a speaker","or explicit unresolved speaker class, trigger, location candidates,","topic, state conditions, portrait and evidence. Named speakers are","resolved by spawn identity. A generic spawn identity used as a level","variant in the spawn_list of named placements resolves to the single","named candidate at medium confidence, or to a candidate list at low","confidence when several named placements match. Self identification","in the line is checked on every row and overrides a candidate label.","Rendered text is parsed as an exact string literal.","",f"Records: {len(rows)}. Named: {classes['named']}. Role: {classes['role']}.",f"System: {classes['system']}. Unresolved: {classes['unresolved']}.",f"Conditions labelled for all {len(rows)} records. Fully pinned speaker,",f"trigger, location, topic and conditions: {complete}.","","## Method","","Conversation entry i at $D3102 selects text record i + 96. Topic is","word+0, identity key word+2, dialogue group byte+4, partner or state","condition byte+5, attitude range byte+7 to byte+6, command words","word+10 first and word+8 second. Identity candidates join to","docs/npc-by-location.csv by spawn record. Identity up to 201 is","spawn-table index, above 201 template index. Live probe captured","Academy identities 94 and 101 to 105 in char +0x02. Portraits from spawn record byte +2 and cutscene docs.","","## Remaining blockers","","Generic spawn names with no named spawn_list candidate remain role","labels with placement anchors. Candidate list rows are not pinned to","one named placement, and single candidate rows can also match generic","placements, as their evidence column states.","Direct bank records are system or document text unless signed.","Exact caller for each direct record remains a code trace task.","","Full map: docs/dialogue-speakers.csv"]
    (ROOT/"docs/dialogue-speakers.md").write_text("\n".join(lines)+"\n")
    print(len(rows),dict(classes),"complete",complete)
if __name__=="__main__": main()
