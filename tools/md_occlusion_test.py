#!/usr/bin/env python3
"""Figures behind terrain in the pre-drawn view (#405), in the emulator.

  md_occlusion_test.py [ROM] [--shots DIR]

Walks Buc into the church (location 159: the first building's door,
anchor 30, is pointed at it in a copy of the ROM) and behind its pillars,
then around. On every frame, for every figure on ta_occ's list (the
leader's and the others'), what the atlas says hides it (pixels of cells
painted after its cell that rise above its level) is compared with the
overlay tiles in VRAM. A difference may last LATE frames in one place
(tiles are cut one figure a frame, shown two frames later). Exit status 1 on a longer one.
"""
import argparse
import glob
import pickle
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from md_iso_cadence import equs  # noqa: E402
from md_run import MD, parse_route, save_png, w  # noqa: E402
from md_vram import vdp_from_state  # noqa: E402
from ow_atlas import DREL  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
LATE = 24
DOORS = 0xD1D04                 # anchor records, 10 bytes
WALK = [("D", 1, 11), ("R", 0, 16), ("R", 0, 17), ("R", 0, 18), ("R", 0, 19),
        ("D", 1, 13), ("L", 0, 17), ("L", 0, 15), ("U", 1, 8), ("L", 0, 14),
        ("D", 1, 11), ("R", 0, 18), ("U", 1, 8)]


def addresses():
    """the controller's variables: a chain of equs after TA_ON ($FF7D4E)"""
    env = {"TA_ON": 0xFF7D4E}
    for line in open(REPO / "patches/topdown/feature.s"):
        m = re.match(r"(T[AV]\w*)\s+equ\s+(T[AV]\w*)\+(\d+)", line)
        if m and m[2] in env:
            env.setdefault(m[1], env[m[2]] + int(m[3]))
    return env


def s16(v):
    return v - 65536 if v > 32767 else v


