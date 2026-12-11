# Why the Perfection hack's cell streaming holds without glitches

Compared 2026-12-11. Original: `rop-original.gen`, 1 MB, MD5
`30c18fdbe2183f64702ae9f1a45d63f9`. Hack: `ring-of-perfection-toby-v4.gen`,
4 MB. Local analysis only, neither ROM modified.

## 0. Terminology

The docs do not say "dirty cell". The mechanism is the redraw-flag
system: the "dirty" state is one word, `ram_redraw_map_chunk`
(`$FF0098`); the "cell" state is the two screen-relative 32x32 grids
`$FFB36C` / `$FFB76C` (a byte holds a `$FFB0CC` record index or `$FF`
empty), shifted on scroll by `$1C21A`.

## 1. The original mechanism

`redraw_check` (`$1B918`) runs twice per main-loop (`$D28E`) iteration,
head and tail, testing four flags: panel (`$FF009C`), menu (`$FFB08A`),
message (`$FF009A`), map chunk (`$FF0098`). If the map flag is set, it
clears `$6780` bytes from `$FF1EC0` (`clear_decode_buffer`, `$11DE8`),
runs `map_chunk_pos` (`$1BA4E`, the per-cell terrain driver: 10x10
window, `$1C176` tile getter, `$5EDC4` lookup, `$E358` terrain decode
per row into the `$FF1EC0` bitmap, grid reads at `$FFB36C` /
`$FFB76C`), then clears the flag and calls `dma_upload` (`$DA04`):
`$33C0` words from `$FF1EC0` to VRAM at `ram_map_tile_base` (`$FF8674`)
x 32. Chunk loading is `$19692` (4-slot cache) via lazy getter `$1C802`.
VBlank (`$1272`) does NO graphics work: vblank flag clear, frame
counter `$FF0010` bump, joypad port 1 read, sound tick `$EB772`,
button debounce. HBlank (`$1270`) is one `rte` and never fires. So the
upload happens in the main loop, at whatever scanline the loop reaches,
not during blanking, and `dma_upload` saves SR but never masks
interrupts, so a VBlank interrupt can land mid-setup.

## 2. Which streaming routines changed

Identical, 0 changed bytes: `redraw_flag_set`, grid shift `$1C21A`,
chunk loader `$19692`, getter `$1C802`, `gfx_dma_tile_upload`,
column writer `$16512`, row writer `$163EE`, grid init `$20C6A`,
record create `$20E7E`, sound tick `$EB772`, `vdp_data_write`,
`vdp_data_read`, `vdp_set_write_addr`.

Changed: `redraw_check` 67/254 (26.4%, upload NOPed out, see 3);
`request_full_redraw` 4/40 (entry is `jmp $FF584`, RAM code);
`map_chunk_pos` 463/1080 (42.9%, entry hooked, see 5); `$E358` 101/292
(34.6%, rerouted, see 5); `$1C176` 126/164 (76.8%, rerouted, see 5);
`clear_decode_buffer` 26/30 (entry is `jmp $43612`); VBlank `$1272`
130/202 (64.4%, gutted and hooked, see 4); `vdp_ctrl_write` 5/12,
`dma_upload` 12/142, `vdp_write_block` and `vdp_set_scroll` 7/74 each
(all hooked, see 6); `vdp_dma_copy` and `vdp_dma_fill` 7 each
(mid-routine patches, not fully traced).

## 3. `redraw_check`: the upload left the main loop

Both map-flag tests became `jsr $1FD630`: it returns the original
flag, except when `$FFD3F0` is set and the caller is the main-loop tail
call (return address `$D9D4`), when it forces "clean", so the map
decodes at most once per frame. The clear call became `jsr $FD290`
(snapshots scroll offsets `$FF0E8E` / `$FF0E90` to `$FFF8F0` /
`$FFF8F2`, then jumps to `$FEB6A`); the clear itself moved to `$43612`,
which zeroes `$FF1EC0`-`$FF6BC0` (`$4A00` bytes) with `movem.l` block
writes, faster and smaller than the original loop. A "CRST" gate
(`cmpi.l #$43555254, $10100A`) runs `jsr $101016` when the magic is
present. The whole DMA upload block (`move.w #$33C0` through `jsr
dma_upload` at `$1B9E8`) is NOPed out, 17 words of `nop`, verified from
the bytes. `redraw_check` now only decodes into RAM; the upload
happens in VBlank.

