#!/usr/bin/env python3
"""Check patches/gfxz/inflate.s on the 68000 (#337): a test ROM inflates
every record of the three $DD5C tables, recoded as raw DEFLATE, and
writes a checksum of each; the emulator's RAM is compared with Python.

  python3 tools/gz_test.py        (prints records equal / different)
"""
import struct
import subprocess
import sys
import zlib
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / 'tools'))
from build_assets import TABLES, read_table  # noqa: E402
from extract_text import dd5c_decompress  # noqa: E402
import md_run  # noqa: E402

OUT = REPO / 'build' / 'gztest'


def deflate(data):
    best = None
    for lvl in (9,):
        for mem in (9, 8):
            for strat in (zlib.Z_DEFAULT_STRATEGY, zlib.Z_FILTERED):
                c = zlib.compressobj(lvl, zlib.DEFLATED, -15, mem, strat)
                z = c.compress(data) + c.flush()
                if best is None or len(z) < len(best):
                    best = z
    return best


def records(rom):
    for name, (tb, b0, n) in TABLES.items():
        for i, (o, ln, used) in read_table(rom, tb, b0, n).items():
            d, _ = dd5c_decompress(rom, b0 + o, max_out=200000)
            yield name, i, d


def fletcher(d):
    s1 = s2 = 0
    for b in d:
        s1 = (s1 + b) & 0xFFFF
        s2 = (s2 + s1) & 0xFFFF
    return s2 << 16 | s1


def main():
    rom = (REPO / 'rop-original.gen').read_bytes()
    recs = list(records(rom))
    OUT.mkdir(parents=True, exist_ok=True)
    blob = bytearray()
    tab = bytearray()
    for name, i, d in recs:
        z = deflate(d)
        tab += struct.pack('>LL', len(blob), len(d))
        blob += z
        blob += b'\0' * (len(blob) & 1)
    (OUT / 'recs.bin').write_bytes(bytes(blob))
    (OUT / 'tab.bin').write_bytes(bytes(tab))
    src = OUT / 'gztest.s'
    src.write_text(f"""
GZW	equ $FF0100
NREC	equ {len(recs)}
	org 0
	dc.l $00FFFE00,start
	dcb.l 28,def
	dc.l vint
	dcb.l 33,def
	org $100
	dc.b "SEGA MEGA DRIVE "
	dc.b "(C)RPKT 2026.DEC"
	dcb.b 96,32
	dc.b "GM 00000000-00"
	dc.w 0
	dc.b "J               "
	dc.l 0,$3FFFFF,$FF0000,$FFFFFF
	dcb.b 64,32
	dc.b "JUE             "
	org $200
def:	rte
vint:	movem.l	d0/a0,-(a7)		; profile: the interrupted PC
	move.l	10(a7),d0
	sub.l	#gz_inflate,d0
	bcs.s	.o
	lsr.l	#3,d0
	cmpi.l	#512,d0
	bcc.s	.o
	add.w	d0,d0
	lea	$FFD000,a0
	addq.w	#1,(a0,d0.w)
.o:	movem.l	(a7)+,d0/a0
	rte
start:	move.w	#$2700,sr
	move.b	$A10001,d0
	andi.b	#$0F,d0
	beq.s	.t
	move.l	#'SEGA',$A14000
.t:	move.w	#$8004,$C00004
	move.w	#$8174,$C00004
	move.w	#$2000,sr
	lea	tab,a4
	lea	$FFC000,a5		; results: checksum per record
	move.w	#NREC-1,d5
.r:	lea	recs,a0
	adda.l	(a4)+,a0
	move.l	(a4)+,d4		; length
	lea	$FF1000,a1
	bsr.w	gz_inflate
	lea	$FF1000,a1		; Fletcher-16 pair
	moveq	#0,d1
	moveq	#0,d2
	moveq	#0,d0
	subq.l	#1,d4
.s:	move.b	(a1)+,d0
	add.w	d0,d1
	add.w	d1,d2
	subq.l	#1,d4
	bpl.s	.s
	swap	d2
	move.w	d1,d2
	move.l	d2,(a5)+
	dbra	d5,.r
	move.l	#$600DF00D,$FFBFF0
.h:	bra.s	.h
	include "{REPO / 'patches/topdown/inflate.s'}"
	even
tab:	incbin "{OUT / 'tab.bin'}"
recs:	incbin "{OUT / 'recs.bin'}"
""")
    r = subprocess.run([str(REPO / 'tools/vasm/vasmm68k_mot'), '-Fbin', '-m68000', '-no-opt',
                        '-L', str(OUT / 'gztest.lst'), '-o', str(OUT / 'gztest.bin'), str(src)],
                       capture_output=True, text=True)
    if r.returncode:
        print(r.stdout[-2000:], r.stderr[-2000:])
        sys.exit(1)
    b = (OUT / 'gztest.bin').read_bytes()
    b += b'\xff' * (-len(b) % 0x20000)
    (OUT / 'gztest.rom').write_bytes(b)
    m = md_run.MD(str(OUT / 'gztest.rom'))
    for f in range(6000):
        m.step()
        if md_run.w(m.ram(), 0xFFBFF0) == 0x600D:
            break
    ram = m.ram()
    ok = bad = 0
    for k, (name, i, d) in enumerate(recs):
        got = int.from_bytes(bytes(ram[0xC000 + 4 * k:0xC004 + 4 * k]), 'big')
        if got == fletcher(d):
            ok += 1
        else:
            bad += 1
            if bad < 10:
                print('different', name, i, len(d))
    lst = (OUT / 'gztest.lst').read_text()
    import re
    labs = sorted((int(m.group(1), 16), m.group(2)) for m in re.finditer(r'^([0-9A-F]{8}) (gz_\w+)$', lst, re.M))
    g0 = dict((n, a) for a, n in labs)['gz_inflate']
    h = [int.from_bytes(bytes(ram[0xD000 + 2 * k:0xD002 + 2 * k]), 'big') for k in range(512)]
    top = sorted(range(512), key=lambda k: -h[k])[:12]
    print('hot (offset in gz_inflate, samples):', [(hex(8 * k), h[k]) for k in top])
    names = sorted((a - g0, n) for a, n in labs if a >= g0)
    agg = {}
    for k in range(512):
        n = [nm for o, nm in names if o <= 8 * k][-1]
        agg[n] = agg.get(n, 0) + h[k]
    print('by routine:', agg, 'total samples', sum(h))
    print('frames', f, 'records equal', ok, 'different', bad, 'deflate bytes', len(blob))


if __name__ == '__main__':
    main()
