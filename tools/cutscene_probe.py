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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("case", type=int, choices=sorted(CASES))
    ap.add_argument("--rom", default=str(REPO / "rop-original.gen"))
    ap.add_argument("--out", default="/tmp/cutscene_probe")
    ap.add_argument("--set-event-bit", type=int, default=None,
                    help="set this $FFC326 event bit when arming (conditional probe)")
    ap.add_argument("--script", type=lambda x: int(x, 0), default=None,
                    help="override script start address (segment probe)")
    ap.add_argument("--freeze", type=lambda x: int(x, 0), default=None,
                    help="override freeze address (segment probe)")
    a = ap.parse_args()
    out_dir = Path(a.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    suffix = "" if a.set_event_bit is None else f"_bit{a.set_event_bit}"
    if a.script is not None:
        suffix += f"_s{a.script:06X}"
    rom = build_probe_rom(a.case, a.rom, out_dir, a.set_event_bit, suffix,
                          a.script, a.freeze)
    run_probe(a.case, rom, out_dir, suffix=suffix, freeze=a.freeze)


if __name__ == "__main__":
    main()
