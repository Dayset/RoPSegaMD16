#!/usr/bin/env python3
"""Live dialog probe for menu_select_screen cutscene cases (issue #274).

Builds a scratch probe ROM from rop-original.gen (never committed):
a VBlank hook at $1272 jumps to scratch code at $FD400 which, once the
game reaches location 156 (Thalmus's room, via the Buc route) with the
dialog lock clear, arms the requested script ($FFC384 = script,
$FF0110 = $FFFF, $FF010A = 2, $FFA7FA = 0) and freezes the engine
($FF0110 = 0) when the script pointer reaches the freeze address.
Header + runtime checksums are fixed with tools/checksum.py logic so
the probe ROM boots. The runner (stable-retro, see tools/md_run.py)
steps the Buc route, rotates A/B/C to dismiss messages after arming,
and logs every change of the message buffer ($FFBB86), the current
message-ring slot ($FFBC94 + idx*210, idx = $FFC324; +0 = speaker
picture byte, +10 = text), the script pointer and the dialog lock.

  cutscene_probe.py <case> [--rom rop-original.gen] [--out DIR]

Cases: 0 ($19F90, freeze $1A228), 1 ($1A228, freeze $1A398),
3 ($1A3B0, freeze $1A3B8), 4 ($1A3B8, freeze $1A4C0),
5 ($1A4C0, freeze $1A4E8), 6 ($1A4E8, freeze $1A520). The freeze
address is always one record past the closing op-0, so the grant
itself runs before the hook stops the engine. --set-event-bit N
additionally sets event bit N ($FFC326 bitmap) when arming; this
exists for cases 4/6, whose op-15 fallback clears the dialog lock
and halts the script when template 342 is absent and bit 174 is
clear (the loc-156 state) -- a bit-174 run is a conditional probe,
not the plain scene, and its output files carry a _bit174 suffix.
--script/--freeze override the case's start/end addresses for
segment probes (case 4 hangs at its op-3 place of id 389, which
does not resolve at loc 156, so its later records are probed as
segments; suffix _s<addr>). Segment/conditional results prove
only the records actually run, under the stated conditions.
Writes <out>/probe_case<N>.gen and
<out>/probe_case<N>_log.json; prints each distinct buffer text.
Needs tools/vasm/vasmm68k_mot and stable-retro on PYTHONPATH.

--fiver-leave (no case) live-proves dialogue event 324 setting
event bit 174, the op-15 gate for cases 4/6. The hook waits for
loc 156, forges entry to anchor 249 nibble 3 (dest 69, Fiver's
room; $FF0E92=$30F9) and calls world_enter_location ($03090A),
then shop_merchant_setup ($02A454) on the spawned Fiver char
(+2 = 218) -- the TALK-target setup combat_select_unit performs.
It then arms the menu-option byte $FF02A5=24 with $FF02A2 bit 1
(topic 24 in npc_merchant_attitude_tick, $021FE6) and lets the
main loop run the dialogue itself: event 322 (text 418, the
deal) sets $FF02A6=322 and opens the yes/no menu (cmd24). The
runner's A/B/C presses answer it ("Yes, of course."), which
dispatches topic -1: event 323 (text 419) chains by its w8
key-0 operand 324 into event 324 (text 420), whose wA clears
ev53 and whose w8 SET operand 269 sets bit 174. Only if the
menu is still unanswered 1200 frames after it opens does the
hook force $FF02A5=47 + bit 1 (the yes code); the log records
whether that fallback armed. Forged, and labelled as such: the
location entry, the merchant setup call, and the topic-24 menu
byte (the menu text is TALK > City, pinned 2026-12-15; see
--fiver-city). After bit 174 sets, anchor 249 is re-entered with
ev53 clear and the char table rescanned for template 218 (Fiver's
removal on re-entry; $FFD814 = slot or $FFFF if absent). The
actor, selection, dispatch, chain, texts and bit writes are the
shipped code running in the main loop. Writes
<out>/probe_fiver324.gen and <out>/probe_fiver324_log.json.

--fiver-city: as --fiver-leave, but the topic-24 byte is not forged;
the TALK menu state is forged instead (menu 23 "TALK" at $CD310,
selection index 2 = "City" at $CD338, leader talk target = Fiver)
and the shipped verb_exec ($01F296) is called once, proving which
menu-option text yields topic 24: event 322 fires with text 418.
verb_exec runs in VBlank-hook context here and the game does not
resume cleanly afterwards, so the runner stops once 322 + its text
are observed; the full chain and re-entry are --fiver-leave's. Writes
<out>/probe_fivercity.gen and <out>/probe_fivercity_log.json.
"""
import argparse, json, os, subprocess, sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
CASES = {0: (0x19F90, 0x1A228), 1: (0x1A228, 0x1A398), 3: (0x1A3B0, 0x1A3B8),
         4: (0x1A3B8, 0x1A4C0), 5: (0x1A4C0, 0x1A4E8), 6: (0x1A4E8, 0x1A520)}


