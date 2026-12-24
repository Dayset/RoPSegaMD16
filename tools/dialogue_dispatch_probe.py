#!/usr/bin/env python3
"""Live dialogue dispatch probe. Boots rop-original.gen with the Buc
route in stable-retro, captures char table identity, portrait, location,
topic state and message ring changes. Static scorer simulation for the
322 formerly unresolved records is in tools/dialogue_speakers.py and is
labelled simulation there. This probe is live evidence for the identity
semantics: char +0x02 carries spawn-table identity for talked NPCs."""
import json, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT/'tools'))
from md_run import MD, parse_route

def w(r,a): return int((r[a-0xFF0000]<<8)|r[a-0xFF0000+1])
def text(r,a,n=210):
 out=[]
 for i in range(n):
  c=int(r[a-0xFF0000+i])
  if c==0: break
  out.append(chr(c) if 32<=c<127 else '\\x%02x'%c)
 return ''.join(out)
def main():
 md=MD(str(ROOT/'rop-original.gen')); pads=[]
 for n,pad in parse_route(str(ROOT/'tools/playtest_route_buc_orig.txt')): pads += [pad]*n
 seen={}; messages=[]; last=None
 for f in range(max(len(pads),12000)):
  r=md.ram(); loc=w(r,0xFF0E98)
  for slot in range(56):
   base=0xFF02B4+52*slot; ident=w(r,base+2); typ=w(r,base)
   if ident and typ:
    seen[(loc,slot,ident)]={'frame':f,'loc':loc,'slot':slot,'type':'%04X'%typ,'identity':ident,'portrait_byte':'%02X'%int(r[base-0xFF0000+0x16]),'group_byte':'%02X'%int(r[base-0xFF0000+0x17]),'x':w(r,base+0x0C),'y':w(r,base+0x0E)}
  idx=w(r,0xFFC324); slot=0xFFBC94+(idx%8)*210
  state=(loc,w(r,0xFF02A0),w(r,0xFF02A5),w(r,slot),text(r,slot+10),text(r,0xFFBB86))
  if state!=last and (state[4] or state[5]):
   messages.append({'frame':f,'loc':loc,'current_npc_slot':state[1],'topic_byte':state[2],'portrait_arg0':'%04X'%state[3],'ring_text':state[4],'buffer_text':state[5]}); last=state
  md.step(pads[f] if f<len(pads) else '')
 out={'method':'live stable-retro Buc route, original ROM','frames':md.n,'chars':sorted(seen.values(),key=lambda x:(x['loc'],x['slot'])),'messages':messages}
 p=ROOT/'docs/dialogue-dispatch-probe.json'; p.write_text(json.dumps(out,indent=1)+'\n')
 print('frames',md.n,'chars',len(out['chars']),'messages',len(messages),'locs',sorted({c['loc'] for c in out['chars']}))
 print('identities',sorted({c['identity'] for c in out['chars']})[:80])
if __name__=='__main__': main()
