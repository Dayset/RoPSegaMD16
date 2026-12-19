; map_chunk_pos, two parts of its per-cell body rewritten in place
; (assembled into hooks.csv as bytes:
;  tools/vasm/vasmm68k_mot -Fbin -m68000 -no-opt -o x.bin chunk_pos.s,
;  part A is bytes 0-77 of x.bin, part B bytes 444-595)
GRID	equ	$00FFA7FC		; ram_map_grid_base (all as the original: $00FFxxxx)
PHASE	equ	$00FF0092		; ram_gfx_phase_0092
F2E	equ	$00FFAF42		; ram_sys_ffaf42
B36C	equ	$00FFB36C		; ram_sys_field_b36c
B76C	equ	$00FFB76C		; ram_sys_field_b76c

; Part A ($01BAD0-$01BB1D): the cell's offset into the two 10x10 word
; tables was multiplied out a second time; d0/d1 still hold it. The rest is
; the original code moved up (a bra skips the freed bytes after the subq)
	ifnd	CHK
	org	$01BAD0
	endif
cpa:	lea	(F2E).l,a0
	move.w	(a0,d0.l),-$c(a6)
	tst.w	PHASE
	beq.s	.b
	lea	-6(a6),a0
	move.w	(a0),d0
	rol.w	#7,d0
	and.w	#1,d0
	beq.s	.b
	addq.w	#1,-2(a6)
.b:	tst.w	PHASE
	beq.s	cpa_e
	lea	-6(a6),a0
	move.w	(a0),d0
	lsr.w	#6,d0
	and.w	#1,d0
	beq.s	cpa_e
	subq.w	#1,-2(a6)
	bra.s	cpa_e
	ifnd	CHK
	dcb.w	($01BB1E-*)/2,$4E71
	endif
cpa_e:

; Part B ($01BC8C-$01BD23): the wrapped cell index into the two 32-wide
; byte maps was computed twice with 2 divides each and 8 reads of the grid
; pointer: once now (d0, d1 and a0 left as the original leaves them)
	ifnd	CHK
	org	$01BC8C
	endif
cpb:	movea.l	GRID,a0
	move.w	(a0),d0
	add.w	d7,d0
	add.w	-$16(a6),d0
	ext.l	d0
	divs.w	(a0),d0
	swap	d0
	ext.l	d0
	asl.l	#5,d0
	move.w	2(a0),d1
	add.w	a3,d1
	add.w	-$14(a6),d1
	ext.l	d1
	divs.w	2(a0),d1
	swap	d1
	ext.l	d1
	add.l	d1,d0
	lea	(B36C).l,a0
	move.b	(a0,d0.l),-$1b(a6)
	lea	(B76C).l,a0
	move.b	(a0,d0.l),-$1c(a6)
	bra.s	cpb_e
	ifnd	CHK
	dcb.w	($01BD24-*)/2,$4E71
	endif
cpb_e:
