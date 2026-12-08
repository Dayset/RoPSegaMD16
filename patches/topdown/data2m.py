"""Second-megabyte payload of the topdown feature (2 MB builds only):
the fast terrain streams of the smooth iso view (#266), at ISOFAST, and in
KIT builds (ROP_DEFINES has KIT) the art kit after them, at KITA (#339)."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import iso_fast_streams  # noqa: E402

OFFSET = 0x100000
KITA = 0x199720             # = KITA in feature.s


def build(rom: bytes) -> bytes:
    out = iso_fast_streams.build(rom)
    if "KIT=1" in os.environ.get("ROP_DEFINES", "").split():
        import kit_blob
        assert OFFSET + len(out) <= KITA, hex(OFFSET + len(out))
        out += b"\xff" * (KITA - OFFSET - len(out)) + kit_blob.blob()
    return out
