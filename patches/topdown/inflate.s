;=======================================================================
; gz_inflate — raw DEFLATE (RFC 1951) for the 68000 (#337). Tables are
; built in GZW (3,656 B: the game's LZSS ring buffer, free whenever this
; runs): 10-bit lookups for literals / lengths, 7-bit for distances and
; code lengths; longer codes go the canonical way, a bit at a time.
;   a0 = DEFLATE stream, a1 = output (the window: back references read
;   the output). Keeps all registers.
;=======================================================================
GZ_LT		equ 0		; 1024 words: lit/len lookup (symbol << 4 | bits)
GZ_DT		equ 2048	; 128 words: distance lookup
GZ_CT		equ 2304	; 128 words: code-length lookup
GZ_LC		equ 2560	; 16 counts, then 288 symbols (canonical order)
GZ_DC		equ 3168	; 16 counts, then 32 symbols
GZ_CC		equ 3264	; 16 counts, then 20 symbols
GZ_LN		equ 3336	; 320 code lengths (to 3656)

gz_inflate:
	movem.l	d0-d7/a0-a6,-(a7)
	moveq	#0,d7			; bit buffer (LSB first), d6 bits in it
	moveq	#0,d6
	lea	GZW,a6
.blk:	moveq	#1,d1
	bsr.w	gz_bits
	move.w	d0,-(a7)		; BFINAL
	moveq	#2,d1
	bsr.w	gz_bits
	tst.w	d0
	beq.w	.st
	subq.w	#1,d0
	beq.s	.fx
	subq.w	#1,d0
	beq.w	.dy
	addq.l	#2,a7			; (a reserved type: stop)
	bra.w	.end
.fx:	lea	GZ_LN(a6),a2		; fixed codes
	move.w	#144-1,d0
.f0:	move.b	#8,(a2)+
	dbra	d0,.f0
	moveq	#112-1,d0
.f1:	move.b	#9,(a2)+
	dbra	d0,.f1
	moveq	#24-1,d0
.f2:	move.b	#7,(a2)+
	dbra	d0,.f2
	moveq	#8-1,d0
.f3:	move.b	#8,(a2)+
	dbra	d0,.f3
	moveq	#30-1,d0
.f4:	move.b	#5,(a2)+
	dbra	d0,.f4
	move.w	#288,d2
	moveq	#30,d3
	bra.w	.tabs
.dy:	moveq	#5,d1			; dynamic codes
	bsr.w	gz_bits
	add.w	#257,d0
	move.w	d0,d2			; HLIT
	moveq	#5,d1
	bsr.w	gz_bits
	addq.w	#1,d0
	move.w	d0,d3			; HDIST
	moveq	#4,d1
	bsr.w	gz_bits
	addq.w	#4,d0
	move.w	d0,d4			; HCLEN
	lea	GZ_LN(a6),a2
	moveq	#19-1,d0
.z:	clr.b	(a2)+
	dbra	d0,.z
	lea	gz_clord(pc),a3
	subq.w	#1,d4
.cl:	moveq	#3,d1
	bsr.w	gz_bits
	moveq	#0,d1
	move.b	(a3)+,d1
	lea	GZ_LN(a6),a2
	move.b	d0,(a2,d1.w)
	dbra	d4,.cl
	lea	GZ_LN(a6),a2
	moveq	#19,d4
	lea	GZ_CT(a6),a3
	moveq	#7,d5
	lea	GZ_CC(a6),a5
	bsr.w	gz_build
	moveq	#$7F,d5
	move.w	d2,d4
	add.w	d3,d4			; lengths to read
	lea	GZ_LN(a6),a2
.rl:	bsr.w	gz_dec
	cmpi.w	#16,d0
	bcs.s	.lv
	beq.s	.r16
	cmpi.w	#17,d0
	beq.s	.r17
	moveq	#7,d1			; 18: 11-138 zeros
	bsr.w	gz_bits
	add.w	#11,d0
	moveq	#0,d1
	bra.s	.rep
.r17:	moveq	#3,d1			; 17: 3-10 zeros
	bsr.w	gz_bits
	addq.w	#3,d0
	moveq	#0,d1
	bra.s	.rep
.r16:	moveq	#2,d1			; 16: the last length 3-6 times
	bsr.w	gz_bits
	addq.w	#3,d0
	move.b	-1(a2),d1
.rep:	subq.w	#1,d0
.rp:	move.b	d1,(a2)+
	dbra	d0,.rp
	bra.s	.rc
.lv:	move.b	d0,(a2)+
.rc:	move.l	a2,d0
	sub.l	a6,d0
	sub.w	#GZ_LN,d0
	cmp.w	d4,d0
	bcs.s	.rl
.tabs:	lea	GZ_LN(a6),a2		; d2 literal / length codes, d3
	move.w	d2,d4			; distance codes
	lea	GZ_LT(a6),a3
	moveq	#10,d5
	lea	GZ_LC(a6),a5
	bsr.w	gz_build
	adda.w	d2,a2
	move.w	d3,d4
	lea	GZ_DT(a6),a3
	moveq	#7,d5
	lea	GZ_DC(a6),a5
	bsr.w	gz_build
.lt:	lea	GZ_LT(a6),a3		; the codes
	lea	GZ_LC(a6),a5
	move.w	#$3FF,d5
.sym:	cmpi.w	#16,d6			; (gz_dec inline)
	bcc.s	.sk
	bsr.w	gz_fill
.sk:	move.w	d7,d0
	and.w	d5,d0
	add.w	d0,d0
	move.w	(a3,d0.w),d0
	beq.s	.sw
	moveq	#15,d1
	and.w	d0,d1
	lsr.l	d1,d7
	sub.w	d1,d6
	lsr.w	#4,d0
	cmpi.w	#256,d0
	bcs.s	.lit
	beq.w	.nx
	bra.s	.len
.sw:	bsr.w	gz_dec
	cmpi.w	#256,d0
	bcs.s	.lit
	beq.w	.nx
.len:	sub.w	#257,d0			; a length
	add.w	d0,d0
	lea	gz_lbase(pc),a2
	move.w	(a2,d0.w),d4
	lea	gz_lext(pc),a2
	move.w	(a2,d0.w),d1
	bsr.w	gz_bits
	add.w	d0,d4
	lea	GZ_DT(a6),a3		; its distance
	lea	GZ_DC(a6),a5
	moveq	#$7F,d5
	bsr.w	gz_dec
	add.w	d0,d0
	lea	gz_dbase(pc),a2
	moveq	#0,d3
	move.w	(a2,d0.w),d3
	lea	gz_dext(pc),a2
	move.w	(a2,d0.w),d1
	bsr.w	gz_bits
	add.w	d0,d3
	movea.l	a1,a2
	suba.l	d3,a2
	subq.w	#1,d4
.cp:	move.b	(a2)+,(a1)+
	dbra	d4,.cp
	bra.w	.lt
.lit:	move.b	d0,(a1)+
	bra.w	.sym
.st:	move.w	d6,d1			; stored: to the byte boundary, LEN,
	andi.w	#7,d1			; NLEN, the bytes
	lsr.l	d1,d7
	sub.w	d1,d6
	moveq	#16,d1
	bsr.w	gz_bits
	move.w	d0,d4
	moveq	#16,d1
	bsr.w	gz_bits
	subq.w	#1,d4
	bmi.s	.nx
.sb:	moveq	#8,d1
	bsr.w	gz_bits
	move.b	d0,(a1)+
	dbra	d4,.sb
.nx:	move.w	(a7)+,d0
	beq.w	.blk
.end:	movem.l	(a7)+,d0-d7/a0-a6
	rts

gz_fill:	; 16 bits or more in the buffer (a little-endian word added
	; when there are fewer; uses d0)
	cmpi.w	#16,d6
	bcc.s	.x
	moveq	#0,d0
	move.b	1(a0),d0
	lsl.w	#8,d0
	move.b	(a0),d0
	addq.l	#2,a0
	lsl.l	d6,d0
	or.l	d0,d7
	add.w	#16,d6
.x:	rts

gz_bits:	; d1 = n (0-16) -> d0.w = the next n bits
	cmp.w	d1,d6
	bcc.s	.ok
	bsr.s	gz_fill
.ok:	move.w	d1,d0
	add.w	d0,d0
	move.w	gz_mask(pc,d0.w),d0
	and.w	d7,d0
	lsr.l	d1,d7
	sub.w	d1,d6
	rts
gz_mask:	dc.w	0,1,3,7,15,31,63,127,255,511,1023,2047,4095,8191,16383,32767,65535

gz_dec:	; a3 lookup (d5 = its mask), a5 counts + symbols -> d0 = symbol
	; (uses d1)
	cmpi.w	#16,d6
	bcc.s	.ok
	bsr.s	gz_fill
.ok:	move.w	d7,d0
	and.w	d5,d0
	add.w	d0,d0
	move.w	(a3,d0.w),d0
	beq.s	.slow
	moveq	#15,d1
	and.w	d0,d1
	lsr.l	d1,d7
	sub.w	d1,d6
	lsr.w	#4,d0
	rts
.slow:	movem.l	d2-d5,-(a7)		; past the lookup: bit by bit
	moveq	#0,d0			; code
	moveq	#0,d2			; first
	moveq	#0,d3			; index
	moveq	#1,d4			; length
.sl:	moveq	#1,d1
	and.w	d7,d1
	lsr.l	#1,d7
	subq.w	#1,d6
	or.w	d1,d0
	move.w	d4,d1
	add.w	d1,d1
	move.w	(a5,d1.w),d1		; count of this length
	move.w	d0,d5
	sub.w	d1,d5
	cmp.w	d2,d5
	blt.s	.hit
	add.w	d1,d3
	add.w	d1,d2
	add.w	d2,d2
	add.w	d0,d0
	addq.w	#1,d4
	cmpi.w	#16,d4
	bcs.s	.sl
	moveq	#0,d0
	bra.s	.sx
.hit:	sub.w	d2,d0
	add.w	d3,d0
	add.w	d0,d0
	move.w	32(a5,d0.w),d0
.sx:	movem.l	(a7)+,d2-d5
	rts

gz_build:	; a2 = d4 code lengths -> a3 = 1 << d5 lookup words, a5 = 16
	; counts then the symbols in canonical order (keeps all)
	movem.l	d0-d7/a0-a6,-(a7)
	movea.l	a5,a4
	moveq	#16-1,d0
.c0:	clr.w	(a4)+
	dbra	d0,.c0
	moveq	#1,d0
	lsl.w	d5,d0
	move.w	d0,d7			; lookup size (words, 128 or more)
	add.w	d0,d0
	lea	(a3,d0.w),a4		; cleared from the end, 32 bytes a
	lsr.w	#5,d0			; movem
	subq.w	#1,d0
	moveq	#0,d1
	moveq	#0,d2
	moveq	#0,d3
	moveq	#0,d6
	movea.l	d1,a0
	movea.l	d1,a1
	movea.l	d1,a5
	movea.l	d1,a6
.c1:	movem.l	d1-d3/d6/a0-a1/a5-a6,-(a4)
	dbra	d0,.c1
	movem.l	(a7),d0-d6		; (the registers back: a2, a3, a5)
	movea.l	52(a7),a5
	move.w	d4,d0
	subq.w	#1,d0
	movea.l	a2,a4
.c2:	moveq	#0,d1
	move.b	(a4)+,d1
	add.w	d1,d1
	addq.w	#1,(a5,d1.w)
	dbra	d0,.c2
	clr.w	(a5)
	lea	-64(a7),a7		; 0(a7): first symbol of each length,
	moveq	#0,d0			; 32(a7): next code of each length
	moveq	#0,d1
	moveq	#1,d2
.c3:	move.w	d2,d3
	add.w	d3,d3
	move.w	d0,(a7,d3.w)
	add.w	(a5,d3.w),d0
	add.w	-2(a5,d3.w),d1
	add.w	d1,d1
	move.w	d1,32(a7,d3.w)
	addq.w	#1,d2
	cmpi.w	#16,d2
	bcs.s	.c3
	moveq	#0,d2			; symbol
.c4:	cmp.w	d4,d2
	bcc.s	.c9
	moveq	#0,d3
	move.b	(a2,d2.w),d3
	beq.s	.c8
	add.w	d3,d3
	move.w	(a7,d3.w),d0
	addq.w	#1,(a7,d3.w)
	add.w	d0,d0
	move.w	d2,32(a5,d0.w)
	move.w	32(a7,d3.w),d0		; its code
	addq.w	#1,32(a7,d3.w)
	lsr.w	#1,d3
	cmp.w	d5,d3
	bhi.s	.c8			; (longer than the lookup)
	moveq	#0,d1			; the code reversed (LSB first), by
	move.b	d0,d1			; bytes from gz_rev
	move.b	gz_rev(pc,d1.w),d1
	lsl.w	#8,d1
	lsr.w	#8,d0
	move.b	gz_rev(pc,d0.w),d1
	moveq	#16,d6
	sub.w	d3,d6
	lsr.w	d6,d1
	move.w	d2,d0
	lsl.w	#4,d0
	or.w	d3,d0
	moveq	#1,d6
	lsl.w	d3,d6
	add.w	d6,d6
	add.w	d1,d1
	move.w	d7,d3
	add.w	d3,d3
.fl:	move.w	d0,(a3,d1.w)
	add.w	d6,d1
	cmp.w	d3,d1
	bcs.s	.fl
.c8:	addq.w	#1,d2
	bra.s	.c4
.c9:	lea	64(a7),a7
	movem.l	(a7)+,d0-d7/a0-a6
	rts

gz_rev:	; bytes reversed
	dc.b	0,128,64,192,32,160,96,224,16,144,80,208,48,176,112,240,8,136,72,200,40,168,104,232,24,152,88,216,56,184,120,248
	dc.b	4,132,68,196,36,164,100,228,20,148,84,212,52,180,116,244,12,140,76,204,44,172,108,236,28,156,92,220,60,188,124,252
	dc.b	2,130,66,194,34,162,98,226,18,146,82,210,50,178,114,242,10,138,74,202,42,170,106,234,26,154,90,218,58,186,122,250
	dc.b	6,134,70,198,38,166,102,230,22,150,86,214,54,182,118,246,14,142,78,206,46,174,110,238,30,158,94,222,62,190,126,254
	dc.b	1,129,65,193,33,161,97,225,17,145,81,209,49,177,113,241,9,137,73,201,41,169,105,233,25,153,89,217,57,185,121,249
	dc.b	5,133,69,197,37,165,101,229,21,149,85,213,53,181,117,245,13,141,77,205,45,173,109,237,29,157,93,221,61,189,125,253
	dc.b	3,131,67,195,35,163,99,227,19,147,83,211,51,179,115,243,11,139,75,203,43,171,107,235,27,155,91,219,59,187,123,251
	dc.b	7,135,71,199,39,167,103,231,23,151,87,215,55,183,119,247,15,143,79,207,47,175,111,239,31,159,95,223,63,191,127,255
gz_lbase:	dc.w	3,4,5,6,7,8,9,10,11,13,15,17,19,23,27,31,35,43,51,59,67,83,99,115,131,163,195,227,258
gz_lext:	dc.w	0,0,0,0,0,0,0,0,1,1,1,1,2,2,2,2,3,3,3,3,4,4,4,4,5,5,5,5,0
gz_dbase:	dc.w	1,2,3,4,5,7,9,13,17,25,33,49,65,97,129,193,257,385,513,769,1025,1537,2049,3073,4097,6145,8193,12289,16385,24577
gz_dext:	dc.w	0,0,0,0,1,1,2,2,3,3,4,4,5,5,6,6,7,7,8,8,9,9,10,10,11,11,12,12,13,13
gz_clord:	dc.b	16,17,18,0,8,7,9,6,10,5,11,4,12,3,13,2,14,1,15
	even
