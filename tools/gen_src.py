#!/usr/bin/env python3
"""gen_src.py — generate disasm/src/rop.s from Ghidra's verified body ranges (issue #012).

Inputs:  disasm/ghidra/function_bodies.txt  (RANGE entry start end_inclusive)
         rop-original.gen                    (the user's 1 MB ROM dump)
         tools/vasm/vasmm68k_mot             (tools/install_vasm.sh)
Output:  disasm/src/rop.s                    (generated; do not hand-edit)

Rules:
  * Outside Ghidra body ranges everything is data: `incbin` slices of the ROM.
  * Inside a body range each instruction is either a real mnemonic or a raw `dc.w`
    fallback. A mnemonic is used only if vasm assembles it, placed at its real ROM
    address, to exactly the original bytes (checked for every instruction in one run,
    via the assembler listing).
  * Branch and pc-relative targets that are instruction starts or data positions get
    labels (`FUN_xxxxxx` for function entries, `Lxxxxxx` otherwise); data slices are
    split at them.
  * Non-flow absolute operands (`$hex` with a `.l`/`.w` suffix) that point at ROM
    data positions get `Lxxxxxx` labels too, as do immediates (`#$hex`) that load
    a ROM address into an address register (step 1, #16); other immediates,
    displacements, pc-relative operands, and RAM/hardware addresses stay numeric.
  * The whole file is then checked by tools/verify_rebuild.py (byte-identity gate).
"""
import csv
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import capstone

ROM = Path("rop-original.gen")
TABLES_CSV = Path("disasm/tables.csv")  # structured data tables (#14): start,end,prefix,words_per_record
BODIES = Path("disasm/ghidra/function_bodies.txt")
OUT = Path(os.environ.get("ROP_SRC", "disasm/src/rop.s"))  # shift test writes elsewhere (#16 item 3)
VASM = Path("tools/vasm/vasmm68k_mot")
ROM_SIZE = 0x100000
Z80_START, Z80_END = 0x0EBB6E, 0x0ED0E4  # sound driver blob, end exclusive (#78)
EQUATES = Path("disasm/src/equates.s")  # generated: RAM/hardware equates (#16 item 2)
RAM_CSV = Path("disasm/symbols/ram.csv")  # docs-named RAM rows; the rest get ram_sys_<addr>
# Mega Drive hardware registers (standard map). Z80 RAM window $A00000+ is the 68k<->Z80 mailbox (docs/sound.md §13).
HW_NAMES = {
    0xA10001: "sys_version", 0xA10003: "pad_port1_data", 0xA10005: "pad_port2_data",
    0xA10007: "pad_ext_data", 0xA10009: "pad_port1_ctrl", 0xA1000B: "pad_port2_ctrl",
    0xA1000D: "pad_ext_ctrl", 0xA11100: "z80_busreq", 0xA11200: "z80_reset",
    0xC00000: "vdp_data", 0xC00004: "vdp_ctrl", 0xC00008: "vdp_hvcounter",
    0xA000DA: "z80_mailbox_da", 0xA000E6: "z80_mailbox_e6",  # docs/sound.md §13 (tier 0 names)
    0xA10008: "pad_port1_reg08", 0xA1000C: "pad_port2_reg0c",  # IO registers, role not read (tier 0)
}
# Vector-table entries that hold code addresses (#16 item 1). Each is emitted as a label, so a shift moves it.
VEC_PTR = {0x4: 0x200, 0x70: 0x1270, 0x78: 0x1272}  # reset PC; HBlank; VBlank handler
# Terrain dispatch table (#16): 256 x u32 big-endian code pointers at $00DF58-$00E357.
# Consumer map_terrain_tile_lookup ($00E358) pushes the entry directly as a jump target
# (move.l (a6,d2.w),-(a7) + rts, no base added), so each entry is emitted as a dc.l label.
JUMP_TABLE = 0xDF58
JUMP_TABLE_END = 0xE358  # exclusive
# Song streams (#307 phase 4): the 19 physical rows of class `snd-songs` /
# `snd-song-11` in disasm/regions.csv (76,726 B), each starting exactly at a
# song start. Logical spans (docs/sound.md section 7.1; tools/song_check.py,
# song 20 from section 7.1) total 79,104 B because they overlap each other
# and the 4-byte end-pointer prefixes between rows (song 20 at $ED4F4 sits
# inside song 0's span; song 17's tail runs into the SFX records at $FCAE2,
# which win that range). Rows are therefore emitted once each, never per
# logical song: events are parsed with the section 6 grammar from the row's
# own song, and the final segment a row cuts off (17 of 19 rows; only songs
# 11 and 20 end on a segment boundary) is a verbatim tail line, documented
# as truncated by the next region (the next song's ptr prefix, or the SFX
# records after song 17). (index, start, logical length, ends)
SONGS = [
    (0, 0x0ED0E8, 1280, False), (1, 0x0EDDBA, 4608, False),
    (2, 0x0ED4FE, 2304, False), (3, 0x0EEF8C, 3328, False),
    (4, 0x0EFBC8, 3072, False), (5, 0x0FA926, 5120, False),
    (6, 0x0F0C32, 6912, False), (7, 0x0F26CC, 4096, False),
    (8, 0x0F363E, 256, True), (9, 0x0F36AC, 6912, False),
    (10, 0x0F5182, 3328, False), (11, 0x00692E, 12800, False),
    (12, 0x0F5DAE, 2816, False), (13, 0x0F6844, 10240, False),
    (14, 0x0F900A, 3072, False), (15, 0x0F9B38, 3584, False),
    (16, 0x0F075E, 1280, True), (17, 0x0FBC7C, 3840, False),
    (20, 0x0ED4F4, 256, True),
]
# LZSS graphics streams (#307 phase 2): $DD5C records in the two graphics
# record tables (10-byte entries: u32 big-endian data offset, u32
# big-endian decompressed length, u16 type 1; offsets relative to the data
# base; a record's compressed length is implicit from the next record's
# offset). A stream is a u32 little-endian decompressed length, then mask
# bytes, bits LSB-first: bit=1 literal (1 byte), bit=0 match (2 bytes:
# offset = b1 | ((b2 & 0xF0) << 4), length = (b2 & 0x0F) + 3). The $96120
# table's records 32, 55, 59, 61 are text streams (Book of Nexus, Book of
# Buc, title credits, bestiary — they decode to real text and their starts
# are exactly the text-dd5c-stream rows in regions.csv), structured
# with the text marker in phase 5; the other 58 records + all 90 $B86AE records are
# graphics. (record table, record count, data base, data end exclusive,
# text record indices, tag)
LZSS = [
    (0x096120, 62, 0x09638C, 0x0B86AE, (32, 55, 59, 61), "96120"),
    (0x0B86AE, 90, 0x0B8A32, 0x0CC9D8, (), "b86ae"),
]
# Map-chunk streams (#307 phase 3): the 252 chunk tilemaps in the $DD5C
# record table at $43850 (10-byte entries: u32 big-endian data offset, u32
# big-endian decompressed length, u16 type 1; offsets relative to the data
# base $44228; a record's compressed length is implicit from the next
# record's offset). A stream is a u32 little-endian decompressed length,
# then mask bytes, bits LSB-first: bit=1 literal (1 byte), bit=0 match
# (2 bytes: offset = b1 | ((b2 & 0xF0) << 4), length = (b2 & 0x0F) + 3).
# Decompressed: 99 x 2048 B (32x32 tiles, recs 0-76 and 230-251) and
# 153 x 242 B (11x11 tiles, recs 77-229) packed tile-type + flags words
# (docs/maps.md; tools/decode_chunks.py verifies all 252).
# (record table, record count, data base, data end exclusive)
CHUNK = (0x043850, 252, 0x044228, 0x05EDC4)
# Terrain streams (#307 phase 1): the two $E358 stream families. A stream is
# a run of records — opcode byte + hi(opcode) payload bytes — closed by a $00
# terminator (the reader's skip-walk; docs/terrain-stream-decoding.md, verified
# by tools/terrain_stream_check.py). Stream spans come from the u32 big-endian
# offset tables, whose entries are relative to $603E4 for both families.
# (region start, region end exclusive, offset table, stream count, family)
TERRAIN = [
    (0x603E4, 0x68352, 0x5F524, 176, 1),
    (0x68352, 0x96120, 0x5F7E4, 768, 2),
]
TERRAIN_BASE = 0x603E4
# Text family + small tables (#307 phase 5): ranges emitted as structured,
# labelled source by emit_text / emit_small_table below, one record per
# dc.b/dc.w line with the decoded content in the comment. The `; text
# $addr` / `; tbl $addr` comment is the accounting marker (coverage_rop.py
# / status.py count these bytes as struct, not incbin), mirroring the
# terrain/lzss/chunk/song markers of phases 1-4. The four $DD5C text
# streams inside the $96120 LZSS family are emitted by emit_lzss with the
# same `; text` marker. (start, end exclusive, kind)
TEXT_RANGES = [
    (0x01150E, 0x011514, "glyph-data"),
    (0x01215E, 0x01225C, "glyph-data"),
    (0x015BB8, 0x015C08, "ascii"),
    (0x0179C6, 0x0179CA, "ascii"),
    (0x01AA60, 0x01ADE4, "order-names"),
    (0x01B446, 0x01B464, "menu-format"),
    (0x01B46E, 0x01B4D2, "glyph-width"),
    (0x023938, 0x023958, "format"),
    (0x023A90, 0x023A9E, "format"),
    (0x029370, 0x02979A, "ascii"),
    (0x0317E2, 0x0318C6, "ascii"),
    (0x0CD430, 0x0CECF0, "name16"),
    (0x0D2EC2, 0x0D601E, "text-records"),
    (0x0D6EBA, 0x0DDBD8, "dictionary"),
    (0x0DDBD8, 0x0E0A18, "dialogue-records"),
    (0x0E0A18, 0x0EB772, "word-arrays"),
]
# Small tables with a documented record grammar (regions.csv doc_refs),
# emitted one record per line. (start, end exclusive, kind)
SMALL_TABLES = [
    (0x0197B0, 0x019F90, "map-object"),
    (0x019F90, 0x01A5B8, "menu-screen"),
    (0x01AE98, 0x01B298, "word-lookup"),
    (0x0433C0, 0x043850, "lut-nibble"),
    (0x05EDC4, 0x05F524, "terrain-grid"),
    (0x05F524, 0x0603E4, "terrain-offsets"),
    (0x0CECF0, 0x0CF1AC, "entity-spawn"),
    (0x0D1D00, 0x0D2EC2, "world-location"),
    (0x0D601E, 0x0D63E4, "enemy"),
    (0x0D63E4, 0x0D66A0, "location-song"),
]
# Confirmed pointer tables (#281): 4-byte absolute longs in disasm/regions.csv
# rows of class `ptr-table` (the 19 song end-pointer prefixes). Each row's
# long is read from the ROM and its target added to label_addrs, so the
# entry is emitted as `dc.l label` and relocates with a shift.
REGIONS_CSV = Path("disasm/regions.csv")
SHIFT = int(os.environ.get("SHIFT", "0"), 0)  # shift test (#16 item 3): padding inserted before the code at $200
SHIFT_AT = 0x200
HDR_SUM = 0x18E    # header checksum word, a symbol set by build/checksum.inc (#16)
RUNTIME_IMM = 0xFD098  # runtime self-check immediate, a symbol too (#16)
RUNTIME_CMP = 0xFD096  # the cmpi.l instruction itself (its listing comment)
RUNTIME_ORIG = 0x8F33608C  # value in the original ROM; the generator only needs to find it once
TARGET_RE = re.compile(r"\$([0-9a-fA-F]+)")
ABS_OP_RE = re.compile(r"^\$([0-9a-fA-F]+)(\.[lwb])?$")


