#!/usr/bin/env python3
"""Dialogue speaker and condition map. Entry i at $D3102 selects text
record i + 96. Fields: topic, identity, group, partner/state,
attitude range, command words. Identity joins NPC candidates by
template and spawn record; ambiguity stays unresolved."""
import csv, json, re
from collections import Counter, defaultdict
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
GENERIC = {"Man", "Woman", "Nobody", "Buc"}
TOPICS = {8:"Bribe",9:"TALK Show",10:"first selection greeting",12:"repeat selection greeting",22:"TALK Job",23:"TALK Class",24:"TALK City",25:"TALK Quest",47:"ANSWER Yes",48:"ANSWER No",50:"conversation chain or leave dispatch",51:"generic fallback dispatch"}
MANUAL = {i:("Thalmus","named","high","Academy cutscene, speaker picture $24") for i in range(221,227)}
MANUAL.update({244:("Lenny","named","high","jail rescue, line self names Lenny"),245:("narrator/system","system","high","stage direction"),664:("Lenny","named","high","treasury favour, saved old Lenny's life")})
SELF_ID = re.compile(r"\b(?:I am|I'm|my name is|this is) ([A-Z][a-z]+(?: [A-Z][a-z]+)?)\b")
ROLE = [("merchant",re.compile(r"\b(I sell|we sell|for sale|buy from|trade goods)\b",re.I)),("priest",re.compile(r"\b(confess|confessional|forgiven|blessing|temple|cathedral|priest)\b",re.I)),("guard",re.compile(r"\b(Halt!|who goes there|jail|prisoner|guard)\b",re.I))]
SYSTEM = re.compile(r"^(An |A |The |You |YOU |<|\[)",re.I)
def rendered(p):
    for line in p.read_text(errors="replace").splitlines():
        if line.startswith("# rendered:"): return line.split(":",1)[1].strip().strip("'\"")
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
                cond.append({0xFA:f"event flag bit {group} clear",0xFB:f"event flag bit {group} set",0xFC:f"event flag bit {group+0xA1} clear",0xFD:f"event flag bit {group+0xA1} set",0xFE:f"leader has item or code {e['event_first']['word']&0xFFF}",0xFF:f"leader lacks item or code {e['event_first']['word']&0xFFF}"}[partner])
            elif partner: cond.append(f"partner key {partner}")
            cond.append("attitude any" if (e["raw_w3"]&0xFF)==0x6F else f"attitude {s8(e['raw_w3']&0xFF)} to {s8(e['raw_w3']>>8)}")
            cond += ["first command "+command(e["event_first"]["word"]),"second command "+command(e["event_second"]["word"])]
            conditions="; ".join(cond)
            if ident:
                spawn_c,tmpl_c=by_spawn.get(ident,[]),by_tmpl.get(ident,[])
                cand=spawn_c+[r for r in tmpl_c if r not in spawn_c]
                names=[]
                for r in cand:
                    if r["name"] not in names: names.append(r["name"])
                template="; ".join(f"anchor {r['anchor']} tmpl {r['tmpl']} {r['name']} spawn {r['spawn_list']} gate {r['kind0_event'] or 'none'} time {r['time_gate']}" for r in cand[:8]) or f"identity {ident}, no NPC candidate"
                if len(cand)>8: template+=f"; plus {len(cand)-8} more candidates"
                location="anchors "+",".join(sorted({r["anchor"] for r in cand},key=int)[:12])
                sn={r["name"] for r in spawn_c if r["name"] not in GENERIC}; tn={r["name"] for r in tmpl_c if r["name"] not in GENERIC}
                if len(sn)==1 and not tmpl_c: speaker,sclass,conf,evidence=next(iter(sn)),"named","medium",f"identity {ident} unique non-generic spawn candidate"
                elif len(tn)==1 and not spawn_c: speaker,sclass,conf,evidence=next(iter(tn)),"named","medium",f"identity {ident} unique non-generic template candidate"
                elif len(names)==1: speaker,sclass,conf,evidence=names[0],"role","medium",f"identity {ident} all candidates share this name"
                else: speaker,sclass,conf,evidence="unresolved NPC: "+"/".join(names[:6]),"unresolved","low",f"identity {ident} template and spawn candidates disagree"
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
            speaker="unresolved direct or cutscene speaker"
            trigger="direct record fetch or cutscene script dispatch"
            conditions,evidence="script state, speaker portrait and caller not fully pinned","record bank 1101 to 1183, no $D3102 conversation entry"
        if rec in MANUAL: speaker,sclass,conf,evidence=MANUAL[rec]
        elif sclass=="unresolved" and (m:=SELF_ID.search(text)):
            speaker,sclass,conf=m.group(1),"named","medium"; evidence+="; self identification in line"
        elif speaker.startswith("generic"):
            for role,pat in ROLE:
                if pat.search(text): speaker=f"generic {role}"; evidence+=f"; role keywords suggest {role}"; break
        if sclass=="unresolved" and SYSTEM.search(text) and not re.search(r"\b(I|my|me)\b",text):
            speaker,sclass,conf="narrator/system","system","low"; evidence+="; descriptive or system pattern"
        rows.append({"record":rec,"speaker":speaker,"speaker_class":sclass,"confidence":conf,"trigger":trigger,"location":location,"npc_template":template,"topic":topic,"conditions":conditions,"portrait":pics.get(rec,"not pinned"),"evidence":evidence,"text":text})
    with open(ROOT/"docs/dialogue-speakers.csv","w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    classes=Counter(r["speaker_class"] for r in rows)
    complete=sum(all(r[k] and "not pinned" not in r[k] for k in ("speaker","trigger","location","topic","conditions")) for r in rows)
    lines=["# Dialogue speaker and condition map","","Generated by tools/dialogue_speakers.py. Every record has a speaker","or explicit unresolved speaker class, trigger, location candidates,","topic, state conditions, portrait and evidence. Named speakers are","not guessed where template and spawn identity candidates disagree.","",f"Records: {len(rows)}. Named: {classes['named']}. Role: {classes['role']}.",f"System: {classes['system']}. Unresolved: {classes['unresolved']}.",f"Conditions labelled for all {len(rows)} records. Fully pinned speaker,",f"trigger, location, topic and conditions: {complete}.","","## Method","","Conversation entry i at $D3102 selects text record i + 96. Topic is","word+0, identity key word+2, dialogue group byte+4, partner or state","condition byte+5, attitude range byte+7 to byte+6, command words","word+10 first and word+8 second. Identity candidates join to","docs/npc-by-location.csv by placement template and by spawn record,","because char +0x02 can carry either index. Location greeting records","join by anchor msg byte. Cutscene portraits are parsed from docs.","","## Remaining blockers","","Template versus spawn identity ambiguity, generic identity 0 lines,","direct record bank 1101 to 1183 callers, and portrait ids outside","cutscene docs need live dispatch probes per record.","","Full map: docs/dialogue-speakers.csv"]
    (ROOT/"docs/dialogue-speakers.md").write_text("\n".join(lines)+"\n")
    print(len(rows),dict(classes),"complete",complete)
if __name__=="__main__": main()
