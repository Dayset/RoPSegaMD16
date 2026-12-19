#!/usr/bin/env python3
"""Same inputs on two builds: does the game end up in the same state?

  md_bench.py OLD NEW ROUTE [--to N] [--skip LO-HI,...]

Steps both ROMs from power-on through ROUTE, frame by frame, and compares
the game's RAM and the VDP (sprite table, VRAM, CRAM, VSRAM, registers,
from the savestate). A faster routine moves when work finishes inside a
frame, so frames may differ for a while; what counts is that they agree
again. Prints the frames that differ and the RAM words behind them.
--skip: RAM ranges (hex, $FF0000-based) left out, e.g. the stack below
its top ($FFEC1E) holds dead words of calls that are no longer made.
"""
import argparse, collections, hashlib, multiprocessing as mp, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import md_run
import numpy as np

VDP = slice(0x12025, 0x22545)     # GPGX 1.7.5 state: SAT .. VDP registers


def worker(rom, keep, conn):      # one emulator a process (stable-retro)
    md = md_run.MD(rom)
    while (p := conn.recv()) is not None:
        if p == "?":
            conn.send(md.ram().copy()); continue
        md.step(p)
        r = np.where(keep, md.ram(), 0).tobytes()
        conn.send(hashlib.md5(r).digest() + hashlib.md5(bytes(md.em.get_state())[VDP]).digest())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("old"); ap.add_argument("new"); ap.add_argument("route")
    ap.add_argument("--to", type=int, default=0)
    ap.add_argument("--skip", default="E000-EC20")
    a = ap.parse_args()
    keep = np.ones(0x10000, bool)
    for r in filter(None, a.skip.split(",")):
        lo, hi = (int(x, 16) & 0xFFFF for x in r.split("-"))
        keep[lo:hi] = False
    seq = []
    for n, pad in md_run.parse_route(a.route):
        seq += [pad] * n
    end = a.to or len(seq)
    cs = []
    for rom in (a.old, a.new):
        c, w = mp.Pipe()
        mp.Process(target=worker, args=(rom, keep, w), daemon=True).start()
        cs.append(c)
    bad, words, vdp = [], collections.Counter(), 0
    for i in range(end):
        p = seq[i] if i < len(seq) else ""
        for c in cs: c.send(p)
        ha, hb = (c.recv() for c in cs)
        if ha != hb:
            v = ha[16:] != hb[16:]
            for c in cs: c.send("?")
            ra, rb = (c.recv() for c in cs)
            d = np.nonzero((ra != rb) & keep)[0]
            bad.append(i); vdp += v
            words.update(0xFF0000 + (x & ~1) for x in d)
    runs, s = [], None
    for k, f in enumerate(bad):
        if s is None: s = f
        if k + 1 == len(bad) or bad[k + 1] != f + 1:
            runs.append((s, f)); s = None
    for c in cs: c.send(None)
    print(f"{end} frames, {len(bad)} differ ({vdp} in the VDP), "
          f"last frame {'same' if not bad or bad[-1] < end - 1 else 'DIFFERS'}")
    print("runs:", " ".join(f"{x}-{y}" for x, y in runs[:40]))
    print("RAM:", " ".join(f"${w:06X}x{c}" for w, c in words.most_common(30)))


if __name__ == "__main__":
    main()