## 4. The new VBlank handler does the upload

Vector `$0078` now points to `$3CEC20` (extra 3 MB), gated by magic
`$F1A5` at `$FFFB84` (set by init code at `$3CF07E`); if absent it
`jmp $1272`, the original handler. The head bumps a new frame counter
(`$FFFB8A`), runs a 3-slot timed scheduler (`$3D0392`, magic `$5E7A`
at `$FF2200`) and a one-button joypad read (`$3CED70`, bit 5 of port
1), and sets flags `$FFFB86` / `$FFFB89`. The DMA engine (`$3CEC62`,
also reached from the old handler's `$128E` jump) runs when `$FFFB88`
is set: DMA from RAM `$FF3C00`, `$1E00` words (`$3C00` bytes), to
VRAM, waits on VDP DMA busy, then if `$FFFB87` is set CPU-copies 32
longwords (128 bytes) from `$FF1EC0` to VRAM `$0000`, writes scroll
values at VRAM `$0010` from `$FFFB8C`, calls `$3CED30` (H-scroll
table walk from `$3C5B52`), writes `$8174` (display on), clears
`$FFFB88`, `rte`s. The old `$1272` is gutted: entry `jmp $1F7046`
(sets "in interrupt" flag `$FFCD6F`), joypad read NOPed out, debounce
tail calls new code (`$2FD22E`, `$1FD57C`, `$1F7052`, which clears
`$FFCD6F` and `rte`s). Level 4 (`$0070`) now points to `$1B217E`, a
real HBlank handler for a mid-frame effect (beam `$48`-`$A0`, PC
range `$13876`-`$1387E`); purpose untraced, not part of the upload.

## 5. The decode path was rerouted, the logic kept

`map_chunk_pos` entry is `jmp $238C4`: it drains a dirty-cell queue
(`$23A20`: pending index list at `$FF8A6`, count `$FF8A4`), then, if
`$FF0E98` is negative, scans the 56-entry table at `$FF02B4` and for
each entry whose grid cell is `$FF` allocates a free `$FFB0CC` record
and appends the cell index to the queue. Then `$4322C` tests magic
`AMB1` at `$111A48`: if present it runs the new renderer at `$111A50`,
otherwise it jumps to `$1BA56`, the original body past its prologue.
`$E358` prologue is `jmp $FEE0C` (if `$FF6BE0` is clear it does the
original setup and returns to `$E370`, else RAM code at `$FFF46`);
bounds checks moved into code at the old table address `$435C0`
(row -32..111, x `$40`..`$18A`/`$18C`); the stream offset table moved
to `$37E38C` (same layout, entries now point past 1 MB); the
cell-offset and row-offset tables moved to RAM (`$FFBA0`, `$FF960`),
the row table now holding 32-bit absolute pointers (step 4, not 2).
`$1C176`: if `$FF0E98` is negative it wraps coordinates inline and
`jmp $FD140`; otherwise `jmp $1E7030`, which reimplements the original
divs math but checks a memoized chunk-pointer cache at `$FFA896`
(keyed by `$FF0E98 + $4D`) before calling the lazy getter `$1C802`,
then returns to the original tail at `$1C20A`. `$FF0E98` negative
selects the new engine in both places (set negative by code at
`$1DE44` and `$2FD214`).

## 6. The DMA hooks make setup atomic

A trampoline table at `$1B1FF8` holds `bra.w` entries to the hook
bodies. All four hooks clear the engine magic `$5313` at `$FFFB80`
when the main loop touches VDP state directly (the magic is set by
init code at `$1B4DA8` and `$290AE2`; 29 references test or clear it).
`vdp_ctrl_write` to `$1B2DCC` writes the value, and if it is a
plane-address or scroll register (`$8200`, `$8400`, `$8B00`, `$8D00`)
clears `$FFFB80`. `vdp_write_block` to `$1B2DFE` and `vdp_set_scroll`
to `$1B2E12` clear `$FFFB80`, then `jmp` into the original bodies
(`$DBD4`, `$DC1E`). `dma_upload` to `$1B2E26` is a full
reimplementation: it masks interrupts (`ori.w #$700, sr`) for the whole
register sequence, then ends with `jsr $1F6E98`, which polls the VDP
DMA-busy bit until clear. The original never masked interrupts during
setup. `$1F6E98` also runs `$1F6F00`, a Mega-CD presence check (tests
`$A000D0` / `$A000D1` for `R` / `M`, sets `$FFCD6E`), which reads as
library code rather than streaming logic.

## 7. The redrawn terrain programs are NOT cheaper

Profile of the 419 repointed family-2 streams, parsed with the `$E358`
record walk (opcode byte + hi-nibble payload bytes, ends at `$00`),
original vs hack: total bytes 112,478 to 114,360 (+1.7%), mean 268.4
to 272.9. Records 12,275 to 12,529 (+2.1%), mean 29.3 to 29.9.
Stamped bytes 99,784 to 101,412 (+1.6%), mean 238.1 to 242.0.
Hi-group histogram nearly identical (hi=8: 1,820 to 1,895; hi=9: 1,755
to 1,776; hi=E: 305 to 302; hi=0/F loop heads unchanged). 161 streams
the same length, 184 longer, 74 shorter. All 419 terminate at `$00`,
none overlap, all inside `$340000`-`$35BE01`. Same shape with new
pixels; decode cost is unchanged, so cheaper terrain cannot be
the reason.

## 8. Ranked reasons it holds without glitches

1. **The upload moved into VBlank.** Strongest. The original uploaded
   `$33C0` words from the main loop at an arbitrary scanline, the
   textbook VRAM-write glitch. The hack NOPed that out and uploads only
   inside the VBlank handler (DMA from `$FF3C00`, small CPU copy from
   `$FF1EC0`, scroll writes), with `$FFFB88` / `$FFFB87` as handoff.
2. **DMA setup is atomic and waited on.** The `dma_upload` hook masks
   interrupts for the whole register sequence and polls DMA busy
   before returning. The original left the setup interruptible, and in
   the hack an unmasked setup would collide with its own VBlank
   handler, which also writes VDP registers.
3. **Decode and upload are split across the frame boundary.** The main
   loop decodes into RAM (`$FF3C00` staging via RAM row pointers),
   VBlank uploads it. Nothing writes VRAM while the beam is drawing,
   and the dirty test (`$1FD630`) caps the decode at once per frame.
4. **Magic-word fallback.** Every new path checks a magic (`$5313`,
   `$F1A5`, `$A3B1`, `AMB1`, `CRST`) and falls back to the original
   code when absent. A half-initialised frame runs the old path.
5. **Memoized chunk pointers** (`$FFA896`) cut redundant lazy getter
   work. Minor; it saves main-loop time, it does not fix glitches.
6. **Not a reason: the terrain programs.** Measured +1.7% bytes,
   +2.1% records, same hi profile. Not a reason: new pixels, the
   bigger ROM, or the sprite art.

## 9. What would settle it, and what is still open

Run both ROMs in an emulator on the same movement path, frame-stepped,
logging VDP writes against the beam position, and count torn or
half-drawn frames. That is the direct test of reason 1. Not fully
traced: the `$3CFxxx` helpers filling `$FF3C00`; the RAM code at
`$FFF46` and `$FF584`; the `$111A50` alt renderer; the `$FD140` /
`$FEB6A` continuations; the mid-routine `vdp_dma_copy` / `vdp_dma_fill`
patches; the level-4 raster effect's purpose.
