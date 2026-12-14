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
5 ($1A4C0, freeze $1A4E8). Writes <out>/probe_case<N>.gen and
<out>/probe_case<N>_log.json; prints each distinct buffer text.
Needs tools/vasm/vasmm68k_mot and stable-retro on PYTHONPATH.
"""
import argparse, json, os, subprocess, sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
CASES = {0: (0x19F90, 0x1A228), 1: (0x1A228, 0x1A398), 5: (0x1A4C0, 0x1A4E8)}


def build_probe_rom(case, rom_path, out_dir):
    script, freeze = CASES[case]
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
        bra.s   .out
.freeze:
        cmpi.l  #${freeze:06X},$FFC384
        blo.s   .out
        clr.w   $FF0110
.out:
        move.w  #0,$FF0016
        jmp     $127A
"""
    src = out_dir / f"probe_case{case}.s"
    src.write_text(asm)
    subprocess.run([str(REPO / "tools/vasm/vasmm68k_mot"), "-Fbin",
                    "-o", str(out_dir / f"probe_case{case}.bin"), str(src)],
                   check=True, capture_output=True)
    code = (out_dir / f"probe_case{case}.bin").read_bytes()
    rom = bytearray(Path(rom_path).read_bytes())
    assert rom[0x1272:0x127A].hex() == "33fc000000ff0016", "hook site mismatch"
    assert all(b == 0xFF for b in rom[0xFD400:0xFD400 + len(code)]), "scratch not free"
    rom[0x1272:0x127A] = bytes.fromhex("4ef9000fd4004e71")  # jmp $FD400; nop
    rom[0xFD400:0xFD400 + len(code)] = code
    out = out_dir / f"probe_case{case}.gen"
    out.write_bytes(rom)
    subprocess.run([sys.executable, str(REPO / "tools/checksum.py"),
                    "fix-all", str(out), str(out)], check=True, capture_output=True)
    return out


def run_probe(case, probe_rom, out_dir, max_frames=24000):
    sys.path.insert(0, str(REPO / "tools"))
    os.chdir(REPO)
    from md_run import MD, parse_route
    _, freeze = CASES[case]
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

    log, last, armed_at, frozen_at = [], None, None, None
    for f in range(max_frames):
        r = md.ram()
        ptr = (w(r, 0xFFC384) << 16) | w(r, 0xFFC386)
        if armed_at is None and r[0xD800]:
            armed_at = f
        if armed_at is None:
            pad = pads[f] if f < len(pads) else ""
        else:  # rotate A/B/C dismiss presses, 20 frames on / 20 off
            pad = "ABC"[((f - armed_at) // 40) % 3] if (f - armed_at) % 40 < 20 else ""
        idx = w(r, 0xFFC324)
        slot = 0xFFBC94 + (idx % 8) * 210
        state = (ptr, w(r, 0xFF0110), w(r, 0xFF010A), s(r, 0xFFBB86), idx,
                 w(r, slot), w(r, slot + 6), w(r, slot + 8), s(r, slot + 10))
        if state != last:
            log.append({"frame": f, "ptr": "%06X" % ptr,
                        "FF0110": "%04X" % state[1], "FF010A": "%04X" % state[2],
                        "buf": state[3], "ring_idx": idx,
                        "slot_arg0": "%04X" % state[5], "slot_arg1": "%04X" % state[6],
                        "slot_arg2": "%04X" % state[7], "slot_text": state[8],
                        "loc": w(r, 0xFF0E98), "mode": "%04X" % w(r, 0xFF00AE)})
            last = state
        if (armed_at is not None and ptr >= freeze and w(r, 0xFF0110) == 0
                and frozen_at is None and f > armed_at + 10):
            frozen_at = f
            for _ in range(120):
                md.step("")
            break
        md.step(pad)
    r = md.ram()
    final = {"frames": md.n, "armed_at": armed_at, "frozen_at": frozen_at,
             "ptr": "%06X" % ((w(r, 0xFFC384) << 16) | w(r, 0xFFC386)),
             "FF0110": "%04X" % w(r, 0xFF0110), "loc": w(r, 0xFF0E98),
             "mode": "%04X" % w(r, 0xFF00AE), "buf": s(r, 0xFFBB86)}
    (out_dir / f"probe_case{case}_log.json").write_text(
        json.dumps({"final": final, "log": log}, indent=1))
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
    a = ap.parse_args()
    out_dir = Path(a.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    run_probe(a.case, build_probe_rom(a.case, a.rom, out_dir), out_dir)


if __name__ == "__main__":
    main()
