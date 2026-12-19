#!/usr/bin/env python3
"""Sampling profile of the main thread (HINT every 16 lines, ~14 samples a frame).

  ROP_DEFINES="PROF=1" make rom FEATURES=topdown SIZE=8m
  md_prof.py ROM ROUTE LST [--from A] [--to B] [--mode M] [--top N]

LST: build/.build-rom/topdown/feature.lst. ROM is patched in memory: the
level-4 vector points at th_prof (never written to disk). Prints the share
of samples per routine; wait loops (td_wv, ti_tw0) are idle time.
"""
import argparse, bisect, collections, os, re, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import md_run

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("rom"); ap.add_argument("route"); ap.add_argument("lst")
    ap.add_argument("--from", dest="a", type=int, default=0)
    ap.add_argument("--to", dest="b", type=int, default=0)
    ap.add_argument("--mode", type=int)
    ap.add_argument("--ta", action="store_true", help="only frames in the pre-drawn view")
    ap.add_argument("--no-ta", action="store_true", help="only frames outside the pre-drawn view")
    ap.add_argument("--pc", help="only this routine: histogram per PC")
    ap.add_argument("--top", type=int, default=25)
    a = ap.parse_args()
    labs, addr = [], {}
    for l in open(a.lst, errors="replace"):
        m = re.match(r"([A-Za-z_][A-Za-z0-9_.]*)\s+A:([0-9A-F]{8})$", l.strip())
        if m:
            labs.append((int(m.group(2), 16), m.group(1)))
            addr[m.group(1)] = int(m.group(2), 16)
    TAON = [int(m.group(1), 16) & 0xFFFFFF for m in (re.match(r'TA_ON\s+E:([0-9A-F]{8})', l) for l in open(a.lst, errors='replace')) if m][0]
    labs.sort(); st = [x[0] for x in labs]
    rs = []
    for line in open(os.path.join(ROOT, "disasm", "ghidra", "functions.txt")):
        p = line.split()
        if len(p) >= 4 and p[0] == "FUNC":
            rs.append((int(p[1], 16), int(p[2], 16), p[3]))
    rs.sort(); rst = [r[0] for r in rs]
    rom = bytearray(open(a.rom, "rb").read())
    rom[0x70:0x74] = addr["th_prof"].to_bytes(4, "big")
    tmp = tempfile.mkdtemp()
    path = os.path.join(tmp, "prof.md")
    open(path, "wb").write(rom)
    import checksum                     # the boot self-check sums the vectors
    d = bytearray(rom)
    checksum.fix_runtime_checksum(d)
    checksum.fix_checksum(d)
    open(path, "wb").write(d)
    md = md_run.MD(path)
    seq = []
    for n, pad in md_run.parse_route(a.route):
        seq += [pad] * n
    end = a.b or len(seq)
    h, last, tot = collections.Counter(), 0, 0
    w = md_run.w
    for i in range(end):
        md.step(seq[i] if i < len(seq) else "")
        r = md.ram()
        idx = w(r, 0xFFF800) // 4
        n = (idx - last) % 16
        ring = [(w(r, 0xFFF804 + 4 * k) << 16) | w(r, 0xFFF806 + 4 * k) for k in range(16)]
        new = [ring[(last + k) % 16] for k in range(n)]
        last = idx
        if i < a.a or (a.ta and w(r, TAON) != 0x5A71) or (a.no_ta and w(r, TAON) == 0x5A71) or (a.mode is not None and w(r, 0xFF00AE) != a.mode):
            continue
        for pc in new:
            if pc >= 0xFD0CC and pc < 0x400000 or pc >= 0x1F0000:
                k = bisect.bisect_right(st, pc) - 1
                name = labs[k][1] if k >= 0 else "?"
            else:
                k = bisect.bisect_right(rst, pc) - 1
                name = "G:" + (rs[k][2] if k >= 0 and pc <= rs[k][1] else "%06X" % pc)
            if a.pc:
                if name != a.pc:
                    continue
                name = '%06X' % pc
            h[name] += 1; tot += 1
    print(f"{tot} samples")
    for k, c in h.most_common(a.top):
        print(f"{100*c/tot:5.1f}%  {k}")


if __name__ == "__main__":
    main()
