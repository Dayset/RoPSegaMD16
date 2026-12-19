#!/usr/bin/env python3
"""Tests for the original view's fast terrain streams
(tools/tile_fast_streams.py). Need rop-original.gen; skip without it.

Runs standalone: python3 tools/tests/test_tile_fast_streams.py
"""
import random
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import iso_fast_streams as iso  # noqa: E402
import tile_fast_streams as F  # noqa: E402
from e358 import E358  # noqa: E402

ROM = Path(__file__).resolve().parent.parent.parent / "rop-original.gen"


def test_model_matches_port():
    if not ROM.is_file():
        print("SKIP test_model_matches_port (no ROM)")
        return
    rom = ROM.read_bytes()
    blob, isob, e = F.build(rom), iso.build(rom), E358(rom)
    assert blob[:4] == b"TFST" and F.TFAST + len(blob) <= 0x1F0000
    rng, n = random.Random(358), 0
    while n < 300:
        s, path = rng.randrange(944), rng.randrange(2)
        xlo, xhi = struct.unpack_from(">hh", blob, F.HDR + 64 * s + 32 * path)
        if xlo > xhi:
            continue
        x, d1 = rng.randint(xlo, xhi + 1), rng.randrange(-22, 60)
        r1, r2, st = bytearray(65536), bytearray(65536), bytearray(4)
        if not F.model_call(blob, isob, rom, s, x, d1 & 0xFFFF, path, r2, st):
            continue
        e.call(s, x, d1 & 0xFFFF, path, r1)
        lp = F.last_push(e, s, x, d1, path)
        assert r1 == r2 and (lp is None or bytes(st) == lp), (s, path, x, d1)
        n += 1


if __name__ == "__main__":
    test_model_matches_port()
    print("ok")