def build_probe_rom(case, rom_path, out_dir, set_event_bit=None, suffix="",
                    script=None, freeze=None):
    dflt_script, dflt_freeze = CASES[case]
    script = dflt_script if script is None else script
    freeze = dflt_freeze if freeze is None else freeze
    set_bit = ""
    if set_event_bit is not None:  # bit n = byte n>>3 of $FFC326, mask 1<<(n&7)
        set_bit = ("        ori.b   #$%02X,$%06X\n"
                   % (1 << (set_event_bit & 7), 0xFFC326 + (set_event_bit >> 3)))
    asm = f"""
        org $FD400
probe:
        tst.b   $FFD800
        bne.s   .freeze
        cmpi.w  #156,$FF0E98
        bne.s   .out
        tst.w   $FF0110
        bne.s   .out
        move.b  #1,$FFD800
        move.l  #${script:06X},$FFC384
        move.w  #$FFFF,$FF0110
        move.w  #2,$FF010A
        clr.w   $FFA7FA
{set_bit}        bra.s   .out
.freeze:
        cmpi.l  #${freeze:06X},$FFC384
        blo.s   .out
        clr.w   $FF0110
.out:
        move.w  #0,$FF0016
        jmp     $127A
"""
    src = out_dir / f"probe_case{case}{suffix}.s"
    src.write_text(asm)
    subprocess.run([str(REPO / "tools/vasm/vasmm68k_mot"), "-Fbin",
                    "-o", str(out_dir / f"probe_case{case}{suffix}.bin"), str(src)],
                   check=True, capture_output=True)
    code = (out_dir / f"probe_case{case}{suffix}.bin").read_bytes()
    rom = bytearray(Path(rom_path).read_bytes())
    assert rom[0x1272:0x127A].hex() == "33fc000000ff0016", "hook site mismatch"
    assert all(b == 0xFF for b in rom[0xFD400:0xFD400 + len(code)]), "scratch not free"
    rom[0x1272:0x127A] = bytes.fromhex("4ef9000fd4004e71")  # jmp $FD400; nop
    rom[0xFD400:0xFD400 + len(code)] = code
    out = out_dir / f"probe_case{case}{suffix}.gen"
    out.write_bytes(rom)
    subprocess.run([sys.executable, str(REPO / "tools/checksum.py"),
                    "fix-all", str(out), str(out)], check=True, capture_output=True)
    return out


