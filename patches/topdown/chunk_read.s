; map_chunk_cache_read(x, y) in place ($01C176-$01C219): one divide by the
; chunk side gives both the chunk (location_divide's quotient) and the
; cell in it (the remainder), the grid pointer read once
; (assembled into hooks.csv as bytes, 164 with the nop fill:
;  tools/vasm/vasmm68k_mot -Fbin -m68000 -no-opt -o x.bin chunk_read.s)
	org	$01C176
GRID	equ	$FFFFA7FC		; ram_map_grid_base
SEL	equ	$FFFF0E98		; ram_sys_field_0e98
OUT	equ	$00FF0248		; ram_sys_ff0248 (returned in d0: as the original, $00FF0248)
	movem.l	d4-d5,-(a7)
	movea.l	GRID,a1
	move.w	2(a1),d5		; y, wrapped by the grid height
	add.w	14(a7),d5
	ext.l	d5
	divs.w	2(a1),d5
	swap	d5
	ext.l	d5
	divs.w	4(a1),d5		; / chunk side: rest:chunk row
	move.w	(a1),d4			; x, wrapped by the grid width
	add.w	12(a7),d4
	ext.l	d4
	divs.w	(a1),d4
	swap	d4
	ext.l	d4
	divs.w	4(a1),d4		; rest:chunk column
	move.w	d5,d0			; location_divide: row * chunks a
	muls.w	6(a1),d0		; row + column (+ the selected map's
	add.w	d4,d0			; base, $FFFF: none)
	move.w	SEL,d1
	cmpi.w	#$FFFF,d1
	beq.s	.l
	addi.w	#$4D,d1
	add.w	d1,d0
.l:	move.w	d0,-(a7)
	jsr	$01C802			; map_chunk_load_buf
	addq.w	#2,a7
	movea.l	d0,a1
	swap	d5			; cell = rest y * side + rest x
	movea.l	GRID,a0
	muls.w	4(a0),d5
	move.l	d4,d1			; (d1 as the original leaves it)
	swap	d1
	add.w	d1,d5
	ext.l	d5
	add.l	d5,d5
	adda.l	d5,a1
	lea	(OUT).l,a0
	move.w	(a1)+,(a0)
	move.l	a0,d0
	movem.l	(a7)+,d4-d5
	rts
