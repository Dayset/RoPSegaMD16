; Stand-alone demo of the from-scratch iso engine (#336), see tools/kit_demo.py.
; The camera walks a scripted path; a ring of 44 x 31 tiles on Plane A is kept
; around it. A new column / row of tiles is composed from the kit (4 bpp tiles,
; a pixel is opaque when not 0) in painter order and sent to VRAM, one VRAM
; tile per ring cell (no sharing).

RAM	equ $FFFF8000
FRAME	equ RAM+0
PIDX	equ RAM+2
CX	equ RAM+4
CY	equ RAM+6
CL0	equ RAM+8
RT0	equ RAM+10
JCL	equ RAM+12
JCH	equ RAM+14
JRL	equ RAM+16
JRH	equ RAM+18
NCV	equ RAM+20
NRV	equ RAM+22
WX	equ RAM+24
WY	equ RAM+26
WYH	equ RAM+28
ULO	equ RAM+30
UHI	equ RAM+32
VLO	equ RAM+34
VHI	equ RAM+36
VB	equ RAM+38
FIG	equ RAM+56
COLM	equ RAM+52		; 1: a column job (entries by column)
CW	equ RAM+54
JMAX	equ RAM+40		; stats: longest job (frames)
JSUM	equ RAM+42		; frames spent in jobs
JCNT	equ RAM+44		; jobs
JBLT	equ RAM+46		; blits of the last job (long)
BUF	equ RAM+$100		; 44 tiles of 32 bytes
VDPD	equ $C00000
VDPC	equ $C00004

	include "nfr.inc"

	org 0
	dc.l $00FFFE00,start
	dcb.l 26,def
	dc.l def,def,vint,def
	dcb.l 32,def
	org $100
	dc.b "SEGA MEGA DRIVE "
	dc.b "(C)RPKT 2026.DEC"
	dc.b "KIT COMPOSER DEMO"
	dcb.b 31,32
	dc.b "KIT COMPOSER DEMO"
	dcb.b 31,32
	dc.b "GM 00000000-00"
	dc.w 0
	dc.b "J               "
	dc.l 0,$FFFFF,$FF0000,$FFFFFF
	dcb.b 12,32
	dcb.b 12,32
	dcb.b 40,32
	dc.b "JUE             "
	org $200

def:	rte

start:	move.w #$2700,sr
	move.b $A10001,d0
	andi.b #$0F,d0
	beq.s .t
	move.l #'SEGA',$A14000
.t:	tst.w VDPC
	lea vregs(pc),a0
	moveq #24-1,d0
.r:	move.w (a0)+,VDPC
	dbra d0,.r
	move.l #$40000000,VDPC		; clear VRAM
	move.w #$3FFF,d0
	moveq #0,d1
.v:	move.l d1,VDPD
	dbra d0,.v
	move.l #$C0000000,VDPC		; CRAM <- the palette
	lea pal,a0
	moveq #15,d0
.p:	move.w (a0)+,VDPD
	dbra d0,.p
	move.l #$40000010,VDPC		; VSRAM
	move.l d1,VDPD
	move.l #$6C800002,VDPC		; Buc's 16 images -> tiles 1380-1635 ($AC80)
	lea buc,a0
	move.w #(16*512/4)-1,d0
.b:	move.l (a0)+,VDPD
	dbra d0,.b
	lea RAM,a0			; clear our RAM
	move.w #($100/4)-1,d0
.m:	move.l d1,(a0)+
	dbra d0,.m
	lea path,a0
	move.w (a0),CX
	move.w 2(a0),CY
	; ring origin and the whole ring, display off
	move.w CX,d0
	asr.w #3,d0
	subq.w #1,d0
	move.w d0,CL0
	move.w CY,d0
	asr.w #3,d0
	subq.w #1,d0
	move.w d0,RT0
	moveq #0,d5
.f:	move.w CL0,d0
	add.w d5,d0
	move.w d0,JCL
	move.w d0,JCH
	bsr.w colrows
	bsr.w dojob
	addq.w #1,d5
	cmpi.w #44,d5
	blt.s .f
	clr.w JMAX
	clr.w JSUM
	clr.w JCNT
	move.w FRAME,d0
	move.w #$8164,VDPC		; display and vblank interrupt on
	move.w #$2000,sr

main:	move.w CX,d0
	asr.w #3,d0
	subq.w #1,d0
	cmp.w CL0,d0
	bgt.s .r
	blt.s .l
	move.w CY,d1
	asr.w #3,d1
	subq.w #1,d1
	cmp.w RT0,d1
	bgt.s .d
	blt.s .u
	move.w FRAME,d0
.w:	cmp.w FRAME,d0
	beq.s .w
	bra.s main
.r:	addq.w #1,CL0
	move.w CL0,d0
	addi.w #43,d0
	bra.s .c
.l:	subq.w #1,CL0
	move.w CL0,d0
.c:	move.w d0,JCL
	move.w d0,JCH
	bsr.w colrows
	bsr.w dojob
	bra.s main
.d:	addq.w #1,RT0
	move.w RT0,d0
	addi.w #30,d0
	bra.s .e
.u:	subq.w #1,RT0
	move.w RT0,d0
.e:	move.w d0,JRL
	move.w d0,JRH
	move.w CL0,JCL
	move.w CL0,d0
	addi.w #43,d0
	move.w d0,JCH
	bsr.w dojob
	bra.w main

colrows:	; the ring's rows for a column job
	move.w RT0,JRL
	move.w RT0,d0
	addi.w #30,d0
	move.w d0,JRH
	rts

dojob:	move.w FRAME,-(a7)
	bsr.w compose
	bsr.w upload
	move.w FRAME,d0
	sub.w (a7)+,d0
	add.w d0,JSUM
	addq.w #1,JCNT
	cmp.w JMAX,d0
	ble.s .x
	move.w d0,JMAX
.x:	rts

vint:	movem.l d0-d2/a0,-(a7)
	addq.w #1,FRAME
	move.w PIDX,d0
	mulu #6,d0
	lea path,a0
	adda.w d0,a0
	move.w (a0)+,CX
	move.w (a0)+,CY
	move.w (a0),FIG
	move.w PIDX,d0
	addq.w #1,d0
	cmpi.w #NFR,d0
	blt.s .i
	moveq #0,d0
.i:	move.w d0,PIDX
	move.l #$78000003,VDPC		; horizontal scroll table $F800
	move.w CX,d1
	neg.w d1
	andi.w #$3FF,d1
	move.w d1,VDPD
	move.w d1,VDPD
	move.l #$40000010,VDPC		; vertical scroll
	move.w CY,d2
	andi.w #$3FF,d2
	move.w d2,VDPD
	move.w d2,VDPD
	move.l #$70000003,VDPC		; Buc: one 4x4 sprite at ($90, $52)
	move.w #128+82,VDPD
	move.w #$0F00,VDPD
	move.w FIG,VDPD
	move.w #128+144,VDPD
	movem.l (a7)+,d0-d2/a0
	rte

; ---------------------------------------------------------------- composer
; BUF <- the tiles of columns JCL..JCH x rows JRL..JRH, painter order
BLIT	macro
	move.l (a6)+,d0
	move.l d0,d1
	lsr.l #1,d1
	or.l d0,d1
	move.l d1,d2
	lsr.l #2,d2
	or.l d2,d1
	andi.l #$11111111,d1
	move.l d1,d2
	lsl.l #4,d2
	sub.l d1,d2
	not.l d2
	and.l d2,(a5)
	or.l d0,(a5)+
	endm

compose:
	movem.l d0-d7/a0-a6,-(a7)
	move.w JCH,d0
	sub.w JCL,d0
	addq.w #1,d0
	move.w d0,NCV
	move.w JRH,d1
	sub.w JRL,d1
	addq.w #1,d1
	move.w d1,NRV
	mulu d1,d0
	lsl.w #3,d0
	subq.w #1,d0
	lea BUF,a0
	moveq #0,d2
.cl:	move.l d2,(a0)+
	dbra d0,.cl
	move.w JCL,d0
	subi.w #14,d0
	asr.w #1,d0
	move.w d0,ULO
	move.w JCH,d0
	asr.w #1,d0
	move.w d0,UHI
	move.w JRL,d0
	subi.w #23,d0
	move.w d0,VLO
	move.w JRH,d0
	subq.w #1,d0
	move.w d0,VHI
	clr.w COLM
	move.w JCL,d0
	cmp.w JCH,d0
	bne.s .nc
	move.w #1,COLM
.nc:	clr.w WX
.wx:	move.w WX,d0
	move.w VLO,d1
	sub.w d0,d1
	move.w d0,d2
	addi.w #64,d2
	sub.w UHI,d2
	cmp.w d1,d2
	ble.s .a
	move.w d2,d1
.a:	tst.w d1
	bge.s .b
	moveq #0,d1
.b:	move.w VHI,d3
	sub.w d0,d3
	move.w d0,d2
	addi.w #64,d2
	sub.w ULO,d2
	cmp.w d3,d2
	bge.s .c
	move.w d2,d3
.c:	cmpi.w #63,d3
	ble.s .d
	moveq #63,d3
.d:	cmp.w d1,d3
	blt.s .nx
	move.w d1,WY
	move.w d3,WYH
.wy:	bsr.w cell
	move.w WY,d0
	addq.w #1,d0
	move.w d0,WY
	cmp.w WYH,d0
	ble.s .wy
.nx:	move.w WX,d0
	addq.w #1,d0
	move.w d0,WX
	cmpi.w #64,d0
	blt.w .wx
	movem.l (a7)+,d0-d7/a0-a6
	rts

cell:	move.w WY,d0
	lsl.w #6,d0
	add.w WX,d0
	add.w d0,d0
	lea map,a0
	move.w (a0,d0.w),d0
	beq.w .ret
	add.w d0,d0
	lea ctoff,a0
	move.w (a0,d0.w),d0
	lea ctdata,a2
	adda.w d0,a2
	move.w (a2)+,d6
	subq.w #1,d6
	bmi.w .ret
	move.w WX,d4
	sub.w WY,d4
	addi.w #64,d4
	add.w d4,d4
	sub.w JCL,d4			; 2u - first column
	tst.w COLM
	beq.s .fl
	move.w d4,d0
	neg.w d0			; a column job: the piece column wanted
	bmi.w .ret
	cmpi.w #14,d0
	bgt.w .ret
	move.w d0,CW
.fl:	move.w WX,d0
	add.w WY,d0
	addq.w #8,d0
	sub.w JRL,d0
	move.w d0,VB			; v + 8 - first row
.part:	move.w (a2)+,d0			; record offset
	move.w (a2)+,d5			; level
	neg.w d5
	add.w VB,d5			; row of the piece's row 0
	andi.l #$FFFF,d0
	lea recs,a3
	adda.l d0,a3
	move.w (a3)+,d7			; entries, the column index, the entries
	movea.l a3,a1
	lea 16(a3),a3
	tst.w COLM
	beq.s .sc
	move.w CW,d2
	moveq #0,d0
	move.b (a1,d2.w),d0
	moveq #0,d7
	move.b 1(a1,d2.w),d7
	sub.w d0,d7
	lsl.w #2,d0
	adda.w d0,a3
.sc:	subq.w #1,d7
	bmi.w .pn
.e:	move.w (a3)+,d1			; kit tile
	moveq #0,d0
	move.b (a3)+,d0			; row in the piece
	moveq #0,d3
	move.b (a3)+,d3			; column in the piece
	add.w d5,d0
	bmi.w .n
	cmp.w NRV,d0
	bge.w .n
	add.w d4,d3
	bmi.w .n
	cmp.w NCV,d3
	bge.w .n
	mulu NRV,d3
	add.w d0,d3
	lsl.w #5,d3
	lea BUF,a5
	adda.w d3,a5
	andi.l #$FFFF,d1
	lsl.l #5,d1
	lea kit,a6
	adda.l d1,a6
	addq.l #1,JBLT
	BLIT
	BLIT
	BLIT
	BLIT
	BLIT
	BLIT
	BLIT
	BLIT
.n:	dbra d7,.e
.pn:	dbra d6,.part
.ret:	rts

; BUF -> VRAM and Plane A, tile by tile
upload:	movem.l d0-d7/a0-a6,-(a7)
	lea BUF,a0
	move.w JCL,d6
	move.w NCV,d5
	subq.w #1,d5
.uc:	move.w JRL,d7
	move.w NRV,d4
	subq.w #1,d4
.ur:	bsr.w tile
	addq.w #1,d7
	dbra d4,.ur
	addq.w #1,d6
	dbra d5,.uc
	movem.l (a7)+,d0-d7/a0-a6
	rts

tile:	move.l (a0),d0			; d6 column, d7 row, a0 -> its 32 bytes
	or.l 4(a0),d0
	or.l 8(a0),d0
	or.l 12(a0),d0
	or.l 16(a0),d0
	or.l 20(a0),d0
	or.l 24(a0),d0
	or.l 28(a0),d0
	moveq #0,d3
	tst.l d0
	beq.s .nt
	moveq #0,d1
	move.w d6,d1
	divu #44,d1
	swap d1
	mulu #31,d1
	moveq #0,d2
	move.w d7,d2
	divu #31,d2
	swap d2
	add.w d2,d1
	addq.w #1,d1
	move.w d1,d3			; the plane's entry
	moveq #0,d2
	move.w d1,d2
	lsl.l #5,d2
	bsr.w vcmd
	lea VDPD,a1
	move.w sr,-(a7)
	ori.w #$0700,sr
	move.l d2,VDPC
	move.l (a0)+,(a1)
	move.l (a0)+,(a1)
	move.l (a0)+,(a1)
	move.l (a0)+,(a1)
	move.l (a0)+,(a1)
	move.l (a0)+,(a1)
	move.l (a0)+,(a1)
	move.l (a0)+,(a1)
	move.w (a7)+,sr
	bra.s .nm
.nt:	lea 32(a0),a0
.nm:	moveq #0,d2
	move.w d7,d2
	andi.w #31,d2
	lsl.w #6,d2
	moveq #0,d1
	move.w d6,d1
	andi.w #63,d1
	add.w d1,d2
	add.w d2,d2
	addi.l #$E000,d2
	bsr.w vcmd
	move.w sr,-(a7)
	ori.w #$0700,sr
	move.l d2,VDPC
	move.w d3,VDPD
	move.w (a7)+,sr
	rts

vcmd:	move.l d2,d0			; d2 = VRAM address -> write command
	andi.l #$3FFF,d2
	swap d2
	moveq #14,d1
	lsr.w d1,d0
	or.w d0,d2
	ori.l #$40000000,d2
	rts

vregs:	dc.w $8004,$8104,$8238,$8334,$8407,$8578,$8600,$8700
	dc.w $8800,$8900,$8AFF,$8B00,$8C81,$8D3E,$8E00,$8F02
	dc.w $9001,$9100,$9200,$9300,$9400,$9500,$9600,$9700

pal:	incbin "pal.bin"
path:	incbin "path.bin"
	even
buc:	incbin "buc.bin"
	even
ctoff:	incbin "ctoff.bin"
	even
ctdata:	incbin "ctdata.bin"
	even
recs:	incbin "recs.bin"
	even
map:	incbin "map.bin"
	even
kit:	incbin "kit.bin"