def split_operands(op):
    """Split an op_str on top-level commas (commas inside parentheses don't split)."""
    parts, cur, depth = [], "", 0
    for ch in op:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    if cur:
        parts.append(cur)
    return [p.strip() for p in parts]


def abs_operands(op):
    """Absolute-address operands of a non-flow instruction: {operand index: value}.

    Only a bare `$hex` operand (with an optional `.l`/`.w` size suffix) counts.
    Immediates (`#$..`), displacements (`$xx(An)`), and pc-relative operands are
    excluded — those must stay numeric. The caller decides which values are
    labellable (ROM data positions); the rest stay numeric.
    """
    refs = {}
    for idx, operand in enumerate(split_operands(op)):
        if operand.startswith("#") or "(pc" in operand or "(" in operand:
            continue
        m = ABS_OP_RE.match(operand)
        if m:
            refs[idx] = int(m.group(1), 16)
    return refs


IMM_OP_RE = re.compile(r"^#\$([0-9a-fA-F]+)$")
IMM_PTR_MNEMS = {"movea", "adda", "suba", "cmpa"}  # address-register operations


def imm_pointer_operands(mnem, op):
    """Immediate operands `#$hex` that are ROM addresses: {operand index: value}.

    Only immediates that load/compute a ROM address into an address register
    count (step 1, #16): movea/adda/suba/cmpa, or `move` with an a0-a7
    destination. Two exclusions keep constants numeric:
      * values < $1000 are struct offsets / small counts, not addresses
        (e.g. `adda.l #$2c,a0`, `movea.w #$4,a3`);
      * immediates into data registers are values, not pointers
        (e.g. `move.l #$10000,d1` — a 65536 size, not an address).
    The caller applies the same ROM/not-in-code filter as for abs_operands.
    """
    base = mnem.split(".")[0]
    parts = split_operands(op)
    if len(parts) != 2:
        return {}
    refs = {}
    for idx, operand in enumerate(parts):
        if idx != 0 or not operand.startswith("#"):
            continue
        m = IMM_OP_RE.match(operand)
        if not m:
            continue
        v = int(m.group(1), 16)
        if v < 0x1000:
            continue
        dest = parts[-1]
        if base in IMM_PTR_MNEMS or (base == "move" and re.match(r"^a[0-7]$", dest)):
            refs[idx] = v
    return refs


def load_names():
    """Routine names from disasm/symbols/*.csv (addr,name,tier,note). Names must be unique."""
    import csv
    names = {}
    for path in sorted([*Path('disasm/symbols').glob('code_*.csv'), Path('disasm/symbols/extra.csv'), Path('disasm/symbols/auto.csv')]):
        with path.open(newline="") as fh:
            for row in csv.DictReader(fh):
                addr = int(row["addr"], 16)
                name = row["name"]
                if name in names.values():
                    raise SystemExit(f"duplicate routine name {name} ({path})")
                if addr in names:
                    raise SystemExit(f"duplicate address 0x{addr:06X} ({path})")
                names[addr] = name
    return names


EXTRA_RANGES = Path("disasm/ghidra/extra_ranges.txt")


def load_ranges():
    rows = []
    sources = [BODIES] + ([EXTRA_RANGES] if EXTRA_RANGES.exists() else [])
    for src in sources:
        for line in src.read_text().splitlines():
            if line.startswith("RANGE "):
                _, entry, start, end = line.split()
                rows.append((int(start, 16), int(end, 16), int(entry, 16)))
    rows.sort()
    merged = []
    for start, end, entry in rows:
        if merged and start <= merged[-1][1]:
            prev = merged[-1]
            merged[-1] = (prev[0], max(prev[1], end), prev[2])
        else:
            merged.append((start, end, entry))
    return merged


def decode(md, rom, start, end):
    """Instructions in [start, end] as (addr, size, mnemonic, op_str); tail bytes not decoded."""
    out = []
    pos = start
    for i in md.disasm(bytes(rom[start:end + 1]), start):
        out.append((i.address, i.size, i.mnemonic, i.op_str))
        pos = i.address + i.size
    return out, pos


BRANCHES = {"bra", "bsr", "bhi", "bls", "bcc", "bcs", "bhs", "blo", "bne", "beq", "bvc", "bvs",
            "bpl", "bmi", "bge", "blt", "bgt", "ble", "jmp", "jsr"}
DBRANCHES = {"dbt", "dbf", "dbra", "dbhi", "dbls", "dbcc", "dbcs", "dbne", "dbeq", "dbvc", "dbvs",
             "dbpl", "dbmi", "dbge", "dblt", "dbgt", "dble"}


def is_flow(mnem, op):
    """Branch, jump, or pc-relative operand: the only operands whose hex may become a label.

    Capstone's mnemonic carries the size suffix (bne.b, bra.w, bsr.b), while the
    BRANCHES/DBRANCHES sets hold bare names, so strip the suffix before matching;
    otherwise every suffixed conditional branch is missed and its target stays raw.
    """
    base = mnem.split(".")[0]
    return base in BRANCHES or base in DBRANCHES or "(pc" in op


BITOPS = {"btst", "bset", "bclr", "bchg"}


ABS_LONG = re.compile(r"\$([0-9a-f]{6})\.l\b")


def apply_equates(text):
    """Name every RAM/hardware absolute long operand (#16 item 2). Writes disasm/src/equates.s."""
    named = {}
    if RAM_CSV.exists():
        with RAM_CSV.open(newline="") as fh:
            for r in csv.DictReader(fh):
                named[int(r["addr"], 16)] = r["name"]
    code_lines = [l.split(";", 1)[0] for l in text.splitlines() if l.startswith("\t") and not l.startswith(("\t;", "\tincbin", "\tdc.", "\tdcb", "\tinclude", "\tsection", "\txdef"))]
    used = {int(m.group(1), 16) for l in code_lines for m in ABS_LONG.finditer(l) if int(m.group(1), 16) >= 0xA00000 or int(m.group(1), 16) >= 0xFF0000}
    table = {}
    for a in used:
        if a >= 0xFF0000:
            table[a] = named.get(a, f"ram_sys_{a:06x}")
        elif a in HW_NAMES:
            table[a] = HW_NAMES[a]
    EQUATES.write_text("\n".join(f"{n}\tequ\t${a:06X}" for a, n in sorted(table.items())) + "\n")
    def sub(m):
        v = int(m.group(1), 16)
        return f"{table[v]}.l" if v in table else m.group(0)
    lines = text.splitlines()
    for i, l in enumerate(lines):
        if l.startswith("\t") and not l.startswith(("\t;", "\tincbin", "\tdc.", "\tdcb", "\tinclude", "\tsection", "\txdef")):
            code, sep, com = l.partition(";")
            lines[i] = ABS_LONG.sub(sub, code) + sep + com
    return "\n".join(lines) + "\n"


def abs_text(mnem, op):
    # vasm rejects a size suffix on bit operations: the size is implied (.b on memory, .l on Dn)
    if mnem.split(".")[0] in BITOPS:
        mnem = mnem.split(".")[0]
    return f"{mnem} {op.replace(', ', ',')}".strip()


def verify_all(cands, rom):
    """cands: {addr: text}. Return addresses whose text assembles, placed at addr, to the ROM bytes.

    One assembler run per instruction: vasm's binary output cannot hold several
    org-placed sections at once. About 2 ms per run.
    """
    ok = set()
    with tempfile.TemporaryDirectory() as d:
        src = Path(d) / "i.s"
        obj = Path(d) / "i.bin"
        for addr, text in sorted(cands.items()):
            src.write_text(f"\tsection t,code\n\torg ${addr:X}\n\t{text}\n")
            r = subprocess.run([str(VASM), "-Fbin", "-m68000", "-no-opt", "-o", str(obj), str(src)],
                               capture_output=True, text=True)
            if r.returncode != 0 or not obj.exists():
                continue
            # obj holds the section from its origin; compare only the instruction bytes
            data = obj.read_bytes()
            n = len(data)
            if n and data == bytes(rom[addr:addr + n]):
                ok.add(addr)
    return ok