def run_probe(case, probe_rom, out_dir, max_frames=24000, suffix="", freeze=None):
    sys.path.insert(0, str(REPO / "tools"))
    os.chdir(REPO)
    from md_run import MD, parse_route
    freeze = CASES[case][1] if freeze is None else freeze
    md = MD(str(probe_rom))
    pads = []
    for n, pad in parse_route("tools/playtest_route_buc_orig.txt"):
        pads += [pad] * n

    def w(r, a):
        return int((r[a - 0xFF0000] << 8) | r[a - 0xFF0000 + 1])

    def s(r, a, maxlen=210):
        # &P paragraph breaks are single NULs; double NUL ends the text.
        # Residue of the previous, longer text may follow the terminator.
        out, prev0 = [], False
        for i in range(maxlen):
            c = int(r[a - 0xFF0000 + i])
            if c == 0:
                if prev0:
                    break
                prev0 = True
                out.append("|")
                continue
            prev0 = False
            out.append(chr(c) if 32 <= c < 127 else "\\x%02x" % c)
        return "".join(out).rstrip("|")

    def snapshot(r):
        # Party XP (char struct 52 B at $FF02B4, +2 id, +$1A XP, +$1C HP),
        # event bitmap $FFC326 (26 B) and items bitmap $FFC340 (5 B).
        party = []
        for i in range(6):
            idx = w(r, 0xFF0E82 + 2 * i)
            base = 0xFF02B4 + 52 * idx
            party.append({"slot": i, "char": idx, "id": w(r, base + 2),
                          "xp": w(r, base + 0x1A), "hp": w(r, base + 0x1C)})
        return {"party": party,
                "event_bitmap": bytes(r[0xC326:0xC326 + 26]).hex(),
                "items_bitmap": bytes(r[0xC340:0xC340 + 5]).hex(),
                "loc": w(r, 0xFF0E98)}

    log, last, armed_at, frozen_at = [], None, None, None
    pre_arm, prev_r, stalled_at, lock_clear_since = None, None, None, None
    for f in range(max_frames):
        r = md.ram()
        ptr = (w(r, 0xFFC384) << 16) | w(r, 0xFFC386)
        if armed_at is None and r[0xD800]:
            armed_at = f
            pre_arm = snapshot(prev_r if prev_r is not None else r)
        if armed_at is None:
            pad = pads[f] if f < len(pads) else ""
        else:  # rotate A/B/C dismiss presses, 20 frames on / 20 off
            pad = "ABC"[((f - armed_at) // 40) % 3] if (f - armed_at) % 40 < 20 else ""
        idx = w(r, 0xFFC324)
        slot = 0xFFBC94 + (idx % 8) * 210
        state = (ptr, w(r, 0xFF0110), w(r, 0xFF010A), s(r, 0xFFBB86), idx,
                 w(r, slot), w(r, slot + 6), w(r, slot + 8), s(r, slot + 10),
                 bytes(r[0xC326:0xC326 + 26]).hex(),
                 bytes(r[0xC340:0xC340 + 5]).hex())
        if state != last:
            log.append({"frame": f, "ptr": "%06X" % ptr,
                        "FF0110": "%04X" % state[1], "FF010A": "%04X" % state[2],
                        "buf": state[3], "ring_idx": idx,
                        "slot_arg0": "%04X" % state[5], "slot_arg1": "%04X" % state[6],
                        "slot_arg2": "%04X" % state[7], "slot_text": state[8],
                        "loc": w(r, 0xFF0E98), "mode": "%04X" % w(r, 0xFF00AE),
                        "event_bitmap": state[9], "items_bitmap": state[10]})
            last = state
        if (armed_at is not None and ptr >= freeze and w(r, 0xFF0110) == 0
                and frozen_at is None and f > armed_at + 10):
            frozen_at = f
            for _ in range(120):
                md.step("")
            break
        # Op-15's fallback clears $FF0110 mid-script; the engine is then
        # gated off and the pointer never advances again. Give dismiss
        # presses 2400 frames to prove otherwise, then record the stall.
        if armed_at is not None and ptr < freeze and w(r, 0xFF0110) == 0:
            if lock_clear_since is None:
                lock_clear_since = f
            elif f - lock_clear_since >= 2400:
                stalled_at = f
                break
        else:
            lock_clear_since = None
        prev_r = r
        md.step(pad)
    r = md.ram()
    final = {"frames": md.n, "armed_at": armed_at, "frozen_at": frozen_at,
             "ptr": "%06X" % ((w(r, 0xFFC384) << 16) | w(r, 0xFFC386)),
             "FF0110": "%04X" % w(r, 0xFF0110), "loc": w(r, 0xFF0E98),
             "mode": "%04X" % w(r, 0xFF00AE), "buf": s(r, 0xFFBB86),
             "stalled_at": stalled_at, "lock_clear_since": lock_clear_since}
    (out_dir / f"probe_case{case}{suffix}_log.json").write_text(
        json.dumps({"final": final, "pre_arm": pre_arm,
                    "post": snapshot(r), "log": log}, indent=1))
    print(f"case {case}", final)
    seen = []
    for e in log:
        if e["buf"] and (not seen or seen[-1] != e["buf"]):
            seen.append(e["buf"])
            print(e["frame"], e["ptr"], "arg0", e["slot_arg0"], "buf=", repr(e["buf"]))
    return final


FIVER_ASM = r"""
        org $FD400
probe:
        tst.b   $FFD800
        bne.w   .phase
        cmpi.w  #156,$FF0E98
        bne.w   .out
        tst.w   $FF0110
        bne.w   .out
        move.b  #1,$FFD800
        movem.l d0-d7/a0-a6,-(a7)
        lea     $FFC326,a0
        lea     $FFD820,a1
        moveq   #25,d0
.pre:   move.b  (a0)+,(a1)+
        dbra    d0,.pre
        move.w  #$30F9,$FF0E92
        move.w  #69,$FF0E98
        jsr     $03090A
        lea     $FF02B4,a0
        moveq   #0,d1
.scan:  move.w  (a0),d0
        andi.w  #$F,d0
        beq.w   .next
        cmpi.w  #218,2(a0)
        beq.w   .found
.next:  lea     52(a0),a0
        addq.w  #1,d1
        cmpi.w  #56,d1
        blt.w   .scan
        move.w  #$FFFF,d1
.found: move.w  d1,$FFD802
        lea     $FFC326,a0
        lea     $FFD840,a1
        moveq   #25,d0
.post:  move.b  (a0)+,(a1)+
        dbra    d0,.post
        movem.l (a7)+,d0-d7/a0-a6
        bra.w   .out
.phase:
        cmpi.b  #1,$FFD800
        beq.w   .wait1
        cmpi.b  #2,$FFD800
        beq.w   .arm24
        cmpi.b  #3,$FFD800
        beq.w   .wait2
        cmpi.b  #4,$FFD800
        beq.w   .reenter
        bra.w   .out
.reenter:
        addq.w  #1,$FFD818
        cmpi.w  #240,$FFD818
        blt.w   .out
        movem.l d0-d7/a0-a6,-(a7)
        move.w  #$30F9,$FF0E92
        move.w  #69,$FF0E98
        jsr     $03090A
        lea     $FF02B4,a0
        moveq   #0,d1
.rscan: move.w  (a0),d0
        andi.w  #$F,d0
        beq.w   .rnext
        cmpi.w  #218,2(a0)
        beq.w   .rfound
.rnext: lea     52(a0),a0
        addq.w  #1,d1
        cmpi.w  #56,d1
        blt.w   .rscan
        move.w  #$FFFF,d1
.rfound: move.w d1,$FFD814
        lea     $FFC326,a0
        lea     $FFD8A0,a1
        moveq   #25,d0
.p4:    move.b  (a0)+,(a1)+
        dbra    d0,.p4
        movem.l (a7)+,d0-d7/a0-a6
        move.b  #5,$FFD800
        bra.w   .out
.wait1:
        addq.w  #1,$FFD804
        cmpi.w  #120,$FFD804
        blt.w   .out
        move.b  #2,$FFD800
        movem.l d0-d7/a0-a6,-(a7)
        move.w  $FFD802,-(a7)
        jsr     $02A454
        addq.w  #2,a7
        movem.l (a7)+,d0-d7/a0-a6
        bra.w   .arm24
.arm24:
        cmpi.w  #322,$FF02A6
        beq.w   .to3
        move.b  #24,$FF02A5
        lea     $FF02A2,a0
        andi.w  #$FFFB,(a0)
        ori.w   #$2,(a0)
        bra.w   .out
.to3:
        move.b  #3,$FFD800
        move.w  $FF02A2,$FFD808
        lea     $FFC326,a0
        lea     $FFD860,a1
        moveq   #25,d0
.p2:    move.b  (a0)+,(a1)+
        dbra    d0,.p2
        bra.w   .out
.wait2:
        btst    #6,$FFC33B
        bne.w   .to4
        addq.w  #1,$FFD80A
        cmpi.w  #7200,$FFD80A
        bgt.w   .to4
        cmpi.w  #1200,$FFD80A
        blt.w   .out
        move.w  #1,$FFD812
        move.b  #47,$FF02A5
        lea     $FF02A2,a0
        ori.w   #$2,(a0)
        bra.w   .out
.to4:
        move.b  #4,$FFD800
        move.w  $FF02A6,$FFD80E
        move.w  $FF02A2,$FFD810
        lea     $FFC326,a0
        lea     $FFD880,a1
        moveq   #25,d0
.p3:    move.b  (a0)+,(a1)+
        dbra    d0,.p3
        bra.w   .out
.out:
        move.w  #0,$FF0016
        jmp     $127A
"""

# --fiver-city variant: same forged anchor-249 entry + merchant setup,
# but instead of forging $FF02A5=24 it forges the TALK menu state
# (menu 23 at $CD310, selection index 2 = "City", leader talk target =
# Fiver) and calls the shipped verb_exec ($01F296) once. If "City"
# yields topic 24, event 322 fires (text 418, $FF02A6=322) and the
# deal-menu yes chain runs as in --fiver-leave. After bit 174 sets it
# re-enters anchor 249 (world_enter_location again, ev53 now clear)
# and rescans for template 218: $FFD814 = slot or $FFFF if absent.
FIVER_CITY_ASM = FIVER_ASM.replace(
    "        bra.w   .arm24\n.arm24:\n        cmpi.w  #322,$FF02A6\n        beq.w   .to3\n        move.b  #24,$FF02A5\n        lea     $FF02A2,a0\n        andi.w  #$FFFB,(a0)\n        ori.w   #$2,(a0)\n        bra.w   .out\n",
    "        bra.w   .armcity\n.armcity:\n        move.l  #$000CD310,$FFBB82\n        move.b  #23,$FFA7F8\n        move.b  #2,$FFBB72\n        move.b  #1,$FFBB80\n        clr.b   $FFBB6C\n        clr.b   $FFBB6D\n        clr.b   $FFBB6E\n        clr.b   $FFBB6F\n        move.w  $FF02B2,d0\n        mulu.w  #52,d0\n        lea     $FF02B4,a0\n        adda.l  d0,a0\n        move.w  $FF02B2,$14(a0)\n        move.b  $FFD803,$26(a0)\n        move.b  #6,$FFD800\n        jsr     $01F296\n        move.b  $FFBB6C,$FFD81A\n        move.w  $FF02A6,$FFD81C\n        bra.w   .out\n")
FIVER_CITY_ASM = FIVER_CITY_ASM.replace(
    "        cmpi.b  #3,$FFD800\n        beq.w   .wait2\n        bra.w   .out\n",
    "        cmpi.b  #3,$FFD800\n        beq.w   .wait2\n        cmpi.b  #6,$FFD800\n        beq.w   .wait322\n        bra.w   .out\n.wait322:\n        cmpi.w  #322,$FF02A6\n        beq.w   .to3\n        addq.w  #1,$FFD816\n        cmpi.w  #7200,$FFD816\n        bgt.w   .to4\n        bra.w   .out\nbra.w   .out\n")
FIVER_CITY_ASM = FIVER_CITY_ASM.replace("beq.w   .arm24", "beq.w   .armcity")
assert ".armcity" in FIVER_CITY_ASM and ".reenter" in FIVER_CITY_ASM
assert "#24,$FF02A5" not in FIVER_CITY_ASM


def build_fiver_probe_rom(rom_path, out_dir, city=False):
    stem = "probe_fivercity" if city else "probe_fiver324"
    src = out_dir / f"{stem}.s"
    src.write_text(FIVER_CITY_ASM if city else FIVER_ASM)
    subprocess.run([str(REPO / "tools/vasm/vasmm68k_mot"), "-Fbin",
                    "-o", str(out_dir / f"{stem}.bin"), str(src)],
                   check=True, capture_output=True)
    code = (out_dir / f"{stem}.bin").read_bytes()
    rom = bytearray(Path(rom_path).read_bytes())
    assert rom[0x1272:0x127A].hex() == "33fc000000ff0016", "hook site mismatch"
    assert all(b == 0xFF for b in rom[0xFD400:0xFD400 + len(code)]), "scratch not free"
    rom[0x1272:0x127A] = bytes.fromhex("4ef9000fd4004e71")  # jmp $FD400; nop
    rom[0xFD400:0xFD400 + len(code)] = code
    out = out_dir / f"{stem}.gen"
    out.write_bytes(rom)
    subprocess.run([sys.executable, str(REPO / "tools/checksum.py"),
                    "fix-all", str(out), str(out)], check=True, capture_output=True)
    return out


def run_fiver_probe(probe_rom, out_dir, max_frames=24000, city=False):
    stem = "probe_fivercity" if city else "probe_fiver324"
    done_phase = 5
    sys.path.insert(0, str(REPO / "tools"))
    os.chdir(REPO)
    from md_run import MD, parse_route
    md = MD(str(probe_rom))
    pads = []
    for n, pad in parse_route("tools/playtest_route_buc_orig.txt"):
        pads += [pad] * n

    def w(r, a):
        return int((r[a - 0xFF0000] << 8) | r[a - 0xFF0000 + 1])

    def s(r, a, maxlen=210):
        out, prev0 = [], False
        for i in range(maxlen):
            c = int(r[a - 0xFF0000 + i])
            if c == 0:
                if prev0:
                    break
                prev0 = True
                out.append("|")
                continue
            prev0 = False
            out.append(chr(c) if 32 <= c < 127 else "\\x%02x" % c)
        return "".join(out).rstrip("|")

    def bit(r, n):
        return (int(r[0xC326 + (n >> 3)]) >> (n & 7)) & 1

    log, last, done_at = [], None, None
    for f in range(max_frames):
        r = md.ram()
        phase = int(r[0xD800])
        idx = w(r, 0xFFC324)
        slot = 0xFFBC94 + (idx % 8) * 210
        state = (phase, s(r, 0xFFBB86), idx, w(r, slot), s(r, slot + 10),
                 bytes(r[0xC326:0xC326 + 26]).hex(), w(r, 0xFF02A6),
                 w(r, 0xFF02A2), w(r, 0xFF0E98), w(r, 0xFF0E92))
        if state != last:
            log.append({"frame": f, "phase": phase, "loc": state[8],
                        "locword": "%04X" % state[9], "FF02A6": state[6],
                        "FF02A2": "%04X" % state[7], "ev53": bit(r, 53),
                        "bit174": bit(r, 174), "ring_idx": idx,
                        "slot_arg0": "%04X" % state[3], "buf": state[1],
                        "event_bitmap": state[5]})
            last = state
        if phase == done_phase and done_at is None:
            done_at = f
        # City mode: verb_exec runs in the VBlank hook; it fires event
        # 322 (observed below) but the game does not resume cleanly
        # from interrupt context, so stop once 322 + its text are seen.
        if city and done_at is None and w(r, 0xFF02A6) == 322 \
                and "Do we have a deal?" in state[1]:
            done_at = f
        if done_at is not None and f > done_at + 300:
            break
        if phase == 0:
            pad = pads[f] if f < len(pads) else ""
        else:  # dismiss messages; in phase 3 this answers the menu.
            # Without presses the game resets ~3 frames after the
            # topic-24 arm and event 322 never fires (observed
            # 2026-12-15); with them the menu answer is the game's.
            pad = "ABC"[(f // 40) % 3] if f % 40 < 20 else ""
        md.step(pad)
    r = md.ram()
    bitmaps = {}
    for name, off in [("pre_entry", 0xD820), ("post_entry", 0xD840),
                      ("after_event322", 0xD860), ("final", 0xD880),
                      ("after_reentry", 0xD8A0)]:
        bm = bytes(r[off:off + 26])
        bitmaps[name] = {"event_bitmap": bm.hex(),
                         "ev53": (bm[6] >> 5) & 1, "bit174": (bm[21] >> 6) & 1}
    ring = []
    for i in range(8):
        slot = 0xFFBC94 + i * 210
        ring.append({"slot": i, "arg0": "%04X" % w(r, slot),
                     "arg1": "%04X" % w(r, slot + 6),
                     "arg2": "%04X" % w(r, slot + 8), "text": s(r, slot + 10)})
    final = {"frames": md.n, "phase": int(r[0xD800]),
             "fiver_slot": w(r, 0xFFD802),
             "FF02A2_after_event322": "%04X" % w(r, 0xFFD808),
             "yes_fallback_armed": w(r, 0xFFD812),
             "FF02A6_final": w(r, 0xFFD80E),
             "FF02A2_final": "%04X" % w(r, 0xFFD810),
             "bb6c_after_verb_exec": int(r[0xD81A]),
             "FF02A6_after_verb_exec": w(r, 0xFFD81C),
             "fiver_slot_after_reentry": w(r, 0xFFD814)}
    (out_dir / f"{stem}_log.json").write_text(
        json.dumps({"final": final, "bitmaps": bitmaps, "ring": ring,
                    "log": log}, indent=1))
    print("fiver324", final)
    for name, bm in bitmaps.items():
        print(name, bm)
    for e in log:
        if e["phase"] >= 2:
            print(e["frame"], "phase", e["phase"], "02A6", e["FF02A6"],
                  "ev53", e["ev53"], "bit174", e["bit174"],
                  "arg0", e["slot_arg0"], "buf=", repr(e["buf"]))
    for e in ring:
        if e["text"]:
            print("ring", e["slot"], "arg0", e["arg0"], repr(e["text"]))
    return final



def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("case", type=int, nargs="?", default=None,
                    choices=sorted(CASES))
    ap.add_argument("--rom", default=str(REPO / "rop-original.gen"))
    ap.add_argument("--out", default="/tmp/cutscene_probe")
    ap.add_argument("--set-event-bit", type=int, default=None,
                    help="set this $FFC326 event bit when arming (conditional probe)")
    ap.add_argument("--script", type=lambda x: int(x, 0), default=None,
                    help="override script start address (segment probe)")
    ap.add_argument("--freeze", type=lambda x: int(x, 0), default=None,
                    help="override freeze address (segment probe)")
    ap.add_argument("--fiver-leave", action="store_true",
                    help="live-prove dialogue event 324 setting bit 174 "
                         "(no case; see module docstring)")
    ap.add_argument("--fiver-city", action="store_true",
                    help="as --fiver-leave but select TALK>City via "
                         "verb_exec instead of forging topic 24, then "
                         "re-enter anchor 249 (see module docstring)")
    a = ap.parse_args()
    out_dir = Path(a.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    if a.fiver_leave or a.fiver_city:
        rom = build_fiver_probe_rom(a.rom, out_dir, city=a.fiver_city)
        run_fiver_probe(rom, out_dir, city=a.fiver_city)
        return
    if a.case is None:
        ap.error("case is required unless --fiver-leave/--fiver-city")
    suffix = "" if a.set_event_bit is None else f"_bit{a.set_event_bit}"
    if a.script is not None:
        suffix += f"_s{a.script:06X}"
    rom = build_probe_rom(a.case, a.rom, out_dir, a.set_event_bit, suffix,
                          a.script, a.freeze)
    run_probe(a.case, rom, out_dir, suffix=suffix, freeze=a.freeze)


if __name__ == "__main__":
    main()