class Check:
    def __init__(self):
        f = max(glob.glob(str(REPO / "build" / "ow-areas*.npz")), key=lambda p: Path(p).stat().st_mtime)
        ow, rooms = pickle.loads(Path(f).read_bytes())
        self.areas = {1: ow, **{n + 2: r for n, r in rooms.items()}}
        e = equs()
        self.e = {k: 0xFF0000 | e[k] & 0xFFFF for k in (
            "TD_FC TD_NFCV TD_BASE TD_LEADX TD_LEADY TD_LEADOK TD_QUANT").split()}
        self.e.update(addresses())
        self.tv = 0xFF1EC0 + 21104
        self.late, self.bad, self.seen, self.n = {}, [], 0, 0

    def frame(self, md, i):
        r = md.ram()
        W = lambda a: w(r, a)  # noqa: E731
        E = self.e
        if W(E["TA_ON"]) != 0x5A71 or W(E["TA_AR"]) not in self.areas:
            return
        if not md.screen().any():       # (dark: a room loading)
            return
        vr = np.frombuffer(vdp_from_state(md.em.get_state())["vram"], np.uint8)
        dep, (dx, dy) = self.areas[W(E["TA_AR"])][5], self.areas[W(E["TA_AR"])][4]
        self.n += 1
        ov = {}
        for k in range(3):
            c, col, row, _s = (s16(W(self.tv + 104 + 8 * k + 2 * j)) for j in range(4))
            for n in range(W(E["TD_NFCV"])):
                if c >= 0 and W(E["TD_FC"] + 4 * n) == 0x4001 + k:
                    n = n * 16 + 273 + W(E["TD_BASE"]) if n < 8 else 1974 + 16 * (n - 8)
                    ov[c] = (col, row, n)
        keys = set()
        for n in range(W(self.tv)):
            x, y, lift, c = (s16(W(self.tv + 24 + 8 * n + 2 * j)) for j in range(4))
            S, L = (x + 8 >> 4) + (y + 8 >> 4), max((lift >> 3) - 1, 0)
            col, row = x - y + 4 >> 3, (x + y >> 1) - lift - 10 >> 3
            o = ov.get(c)
            if c == W(self.tv + 4) and (W(E["TA_CTL"]) or W(E["TD_QUANT"])):
                o = (s16(W(E["TA_OVX"])) >> 3, s16(W(E["TA_OVY"])) >> 3, 1958) if W(E["TA_OVOK"]) else None
            rr, cc = np.arange(row, row + 4) + dy, np.arange(col, col + 4) + dx
            f = np.zeros((4, 4, 64), np.int64)
            a = (rr >= 0) & (rr < dep.shape[0])
            b = (cc >= 0) & (cc < dep.shape[1])
            f[np.ix_(a, b)] = dep[np.ix_(rr[a], cc[b])]
            want = ((f >> 4) > S - rr[:, None, None] + DREL) & ((f & 15) > L)
            got = np.zeros_like(want)
            pl = np.zeros((4, 4, 64), np.uint8)     # the plane's own pixels
            for j in range(4):
                for q in range(4):
                    p = 2 * ((row + j & 31) * 64 + (col + q & 63))
                    t = (int(vr[p]) << 8 | int(vr[p + 1])) & 0x7FF
                    b8 = vr[32 * t:32 * t + 32]
                    pl[j, q] = np.stack([b8 >> 4, b8 & 15], 1).ravel()
            if o and o[:2] == (col, row):
                b8 = vr[32 * o[2]:32 * o[2] + 512].reshape(4, 4, 32).transpose(1, 0, 2)
                got = np.stack([b8 >> 4, b8 & 15], 3).reshape(4, 4, 64) > 0
            want &= pl > 0
            self.seen += bool(want.any())
            d = int((want != got).sum())
            if d > 0:
                k = (c, col, row, S, L)
                keys.add(k)
                self.late[k] = self.late.get(k, 0) + 1
                if self.late[k] == LATE:
                    self.bad.append((i, "char %d" % c, (x / 16, y / 16), "S %d L %d" % (S, L),
                                     "want %d got %d px" % (want.sum(), got.sum())))
        self.late = {k: v for k, v in self.late.items() if k in keys}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("rom", nargs="?", default=str(REPO / "build" / "rop-topdown-8m.rom"))
    ap.add_argument("--shots")
    a = ap.parse_args()
    rom = bytearray(Path(a.rom).read_bytes())
    rom[DOORS + 300:DOORS + 310] = rom[DOORS + 1950:DOORS + 1960]
    tmp = Path(tempfile.mkdtemp()) / "church.md"
    tmp.write_bytes(rom)
    subprocess.run([sys.executable, str(REPO / "tools/checksum.py"), "fix-all", str(tmp), str(tmp)],
                   check=True, capture_output=True)
    chk = Check()
    md = MD(str(tmp))
    f = 0
    for n, p in parse_route(REPO / "tools/playtest_route_orig.txt"):
        for _ in range(n):
            if f < 3290:
                md.step(p)
                f += 1

    def step(p):
        md.step(p)
        chk.frame(md, md.n)

    def go(d, ax, val, slot):
        for _ in range(900):
            r = md.ram()
            if w(r, slot + 2 * ax) == val:
                break
            step(d)
        else:
            sys.exit("stuck: %s %d" % (d, val))
        for _ in range(40):
            step("")

    for d, ax, val in (("U", 1, 117), ("R", 0, 117), ("U", 1, 113)):
        go(d, ax, val, 0xFF02C0)
    for p, n in (("L", 40), ("B", 30), ("", 800)):
        for _ in range(n):
            if p and w(md.ram(), 0xFF0E98) != 0xFFFF:
                break
            step(p)
    assert w(md.ram(), 0xFF0E98) == 159, "not in the church"
    for k, (d, ax, val) in enumerate(WALK):
        go(d, ax, val, 0xFF02F4)
        if a.shots:
            Path(a.shots).mkdir(exist_ok=True)
            save_png(md.screen(), str(Path(a.shots) / ("%02d_%s%d.png" % (k, "xy"[ax], val))))
    print("frames checked %d, figures behind something %d" % (chk.n, chk.seen))
    for b in chk.bad[:20]:
        print("bad", *b)
    print("occlusion  %s" % ("%d hits" % len(chk.bad) if chk.bad else "ok"))
    return 1 if chk.bad or not chk.seen else 0


if __name__ == "__main__":
    sys.exit(main())