def main():
    global NAMES
    NAMES = load_names()
    rom = ROM.read_bytes()
    assert len(rom) == ROM_SIZE, "rop-original.gen must be the 1 MB dump"
    ranges = load_ranges()
    md = capstone.Cs(capstone.CS_ARCH_M68K, capstone.CS_MODE_M68K_000)

    # 1. decode all code ranges
    code = []   # (start, end, [insns], tail_start)
    insn_starts = set()
    for start, end, entry in ranges:
        insns, tail = decode(md, rom, start, end)
        code.append((start, end, entry, insns, tail))
        insn_starts.update(a for a, _, _, _ in insns)

    # 2. candidate mnemonics (with absolute targets), verified in one assembler run
    cands = {}
    for start, end, entry, insns, tail in code:
        for addr, size, mnem, op in insns:
            if "(pc)" in op or "pc)" in op or is_flow(mnem, op):
                pass
            if size % 2:
                continue
            cands[addr] = abs_text(mnem, op)
    ok = verify_all(cands, rom)
    # Indexed pc-relative jumps jmp d8(pc,Xn): vasm measures a "$addr(pc)" target from the
    # instruction's own address, so the displacement is written explicitly as "*+N", where
    # N = d8 + 2 (* is the instruction address). N comes from the extension word in the ROM.
    alt = {}
    for start, end, entry, insns, tail in code:
        for addr, size, mnem, op in insns:
            if mnem == "jmp" and "(pc," in op and size == 4:
                ext = rom[addr + 2]
                d8 = ext - 256 if ext >= 128 else ext
                index = op.split("(pc,", 1)[1]
                alt[addr] = f"jmp *{d8 + 2:+d}(pc,{index}"
    alt_ok = verify_all(alt, rom)
    texts = {a: alt[a] for a in alt_ok}
    ok |= alt_ok

    # 3. label targets for converted instructions that reference another address
    targets = set()
    converted = {}
    abs_refs = {}   # addr -> {operand index: target} for non-flow absolute operands
    for start, end, entry, insns, tail in code:
        for addr, size, mnem, op in insns:
            if addr in alt_ok:
                converted[addr] = True
            elif addr in ok and is_flow(mnem, op):
                tgt = set(int(m.group(1), 16) for m in TARGET_RE.finditer(op))
                # only label targets we can place: instruction starts or data positions
                if all((t in insn_starts) or (t < ROM_SIZE and not any(s <= t <= e for s, e, *_ in code))
                       for t in tgt):
                    targets |= tgt
                    converted[addr] = True
                else:
                    converted[addr] = False
            elif addr in ok:
                converted[addr] = True
                # non-flow: absolute operands pointing at ROM data get labels too.
                # Only the collected operands are ever rewritten (step 3b); an
                # instruction with a RAM/hardware operand stays converted and
                # that operand stays numeric.
                # A .w absolute operand is NEVER a ROM pointer (#280): it is a
                # 16-bit value (ROM is 1 MB, so pointers are .l here) — the
                # observed .w uses are VRAM plane bases ($1000 window, $2000
                # plane A, pushed by pea.l to gfx_tilemap_fill /
                # gfx_set_tile_vram_addr) and EEPROM offsets ($1/$2/$7E).
                # Labelling one moves it with the shift and displaces the
                # plane fill/draw by SHIFT in VRAM (grey stripe, frame 430).
                refs = {}
                for i, t in abs_operands(op).items():
                    m = ABS_OP_RE.match(split_operands(op)[i])
                    if m and m.group(2) == ".w":
                        continue
                    if t < ROM_SIZE and not any(s <= t <= e for s, e, *_ in code):
                        refs[i] = t
                # immediates that are ROM addresses (step 1, #16): pointer loads
                # into address registers; small offsets / data-register values
                # stay numeric (see imm_pointer_operands).
                for i, t in imm_pointer_operands(mnem, op).items():
                    if t < ROM_SIZE and not any(s <= t <= e for s, e, *_ in code):
                        refs[i] = t
                if refs:
                    abs_refs[addr] = refs
            else:
                converted[addr] = False

    # 3a. computed-jump targets (#8): a dispatch is
    #   cmp.l #N,dX ; bcc default ; ... ; move.w T(pc,d0.w),d0 ; jmp *+2(pc,d0.w)
    # with N table entries at T, each a signed word offset from the jmp's extension word
    # (jmp address + 2). Each target that lands on a decoded instruction start is labelled.
    # Entries that do not land on an instruction start are counted and left unlabelled.
    dispatch_ok, dispatch_bad = set(), 0
    for start, end, entry, insns, tail in code:
        for i, (addr, size, mnem, op) in enumerate(insns):
            if not (mnem == "jmp" and "(pc," in op and size == 4):
                continue
            base = count = None
            for j in range(i - 1, max(-1, i - 8), -1):
                pa, ps, pm, po = insns[j]
                pm = pm.split(".")[0]
                po = po.replace(" ", "")
                if base is None and pm == "move" and "(pc,d0.w),d0" in po and ps == 4:
                    m = re.match(r"\$?([0-9A-Fa-f]+)\(pc,d0\.w\),d0", po)
                    if m:
                        base = int(m.group(1), 16)
                elif count is None and pm == "cmp" and po.startswith("#"):
                    m = re.match(r"#\$?([0-9A-Fa-f]+),d0", po)
                    if m:
                        count = int(m.group(1), 16)
                if base is not None and count is not None:
                    break
            if base is None or count is None or count > 256:
                dispatch_bad += 1
                continue
            for k in range(count):
                w = int.from_bytes(rom[base + 2 * k:base + 2 * k + 2], "big", signed=True)
                t = addr + 2 + w
                if t in insn_starts:
                    dispatch_ok.add(t)
                else:
                    dispatch_bad += 1
    targets |= dispatch_ok
    print(f"dispatch targets: {len(dispatch_ok)} labelled, {dispatch_bad} unresolved entries")

    def name(t):
        for _, _, entry, *_ in code:
            pass
        return f"L{t:06X}"

    entry_names = {e for _, _, e, *_ in code}

    def lab(t):
        """One name per address, used for both definitions and references."""
        if t in NAMES:
            return NAMES[t]
        return f"FUN_{t:06x}" if t in entry_names else f"L{t:06X}"

    # 3b. verify the labelled form of each rewritten non-flow instruction assembles
    # to the same bytes (the .l/.w suffix forces the mode; prove it per instruction).
    # A failure reverts that instruction to its numeric operands and drops its
    # targets, so no label is defined that nothing references.
    def verify_labelled(addr, text, size):
        labs = set(re.findall(r"\b(?:FUN_[0-9a-f]{6}|L[0-9A-F]{6})\b", text))
        if not labs:
            return True
        eqs = []
        for lname in sorted(labs):
            v = int(lname[4:] if lname.startswith("FUN_") else lname[1:], 16)
            eqs.append(f"{lname} equ ${v:X}")
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "i.s"
            obj = Path(d) / "i.bin"
            src.write_text("\n".join(eqs) + f"\n\tsection t,code\n\torg ${addr:X}\n\t{text}\n")
            r = subprocess.run([str(VASM), "-Fbin", "-m68000", "-no-opt", "-o", str(obj), str(src)],
                               capture_output=True, text=True)
            if r.returncode != 0 or not obj.exists():
                return False
            data = obj.read_bytes()
            # length must match too: a shorter encoding that happens to share a
            # prefix with the original would otherwise pass the byte compare
            return len(data) == size and data == bytes(rom[addr:addr + size])

    insn_by_addr = {}
    for start, end, entry, insns, tail in code:
        for addr, size, mnem, op in insns:
            insn_by_addr[addr] = (mnem, op, size)

    abs_labelled_text = {}   # addr -> labelled text, for rewrites that verified
    n_abs_labelled = 0
    for addr, refs in list(abs_refs.items()):
        mnem, op, size = insn_by_addr[addr]
        parts = split_operands(op)
        for idx, t in refs.items():
            if parts[idx].startswith("#"):
                # immediate: #$hex -> #Label (the '#' prefix is kept)
                parts[idx] = f"#{lab(t)}"
            else:
                m = ABS_OP_RE.match(parts[idx])
                parts[idx] = f"{lab(t)}{m.group(2) or ''}"
        text = f"{mnem} {','.join(parts)}".strip()
        if verify_labelled(addr, text, size):
            abs_labelled_text[addr] = text
            targets |= set(refs.values())
            n_abs_labelled += len(refs)
        else:
            del abs_refs[addr]

    # 4. emit
    out = [
        "; Rings of Power (Mega Drive, USA/Europe) — GENERATED by tools/gen_src.py.",
        "; Do not hand-edit. Code: Ghidra function bodies (disasm/ghidra/function_bodies.txt).",
        "; Data: incbin slices of rop-original.gen. Gate: tools/verify_rebuild.py.",
        "\tinclude \"disasm/src/equates.s\"\t; RAM and hardware equates (#16 item 2)",
        "\tinclude \"build/checksum.inc\"\t; RUNTIME_SUM, HEADER_SUM (tools/checksum.py inc, #16)",
        "\tsection rom,data",
        "\txdef rom_start",
        "rom_start:",
    ]
    # Build a sorted list of (addr, kind, payload) pieces covering 0..ROM_SIZE.
    pieces = []
    for start, end, entry, insns, tail in code:
        pieces.append((start, "code", (end, entry, insns, tail)))
    pieces.sort()
    pos = 0
    label_addrs = targets | entry_names | set(NAMES) | set(VEC_PTR.values())  # every named address gets a label
    labelled = set()

    # Confirmed pointer tables (#281): each `ptr-table` row in regions.csv is
    # one 4-byte absolute long; its target (read from the ROM) becomes a
    # label address, so the entry is emitted as `dc.l label` below and
    # relocates with a shift. Song starts are 2-aligned, so a row may sit
    # at a 2-aligned address — that is fine for dc.l and for the reader
    # (`move.l -$4(a0)` needs only even alignment).
    ptr_tables = []
    if REGIONS_CSV.exists():
        with REGIONS_CSV.open(newline="") as fh:
            for r in csv.DictReader(fh):
                if r["class"] != "ptr-table":
                    continue
                ps, pe = int(r["start"], 16), int(r["end"], 16) + 1
                assert pe - ps == 4, f"ptr-table row ${ps:06X} is not 4 bytes"
                assert ps % 2 == 0, f"ptr-table row ${ps:06X} not 2-aligned"
                t = int.from_bytes(rom[ps:pe], "big")
                assert t < ROM_SIZE and not any(s <= t <= e for s, e, *_ in code), \
                    f"ptr-table entry ${ps:06X} -> ${t:06X} is not a data address"
                ptr_tables.append((ps, pe))
                label_addrs.add(t)

    # Physical song rows (#307 phase 4): regions.csv rows of class
    # `snd-songs` / `snd-song-11`, keyed by start. Each must start at a
    # song start in SONGS; the rows tile 76,726 B exactly once.
    song_rows = {}
    if REGIONS_CSV.exists():
        with REGIONS_CSV.open(newline="") as fh:
            for r in csv.DictReader(fh):
                if r["class"] in ("snd-songs", "snd-song-11"):
                    song_rows[int(r["start"], 16)] = int(r["end"], 16) + 1
    assert sorted(song_rows) == sorted(start for _, start, _, _ in SONGS), \
        "song rows in regions.csv do not match the SONGS starts"
    assert sum(e - s for s, e in song_rows.items()) == 76726, \
        "song rows do not total 76,726 bytes"

    tables = []
    if TABLES_CSV.exists():
        import csv as _csv
        with TABLES_CSV.open(newline="") as fh:
            for r in _csv.DictReader(fh):
                tables.append((int(r["start"], 16), int(r["end"], 16), r["prefix"], int(r["words_per_record"]), r.get("note") or ""))
    tables.sort()

    def song_segments(idx, start, length):
        """Parse one logical song span into (kind, seg_start, seg_end)
        segments with the docs/sound.md section 6 grammar (the same walk
        tools/song_check.py / tools/song_roundtrip.py perform): a leading
        byte < $80, $8X/$9X 4-byte and $CX 3-byte events, $FC $80 skip to
        the next 256-byte boundary from the song start (bytes in between
        never parsed), $FC other = end plus a dead verbatim tail."""
        end = start + length
        i = start
        segs = []
        if rom[i] < 0x80:
            segs.append(("lead", i, i + 1))
            i += 1
        while i < end:
            b = rom[i]
            hi = b & 0xF0
            if hi in (0x80, 0x90):
                segs.append(("note", i, i + 4))
                i += 4
            elif hi == 0xC0:
                segs.append(("chan", i, i + 3))
                i += 3
            elif b == 0xFC:
                assert i + 1 < end, f"song {idx}: truncated $FC at ${i:06X}"
                if rom[i + 1] == 0x80:
                    rel = i + 2 - start
                    boundary = min(start + ((rel + 255) // 256) * 256, end)
                    segs.append(("skip", i, boundary))
                    i = boundary
                else:
                    segs.append(("end", i, i + 2))
                    if i + 2 < end:
                        segs.append(("tail", i + 2, end))
                    i = end
            else:
                raise AssertionError(f"song {idx}: invalid event byte ${b:02X} at ${i:06X}")
        assert i == end, f"song {idx}: parse ended ${i:06X}, span ends ${end:06X}"
        return segs

    def emit_song_row(idx, start, length, ends, row_end):
        """One physical song row (#307 phase 4) as labelled source:
        `snd_song_NN:` (plus the existing L label code refers to), one
        dc.b line per parsed event, $FC $80 skip / $FC-end tail segments
        verbatim in <=16-byte lines, every segment cut at label addresses
        inside it (13 end-pointer targets land mid-note-event in the
        containing row's parse, 1 inside a skip segment), and the final
        segment the row cuts off as a verbatim tail line documented as
        truncated by the next region. The `; song $addr` comment is the
        accounting marker: coverage_rop.py / status.py count these bytes
        as struct, not incbin."""
        out.append(f"\t; song {idx}: logical span ${start:06X}-${start + length - 1:06X} "
                   f"({length} B, {'ends' if ends else 'loops'}); physical row "
                   f"${start:06X}-${row_end - 1:06X} ({row_end - start} B) (#307 phase 4; docs/sound.md)")
        out.append(f"snd_song_{idx:02d}:")
        if start in label_addrs and start not in labelled:
            out.append(f"{lab(start)}:")
            labelled.add(start)

        def emit_pieces(kind, s, e, note, verbatim=False):
            # Segment piece [s, e) as dc.b lines cut wherever a label
            # address falls inside, so no label is lost: 13 end-pointer
            # targets land mid-note-event in the containing row's own
            # parse, 1 inside a skip segment. Verbatim (skip/tail)
            # pieces are additionally capped at 16 bytes per line.
            cuts = sorted(t for t in label_addrs if s < t < e)
            pos = s
            first = True
            while pos < e:
                nxt = min([e] + [c for c in cuts if c > pos])
                if verbatim:
                    nxt = min(nxt, pos + 16)
                if pos in cuts and pos not in labelled:
                    out.append(f"{lab(pos)}:")
                    labelled.add(pos)
                vals = ",".join(f"${x:02X}" for x in rom[pos:nxt])
                cont = kind + (" verbatim cont" if verbatim else " cont (label cut)")
                out.append(f"\tdc.b {vals}\t; song ${pos:06X} {note if first else cont}")
                first = False
                pos = nxt

        for kind, s, e in song_segments(idx, start, length):
            if s >= row_end:
                break
            truncated = e > row_end
            piece_end = min(e, row_end)
            if s in label_addrs and s not in labelled:
                out.append(f"{lab(s)}:")
                labelled.add(s)
            if truncated:
                what = {"skip": "$FC $80 skip segment", "tail": "$FC-end dead tail"}[kind]
                emit_pieces(kind, s, piece_end,
                            f"truncated {what}: logical segment runs to "
                            f"${e - 1:06X}, row ends ${row_end - 1:06X} (next region wins)")
            elif kind == "lead":
                emit_pieces(kind, s, e, "lead (skipped by song init)")
            elif kind == "note":
                emit_pieces(kind, s, e,
                            f"note ${rom[s]:02X} ch {rom[s] & 0xF} delay ${rom[s + 3]:02X}")
            elif kind == "chan":
                emit_pieces(kind, s, e,
                            f"chan ch {rom[s] & 0xF} param ${rom[s + 1]:02X} delay ${rom[s + 2]:02X}")
            elif kind == "end":
                emit_pieces(kind, s, e, f"end $FC ${rom[s + 1]:02X}")
            elif kind == "skip":
                emit_pieces(kind, s, e,
                            f"skip $FC $80 to ${e:06X} ({e - s} B verbatim, never parsed)",
                            verbatim=True)
            elif kind == "tail":
                emit_pieces(kind, s, e,
                            f"end tail verbatim ({e - s} B dead, past $FC end)",
                            verbatim=True)
    def lzss_groups(s, e, declen):
        """Parse one $DD5C stream [s, e) into mask groups. Returns a list of
        (mask_addr, mask, [(kind, addr, ...), ...]) with kind 'lit' (byte)
        or 'match' (offset, length, raw b1, b2). Asserts the parse produces
        exactly declen bytes and consumes exactly the record span — the
        same walk the decoder (tools/extract_text.py dd5c_decompress)
        performs, so a bad stream fails here instead of emitting garbage."""
        groups = []
        i = s + 4
        out = 0
        while out < declen:
            mask_at, mask = i, rom[i]
            i += 1
            toks = []
            for bit in range(8):
                if out >= declen:
                    break
                if mask & (1 << bit):
                    toks.append(("lit", i, rom[i]))
                    i += 1
                    out += 1
                else:
                    b1, b2 = rom[i], rom[i + 1]
                    off = b1 | ((b2 & 0xF0) << 4)
                    n = (b2 & 0x0F) + 3
                    toks.append(("match", i, off, n, b1, b2))
                    i += 2
                    out += n
                    assert out <= declen, f"lzss stream ${s:06X}: match overshoots declared length"
            groups.append((mask_at, mask, toks))
        assert out == declen, f"lzss stream ${s:06X}: decoded {out} bytes, declared {declen}"
        assert i == e, f"lzss stream ${s:06X}: parse ended ${i:06X}, span ends ${e:06X}"
        return groups

    def emit_lzss(table_at, count, base, dend, text_idx, tag):
        """LZSS graphics streams (#307 phase 2): one label per graphics
        stream, one dc.b line per token — the mask byte, then each literal
        (`lit $xx`) and back-reference (`match off $xxx len n`) on its own
        line, with the u32 LE length prefix as its own line. The `; lzss
        $addr` comment is the accounting marker: coverage_rop.py /
        status.py count these bytes as struct, not incbin. Text records
        use the text marker (phase 5). Record spans come from
        the record table and are asserted to tile the family exactly."""
        recs = []
        for k in range(count):
            off = int.from_bytes(rom[table_at + 10 * k: table_at + 10 * k + 4], "big")
            declen = int.from_bytes(rom[table_at + 10 * k + 4: table_at + 10 * k + 8], "big")
            typ = int.from_bytes(rom[table_at + 10 * k + 8: table_at + 10 * k + 10], "big")
            assert typ == 1, f"lzss record {tag}/{k}: type {typ}, not $DD5C"
            recs.append((off, declen))
        spans = [(base + recs[k][0],
                  base + recs[k + 1][0] if k + 1 < count else dend)
                 for k in range(count)]
        assert spans[0][0] == base and spans[-1][1] == dend, \
            f"lzss family {tag} spans do not tile ${base:06X}-${dend:06X}"
        assert all(spans[k][1] == spans[k + 1][0] for k in range(count - 1)), \
            f"lzss family {tag} spans are not contiguous"
        inner = [t for t in label_addrs if base < t < dend]
        assert not inner, \
            f"labels inside lzss family {tag}: {[hex(t) for t in inner]}"
        text_names = {32: "Book of Nexus", 55: "Book of Buc",
                      59: "title credits", 61: "bestiary"}
        out.append(f"\t; lzss streams ${tag}: {count} records, data base ${base:06X}, "
                   f"{count - len(text_idx)} graphics streams structured here"
                   + (f"; records {', '.join(str(k) for k in text_idx)} are text streams, "
                      f"structured with the text marker (#307 phase 5)" if text_idx else ""))
        if base in label_addrs and base not in labelled:
            out.append(f"{lab(base)}:")
            labelled.add(base)
        for k, (s, e) in enumerate(spans):
            declen = recs[k][1]
            if k in text_idx:
                # $DD5C text stream (#307 phase 5): same token emission as
                # the graphics streams, `; text` marker, decoded name noted.
                out.append(f"text_dd5c_{k}:")
                vals = ",".join(f"${x:02X}" for x in rom[s:s + 4])
                assert int.from_bytes(rom[s:s + 4], "little") == declen, \
                    f"text stream {k}: length prefix != table length"
                out.append(f"\tdc.b {vals}\t; text ${s:06X} dd5c record {k} "
                           f"({text_names.get(k, 'text')}) len {declen} (u32 LE)")
                for mask_at, mask, toks in lzss_groups(s, e, declen):
                    out.append(f"\tdc.b ${mask:02X}\t; text ${mask_at:06X} dd5c mask ${mask:02X} ({len(toks)} tokens)")
                    for tok in toks:
                        if tok[0] == "lit":
                            _, at, b = tok
                            ch = chr(b) if 0x20 <= b <= 0x7E else "."
                            out.append(f"\tdc.b ${b:02X}\t; text ${at:06X} dd5c lit ${b:02X} '{ch}'")
                        else:
                            _, at, off, n, b1, b2 = tok
                            out.append(f"\tdc.b ${b1:02X},${b2:02X}\t; text ${at:06X} dd5c match off ${off:03X} len {n}")
                continue
            out.append(f"lzss_{tag}_{k:03d}:")
            vals = ",".join(f"${x:02X}" for x in rom[s:s + 4])
            assert int.from_bytes(rom[s:s + 4], "little") == declen, \
                f"lzss stream {tag}/{k}: length prefix != table length"
            out.append(f"\tdc.b {vals}\t; lzss ${s:06X} len {declen} (u32 LE)")
            for mask_at, mask, toks in lzss_groups(s, e, declen):
                out.append(f"\tdc.b ${mask:02X}\t; lzss ${mask_at:06X} mask ${mask:02X} ({len(toks)} tokens)")
                for tok in toks:
                    if tok[0] == "lit":
                        _, at, b = tok
                        out.append(f"\tdc.b ${b:02X}\t; lzss ${at:06X} lit ${b:02X}")
                    else:
                        _, at, off, n, b1, b2 = tok
                        out.append(f"\tdc.b ${b1:02X},${b2:02X}\t; lzss ${at:06X} match off ${off:03X} len {n}")

    def emit_chunk(table_at, count, base, dend):
        """Map-chunk streams (#307 phase 3): one label per chunk stream
        (map_chunk_NNN, record index in the $43850 table), one dc.b line
        per token — the mask byte, then each literal (`lit $xx`) and
        back-reference (`match off $xxx len n`) on its own line, with the
        u32 LE length prefix as its own line. The `; chunk $addr` comment
        is the accounting marker: coverage_rop.py / status.py count these
        bytes as struct, not incbin. Record spans come from the record
        table and are asserted to tile the region exactly."""
        recs = []
        for k in range(count):
            off = int.from_bytes(rom[table_at + 10 * k: table_at + 10 * k + 4], "big")
            declen = int.from_bytes(rom[table_at + 10 * k + 4: table_at + 10 * k + 8], "big")
            typ = int.from_bytes(rom[table_at + 10 * k + 8: table_at + 10 * k + 10], "big")
            assert typ == 1, f"chunk record {k}: type {typ}, not $DD5C"
            assert declen in (2048, 242), f"chunk record {k}: decompressed length {declen}"
            recs.append((off, declen))
        spans = [(base + recs[k][0],
                  base + recs[k + 1][0] if k + 1 < count else dend)
                 for k in range(count)]
        assert spans[0][0] == base and spans[-1][1] == dend, \
            f"chunk spans do not tile ${base:06X}-${dend:06X}"
        assert all(spans[k][1] == spans[k + 1][0] for k in range(count - 1)), \
            "chunk spans are not contiguous"
        inner = [t for t in label_addrs if base < t < dend]
        assert not inner, f"labels inside chunk streams: {[hex(t) for t in inner]}"
        out.append(f"\t; map-chunk streams: {count} records, table ${table_at:06X}, "
                   f"data base ${base:06X} (#307 phase 3; docs/maps.md)")
        if base in label_addrs and base not in labelled:
            out.append(f"{lab(base)}:")
            labelled.add(base)
        for k, (s, e) in enumerate(spans):
            declen = recs[k][1]
            dims = "32x32" if declen == 2048 else "11x11"
            out.append(f"map_chunk_{k:03d}:")
            vals = ",".join(f"${x:02X}" for x in rom[s:s + 4])
            assert int.from_bytes(rom[s:s + 4], "little") == declen, \
                f"chunk stream {k}: length prefix != table length"
            out.append(f"\tdc.b {vals}\t; chunk ${s:06X} len {declen} (u32 LE) {dims} tiles")
            for mask_at, mask, toks in lzss_groups(s, e, declen):
                out.append(f"\tdc.b ${mask:02X}\t; chunk ${mask_at:06X} mask ${mask:02X} ({len(toks)} tokens)")
                for tok in toks:
                    if tok[0] == "lit":
                        _, at, b = tok
                        out.append(f"\tdc.b ${b:02X}\t; chunk ${at:06X} lit ${b:02X}")
                    else:
                        _, at, off, n, b1, b2 = tok
                        out.append(f"\tdc.b ${b1:02X},${b2:02X}\t; chunk ${at:06X} match off ${off:03X} len {n}")


    def emit_table(ts, te, prefix, wpr):
        """Structured table: one labelled record per wpr words. Lines are dc.w, or dc.b for
        odd bytes and bytes next to a label; a line is cut wherever code refers into the table."""
        rec = wpr * 2
        assert (te - ts) % rec == 0, f"table {ts:#x}-{te:#x} not a whole number of {rec}-byte records"
        out.append(f"\t; table ${ts:06X}-${te - 1:06X}: {(te - ts) // rec} records x {wpr} words")

        def rom_word(a):
            return rom[a] << 8 | rom[a + 1]

        for k in range((te - ts) // rec):
            base = ts + k * rec
            end_rec = base + rec
            out.append(f"{prefix}{k:02d}:")
            if base in label_addrs:  # code refers to this record start by its L label too
                out.append(f"{lab(base)}:")
            addr, kind, vals, line_at = base, None, [], base

            def flush():
                if vals:
                    if kind == "w":
                        out.append(f"\tdc.w {','.join(vals)}\t; tbl ${line_at:06X} {prefix} record")
                    else:
                        out.append(f"\tdc.b {','.join(vals)}\t; tbl ${line_at:06X} {prefix} record")

            while addr < end_rec:
                if addr != base and addr in label_addrs:
                    flush()
                    vals = []
                    out.append(f"{lab(addr)}:")
                    line_at = addr
                byte_mode = (addr % 2 == 1) or (addr + 1 in label_addrs and addr + 1 < end_rec)
                want = "b" if byte_mode else "w"
                if vals and want != kind:
                    flush()
                    vals = []
                    line_at = addr
                if not vals:
                    line_at = addr
                kind = want
                if byte_mode:
                    vals.append(f"${rom[addr]:02X}")
                    addr += 1
                else:
                    vals.append(f"${rom_word(addr):04X}")
                    addr += 2
            flush()
            vals = []

    def emit_terrain(ts, te, table_at, count, fam):
        """Terrain streams (#307): one labelled stream per offset-table entry,
        one dc.b line per record (opcode byte + its hi-nibble payload bytes),
        then the $00 terminator. The `; terrain $addr` comment is the accounting
        marker: coverage_rop.py / status.py count these bytes as struct, not
        incbin. The parse is asserted to tile the region exactly."""
        offs = [int.from_bytes(rom[table_at + 4 * k: table_at + 4 * k + 4], "big") for k in range(count)]
        spans = [(TERRAIN_BASE + offs[k], TERRAIN_BASE + offs[k + 1] if k + 1 < count else te) for k in range(count)]
        assert spans[0][0] == ts and spans[-1][1] == te, \
            f"terrain family {fam} spans do not tile ${ts:06X}-${te:06X}"
        assert all(spans[k][1] == spans[k + 1][0] for k in range(count - 1)), \
            f"terrain family {fam} spans are not contiguous"
        starts = {s for s, _ in spans}
        inner = [t for t in label_addrs if ts < t < te]
        assert all(t in starts for t in inner), \
            f"labels inside terrain streams: {[hex(t) for t in inner]}"
        out.append(f"\t; terrain streams family {fam}: {count} streams ${ts:06X}-${te - 1:06X},"
                   f" offset table ${table_at:06X} (#307; docs/terrain-stream-decoding.md)")
        for k, (s, e) in enumerate(spans):
            if s in label_addrs and s not in labelled:
                out.append(f"{lab(s)}:")
                labelled.add(s)
            out.append(f"terrain_stream{fam}_{k:03d}:")
            i = s
            while True:
                b = rom[i]
                if b == 0:
                    out.append(f"\tdc.b $00\t; terrain ${i:06X} terminator")
                    i += 1
                    break
                hi, lo = b >> 4, b & 0xF
                vals = ",".join(f"${x:02X}" for x in rom[i:i + 1 + hi])
                out.append(f"\tdc.b {vals}\t; terrain ${i:06X} op ${b:02X} payload {hi} lo {lo}")
                i += 1 + hi
            assert i == e, f"terrain stream {fam}/{k} parse ended ${i:06X}, span ends ${e:06X}"

    def emit_struct_lines(marker, header, lines):
        """Structured record lines (#307 phase 5): each (addr, end, unit,
        annotation, label, cap) becomes dc.b/dc.w/dc.l line(s) carrying the
        `; <marker> $addr` accounting comment, cut wherever a label address
        falls inside (so no code-referenced label is lost) and at `cap`
        bytes when cap is nonzero. Continuation pieces say so."""
        out.append(f"\t; {header}")
        for addr, end, unit, note, label, cap in lines:
            if label:
                out.append(f"{label}:")
            cuts = sorted(t for t in label_addrs if addr < t < end)
            pos, first = addr, True
            while pos < end:
                nxt = min([end] + [c for c in cuts if c > pos])
                if cap:
                    nxt = min(nxt, pos + cap)
                if pos in label_addrs and pos not in labelled:
                    out.append(f"{lab(pos)}:")
                    labelled.add(pos)
                piece = rom[pos:nxt]
                if unit == "l" and len(piece) == 4 and pos % 2 == 0:
                    vals = f"${int.from_bytes(piece, 'big'):08X}"
                    out.append(f"\tdc.l {vals}\t; {marker} ${pos:06X} {note if first else note + ' cont (label cut)'}")
                elif unit == "w" and len(piece) % 2 == 0 and pos % 2 == 0:
                    vals = ",".join(f"${int.from_bytes(piece[i:i + 2], 'big'):04X}"
                                     for i in range(0, len(piece), 2))
                    out.append(f"\tdc.w {vals}\t; {marker} ${pos:06X} {note if first else note + ' cont (label cut)'}")
                else:
                    vals = ",".join(f"${x:02X}" for x in piece)
                    out.append(f"\tdc.b {vals}\t; {marker} ${pos:06X} {note if first else note + ' cont (label cut)'}")
                first = False
                pos = nxt

    _dict_words = []

    def dict_words():
        """The 3,466 dictionary words (1-based), parsed from the blob and
        offset table exactly as $136FC reads them (disasm/text/README.md)."""
        if not _dict_words:
            offs = [int.from_bytes(rom[0xDC0C2 + 2 * i:0xDC0C4 + 2 * i], "big")
                    for i in range(3467)]
            assert offs[0] == 0 and offs[-1] == 20998, "dictionary offsets do not tile the blob"
            assert all(offs[i] < offs[i + 1] for i in range(3466)), "dictionary offsets not increasing"
            blob = rom[0xD6EBA:0xD6EBA + 20998]
            assert all(0x20 <= b <= 0x7E for b in blob), "dictionary blob not printable ASCII"
            _dict_words.extend(blob[offs[i - 1]:offs[i]].decode("ascii")
                               for i in range(1, 3467))
        return _dict_words

    def string_lines(s, e, tag):
        """NUL-terminated ASCII strings in [s, e), one line each; segments
        that are not printable strings (no NUL, or non-printable bytes, as
        in the tail after the $1215E death string) are verbatim 16-byte
        lines, documented as such."""
        lines, i, k = [], s, 0
        while i < e:
            nul = rom.find(b"\x00", i, e)
            seg_end = nul + 1 if nul != -1 else e
            seg = rom[i:seg_end]
            if nul != -1 and all(0x20 <= b <= 0x7E for b in seg[:-1]):
                lines.append((i, seg_end, "b",
                              f"{tag} str {k} {seg[:-1].decode('ascii')!r}",
                              f"txt_{tag}_{s:06x}_{k}" if k == 0 else None, 48))
                k += 1
            else:
                lines.append((i, seg_end, "b",
                              f"{tag} verbatim ({seg_end - i} B, not a printable string)",
                              f"txt_{tag}_{s:06x}_raw" if not lines else None, 16))
            i = seg_end
        return lines

    def emit_text(s, e, kind):
        """Text family (#307 phase 5): dictionary, dialogue records and
        word arrays, name/order tables, plain strings, glyph data — one
        decoded record per line, `; text $addr` marker. Formats are the
        ones proven in disasm/text/README.md and docs/logic-audit.md
        section 25; tiling/count assertions fail the generator rather
        than emitting a wrong parse."""
        words = dict_words()
        if kind in ("ascii", "format", "glyph-data"):
            emit_struct_lines("text", f"text {kind} ${s:06X}-${e - 1:06X} (#307 phase 5)",
                              string_lines(s, e, kind.replace("-", "_")))
        elif kind == "order-names":
            assert e - s == 90 * 10, "order/fixed10 table is not 90 x 10 bytes"
            lines = []
            for k in range(90):
                rec = rom[s + 10 * k:s + 10 * k + 10]
                name = rec.split(b"\x00")[0].decode("ascii")
                what = f"order-name {k}" if k < 81 else f"fixed10-name {k - 81}"
                lines.append((s + 10 * k, s + 10 * k + 10, "b",
                              f"{what} {name!r}", f"txt_order_{k:02d}" if k < 81
                              else f"txt_fixed10_{k - 81}", 0))
            emit_struct_lines("text", f"text order-name (81 x 10 B) + fixed10 names "
                              f"(9 x 10 B) ${s:06X}-${e - 1:06X} (#307 phase 5)", lines)
        elif kind == "menu-format":
            lines = [(s + 2 * k, s + 2 * k + 2, "w", f"menu-format word {k}",
                      "txt_menu_format" if k == 0 else None, 0)
                     for k in range((e - s) // 2)]
            emit_struct_lines("text", f"text menu-format data ${s:06X}-${e - 1:06X} "
                              f"(consumer menu_format; #307 phase 5)", lines)
        elif kind == "glyph-width":
            assert e - s == 100, "glyph-width table is not 100 bytes"
            lines = [(s + k, s + k + 1, "b",
                      f"glyph-width {chr(0x20 + k)!r} = {rom[s + k]}",
                      "txt_glyph_width" if k == 0 else None, 0) for k in range(100)]
            emit_struct_lines("text", f"text glyph widths, char-$20 indexed "
                              f"${s:06X}-${e - 1:06X} (#307 phase 5)", lines)
        elif kind == "name16":
            assert e - s == 396 * 16, "name16 table is not 396 x 16 bytes"
            lines = []
            for k in range(396):
                rec = rom[s + 16 * k:s + 16 * k + 16]
                assert all(b == 0 or 0x20 <= b <= 0x7E for b in rec[1:]), \
                    f"name16 {k}: non-printable name byte"
                name = rec[1:].split(b"\x00")[0].decode("ascii")
                lines.append((s + 16 * k, s + 16 * k + 16, "b",
                              f"name16 {k} cat ${rec[0]:02X} {name!r}",
                              f"txt_name16_{k:03d}", 0))
            emit_struct_lines("text", f"text name16 table: 396 x (category byte + "
                              f"15-byte NUL-padded name) ${s:06X}-${e - 1:06X} (#307 phase 5)", lines)
        elif kind == "text-records":
            lines = []
            for base, count, tag in ((0xD2EC2, 58, "pick58"), (0xD301E, 38, "lookup38")):
                for k in range(count):
                    a = base + 6 * k
                    w = [int.from_bytes(rom[a + 2 * i:a + 2 * i + 2], "big") for i in range(3)]
                    lines.append((a, a + 6, "w",
                                  f"{tag} {k} key {w[0]},{w[1]} cmd ${w[2]:04X}",
                                  f"txt_{tag}_{k:02d}", 0))
            for k in range(1005):
                a = 0xD3102 + 12 * k
                topic, ident = (int.from_bytes(rom[a:a + 2], "big"),
                                int.from_bytes(rom[a + 2:a + 4], "big"))
                grp, cond, attmax, attmin = rom[a + 4], rom[a + 5], rom[a + 6], rom[a + 7]
                cmd8, cmdA = (int.from_bytes(rom[a + 8:a + 10], "big"),
                              int.from_bytes(rom[a + 10:a + 12], "big"))
                rng = "att any" if attmin == 0x6F else f"att {attmin - 256 if attmin > 127 else attmin}..{attmax - 256 if attmax > 127 else attmax}"
                lines.append((a, a + 12, "w",
                              f"dialogue-entry {k} topic {topic} id {ident} grp {grp} "
                              f"cond ${cond:02X} {rng} cmd8 ${cmd8:04X} cmdA ${cmdA:04X} "
                              f"-> record {k + 0x60}",
                              f"txt_entry_{k:04d}", 0))
            assert lines[-1][1] == e, "text-record tables do not tile the range"
            emit_struct_lines("text", f"text record tables: 58x6B $D2EC2 + 38x6B $D301E + "
                              f"1005x12B dialogue entries $D3102 (#307 phase 5; "
                              f"docs/logic-audit.md section 25)", lines)
        elif kind == "dictionary":
            offs = [int.from_bytes(rom[0xDC0C2 + 2 * i:0xDC0C4 + 2 * i], "big")
                    for i in range(3467)]
            lines = [(s + offs[k - 1], s + offs[k], "b",
                      f"dict word {k} {words[k - 1]!r}", f"txt_dict_{k:04d}", 0)
                     for k in range(1, 3467)]
            lines.append((0xDC0C0, 0xDC0C2, "b",
                          "dict gap $FF $6F (meaning unknown, structural gap)",
                          "txt_dict_gap", 0))
            for i in range(3467):
                note = (f"dict-off {i} = {offs[i]} (start of word {i + 1} {words[i]!r})"
                        if i < 3466 else f"dict-off 3466 = {offs[i]} (end sentinel, blob length)")
                lines.append((0xDC0C2 + 2 * i, 0xDC0C4 + 2 * i, "w", note,
                              "txt_dict_offsets" if i == 0 else None, 0))
            emit_struct_lines("text", f"text dictionary: 3466 words $D6EBA-$DC0BF + gap + "
                              f"3467 u16 offsets $DC0C2-$DDBD7 (#307 phase 5; "
                              f"disasm/text/README.md)", lines)
        elif kind == "dialogue-records":
            assert e - s == 1184 * 10, "dialogue record table is not 1184 x 10 bytes"
            lines = []
            for k in range(1184):
                a = s + 10 * k
                ptr = int.from_bytes(rom[a:a + 4], "big")
                ln = int.from_bytes(rom[a + 4:a + 8], "big")
                typ = int.from_bytes(rom[a + 8:a + 10], "big")
                assert typ == 5 and ln % 2 == 0, f"dialogue record {k}: type {typ} len {ln}"
                lines.append((a, a + 10, "w",
                              f"dialogue-record {k} array ${0xE0A18 + ptr:06X} "
                              f"(off {ptr}) len {ln} type {typ}",
                              f"txt_rec_{k:04d}", 0))
            emit_struct_lines("text", f"text dialogue records: 1184 x 10 B "
                              f"(u32 array offset, u32 length, u16 type 5) "
                              f"${s:06X}-${e - 1:06X} (#307 phase 5)", lines)
        elif kind == "word-arrays":
            lines, pos = [], s
            for k in range(1184):
                ra = 0xDDBD8 + 10 * k
                ptr = int.from_bytes(rom[ra:ra + 4], "big")
                ln = int.from_bytes(rom[ra + 4:ra + 8], "big")
                assert s + ptr == pos, f"word array {k} does not tile (off {ptr})"
                toks = []
                for j in range(ln // 2):
                    v = int.from_bytes(rom[pos + 2 * j:pos + 2 * j + 2], "big")
                    idx, sel = v & 0x3FFF, v >> 14
                    w = words[idx - 1] if 1 <= idx <= 3466 else f"<idx{idx}>"
                    toks.append(repr(w) if w == " " else w + (f"{{{sel}}}" if sel else ""))
                note = f"word-array {k} ({ln // 2} entries): " + "|".join(toks)
                if k == 1183:
                    note += " (malformed dummy, never rendered)"
                lines.append((pos, pos + ln, "w", note, f"txt_array_{k:04d}", 0))
                pos += ln
            assert pos == e, "word arrays do not tile the range"
            emit_struct_lines("text", f"text word arrays: 1184 arrays of u16 entries "
                              f"(low 14 bits dictionary index, top 2 bits separator "
                              f"selector) ${s:06X}-${e - 1:06X} (#307 phase 5; "
                              f"renderer $136FC skips entry 0 and reads one past)", lines)
        else:
            raise AssertionError(f"unknown text kind {kind}")

    def emit_small_table(s, e, kind):
        """Small tables with a documented record grammar (#307 phase 5),
        one record per line, `; tbl $addr` marker. Grammars are the
        regions.csv doc_refs; counts are asserted against the range."""
        def rec_lines(count, size, tag, note_fn, label_fn=None, unit="w", base=None):
            base = s if base is None else base
            assert base + count * size == e or kind == "world-location", \
                f"{kind}: {count} x {size} does not tile ${s:06X}-${e:06X}"
            return [(base + size * k, min(base + size * k + size, e), unit,
                     note_fn(k, base + size * k),
                     label_fn(k) if label_fn else (f"tbl_{tag}" if k == 0 else None), 0)
                    for k in range(count)]
        if kind == "map-object":
            lines = rec_lines(56, 36, "map_object",
                              lambda k, a: f"map-object {k} (36 B record)",
                              lambda k: f"tbl_map_object_{k:02d}")
            header = "small table map-object records: 56 x 36 B (docs/maps.md)"
        elif kind == "menu-screen":
            rows = [(0x19F90, 0x1A228), (0x1A228, 0x1A398), (0x1A398, 0x1A3B0),
                    (0x1A3B0, 0x1A3B8), (0x1A3B8, 0x1A4C0), (0x1A4C0, 0x1A4E8),
                    (0x1A4E8, 0x1A520), (0x1A520, 0x1A590), (0x1A590, 0x1A5B8)]
            lines = []
            for scr, (rs, re_) in enumerate(rows):
                for k in range((re_ - rs) // 8):
                    a = rs + 8 * k
                    lines.append((a, a + 8, "w",
                                  f"menu-screen {scr} rec {k} op ${rom[a]:02X}",
                                  f"tbl_menu_screen_{scr}" if k == 0 else None, 0))
            header = "small table menu-screen scripts: 9 screens, 8 B opcode-led records"
        elif kind == "word-lookup":
            lines = rec_lines(512, 2, "word_lookup",
                              lambda k, a: f"word-lookup {k} variants "
                                           f"${rom[a]:02X}/${rom[a + 1]:02X}")
            header = "small table word-lookup: 512 entries packing two tile variants"
        elif kind == "lut-nibble":
            rows = [(0x433C0, 0x434C0), (0x434C0, 0x435C0),
                    (0x435C0, 0x436E0), (0x436E0, 0x43850)]
            lines = []
            for r, (rs, re_) in enumerate(rows):
                for a in range(rs, re_, 16):
                    lines.append((a, a + 16, "b",
                                  f"lut-nibble {r} index ${a - rs:02X}-${a - rs + 15:02X}",
                                  f"tbl_lut_nibble_{r}" if a == rs else None, 0))
            header = "small table nibble-expand LUTs: 4 tables, 16 entries per line"
        elif kind == "terrain-grid":
            lines = rec_lines(944, 2, "terrain_grid",
                              lambda k, a: f"terrain-grid tile {k} properties "
                                           f"${int.from_bytes(rom[a:a + 2], 'big'):04X}")
            header = ("small table terrain-grid: 944 u16 per-tile property words "
                      "(512 + 432 extension, docs/maps.md)")
        elif kind == "terrain-offsets":
            lines = []
            for k in range(944):
                a = s + 4 * k
                off = int.from_bytes(rom[a:a + 4], "big")
                fam, idx = (1, k) if k < 176 else (2, k - 176)
                lines.append((a, a + 4, "l",
                              f"terrain-offset fam{fam} stream {idx} off {off} "
                              f"-> ${TERRAIN_BASE + off:06X}",
                              "tbl_terrain_offsets" if k == 0 else
                              "tbl_terrain_offsets_2" if k == 176 else None, 0))
            header = ("small table terrain stream offsets: 944 u32 offsets "
                      "relative to $603E4 (176 + 768)")
        elif kind == "entity-spawn":
            lines = rec_lines(202, 6, "entity_spawn",
                              lambda k, a: f"entity-spawn {k} name/sel "
                                           f"${int.from_bytes(rom[a:a + 2], 'big'):04X} "
                                           f"bytes {rom[a + 2]:02X} {rom[a + 3]:02X} "
                                           f"{rom[a + 4]:02X} {rom[a + 5]:02X}",
                              lambda k: f"tbl_entity_spawn_{k:03d}")
            header = "small table entity-spawn: 202 x 6 B records"
        elif kind == "world-location":
            def wl_note(k, a):
                key1 = int.from_bytes(rom[a:a + 2], "big")
                key2 = int.from_bytes(rom[a + 2:a + 4], "big")
                tail = " truncated: last 4 B are the $D2EC2 table head" if k == 454 else ""
                return (f"world-location {k} cell ({key1},{key2}) dest {rom[a + 4]} "
                        f"msg {rom[a + 5]}{tail}")
            lines = rec_lines(455, 10, "world_location", wl_note,
                              lambda k: f"tbl_world_location_{k:03d}")
            header = ("small table world-location: 455 x 10 B records "
                      "(record 454 truncated by the $D2EC2 text table)")
        elif kind == "enemy":
            lines = rec_lines(161, 6, "enemy",
                              lambda k, a: f"enemy {k} gold/xp word "
                                           f"${int.from_bytes(rom[a:a + 2], 'big') & 0x7FF:03X}",
                              lambda k: f"tbl_enemy_{k:03d}")
            header = "small table enemy records: 161 x 6 B"
        elif kind == "location-song":
            lines = rec_lines(175, 4, "location_song",
                              lambda k, a: f"location-song {k} placement "
                                           f"{rom[a]:02X} {rom[a + 1]:02X} {rom[a + 2]:02X} "
                                           f"song {rom[a + 3] & 0xF}",
                              lambda k: f"tbl_location_song_{k:03d}", unit="b")
            header = "small table location-song: 175 x 4 B (song = low nibble of byte +3)"
        else:
            raise AssertionError(f"unknown small-table kind {kind}")
        emit_struct_lines("tbl", f"{header} ${s:06X}-${e - 1:06X} (#307 phase 5)", lines)

    def emit_raw(ts, te, prefix, note):
        """Raw byte blob (words_per_record 0): dc.b lines, cut at code labels; one name label at ts."""
        if note:
            out.append(f"\t; {note}")
        out.append(f"{prefix}:")
        if ts in label_addrs:
            out.append(f"{lab(ts)}:")
        line, line_at = [], ts
        for addr in range(ts, te):
            if addr != ts and addr in label_addrs:
                if line:
                    out.append(f"\tdc.b {','.join(line)}\t; table ${line_at:06X}")
                line, line_at = [], addr
                out.append(f"{lab(addr)}:")
            line.append(f"${rom[addr]:02X}")
            if len(line) == 16:
                out.append(f"\tdc.b {','.join(line)}\t; table ${line_at:06X}")
                line, line_at = [], addr + 1
        if line:
            out.append(f"\tdc.b {','.join(line)}\t; table ${line_at:06X}")

    def emit_data(a, b):
        """Emit data [a,b), splitting it at label addresses; a label at a is emitted too."""
        for k in sorted(VEC_PTR):
            if a <= k < b:
                emit_data(a, k)
                out.append(f"\tdc.l {lab(VEC_PTR[k])}\t; ${k:06X} vector")
                labelled.add(k)
                emit_data(k + 4, b)
                return
        if a < JUMP_TABLE_END and b > JUMP_TABLE:
            # terrain dispatch table: 256 x u32 code pointers as dc.l labels (#16).
            # The `; $addr vector` comment is the accounting marker: status.py's VEC
            # regex counts such a line as 4 incbin bytes (a dc.l line would otherwise
            # count as a raw fallback). The word is the same marker the vector table
            # uses for a dc.l code-pointer line.
            if a < JUMP_TABLE:
                emit_data(a, JUMP_TABLE)
            lo = max(a, JUMP_TABLE)
            hi = min(b, JUMP_TABLE_END)
            assert lo % 4 == 0 and hi % 4 == 0, f"jump table slice ${lo:06X}-${hi:06X} not 4-aligned"
            if lo in label_addrs and lo not in labelled:
                # table base label (referenced by map_terrain_tile_lookup's lea.l)
                out.append(f"{lab(lo)}:")
                labelled.add(lo)
            for k in range(lo, hi, 4):
                t = int.from_bytes(rom[k:k + 4], "big")
                assert t in label_addrs, f"jump table entry ${k:06X} -> ${t:06X} has no label"
                out.append(f"\tdc.l {lab(t)}\t; ${k:06X} vector")
            if b > JUMP_TABLE_END:
                emit_data(JUMP_TABLE_END, b)
            return
        for idx, sstart, slength, sends in SONGS:
            row_end = song_rows[sstart]
            if a < row_end and b > sstart:
                if a < sstart:
                    emit_data(a, sstart)
                assert a <= sstart and row_end <= b, "song row straddles a data piece"
                emit_song_row(idx, sstart, slength, sends, row_end)
                if row_end < b:
                    emit_data(row_end, b)
                return
        for ps, pe in ptr_tables:
            if a < pe and b > ps:
                # confirmed pointer table (#281): one 4-byte absolute long
                # emitted as a dc.l label. The `; $addr vector` comment is
                # the accounting marker: status.py's VEC regex counts such a
                # line as 4 incbin bytes, so typing a row does not change the
                # incbin total and the M8 regions.csv join still holds.
                if a < ps:
                    emit_data(a, ps)
                assert a <= ps and pe <= b, f"ptr-table row ${ps:06X} straddles a data piece"
                t = int.from_bytes(rom[ps:pe], "big")
                assert t in label_addrs, f"ptr-table entry ${ps:06X} -> ${t:06X} has no label"
                out.append(f"\tdc.l {lab(t)}\t; ${ps:06X} vector")
                if pe < b:
                    emit_data(pe, b)
                return
        if a < HDR_SUM < b:  # header checksum word is a symbol (#16)
            assert not any(HDR_SUM < t < HDR_SUM + 2 for t in label_addrs), "label inside header word"
            emit_data(a, HDR_SUM)
            out.append(f"\tdc.w HEADER_SUM\t; ${HDR_SUM:06X}")
            emit_data(HDR_SUM + 2, b)
            return
        for ts, te, kind in TEXT_RANGES:
            if a < te and b > ts:
                if a < ts:
                    emit_data(a, ts)
                assert a <= ts and te <= b, f"text range {kind} ${ts:06X} straddles a data piece"
                emit_text(ts, te, kind)
                if te < b:
                    emit_data(te, b)
                return
        for ts, te, kind in SMALL_TABLES:
            if a < te and b > ts:
                if a < ts:
                    emit_data(a, ts)
                assert a <= ts and te <= b, f"small table {kind} ${ts:06X} straddles a data piece"
                emit_small_table(ts, te, kind)
                if te < b:
                    emit_data(te, b)
                return
        for table_at, count, base, dend, text_idx, tag in LZSS:
            if a < dend and b > base:
                if a < base:
                    emit_data(a, base)
                assert a <= base and dend <= b, f"lzss family {tag} straddles a data piece"
                emit_lzss(table_at, count, base, dend, text_idx, tag)
                if dend < b:
                    emit_data(dend, b)
                return
        table_at, count, base, dend = CHUNK
        if a < dend and b > base:
            if a < base:
                emit_data(a, base)
            assert a <= base and dend <= b, "chunk streams straddle a data piece"
            emit_chunk(table_at, count, base, dend)
            if dend < b:
                emit_data(dend, b)
            return
        for ts, te, table_at, count, fam in TERRAIN:
            if a < te and b > ts:
                if a < ts:
                    emit_data(a, ts)
                assert a <= ts and te <= b, f"terrain family {fam} straddles a data piece"
                emit_terrain(ts, te, table_at, count, fam)
                if te < b:
                    emit_data(te, b)
                return
        for ts, te, prefix, wpr, note in tables:
            if a < te and b > ts:
                if a < ts:
                    emit_data(a, ts)
                assert a <= ts and te <= b, f"table {ts:#x}-{te:#x} straddles a data piece"
                if wpr == 0:
                    emit_raw(ts, te, prefix, note)
                else:
                    emit_table(ts, te, prefix, wpr)
                if te < b:
                    emit_data(te, b)
                return
        if a < Z80_END and b > Z80_START:
            # Z80 sound driver: assembled from disasm/z80/snd_driver.s by tools/build.sh (#78)
            if a < Z80_START:
                emit_data(a, Z80_START)
            inner = [t for t in label_addrs if Z80_START < t < Z80_END]
            assert not inner, f"68000 label inside Z80 blob: {[hex(t) for t in inner]}"
            if Z80_START in label_addrs and Z80_START not in labelled:
                out.append(f"{lab(Z80_START)}:")
                labelled.add(Z80_START)
            out.append("\t; Z80 sound driver: disasm/z80/snd_driver.s -> build/z80_snd_driver.bin (tools/z80_carve.py)")
            out.append(f'\tincbin "build/z80_snd_driver.bin"\t; ${Z80_START:06X}')
            if b > Z80_END:
                emit_data(Z80_END, b)
            return
        cur = a
        for t in sorted(t for t in label_addrs if a <= t < b):
            if t > cur:
                out.append(f"\t; data ${cur:06X}-${t - 1:06X}")
                emit_bytes(cur, t)
                cur = t
            if t not in labelled:
                out.append(f"{lab(t)}:")
                labelled.add(t)
        if b > cur:
            out.append(f"\t; data ${cur:06X}-${b - 1:06X}")
            emit_bytes(cur, b)

    def emit_bytes(a, b):
        """All-$FF slices become `dcb.b` padding source; everything else stays an incbin slice."""
        if rom[a:b] == b"\xff" * (b - a):
            out.append(f"\tdcb.b ${b - a:X},$FF\t; ${a:06X}")
        else:
            out.append(f'\tincbin "rop-original.gen",${a:06X},${b - a:X}')

    for start, kind, payload in pieces:
        if start > pos:
            emit_data(pos, start)
        if SHIFT and start == SHIFT_AT:
            out.append(f"\tdcb.b ${SHIFT:X},$FF\t; shift test padding (SHIFT={SHIFT:#x})")
        end, entry, insns, tail = payload
        out.append(f"\t; code ${start:06X}-${end:06X}")
        for addr, size, mnem, op in insns:
            if addr in label_addrs and addr not in labelled:
                out.append(f"{lab(addr)}:")
                labelled.add(addr)
            if converted.get(addr):
                text = texts.get(addr) or abs_text(mnem, op)
                # rewrite targets to labels
                if is_flow(mnem, op):
                    # only branch and pc-relative operands take label targets; immediates stay numeric
                    text = TARGET_RE.sub(lambda m: lab(int(m.group(1), 16))
                                         if int(m.group(1), 16) in label_addrs else m.group(0), text)
                elif addr in abs_labelled_text:
                    # non-flow: only the collected absolute operands were rewritten
                    text = abs_labelled_text[addr]
                out.append(f"\t{text}\t; ${addr:06X}")
            else:
                w = rom[addr:addr + size]
                raw = ",".join(f"${w[i]:02X}{w[i + 1]:02X}" for i in range(0, len(w) - len(w) % 2, 2))
                if len(w) % 2:
                    raw += (("," if raw else "") + f"${w[-1]:02X}")
                    out.append(f"\tdc.b {raw}\t; {mnem} {op}".rstrip())
                else:
                    out.append(f"\tdc.w {raw}\t; {mnem} {op}".rstrip())
        if tail < end + 1:
            t = rom[tail:end + 1]
            out.append(f"\t; undecoded tail ${tail:06X}-${end:06X}")
            raw = ",".join(f"${t[i]:02X}{t[i + 1]:02X}" for i in range(0, len(t) - len(t) % 2, 2))
            if raw:
                out.append(f"\tdc.w {raw}")
            if len(t) % 2:
                out.append(f"\tdc.b ${t[-1]:02X}")
        pos = end + 1
    tail_end = ROM_SIZE - SHIFT  # padding shifts the image; the last SHIFT bytes are $FF and are dropped
    if SHIFT:
        assert all(b == 0xFF for b in ROM.read_bytes()[tail_end:]), "shift would drop non-padding bytes"
    if pos < tail_end:
        emit_data(pos, tail_end)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    text = "\n".join(out) + "\n"
    text = apply_equates(text)
    cmp_old = f"cmpi.l #${RUNTIME_ORIG:08x},d0\t; ${RUNTIME_CMP:06X}"
    assert text.count(cmp_old) == 1, "runtime self-check compare not found"
    text = text.replace(cmp_old, f"cmpi.l #RUNTIME_SUM,d0\t; ${RUNTIME_CMP:06X}")
    OUT.write_text(text)
    n_conv = sum(1 for v in converted.values() if v)
    print(f"wrote {OUT}: {len(code)} code ranges, {n_conv} mnemonic instructions, "
          f"{len(targets)} targets labelled ({n_abs_labelled} non-flow absolute operands)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
