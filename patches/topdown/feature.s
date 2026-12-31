; topdown feature.s — top-down smooth-scrolling test view on the original
; engine (issue #249). Game logic, input, menus, messages, map data and
; RAM are the original's; only the world picture is replaced:
;
;   * the world is drawn top-down on Plane A/B (name table $0000, 64x32
;     tiles) as 16x16 blocks, one per map cell, using the game's own map
;     tileset (record 10 + descriptor table $1AE98, the tiles the map
;     screen uses) pixel-doubled to 2x2 tiles at load time;
;   * characters with a map-draw record are 16x16 sprite "blobs"
;     (yellow = the party leader's figure, white = everyone else);
;   * every frame the camera, the hardware scroll and the blob positions
;     are recomputed: blobs slide from their previous cell to their new
;     cell over one game tick, the camera follows the leader's blob, and
;     the plane is a ring buffer that gets one new column/row of cells
;     when the camera crosses a cell edge (Landstalker/Sonic streaming);
;   * the room render (clear 26 KB + 10x10 terrain decode + 26 KB DMA
;     during active display, ~20 frames/tick) is removed; the main loop
;     is frame-locked instead: each world tick takes exactly TD_T1
;     frames in the overworld and TD_T2 in rooms (the original's
;     measured average pace), and the waiting time is spent updating the
;     picture once per frame.
;
; A+B+C cycles smooth fullscreen (free leader controller) -> original
; -> quantized cell steps with smooth fullscreen view (the game owns
; movement, pad passes untouched, camera glides) -> smooth fullscreen
; again (#252: the game's own iso render, run only on a
; camera step and resumable across ticks, tiled into a pool on Plane B
; at global positions, hardware-scrolled behind a fixed parchment
; frame; see "SMOOTH ISO VIEW" below).
;
; The window plane keeps the HUD, messages and menus exactly as the game
; draws them; the room-bitmap cells of the window are pointed at the
; transparent font blank so the world shows through.
;
; Hooks (hooks.csv):
;   $01B958  jsr clear_decode_buffer        -> jsr td_tick (+ bra past
;            the map_chunk_pos call, bytes hook at $01B95E)
;   $01B9E8  jsr dma_upload (room DMA) -> jsr td_dma (original view only)
;   $001352  joypad_queue_pop body -> jsr td_pad (A+B+C = switch views)
;   $01B97E  jsr menu_format -> jsr td_menufmt (menu_format waits for
;            a VBlank and rewrites the HUD sprites; update right after)
;   $00D2BE  tst.w $FF00AC (main loop head) -> jsr td_poll_head
;   $00D432  jsr queue_depth -> jsr td_command_depth
;   $00D97E  jsr combat_turn_run -> jsr td_poll_turn
;   $013876  move.w $FF0016,d0 (wait_vblank's loop) -> jsr td_wv
;   $0118A6  jsr vdp_data_write (gfx_tilemap_draw) -> jsr td_vdw
;   $01191A  jsr vdp_data_write (gfx_tilemap_fill_seq) -> jsr td_vdw
;   $0227FC  move.w d4,d0 / muls.w #$34,d0 (combat_turn_run char loop
;            head) -> jsr td_poll (one picture update per new frame
;            while the per-character logic runs)
;
; RAM: $FFDC00-$FFE55F (+ iso pool tables $FFD2EA-$FFDA07) (free in play: the attract buffer ends at
; $FFDBEA, the stack low-water mark seen on the playtest routes is
; $FFE972; the boot RAM clear resets it).

	org ORGVAL

; ---- tuning ----------------------------------------------------------
	ifd	SIZE8M			; pre-drawn view: one steady walk
TD_WALK		equ 16		; frames per cell walked, overworld and rooms
TD_T1		equ TD_WALK	; frames per world tick, overworld (orig avg 26.5)
TD_T2		equ TD_WALK	; frames per world tick, rooms (orig 17.0)
	else
TD_T1		equ 26		; frames per world tick, overworld (orig avg 26.5)
TD_T2		equ 17		; frames per world tick, rooms (orig 17.0)
	endif
TD_TC		equ 2		; combat arena tick period (frames)
TD_TF		equ 22		; overworld on the dragon (orig attract flight 22.0)
TD_TS		equ 10		; boat / ship (orig over open sea 17-19)
	ifd	SIZE8M
TD_TB		equ TD_WALK	; big rooms: no render to wait for in the
	else			; pre-drawn view (and the grid search is fast)
TD_TB		equ 22		; big (32x32) rooms (orig room 156: 22)
	endif
TD_SLOT0	equ 68		; first sprite slot for blobs (game uses <= 67)
TD_NSLOT	equ 12		; our sprite slots (2 HUD box + figures)
TD_NFIG		equ 10		; figure sprites max
TD_BOXT		equ 802		; HUD box: 12 solid parchment tiles (bank offset)
TD_VC		equ 84		; screen line the leader is centred on
TD_NFC		equ 25		; figure images cached in VRAM (4x4 tiles each)
TA_W		equ 42		; window columns (wider ran out of VRAM slots: pink holes)
TA_H		equ 28		; window rows: 26 shown + 2 (TA_W x TA_H <= TA_N)
				; camera runs ahead of the loading, #308)
TD_SHL		equ 3		; extra cell columns left (shear: 42 px at line 0)
TD_SHR		equ 8		; extra cell columns right (shear: 69 px at line 223)
TD_NROW		equ 16		; cell rows drawn (the whole ring)
TD_BTAB		equ $C000	; static Plane B table (HUD band), bank tiles $600-$67F
TD_BROW		equ 20		; first window row of the HUD band
TD_FCB		equ 273		; first cache tile, relative to TD_BASE

; ---- game addresses --------------------------------------------------
FRAME		equ $FF0012	; low word of the VBlank counter
MODE		equ $FF00AE	; 1 overworld, 2 room
LOC		equ $FF0E98	; location ($FFFF = overworld)
LEADER		equ $FF02B2	; party leader char index
CHARS		equ $FF02B4	; 56 x $34 char structs
RECS		equ $FFFFB0CC	; 56 x 12 map-draw records
GRIDPTR		equ $FFFFA7FC	; -> geometry struct (+0 W, +2 H)
BANKBASE	equ $FFFF8674	; room bitmap tile base ($38E)
FONTBLK		equ $FFFF8640	; transparent font blank tile
SPRBASE		equ $FFFF8644	; sprite table base ($2400 in layout G)
VDP_DATA	equ $C00000
VDP_CTRL	equ $C00004
CELLREAD	equ $01C176	; map_chunk_cache_read(x, y) -> d0 = ptr to word
MAPDECODE	equ $01383C	; map_decode(rec) -> d0 = $FF1EC0
DMAUP		equ $00DA04	; dma_upload(src.l, dest.l, words.w)
DESC		equ $01AE98	; 512-word map tile descriptors
DECBUF		equ $FF1EC0	; decode buffer (free while top-down runs)

; ---- state -----------------------------------------------------------
TD		equ $FFFFDC00	; (RAM at $FF8000+ written sign-extended:
				; abs.w addressing, see patches/topdown/vasm-opt)
TD_MAGIC	equ TD+$00	; $7D7D when initialised
TD_VALID	equ TD+$02	; plane content valid
TD_TILES	equ TD+$04	; tiles uploaded
TD_LASTFR	equ TD+$06	; frame of the last picture update
TD_TICKFR	equ TD+$08	; frame the last tick ended
TD_MODE		equ TD+$0A
TD_LOC		equ TD+$0C
TD_CAMX		equ TD+$0E	; camera: world pixel at screen (0,0)
TD_CAMY		equ TD+$10
TD_CX0		equ TD+$12	; first drawn cell column / row
TD_CY0		equ TD+$14
TD_PERIOD	equ TD+$16	; current tick period (frames)
TD_BASE		equ TD+$18	; VRAM tile index of our tiles
TD_W		equ TD+$1A	; map size in cells
TD_H		equ TD+$1C
TD_GRID		equ TD+$1E	; long: geometry struct pointer
TD_MAPSENT	equ TD+$22	; expected word inside map tile 128
TD_NB		equ TD+$24	; blobs in the list
TD_LEADOK	equ TD+$26	; leader position valid
TD_LEADX	equ TD+$28	; leader world pixel
TD_LEADY	equ TD+$2A
TD_GHEAD	equ TD+$2C	; game's first sprite (sprite 0's own link)
TD_CANX		equ TD+$2E	; may extract one figure image this update
TD_STAMP	equ TD+$30	; figure-cache LRU clock
TD_OFF		equ TD+$32	; 1 = the original isometric view (A+B+C toggles)
TD_REQ		equ TD+$34	; view switch requested by td_pad
TD_PADC		equ TD+$36	; A+B+C held (switch latched until release)
TD_ANIMFR	equ TD+$38	; frame the last water toggle started
TD_ANIMI	equ TD+$3A	; water quadrant tiles still to toggle
TD_LAY		equ TD+$3C	; our VDP registers (R4/R11/R17/R18) are installed
TQ_S0		equ TD+$3E	; words to go to the game's sprite 0 link word
TD_LIST		equ TD+$40	; TD_NSLOT x (px.w, py.w, tile.w, kind.w) = 96 B
TD_CHR		equ TD+$A0	; 56 x 10: lx, ly (target cell), fpx, fpy (from px), t0
TD_ROW		equ TD+$2E0	; 36-word window row buffer
TD_SCOV		equ TD_ROW	; 28 x (lo.b, hi.b): cells lo..hi-1 of the row are
				; under a game sprite, hi 0 none (td_gcov, built
				; and read inside td_sprites; td_hud's TD_ROW use
				; runs with TD_BUSY set, so never meanwhile)
TD_FC		equ TD+$328	; TD_NFC x (key.w, stamp.w): figure image cache
TD_UPTXT	equ TD+$328+4*TD_NFC	; window rows above the band hold text
TD_BAND		equ TD_UPTXT+2	; HUD band mode active
TD_YMAX		equ TD_UPTXT+4	; sprites below this cell top are culled
TD_MSG		equ TD_UPTXT+6	; other text in the HUD rows (a message)
TD_HASBOX	equ TD_UPTXT+8	; the HUD box holds moved HUD words
TD_BOX		equ TD_UPTXT+10	; draw the HUD box backdrop sprites
TD_BUSY		equ TD_UPTXT+12	; main thread is inside our code
TD_STAIL	equ TD_UPTXT+14	; our last sprite: size<<8 | slot (0: none linked)
TD_BTOP		equ TD_UPTXT+16	; first plane tile row of the HUD band
TD_GSPON	equ TD_UPTXT+18	; game sprites above the band get priority
TD_RAISED	equ TD_UPTXT+20	; 64 B (unused since #297)
MG_CACHE	equ TD_RAISED	; mg_find: 16 x (id, layer<<10|cell)
TD_GSP		equ TD_RAISED+64	; 80 words: tile word we gave priority to
TD_WROW		equ TD_GSP+160	; 40-word window row buffer
TD_ROWB		equ TD_WROW+80	; 64-word plane row buffer
TD_ISO		equ TD_ROWB+128	; smooth iso view (with TD_OFF = 0)
TD_IREQ		equ TD_ISO+2	; iso render requested
TD_REND		equ TD_ISO+4	; inside our map_chunk_pos call (no figures)
TD_ICX		equ TD_ISO+6	; camera cell of the plane picture ($8000 none)
TD_ICY		equ TD_ISO+8
TD_IOX		equ TD_ISO+10	; global tile column / row of bitmap tile (0,0)
TD_IOY		equ TD_ISO+12
TD_INX		equ TD_ISO+14	; the same for the render in progress
TD_INY		equ TD_ISO+16
TD_IGEN		equ TD_ISO+18	; render generation (tile pool ages)
TD_IGX		equ TD_ISO+20	; camera: global pixel at screen (0,0)
TD_IGY		equ TD_ISO+22
TD_NFCV		equ TD_ISO+24	; figure cache slots in use
TD_MAIN		equ TD_ISO+26	; this update may call the game (main thread)
TD_TLIFT	equ TD_ISO+28	; lift of the char being listed (iso)
TD_UNFR		equ TD_ISO+30	; td_iso_winfix: remove the frame instead
TD_ICAM		equ TD_ISO+32	; camera glide (lx, ly, fpx, fpy, t0) = 10 B
TD_CLK		equ TD_ISO+42	; 4 x 56 words: lift cell x, y, lift, last image key
TD_XF		equ TD_CLK+448	; the blob list is already in iso screen form
TD_INWF		equ TD_XF+2	; inside td_iso_winfix
TD_ISOU		equ TD_INWF+2	; iso chosen (A+B+C); TD_ISO = in effect
TD_IRS		equ TD_ISOU+2	; iso render state: 0 idle, 1 render, 2 commit
TD_IROW		equ TD_ISOU+4	; next map_chunk_pos row (render) / bitmap row (commit)
TD_IRX		equ TD_ISOU+6	; camera cell of the render in progress
TD_IRY		equ TD_ISOU+8
TD_ISH		equ TD_ISOU+10	; its X-table shift
TD_IBAIL	equ TD_ISOU+12	; map_chunk_pos stopped early (tick time up)
TD_INOB		equ TD_ISOU+14	; no time limit (first picture)
TD_WFC		equ TD_ISOU+16	; iso tick counter (window scan cadence)
TD_CMX		equ TD_ISOU+18	; iso camera (1/TI_CU cell)
	ifd	SIZE8M
TI_CU		equ 128		; camera units per cell (8 = 1 px across): the
	else			; pre-drawn view's 16-px lattice (#320), 8 px a level
TI_CU		equ 112		; (the game's own render: 14 px, 7 a level)
	endif
TI_CMAX		equ 8		; camera move cap per frame and axis (<= 2 px)
TD_CMY		equ TD_ISOU+20
TD_ICFR		equ TD_ISOU+22	; frame of its last update
TD_NAMES	equ TD_ISOU+24	; 64-word plane row buffer
TD_NBUF		equ TD_NAMES+128	; 36-word name buffer (one bitmap row)
TD_ILIN		equ TD_NBUF+72	; the render in progress is linear (fast streams)
TD_TT		equ TD_ILIN+2	; 32 B: the tile being committed, contiguous
TD_OLD		equ TD_TT+32	; 128 words: the plane row's names, twice
TD_VMASK	equ TD_OLD+256	; long: plane rows known to be all void
TD_IPH		equ TD_VMASK+4	; terrain phase ($FF0092) of the plane picture
TD_IRPH		equ TD_IPH+2	; ... of the render in progress
TD_PCX		equ TD_IRPH+2	; camera cell seen last (prediction)
TD_PCY		equ TD_PCX+2
TD_DX		equ TD_PCY+2	; its last step (-1..1 per axis)
TD_DY		equ TD_DX+2
TD_MVFR		equ TD_DY+2	; frame of that step
TD_IST		equ TD_MVFR+2	; frame the render in progress started
TD_ILAT		equ TD_IST+2	; frames the last picture took (start to plane)
TD_ICOL		equ TD_ILAT+2	; render stopped inside a row: its next column
TD_ICOLR	equ TD_ICOL+2	; ... pending for the resumed row
TD_PSLOT	equ TD_ICOLR+2	; pool slots in use (rooms lend 128 to figures)
TD_PSL24	equ TD_PSLOT+2	; TD_PSLOT - 24 (probe window start range)
TD_PEND		equ TD_PSL24+2	; bank offset past the pool's last slot
TD_LF0		equ TD_PEND+2	; 56 words: a char's lift at the start of its slide
TD_LFD		equ TD_LF0+112	; 56 words: its lift drawn last
TD_LFT		equ TD_LFD+112	; 56 words: the slide start (t0) TD_LF0 belongs to
TD_CGX		equ TD_LFT+112	; game camera cell seen last (camera glide)
TD_CGY		equ TD_CGX+2
TD_CFX		equ TD_CGY+2	; camera at that step (glide start)
TD_CFY		equ TD_CFX+2
TD_CT0		equ TD_CFY+2	; frame of that step
TD_IHLD		equ TD_CT0+2	; finished render held back (ti_hold)
TD_IHF		equ TD_IHLD+2	; frame the hold began
TD_MSEEN	equ TD_IHF+2	; frame td_tick's wait saw last
TD_EROW		equ TD_MSEEN+2	; 40 words: frame words of a window row
TD_VSUM		equ TD_EROW+80	; VERIFY283: bitmap sum, own loop
TD_VOK		equ TD_VSUM+4	; renders equal / different
TD_VBAD		equ TD_VOK+2
TD_VROW		equ TD_VBAD+2	; 23 longs: per-row sums, own loop
TD_VDIF		equ TD_VROW+92	; last mismatch: row mask (long), IRX, IRY
TI_WIN		equ TI_XSAVE+640	; 200 B: last picture's cell words [row*10+col]
				; (#278; decode buffer lines 164+: never drawn
				; by the linear render, the stack reaches
				; below TD_END while $E358 draws an overlay)
TI_WREC		equ TI_WIN+200	; 200 B: its record bytes (second grid, first)
TD_OVK		equ TI_WREC+200	; 56 words: char's occlusion decision, 0 = none yet
				; ($8000 | cell key, $4000 = needs an overlay)
TD_OVPX		equ TD_OVK+112	; overlay to build: cell x, y, figure lift, key
TD_OVPY		equ TD_OVPX+2
TD_OVPL		equ TD_OVPY+2
TD_OVPK		equ TD_OVPL+2	; (0 = none)
TD_OLOC		equ TD_OVPK+2	; location the cached overlays belong to
TD_OVDN		equ TD_OLOC+2	; an occlusion decided this update (one per)
TD_ARTOK	equ TD_OVDN+2	; rec 6's tiles are in VRAM: frame art on (#306)
	ifd	SIZE8M
TA_ON		equ TD_ARTOK+2	; $5A71: pre-drawn overworld in effect (#307)
TA_L		equ TA_ON+2	; loaded window: left column (global px / 8), $8000 none
TA_T		equ TA_L+2	; its top row (plane line / 8)
TA_HAND		equ TA_T+2	; next slot the allocator looks at
TA_B6		equ TA_HAND+2	; banks in mapper slots 6 / 7 (-1 unknown)
TA_B7		equ TA_B6+2
TA_GX		equ TA_B7+2	; camera before the window clamp
TA_GY		equ TA_GX+2
TA_A		equ TA_GY+2	; long: header of the area shown
TA_AR		equ TA_A+4	; 1 + its area number
TA_BAD		equ TA_AR+2	; the plane lost our tiles: fill it again
TA_LX		equ TA_BAD+2	; reserved (former camera lead, keep RAM layout)
TA_LY		equ TA_LX+2
TA_PH		equ TA_LY+2	; terrain phase drawn (0/1)
TA_PR		equ TA_PH+2	; phase sweep: next window row, -1 none
TA_SXY		equ TA_PR+2	; path correction: record x/y, blocked flag,
TA_SFL		equ TA_SXY+4	; side being tried, its direction
TA_TRY		equ TA_SFL+2
TA_PD		equ TA_TRY+2
TA_LS		equ TA_PD+2	; the side that worked last (1 or 3) first
TA_CTL		equ TA_LS+2	; leader controller on (#307 follow-up)
TA_OX		equ TA_CTL+2	; figure offset from the game's cell, 1/256 cell
TA_OY		equ TA_OX+2
TA_G0X		equ TA_OY+2	; the game's leader cell seen last
TA_G0Y		equ TA_G0X+2
TA_FACE		equ TA_G0Y+2	; facing 0-3 (N E S W)
TA_LH		equ TA_FACE+2	; direction held last (-1 none)
TA_CMT		equ TA_LH+2	; pad nibble to hand the game (a step), 0 none
TA_CF		equ TA_CMT+2	; frame the game took it (0: none pending)
TA_BLK		equ TA_CF+2	; the step was refused: back to the cell
TA_WPH		equ TA_BLK+2	; walk phase (1/256 cell travelled)
TA_MOV		equ TA_WPH+2	; moved this frame
TA_CFR		equ TA_MOV+2	; frame the controller last ran
TA_MISS		equ TA_CFR+2	; leader images shown late (count, a measure)
TA_NMENU	equ TA_MISS+32	; counts (a measure): updates by the menu path,
TA_NBAD		equ TA_NMENU+2	; by the bad path
TA_LP		equ TA_NBAD+2	; pad nibble of the direction held last
TA_TRN		equ TA_LP+2	; frame of a turn from standing (no step yet)
TA_LOST		equ TA_TRN+2	; the game decoded into DECBUF: tables gone
TA_WHO		equ TA_LOST+2	; the char the pad moves (ta_who)
TA_WFQ		equ TA_WHO+2	; ticks the window is cleaned every tick
TA_MSG0		equ TA_WFQ+2	; TD_MSG last tick
TA_LDB		equ TA_MSG0+2	; ta_look: the tile's front id (ta_front), 0 none
TA_BLIFT	equ TA_LDB+4	; the leader's lift (td_chars)
TA_OVK		equ TA_BLIFT+2	; overlay key: column, row, depth, level, area
TA_OVOK		equ TA_OVK+10	; overlay drawn (TA_OVT), at global TA_OVX/Y
TA_OVX		equ TA_OVOK+2
TA_OVY		equ TA_OVX+2
TA_WFF		equ TA_OVY+2	; frames the window is cleaned every 8th (bit 15: due)
TA_DFACE	equ TA_WFF+2	; the facing drawn: the way he moves (a
TA_POX		equ TA_DFACE+2	; corrected step goes sideways), TA_FACE
TA_POY		equ TA_POX+2	; standing
TA_LMF		equ TA_POY+2	; last frame he did not move
TA_CAP		equ TA_LMF+2
TA_DCAND	equ TA_CAP+2
TA_CDIR		equ TA_DCAND+2	; the step handed to the game: its direction
TA_SX		equ TA_CDIR+2	; the camera last shown (ta_clamp)
TA_PFP		equ TA_SX+4	; prefetch (ta_pfetch): progress, direction
TA_PFD		equ TA_PFP+2	; (1 right 2 left 3 down 4 up), the window
TA_PFL		equ TA_PFD+2	; it was for, the camera seen last
TA_PFT		equ TA_PFL+2
TA_PFGX		equ TA_PFT+2
TA_PFGY		equ TA_PFGX+2
TA_FPH		equ TA_PFGY+2	; figure animation phase held while he walks
TA_WSK		equ TA_FPH+2	; window scans: every other one while he walks
TA_CX		equ TA_WSK+2	; camera, 1/16 px (long): eased to the target
TA_CY		equ TA_CX+4
TA_RGX		equ TA_CY+4	; the camera's target before easing (tests)
TA_RGY		equ TA_RGX+2
TA_HELD		equ TA_RGY+2	; the camera held at the window's edge
TA_FARN		equ TA_HELD+2	; a far camera target seen (once: not yet)
TA_INV		equ TA_FARN+2	; ta_stream called by ta_vstream (VBlank)
TA_MSGT		equ TA_INV+2	; cb_msg: frame of the last combat message
TD_SCVK		equ TA_MSGT+2	; TD_SCOV (td_gcov) built again for this
TD_SCVH		equ TA_MSGT+4	; many frames more (0: kept while the game's
TD_SCVB		equ TA_MSGT+6	; first sprite and table base, these two,
TD_SCVP		equ TA_MSGT+8	; stay); the game's sprite words: set now
				; and, if queued, once TQ is empty (SCVP)
TA_HUDK		equ TA_MSGT+12	; ta_hud: the game wrote the HUD rows
TA_CEL		equ TA_MSGT+10	; ta_ctl: frames since it last ran (1-3)
TA_OVPEND	equ TA_MSGT+14	; overlay tiles in OVBUF, not yet in VRAM: 1 new
				; place set, 3 in the list (ta_ovl), 2 staged in
				; TP (they go up with those sprites: ta_ovw)
TA_SY		equ TA_SX+2	; a new drawn facing, seen once (2 frames turn it)	; how far a step goes before the game takes it
TA_OVT		equ 1958	; its 16 tiles: TA_N's last 16 slots
OVBUF		equ DECBUF+21376	; 512 B scratch (past the slot tables)
TV		equ DECBUF+21104	; overlays of the other figures (#405), between
				; the slot tables and OVBUF:
TV_N		equ TV+0	; figures listed by td_chars
TV_I		equ TV+2	; the next of them ta_occ looks at
TV_LC		equ TV+4	; the leader's figure: its char
TV_FULL		equ TV+6	; one had no overlay free: 1 + his char
TV_CUR		equ TV+8	; OVBUF is for: 0 the leader, else 1-TV_NOV
TV_ADR		equ TV+10	; ... its VRAM address, figure cache slot
TV_SLT		equ TV+12
TV_K		equ TV+14	; box being built: column, row, depth, level
TV_CH		equ TV+22	; ... its char
TV_L		equ TV+24	; TD_NFIG x (x, y (1/16 cell), lift, char)
TV_E		equ TV_L+8*TD_NFIG	; TV_NOV x (char or -1, column, row, depth)
TV_BUSY		equ 6		; figures listed: a busy room (ta_shim sheds work)
TV_NOV		equ 3		; overlays at most besides the leader's, each in
				; a figure cache slot (key $4001-$4003)
TV_DREL		equ 64		; tools/ow_atlas.py DREL
TA_LT		equ TA_MISS+2	; 5 x (cell x, y, lift): the leader's cell and
				; its neighbours, read ahead (main loop)
TA_CMTP		equ 16		; progress (1/256 cell) the step goes to the game
TA_TURN		equ 3		; frames a new facing is held before a step
TA_N		equ 1182	; tile slots (42 x 28 = 1176 cells: never short): bank 64-272, 401-827, rec 6's 436-873,
				; records 16-17's 1834-1973 (pad, gauges); 1974-2037:
				; figure images 8-11 (the leader's other facings)
TA_HUD		equ $7F0000	; their copy (restored on leaving)
TA_HEAD		equ DECBUF	; 512 words: hash bucket -> slot + 1
TA_SH		equ DECBUF+7552	; 2048 words: plane cell -> slot + 1, $FFFF blank
TA_ID		equ TA_SH+4096	; TA_N longs: slot -> tile id, -1 free
TA_NX		equ TA_ID+4*TA_N	; next slot + 1 in the bucket
TA_RC		equ TA_NX+2*TA_N	; cells of the loaded window using the slot
ATL		equ $210000	; tools/ow_atlas.py
FIGIMG		equ $700000	; tools/ow_atlas.py FIG
	endif
TD_END2		equ TD_VDIF+8
TD_ARN		equ TD_END2	; 1 native view, 2 first arena input pending
TD_QUANT	equ TD_ARN+2	; quantized cell steps, smooth fullscreen view
TD_RLAST	equ TD_QUANT	; (former free word, now TD_QUANT)
TD_RPER		equ TD_RLAST+2	; hold-to-buy state: flags/stage, countdown
TD_MSGF		equ TD_RPER+2	; cb_msg dialogue fill deferred, bitmap live
TD_MSGB		equ TD_MSGF+2	; 24 B: dialogue covered-cell bitmap
TD_HOLDL	equ TD_MSGB+24	; hold-to-buy last FRAME seen
TD_DLG		equ TD_HOLDL+2	; dialogue owned: 1 up, 2 exit fill skip
TD_PREV		equ TD_DLG+2	; vendor preview drawn this frame key
TD_DLGF		equ TD_PREV+2	; dialogue draw frame
TD_FDK		equ TD_DLGF+2	; td_fdstep's faded palette (TD_FDP) waits for
TD_FDP		equ TD_FDK+2	; td_vint to write it first thing in VBlank (long)
TD_HB1		equ TD_FDP+4	; 32 B: a half-width tile doubled (ta_up)
TD_HB2		equ TD_HB1+32	; 32 B: the same for ta_occ
TD_DK		equ TD_HB2+32	; display dark (ta_dark): 1
TD_DKC		equ TD_DK+2	; the backdrop colour it saved
TD_PG		equ TD_DKC+2	; small room built whole: page 1..4 (0: not)
TD_PGF		equ TD_DKC+4	; ... all four pages are on the plane
TD_PWM1		equ TD_DKC+6	; pool probe window - 1 (23; a whole room: 95)
	ifnd	SIZE8M
TA_ON		equ TD_DKC+8	; (always 0: the pre-drawn view is 8M only)
TA_LOST		equ TD_DKC+10
TA_MSGT		equ TD_DKC+12
TA_RES		equ TD_DKC+14	; cb_rset: resisted target + 1, 0 none
TD_END		equ TD_DKC+16
	else
TA_SW		equ TD_DKC+8	; shallow water: colours 2 / 4 swapped (0/1)
TA_SWT		equ TD_DKC+10	; frame of the last swap
TA_SWC		equ TD_DKC+12	; sweep: next slot to bring to the phase
TA_CHD		equ TD_DKC+14	; chests the game has the other way round
TA_CHI		equ TD_DKC+16	; than the picture (ta_chest): how many; poll:
TA_CHN		equ TD_DKC+18	; next chest, entries of the area's block
TA_CHA		equ TD_DKC+20	; long: the area's chest block, 0 none
TA_CHE		equ TD_DKC+24	; long: its entries
TA_CHS		equ TD_DKC+28	; 80 B: per chest 1 = the other way round
TA_RES		equ TD_DKC+108	; cb_rset: resisted target + 1, 0 none
TA_MSGH		equ TD_DKC+110	; cb_msg: -1 while a message is drawn, then
				; the frame it was (the HUD blanks wait: #401)
TD_TPH		equ TD_DKC+112	; animation phase the arena's last turn ran in
TD_END		equ TD_DKC+114
	endif

TI_NSLOT	equ 639		; iso tile pool slots (hash table, 24-slot probe)
TI_PHASH	equ $FFFFD2EA	; pool hashes (words) + ages (bytes): in the
TI_PGEN		equ TI_PHASH+2*TI_NSLOT	; attract buffer, unused in play
TI_POOLB	equ 401		; bank offset of pool slots 256-638 (401-783)
; text queue (#289): the game's window-plane writes, staged here and
; written in VBlank (tq_*). The attract buffer's tail, past the pool ages.
TQ		equ $FFFFDA70
TQ_ON		equ TQ+0	; $7151: queue initialised
TQ_HD		equ TQ+2	; next run to write (byte offset into TQ_BUF)
TQ_TL		equ TQ+4	; end of the queued bytes
TQ_RUN		equ TQ+6	; the open run's header, -1 none
TQ_ADR		equ TQ+8	; VRAM address of the open sequence's next word
TQ_OPN		equ TQ+10	; 1: the game's open sequence goes to the queue,
				; 2: it writes sprite 0 (tq_s0)
TQ_WIN		equ TQ+12	; 1: it writes the window (counted, VBCNT)
TQ_NMID		equ TQ+14	; long (VBCNT): window words written mid-frame
TQ_NQ		equ TQ+18	; long (VBCNT): words queued
TQ_BUF		equ TQ+22	; runs: address, count, words
TQ_SZ		equ 256		; (ends $FFDB86)
; the fight's extra colours (ar_*, 8 MB): in the iso pool's room, which
; stands empty in the arena and is built again after it
AR		equ TI_PHASH
AR_ON		equ AR+0	; $A7C0: the arena's own picture is up
AR_CMD		equ AR+2	; long: the game's open VDP address, kept in
				; step (ar_ctl, ar_addr, ar_data)
AR_PEND		equ AR+6	; 1: only its first word is written
AR_PTR		equ AR+8	; long: the next line event (ar_ev)
AR_P2		equ AR+12	; long: the palette the game loaded in line 2,
				; 0 its usual one (then the new shades)
AR_LVL		equ AR+16	; fade level (8: full)
AR_DIRTY	equ AR+18	; 1: AR_NEW is ready, VBlank takes it
AR_BOT		equ AR+20	; 16 words: the portrait's palette
AR_SHOW		equ AR+52	; what the interrupts write:
AR_T3		equ AR_SHOW+0	; 16 words, line 3 above the text box
AR_T2		equ AR_T3+32	; 9 words, line 2 entries 4-12
AR_BD		equ AR_T2+18	; 3 x 2 words, entries 4-5 further down
AR_B3		equ AR_BD+12	; 16 words, line 3 from the text box on
AR_SZ		equ 94
AR_NEW		equ AR_SHOW+AR_SZ	; the same, being built (ar_build)
AR_SUM		equ AR_NEW+AR_SZ	; 92 longs: ar_cdma's sums, and a byte
AR_SEG		equ AR_SUM+92*4	; for each: 1 changed (and an end)
ART		equ $1EB000	; tools/arena_art.py's blob
ART_N		equ ART+0	; tiles, map rows
ART_3		equ ART+4	; line 3
ART_2		equ ART+36	; line 2
ART_P		equ ART+68	; 32 B: the usual entry each one stands in for
ART_B		equ ART+100	; 4 x 2 words
ART_M		equ ART+116	; the map, 28 x 40 words
ART_T		equ ART_M+28*80	; the tiles
TQ_DEF		equ TQ_BUF+TQ_SZ	; 1: this VBlank left the queue (2/8 MB)
TD_CSUM		equ TQ_BUF+TQ_SZ+2	; 23 longs: the game's picture upload, a
TD_CINV		equ TD_CSUM+92	; sum per 36-tile row; 1: sums invalid
TQ_NSYNC	equ TD_CINV+2	; long (VBCNT): words written out at any line
TQ_BUD		equ 64		; words written before the picture update
				; (ends $FFDBE6, below the attract buffer's end)
; map queue (#289, pre-drawn view): its tile uploads and plane, HUD and
; overlay words, staged here by the main thread and written in VBlank
; after the picture (tb_*, the Ring of Perfection's way). DECBUF's tail
; past the debug words: a decode that reaches it wiped TA_ON first.
TB		equ $FF7F00
TB_ON		equ TB+0	; $7152: in use (as TQ: head, tail, open run,
TB_HD		equ TB+2	; its address; qw_core writes it out)
TB_TL		equ TB+4
TB_RUN		equ TB+6
TB_ADR		equ TB+8
TB_FL		equ TB+10	; the window as of the queue last empty (the
TB_FT		equ TB+12	; camera stays inside it too): left, top
TB_MK		equ TB+14	; a line in, still queued: the tail then (0:
TB_ML		equ TB+16	; none), and the window with it, shown
TB_MT		equ $FF7ED2	; once the head is past (tb_flush)
TB_PK		equ TB+18	; a line under way: 1 right 2 left 3 down 4 up
TB_PI		equ TB+20	; its next cell
TB_BUF		equ TB+22
TB_SZ		equ 1416	; (then TP, to $FF853E: DECBUF's end)
TP		equ TB_BUF+TB_SZ	; the picture's writes, staged by ta_iframe's
TP_ON		equ TP+0		; work after VBlank and written first next
TP_PF		equ TP+2		; VBlank (tp_flush): 1 sprites, 2 scroll
TP_N		equ TP+4		; our sprites in TP_SAT
TP_SCV		equ TP+6		; VSRAM word
TP_SCH		equ TP+8		; H-scroll word
TP_NI		equ TP+10	; leader images staged: TP_MAXI x
TP_IM		equ TP+12	; (ROM address.l, VRAM address.w, 0.w)
TP_MAXI		equ 4
TP_SAT		equ TP_IM+8*TP_MAXI	; 14 x 8 B: slots TD_SLOT0..
TB_NOG		equ $FF7ED4	; 1: td_sprites leaves td_gsp to ta_iframe
TB_HMK		equ $FF7ED6	; the HUD's words queued: the tail then
TB_DIR		equ $FF7ED0	; 1: written directly (the screen off)
TB_CAP		equ 800		; words a VBlank at most
TB_IDLE		equ 640		; water and prefetch only while the queue
				; holds less (the walk's lines first)
TI_EDGE		equ 784		; bank offset of the frame edge tiles (44)
TI_NFC		equ 8		; figure images cached in iso (tiles 273-400) ...
TI_NFCR		equ 16		; ... in rooms: 8 more in the pool's last 128
TI_NSLOTR	equ TI_NSLOT-128	; tiles (rooms: <= ~460 distinct per render)
TI_CX		equ 162		; hole centre and half sizes (screen px)
TI_CY		equ 98
TI_HW		equ 112
TI_HH		equ 64
XTAB		equ $FFFFAE7A	; map_chunk_pos X table (10 x 10 words)
CLEARBUF	equ $011DE8	; clear_decode_buffer
CHUNKPOS	equ $01BA4E	; map_chunk_pos(cx, cy): the 10 x 10 iso render
DESC2		equ $05EDC4	; iso cell descriptors (word per tile)
ISOFAST		equ $100000	; fast terrain streams (2 MB ROM, tools/iso_fast_streams.py)
TFAST		equ $1A0000	; their tiled form (tools/tile_fast_streams.py)
TF_XL		equ $10
TF_LENS		equ $490
TF_STUBS	equ $600
TF_EMPTY	equ $9A00
TF_HDR		equ $9E00
TI_LMAX		equ 160		; linear render: lines drawn (rows 20-22 are never
				; committed; their 3,456 B hold td_extract's save)
TI_XSAVE	equ DECBUF+TI_LMAX*144	; 640 B
E358		equ $00E358	; map_terrain_tile_lookup
MASKT		equ $0433C0	; its byte -> keep-mask table

TD_BANDL	equ 152		; first screen line of the HUD band (untinted)
TD_NBAND	equ 13		; plane tile rows treated as band (lines 145..255)
TD_WBROW	equ 18		; window rows from here: blanks with priority
				; (line 144: covers the band row's top part)

NOPOS		equ $8000

;=======================================================================
; td_tick — replaces the room render in redraw_check. Syncs the view
; with the game, then waits out the rest of the tick, updating the
; picture once per frame.
;=======================================================================
td_tick:
	movem.l	d0-d7/a0-a6,-(a7)
	cmpi.w	#$7D7D,TD_MAGIC
	bne.w	.on
	tst.w	TD_REQ			; A+B+C: free fullscreen -> original ->
	beq.w	.noreq			; quantized -> straight top-down -> free
	clr.w	TD_REQ
	tst.w	TD_ARN			; (not in the arena)
	bne.w	.noreq
	ifd	SIZE8M
	cmpi.w	#$5A71,TA_ON		; leaving the pre-drawn view: its plane
	bne.s	.na			; words off (they would show the next
	addq.w	#1,TD_BUSY		; view's tiles), records 16-17 and 6
	bsr.w	ta_pblank		; back
	bsr.w	ta_out
	subq.w	#1,TD_BUSY
.na:
	endif
	tst.w	TD_OFF
	bne.s	.toquant
	tst.w	TD_QUANT
	bne.s	.totop
	ifnd	ISOONLY
	tst.w	TD_ISOU
	bne.s	.toorg
	move.w	#1,TD_ISOU		; straight -> free iso (switched below)
	clr.w	TD_QUANT
	bra.s	.noreq
	else
	bra.s	.toorg
	endif
.totop:
	ifd	ISOONLY
	clr.w	TD_QUANT		; quantized -> free fullscreen,
	move.w	#1,TD_ISOU		; top-down renderer not assembled
	clr.w	TD_ISO
	clr.w	TD_VALID
	clr.w	TD_TILES
	bra.s	.noreq
	endif
	clr.w	TD_QUANT			; quantized -> straight top-down
	clr.w	TD_ISOU
	clr.w	TD_ISO
	clr.w	TD_VALID
	clr.w	TD_TILES
	bsr.w	td_hidehud		; no HUD box, no compass cluster
	bra.s	.noreq
.toorg:	clr.w	TD_QUANT			; free iso -> original
	clr.w	TD_ISOU
	addq.w	#1,TD_BUSY
	tst.w	TD_ISO
	beq.s	.o1
	bsr.w	td_iso_off
.o1:	bsr.w	td_restore
	move.w	#1,TD_OFF
	subq.w	#1,TD_BUSY
	bra.s	.noreq
.toquant:
	clr.w	TD_OFF			; original -> quantized fullscreen
	move.w	#1,TD_ISOU		; (ISOONLY: same smooth iso picture)
	move.w	#1,TD_QUANT
	clr.w	TD_ISO
	clr.w	TD_VALID		; reinstall from scratch
	clr.w	TD_TILES
.noreq:	cmpi.l	#$FFB0BC,GRIDPTR	; combat arena: the game's own
	bne.s	.narn			; (classic) arena and menus, any view
	tst.w	TD_OFF
	bne.w	.arn1
	addq.w	#1,TD_BUSY
	ifd	SIZE8M
	cmpi.w	#$5A71,TA_ON
	bne.s	.a1
	bsr.w	ta_pblank
	bsr.w	ta_out
.a1:
	endif
	tst.w	TD_ISO
	beq.s	.a2
	bsr.w	td_iso_off
.a2:	bsr.w	td_restore
	move.w	#1,TD_OFF
	ifd	SIZE8M
	clr.w	AR_ON
	clr.w	AR_PEND
	move.w	#2,TD_ARN		; first eligible arena pad read only
	else
	move.w	#1,TD_ARN
	endif
	move.w	#1,TD_CINV		; (the arena's picture: all rows first)
	subq.w	#1,TD_BUSY
	bra.s	.arn1
.narn:	tst.w	TD_ARN			; arena over: the chosen view back
	beq.s	.arn1			; from scratch
	ifd	SIZE8M
	cmpi.w	#$A7C0,AR_ON		; our picture goes out in its own
	bne.s	.nfo			; colours, the view comes in like after
	bsr.w	td_fo			; any other change of scene
.nfo:
	endif
	clr.w	TD_ARN
	clr.w	TD_OFF
	clr.w	TD_ISO
	clr.w	TD_VALID
	clr.w	TD_TILES
.arn1:	tst.w	TD_OFF			; iso in effect = chosen, and not the
	bne.s	.noiso			; combat arena (grid $FFB0BC, drawn
	moveq	#0,d0			; zoomed by the game: the top-down
	tst.w	TD_ISOU			; picture stands in there)
	beq.s	.wi
	cmpi.l	#$FFB0BC,GRIDPTR
	beq.s	.wi
	moveq	#1,d0
.wi:	cmp.w	TD_ISO,d0
	beq.s	.noiso
	addq.w	#1,TD_BUSY
	tst.w	d0
	bne.s	.ion
	ifd	SIZE8M
	cmpi.w	#$5A71,TA_ON		; (combat: the pre-drawn view off; it
	bne.s	.nc			; comes back from scratch after)
	bsr.w	ta_out
.nc:
	endif
	bsr.w	td_iso_off		; iso -> top-down
	bra.s	.ire
.ion:	bsr.w	td_restore		; top-down -> iso: the game's own scene
	move.w	#1,TD_ISO		; and HUD first, then install
.ire:	subq.w	#1,TD_BUSY
.noiso:	tst.w	TD_OFF
	beq.s	.on
	bsr.w	ti_cdb			; original view: the displaced code
	move.w	$FF0E90,-(a7)		; (clear the decode buffer, render
	move.w	$FF0E8E,-(a7)		; the 10x10 window)
	jsr	($01BA4E).l
	addq.w	#4,a7
	movem.l	(a7)+,d0-d7/a0-a6
	rts
.on:	moveq	#TD_TC,d0		; combat arena: the game's own pace
	cmpi.l	#$FFB0BC,GRIDPTR	; (its moves are its animation; a
	beq.s	.per			; walking period made it crawl)
	moveq	#TD_T2,d0
	cmpi.w	#1,MODE
	beq.s	.ow
	movea.l	GRIDPTR,a0		; rooms: 32x32 ones at the original's
	cmpi.w	#32,(a0)		; slower pace (their render was slower)
	bcs.s	.per
	moveq	#TD_TB,d0
	bra.s	.per
.ow:
	moveq	#TD_T1,d0
	move.w	LEADER,d1		; travel mode (char +6): dragon 4 and
	mulu.w	#$34,d1			; boat 2 / ship 3 use the original's pace
	lea	CHARS,a0
	move.w	6(a0,d1.l),d1
	cmpi.w	#4,d1
	bne.s	.sea
	moveq	#TD_TF,d0
.sea:	subq.w	#2,d1			; boat (2) or ship (3): sea pace
	cmpi.w	#1,d1
	bhi.w	.per
	moveq	#TD_TS,d0
.per:
	move.w	d0,TD_PERIOD
	moveq	#0,d7			; synced yet?
ti_tw0:
.wait:
	move.w	FRAME,d0		; once per frame (seen here, not by
	cmp.w	TD_MSEEN,d0		; TD_LASTFR: td_vint updates the picture
	beq.w	.wait			; itself while this loop waits, and the
	move.w	d0,TD_MSEEN		; loop then saw a new frame only when
	cmp.w	TD_LASTFR,d0		; the VBlank fell between two of its
	beq.w	.upd			; instructions: ticks ran 0-8 late, #289)
	move.w	VDP_CTRL,d1
	btst	#3,d1
	beq.w	.late
	move.w	sr,-(a7)		; in VBlank: update the picture (no
	move.w	#$2700,sr		; VBlank handler between its VDP
	bsr.w	td_frame		; address and data words)
	move.w	(a7)+,sr
	bra.w	.upd
.late:	move.w	d0,TD_LASTFR		; past VBlank: skip (no tearing)
.upd:
	ifd	SIZE8M
	bsr.w	ta_stream		; pre-drawn overworld: every frame
	jsr	ta_pfetch		; far call, bsr range exceeded
	endif
	tst.w	d7
	bne.w	.chk
	addq.w	#1,TD_BUSY
	bsr.w	td_sync			; right after an update, so the
	subq.w	#1,TD_BUSY
	moveq	#1,d7			; sync work never straddles a VBlank
	tst.w	TD_ISO			; iso: render / commit what this tick
	beq.w	.chk			; has time for (VBlank keeps the glide
	bsr.w	td_iso_render		; going meanwhile)
.chk:	move.w	FRAME,d0
	move.w	d0,d1
	sub.w	TD_TICKFR,d1		; frames since the last tick ended
	cmp.w	TD_PERIOD,d1
	bcc.w	.tk
	ifd	SIZE8M
	cmpi.w	#$5A71,TA_ON		; pre-drawn view: a step handed over
	bne.w	.wait			; is taken once half the period is
	tst.w	TA_CMT			; over (a tick the game's own work made
	beq.w	.wait			; late left the walk standing at the
	move.w	TD_PERIOD,d2		; cell's end, #308)
	lsr.w	#1,d2
	cmp.w	d2,d1
	bcs.w	.wait
	else
	bra.w	.wait
	endif
.tk:
	ifd	SIZE8M			; (TD_WALK)
	tst.w	TD_QUANT	; quantized: ticks on a fixed grid, so
	beq.w	.tk0		; a late tick (bridge streaming, water
	tst.w	$FF0110		; phase) does not push every later step:
	bne.w	.tk0		; the next wait is shorter by the lateness
	ifd	SIZE8M
	cmpi.w	#TD_WALK,TD_PERIOD	; and the average pace stays even.
	bne.w	.tk0		; Behind a whole period or more: drop
	else
	bra.w	.tk0
	endif
	cmp.w	TD_PERIOD,d1
	bcs.w	.tk0
	move.w	TD_PERIOD,d2	; the backlog instead of bursting.
	add.w	d2,d2
	cmp.w	d2,d1
	bcc.w	.tk0
	move.w	TD_TICKFR,d2
	add.w	TD_PERIOD,d2
	move.w	d2,TD_TICKFR
	bra.s	ti_tw1
	endif
.tk0:	move.w	d0,TD_TICKFR		; game logic starts near the top of
ti_tw1:
	movem.l	(a7)+,d0-d7/a0-a6	; a frame, right after an update
	rts

;=======================================================================
; mg_find — the game's grid search ($02103E, "map_grid_clear"): the
; first cell, row-major, of grid $FFB36C (layer 0) or $FFB76C (layer 1)
; holding byte (arg) -> (row, col, layer) at (ptr), d0 = -1; 0 if none.
; The compiled loop took a fifth of a busy room's tick (#308).
;=======================================================================
mg_find:
	ifd	HELDPC
	addq.w	#1,$FF7ECC
	endif
	move.w	4(a7),d0
	cmpi.w	#255,d0
	bhi.s	.no
	moveq	#15,d1			; where it was last found (a record
	and.w	d0,d1			; sits in one cell): checked there first
	lsl.w	#2,d1
	lea	MG_CACHE,a0
	adda.w	d1,a0
	cmp.w	(a0)+,d0
	bne.s	.sc
	move.w	(a0),d1			; layer << 10 | index
	andi.w	#2047,d1
	lea	$FFB36C,a1
	cmp.b	(a1,d1.w),d0
	bne.s	.sc
	move.w	d1,d0
	lsr.w	#8,d0
	lsr.w	#2,d0
	andi.w	#1023,d1
	movea.l	6(a7),a0
	move.w	d0,4(a0)
	move.w	d1,d0
	lsr.w	#5,d0
	move.w	d0,(a0)
	andi.w	#31,d1
	move.w	d1,2(a0)
	moveq	#-1,d0
	rts
.sc:	lea	$FFB36C,a0
	lea	$FFB76C,a1
	move.w	#1024-1,d1
.l:	cmp.b	(a0)+,d0
	beq.s	.f0
	cmp.b	(a1)+,d0
	beq.s	.f1
	dbra	d1,.l
.no:	moveq	#0,d0
	ifd	HELDPC
	addq.w	#1,$FF7ECE
	endif
	rts
.f1:	moveq	#1,d0
	bra.s	.f
.f0:	moveq	#0,d0
.f:	neg.w	d1			; index 1023 - d1
	add.w	#1023,d1
	move.l	d2,-(a7)		; remember it
	move.w	8(a7),d2
	andi.w	#15,d2
	lsl.w	#2,d2
	lea	MG_CACHE,a0
	adda.w	d2,a0
	move.w	8(a7),(a0)+
	move.w	d0,d2
	lsl.w	#8,d2
	lsl.w	#2,d2
	or.w	d1,d2
	move.w	d2,(a0)
	move.l	(a7)+,d2
	movea.l	6(a7),a0
	move.w	d0,4(a0)
	move.w	d1,d0
	lsr.w	#5,d0
	move.w	d0,(a0)
	andi.w	#31,d1
	move.w	d1,2(a0)
	moveq	#-1,d0
	rts
mg_fend:


;=======================================================================
; ta_bar — the pre-drawn view shows rows 1-26 (42 x 28 loaded cells fit
; the 1182 slots: no pink holes); window rows 0 and 27 are opaque bars,
; the bottom one with the time, gold, food and water as numbers
; (tiles 1942-1957: ta_glyphs, the font on a solid ground). #308
;=======================================================================
TA_GLY		equ 1942
TA_GW		equ $A000+TA_GLY	; priority, palette 1
TD_GLY		equ 1712		; straight glyph home: HUD box tiles,
					; box off in straight, scroll base 1738 safe
TD_GW		equ $A000+TD_GLY
TA_GBG		equ 13			; the bars' colour (palette 1)

ta_barrow:	; d6 = window row -> Z set if it is a bar row
	cmpi.w	#$5A71,TA_ON
	beq.s	.pre
	cmpi.w	#$7D7D,TD_MAGIC		; straight: bottom bar row 27 only
	bne.s	.no
	tst.w	TD_OFF
	bne.s	.no
	tst.w	TD_ISO
	bne.s	.no
	tst.w	TD_ISOU
	bne.s	.no
	tst.w	TD_QUANT
	bne.s	.no
	tst.w	TD_ARN
	bne.s	.no
	cmpi.w	#27,d6
	rts
.pre:	tst.w	d6
	beq.s	.o
	cmpi.w	#27,d6
.o:	rts
.no:	cmpi.w	#28,d6			; not a bar row (Z clear), d6 kept
	rts

ta_glc:	dc.b	"0123456789:$FW  "
	even

ta_glyphs:	; d6 = destination glyph tile (TA_GLY or TD_GLY)
	movem.l	d0-d6/a0-a2,-(a7)
	move.w	sr,-(a7)
	move.w	#$2700,sr
	lea	ta_glc(pc),a2
	moveq	#0,d5
.g:	moveq	#0,d0
	move.b	(a2,d5.w),d0
	sub.w	#32,d0
	add.w	FONTBLK,d0
	lsl.w	#5,d0
	bsr.w	td_vcmd
	move.l	d0,VDP_CTRL
	lea	TD_ROWB,a0
	moveq	#16-1,d1
.r:	move.w	VDP_DATA,(a0)+
	dbra	d1,.r
	lea	TD_ROWB,a0
	moveq	#32-1,d1
.p:	move.b	(a0),d2
	move.b	d2,d3
	andi.b	#$F0,d3
	bne.s	.p1
	ori.b	#TA_GBG<<4,d2
.p1:	move.b	d2,d3
	andi.b	#$0F,d3
	bne.s	.p2
	ori.b	#TA_GBG,d2
.p2:	move.b	d2,(a0)+
	dbra	d1,.p
	move.w	d5,d0
	add.w	d6,d0
	lsl.w	#5,d0
	bsr.w	td_vwrite
	lea	TD_ROWB,a0
	moveq	#16-1,d1
.w:	move.w	(a0)+,VDP_DATA
	dbra	d1,.w
	addq.w	#1,d5
	cmpi.w	#16,d5
	bcs.s	.g
	move.w	(a7)+,sr
	movem.l	(a7)+,d0-d6/a0-a2
	rts

ta_bar:
	cmpi.w	#$5A71,TA_ON
	beq.s	.go
	cmpi.w	#$7D7D,TD_MAGIC		; straight: bottom bar only
	bne.w	.o
	tst.w	TD_OFF
	bne.w	.o
	tst.w	TD_ISO
	bne.w	.o
	tst.w	TD_ISOU
	bne.w	.o
	tst.w	TD_QUANT
	bne.w	.o
	tst.w	TD_ARN
	bne.w	.o
.go:	move.w	FRAME,d0
	andi.w	#7,d0
	bne.w	.o
	movem.l	d2-d4/a2,-(a7)
	move.w	sr,-(a7)
	move.w	#$2700,sr
	cmpi.w	#$5A71,TA_ON
	bne.s	.bot			; straight: no top bar
	move.w	#$1000,d0		; top bar
	bsr.w	td_vwrite
	moveq	#40-1,d1
.t:	move.w	#TA_GW+15,VDP_DATA
	dbra	d1,.t
.bot:	tst.w	TD_MSG			; a message: the bottom rows are its,
	bne.w	.x			; cb_msg refreshes the values there
	bsr.s	ta_barbot
.x:	move.w	(a7)+,sr
	movem.l	(a7)+,d2-d4/a2
.o:	rts

ta_barbot:	; bottom bar row 27 values (caller masked): time, gold,
	; food, water, read live so a merchant transaction shows at once
	cmpi.w	#$5A71,TA_ON
	beq.s	.go
	cmpi.w	#$7D7D,TD_MAGIC
	bne.w	.o
	tst.w	TD_OFF
	bne.w	.o
	tst.w	TD_ISO
	bne.w	.o
	tst.w	TD_ISOU
	bne.w	.o
	tst.w	TD_QUANT
	bne.w	.o
	tst.w	TD_ARN
	bne.w	.o
.go:
	movem.l	d2-d3/a2,-(a7)
	lea	TD_ROWB,a2
	moveq	#40-1,d1
.c:	move.w	#15,(a2)+
	dbra	d1,.c
	lea	TD_ROWB+2*2,a2		; time hh:mm (the game's clock: hour
	moveq	#0,d0			; (clock / 100 + 11) mod 24)
	move.w	$FF0E16,d0
	divu.w	#100,d0
	move.l	d0,d2
	swap	d2			; d2 = clock mod 100
	addi.w	#11,d0
	ext.l	d0
	divu.w	#24,d0
	swap	d0
	bsr.w	.two
	move.w	#10,(a2)+		; :
	move.w	d2,d0
	mulu.w	#3,d0
	divu.w	#5,d0
	bsr.w	.two
	lea	TD_ROWB+11*2,a2		; $ gold
	move.w	#11,(a2)+
	move.w	LEADER,d0
	mulu.w	#$34,d0
	lea	$FF02DE,a0
	move.w	(a0,d0.l),d0
	bsr.w	.num
	lea	TD_ROWB+21*2,a2		; F food
	move.w	#12,(a2)+
	move.w	$FFC364,d0
	bsr.w	.num
	lea	TD_ROWB+30*2,a2		; W water
	move.w	#13,(a2)+
	move.w	$FFC366,d0
	bsr.w	.num
	move.w	#$1000+27*128,d0
	bsr.w	td_vwrite
	move.w	#TA_GW,d3
	cmpi.w	#$5A71,TA_ON
	beq.s	.gw
	move.w	#TD_GW,d3		; straight glyph home
.gw:	lea	TD_ROWB,a2
	moveq	#40-1,d1
.wr:	move.w	(a2)+,d0
	add.w	d3,d0
	move.w	d0,VDP_DATA
	dbra	d1,.wr
	movem.l	(a7)+,d2-d3/a2
.o:	rts
.two:	andi.l	#$FFFF,d0		; d0 < 100 -> two digits at (a2)+
	divu.w	#10,d0
	move.w	d0,(a2)+
	swap	d0
	move.w	d0,(a2)+
	rts
.num:	andi.l	#$FFFF,d0		; d0 -> its digits at (a2)+
	moveq	#0,d3
.n1:	divu.w	#10,d0
	swap	d0
	move.w	d0,-(a7)
	addq.w	#1,d3
	clr.w	d0
	swap	d0
	tst.w	d0
	bne.s	.n1
	subq.w	#1,d3
.n2:	move.w	(a7)+,(a2)+
	dbra	d3,.n2
	rts

; hp_gauge — the combat roster's HP / Power bars ($02736A jsr
; text_draw_gauge): the HP as a number in the bars' 4 cells instead (#308)
hp_gauge:
	movem.l	d0-d1,-(a7)
	move.w	sr,-(a7)
	move.w	#$2700,sr
	moveq	#-1,d0
	bsr.w	tq_write		; queued panel parchment lands
	move.w	(a7)+,sr		; before direct gauge digits
	movem.l	(a7)+,d0-d1
	tst.w	$16(a7)			; down: the game's own word
	beq.s	.up
	jmp	($011416).l
.up:	movem.l	d2-d4,-(a7)
	move.w	12+$C(a7),d0		; row * stride + column
	mulu.w	12+8(a7),d0
	add.w	12+$A(a7),d0
	add.w	d0,d0
	add.w	12+6(a7),d0		; + base
	move.w	FONTBLK,d4
	add.w	12+$18(a7),d4		; blank word, the bars' attribute
	moveq	#0,d1
	move.w	12+$E(a7),d1		; HP
	bpl.s	.p
	moveq	#0,d1
.p:	moveq	#0,d3			; its digits on the stack
.d:	divu.w	#10,d1
	swap	d1
	move.w	d1,-(a7)
	addq.w	#1,d3
	clr.w	d1
	swap	d1
	tst.w	d1
	bne.s	.d
	move.w	sr,d2
	move.w	#$2700,sr
	bsr.w	td_vwrite
	moveq	#4,d1
	sub.w	d3,d1
	subq.w	#1,d3
.w:	move.w	(a7)+,d0
	add.w	#16,d0			; '0' - ' '
	add.w	d4,d0
	move.w	d0,VDP_DATA
	dbra	d3,.w
	bra.s	.b1
.b:	move.w	d4,VDP_DATA
.b1:	dbra	d1,.b
	move.w	d2,sr
	movem.l	(a7)+,d2-d4
	rts

; cb_msg: text_event_message ($0275B0) in a combat arena: the last
; message stays a second at least (the next cast's came at once and
; replaced it: a cast with no damage told, #308). It also guarantees
; the dialogue portrait and scroll are fully loaded: the game draws
; the left portrait plane words only when $FF0114 is set, assuming
; they still sit in the window, but a busy scene's redraws can blank
; the top portrait cells first, so the portrait stayed incomplete
; (#401). Check the 36 portrait words before the message and force
; the game's own redraw when any are missing; after the message,
; drain the text queue whole and repair the portrait words direct
; if they still do not match. The dialogue parchment fill is
; deferred by cb_fill: it overflowed the text queue and blanked the
; old text before the new string was built, so every purchase
; blinked. Queued dialogue cells are marked in a bitmap while the
; message draws, then parchment goes only to unmarked cells and
; the queue drains whole, old text staying up until new replaces
; it. Merchant messages also refresh the bottom bar values and
; menu counts at once, instead of leaving them stale behind the
; dialogue until the store is left.
CB_HOLD		equ 60

cb_msg:
	cmpi.w	#9,$FF0E7E		; vendor preview drawn twice per
	beq.s	.prev			; scroll step: second draw same frame
	cmpi.w	#15,$FF0E7E		; and item is pure blink, skip it
	bne.s	.nprev
.prev:	move.w	FRAME,d0
	add.w	$FFBB72,d0
	add.w	$FF02A8,d0
	add.w	$FF0E7E,d0
	cmp.w	TD_PREV,d0
	beq.s	.skip
	move.w	d0,TD_PREV
	bra.s	.nprev
.skip:	rts
.nprev:	cmpi.l	#$FFB0BC,GRIDPTR
	bne.s	.chk
.w:	move.w	FRAME,d0
	sub.w	TA_MSGT,d0
	cmpi.w	#CB_HOLD,d0
	bcc.s	.ok
	jsr	($01386A).l		; wait_vblank
	bra.s	.w
.ok:	move.w	FRAME,TA_MSGT
.chk:	bsr.w	cb_pok
	beq.s	.arm
	move.w	#$FFFF,$FF0114		; portrait cells stale: redraw them
.arm:	cmpi.w	#7,$FF0E7E
	bne.s	.armq
	cmpi.w	#1,TD_DLG		; greeting after owned dialogue only:
	bne.w	.go			; initial greeting text stays intact
	cmpi.w	#$7D7D,TD_MAGIC	; queue on only
	bne.s	.go
	tst.w	TD_VALID
	beq.s	.go
	tst.w	TD_BUSY
	bne.s	.go
	cmpi.w	#$2400,SPRBASE
	bne.s	.go
	bsr.w	cb_dblank		; text, portrait, parchment all off
	clr.w	TD_MSG
	clr.w	TD_MSGF
	move.w	#2,TD_DLG		; suppress type 7 parchment fill only
	bsr.w	cb_picture_head		; retire stale menu link before switching
	bra.s	.go
.armq:	move.w	#1,TD_DLG		; owned dialogue up
	cmpi.w	#$7D7D,TD_MAGIC
	bne.s	.go			; original view): glyphs write
	tst.w	TD_VALID		; direct, bitmap would stay empty
	beq.s	.go			; and parchment would erase text.
	tst.w	TD_BUSY			; Original fill order there.
	bne.s	.go
	cmpi.w	#$2400,SPRBASE
	bne.s	.go
	move.w	#1,TD_MSG		; message is up now, not at next
	ifd	SIZE8M			; scan: HUD blanking must not
	clr.w	TA_HUDK			; queue blanks over the dialogue
	endif
	lea	TD_MSGB,a0		; dialogue covered-cell bitmap, 24 bytes
	moveq	#6-1,d0
.cl:	clr.l	(a0)+
	dbra	d0,.cl
	move.w	#1,TD_MSGF
	ifd	SIZE8M
	cmpi.w	#$5A71,TA_ON		; Claude #407: HUD blanks wait
	bne.s	.go
	move.w	#-1,TA_MSGH
	endif
.go:	pea	.done(pc)
	link.w	a6,#-$F0
	movem.l	d4-d7/a3-a4,-(a7)
	jmp	($0275B8).l
.done:	move.l	d0,-(a7)		; the message's return value
	cmpi.w	#7,$FF0E7E		; type 7: greeting picture and HUD
	bne.s	.drain
	clr.w	TD_MSGF
	clr.w	TD_DLG
	cmpi.w	#$7D7D,TD_MAGIC
	bne.w	.out
	tst.w	TD_VALID
	beq.w	.out
	tst.w	TD_BUSY
	bne.w	.out
	cmpi.w	#$2400,SPRBASE
	bne.w	.out
	move.w	sr,-(a7)
	move.w	#$2700,sr
	moveq	#-1,d0
	bsr.w	tq_write		; greeting words land whole
	move.w	(a7)+,sr
	bra.w	.out
.drain:	move.w	sr,-(a7)
	ifd	SIZE8M			; (a fight: no queue to guard, and 20
	tst.w	TD_ARN			; lines masked held up its H interrupt)
	bne.s	.dopen
	endif
	ori.w	#$0700,sr
.dopen:
	tst.w	TD_MSGF			; queue was off: text already
	beq.s	.pok			; direct in VRAM, no parchment
	moveq	#-1,d0			; glyphs land first, parchment
	bsr.w	tq_write		; unmarked cells after, no tear
	bsr.w	cb_pfill
	clr.w	TD_MSGF
.pok:	bsr.w	cb_pok
	beq.s	.bar
	bsr.w	cb_pfix			; still missing: write them direct
.bar:	cmpi.w	#6,$FF0E7E		; chest found: gold bar live too
	bne.s	.mchk
	bsr.w	ta_barbot
	bra.s	.un
.mchk:	tst.w	$FF00AC			; merchant menu: values and counts
	beq.s	.un			; update with the transaction
	move.l	$FFBB82,d0
	beq.s	.un
	movea.l	d0,a0
	cmpi.b	#$42,10(a0)		; buy list
	beq.s	.mer
	cmpi.b	#$4C,10(a0)		; sell list
	bne.s	.un
.mer:	bsr.w	ta_barbot		; gold, food, water live
	move.b	#$FF,$FFB08A		; menu list reload: counts, prices
.un:
	ifd	SIZE8M
	clr.w	TA_HUDK			; dialogue writes are not HUD words
	endif
	ifd	SIZE8M
	cmpi.w	#$5A71,TA_ON
	bne.s	.nhold
	move.w	FRAME,TA_MSGH		; HUD blanks wait 12 frames after
.nhold:
	endif
	move.w	FRAME,TD_DLGF		; dialogue just drawn this frame
	move.w	#2,TD_GHEAD		; scroll segment head: dialogue entry
					; menu_format bypasses td_menufmt and
					; stale head 22 excluded scroll sides
	move.w	(a7)+,sr
.out:	move.l	(a7)+,d0
	rts

cb_picture_head:
	; Returning from TALK, menu_format has unlinked the tall menu
	; from scroll tail 21, but inactive picture tail 25 can still
	; point at menu sprite 30. Do not expose it again for a tick.
	move.w	sr,-(a7)
	ori.w	#$0700,sr
	move.l	d0,-(a7)
	tst.w	$FF00AC
	bne.s	.select
	move.l	#$24CA0000,VDP_CTRL	; SAT $2400 + 25*8 + 2
	move.w	VDP_DATA,d0
	cmpi.w	#$0F1E,d0		; 4x4, next 30
	bne.s	.select
	move.l	#$24AA0000,VDP_CTRL	; SAT $2400 + 21*8 + 2
	move.w	VDP_DATA,d0
	cmpi.w	#$0F2F,d0		; copy the live continuation after the menu
	bcs.s	.select			; (slots 30..46), up to cursor 67
	cmpi.w	#$0F43,d0
	bhi.s	.select
	move.l	#$64CA0000,VDP_CTRL
	move.w	d0,VDP_DATA
.select:
	move.l	(a7)+,d0
	move.w	#22,TD_GHEAD
	move.w	(a7)+,sr
	rts

cb_tblank:	; dialogue text to parchment, masked, queue drained
	movem.l	d0-d3,-(a7)
	move.w	sr,-(a7)
	move.w	#$2700,sr
	moveq	#-1,d0
	bsr.w	tq_write
	moveq	#20,d1
.row:	move.w	d1,d0
	lsl.w	#7,d0
	add.w	#$1000+9*2,d0
	bsr.w	td_vwrite
	moveq	#31-1,d2
.col:	move.w	$FF8640,VDP_DATA
	dbra	d2,.col
	addq.w	#1,d1
	cmpi.w	#26,d1
	bcs.s	.row
	move.w	(a7)+,sr
	movem.l	(a7)+,d0-d3
	rts

cb_wmr:	; gfx_tilemap_draw in world_map_redraw ($01632A): the window
	; identity map, rows 0-22. With a message up (not the greeting)
	; it paints over the text rows 19-22 and the words come back
	; only when the game redraws them: stop at row 18.
	cmpi.w	#$7D7D,TD_MAGIC
	bne.s	.go
	tst.w	$FF00AC
	bne.s	.go
	cmpi.w	#7,$FF0E7E
	beq.s	.go
	tst.w	$FF0E7E
	beq.s	.go
	cmpi.w	#$17,16(a7)
	bne.s	.go
	move.w	#19,16(a7)
.go:	jmp	($011820).l

cb_dblank:	; dialogue rows 20-26 cols 0-39 to font blank
	movem.l	d0-d2,-(a7)
	move.w	sr,-(a7)
	move.w	#$2700,sr
	moveq	#-1,d0
	bsr.w	tq_write
	moveq	#20,d1
.row:	move.w	d1,d0
	lsl.w	#7,d0
	add.w	#$1000,d0
	bsr.w	td_vwrite
	moveq	#40-1,d2
.col:	move.w	FONTBLK,VDP_DATA
	dbra	d2,.col
	addq.w	#1,d1
	cmpi.w	#27,d1
	bcs.s	.row
	move.w	(a7)+,sr
	movem.l	(a7)+,d0-d2
	rts

cb_panel:	; gfx_fill_panel_flagged call sites: panel erase and
	; party glyphs one synchronous batch, So row no blink
	movem.l	d0/a0,-(a7)
	tst.w	$FF00AC			; vendor buy/sell list scroll:
	beq.s	.chk			; party panel unchanged, skip redraw
	move.l	$FFBB82,d0
	beq.s	.chk
	movea.l	d0,a0
	cmpi.b	#$42,10(a0)
	beq.s	.skip
	cmpi.b	#$4C,10(a0)
	bne.s	.chk
.skip:	movem.l	(a7)+,d0/a0
	rts
.chk:
	cmpi.w	#$7D7D,TD_MAGIC
	bne.s	.go
	tst.w	TD_VALID
	beq.s	.go
	tst.w	TD_BUSY
	bne.s	.go
	cmpi.w	#$2400,SPRBASE
	bne.s	.go
	move.w	sr,-(a7)
	move.w	#$2700,sr
	moveq	#-1,d0
	bsr.w	tq_write		; leftover menu words land first
	move.w	(a7)+,sr
	jsr	($026E44).l		; gfx_fill_panel_flagged
	move.w	sr,-(a7)
	move.w	#$2700,sr
	moveq	#-1,d0
	bsr.w	tq_write		; erase plus glyphs land together
	move.w	(a7)+,sr
	movem.l	(a7)+,d0/a0
	rts
.go:	movem.l	(a7)+,d0/a0
	jmp	($026E44).l

cb_consume:	; advancing an empty queue normally closes the scroll
	cmpi.w	#1,TD_DLG
	bne.s	.go
	tst.w	$FF0110			; A can advance scripted movement with
	bne.s	.go			; no new line queued. Keep the current page.
	tst.w	$FF00AC			; menu open: merchant dialogue stays
	bne.s	.go
	cmpi.l	#$FFB0BC,GRIDPTR	; arena excluded
	beq.s	.go
	move.b	$FF0E18,d0		; queue head minus tail
	sub.b	$FF0E19,d0
	andi.b	#7,d0
	bne.s	.go			; next message replaces dialogue
	bsr.w	cb_dblank
	clr.w	TD_DLG
	clr.w	TD_MSG
	clr.w	TD_MSGF
.go:	jmp	($026CCA).l		; msg_queue_consume

cb_enq:	; text_enqueue_message ($026B58): chest found messages
	; are all portrait 86, type 6, event 0, null string, so the
	; game's dedupe against the last slot drops chest two and
	; three while the first dialogue is up. Reset dedupe slot to
	; its initial $FFFF for this tuple only, queue normally.
	cmpi.w	#86,4(a7)		; portrait
	bne.s	.go
	cmpi.w	#6,6(a7)		; type
	bne.s	.go
	tst.w	8(a7)			; event
	bne.s	.go
	move.w	#$FFFF,$FFC324
.go:	link.w	a6,#-4			; the displaced entry
	cmpi.w	#4,10(a6)
	jmp	($026B62).l

cb_fill:	; gfx_tilemap_fill ($011A1A): skip only the dialogue
	; parchment fill (caller $027644), cb_msg writes it deferred
	cmpi.l	#$02767A,(a7)		; type 7 parchment fill
	beq.s	.t7
	cmpi.l	#$0276D4,(a7)		; type 7 second parchment fill
	bne.s	.dlg
.t7:
	cmpi.w	#2,TD_DLG		; dialogue exit transition only
	bne.s	.go
	clr.w	TD_DLG
	rts
.dlg:	cmpi.l	#$027644,(a7)
	bne.s	.go
	tst.w	TD_MSGF
	beq.s	.go
	rts				; caller cleans its stack args
.go:	link.w	a6,#0			; the displaced entry
	movem.l	d4-d5,-(a7)
	jmp	($011A22).l

cb_pfill:	; parchment word to dialogue cells rows 20-25,
	; cols 9-39, that no queued word covered (caller masked)
	movem.l	d1-d6/a0,-(a7)
	lea	TD_MSGB,a0
	move.w	#$1000+20*128+9*2,d4
	moveq	#0,d3			; cell index
	moveq	#6-1,d5
.row:	move.w	d4,d1			; cell address
	moveq	#31-1,d2
.col:	move.w	d3,d0
	lsr.w	#3,d0
	move.b	(a0,d0.w),d0
	move.w	d3,d6
	andi.w	#7,d6
	btst	d6,d0
	bne.s	.cov
	move.w	d1,d0
	bsr.w	td_vwrite
	move.w	$FF8640,VDP_DATA	; the game's parchment word
.cov:	addq.w	#2,d1
	addq.w	#1,d3
	dbra	d2,.col
	add.w	#128,d4
	dbra	d5,.row
	movem.l	(a7)+,d1-d6/a0
	rts

cb_pok:	; -> Z set: no left portrait to check, or all 36 of its
	; window words (rows 20-25, cols 3-8) hold the expected tiles
	cmpi.w	#7,$FF0E7E
	beq.s	.ok
	cmpi.w	#$FFFF,$FF0E78		; no portrait loaded
	beq.s	.ok
	movem.l	d1-d4,-(a7)
	move.w	$FF8648,d3		; portrait tile base, palette 3,
	add.w	#$E000,d3		; priority: the game's word
	move.w	#$1000+20*128+3*2,d1
	moveq	#6-1,d2
.row:	moveq	#6-1,d4
.col:	move.w	d1,d0
	bsr.w	td_vread
	cmp.w	d3,d0
	bne.s	.bad
	addq.w	#2,d1
	addq.w	#1,d3
	dbra	d4,.col
	add.w	#128-12,d1
	dbra	d2,.row
	movem.l	(a7)+,d1-d4
.ok:	moveq	#0,d0
	rts
.bad:	movem.l	(a7)+,d1-d4
	moveq	#1,d0
	rts

cb_pfix:	; write the 36 left portrait window words direct
	movem.l	d1-d3,-(a7)
	move.w	$FF8648,d3
	add.w	#$E000,d3
	move.w	#$1000+20*128+3*2,d1
	move.w	sr,-(a7)
	ori.w	#$0700,sr
	moveq	#6-1,d2
.row:	move.w	d1,d0
	bsr.w	td_vwrite
	rept	6
	move.w	d3,VDP_DATA
	addq.w	#1,d3
	endr
	add.w	#128,d1
	dbra	d2,.row
	move.w	(a7)+,sr
	movem.l	(a7)+,d1-d3
	rts

cb_hold:	; td_pad: d0 = pad byte. Holding B in the buy list
	; repeats the buy with a light ramp: synthetic B edges by
	; clearing the previous byte bit menu_verb_input edge checks,
	; so the game runs its normal buy path each time. First buy
	; is the natural edge, then 24 frames, then 12, 12, 8, 8,
	; 5, 5, 3 frame intervals. Stops on release, navigation,
	; cancel, menu exit, or when gold or category space runs out.
	cmpi.l	#$012FF8,4(a7)		; menu_verb_input's pop only
	bne.w	.out
	movem.l	d1-d3/a0,-(a7)
	tst.w	$FF00AC			; menu open
	beq.w	.rst
	move.l	$FFBB82,d1		; current record
	beq.w	.rst
	movea.l	d1,a0
	cmpi.b	#$42,10(a0)		; buy list only, not sell
	bne.w	.rst
	cmpi.b	#$10,d0			; B only, no direction or other
	bne.w	.rst
	btst	#4,$FF0018		; still physically held
	beq.w	.rst
	tst.w	$FF0112
	bne.w	.done
	btst	#4,TD_RPER		; active
	bne.w	.run
	move.b	#$10,TD_RPER		; arm: active, stage 0
	move.b	#24,TD_RPER+1		; initial delay
	move.w	FRAME,TD_HOLDL
	bra.w	.done
.run:	btst	#5,TD_RPER		; blocked: gold or space out
	bne.w	.done
	move.w	FRAME,d1		; elapsed frames since last poll:
	sub.w	TD_HOLDL,d1		; parity countdown starved on even
	move.w	FRAME,TD_HOLDL		; poll spacing (16-frame tick)
	moveq	#0,d2
	move.b	TD_RPER+1,d2
	cmp.w	d2,d1
	bcs.w	.wait
	tst.w	TD_MSG			; purchase dialogue up: synthetic A
	bne.w	.adv			; advance, buy next interval
	tst.w	$FF0110
	bne.w	.adv
	bsr.s	cb_canbuy
	bne.w	.block
	bclr	#4,$FF0244		; synthetic B edge: buy again
	move.b	TD_RPER,d1
	andi.b	#7,d1
	lea	cb_htab(pc),a0
	move.b	(a0,d1.w),TD_RPER+1
	cmpi.b	#7,d1
	bcc.w	.done
	addq.b	#1,TD_RPER		; next ramp stage
	bra.w	.done
.wait:	sub.b	d1,TD_RPER+1
	bra.w	.done
.adv:	bclr	#6,$FF0244		; synthetic A edge: dismiss purchase
	move.b	#$40,d0			; dialogue, held B keeps buying
	move.b	TD_RPER,d1
	andi.b	#7,d1
	lea	cb_htab(pc),a0
	move.b	(a0,d1.w),TD_RPER+1
	bra.w	.done
.block:	ori.b	#$20,TD_RPER
	bra.w	.done
.rst:	clr.w	TD_RPER
.done:	movem.l	(a7)+,d1-d3/a0
.out:	rts
cb_htab:	dc.b	12,12,8,8,5,5,3,3

cb_canbuy:	; Z set: selected buy item affordable and not full
	; (preserves d0, the pad byte)
	move.w	d0,-(a7)
	moveq	#0,d3
	move.b	$FFBB72,d3		; selected stock byte
	add.w	$FF02AA,d3		; plus buy list offset = item
	move.w	d3,-(a7)
	move.w	$FF02A8,-(a7)		; merchant
	jsr	($02EA92).l		; shop_price_calc
	addq.w	#4,a7
	move.w	d0,d1			; price
	move.w	LEADER,d0
	mulu.w	#$34,d0
	lea	$FF02DE,a0
	move.w	(a0,d0.l),d2		; leader gold
	cmp.w	d1,d2
	bcs.s	.no			; gold below price
	move.w	$FF02A8,d0
	asl.w	#6,d0
	add.w	d3,d0
	move.w	d0,-(a7)
	move.w	LEADER,-(a7)
	jsr	($02C8F2).l		; item_category_of: owned count
	addq.w	#4,a7
	move.w	d0,d1			; count
	moveq	#0,d3
	move.b	$FFBB72,d3
	add.w	$FF02AA,d3
	move.w	$FF02A8,d0
	asl.w	#6,d0
	add.w	d3,d0
	move.w	d0,-(a7)
	jsr	($02D38C).l		; shop_category_max
	addq.w	#2,a7
	cmp.w	d0,d1
	blt.s	.yes			; count below max
.no:	move.w	(a7)+,d0
	andi	#$FB,ccr		; Z clear: cannot buy
	rts
.yes:	move.w	(a7)+,d0
	ori	#4,ccr			; Z set: can buy
	rts

	ifd	SIZE8M
; cm_hold -> Z clear while cb_msg draws a message and 12 frames after
; (uses d0)
cm_hold:
	move.w	TA_MSGH,d0
	beq.s	.n
	addq.w	#1,d0
	beq.s	.y
	move.w	FRAME,d0
	sub.w	TA_MSGH,d0
	cmpi.w	#12,d0
	bcs.s	.y
	clr.w	TA_MSGH
.n:	moveq	#0,d0
	rts
.y:	moveq	#1,d0
	rts

; cm_port — the left portrait's 36 words (window rows 20-25, columns 3-8,
; the game's tile base + $E000 + index) of a message that is not type 7.
; The game draws them only when $FF0114 is set and trusts them still
; standing otherwise; a busy scene's redraws blank some (the top rows
; stayed missing, #401). d0 = 0: one differs -> $FF0114 set, the game
; draws all; 1: the words written to VRAM here where they differ.
cm_port:
	cmpi.w	#7,$FF0E7E
	beq.s	.r
	tst.w	d0
	bne.s	.go
	tst.w	$FF0114
	bne.s	.r
.go:	movem.l	d0-d5/a0,-(a7)
	move.w	d0,d5
	moveq	#-1,d0
	bsr.w	tq_write		; (the game's words still queued)
	move.w	$FF8648,d2
	addi.w	#$E000,d2
	move.w	#$1000+20*128+3*2,d3
	moveq	#6-1,d1
.row:	moveq	#6-1,d4
	move.w	d3,a0
.col:	move.w	a0,d0
	bsr.w	td_vread
	cmp.w	d2,d0
	beq.s	.nx
	tst.w	d5
	beq.s	.set
	move.w	sr,-(a7)
	ori.w	#$0700,sr
	move.w	a0,d0
	bsr.w	td_vwrite
	move.w	d2,VDP_DATA
	move.w	(a7)+,sr
.nx:	addq.w	#1,d2
	addq.w	#2,a0
	dbra	d4,.col
	add.w	#128,d3
	dbra	d1,.row
	bra.s	.ok
.set:	move.w	#$FFFF,$FF0114
.ok:	movem.l	(a7)+,d0-d5/a0
.r:	rts
	endif

; cb_bolt / cb_spell / cb_rmsg — a resisted shot or spell says so: the
; game showed only the target's raised arms and printed nothing
	ifd	SIZE2M			; (2 / 8 MB only: hooks2m.csv)
cb_rset:				; d0 = target; in a combat arena, the next
	cmpi.l	#$FFB0BC,GRIDPTR	; message is "<target> resists"
	bne.s	.x
	addq.w	#1,d0
	move.w	d0,TA_RES
	subq.w	#1,d0
	move.w	#$FFFF,$FF009A		; ram_redraw_message
.x:	rts
cb_bolt:				; $03A93A attack_dispatch, the shot's hit
	tst.w	-$16(a6)		; flag clear (resisted at launch)
	beq.s	.r
	jmp	($03A940).l		; a spell bolt: the spell tells
.r:	move.w	d0,-(a7)
	move.w	-$a(a6),d0
	bsr.s	cb_rset
	move.w	(a7)+,d0
	jmp	($03A952).l
cb_spell:				; $03B03E spell_apply_target, the roll
	tst.w	-6(a6)
	beq.s	.h
	move.w	d0,-(a7)
	move.w	8(a6),d0
	bsr.s	cb_rset
	move.w	(a7)+,d0
	jmp	($03B044).l
.h:	jmp	($03B07E).l
cb_rmsg:				; $0283BC text_event_message, the hit
	move.w	TA_RES,d0		; line: a resist told when no hit is
	beq.s	.dmg			; waiting to be told
	clr.w	TA_RES
	cmpi.w	#$FFFF,$FFC37C		; ram_msg_target
	bne.s	.dmg
	move.w	$FF010E,d1		; ram_combat_flags bit 9: "Enemy"
	btst	#9,d1
	beq.s	.nm
	pea	($0295C8).l
	bra.s	.cp
.nm:	subq.w	#1,d0
	muls.w	#$34,d0
	lea	$FF02B4,a0
	move.w	$14(a0,d0.l),d0
	ext.l	d0
	asl.l	#4,d0
	addi.l	#$0CD431,d0
	move.l	d0,-(a7)
.cp:	pea	-$D2(a6)
	jsr	($00DE30).l		; strcpy
	addq.w	#8,a7
	pea	cb_rtxt(pc)
	pea	-$D2(a6)
	jsr	($00DE3E).l		; strcat
	addq.w	#8,a7
	move.w	#$D7,-(a7)
	move.w	#$FC,-(a7)
	move.w	#$B6,-(a7)
	move.w	#$7A,-(a7)
	pea	-$D2(a6)
	jsr	($011624).l		; text_box
	lea	$C(a7),a7
	jmp	($028612).l
.dmg:	lea	$FF010E,a0		; the displaced lea ram_combat_flags
	jmp	($0283C2).l
cb_rtxt:	dc.b	" resists",0
	even
	endif

; s_beh — a character's behaviour switch ($022F22): everyone but the
; party and scripted moves (0 follow, 9 go/attack) stands still: no
; wandering (11, 13) and no chasing or fleeing the leader (5, 6) (#308)
s_beh:
	cmpi.l	#14,d0
	bcc.s	.x
	move.w	#$0800,d1
	btst	d0,d1
	bne.s	.x
	jmp	($022F2A).l
.x:	jmp	($022F34).l

; s52_find — the game's "n-th character at cell (x, y)" ($0258EE): the
; same answer with a pointer walk (the compiled one multiplied for each
; field of each of the 56, #308)
s52_find:
	movem.l	d2-d5,-(a7)
	movem.w	20(a7),d1-d3		; x, y, n
	lea	$FF02B4,a0
	moveq	#0,d0
	moveq	#56-1,d4
.l:	moveq	#15,d5
	and.b	1(a0),d5
	beq.s	.n
	cmp.w	$C(a0),d1
	bne.s	.n
	cmp.w	$E(a0),d2
	bne.s	.n
	tst.w	d3
	beq.s	.o
	subq.w	#1,d3
.n:	lea	$34(a0),a0
	addq.w	#1,d0
	dbra	d4,.l
	moveq	#-1,d0
.o:	movem.l	(a7)+,d2-d5
	rts


;=======================================================================
; Fades. A location change (world_location_transition, mode 1) fades the
; screen to black first (8 frames), the load happens behind a black
; backdrop (TD_DK; the pink void of the game's own display-off and the
; tile fill never show) and the new scene fades in once its picture is
; valid (td_fdin_poll, main loop head). Levels are x/8 per colour
; component, written in VBlank from a copy of the palette on the stack.
;=======================================================================
TD_DKMIN	equ 8		; frames dark at least
TD_DKMAX	equ 240		; ... and at most (never stay black)

td_fdt:
	dc.b	0,0,0,0,0,0,0,0
	dc.b	0,0,0,0,0,0,0,0
	dc.b	0,0,0,0,1,1,1,1
	dc.b	0,0,0,1,1,1,2,2
	dc.b	0,0,1,1,2,2,3,3
	dc.b	0,0,1,1,2,3,3,4
	dc.b	0,0,1,2,3,3,4,5
	dc.b	0,0,1,2,3,4,5,6
	dc.b	0,1,2,3,4,5,6,7
td_fadeout:	; hook at $01DA7C, the displaced clr.w $FF0142
	clr.w	($FF0142).l
	cmpi.w	#$7D7D,TD_MAGIC
	bne.s	td_fox
	cmpi.w	#1,8(a6)		; a location entry or a walk back out
	bhi.s	td_fox			; to the map (not combat, victory)
td_fo:	tst.w	TD_DK
	bne.s	td_fox
	movem.l	d0-d7/a0-a2,-(a7)
	lea	-128(a7),a7
	movea.l	a7,a0
	bsr.w	td_fdcap
	moveq	#7,d1
.s:	bsr.w	td_fdstep
	dbra	d1,.s
	move.w	#1,TD_DK
	move.w	FRAME,TD_DKC
	move.w	#$8134,VDP_CTRL		; display off, black backdrop,
	move.w	#$8700,VDP_CTRL
	moveq	#8,d1			; and the palette back (the game only
	bsr.w	td_fdstep		; reloads the lines a scene changes)
	ifd	SIZE8M
	jsr	(ar_off).l
	endif
	lea	128(a7),a7
	movem.l	(a7)+,d0-d7/a0-a2
td_fox:	rts

td_fadein:	; the screen is black: its palette now is the scene's
	movem.l	d0-d7/a0-a2,-(a7)
	lea	-128(a7),a7
	movea.l	a7,a0
	bsr.w	td_fdcap
	move.w	#2,TD_DK		; (fading in: the VBlank hook lets go)
	tst.w	TD_ISO
	beq.s	.r7
	bsr.w	td_bdrop		; (td_ilayers' backdrop)
.r7:	moveq	#0,d1
	bsr.w	td_fdstep		; all black, then the display on
	move.w	#$8174,VDP_CTRL
	moveq	#1,d1
.s:	bsr.w	td_fdstep
	addq.w	#1,d1
	cmpi.w	#8,d1
	bls.s	.s
	lea	128(a7),a7
	clr.w	TD_DK
	movem.l	(a7)+,d0-d7/a0-a2
	rts

td_fdin_poll:	; main loop head
	tst.w	TD_DK
	beq.s	.x
	movem.l	d0-d1,-(a7)
	move.w	FRAME,d0
	sub.w	TD_DKC,d0
	cmpi.w	#TD_DKMAX,d0
	bcc.s	.go
	cmpi.w	#TD_DKMIN,d0
	bcs.s	.no
	tst.w	TD_OFF			; the game's own picture (the fight):
	bne.s	.go			; nothing of ours to wait for
	tst.w	TD_VALID
	beq.s	.no
	ifd	PAGES
	tst.w	TD_PG			; a room built whole: all four pages
	beq.s	.pg0
	tst.w	TD_PGF
	beq.s	.no
.pg0:
	endif
	ifd	SIZE8M
	cmpi.w	#$5A71,TA_ON		; pre-drawn view: its fill is done
	bne.s	.go
	cmpi.w	#$8000,TA_L
	beq.s	.no
	endif
.go:	bsr.w	td_fadein
.no:	movem.l	(a7)+,d0-d1
.x:	rts

td_nospell:	; $013AF8: the fight's SPELL label (sprite $3B) takes the
	cmpi.w	#$FF,-$C(a6)		; game's own hidden branch in the 8 MB
	ifd	SIZE8M			; ROM's arena; the button still works
	beq.s	.x
	tst.w	TD_ARN
	beq.s	.x
	cmp.w	d0,d0			; Z set: hidden
	endif
.x:	rts

td_nomenu:	; $013C06: preserve the native combat MENU prompt
	tst.w	$FF00AC
	rts

td_step2:	; $024DD2, combat_move_unit's half-steps on the map: a boat goes
	tst.w	-$32(a6)		; two under a bridge. The first can take it
	beq.s	.go			; out of view, which frees its map record
	move.w	4(a7),d0		; (error 232 on the second)
	muls.w	#12,d0
	lea	($FFB0CC).l,a0
	cmpi.w	#$270F,(a0,d0.l)
	beq.s	.x
.go:	jmp	($021194).l		; map_place_record_step
.x:	rts

td_aside:	; for five error_show calls (111 to 113): a figure pushed off its
	cmpi.w	#4,$A(a6)		; square cannot step back, its group was
	beq.s	.x			; put on trees or rocks. Step aside with
	move.w	8(a6),-(a7)		; the game's own random step, which stands
	jsr	($037976).l		; still when all sides are blocked
	addq.w	#2,a7
	move.w	d0,-2(a6)
.x:	rts

td_enthere:	; $0268FE, ENTER with nothing to enter ahead: the handler calls
	movea.l	(a7)+,a0		; itself for the party's own square (4), but
	moveq	#4,d0			; the direction of the last blocked step
	move.w	d0,($FF011C).l		; replaced the 4 again, without end
	move.w	d0,-(a7)
	move.w	8(a6),-(a7)
	jmp	(a0)

td_fdcap:	; palette -> (a0), 64 words, inside a VBlank
	movem.l	d0/d6,-(a7)
	move.w	FRAME,d0		; (display off keeps the VBlank flag set:
.w1:	cmp.w	FRAME,d0		; wait for the next VBlank interrupt)
	beq.s	.w1
	move.w	sr,d6
	move.w	#$2700,sr
	move.w	#$8F02,VDP_CTRL
	move.l	#$00000020,VDP_CTRL	; CRAM read from 0
	moveq	#63,d0
	movea.l	a0,a1
.r:	move.w	VDP_DATA,(a1)+
	dbra	d0,.r
	move.w	d6,sr
	movem.l	(a7)+,d0/d6
	rts

	ifd	SIZE2M
td_fdstep:	; (a0) palette at level d1 (0-8) -> CRAM at the start of the
	; next VBlank (td_vint, before its picture update: written after
	; that, a step landed mid-picture or a frame late, #289)
	movem.l	d0/d2-d6/a1-a3,-(a7)
	ifd	SIZE8M
	jsr	(ar_fade).l			; (the fight's line changes fade too)
	endif
	lea	-128(a7),a7
	lea	td_fdt(pc),a1
	move.w	d1,d0
	lsl.w	#3,d0
	adda.w	d0,a1
	movea.l	a0,a2
	movea.l	a7,a3
	moveq	#63,d0
.l:	move.w	(a2)+,d2
	move.w	d2,d3			; red, bits 1-3
	lsr.w	#1,d3
	andi.w	#7,d3
	move.b	(a1,d3.w),d3
	add.w	d3,d3
	move.w	d2,d4			; green, bits 5-7
	lsr.w	#5,d4
	andi.w	#7,d4
	move.b	(a1,d4.w),d4
	lsl.w	#5,d4
	or.w	d4,d3
	lsr.w	#8,d2			; blue, bits 9-11
	lsr.w	#1,d2
	andi.w	#7,d2
	move.b	(a1,d2.w),d2
	lsl.w	#8,d2
	add.w	d2,d2
	or.w	d2,d3
	move.w	d3,(a3)+
	dbra	d0,.l
	move.l	a7,TD_FDP
	move.w	FRAME,d0		; (bound: two VBlanks)
	addq.w	#2,d0
	move.w	#$FDA5,TD_FDK
.w:	cmpi.w	#$FDA5,TD_FDK
	bne.s	.d
	cmp.w	FRAME,d0
	bne.s	.w
	move.w	sr,d6			; no VBlank took it: written here
	move.w	#$2700,sr
	bsr.s	td_fdw
	move.w	d6,sr
.d:	lea	128(a7),a7
	movem.l	(a7)+,d0/d2-d6/a1-a3
	rts

td_fdw:	; TD_FDP's 64 words -> CRAM (interrupts masked or in VBlank)
	movem.l	d0/a0,-(a7)
	clr.w	TD_FDK
	movea.l	TD_FDP,a0
	move.w	#$8F02,VDP_CTRL
	move.l	#$C0000000,VDP_CTRL	; CRAM write from 0
	moveq	#31,d0
.c:	move.l	(a0)+,VDP_DATA
	dbra	d0,.c
	movem.l	(a7)+,d0/a0
	rts

	else				; (1 MB: no room; written mid-frame)
td_fdstep:	; (a0) palette at level d1 (0-8) -> CRAM, one VBlank
	movem.l	d0/d2-d6/a1-a2,-(a7)
	lea	td_fdt(pc),a1
	move.w	d1,d0
	lsl.w	#3,d0
	adda.w	d0,a1
	move.w	FRAME,d0		; (display off keeps the VBlank flag set:
.w1:	cmp.w	FRAME,d0		; wait for the next VBlank interrupt)
	beq.s	.w1
	move.w	sr,d6
	move.w	#$2700,sr
	move.w	#$8F02,VDP_CTRL
	move.l	#$C0000000,VDP_CTRL	; CRAM write from 0
	movea.l	a0,a2
	moveq	#63,d0
.l:	move.w	(a2)+,d2
	move.w	d2,d3			; red, bits 1-3
	lsr.w	#1,d3
	andi.w	#7,d3
	move.b	(a1,d3.w),d3
	add.w	d3,d3
	move.w	d2,d4			; green, bits 5-7
	lsr.w	#5,d4
	andi.w	#7,d4
	move.b	(a1,d4.w),d4
	lsl.w	#5,d4
	or.w	d4,d3
	lsr.w	#8,d2			; blue, bits 9-11
	lsr.w	#1,d2
	andi.w	#7,d2
	move.b	(a1,d2.w),d2
	lsl.w	#8,d2
	add.w	d2,d2
	or.w	d2,d3
	move.w	d3,VDP_DATA
	dbra	d0,.l
	move.w	d6,sr
	movem.l	(a7)+,d0/d2-d6/a1-a2
	rts
	endif

;=======================================================================
; td_poll — combat_turn_run char-loop head: picture update if a new
; frame started, then the two displaced instructions.
;=======================================================================
td_poll:
	cmpi.w	#$7D7D,TD_MAGIC		; (the checks first: d0 is the displaced
	bne.s	.skip			; instruction's, no registers saved
	move.w	FRAME,d0		; for the many polls that do nothing)
	cmp.w	TD_LASTFR,d0
	beq.s	.skip
	btst	#3,VDP_CTRL+1		; only inside VBlank (no mid-frame
	beq.s	.skip			; scroll change = no tearing); a later
	movem.l	d1-d7/a0-a6,-(a7)	; poll in this VBlank or the next does it
	bsr.w	td_frame
	movem.l	(a7)+,d1-d7/a0-a6
.skip:
	move.w	d4,d0
	muls.w	#$34,d0
	rts

;=======================================================================
; td_menufmt — redraw_check's menu_format call. menu_format waits for a
; VBlank and then rewrites the HUD sprites, sprite 0's link included
; (which unhooks our blobs). Update right behind it, in that VBlank.
;=======================================================================
td_menufmt:
	movem.l	d0-d3/a0,-(a7)
	cmpi.w	#1,TD_DLG		; owned dialogue ending only, entry
	bne.s	.go			; redraw same frame must not blank
	move.w	FRAME,d0
	cmp.w	TD_DLGF,d0
	beq.s	.go
	tst.w	TD_MSG
	beq.s	.go
	tst.w	$FF0098			; map-chunk redraw (leaving a place):
	bne.s	.go			; the message stays, not an ending
	tst.w	$FF0110			; script owns the scroll between pages
	bne.s	.go
	tst.w	$FF00AC			; menu closed: nested quick C close
	beq.s	.blank			; bypassed redraw_check, blank anyway
	cmpi.w	#7,$FF0E7E		; greeting type 7 leaves rows 20-21
	bne.s	.go			; scrolling redraws the list only
.blank:
	move.w	sr,-(a7)
	move.w	#$2700,sr
	moveq	#-1,d0
	bsr.w	tq_write		; queued glyphs land first
	moveq	#20,d1			; parchment over text cells
.row:	move.w	d1,d0
	lsl.w	#7,d0
	add.w	#$1000+9*2,d0
	bsr.w	td_vwrite
	moveq	#31-1,d2
.col:	move.w	$FF8640,VDP_DATA
	dbra	d2,.col
	addq.w	#1,d1
	cmpi.w	#26,d1
	bcs.s	.row
	move.w	(a7)+,sr
.go:	movem.l	(a7)+,d0-d3/a0
	jsr	($0138A8).l		; menu_format
	movem.l	d0-d7/a0-a6,-(a7)
	tst.w	$FF0114			; chain head menu_format just set:
	bne.s	.h22			; set: right picture segment
	bsr.w	cm_closing
	beq.s	.hdone
	move.w	#2,TD_GHEAD		; clear: scroll segment
	bra.s	.hdone
.h22:	move.w	#22,TD_GHEAD
.hdone:
	cmpi.w	#$7D7D,TD_MAGIC
	bne.s	.skip
	tst.w	TD_VALID
	beq.s	.skip
	move.w	FRAME,d0
	cmp.w	TD_LASTFR,d0
	beq.s	.relink
	move.w	VDP_CTRL,d0		; still in VBlank: full update
	btst	#3,d0
	beq.s	.relink
	bsr.w	td_frame
	bra.s	.skip
.relink:				; mid-frame: only re-hook the blobs
	cmpi.w	#$2400,SPRBASE		; (same positions; scroll untouched,
	bne.s	.skip			; so no tear)
	bsr.w	td_sprites
.skip:	movem.l	(a7)+,d0-d7/a0-a6
	rts

;=======================================================================
; td_poll_head — main loop head ($00D2BE): poll, then the displaced
; `tst.w $FF00AC` (its flags survive the rts).
; td_poll_turn — main loop `jsr combat_turn_run`: poll, then the call.
;=======================================================================
td_poll_head:
	bsr.w	td_poll_vb
	bsr.w	td_fdin_poll
	tst.w	$FF00AC
	rts

; cm_mclose — the game's `clr.w $FF00AC` where a menu closes: in the
; pre-drawn view its words leave the window rows 1-19 at once.
; redraw_check's menu_format takes the panel sprites away in one VBlank,
; but the game's erase of the words goes through the text queue (64
; words a VBlank), so black words stood on the map after their
; parchment (#412).
cm_mclose:
	bsr.s	cm_mblank
	clr.w	$FF00AC			; the displaced instruction, its flags
	rts
cm_mset:	; $020AE0 `move.w 8(a6),$FF00AC`: the menu flag restored
	; on leaving a menu (0: back to the map)
	tst.w	8(a6)
	bne.s	.s
	bsr.s	cm_mblank
.s:	move.w	8(a6),$FF00AC
	rts
; C closes TALK before the type 7 place picture is ready. During this
; interval only the cursor should follow the world sprites. Both the
; sprite 0 hook and menu_format can otherwise put the empty scroll back.
cm_closing:
	cmpi.w	#67,TD_GHEAD
	bne.s	.x
	cmpi.w	#1,TD_DLG
	bne.s	.x
	tst.w	$FF0110
	bne.s	.x
	tst.w	$FF00AC
	bne.s	.x
	cmpi.b	#$16,$FF0240
.x:	rts

cm_mblank:
	movem.l	d0-d2/a0-a1,-(a7)
	ifd	SIZE8M
	cmpi.w	#$5A71,TA_ON
	bne.w	.x
	tst.w	$FF00AC
	beq.w	.x
	move.w	sr,-(a7)
	move.w	#$2700,sr
	moveq	#-1,d0
	bsr.w	tq_write		; queued words first, then the blank
	cmpi.w	#1,TD_DLG
	bne.s	.rows
	tst.w	$FF0110
	bne.s	.rows
	cmpi.l	#$FFB0BC,GRIDPTR
	beq.s	.rows
	cmpi.w	#2,TD_GHEAD
	bne.s	.rows
	cmpi.b	#$16,$FF0240
	bne.s	.rows
	move.w	#67,TD_GHEAD
	move.w	TD_STAIL,d0
	beq.s	.erase
	move.w	d0,d2
	andi.w	#$7F,d0
	lsl.w	#3,d0
	add.w	SPRBASE,d0
	addq.w	#2,d0
	bsr.w	td_vwrite
	andi.w	#$FF00,d2
	ori.w	#67,d2
	move.w	d2,VDP_DATA
.erase:	bsr.w	cb_dblank
.rows:	moveq	#1,d1
.row:	move.w	d1,d0
	lsl.w	#7,d0
	add.w	#$1000,d0
	bsr.w	td_vwrite
	moveq	#40-1,d2
.col:	move.w	FONTBLK,VDP_DATA
	dbra	d2,.col
	addq.w	#1,d1
	cmpi.w	#20,d1
	bcs.s	.row
	move.w	(a7)+,sr
	; TALK -> FIGHT closes the menu after GRIDPTR changes but before
	; ta_out. A queued location picture would replace the arena HUD
	; as soon as the player confirms a combat option.
	cmpi.l	#$FFB0BC,GRIDPTR
	beq.s	.x
	btst	#0,$FF010F		; combat flags, low byte
	bne.s	.x
	cmpi.w	#7,$FF0E7E		; a dialogue in the bottom scroll: the
	beq.s	.x			; place picture back, as a step does
	move.w	$FFC324,d0		; (the last type 7 message in the ring)
	moveq	#7-1,d2
.f:	subq.w	#1,d0
	andi.w	#7,d0
	move.w	d0,d1
	mulu.w	#$D2,d1
	lea	$FFBC94,a0
	cmpi.w	#7,6(a0,d1.l)
	beq.s	.q
	dbra	d2,.f
	bra.s	.x
.q:	move.w	(a0,d1.l),d0
	clr.l	-(a7)			; text_enqueue_message(picture, 7, 0, 0)
	clr.w	-(a7)
	move.w	#7,-(a7)
	move.w	d0,-(a7)
	jsr	($026B58).l
	lea	10(a7),a7
.x:
	endif
	movem.l	(a7)+,d0-d2/a0-a1
	rts

td_poll_turn:
	bsr.w	td_poll_vb
	ifd	SIZE8M
	jmp	(td_turn_gate).l
	else
	jmp	($0226BC).l
	endif


; td_poll_pgc — map_grid_place_chars per-character loop head
; ($0246C0: move.w d7,d0 / muls.w #$34,d0): update the picture if a new
; frame started, then the displaced instructions.
td_poll_pgc:
	bsr.w	td_poll_vb
	move.w	d7,d0
	muls.w	#$34,d0
	rts

; td_vint — VBlank handler ($00127A: addq.l #1,frame counter). When the
; main thread was interrupted inside one of the long game routines that
; never touch the VDP (and not inside our own code), update the picture
; right here (no streaming, no image extraction), so long ticks do not
; hold the picture. Elsewhere the main-thread polls do it.
	ifd	PROF
th_prof:
	move.l	d0,-(a7)
	move.l	a0,-(a7)
	moveq	#0,d0
	move.w	$FFF800,d0
	lea	$FFF804,a0
	move.l	10(a7),(a0,d0.w)
	addq.w	#4,d0
	andi.w	#63,d0
	move.w	d0,$FFF800
	movea.l	(a7)+,a0
	move.l	(a7)+,d0
	rte
	endif
td_vint:
	addq.l	#1,$FF0010
	ifd	SIZE2M
	cmpi.w	#$FDA5,TD_FDK		; a fade step first (td_fdstep waits)
	bne.s	.nf
	bsr.w	td_fdw
.nf:
	endif
	ifd	SIZE8M
	tst.w	TD_ARN
	beq.s	.nar
	jsr	(ar_vbl).l
	cmpi.l	#ar_sn0,6(a7)		; (the Z80 is stopped: only the colours)
	bcs.s	.nar
	cmpi.l	#ar_sn1,6(a7)
	bcc.s	.nar
	addq.l	#4,a7
	rte
.nar:
	endif
					; (loading in the dark: td_vctl keeps the
					; display off. A register write here cut
					; the game's VDP sequences: the fight's
					; floor row lost its second half, #289)
	ifd	HELDPC			; debug: where VBlank found the main
	move.l	6(a7),($FF7EC0).l	; thread (tools/md_held.py)
	move.w	$FF0012,($FF7EC4).l
	move.w	TD_BUSY,($FF7EC6).l
	move.w	TD_VALID,($FF7EC8).l
	movem.l	d0/a0-a1,-(a7)
	lea	22(a7),a0
	lea	($FF7E40).l,a1
	moveq	#24-1,d0
.hp:	move.l	(a0)+,(a1)+
	dbra	d0,.hp
	movem.l	(a7)+,d0/a0-a1
	endif
	cmpi.w	#$7D7D,TD_MAGIC		; cheap exits first (game timing)
	bne.w	.q
	tst.w	TD_BUSY
	bne.w	.q
	tst.w	TD_VALID
	beq.w	.q
	movem.l	d0-d7/a0-a6,-(a7)
	move.l	66(a7),d0		; interrupted PC (regs 60, return 4, SR 2)
	btst	#3,VDP_CTRL+1		; taken late (the last update here ran
	beq.w	.out			; past VBlank): the game first (#308)
	cmpi.l	#ti_tw0,d0		; td_tick's wait (main thread idle, no
	bcs.s	.lst			; VDP sequence open): the full update
	cmpi.l	#ti_tw1,d0		; here, in VBlank, not late
	bcc.s	.lst
	bsr.w	td_frame
	bra.s	.out
.lst:	tst.w	TD_INWF			; iso window scan's helpers (also used
	beq.s	.l0			; from td_filt: only during the scan)
	cmpi.l	#ti_blankish,d0
	bcs.s	.l0
	cmpi.l	#ti_rows,d0
	bcs.s	.ns
.l0:	bsr.s	td_vin
	beq.s	.ns
	ifd	SIZE2M
	lea	td_vhl(pc),a0		; a small VDP-free helper (C frame)
.h:	move.l	(a0)+,d1		; called from one of those routines:
	beq.s	.out			; its return address, 4(a6), decides
	move.l	(a0)+,d2		; (#289; not on its first instruction,
	cmp.l	d1,d0			; before its link)
	bls.s	.h
	cmp.l	d2,d0
	bcc.s	.h
	move.l	56(a7),d0		; interrupted a6 (even, in RAM)
	btst	#0,d0
	bne.s	.out
	cmpi.l	#$FF0000,d0
	bcs.s	.out
	movea.l	d0,a0
	move.l	4(a0),d0
	bsr.s	td_vin
	bne.s	.out
	bra.s	.ns
	endif
	bra.s	.out
.ns:	bsr.w	td_frame_ns
	ifd	SIZE8M
	bsr.w	ta_vstream
	bsr.w	tb_flush		; (its line, if VBlank lasts)
	endif
.out:	movem.l	(a7)+,d0-d7/a0-a6
.q:	rts
td_vin:	; d0 = PC -> Z set if inside a td_vwl range (uses d1-d2, a0)
	lea	td_vwl(pc),a0
.l:	move.l	(a0)+,d1
	beq.s	.no
	move.l	(a0)+,d2
	cmp.l	d1,d0
	bcs.s	.l
	cmp.l	d2,d0
	bcc.s	.l
	cmp.l	d0,d0
	rts
.no:	andi	#$FB,ccr
	rts
	ifd	SIZE2M
td_vhl:	; VDP-free helpers with a link frame (callers checked)
	dc.l	$012B82,$012BFC		; rand_next
	dc.l	$032FFA,$033136		; npc_find_best_char
	dc.l	$026076,$02619C		; npc_location_greet
	dc.l	$026B08,$026B58		; world_location_lookup
	dc.l	$020D9E,$020E7E		; map_scroll_adjust
	dc.l	0
	endif
td_vwl:	; [start, end) of game routines with no VDP access of their own
	dc.l	$00DD5C,$00DE02		; sys_lzss_decompress
	dc.l	$00DE8E,$00DF58		; mul32 .. math_udiv32 (register-call
					; arithmetic leaves, no VDP)
	dc.l	$01C176,$01C802		; map_chunk_cache_read, leader_spawn
	dc.l	$01C802,$01C83E		; map_chunk_load_buf
	dc.l	$01C83E,$01D9BA		; location_divide, move_cost_calc
	dc.l	$02103E,$0210D8		; map_grid_clear
	dc.l	$02155E,$021FE6		; world_tick
	dc.l	$0226BC,$0231D8		; combat_turn_run
	dc.l	$024676,$024916		; map_grid_place_chars
	dc.l	$00E358,$01107A		; map_terrain_tile_lookup (iso render)
	dc.l	ti_clear,ti_fend	; its fast form (ti_fast) + our clear
	if	ORGVAL>=ISOFAST		; the fast form's stubs (2 MB ROM), not this
	dc.l	ISOFAST,ORGVAL		; code after them, which writes the VDP (an
	dc.l	td_wv,td_wv1		; update here moved the main thread's open
	dc.l	ta_pathc,td_hud_glyph	; sequence: a stray dialogue box, #289);
	else				; wait_vblank's loop and the path step are
	dc.l	ISOFAST,ISOFAST+$100000	; VDP-free
	endif
	dc.l	$011DE8,$011E06		; clear_decode_buffer
	dc.l	$00D98A,$00D996		; main_loop's 10,000-count delay loop
	dc.l	$01BA4E,$01C0EC		; map_chunk_pos
	dc.l	$0232AC,$02343A		; map_tile_at_offset, map_animated_tile
	dc.l	ti_cstart,ti_cend	; td_iso_commit (VDP writes masked)
	dc.l	td_iso_winfix,ti_wend	; its window scan (likewise)
	ifd	SIZE8M
	dc.l	ta_start,ta_end		; pre-drawn overworld (likewise)
	endif
	dc.l	$03A062,$03A4A2		; spell target / effect arithmetic
	dc.l	0

td_poll_vb:
	btst	#3,VDP_CTRL+1		; (outside VBlank, most polls: nothing)
	beq.s	.no
	movem.l	d0-d7/a0-a6,-(a7)
	cmpi.w	#$7D7D,TD_MAGIC
	bne.s	.skip
	move.w	FRAME,d0
	cmp.w	TD_LASTFR,d0
	bne.s	.up
	bsr.w	tq_flush		; (picture up to date: the text only)
	bra.s	.skip
.up:	bsr.w	td_frame
.skip:	movem.l	(a7)+,d0-d7/a0-a6
.no:	rts

;=======================================================================
; td_wv — wait_vblank's wait loop ($013876: move.w $FF0016,d0). Wait as
; the original does, then a no-streaming update in that VBlank (game
; routines that wait for a VBlank — messages, menus, the HUD sprite
; update — no longer freeze the picture). Returns d0 = 0 / Z set so
; the original `bne` falls through to `unlk; rts`.
;=======================================================================
td_wv:
.w:	tst.w	$FF0016
	bne.s	.w
td_wv1:
	movem.l	d0-d7/a0-a6,-(a7)
	cmpi.w	#$7D7D,TD_MAGIC
	bne.s	.skip
	move.w	FRAME,d0
	cmp.w	TD_LASTFR,d0
	bne.s	.up
	bsr.w	tq_flush		; (picture up to date: the text only)
	bra.s	.skip
.up:	bsr.w	td_frame_ns
.skip:	movem.l	(a7)+,d0-d7/a0-a6
	moveq	#0,d0
	rts

;=======================================================================
; td_vdw — vdp_data_write (same stack argument) for the name-table word
; writes of gfx_tilemap_draw ($0118A6) and gfx_tilemap_fill_seq
; ($01191A). While the top-down view owns the room bank, a word that
; points into the room bitmap (bank tile, no flags) is written as the
; transparent font blank instead, so the game's own redraws of the
; room area (scene setup, menu/panel close, message band) never show
; our tiles through the window.
;=======================================================================
td_vdw:
	move.w	4(a7),d0
	bsr.s	td_filt
	bra.w	tq_data			; (the text queue, #289)

td_filt:				; d0 = word -> d0 = word to write
	cmpi.w	#$7D7D,TD_MAGIC
	bne.s	.keep
	tst.w	TD_OFF
	bne.s	.keep
	tst.w	TD_TILES
	bne.s	.tl
	ifd	SIZE8M
	cmpi.w	#$5A71,TA_ON		; the pre-drawn view: its tile slots are
	beq.s	.tl			; in the room bank too (a text box's
	endif				; close showed them in the window, #289)
	bra.s	.keep
.tl:	cmpi.w	#$2400,SPRBASE
	bne.s	.keep
	move.w	d1,-(a7)
	move.w	d0,d1
	andi.w	#$F800,d1		; no palette / priority / flips
	bne.s	.k1
	move.w	d0,d1
	sub.w	BANKBASE,d1
	cmpi.w	#828,d1
	bcc.s	.k1
	move.w	FONTBLK,d0
	tst.w	TD_ISO			; iso: the frame word of that window
	beq.s	.k1			; cell (identity map: col 2 + t mod 36,
	ifd	SIZE8M
	cmpi.w	#$5A71,TA_ON		; (pre-drawn overworld: no frame)
	beq.s	.k1
	endif
	movem.l	d2/a0,-(a7)		; row t / 36)
	andi.l	#$FFFF,d1
	divu.w	#36,d1
	move.w	d1,d2			; row
	swap	d1
	addq.w	#2,d1			; column
	bsr.w	ti_frameword
	movem.l	(a7)+,d2/a0
.k1:	move.w	(a7)+,d1
.keep:	rts

;=======================================================================
; td_dma — redraw_check's room DMA ($01B9E8, jsr dma_upload): only in
; the original view.
;=======================================================================
td_dma:
	tst.w	TD_OFF
	beq.s	.skip
	ifd	SIZE2M			; (a 1 MB build has no room for it)
	cmpi.w	#$33C0,12(a7)		; the whole picture (828 tiles): only
	bne.s	.dma			; its changed rows, in VBlank (#289)
	cmpi.l	#$00FF1EC0,4(a7)
	beq.s	td_cdma
	endif
.dma:	jmp	($00DA04).l		; dma_upload, returns to redraw_check
.skip:	rts

	ifd	SIZE2M
;=======================================================================
; td_cdma — the game's picture upload (DECBUF, 828 tiles, 26 KB) where
; the game shows its own picture (the combat arena, the original view).
; One DMA of it ran mostly while the screen was drawn (the 68000 DMA
; is slow outside VBlank): rows above the transfer showed the new
; picture, rows below the old, so a moving figure lost a band of tiles
; (the bear in a fight). Now each 36-tile row is summed and only rows
; that changed are sent, 6 rows per VBlank, each transfer starting
; just after a VBlank begins.
;=======================================================================
TD_CROWS	equ 6			; rows per VBlank (6 x 1152 B; with the
					; display off over the first lines, 9
					; rows fit, but the top 30 lines of the
					; fight then blink black)
td_cdma:
	ifd	SIZE8M
	tst.w	TD_ARN			; the arena with its line changes: no
	beq.s	.nar			; transfer may reach into the picture
	cmpi.w	#$A7C0,AR_ON
	bne.s	.nar
	jmp	(ar_cdma).l
.nar:
	endif
	movem.l	d2-d7/a2-a3,-(a7)
	move.l	8+32(a7),d6		; VRAM destination
	lea	$FFFF1EC0,a2
	lea	TD_CSUM,a3
	moveq	#0,d4			; rows to send (bit per row)
	moveq	#0,d5			; row
.sum:	moveq	#0,d0
	moveq	#0,d1
	moveq	#288/8-1,d3
.s8:	rept	8
	add.l	(a2)+,d0
	add.l	d0,d1			; (Fletcher: a figure that moved by
	endr				; whole tiles changes it too)
	dbra	d3,.s8
	swap	d0
	eor.l	d0,d1
	tst.w	TD_CINV
	bne.s	.chg
	cmp.l	(a3),d1
	beq.s	.same
.chg:	move.l	d1,(a3)
	bset	d5,d4
.same:	addq.w	#4,a3
	addq.w	#1,d5
	cmpi.w	#23,d5
	bcs.s	.sum
	clr.w	TD_CINV
	moveq	#0,d5			; row
	moveq	#0,d7			; rows sent this VBlank
.row:	btst	d5,d4
	beq.s	.nx
	tst.w	d7
	bne.s	.go
	move.w	FRAME,d0		; wait for a VBlank to begin (bounded)
	move.l	#100000,d2
.wv:	cmp.w	FRAME,d0
	bne.s	.go
	subq.l	#1,d2
	bne.s	.wv
.go:	move.w	sr,-(a7)
	move.w	#$2700,sr
	move.w	#576,-(a7)		; words
	move.w	d5,d0
	mulu.w	#1152,d0
	move.l	d6,d1
	add.l	d0,d1
	move.l	d1,-(a7)		; VRAM
	addi.l	#$00FF1EC0,d0
	move.l	d0,-(a7)		; source
	jsr	($00DA04).l		; dma_upload
	lea	10(a7),a7
	move.w	(a7)+,sr
	addq.w	#1,d7
	cmpi.w	#TD_CROWS,d7
	bcs.s	.nx
	moveq	#0,d7
.nx:	addq.w	#1,d5
	cmpi.w	#23,d5
	bcs.s	.row
	movem.l	(a7)+,d2-d7/a2-a3
	rts

	endif
;=======================================================================
; td_pad — joypad_queue_pop ($001352, after its `moveq #0,d0`): the
; whole pop, then A+B+C pressed together requests a view switch and is
; hidden from the game. Returns to the pop's caller.
;=======================================================================
	ifd	SIZE8M
td_arena_start:
	cmpi.w	#2,TD_ARN
	bne.s	.out
	cmpi.l	#$012FF8,4(a7)		; menu_verb_input's pad read
	bne.s	.out
	tst.w	$FF00AC
	bne.s	.out
	tst.w	$FF0110			; message advance owns Start
	bne.s	.out
	tst.w	$FF0112			; input temporarily disabled
	bne.s	.out
	move.w	#1,TD_ARN
	btst	#7,d0			; already queued
	bne.s	.start
	move.w	FRAME,d1
.wait:	btst	#7,$FF0018		; VBlank samples pad while logic waits
	bne.s	.start
	move.w	FRAME,d0
	sub.w	d1,d0
	cmpi.w	#90,d0
	bcs.s	.wait
	move.b	$FF002C,d0		; resume with original popped byte
	bra.s	.out
.start:	move.b	#$80,d0			; Start alone, no modifier shortcuts
	andi.b	#$7F,$FF0244		; fresh edge for menu_verb_input
.out:	rts
	endif

td_pad:
	addq.w	#4,a7			; we return to the pop's caller
	moveq	#0,d1
	move.w	#$2700,sr
	move.b	$FF001B,d1
	lea	$FF001C,a0
	cmp.b	$FF001A,d1
	beq.s	.empty
	move.b	(a0,d1.w),d0
	move.b	d0,$FF002C
	addq.b	#1,d1
	andi.b	#$F,d1
	move.b	d1,$FF001B
	bra.s	.got
.empty:	move.b	$FF002C,d0
.got:	move.w	#$2000,sr
	ifd	SIZE8M
	bsr.w	td_arena_start
	bsr.w	ta_padf			; the controller hands out the steps
	endif
	bsr.w	cb_hold			; hold B in the buy list: repeat
	move.b	d0,d1
	andi.b	#$70,d1
	cmpi.b	#$70,d1
	bne.s	.pass
	tst.b	TD_PADC
	bne.s	.mask
	st	TD_PADC
	move.w	#1,TD_REQ
.mask:	andi.b	#$8F,d0			; strip A, B, C
	rts
.pass:	clr.b	TD_PADC
	rts

;=======================================================================
; td_restore — back to the original view: unhook our sprites, zero the
; scroll, and let the game redraw its scene (window identity map +
; parchment, world_map_redraw). Its next ticks render and upload the
; room bitmap as before.
;=======================================================================
td_restore:
	ifd	SIZE2M
	bsr.s	td_unview
	jsr	($0162FE).l		; world_map_redraw
	rts
td_unview:				; the same, for a screen that draws its own
	endif				; (td_mapin)
	clr.w	TD_VALID
	clr.w	TD_TILES
	bsr.w	td_unlay
	moveq	#23,d1			; empty the HUD box (rows 23-25,
.hb:	move.w	d1,d0			; cols 22-29): the game redraws the
	lsl.w	#7,d0			; HUD in its own place
	add.w	#$1000+22*2,d0
	bsr.w	td_vwrite
	moveq	#8-1,d0
.hc:	move.w	FONTBLK,VDP_DATA
	dbra	d0,.hc
	addq.w	#1,d1
	cmpi.w	#26,d1
	bcs.s	.hb
	clr.w	TD_HASBOX
	clr.w	TD_BOX
	move.w	#$1000+27*128,d0	; stale bottom bar row off
	bsr.w	td_vwrite
	moveq	#40-1,d0
.br:	move.w	FONTBLK,VDP_DATA
	dbra	d0,.br
	cmpi.w	#$2400,SPRBASE
	bne.s	.scr
	move.w	SPRBASE,d0		; sprite 0 -> the game's first sprite
	addq.w	#2,d0
	bsr.w	td_vread
	andi.w	#$FF80,d0
	or.w	TD_GHEAD,d0
	move.w	d0,d1
	move.w	SPRBASE,d0
	addq.w	#2,d0
	bsr.w	td_vwrite
	move.w	d1,VDP_DATA
	bsr.w	td_gsp			; (GSPON is off): give back priorities
.scr:	clr.l	-(a7)			; vdp_set_scroll(0,0,0,0)
	clr.l	-(a7)
	jsr	($00DC16).l
	addq.w	#8,a7
	ifnd	SIZE2M
	jsr	($0162FE).l		; world_map_redraw
	endif
	rts

;=======================================================================
; td_mapin — the map screen opens (map_view $016678, outdoors; replaces
; its pea of the palette set). The map screen draws on Plane A and the
; window in layout G, so the view would go on updating under it: our
; planes, scroll and sprites showed through the map, and the world came
; back broken. It is handled like the combat arena: our view off now
; (the game's own registers, scroll 0, sprites unhooked), and td_tick
; brings the chosen view back from scratch on its first tick after the
; map (TD_ARN, .narn). 2 MB and larger (the 1 MB blob has no room).
;=======================================================================
	ifd	SIZE2M
td_mapin:
	movem.l	d0-d7/a0-a6,-(a7)
	cmpi.w	#$7D7D,TD_MAGIC
	bne.s	.x
	tst.w	TD_OFF			; original view (or already off): as is
	bne.s	.x
	addq.w	#1,TD_BUSY
	ifd	SIZE8M
	cmpi.w	#$5A71,TA_ON
	bne.s	.a1
	bsr.w	ta_pblank
	bsr.w	ta_out
.a1:
	endif
	tst.w	TD_ISO
	beq.s	.a2
	bsr.w	td_iso_off
.a2:	bsr.w	td_unview
	move.w	#1,TD_OFF
	ifd	SIZE8M
	clr.w	AR_ON
	clr.w	AR_PEND
	endif
	move.w	#1,TD_ARN
	subq.w	#1,TD_BUSY
.x:	movem.l	(a7)+,d0-d7/a0-a6
	move.l	(a7),-(a7)		; the displaced pea.l $0CCAF8
	move.l	#$0CCAF8,4(a7)
	rts
	endif

;=======================================================================
; td_sync — (re)install the view when the scene changed under us.
;=======================================================================
td_sync:
	tst.w	TD_OFF
	bne.w	.out
	move.w	MODE,d0
	cmpi.w	#1,d0
	beq.s	.mok
	cmpi.w	#2,d0
	bne.w	.out
.mok:
	cmpi.w	#$2400,SPRBASE		; game layout G only
	bne.w	.out
	cmpi.w	#$7D7D,TD_MAGIC
	beq.s	.inited
	lea	TD,a0
	move.w	#(TD_END-TD)/2-1,d1
.clr:	clr.w	(a0)+
	dbra	d1,.clr
	move.w	#1,TD_BUSY		; we are inside td_sync
	move.w	#$7D7D,TD_MAGIC
	move.w	#1,TD_ISOU		; the full-screen pre-drawn view from the start
	move.w	FRAME,TD_TICKFR
	move.w	#TD_T2,TD_PERIOD
	bsr.w	td_chr_reset
.inited:
	move.w	#$8F02,VDP_CTRL		; auto-increment 2
	move.w	#$9001,VDP_CTRL		; planes 64x32 (A/B table $0000)
	move.w	BANKBASE,d0
	cmp.w	TD_BASE,d0
	beq.s	.bok
	move.w	d0,TD_BASE
	clr.w	TD_TILES
	clr.w	TD_VALID
.bok:
	movea.l	GRIDPTR,a0
	cmpa.l	TD_GRID,a0
	bne.s	.newmap
	move.w	MODE,d0
	cmp.w	TD_MODE,d0
	bne.s	.newmap
	move.w	LOC,d0
	cmp.w	TD_LOC,d0
	beq.s	.same
.newmap:
	move.l	a0,TD_GRID
	move.w	(a0),TD_W
	move.w	2(a0),TD_H
	move.w	MODE,TD_MODE
	move.w	LOC,TD_LOC
	clr.w	TD_VALID
	bsr.w	td_chr_reset
.same:
	tst.w	TD_ISO
	bne.w	td_isync
	ifnd	ISOONLY
	bsr.w	td_tiles_check		; reload tiles if overwritten
	tst.w	TD_TILES
	bne.s	.tok
	bsr.w	td_tiles_load
	clr.w	TD_VALID
.tok:
	bsr.w	td_winfix		; window only; the plane is checked next
	bsr.w	td_hud
	bsr.w	td_hidehud		; compass markers off, every install
	tst.w	TD_VALID
	beq.s	.redraw
	bsr.w	td_plane_check
	tst.w	d0
	beq.s	.out
.redraw:
	move.w	#1,TD_CANX
	bsr.w	td_chars
	bsr.w	td_camera
	move.w	d0,TD_CAMX
	move.w	d1,TD_CAMY
	asr.w	#4,d0
	asr.w	#4,d1
	move.w	d0,TD_CX0
	move.w	d1,TD_CY0
	bsr.w	td_bandtop
	move.w	d0,TD_BTOP
	bsr.w	td_draw_all
	bsr.w	td_layers
	bsr.w	td_scroll
	move.w	#1,TD_VALID
	endif
.out:
	rts

;=======================================================================
; td_frame — one picture update: blobs, camera, scroll, streaming.
; td_frame_ns — the same without streaming (no game calls): used from
; inside wait_vblank, where the caller may hold game state; the camera
; is then clamped to the cells already in the plane.
;=======================================================================
td_frame:
	moveq	#1,d1
	bra.s	td_fwrap
td_frame_ns:
	moveq	#0,d1
td_fwrap:
	ifd	PROF			; debug: the horizontal interrupt samples
	move.w	#$8014,VDP_CTRL		; the PC every 16 lines (tools/md_prof.py)
	move.w	#$8A0F,VDP_CTRL
	endif
	btst	#3,VDP_CTRL+1		; the oldest window words first, a few
	beq.s	.nb			; (the queue fills while it waits for
	ifd	SIZE2M
	tst.w	TQ_OPN			; the game part way through its text
	beq.s	.go			; (a sequence open): its words wait
	tst.w	TQ_DEF			; for the next VBlank, one at most, to
	bne.s	.go			; go out whole (#289: a message's
	move.w	#1,TQ_DEF		; rewrite went out half, its letters
	bra.s	.nb			; gone for a frame)
.go:	clr.w	TQ_DEF
	endif
	move.w	d0,-(a7)		; VBlank time the update would take)
	moveq	#TQ_BUD+1,d0
	tst.w	TD_MSG			; a message up: all of them (#289: its
	beq.s	.bd			; rewrite took two VBlanks, the box
	moveq	#0,d0			; blank meanwhile)
.bd:	bsr.w	tq_write
	move.w	(a7)+,d0
.nb:
	addq.w	#1,TD_BUSY
	bsr.s	td_frame_go
	subq.w	#1,TD_BUSY
	ifd	SIZE8M
	bsr.w	tb_flush		; the map's writes next (the picture
	endif				; first: leader images, sprites)
	ifd	SIZE2M
	tst.w	TQ_DEF			; (held back this VBlank)
	beq.w	tq_flush
	rts
	endif
	bra.w	tq_flush		; the game's window words in what is left
					; of VBlank (the picture first, #289)
td_frame_go:
	move.w	d1,TD_MAIN
	move.w	FRAME,TD_LASTFR
	tst.w	TD_VALID
	beq.w	.bad
	cmpi.w	#$2400,SPRBASE
	bne.w	.bad
	movea.l	GRIDPTR,a0
	cmpa.l	TD_GRID,a0
	bne.w	.bad
	move.w	MODE,d0
	cmp.w	TD_MODE,d0
	bne.w	.bad
	move.w	LOC,d0
	cmp.w	TD_LOC,d0
	bne.w	.bad
	move.w	d1,-(a7)
	bsr.w	td_plane_check		; another screen owns the plane?
	move.w	(a7)+,d1
	tst.w	d0
	bne.w	.bad
	move.w	#$8F02,VDP_CTRL
	ifd	SIZE8M
	bsr.w	tp_flush		; last frame's picture first (ta_iframe)
	endif
	; menu open ($FF00AC): the world pauses under the game's own panels;
	; blobs are taken off so they never sit on top of a panel
	tst.w	$FF00AC
	beq.s	.world
	ifd	SIZE8M
	addq.w	#1,TA_NMENU
	cmpi.w	#$5A71,TA_ON		; pre-drawn view: the figures stay (an
	bne.s	.mclr			; encounter's party showed nothing
	lea	TD_LIST,a0		; under its question, #308), behind the
	move.w	TD_NB,d0		; panels: low priority (the game's
	bra.s	.mp1			; panel words have it)
.mp:	andi.w	#$7FFF,4(a0)
	addq.w	#8,a0
.mp1:	dbra	d0,.mp
	bra.s	.mkeep
.mclr:
	endif
	clr.w	TD_NB
.mkeep:	bsr.w	td_sprites
	bsr.w	td_layers
	tst.w	TD_ISO			; (iso: its own scroll)
	bne.w	td_iso_scroll
	bsr.w	td_scroll
	bsr.w	ta_bar			; straight bottom bar (gate inside)
	rts
.bad:
	ifd	SIZE8M
	addq.w	#1,TA_NBAD
	endif
	bra.w	td_unlay
.world:
	move.w	d1,TD_CANX		; image extraction: game calls allowed?
	tst.w	TD_IRS			; (while the decode buffer holds an iso
	beq.s	.cx			; render in progress only if it is linear:
	tst.w	TD_ILIN			; td_extract saves and restores its
	bne.s	.cx			; corner then, #270)
	clr.w	TD_CANX
.cx:
	tst.w	TD_ISO
	bne.w	td_iframe
	ifnd	ISOONLY
	move.w	d1,-(a7)
	bsr.w	td_chars
	bsr.w	td_camera
	move.w	(a7)+,d2
	bne.s	.cam
	move.w	TD_CX0,d3		; no streaming: stay inside what is drawn
	lsl.w	#4,d3			; (x: CX0*16-6 .. +60, y: CY0*16 .. +32)
	subq.w	#6,d3
	cmp.w	d3,d0
	bge.s	.c1
	move.w	d3,d0
.c1:	add.w	#66,d3
	cmp.w	d3,d0
	ble.s	.c2
	move.w	d3,d0
.c2:	move.w	TD_CY0,d3
	lsl.w	#4,d3
	cmp.w	d3,d1
	bge.s	.c3
	move.w	d3,d1
.c3:	add.w	#32,d3
	cmp.w	d3,d1
	ble.s	.cam
	move.w	d3,d1
.cam:	move.w	d0,TD_CAMX
	move.w	d1,TD_CAMY
	bsr.w	td_layers
	bsr.s	td_scroll		; vblank-critical first
	bsr.w	td_sprites
	bsr.w	td_band
	bsr.w	td_anim
	bsr.w	ta_bar			; straight bottom bar (gate inside)
	tst.w	d2
	beq.s	.out
	subq.w	#1,TD_BUSY		; streaming may load a chunk (~1 frame):
	bsr.w	td_stream		; VBlank may update meanwhile (cell
	addq.w	#1,TD_BUSY		; writes are masked)
	endif
.out:
	rts

;=======================================================================
; td_scroll — full-screen scroll of planes A and B to the camera.
;=======================================================================
td_scroll:
	tst.w	TD_ISO
	bne.w	td_iso_scroll
	; straight top-down: constant H-scroll, no shear. Plane B static
	; in band mode. V-scroll first: it must land before the first
	; visible line.
	movem.l	d2-d3,-(a7)
	lea	VDP_DATA,a0
	move.w	TD_CAMY,d0
	swap	d0
	move.w	TD_CAMY,d0
	tst.w	TD_BAND
	beq.s	.v
	clr.w	d0
.v:	move.l	#$40000010,VDP_CTRL	; VSRAM write 0
	move.l	d0,(a0)
	move.w	TD_CAMX,d0		; d0 = A.hi : B.lo, d1 = step per pair
	neg.w	d0
	andi.w	#$3FF,d0
	moveq	#0,d1			; straight: same scroll every line
	tst.w	TD_BAND
	bne.s	.b
	move.w	d0,d2			; full window: Plane B is the map too
	add.w	#$400,d2
	swap	d0
	move.w	d2,d0
	bra.s	.go
.b:	swap	d0
	clr.w	d0
.go:	move.l	#$60000000,VDP_CTRL	; VRAM write $2000 (H-scroll table)
	btst	#0,TD_CAMY+1		; odd row at line 0: it ends a pair
	beq.s	.p
	move.l	d0,(a0)
	sub.l	d1,d0
.p:	moveq	#224/2-1,d2
.l:	move.l	d0,(a0)
	move.l	d0,(a0)
	sub.l	d1,d0
	dbra	d2,.l
	movem.l	(a7)+,d2-d3
	rts

;=======================================================================
; td_layers — band mode: window only on rows TD_BROW.. (the HUD), map on
; Plane A above it, Plane B = static parchment table behind the HUD.
; Full mode (menu open, or text above the band): the game's own window
; over the whole screen, map on Plane B. Per-line H-scroll in both.
;=======================================================================
td_layers:
	tst.w	TD_ISO
	bne.w	td_ilayers
	move.w	#1,TD_LAY
	move.w	#$8B03,VDP_CTRL		; H-scroll per line
	move.w	#$8C81,VDP_CTRL		; H40, shadow/highlight off (flat)
	clr.w	TD_GSPON		; straight: no game sprite priority boost
	bra.s	.full			; full window always, like improved ROM
.full:	move.w	#$8400,VDP_CTRL		; compact HUD: the game's window over
	move.w	#$9180,VDP_CTRL		; the whole screen, map on Plane B
	move.w	#$9200,VDP_CTRL
	clr.w	TD_BAND
	move.w	#224,TD_YMAX
	clr.w	TD_BOX			; straight: no HUD box backdrop
	rts

; td_bdrop — the view's backdrop colour: parchment (pal 1 colour 12)
; around the iso picture; black in the pre-drawn view, which fills the
; screen (the border lines and any empty cell show it: black like the
; buildings' starfield, not the world palette's pink).
td_bdrop:
	ifd	SIZE8M
	cmpi.w	#$5A71,TA_ON
	bne.s	.p
	move.w	#$8700,VDP_CTRL		; colour 0: black
	rts
.p:
	endif
	move.w	#$871C,VDP_CTRL
	rts

; td_unlay — back to the game's layout G registers (view invalid).
td_unlay:
	tst.w	TD_LAY
	beq.s	.out
	clr.w	TD_LAY
	clr.w	TD_BAND
	clr.w	TD_GSPON
	move.w	#$8400,VDP_CTRL
	move.w	#$8B00,VDP_CTRL
	move.w	#$8C81,VDP_CTRL		; shadow/highlight off
	move.w	#$8700,VDP_CTRL		; backdrop colour 0 (iso: parchment)
	move.w	#$9180,VDP_CTRL
	move.w	#$9200,VDP_CTRL
.out:	rts

; td_vctl — replaces the port write of vdp_ctrl_write ($D9E6, d0 = word;
; returns to its caller). A layout install (an R2 write) first drops our
; registers, so no other screen inherits them.
td_vctl:
	clr.l	TQ_OPN			; (and TQ_WIN) a new VDP address: not ours
	cmpi.w	#1,TD_DK		; loading in the dark: the game's display
	bne.s	.lit			; on stays off until td_fadein
	cmpi.w	#$7D7D,TD_MAGIC
	bne.s	.lit
	move.w	d0,-(a7)
	andi.w	#$FF00,(a7)
	cmpi.w	#$8100,(a7)+
	bne.s	.lit
	andi.w	#$FFBF,d0
.lit:
	tst.w	TD_LAY
	beq.s	.go
	move.w	d1,-(a7)
	move.w	d0,d1
	andi.w	#$FF00,d1
	cmpi.w	#$8200,d1
	bne.s	.no
	bsr.s	td_unlay
.no:	move.w	(a7)+,d1
.go:
	ifd	SIZE8M
	tst.w	TD_ARN
	beq.s	.nar
	jmp	(ar_ctl).l
.nar:
	endif
	move.w	d0,VDP_CTRL
	rts

;=======================================================================
; Text queue (#289, the Ring of Perfection rule for the window plane).
; The game draws messages, menus and the HUD text into the window with
; vdp_set_write_addr + vdp_data_write from the main loop, at any screen
; line. While the top-down view runs, those window words are staged in
; RAM and written in VBlank:
;   tq_addr   vdp_set_write_addr ($00DC60): a window address opens a
;             queued sequence instead of writing the VDP address.
;   tq_data   vdp_data_write's port write ($00D9F2), td_vdw: the word
;             goes to the queue while a queued sequence is open.
;   tq_flush  from td_fwrap / td_wv / td_poll_vb, in VBlank: the queue
;             to VRAM, stopping where VBlank ends (the rest next frame).
;   tq_put    a word for a cell already queued replaces it (2/8 MB); a
;             full queue is written out at once, interrupts masked.
; Outside the top-down view the queue is written out first and the game
; writes as before.
;=======================================================================
tq_addr:	; jmp from $00DC60 (4(a7) = VRAM address)
	move.l	4(a7),d0
	ifd	SIZE8M			; a game sprite past sprite 0 rewritten:
	sub.w	SPRBASE,d0		; td_gcov reads the table again (the
	subq.w	#8,d0			; words may wait in TQ a few frames)
	cmpi.w	#79*8,d0
	bcc.s	.sc
	move.w	#2,TD_SCVK
	move.w	#1,TD_SCVP
.sc:	move.l	4(a7),d0
	cmpi.w	#$1000+20*128,d0	; the HUD rows (20-25) written: ta_hud
	bcs.s	.hk			; blanks them again
	cmpi.w	#$1000+26*128,d0
	bcc.s	.hk
	move.w	#1,TA_HUDK
.hk:
	endif
	clr.l	TQ_OPN			; (and TQ_WIN)
	bsr.w	tq_ok
	bne.s	.vdp			; queue off: written out, then the VDP
	ifd	SIZE2M			; (a 1 MB build has no room for it)
	tst.w	TD_STAIL		; the game rewrites sprite 0 (menu_format
	beq.s	.ns			; and others) while ours hang off it?
	move.w	FRAME,d1		; (a picture update just now)
	sub.w	TD_LASTFR,d1
	cmpi.w	#2,d1
	bhi.s	.ns
	move.w	d0,d1
	sub.w	SPRBASE,d1
	beq.s	.s2
	subq.w	#2,d1
	bne.s	.ns
	move.w	#1,TQ_S0		; its link word is the next word
	bra.s	.s1
.s2:	move.w	#2,TQ_S0		; (sprite_write: y first)
.s1:	move.w	#2,TQ_OPN		; (tq_put hands it to tq_s0)
.ns:
	endif
	cmpi.w	#$1000,d0		; window table (layout G: $1000-$1FFF)
	bcs.s	.vdp
	cmpi.w	#$2000,d0
	bcc.s	.vdp
	move.w	#1,TQ_WIN
	ifnd	TQOFF
	move.w	d0,TQ_ADR
	move.w	#1,TQ_OPN
	move.w	#-1,TQ_RUN		; the next word starts a run
	rts
	endif
.vdp:
	ifd	SIZE8M
	tst.w	TD_ARN
	beq.s	.nar
	jmp	(ar_addr).l
.nar:
	endif
	move.w	d0,d1			; vdp_set_write_addr's own code
	jmp	($00DC66).l

	ifd	SIZE2M			; (a 1 MB build has no room for it)
td_gcov:	; the game's own sprites on screen (the dialogue scroll, menu
	; panels, the portrait frame) -> TD_SCOV: ours come first in the
	; chain, so td_sprites leaves out a figure that would draw over one
	ifd	SIZE8M			; (only when it changed: each frame it
	move.w	TD_SCVK,d0		; cost a tenth of the walk's speed)
	beq.s	.ck
	cmpi.w	#2,d0
	bls.s	.dk
	moveq	#2,d0
.dk:	subq.w	#1,d0
	move.w	d0,TD_SCVK
	bra.s	.go
.ck:	move.w	TD_GHEAD,d0
	cmp.w	TD_SCVH,d0
	bne.s	.go
	move.w	SPRBASE,d0
	cmp.w	TD_SCVB,d0
	bne.s	.go
	rts
.go:	move.w	TD_GHEAD,TD_SCVH
	move.w	SPRBASE,TD_SCVB
	endif
	movem.l	d2-d6/a0-a1,-(a7)
	lea	TD_SCOV,a1
	moveq	#28/2-1,d0
.cl:	clr.l	(a1)+
	dbra	d0,.cl
	lea	TD_SCOV,a1
	move.w	TD_GHEAD,d4
	moveq	#TD_SLOT0-1,d5		; (bound)
.w:	andi.w	#$7F,d4
	beq.w	.x
	cmpi.w	#TD_SLOT0,d4
	bcc.w	.x
	move.w	d4,d0			; entry: y, size | link, tile, x
	lsl.w	#3,d0
	add.w	SPRBASE,d0
	bsr.w	td_vcmd
	lea	VDP_DATA,a0
	move.w	sr,-(a7)
	ori.w	#$0700,sr
	move.l	d0,VDP_CTRL
	move.w	(a0),d1
	move.w	(a0),d4
	move.w	(a0),d6
	move.w	(a0),d2
	move.w	(a7)+,sr
	sub.w	FONTBLK,d6		; the font blank: shows nothing
	andi.w	#$7FF,d6
	beq.w	.nx
	andi.w	#$3FF,d1
	sub.w	#128,d1			; top
	andi.w	#$1FF,d2
	sub.w	#128,d2			; left
	move.w	d4,d3
	lsr.w	#5,d3
	move.w	d3,d6
	andi.w	#3*8,d3			; height - 8
	add.w	d1,d3
	addq.w	#7,d3			; bottom
	lsr.w	#2,d6
	andi.w	#3*8,d6			; width - 8
	add.w	d2,d6
	addq.w	#7,d6			; right
	tst.w	d3			; off screen
	bmi.s	.nx
	cmpi.w	#224,d1
	bge.s	.nx
	tst.w	d6
	bmi.s	.nx
	cmpi.w	#320,d2
	bge.s	.nx
	asr.w	#3,d1			; cells: rows d1..d3, columns d2..d6-1
	bpl.s	.t
	moveq	#0,d1
.t:	asr.w	#3,d3
	cmpi.w	#27,d3
	ble.s	.b
	moveq	#27,d3
.b:	asr.w	#3,d2
	bpl.s	.l
	moveq	#0,d2
.l:	asr.w	#3,d6
	addq.w	#1,d6
.r:	move.w	d1,d0			; widen each row's span
	add.w	d0,d0
	tst.b	1(a1,d0.w)
	bne.s	.m
	move.b	d2,(a1,d0.w)
	move.b	d6,1(a1,d0.w)
	bra.s	.rn
.m:	cmp.b	(a1,d0.w),d2
	bcc.s	.h
	move.b	d2,(a1,d0.w)
.h:	cmp.b	1(a1,d0.w),d6
	bls.s	.rn
	move.b	d6,1(a1,d0.w)
.rn:	addq.w	#1,d1
	cmp.w	d3,d1
	ble.s	.r
.nx:	dbra	d5,.w
.x:	movem.l	(a7)+,d2-d6/a0-a1
	rts

td_wcov:	; d2/d3 = a figure's screen x/y, a3 its size ($0500 16x16,
	; else 32x32) -> Z clear when a TD_SCOV span meets its cells
	movem.l	d1-d5/a0,-(a7)
	moveq	#15,d4
	cmpa.w	#$0500,a3
	beq.s	.s
	moveq	#31,d4
.s:	move.w	d2,d5
	add.w	d4,d5
	add.w	d3,d4
	asr.w	#3,d2			; columns d2..d5, rows d3..d4
	asr.w	#3,d5
	asr.w	#3,d3
	asr.w	#3,d4
	tst.w	d2
	bpl.s	.c0
	moveq	#0,d2
.c0:	tst.w	d3
	bpl.s	.r0
	moveq	#0,d3
.r0:	cmpi.w	#27,d4
	ble.s	.r1
	moveq	#27,d4
.r1:	lea	TD_SCOV,a0
.lp:	cmp.w	d4,d3
	bgt.s	.no
	move.w	d3,d0
	add.w	d0,d0
	moveq	#0,d1
	move.b	1(a0,d0.w),d1		; hi (0: none)
	cmp.w	d2,d1
	bls.s	.nx
	move.b	(a0,d0.w),d1		; lo
	cmp.w	d5,d1
	ble.s	.yes
.nx:	addq.w	#1,d3
	bra.s	.lp
.no:	moveq	#0,d0
	bra.s	.x
.yes:	moveq	#1,d0
.x:	movem.l	(a7)+,d1-d5/a0
	rts

	endif

tq_ok:	; -> Z set when the queue is in use (keeps d0, uses d1); a queue
	; left over from the top-down view is written out first
	cmpi.w	#$7D7D,TD_MAGIC
	bne.s	.no
	tst.w	TD_VALID
	beq.s	.no
	tst.w	TD_BUSY			; (our own code writes directly)
	bne.s	.no
	cmpi.w	#$2400,SPRBASE
	bne.s	.no
	cmpi.w	#$7151,TQ_ON
	beq.s	.yes
	move.l	#$71510000,TQ_ON	; (and TQ_HD) first use
	clr.w	TQ_TL
.yes:	cmp.w	d0,d0
	rts
.no:	move.w	d0,-(a7)
	moveq	#-1,d0			; write it all, any line
	bsr.w	tq_write
	move.w	(a7)+,d0
	andi	#$FB,ccr
	rts

tq_data:	; jmp from $00D9F2 and td_vdw (d0 = word; returns to the caller)
	tst.w	TQ_OPN
	bne.s	tq_put
	ifd	VBCNT
	tst.w	TQ_WIN
	beq.s	.d
	btst	#3,VDP_CTRL+1
	bne.s	.d
	addq.l	#1,TQ_NMID
.d:
	endif
	ifd	SIZE8M
	tst.w	TD_ARN
	beq.s	.nar
	jmp	(ar_data).l
.nar:
	endif
	move.w	d0,VDP_DATA
	rts

tq_put:	; d0 = word -> the open run (keeps all registers). 2/8 MB: a
	; word for a cell that already waits in the queue takes that word's
	; place (#289: the game rewrites the message text, often clearing it
	; first; queued as it came, that overflowed the queue, so VBlank sent
	; half a rewrite and the letters flickered while you moved)
	ifd	SIZE2M
	cmpi.w	#2,TQ_OPN
	beq.w	tq_s0
	endif
	movem.l	d1-d3/a0,-(a7)
	tst.w	TD_MSGF			; dialogue drawing: mark covered
	beq.s	.nomk			; cells for cb_pfill's parchment
	move.w	TQ_ADR,d1
	sub.w	#$1000+20*128+9*2,d1
	bcs.s	.nomk
	cmpi.w	#6*128,d1
	bcc.s	.nomk
	move.w	d1,d2
	andi.w	#$7F,d2
	cmpi.w	#31*2,d2
	bcc.s	.nomk
	lsr.w	#7,d1			; index = row * 31 + col
	mulu.w	#31,d1
	lsr.w	#1,d2
	add.w	d2,d1
	move.w	d1,d2
	lsr.w	#3,d2
	lea	TD_MSGB,a0
	andi.w	#7,d1
	bset	d1,(a0,d2.w)
.nomk:
	ifd	VBCNT
	addq.l	#1,TQ_NQ
	endif
	lea	TQ_BUF,a0
tq_ag:
	ifd	SIZE2M
	move.w	sr,-(a7)
	ori.w	#$0700,sr		; (VBlank takes words out of it too)
	move.w	TQ_HD,d1		; the cell already waiting?
.sc:	cmp.w	TQ_TL,d1
	bcc.s	.add
	move.w	TQ_ADR,d2
	sub.w	(a0,d1.w),d2
	move.w	2(a0,d1.w),d3
	add.w	d3,d3
	cmp.w	d3,d2			; (unsigned: below the run too)
	bcs.s	.rep
	addq.w	#4,d1
	add.w	d3,d1
	bra.s	.sc
.rep:	add.w	d2,d1
	move.w	d0,4(a0,d1.w)
	move.w	#-1,TQ_RUN		; (the next new cell starts a run)
	bra.s	.nx
.add:
	endif
	move.w	TQ_TL,d1
	tst.w	TQ_RUN
	bpl.s	.in
	cmpi.w	#TQ_SZ-6,d1		; a new run: address, count, word
	bhi.s	.full
	move.w	d1,TQ_RUN
	move.w	TQ_ADR,(a0,d1.w)
	clr.w	2(a0,d1.w)
	addq.w	#4,d1
	bra.s	.w
.in:	cmpi.w	#TQ_SZ-2,d1
	bhi.s	.full
.w:	move.w	d0,(a0,d1.w)
	addq.w	#2,d1
	move.w	d1,TQ_TL
	move.w	TQ_RUN,d1
	addq.w	#1,2(a0,d1.w)
.nx:	addq.w	#2,TQ_ADR
	ifd	SIZE2M
	move.w	(a7)+,sr
	endif
	movem.l	(a7)+,d1-d3/a0
	rts
.full:					; full: written out now, VBlank held off
	ifnd	SIZE2M			; till it is done (#289: waiting for
	move.w	sr,-(a7)		; VBlank showed half a redraw, the
	ori.w	#$0700,sr		; cleared message for frames, while you
	endif				; held a button in a conversation)
	move.w	d0,-(a7)
	moveq	#-1,d0
	bsr.w	tq_write
	move.w	(a7)+,d0
	move.w	(a7)+,sr
	bra.w	tq_ag

	ifd	SIZE2M
;=======================================================================
; tq_s0 — #289 leader blink: the game's own sprite 0 write (menu_format
; and its other callers, not only the hooked one) pointed the chain past
; our sprites until the next relink, so every figure, the leader too,
; was missing from one frame about every 100. Keep sprite 0 -> ours, and
; ours -> the game's (new) first sprite.
;=======================================================================
tq_s0:
	subq.w	#1,TQ_S0
	beq.s	.lnk
	move.w	d0,VDP_DATA
	rts
.lnk:	clr.w	TQ_OPN
	movem.l	d1-d2,-(a7)
	move.w	d0,d1
	andi.w	#$7F,d1			; the game's first sprite
	cmpi.w	#TD_SLOT0,d1
	bcc.w	.keep
	move.w	TD_GHEAD,d2
	cmpi.w	#2,d1
	bne.s	.link
	bsr.w	cm_closing
	bne.s	.link
	move.w	d2,d1
.link:	move.w	d1,TD_GHEAD
	andi.w	#$FF80,d0
	ori.w	#TD_SLOT0,d0
	move.w	d0,VDP_DATA
	cmp.w	d1,d2
	beq.s	.done
	move.w	TD_STAIL,d0		; our last sprite -> it
	move.w	d0,d2
	andi.w	#$7F,d0
	lsl.w	#3,d0
	add.w	SPRBASE,d0
	addq.w	#2,d0
	bsr.w	td_vwrite
	andi.w	#$FF00,d2
	or.w	d1,d2
	move.w	d2,VDP_DATA
	move.w	SPRBASE,d0		; back where the game goes on
	addq.w	#4,d0
	bsr.w	td_vwrite
	bra.s	.done
.keep:	move.w	d0,VDP_DATA
.done:	movem.l	(a7)+,d1-d2
	rts

	endif

tq_flush:	; in VBlank: the queue to VRAM while VBlank lasts (keeps all)
	move.w	d0,-(a7)
	moveq	#0,d0
	bsr.s	tq_write
	move.w	(a7)+,d0
	rts

tq_write:	; d0 = 0: stop where VBlank ends, -1: all of it, n > 0: n-1
	; words at most, stopping where VBlank ends too (uses d0)
	cmpi.w	#$7151,TQ_ON
	bne.s	.x
	tst.w	TQ_TL
	beq.s	.x
	tst.w	d0			; forced drains (including overflow) must run
	bmi.s	.write
	tst.w	TD_MSGF
	beq.s	.write
	tst.w	$FF0110			; defer partial scripted dialogue to cb_msg
	bne.s	.x
.write:	movem.l	d1-d4/a0-a2,-(a7)
	lea	TQ,a2
	bsr.s	qw_core
	movem.l	(a7)+,d1-d4/a0-a2
.x:	rts

qw_core:	; a2 = a queue (TQ, TB: head +2, tail +4, open run +6, runs
	; from +22), d0 as tq_write: its runs to VRAM (uses d0-d4/a0-a1).
	; A run's words go out in one tight loop, as many as the lines left
	; of VBlank have time for (qw_time); TB's runs of ROM tiles (count
	; bit 15: bank, address, the tiles copied from ROM) the same way
	move.l	a3,-(a7)
	move.w	d0,d4
	lea	22(a2),a0
	lea	VDP_DATA,a1
	move.w	2(a2),d2
.run:	cmp.w	4(a2),d2
	bcc.w	.empty
	move.w	2(a0,d2.w),d1		; words (bit 15: ROM tiles)
	move.w	d1,d3
	bclr	#15,d3
	beq.s	.wds
	lsl.w	#4,d3			; (a tile: 16 words of time)
.wds:	tst.w	d4
	bmi.s	.go			; -1: all of it
	beq.s	.tm
	cmpi.w	#1,d4			; n: n-1 words at most
	beq.w	.stop
	move.w	d4,d0
	subq.w	#1,d0
	cmp.w	d0,d3
	bls.s	.tm
	move.w	d0,d3
.tm:	bsr.w	qw_time			; and what VBlank has time for
	cmp.w	d0,d3
	bls.s	.go
	move.w	d0,d3
.go:
	ifd	SIZE8M			; (TB's ROM tiles: 8 MB only)
	tst.w	d1
	bmi.w	.rom
	endif
	tst.w	d3			; d3 = words now
	beq.w	.stop
	move.w	(a0,d2.w),d0		; address
	bsr.w	qw_addr
	lea	4(a0,d2.w),a3
	move.w	d3,d0
	subq.w	#1,d0
.cp:	move.w	(a3)+,(a1)
	dbra	d0,.cp
	ifd	VBCNT
	bsr.w	qw_cnt
	endif
	tst.w	d4
	ble.s	.b0
	sub.w	d3,d4
.b0:	cmp.w	d3,d1
	beq.s	.whole
	move.w	(a0,d2.w),d0		; part of it: the rest becomes a run of
	sub.w	d3,d1			; its own, its header right before it
	add.w	d3,d3
	add.w	d3,d0
	cmp.w	6(a2),d2		; (the open run moves with its header)
	bne.s	.p2
	add.w	d3,6(a2)
.p2:	add.w	d3,d2
	move.w	d0,(a0,d2.w)
	move.w	d1,2(a0,d2.w)
	bra.w	.stop
.whole:	add.w	d1,d1
	addq.w	#4,d1
	add.w	d1,d2
	bra.w	.run
	ifd	SIZE8M
.rom:	lsr.w	#4,d3			; tiles now
	beq.s	.stop
	andi.w	#$7FFF,d1
	move.w	(a0,d2.w),d0
	bsr.w	qw_addr
	move.b	5(a0,d2.w),$A130FF	; the tiles' bank in slot 7
	movea.l	6(a0,d2.w),a3
	move.w	d3,d0
	subq.w	#1,d0
.rt:	rept	8
	move.l	(a3)+,(a1)
	endr
	dbra	d0,.rt
	move.b	TA_B7+1,$A130FF		; slot 7 back
	ifd	VBCNT
	lsl.w	#4,d3
	bsr.w	qw_cnt
	lsr.w	#4,d3
	endif
	tst.w	d4
	ble.s	.r0
	move.w	d3,d0
	lsl.w	#4,d0
	sub.w	d0,d4
.r0:	cmp.w	d3,d1
	bne.s	.rp
	add.w	#10,d2
	bra.w	.run
.rp:	sub.w	d3,d1			; the rest stays: same header, on
	ori.w	#$8000,d1
	move.w	d1,2(a0,d2.w)
	lsl.w	#5,d3
	add.w	d3,(a0,d2.w)
	ext.l	d3
	add.l	d3,6(a0,d2.w)
	endif
.stop:	move.w	d2,2(a2)
	movea.l	(a7)+,a3
	rts
.empty:	clr.l	2(a2)			; (head and tail)
	move.w	#-1,6(a2)
	ifd	SIZE8M
	cmpa.l	#TQ,a2			; the game's sprite words all out:
	bne.s	.e8			; td_gcov reads the table again
	tst.w	TD_SCVP
	beq.s	.e8
	clr.w	TD_SCVP
	move.w	#1,TD_SCVK
.e8:
	endif
	movea.l	(a7)+,a3
	rts

qw_addr:	; d0 = VRAM address: VRAM write there (uses d0)
	move.w	d0,-(a7)
	andi.w	#$3FFF,d0
	ori.w	#$4000,d0
	move.w	d0,VDP_CTRL
	move.w	(a7)+,d0
	rol.w	#2,d0
	andi.w	#3,d0
	move.w	d0,VDP_CTRL
	rts

	ifd	SIZE2M
qw_time:	; -> d0 = words VBlank still has time for (12 a line, the
	; current line and the last two not counted: a run's own work;
	; NTSC lines $E0-$EA then $E5-$FF: one of $E5-$EA read as the
	; later); the screen off: 64
	btst	#3,VDP_CTRL+1
	beq.s	.z
	moveq	#0,d0
	move.b	($C00008).l,d0
	cmpi.w	#$E0,d0
	bcs.s	.off
	cmpi.w	#$E5,d0
	bcc.s	.p2
	neg.w	d0
	add.w	#$EA+25,d0
	bra.s	.k
.p2:	neg.w	d0
	add.w	#$FD,d0
	bmi.s	.z
.k:	mulu.w	#12,d0
	rts
.off:	moveq	#64,d0
	rts
.z:	moveq	#0,d0
	rts
	else				; 1 MB (no room): 64 words while
qw_time:	moveq	#0,d0		; VBlank lasts
	btst	#3,VDP_CTRL+1
	beq.s	.z
	moveq	#64,d0
.z:	rts
	endif

	ifd	VBCNT
qw_cnt:	; d3 words just written: counted (TQ: all, and mid-frame; TB:
	; mid-frame) if VBlank ended before they were
	moveq	#0,d0
	move.w	d3,d0
	btst	#3,VDP_CTRL+1
	bne.s	.vb
	cmpa.l	#TQ,a2
	bne.s	.b
	add.l	d0,TQ_NMID
	bra.s	.vb
.b:	add.l	d0,($FF7EA0+16).l
.vb:	cmpa.l	#TQ,a2
	bne.s	.x
	add.l	d0,TQ_NSYNC
.x:	rts
	endif

	ifd	SIZE8M
;=======================================================================
; tb_* — the pre-drawn view's VRAM writes (tile uploads; plane, HUD and
; overlay words) go to a queue the VBlank handler writes out after the
; picture update (TB_CAP words, stopping where VBlank ends). The main
; loop never waits: a line of the walk that finds the queue short of
; room goes on next frame, and the camera stays inside the window as
; it was when the queue was last empty (TB_FL / TB_FT, ta_clamp).
;=======================================================================
tb_q:	; -> Z set: writes go to the queue (keeps all)
	cmpi.w	#$5A71,TA_ON
	bne.s	.x
	cmpi.w	#$7152,TB_ON
	bne.s	.x
	tst.w	TB_DIR
.x:	rts

tb_room:	; d1 = bytes -> bhi: the queue lacks them (uses d1)
	bsr.s	tb_q
	bne.s	.y
	add.w	TB_TL,d1
	cmpi.w	#TB_SZ,d1
	rts
.y:	cmp.w	d1,d1			; (written directly: always room)
	rts

tb_drop:	; the queue empty, unwritten (all drawn again from scratch)
	move.l	#$71520000,TB_ON	; (and TB_HD)
	clr.w	TB_TL
	move.w	#-1,TB_RUN
	clr.w	TB_PK
	clr.w	TB_MK
	clr.w	TB_HMK
	clr.w	TB_DIR
	move.w	#$8000,TB_FL
	clr.l	TP_ON			; (and TP_PF)
	clr.w	TP_NI
	clr.w	TA_OVPEND		; (the overlays too: ta_occ again)
	clr.w	TA_OVOK
	clr.w	TV_N
	clr.w	TV_CUR
	move.w	#-1,TV_LC
	move.w	#-1,TV_E
	move.w	#-1,TV_E+8
	move.w	#-1,TV_E+16
	bra.w	ta_ovclr

tb_at:	; d0 = VRAM address of the next words (interrupts masked)
	tst.w	TB_RUN
	bmi.s	.n
	cmp.w	TB_ADR,d0		; right after the open run: it goes on
	beq.s	.o
	move.w	#-1,TB_RUN
.n:	move.w	d0,TB_ADR
.o:	rts

tb_w:	; d1 = word -> the queue (interrupts masked; keeps all)
	movem.l	d0/a0,-(a7)
	move.w	TB_TL,d0
	cmpi.w	#TB_SZ-6,d0
	bhi.s	.ov
	lea	TB_BUF,a0
	tst.w	TB_RUN
	bpl.s	.in
	move.w	d0,TB_RUN
	move.w	TB_ADR,(a0,d0.w)
	clr.w	2(a0,d0.w)
	addq.w	#4,d0
.in:	move.w	d1,(a0,d0.w)
	addq.w	#2,d0
	move.w	d0,TB_TL
	move.w	TB_RUN,d0
	addq.w	#1,2(a0,d0.w)
	addq.w	#2,TB_ADR
.o:	movem.l	(a7)+,d0/a0
	rts
.ov:	bsr.w	tb_ovf
	bra.s	.o

tb_32:	; a0 = 32 bytes (one tile) -> the queue (interrupts masked; a0
	; past them)
	movem.l	d0/a1,-(a7)
	move.w	TB_TL,d0
	cmpi.w	#TB_SZ-36,d0
	bhi.s	.ov
	lea	TB_BUF,a1
	tst.w	TB_RUN
	bpl.s	.in
	move.w	d0,TB_RUN
	move.w	TB_ADR,(a1,d0.w)
	clr.w	2(a1,d0.w)
	addq.w	#4,d0
.in:	adda.w	d0,a1
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	move.l	(a0)+,(a1)+
	add.w	#32,d0
	move.w	d0,TB_TL
	lea	TB_BUF,a1
	move.w	TB_RUN,d0
	add.w	#16,2(a1,d0.w)
	add.w	#32,TB_ADR
.o:	movem.l	(a7)+,d0/a1
	rts
.ov:	lea	32(a0),a0
	bsr.s	tb_ovf
	bra.s	.o

tb_rom:	; d0 = VRAM address, a0 = a tile in ROM (slot 7 as TA_B7 has
	; it): a run of one ROM tile -> the queue (interrupts masked; keeps
	; all; qw_core copies it from ROM in VBlank)
	movem.l	d1/a1,-(a7)
	move.w	TB_TL,d1
	cmpi.w	#TB_SZ-10,d1
	bhi.s	.ov
	lea	TB_BUF,a1
	adda.w	d1,a1
	move.w	d0,(a1)+
	move.w	#$8001,(a1)+
	move.w	TA_B7,(a1)+
	move.l	a0,(a1)
	add.w	#10,d1
	move.w	d1,TB_TL
	move.w	#-1,TB_RUN		; (the next words: a run of their own)
.o:	movem.l	(a7)+,d1/a1
	rts
.ov:	bsr.s	tb_ovf
	bra.s	.o

tb_ovf:	; no room though the caller asked: never seen; all from scratch
	move.w	#2,TA_LOST		; (tables, queue and plane again)
	ifd	VBCNT
	addq.l	#1,($FF7EA0+24).l
	endif
	rts

tb_all:	; the screen off: all of the queue now (keeps all)
	bsr.w	tb_q
	bne.s	.x
	movem.l	d0-d4/a0-a2,-(a7)
	lea	TB,a2
	moveq	#-1,d0
	bsr.w	qw_core
	movem.l	(a7)+,d0-d4/a0-a2
.x:	rts

tb_flush:	; VBlank, after the picture: TB_CAP words of the queue at most;
	; empty: the window as it stands is on the plane (keeps all)
	cmpi.w	#$5A71,TA_ON
	bne.w	.x
	cmpi.w	#$7152,TB_ON
	bne.w	.x
	tst.w	TB_DIR
	bne.w	.x
	tst.w	TB_TL
	beq.w	.e
	movem.l	d0-d4/a0-a2,-(a7)
	lea	TB,a2
	move.w	#TB_CAP+1,d0
	bsr.w	qw_core
	move.w	TB_MK,d1		; a line's words all out: the camera
	beq.s	.m			; may go on to it
	cmp.w	TB_HD,d1
	bhi.s	.m
	clr.w	TB_MK
	move.w	TB_ML,TB_FL
	move.w	TB_MT,TB_FT
.m:	move.w	TB_HMK,d1		; the HUD's words out: it may queue more
	beq.s	.m1
	cmp.w	TB_HD,d1
	bhi.s	.m1
	clr.w	TB_HMK
.m1:	movem.l	(a7)+,d0-d4/a0-a2
	tst.w	TB_TL
	bne.s	.x
.e:	clr.w	TB_MK
	clr.w	TB_HMK
	move.w	TA_L,TB_FL
	move.w	TA_T,TB_FT
.x:	rts
	endif

;=======================================================================
; td_band — keep the HUD band untinted while the camera scrolls: plane
; tile rows under screen lines TD_BANDL.. (and the off-screen rows below)
; carry no priority bit, so the low-priority HUD sprites (portrait frame,
; HUD box, message scroll) stay on top and the window's high blanks keep
; them unshadowed. Rows that enter the band lose the bit; rows that leave
; it get it back from the raised bitmap.
;=======================================================================
	ifnd	ISOONLY
td_bandtop:				; -> d0 = first band tile row (0-31)
	move.w	TD_CAMY,d0
	add.w	#TD_BANDL,d0
	asr.w	#3,d0
	andi.w	#31,d0
	rts

td_band:	; the band moved: redraw the rows that enter or leave it
	movem.l	d2-d7,-(a7)		; (td_tput sets the priority bit by TD_BTOP)
	bsr.s	td_bandtop
	move.w	TD_BTOP,d3		; old band
	cmp.w	d3,d0
	beq.s	.out
	move.w	d0,TD_BTOP
	move.w	d0,d7			; new band
	move.w	TD_CY0,d4
	add.w	d4,d4			; the ring's world tile rows
	moveq	#31,d2
.r:	move.w	d4,d0
	sub.w	d3,d0
	andi.w	#31,d0
	cmpi.w	#TD_NBAND,d0
	scs	d1			; in the old band
	move.w	d4,d0
	sub.w	d7,d0
	andi.w	#31,d0
	cmpi.w	#TD_NBAND,d0
	scs	d0			; in the new band
	cmp.b	d1,d0
	beq.s	.n
	bsr.w	td_trow
.n:	addq.w	#1,d4
	dbra	d2,.r
.out:	movem.l	(a7)+,d2-d7
	rts

;=======================================================================
; td_chr_reset — forget every char's slide state.
;=======================================================================
	endif
td_chr_reset:
	lea	TD_CHR,a0
	moveq	#56-1,d1
.r:	move.w	#NOPOS,(a0)
	lea	10(a0),a0
	dbra	d1,.r
	lea	TD_CLK,a0		; lift cache, last images: nothing known
	moveq	#56-1,d1
.l:	move.w	#NOPOS,(a0)
	move.w	#NOPOS,336(a0)
	addq.l	#2,a0
	dbra	d1,.l
	rts

;=======================================================================
; td_far — td_chars: d5/d6 = a figure's place (cell pixels) -> ne: off
; the screen, so it is not listed and takes none of the TD_NFIG slots (a
; room with more figures than slots, like the Lobotomy Club's 12, lost
; the last ones in char order wherever they stood); eq: list it. The
; bounds are td_sprites' (4 px wider in the pre-drawn view, whose depth
; test is ti_spr_xform's; 16 px in the flat view): the camera is last
; frame's.
;=======================================================================
td_far:
	movem.l	d0-d2,-(a7)
	move.w	d5,d0
	move.w	d6,d1
	tst.w	TD_ISO
	bne.s	.iso
	sub.w	TD_CAMY,d1		; top-down: screen y
	cmpi.w	#-48,d1
	blt.s	.far
	cmpi.w	#224+16+16,d1		; (figure top = y - 16)
	bgt.s	.far
	sub.w	TD_CAMX,d0		; straight: screen x
	cmpi.w	#-48+8,d0		; (figure left = x - 8)
	blt.s	.far
	cmpi.w	#320+16+8,d0
	bgt.s	.far
	bra.s	.near
.iso:	move.w	d0,d2			; iso: global x = CW (x - y),
	sub.w	d1,d2			; y = 8 (x + y)
	muls.w	#TI_CU/16,d2
	asr.l	#3,d2
	add.w	d1,d0
	asr.w	#1,d0
	sub.w	TD_IGY,d0
	cmpi.w	#-64,d0
	blt.s	.far
	cmpi.w	#264,d0
	bgt.s	.far
	sub.w	TD_IGX,d2		; (td_sprites shows -32 < x < 320)
	cmpi.w	#-36,d2
	blt.s	.far
	cmpi.w	#324,d2
	bgt.s	.far
.near:	movem.l	(a7)+,d0-d2		; (flags kept)
	ori	#4,ccr			; eq: list it
	rts
.far:	movem.l	(a7)+,d0-d2
	andi	#$FB,ccr		; ne: far
	rts

;=======================================================================
; td_chars — walk the 56 chars; update slide state; build the blob
; list (world pixel positions) and the leader position.
;=======================================================================
td_chars:
	movem.l	d2-d7/a2-a4,-(a7)
	addq.w	#1,TD_STAMP
	clr.w	TD_NB
	clr.w	TD_XF
	clr.w	TD_LEADOK
	ifd	SIZE2M
	clr.w	TD_OVDN
	endif
	ifd	SIZE8M
	cmpi.w	#$5A71,TA_ON
	bne.s	.nv
	clr.w	TV_N
.nv:
	endif
	lea	CHARS,a3
	lea	TD_CHR,a4
	lea	TD_LIST,a2
	moveq	#0,d7			; char index
.loop:
	move.w	(a3),d0
	andi.w	#$F,d0
	beq.w	.gone
	move.w	4(a3),d0		; map-draw record
	cmpi.w	#56,d0
	bcc.w	.gone
	mulu.w	#12,d0
	lea	RECS,a0
	cmpi.w	#$270F,(a0,d0.w)
	beq.w	.gone
	move.w	$C(a3),d2		; cell x
	move.w	$E(a3),d3		; cell y
	ifd	SIZE2M
	bsr.w	td_rcell		; (where the game draws it)
	endif
	cmpi.w	#NOPOS,(a4)
	bne.s	.known
	move.w	d2,(a4)			; first sighting: no slide
	move.w	d3,2(a4)
	move.w	d2,d0
	lsl.w	#4,d0
	move.w	d0,4(a4)
	move.w	d3,d0
	lsl.w	#4,d0
	move.w	d0,6(a4)
	move.w	FRAME,d0
	sub.w	#64,d0
	move.w	d0,8(a4)
	bra.s	.pos
.known:
	cmp.w	(a4),d2
	bne.s	.moved
	cmp.w	2(a4),d3
	beq.s	.pos
.moved:	; new target: slide on from where the figure is drawn now (no
	; jump when a step lands before the previous slide finished);
	; jumps of more than 2 cells snap
	bsr.w	td_slidepos		; d5/d6 = current drawn position
	move.w	d2,d0
	sub.w	(a4),d0
	bpl.s	.ax
	neg.w	d0
.ax:	move.w	d3,d1
	sub.w	2(a4),d1
	bpl.s	.ay
	neg.w	d1
.ay:	moveq	#2,d4			; (the dragon: 6, #308)
	cmpi.w	#TD_TF,TD_PERIOD
	bne.s	.az
	moveq	#6,d4
.az:	cmp.w	d4,d0
	bgt.s	.snap
	cmp.w	d4,d1
	bgt.s	.snap
	move.w	d5,4(a4)
	move.w	d6,6(a4)
	bra.s	.start
.snap:	move.w	d2,d0
	lsl.w	#4,d0
	move.w	d0,4(a4)
	move.w	d3,d0
	lsl.w	#4,d0
	move.w	d0,6(a4)
.start:	move.w	d2,(a4)
	move.w	d3,2(a4)
	move.w	FRAME,8(a4)
.pos:	bsr.w	td_slidepos		; d5/d6 = position, d4 = elapsed
	ifd	SIZE8M
	bsr.w	ta_isldr		; the leader: where the controller has
	bne.s	.np			; him (cell + offset)
	move.w	d2,d5
	lsl.w	#4,d5
	move.w	TA_OX,d0
	asr.w	#4,d0
	add.w	d0,d5
	move.w	d3,d6
	lsl.w	#4,d6
	move.w	TA_OY,d0
	asr.w	#4,d0
	add.w	d0,d6
.np:
	endif
	bsr.w	td_ilift		; lift of its target cell
	bsr.w	td_far			; well off the screen: no slot taken,
	bne.w	.lchk			; and no cache slot either
.fig:	bsr.w	td_figure		; d0 = figure tile word, or -1
	tst.w	d0
	bmi.s	.blob
	cmpi.w	#TD_NFIG,TD_NB
	bcc.s	.lchk
	move.w	d5,(a2)+
	move.w	d6,(a2)+
	move.w	d0,(a2)+
	move.w	TD_TLIFT,d0		; kind 1: 32x32 figure (lift << 8)
	lsl.w	#8,d0
	addq.w	#1,d0
	move.w	d0,(a2)+
	addq.w	#1,TD_NB
	ifd	SIZE2M
	tst.w	TD_ISO
	beq.s	.lchk
	bsr.w	ti_occl			; iso: terrain in front of it
	endif
	ifd	SIZE8M
	bsr.w	ta_ovn			; (pre-drawn view: ta_occ's list)
	endif
	bra.s	.lchk
.blob:	; no image yet: a 16x16 blob (yellow = the leader's figure)
	cmpi.w	#$5A71,TA_ON		; pre-drawn view: none (its terrain slots
	beq.s	.lchk			; reuse the blob tiles: a "broken" figure)
	moveq	#1,d1			; variant 1 (white)
	cmp.w	LEADER,d7
	beq.s	.lead
	move.w	(a3),d0
	andi.w	#$F,d0
	cmpi.w	#4,d0
	bne.s	.add
	moveq	#0,d0
	move.b	$27(a3),d0
	cmp.w	LEADER,d0
	bne.s	.add
.lead:	moveq	#0,d1			; variant 0 (yellow)
.add:	cmpi.w	#TD_NFIG,TD_NB
	bcc.s	.lchk
	move.w	d5,(a2)+
	move.w	d6,(a2)+
	lsl.w	#2,d1			; tile: base+257+variant*4, pal 0
	add.w	TD_BASE,d1
	add.w	#257,d1
	move.w	d1,(a2)+
	move.w	TD_TLIFT,d0		; kind 0: 16x16 blob (lift << 8)
	lsl.w	#8,d0
	move.w	d0,(a2)+
	addq.w	#1,TD_NB
.lchk:	; the leader's figure: char == leader, or a type-4 redirect to it
	ifd	SIZE8M
	tst.w	TA_CTL			; (the controller's figure)
	beq.s	.lc0
	bsr.w	ta_isldr
	beq.s	.isl
	bra.s	.next
.lc0:
	endif
	cmp.w	LEADER,d7
	beq.s	.isl
	move.w	(a3),d0
	andi.w	#$F,d0
	cmpi.w	#4,d0
	bne.s	.next
	moveq	#0,d0
	move.b	$27(a3),d0
	cmp.w	LEADER,d0
	bne.s	.next
.isl:	move.w	d5,TD_LEADX
	move.w	d6,TD_LEADY
	move.w	#1,TD_LEADOK
	ifd	SIZE8M
	move.w	TD_TLIFT,TA_BLIFT
	cmpi.w	#$5A71,TA_ON
	bne.s	.next
	move.w	d7,TV_LC
	endif
	bra.s	.next
.gone:
	move.w	#NOPOS,(a4)
.next:
	lea	$34(a3),a3
	lea	10(a4),a4
	addq.w	#1,d7
	cmpi.w	#56,d7
	bcs.w	.loop
	ifd	SIZE8M
	bsr.w	ta_ovl			; the terrain in front of the leader
	bsr.w	ta_ovls			; ... and of the others
	endif
	movem.l	(a7)+,d2-d7/a2-a4
	rts

;=======================================================================
; td_rcell — a3 = char, d2/d3 = its cell -> d2/d3 = the cell its draw
; record sits in, the place the game draws it. A scripted step onto a
; taken cell ($FF0110 set, combat_move_unit $024DB8) moves the char but
; leaves its record behind: in the first cutscene Buc stops a cell short
; of Yoppa while the camera takes the last step. Only while a talk or
; a cutscene runs: in play the record trails the cell by one walk and
; the figures keep their 16-frame glide from the cell. Rooms only (grid
; up to 32x32, index x*32+y); the char's own cell, then its neighbours.
;=======================================================================
	ifd	SIZE2M
td_rcell:
	tst.w	$FF0110			; a talk or a cutscene?
	beq.s	.x
	movem.l	d0-d1/d4-d6/a0-a2,-(a7)
	movea.l	GRIDPTR,a0
	move.w	(a0),d4			; W
	move.w	2(a0),d5		; H
	cmpi.w	#32,d4
	bhi.s	.o
	cmpi.w	#32,d5
	bhi.s	.o
	move.w	4(a3),d6		; record
	lea	td_rcd(pc),a0
	lea	$FFB36C,a1
	lea	$FFB76C,a2
	moveq	#8,d1
.l:	move.b	(a0)+,d0		; dx
	ext.w	d0
	add.w	d2,d0
	bmi.s	.n
	cmp.w	d4,d0
	bcc.s	.n
	lsl.w	#5,d0
	move.w	d0,-(a7)
	move.b	(a0),d0
	ext.w	d0
	add.w	d3,d0
	bmi.s	.p
	cmp.w	d5,d0
	bcc.s	.p
	add.w	(a7)+,d0
	cmp.b	(a1,d0.w),d6
	beq.s	.f
	cmp.b	(a2,d0.w),d6
	beq.s	.f
	bra.s	.n
.p:	addq.l	#2,a7
.n:	addq.l	#1,a0
	dbra	d1,.l
	bra.s	.o
.f:	move.b	-1(a0),d0
	ext.w	d0
	add.w	d0,d2
	move.b	(a0),d0
	ext.w	d0
	add.w	d0,d3
.o:	movem.l	(a7)+,d0-d1/d4-d6/a0-a2
.x:	rts
td_rcd:	dc.b	0,0, 0,-1, 1,0, 0,1, -1,0, -1,-1, 1,-1, 1,1, -1,1
	endif

;=======================================================================
; td_figure — the char's figure image as a sprite tile word (d0), or -1.
; a3 = char, a4 = slide state, d4 = elapsed (from td_slidepos).
; The image is the one the game itself would draw: record template
; (+2 + +4) at the animation phase geom+$A, giving an $E358 stream
; (record +0 + group offset) and a mirror param. While the figure slides
; between cells, its facing's 4 walk frames (offsets 0,6,1,7 or
; 8,14,9,15 — the poses of walk templates 36-39) are stepped through,
; one per quarter of the slide.
;=======================================================================
td_figure:
	movem.l	d1-d7/a0-a2,-(a7)
	move.w	4(a3),d0		; record
	mulu.w	#12,d0
	lea	RECS,a1
	adda.w	d0,a1
	cmpi.w	#2,10(a1)		; draw type 2 (an item: map_tile_at_
	bcs.s	.tp			; offset) or 3 (an animated object,
	moveq	#0,d2			; its first frame): the record's own
	moveq	#0,d3			; image, no template (a key, a scroll
	bra.w	.key			; showed a sack and a knife, #308)
.tp:	move.w	2(a1),d0		; template
	ifd	SIZE8M
	bsr.w	ta_isldr		; (the leader: the controller's facing)
	bne.s	.nf
	move.w	TA_DFACE,d0
.nf:
	endif
	add.w	4(a1),d0
	cmpi.w	#56,d0
	bcc.w	.none
	mulu.w	#36,d0
	movea.l	GRIDPTR,a0
	move.w	$A(a0),d1		; phase 0..3 (all characters, #347)
	andi.w	#3,d1
	lsl.w	#3,d1
	add.w	d1,d0
	lea	($0197B0).l,a0
	adda.w	d0,a0
	move.w	(a0),d2			; image offset
	move.w	2(a0),d3		; mirror param
	movea.l	a0,a2			; a template animated by the phase (the
	suba.w	d1,a2			; dragon's wings, a missile) is drawn as
	move.w	(a2),d0			; it is: no walk poses (its offsets 6/7
	cmp.w	8(a2),d0		; are the dragon's shadow, #308)
	bne.w	.key
	cmp.w	16(a2),d0
	bne.w	.key
	cmp.w	24(a2),d0
	bne.w	.key
	ifd	SIZE8M
	bsr.w	ta_isldr		; the leader walks while he moves
	bne.s	.nw
	tst.w	TA_MOV
	beq.s	.key
	move.w	d2,d0
	andi.w	#6,d0
	beq.s	.lw
	cmpi.w	#6,d0
	bne.s	.key
.lw:	moveq	#0,d0			; #289: steady pose, no walk bob (the 4
					; poses 0,6,1,7 rise/dip the body; the
					; leader is screen-centred so that reads
					; as up-down jitter) -> smooth linear slide
	bra.s	.wf
.nw:
	endif
	cmp.w	TD_PERIOD,d4		; sliding?
	bcc.s	.key
	move.w	(a4),d0
	lsl.w	#4,d0
	cmp.w	4(a4),d0
	bne.s	.walk
	move.w	2(a4),d0
	lsl.w	#4,d0
	cmp.w	6(a4),d0
	beq.s	.key
.walk:	move.w	d2,d0			; facing poses only (0,1,6,7 / 8,9,14,15)
	andi.w	#6,d0
	beq.s	.w1
	cmpi.w	#6,d0
	bne.s	.key
.w1:	moveq	#0,d0			; walk frame = elapsed * 4 / T
	move.w	d4,d0
	lsl.w	#2,d0
	divu.w	TD_PERIOD,d0
.wf:	andi.w	#3,d0
	andi.w	#8,d2
	lea	td_walk(pc),a0
	add.b	(a0,d0.w),d2
.key:	add.w	(a1),d2			; stream = record +0 + offset
	tst.w	d3
	beq.s	.k1
	ori.w	#$8000,d2		; key bit 15 = mirror
.k1:	move.w	d2,d6			; key (td_img uses d2)
	move.w	d2,d0
	bsr.s	td_img
	move.w	d7,d1			; this char's last image key
	add.w	d1,d1
	lea	TD_CLK+336,a0
	adda.w	d1,a0
	tst.w	d0
	bmi.s	.old
	move.w	d6,(a0)			; cached: remember it
	bra.s	.out
.old:
	ifd	SIZE8M
	bsr.w	ta_isldr
	bne.s	.nm
	addq.w	#1,TA_MISS
.nm:
	endif
	move.w	(a0),d0			; not cached yet: its last image if it
	cmpi.w	#NOPOS,d0		; is still in the cache (no blob)
	beq.s	.none
	bsr.s	td_img
	bra.s	.out
.none:	moveq	#-1,d0
.out:	movem.l	(a7)+,d1-d7/a0-a2
	rts

td_walk:
	dc.b	0,6,1,7

;=======================================================================
; td_img — figure image cache. d0 = key (stream | mirror<<15) -> d0 =
; tile word of its 4x4-tile copy in VRAM, or -1 (not cached and no
; extraction allowed now). One extraction per update at most
; (TD_CANX); the least recently used slot is replaced.
;=======================================================================
td_img:
	lea	TD_FC,a0
	move.w	TD_NFCV,d1
	subq.w	#1,d1
	moveq	#0,d2			; slot
.f:	cmp.w	(a0),d0
	beq.s	.hit
	addq.l	#4,a0
	addq.w	#1,d2
	dbra	d1,.f
	tst.w	TD_CANX			; miss
	beq.s	.no
	ifd	SIZE8M
	bsr.w	tp_full			; (staged images: VBlank's share full)
	bne.s	.no
	endif
	clr.w	TD_CANX
	lea	TD_FC,a0		; least recently used slot
	move.w	TD_NFCV,d1
	subq.w	#1,d1
	moveq	#0,d3			; candidate slot
	moveq	#-1,d2			; best stamp so far (unsigned max)
	moveq	#0,d4			; best slot
.l:	cmp.w	2(a0),d2
	bls.s	.l1
	move.w	2(a0),d2
	move.w	d3,d4
.l1:	addq.l	#4,a0
	addq.w	#1,d3
	dbra	d1,.l
	move.w	d4,d2
	bsr.s	td_extract		; d0 = key, d2 = slot
	move.w	d2,d1
	lsl.w	#2,d1
	lea	TD_FC,a0
	adda.w	d1,a0
	move.w	d0,(a0)
.hit:	move.w	TD_STAMP,2(a0)
	move.w	d2,d0			; tile word
	bra.s	td_slot
.no:	moveq	#-1,d0
	rts

;=======================================================================
; td_extract — draw one $E358 image alone into the decode buffer (at
; x=192, y=16: buffer tiles rows 2-5, cols 16-19, where every figure
; image fits) and copy those 16 tiles, column by column (sprite tile
; order), to cache slot d2. d0 = key. Preserves d0, d2.
;=======================================================================
; td_slot: d0 = cache slot -> d0 = first tile. Slots 0-21 sit before the
; static Plane B table (bank tiles $600-$67F), 22-25 after it.
td_slot:
	lsl.w	#4,d0
	tst.w	TD_ISO
	beq.s	.td
	cmpi.w	#TI_NFC*16,d0		; iso: slots 8+ in the tiles the pool
	bcs.s	.a			; lends in rooms (TD_PEND on)
	sub.w	#TI_NFC*16+TD_FCB,d0
	add.w	TD_PEND,d0
	bra.s	.a
.td:	cmpi.w	#22*16,d0
	bcs.s	.a
	add.w	#754-TD_FCB-22*16,d0
.a:	add.w	TD_BASE,d0
	add.w	#TD_FCB,d0
	rts

td_extract:
	movem.l	d0-d7/a0-a6,-(a7)
	ifd	HELDPC
	addq.w	#1,$FF7ECA
	endif
	ifd	SIZE8M			; 8 MB+: the image pre-drawn in the ROM
	move.w	d0,d1			; (tools/ow_atlas.py figs, #308)
	andi.l	#$7FFF,d1
	add.l	d1,d1
	tst.w	d0
	bpl.s	.pv
	addq.l	#1,d1
.pv:	moveq	#9,d0
	lsl.l	d0,d1
	addi.l	#FIGIMG,d1
	move.w	sr,-(a7)
	move.w	#$2700,sr
	move.w	d2,d0			; slot -> VRAM address
	bsr.w	td_slot
	lsl.w	#5,d0
	bsr.w	tp_img			; staged for next VBlank's start
	beq.s	.pb
	move.w	TA_B7,-(a7)
	bsr.w	ta_t7			; a0 = the image
	bsr.w	td_vwrite
	lea	VDP_DATA,a1
	moveq	#16-1,d1
.pc:	rept	8
	move.l	(a0)+,(a1)
	endr
	dbra	d1,.pc
	move.w	(a7)+,d2		; slot 7 back as it was
	bmi.s	.pb
	move.w	d2,TA_B7
	move.b	d2,$A130FF
.pb:	move.w	(a7)+,sr
	movem.l	(a7)+,d0-d7/a0-a6
	rts
	endif
	bsr.w	ti_xswap		; a render in progress: save its corner
	move.w	d0,d7
	moveq	#5-1,d1			; clear rows 2..6, cols 16..19
	lea	DECBUF+(2*36+16)*32,a0
.cr:	moveq	#32-1,d0
	movea.l	a0,a1
.cl:	clr.l	(a1)+
	dbra	d0,.cl
	lea	36*32(a0),a0
	dbra	d1,.cr
	moveq	#0,d0			; variant (mirror)
	tst.w	d7
	bpl.s	.v
	moveq	#1,d0
.v:	move.w	d0,-(a7)
	move.w	#16,-(a7)		; y
	move.w	#64+128,-(a7)		; x (buffer pixel 128 = tile col 16)
	move.w	d7,d0
	andi.w	#$7FFF,d0
	move.w	d0,-(a7)		; stream
	jsr	($00E358).l
	addq.w	#8,a7
	move.w	10(a7),d0		; saved d2 = slot -> VRAM address
	bsr.w	td_slot
	lsl.w	#5,d0
	move.w	sr,-(a7)		; (a VBlank between address and data
	move.w	#$2700,sr		; put the image after the sprite table)
	bsr.w	td_vwrite
	lea	DECBUF+(2*36+16)*32,a0
	moveq	#4-1,d1			; columns
.cc:	movea.l	a0,a1
	moveq	#4-1,d2			; rows
.cr2:	moveq	#8-1,d3
	movea.l	a1,a2
.cw:	move.l	(a2)+,VDP_DATA
	dbra	d3,.cw
	lea	36*32(a1),a1
	dbra	d2,.cr2
	lea	32(a0),a0
	dbra	d1,.cc
	move.w	(a7)+,sr
	bsr.s	ti_xswap		; ... and put it back
	movem.l	(a7)+,d0-d7/a0-a6
	rts

ti_xswap:	; iso linear render in progress: swap td_extract's 640 bytes
	; (tiled rows 2-6, cols 16-19) with TI_XSAVE (bitmap lines 160+,
	; never drawn or committed). Called before and after: a swap twice
	; restores both. (2 MB only: the linear render needs the fast streams.)
	ifd	SIZE2M
	tst.w	TD_IRS
	beq.s	.x
	tst.w	TD_ILIN
	beq.s	.x
	movem.l	d0-d2/a0-a1,-(a7)
	lea	DECBUF+(2*36+16)*32,a0
	lea	TI_XSAVE,a1
	moveq	#5-1,d1
.r:	moveq	#32-1,d0
.l:	move.l	(a0),d2
	move.l	(a1),(a0)+
	move.l	d2,(a1)+
	dbra	d0,.l
	lea	36*32-128(a0),a0
	dbra	d1,.r
	movem.l	(a7)+,d0-d2/a0-a1
.x:
	endif
	rts

;=======================================================================
; td_slidepos — a4 = slide state (lx, ly target cell; fpx, fpy from
; pixel; t0). -> d5/d6 = drawn world pixel now. Uses d0, d4.
;=======================================================================
td_slidepos:
	tst.w	$FF0110		; a talk or a cutscene: scripted movement
	bne.s	.glide		; glides as scripted, never quantized
	tst.w	TD_QUANT		; quantized mode: figures teleport cell
	beq.s	.glide			; to cell as in the original ROM, no
	cmpi.w	#TD_TF,TD_PERIOD	; subcell sprite translation (the dragon
	beq.s	.glide			; flight slide is not a pad step: glide)
	move.w	TD_PERIOD,d4		; settled at the target cell: exact
	move.w	(a4),d5		; position and lift, original phase
	lsl.w	#4,d5			; walk frame; the camera still glides
	move.w	2(a4),d6		; in ta_clamp (smooth fullscreen view)
	lsl.w	#4,d6
	rts
.glide:
	move.w	FRAME,d4		; elapsed = min(now - t0, T)
	sub.w	8(a4),d4
	bpl.s	.age
	move.w	FRAME,d4		; refresh old timestamps before a word
	sub.w	#64,d4			; wrap replays the slide and its lift
	move.w	d4,8(a4)
	bra.s	.full
.age:	cmp.w	TD_PERIOD,d4
	bcs.s	.el
.full:	move.w	TD_PERIOD,d4		; settled: no multiply or divide
	move.w	(a4),d5
	lsl.w	#4,d5
	move.w	2(a4),d6
	lsl.w	#4,d6
	rts
.el:	move.w	4(a4),d5		; x: fpx + (lx*16 - fpx) * el / T
	move.w	(a4),d0
	lsl.w	#4,d0
	sub.w	d5,d0
	beq.s	.y
	muls.w	d4,d0
	divs.w	TD_PERIOD,d0
	add.w	d0,d5
.y:	move.w	6(a4),d6
	move.w	2(a4),d0
	lsl.w	#4,d0
	sub.w	d6,d0
	beq.s	.out
	muls.w	d4,d0
	divs.w	TD_PERIOD,d0
	add.w	d0,d6
.out:	rts

;=======================================================================
; td_camera -> d0 = camx, d1 = camy (world pixel at screen top-left).
; Axis that fits on screen: centred. Else: follow the leader's figure
; (or the game's camera cell), clamped to the map.
;=======================================================================
	ifnd	ISOONLY
td_camera:
	movem.l	d2-d3,-(a7)
	tst.w	TD_LEADOK
	beq.s	.gcam
	move.w	TD_LEADX,d2
	move.w	TD_LEADY,d3
	bra.s	.have
.gcam:	move.w	$FF0E8E,d2		; game camera cell
	lsl.w	#4,d2
	move.w	$FF0E90,d3
	lsl.w	#4,d3
.have:
	; x
	move.w	TD_W,d1
	lsl.w	#4,d1			; map width px
	cmpi.w	#320,d1
	bgt.s	.fx
	sub.w	#320,d1
	asr.w	#1,d1
	move.w	d1,d0
	bra.s	.y
.fx:	move.w	d2,d0
	sub.w	#160-8,d0
	bpl.s	.x0
	moveq	#0,d0
.x0:	sub.w	#320,d1
	cmp.w	d1,d0
	ble.s	.y
	move.w	d1,d0
.y:	; y: the HUD covers the bottom ~56 px, so the play area centre
	; is y = TD_VC (leader figure centred there; small maps centred in
	; the top 2*TD_VC lines)
	move.w	TD_H,d1
	lsl.w	#4,d1
	cmpi.w	#224,d1
	bgt.s	.fy
	sub.w	#2*TD_VC,d1
	asr.w	#1,d1
	bra.s	.out
.fy:	move.w	d1,d2			; d2 = map height px
	move.w	d3,d1
	sub.w	#TD_VC-8,d1
	bpl.s	.y0
	moveq	#0,d1
.y0:	sub.w	#224,d2
	cmp.w	d2,d1
	ble.s	.out
	move.w	d2,d1
.out:	movem.l	(a7)+,d2-d3
	rts

;=======================================================================
; td_sprites — write the list (figures 32x32, blobs 16x16) to sprite
; slots TD_SLOT0.., nearest first (larger y = in front), and link them
; in at the head of the game's chain: sprite 0 (the game's dummy head)
; -> ours -> the game's first sprite. menu_format rewrites sprite 0
; every main-loop pass; td_menufmt re-links right after it.
;=======================================================================
	endif
td_sprites:
	movem.l	d2-d7/a2-a5,-(a7)
	ifd	SIZE2M
	bsr.w	td_gcov			; the game's boxes: figures stay off
	endif
	ifnd	SIZE8M			; (8 MB+: tp_sat links them)
	move.w	SPRBASE,d0		; sprite 0's link: the game's first
	addq.w	#2,d0			; sprite, unless it points at us
	bsr.w	td_vread
	move.w	d0,d5			; sprite 0 word 1
	andi.w	#$7F,d0
	cmpi.w	#TD_SLOT0,d0
	bcc.s	.ours
	move.w	d0,TD_GHEAD
	endif
.ours:	tst.w	TD_ISO			; iso: screen x + depth key
	beq.s	.srt
	bsr.w	ti_spr_xform
.srt:	; insertion sort, y descending (8-byte entries)
	move.w	TD_NB,d7
	moveq	#1,d6
.so:	cmp.w	d7,d6
	bcc.s	.sorted
	move.w	d6,d4
.si:	move.w	d4,d0
	lsl.w	#3,d0
	lea	TD_LIST,a2
	adda.w	d0,a2			; entry i
	move.w	2(a2),d0
	cmp.w	-8+2(a2),d0
	ble.s	.sn
	move.l	(a2),d0			; swap with entry i-1
	move.l	-8(a2),(a2)
	move.l	d0,-8(a2)
	move.l	4(a2),d0
	move.l	-8+4(a2),4(a2)
	move.l	d0,-8+4(a2)
	subq.w	#1,d4
	bne.s	.si
.sn:	addq.w	#1,d6
	bra.s	.so
.sorted:
	moveq	#0,d6			; sprites written
	tst.w	TD_BOX			; HUD box backdrop first (on top)
	beq.s	.nobox
	moveq	#0,d2
.bx:	bsr.w	.at
	move.w	#184+128,(a4)		; rows 23-25
	adda.w	a5,a4
	move.w	d6,d0
	add.w	#TD_SLOT0+1+$0E00,d0	; 32x24, link to the next
	move.w	d0,(a4)
	adda.w	a5,a4
	move.w	TD_BASE,d0
	add.w	#TD_BOXT+$2000,d0	; palette 1, low priority
	move.w	d0,(a4)
	adda.w	a5,a4
	move.w	d2,d0
	lsl.w	#5,d0
	add.w	#172+128,d0		; columns 22-29 (4 px margin)
	move.w	d0,(a4)
	movea.w	#$0E00,a0
	addq.w	#1,d6
	addq.w	#1,d2
	cmpi.w	#2,d2
	bcs.s	.bx
.nobox:	lea	TD_LIST,a2
	tst.w	TD_ISO
	bne.w	.icond
	lea	TD_LIST,a2		; straight flat: no shear, no lift
	bra.w	.cond
.spr:	move.w	(a2)+,d2		; px
	move.w	(a2)+,d3		; py
	move.w	(a2)+,d4		; tile word
	move.w	(a2)+,d1		; kind
	andi.w	#$FF,d1		; flat: figure feet on its cell
	sub.w	TD_CAMX,d2
	sub.w	TD_CAMY,d3
	cmp.w	TD_YMAX,d3		; below the HUD band
	bge.w	.cond
	move.w	#$0500,a3		; 16x16
	tst.w	d1
	beq.s	.k0
	subq.w	#8,d2			; 32x32 figure, feet on the cell
	sub.w	#16,d3
	move.w	#$0F00,a3
.k0:	cmpi.w	#-32,d2
	ble.s	.cond
	cmpi.w	#320,d2
	bge.s	.cond
	cmpi.w	#-32,d3
	ble.s	.cond
	cmpi.w	#224,d3
	bge.s	.cond
	move.w	d3,d0			; above the HUD band: priority, so raised
	add.w	#16,d0			; (priority) cells never hide it; in the
	cmpa.w	#$0500,a3		; band: low, under the HUD
	beq.s	.pb
	add.w	#16,d0
.pb:	cmpi.w	#TD_BANDL+8,d0
	bgt.s	.pw
	ori.w	#$8000,d4
.pw:
.put:
	ifd	SIZE2M
	bsr.w	td_wcov			; under a game box: left out
	bne.w	.cond
	endif
	bsr.w	.at			; slot TD_SLOT0+d6
	add.w	#128,d3
	move.w	d3,(a4)			; Y
	adda.w	a5,a4
	move.w	d6,d0			; size | link -> next slot (last fixed below)
	add.w	#TD_SLOT0+1,d0
	add.w	a3,d0
	move.w	d0,(a4)
	adda.w	a5,a4
	move.w	d4,(a4)			; tile, pal 0
	adda.w	a5,a4
	add.w	#128,d2
	move.w	d2,(a4)			; X
	movea.w	a3,a0			; size of the last sprite written
	addq.w	#1,d6
.cond:	tst.w	TD_ISO
	bne.s	.icond
	dbra	d7,.spr
	bra.s	.endl
.ispr:	move.w	(a2)+,d2		; iso entry: screen x ($8000 = culled),
	move.w	(a2)+,d3		; depth y (global), tile, lift << 8 | kind
	move.w	(a2)+,d4
	move.w	(a2)+,d1
	cmpi.w	#$8000,d2
	beq.s	.icond
	move.w	d1,d0
	lsr.w	#8,d0
	sub.w	d0,d3			; top = depth y - 8 - lift - camera
	subq.w	#8,d3
	sub.w	TD_IGY,d3
	movea.w	#$0F00,a3		; 32x32
	tst.b	d1
	bne.s	.ik
	addq.w	#8,d2			; blob: 16x16 in the middle
	addq.w	#8,d3
	movea.w	#$0500,a3
.ik:
	ifd	SIZE2M
	cmpi.b	#2,d1			; occlusion overlay: only wholly inside
	bne.s	.ik2			; the hole (it is terrain)
	bsr.w	ti_ohole
	bne.s	.icond
.ik2:
	endif
	cmpi.w	#-32,d2
	ble.s	.icond
	cmpi.w	#320,d2
	bge.s	.icond
	cmpi.w	#-32,d3
	ble.s	.icond
	cmpi.w	#224,d3
	blt.w	.put
.icond:	dbra	d7,.ispr
.endl:
	ifd	SIZE8M			; in TP: staged (ta_iframe) or written now
	bsr.w	tb_q
	bne.s	.dir
	move.w	d6,TP_N
	tst.w	TP_ON
	beq.s	.now
	bset	#0,TP_PF+1
	cmpi.w	#3,TA_OVPEND		; the overlay's new tiles: up with
	bne.s	.lkd			; these sprites (tp_flush)
	move.w	#2,TA_OVPEND
	bra.s	.lkd
.now:	bsr.w	tp_sat
	bra.s	.ovw
.dir:	move.w	a0,d0			; written: link them
	move.w	d6,d1
	bsr.w	tp_lnk
.ovw:	cmpi.w	#2,TA_OVPEND		; (and the overlay's new tiles)
	bcs.s	.lkd
	bsr.w	ta_ovw
	bra.s	.lkd
	endif
	move.w	TD_GHEAD,d2
	tst.w	d6
	beq.s	.none
	moveq	#TD_SLOT0-1,d0		; last sprite -> game's first sprite
	add.w	d6,d0
	lsl.w	#3,d0
	add.w	SPRBASE,d0
	addq.w	#2,d0
	bsr.w	td_vwrite
	move.w	a0,d0			; its size
	or.w	d2,d0
	move.w	d0,VDP_DATA
	ifd	SIZE2M
	move.w	a0,d0			; (for tq_s0)
	andi.w	#$FF00,d0
	add.w	d6,d0
	addi.w	#TD_SLOT0-1,d0
	move.w	d0,TD_STAIL
	endif
	moveq	#TD_SLOT0,d2		; sprite 0 -> first of ours
	bra.s	.lk
.none:	clr.w	TD_STAIL
.lk:	andi.w	#$FF80,d5
	or.w	d2,d5
	move.w	SPRBASE,d0
	addq.w	#2,d0
	bsr.w	td_vwrite
	move.w	d5,VDP_DATA
.lkd:
	ifd	SIZE8M
	tst.w	TB_NOG			; (pre-drawn view: after the queue)
	bne.s	.ng
	endif
	bsr.s	td_gsp
.ng:
	movem.l	(a7)+,d2-d7/a2-a5
	rts
.at:	suba.l	a5,a5			; a4 = slot TD_SLOT0+d6: the VDP data
	ifd	SIZE8M			; port (a5 = 0) or, the queue's RAM ours,
	bsr.w	tb_q			; its 8 bytes in TP_SAT (a5 = 2: the
	bne.s	.av			; word step)
	move.w	d6,d0
	lsl.w	#3,d0
	lea	TP_SAT,a4
	adda.w	d0,a4
	addq.w	#2,a5
	rts
.av:
	endif
	moveq	#TD_SLOT0,d0		; VRAM address of slot TD_SLOT0+d6
	add.w	d6,d0
	lsl.w	#3,d0
	add.w	SPRBASE,d0
	bsr.w	td_vwrite
	lea	VDP_DATA,a4
	rts

;=======================================================================
; td_gsp — the game's own sprites above the HUD band (pad icon) are low
; priority: give them the priority bit while no menu / upper text is up
; (raised map cells would hide them, height-0 cells would shadow them);
; otherwise put back the words we changed (only if still ours).
;=======================================================================
td_gsp:
	movem.l	d2-d5/a2,-(a7)
	lea	TD_GSP,a2
	tst.w	TD_GSPON
	bne.s	.on
	moveq	#80-1,d5
	moveq	#0,d4
.rv:	move.w	(a2),d3
	beq.s	.rn
	clr.w	(a2)
	move.w	d4,d0
	lsl.w	#3,d0
	add.w	SPRBASE,d0
	addq.w	#4,d0
	move.w	d0,d2
	bsr.w	td_vread
	cmp.w	d3,d0
	bne.s	.rn
	move.w	d2,d0
	bsr.w	td_vwrite
	andi.w	#$7FFF,d3
	move.w	d3,VDP_DATA
.rn:	addq.l	#2,a2
	addq.w	#1,d4
	dbra	d5,.rv
	bra.s	.out
.on:	move.w	TD_GHEAD,d4		; walk the game's chain
	moveq	#80-1,d5
.w:	andi.w	#$7F,d4
	beq.s	.out
	cmpi.w	#TD_SLOT0,d4
	bcc.s	.out
	move.w	d4,d0
	lsl.w	#3,d0
	add.w	SPRBASE,d0
	move.w	d0,d2			; entry address
	bsr.s	td_vread		; y + 128
	move.w	d0,d3
	move.w	d2,d0
	addq.w	#2,d0
	bsr.s	td_vread		; size | link
	move.w	d0,-(a7)
	lsr.w	#8,d0			; height in cells - 1
	andi.w	#3,d0
	addq.w	#1,d0
	lsl.w	#3,d0
	add.w	d0,d3			; bottom + 128
	cmpi.w	#TD_BANDL+128,d3
	bgt.s	.nx
	move.w	d2,d0
	addq.w	#4,d0
	bsr.s	td_vread		; tile word
	tst.w	d0
	bmi.s	.nx
	ori.w	#$8000,d0
	move.w	d0,d3
	move.w	d4,d1
	add.w	d1,d1
	move.w	d3,(a2,d1.w)
	move.w	d2,d0
	addq.w	#4,d0
	bsr.s	td_vwrite
	move.w	d3,VDP_DATA
.nx:	move.w	(a7)+,d4
	dbra	d5,.w
.out:	movem.l	(a7)+,d2-d5/a2
	rts

;=======================================================================
; VRAM address helpers. d0.w = address ($0000-$FFFF).
; Command long = (addr & $3FFF | CD1-0 << 14) << 16 | addr >> 14.
;=======================================================================
td_vwrite:
	bsr.s	td_vcmd
	ori.l	#$40000000,d0
	move.l	d0,VDP_CTRL
	rts

td_vread:				; -> d0.w = VRAM word
	bsr.s	td_vcmd			; (masked: an interrupt between command
	move.w	sr,-(a7)		; and read leaves the port in write
	ori.w	#$0700,sr		; mode; BlastEm freezes on that read)
	move.l	d0,VDP_CTRL
	move.w	VDP_DATA,d0
	move.w	(a7)+,sr
	rts

td_vcmd:
	andi.l	#$FFFF,d0
	lsl.l	#2,d0			; bits 14-15 -> 16-17
	lsr.w	#2,d0			; low word back to addr & $3FFF
	swap	d0
	rts

;=======================================================================
; td_anim — water shimmer: every 32 frames swap colours 2 and 4 (mid and
; light blue) inside the water map tiles: read and remap 20 quadrant tiles
; per frame into a RAM buffer, then write all 80 in one frame (no
; half-swapped water). Every cell showing water animates; no name-table writes.
;=======================================================================
TD_NWT		equ 20
TD_WPER		equ 32		; frames per shimmer step
TD_WBUF		equ $FF4BC0	; 2,560 B: unused rows 10-12 of the room bitmap
TD_SWAPT	equ DECBUF+13*1152	; 256 B shimmer swap table (built at load;
TD_DBLT		equ TD_SWAPT+256	; free rows of the decode buffer in
					; top-down) + 512 B pixel-double table
TD_CC		equ DECBUF+16*1152	; 2 KB cell cache: (y&31)*64 + (x&31)*2
td_anim:
	movem.l	d2-d5/a2-a3,-(a7)
	move.w	TD_ANIMI,d2
	bmi.w	.flip			; all read: write them in one frame
	bne.s	.run
	move.w	FRAME,d0
	sub.w	TD_ANIMFR,d0
	cmpi.w	#TD_WPER,d0
	bcs.w	.out
	move.w	FRAME,TD_ANIMFR
	moveq	#TD_NWT*4,d2
.run:	lea	TD_SWAPT,a3
	moveq	#20-1,d4
.t:	moveq	#TD_NWT*4,d3
	sub.w	d2,d3			; quadrant index
	move.w	d3,d0
	lsl.w	#5,d0
	lea	TD_WBUF,a2
	adda.w	d0,a2			; its slot in the buffer
	move.w	d3,d0
	lsr.w	#2,d0
	lea	td_wtl(pc),a0
	moveq	#0,d1
	move.b	(a0,d0.w),d1
	lsl.w	#2,d1
	andi.w	#3,d3
	add.w	d3,d1
	add.w	TD_BASE,d1
	lsl.w	#5,d1
	move.w	d1,d0			; tile's VRAM address
	bsr.s	td_vcmd
	move.w	sr,-(a7)
	ori.w	#$0700,sr
	move.l	d0,VDP_CTRL
	moveq	#16-1,d1
.rd:	move.w	VDP_DATA,d0
	moveq	#0,d5
	move.b	d0,d5
	move.b	(a3,d5.w),d0
	ror.w	#8,d0
	move.b	d0,d5
	move.b	(a3,d5.w),d0
	ror.w	#8,d0
	move.w	d0,(a2)+
	dbra	d1,.rd
	move.w	(a7)+,sr
	subq.w	#1,d2
	dbeq	d4,.t
	tst.w	d2
	bne.s	.out
	moveq	#-1,d2			; next frame: write
	bra.s	.out
.flip:	lea	TD_WBUF,a2		; 20 map tiles x 4 quadrants, 128 bytes each
	lea	td_wtl(pc),a3
	moveq	#TD_NWT-1,d4
.mt:	moveq	#0,d0
	move.b	(a3)+,d0
	lsl.w	#2,d0
	add.w	TD_BASE,d0
	lsl.w	#5,d0
	bsr.w	td_vwrite
	moveq	#32-1,d1
.w:	move.l	(a2)+,VDP_DATA
	dbra	d1,.w
	dbra	d4,.mt
	moveq	#0,d2
.out:	move.w	d2,TD_ANIMI
	movem.l	(a7)+,d2-d5/a2-a3
	rts

;=======================================================================
; td_stream — bring the ring buffer up to the camera.
;=======================================================================
	ifnd	ISOONLY
td_stream:
	movem.l	d2-d7,-(a7)
	move.w	TD_CAMX,d4
	asr.w	#4,d4			; wanted cx0
	move.w	TD_CAMY,d5
	asr.w	#4,d5			; wanted cy0
	move.w	d4,d0
	sub.w	TD_CX0,d0
	bpl.s	.a1
	neg.w	d0
.a1:	cmpi.w	#3,d0
	bgt.w	.all
	move.w	d5,d0
	sub.w	TD_CY0,d0
	bpl.s	.a2
	neg.w	d0
.a2:	cmpi.w	#3,d0
	bgt.s	.all
.xr:	cmp.w	TD_CX0,d4
	ble.s	.xl
	addq.w	#1,TD_CX0
	move.w	TD_CX0,d6
	add.w	#20+TD_SHR,d6
	bsr.w	td_draw_col
	bra.s	.xr
.xl:	cmp.w	TD_CX0,d4
	bge.s	.yd
	subq.w	#1,TD_CX0
	move.w	TD_CX0,d6
	subq.w	#TD_SHL,d6
	bsr.w	td_draw_col
	bra.s	.xl
.yd:	cmp.w	TD_CY0,d5
	ble.s	.yu
	addq.w	#1,TD_CY0
	move.w	TD_CY0,d7
	add.w	#TD_NROW+3,d7		; the cell cache's new south row
	bsr.w	td_ccrow
	subq.w	#4,d7			; the ring's new south row
	bsr.s	td_draw_row
	bra.s	.yd
.yu:	cmp.w	TD_CY0,d5
	bge.s	.out
	subq.w	#1,TD_CY0
	move.w	TD_CY0,d7
	bsr.w	td_ccrow
	bsr.s	td_draw_row
	bra.s	.yu
.all:	move.w	d4,TD_CX0
	move.w	d5,TD_CY0
	bsr.s	td_draw_all
.out:	movem.l	(a7)+,d2-d7
	rts

;=======================================================================
; Cell drawing with height (#297, Q14 revised: raised). Cell y of height
; h (cell bits 13-15) covers world tile rows 2y-h .. 2y+1: its top (the
; cell's 16x16 block) lifted h tile rows, then h rows of south face (the
; block's rows upside down, shadowed: no priority bit). A tile row shows
; the southmost cell covering it (painter order), so each plane tile is
; resolved from the cell cache TD_CC: the ring's rows cy0..cy0+15 plus
; the 4 rows south of it whose tops can reach up into the ring. A new
; ring row or column redraws only its own tiles; the rest stays valid.
; d6 = cell x, d7 = cell y, d4 = world tile row (kept across game calls:
; the game's C code saves d4-d7/a3-a4 when it uses them).
;=======================================================================
td_draw_all:
	movem.l	d4-d7,-(a7)
	move.w	TD_CX0,d6
	subq.w	#TD_SHL,d6
	moveq	#21+TD_SHL+TD_SHR-1,d4
.c:	bsr.w	td_cccol
	addq.w	#1,d6
	dbra	d4,.c
	move.w	TD_CY0,d7
	moveq	#TD_NROW-1,d4
.r:	bsr.s	td_draw_row
	addq.w	#1,d7
	dbra	d4,.r
	movem.l	(a7)+,d4-d7
	rts

td_draw_row:				; tile rows 2y, 2y+1 of cell row d7
	movem.l	d4-d6,-(a7)
	move.w	d7,d4
	add.w	d4,d4
	bsr.s	td_trow
	addq.w	#1,d4
	bsr.s	td_trow
	movem.l	(a7)+,d4-d6
	rts
td_trow:	; tile row d4, columns cx0-TD_SHL..cx0+20+TD_SHR (uses d5-d6)
	move.w	TD_CX0,d6
	subq.w	#TD_SHL,d6
	moveq	#21+TD_SHL+TD_SHR-1,d5
.c:	bsr.w	td_tput
	addq.w	#1,d6
	dbra	d5,.c
	rts

td_draw_col:				; column d6: cache, then its 32 tile rows
	movem.l	d4-d5,-(a7)
	bsr.s	td_cccol
	move.w	TD_CY0,d4
	add.w	d4,d4
	moveq	#2*TD_NROW-1,d5
.c:	bsr.w	td_tput
	addq.w	#1,d4
	dbra	d5,.c
	movem.l	(a7)+,d4-d5
	rts

td_ccrow:				; cache cell row d7 (the ring's columns)
	movem.l	d5-d6,-(a7)
	move.w	TD_CX0,d6
	subq.w	#TD_SHL,d6
	moveq	#21+TD_SHL+TD_SHR-1,d5
.c:	bsr.s	td_ccget
	addq.w	#1,d6
	dbra	d5,.c
	movem.l	(a7)+,d5-d6
	rts

td_cccol:				; cache column d6, rows cy0..cy0+TD_NROW+3
	movem.l	d5/d7,-(a7)
	move.w	TD_CY0,d7
	moveq	#TD_NROW+4-1,d5
.c:	bsr.s	td_ccget
	addq.w	#1,d7
	dbra	d5,.c
	movem.l	(a7)+,d5/d7
	rts

td_ccget:				; cache (d6, d7) <- cell word, 0 off the map
	moveq	#0,d0
	bsr.s	td_inmap
	bne.s	.put
	move.w	d7,-(a7)
	move.w	d6,-(a7)
	jsr	(CELLREAD).l
	addq.w	#4,a7
	movea.l	d0,a0
	move.w	(a0),d0
.put:	bsr.s	td_ccadr
	move.w	d0,(a0)
	rts

td_inmap:				; Z set if (d6, d7) is on the map
	tst.w	d6
	bmi.s	.no
	cmp.w	TD_W,d6
	bge.s	.no
	tst.w	d7
	bmi.s	.no
	cmp.w	TD_H,d7
	bge.s	.no
	cmp.w	d6,d6
	rts
.no:	andi	#$FB,ccr
	rts

	endif
td_ccadr:				; (d6, d7) -> a0 = its cache word (uses d1)
	move.w	d7,d1
	andi.w	#31,d1
	lsl.w	#6,d1
	lea	TD_CC,a0
	adda.w	d1,a0
	move.w	d6,d1
	andi.w	#31,d1
	add.w	d1,d1
	adda.w	d1,a0
	rts
	ifnd	ISOONLY

td_tput:				; plane tiles of cell column d6, tile row d4
	movem.l	d2-d3/d7,-(a7)
	move.w	d4,d7
	asr.w	#1,d7			; flat: the row's own cell only,
	bsr.s	td_inmap		; no raised top, no south face
	bne.s	.void
	bsr.s	td_ccadr
	move.w	(a0),d2			; cell word
	move.w	d4,d3
	andi.w	#1,d3			; even tile row top, odd bottom
	move.w	d3,-(a7)
	bsr.w	td_cellq		; d0 = TL:TR, d1 = BL:BR
	move.w	(a7)+,d3
	subq.w	#1,d3
	bmi.s	.top
	beq.s	.bot
.void:	move.w	TD_BASE,d0		; off the map: parchment void
	add.w	#256+$2000,d0		; (palette 1, never shadowed)
	move.w	d0,d1
	swap	d0
	move.w	d1,d0
	moveq	#1,d2
	bra.s	.put
.bot:	move.l	d1,d0
.top:	moveq	#1,d2			; top: not shadowed
.put:	; flat straight: plane words low priority always, like the
	; improved picture. Priority terrain covered low priority menu
	; cursor bars and scroll background sprites.
	move.w	d4,d3
	andi.w	#31,d3			; r
.ad:	lsl.w	#7,d3			; VRAM (r * 64 + (2x & 63)) * 2
	move.w	d6,d2
	add.w	d2,d2
	andi.w	#63,d2
	add.w	d2,d2
	add.w	d2,d3
	moveq	#0,d2
	move.w	d3,d2
	swap	d2
	ori.l	#$40000000,d2
	move.w	sr,-(a7)		; no VBlank update between address
	ori.w	#$0700,sr		; and data
	move.l	d2,VDP_CTRL
	move.l	d0,VDP_DATA
	move.w	(a7)+,sr
	movem.l	(a7)+,d2-d3/d7
	rts

td_cellq:	; d2 = cell word -> d0 = TL:TR, d1 = BL:BR (uses d2-d3, a0)
	move.w	d2,d0
	andi.w	#$1FF,d0
	add.w	d0,d0
	lea	DESC,a0
	move.w	(a0,d0.w),d1		; descriptor
	btst	#12,d2
	bne.s	.hi
	move.w	d1,d3			; low variant
	lsr.w	#2,d3
	andi.w	#63,d3
	move.w	d1,d2
	andi.w	#3,d2			; flips: bit0 H, bit1 V
	bra.s	.mk
.hi:	move.w	d1,d3			; high variant
	lsr.w	#8,d3
	lsr.w	#2,d3
	andi.w	#63,d3
	move.w	d1,d2
	lsr.w	#8,d2
	andi.w	#3,d2
.mk:	lsl.w	#2,d3
	add.w	TD_BASE,d3		; quadrant-0 tile
	move.w	d2,d1
	lsl.w	#8,d1
	lsl.w	#3,d1			; flips -> $0800 / $1000
	or.w	d1,d3
	; quadrant at screen position p is tile p XOR flips
	move.w	d2,d0
	add.w	d3,d0
	swap	d0			; TL
	move.w	d2,d1
	eori.w	#1,d1
	add.w	d3,d1
	move.w	d1,d0			; TR
	move.w	d2,d1
	eori.w	#2,d1
	add.w	d3,d1
	swap	d1			; BL
	eori.w	#3,d2
	add.w	d3,d2
	move.w	d2,d1			; BR
	rts

;=======================================================================
; td_plane_check -> d0 != 0 if the plane was overwritten (three cells of
; the visible area must hold one of our tiles).
;=======================================================================
	endif
td_plane_check:
	tst.w	TD_ISO
	bne.w	td_iso_pcheck
	movem.l	d2-d3,-(a7)
	moveq	#0,d2
	moveq	#0,d3
	bsr.s	.one
	moveq	#10,d2
	moveq	#7,d3
	bsr.s	.one
	moveq	#20,d2
	moveq	#14,d3
	bsr.s	.one
	moveq	#0,d0
	bra.s	.out
.bad:	addq.w	#4,a7			; drop .one's return
	moveq	#1,d0
.out:	movem.l	(a7)+,d2-d3
	rts
.one:	add.w	TD_CY0,d3
	add.w	d3,d3
	andi.w	#31,d3
	lsl.w	#7,d3
	add.w	TD_CX0,d2
	add.w	d2,d2
	andi.w	#63,d2
	add.w	d2,d2
	add.w	d3,d2
	move.w	d2,d0
	bsr.w	td_vread
	andi.w	#$7FF,d0
	sub.w	TD_BASE,d0
	cmpi.w	#257,d0			; unsigned: 0..256 are ours
	bcc.s	.bad
	rts

;=======================================================================
; td_winfix — backstop for td_vdw: point every window cell that shows a
; room-bitmap tile at the transparent font blank.
;=======================================================================
td_winfix:
	movem.l	d2-d7/a2,-(a7)
	moveq	#0,d2			; found: bit 0 upper text, 1 message,
	moveq	#0,d6			; 2 HUD box (committed at the end, so
					; updates during the scan see the last
					; tick's state); d6 = row
.row:	bsr.w	td_poll_vb		; a scan takes ~1 frame: keep updating
	bsr.w	ta_barrow		; (the pre-drawn view's bars: ta_bar's)
	beq.w	.nr
	move.w	d6,d0			; read the 40 visible words of row d6
	lsl.w	#7,d0
	add.w	#$1000,d0
	move.w	d0,d5			; row address
	andi.l	#$3FFF,d0
	swap	d0
	move.w	sr,-(a7)
	move.w	#$2700,sr
	move.l	d0,VDP_CTRL
	lea	TD_WROW,a2
	moveq	#20-1,d1
.rd:	move.l	VDP_DATA,(a2)+		; (two words a read)
	dbra	d1,.rd
	move.w	(a7)+,sr
	lea	TD_WROW,a2
	moveq	#0,d4			; column 0..39
	move.w	FONTBLK,d3		; the word most cells hold: nothing to do
	ifd	SIZE8M
	cmpi.w	#$5A71,TA_ON		; (pre-drawn: the shadow mode is off, a
	beq.s	.cl			; priority makes no difference, and
	endif				; td_iso_winfix puts the plain blank: the
	cmpi.w	#TD_WBROW,d6		; two scans undid each other, ~250 cells
	bcs.s	.cl			; a scan)
	ori.w	#$8000,d3
.cl:	move.w	d3,d7			; (two of them at once: most cells)
	swap	d7
	move.w	d3,d7
.col:	cmpi.w	#39,d4
	bcc.s	.c1
	cmp.l	(a2),d7
	bne.s	.c1
	addq.l	#4,a2
	addq.w	#1,d4
	bra.w	.nx
.c1:	move.w	(a2)+,d0
	cmp.w	d3,d0
	beq.w	.nx
	move.w	d0,d1
	sub.w	FONTBLK,d1
	andi.w	#$7FF,d1		; a blank, any attributes
	bne.s	.nb
	cmpi.w	#TD_WBROW,d6		; HUD band: blanks with priority, so
	bcs.w	.nx			; the map under them is not shadowed
	tst.w	d0
	bmi.w	.nx
	move.w	d3,d1
	bra.s	.fix
.nb:	move.w	d0,d1
	andi.w	#$F800,d1		; no palette / priority / flips
	bne.s	.txt
	sub.w	BANKBASE,d0
	cmpi.w	#828,d0
	bcc.s	.txt
	move.w	d3,d1			; a room-bitmap word: blank it
.fix:
	move.w	d4,d0
	add.w	d0,d0
	add.w	d5,d0
	move.w	sr,-(a7)		; (a VBlank update between the address
	move.w	#$2700,sr		; and the word put it on the font blank's
	bsr.w	td_vwrite		; first row: the screen-wide dots, #307)
	move.w	d1,VDP_DATA
	move.w	(a7)+,sr
	bra.s	.nx
.txt:	cmpi.w	#TD_BROW,d6		; text above the HUD rows
	bcc.s	.band
	bset	#0,d2
	bra.s	.nx
.band:	cmpi.w	#26,d6			; below the HUD rows: a message
	bcc.s	.msg
	move.w	d4,d0			; screen column
	cmpi.w	#32,d0			; portrait
	bcs.s	.b1
	cmpi.w	#37,d0
	bls.s	.nx
.b1:	cmpi.w	#23,d6			; HUD box (rows 23-25, cols 22-29)
	bcs.s	.b2
	cmpi.w	#22,d0
	bcs.s	.b2
	cmpi.w	#29,d0
	bhi.s	.b2
	bset	#2,d2
	bra.s	.nx
.b2:	move.w	d6,d1			; the game's own HUD place for this row
	sub.w	#TD_BROW,d1
	add.w	d1,d1
	lea	td_hsrc(pc),a0
	adda.w	d1,a0
	cmp.b	(a0)+,d0
	bcs.s	.msg
	cmp.b	(a0),d0
	bls.s	.nx
.msg:	bset	#1,d2
.nx:	addq.w	#1,d4
	cmpi.w	#40,d4
	bcs.w	.col
.nr:	addq.w	#1,d6
	cmpi.w	#28,d6
	bcs.w	.row
	moveq	#0,d0
	btst	#0,d2
	sne	d0
	move.w	d0,TD_UPTXT
	btst	#1,d2
	sne	d0
	move.w	d0,TD_MSG
	btst	#2,d2
	sne	d0
	move.w	d0,TD_HASBOX
	movem.l	(a7)+,d2-d7/a2
	rts

td_hsrc:	; columns of the game's HUD words, rows 20-25 (lo, hi)
	dc.b	6,9, 7,13, 10,13, 11,16, 14,16, 15,18

; td_hidehud — entering straight top-down: blank the compact HUD box
; cells (only with no message up, dialogue may own those cells) and
; sweep compass pad cluster sprites 59-62 off screen. Game redraw
; restores them in other modes, chain order stays intact.
td_hidehud:
	movem.l	d0-d2,-(a7)
	clr.w	TD_HASBOX
	clr.w	TD_BOX
	tst.w	TD_MSG
	bne.s	.spr
	tst.w	$FF00AC			; menu may own box cells
	bne.s	.spr
	moveq	#23,d1
.hb:	move.w	d1,d0
	lsl.w	#7,d0
	add.w	#$1000+22*2,d0
	bsr.w	td_vwrite
	moveq	#8-1,d0
.hc:	move.w	FONTBLK,VDP_DATA
	dbra	d0,.hc
	addq.w	#1,d1
	cmpi.w	#26,d1
	bcs.s	.hb
.spr:	cmpi.w	#$2400,SPRBASE
	bne.s	.out
	moveq	#55,d1
.sl:	move.w	d1,d0
	lsl.w	#3,d0
	add.w	SPRBASE,d0
	move.w	sr,-(a7)
	ori.w	#$0700,sr
	bsr.w	td_vwrite
	move.w	#0,VDP_DATA		; clr would read the port and freeze
	move.w	(a7)+,sr
	addq.w	#1,d1
	cmpi.w	#63,d1
	bcs.s	.sl
	moveq	#67,d1			; direction compass piece
	bra.s	.sl2
.sl2:	move.w	d1,d0
	lsl.w	#3,d0
	add.w	SPRBASE,d0
	move.w	sr,-(a7)
	ori.w	#$0700,sr
	bsr.w	td_vwrite
	move.w	#0,VDP_DATA
	move.w	(a7)+,sr
.out:	movem.l	(a7)+,d0-d2
	rts

;=======================================================================
; td_hud — once per tick: move the HUD words the game (re)drew into the
; box left of the portrait and blank them where the game put them.
; Labels GOLD / TIME are dropped ($ and AM/PM say it). Not while a
; message is in the HUD rows (its words would be mistaken for HUD).
;=======================================================================
td_hud:
	tst.w	TD_MSGF			; dialogue drawing: its cells are
	bne.w	.out			; not HUD words to blank
	tst.w	TD_MSG
	bne.w	.out
	clr.w	TD_HASBOX		; straight: no time/gold/food/water box
	clr.w	TD_BOX
	ifd	SIZE8M
	bsr.w	cm_hold
	bne.w	.out
	endif
	ifd	SIZE8M
	move.w	#1,TD_SCVK		; (TD_ROW is TD_SCOV: built again)
	endif
	movem.l	d2-d7/a2-a3,-(a7)
	lea	td_hseg(pc),a3
.seg:	moveq	#0,d2
	move.b	(a3)+,d2		; source row (0 = end)
	beq.w	.done
	moveq	#0,d3
	move.b	(a3)+,d3		; source column
	moveq	#0,d4
	move.b	(a3)+,d4		; length
	moveq	#0,d5
	move.b	(a3)+,d5		; dest row (0 = blank only)
	moveq	#0,d6
	move.b	(a3)+,d6		; dest column
	addq.w	#1,a3
	bsr.w	.addr
	move.w	d0,d7			; source address
	bsr.w	td_vcmd
	move.w	sr,-(a7)
	ori.w	#$0700,sr
	move.l	d0,VDP_CTRL
	lea	TD_ROW,a2
	move.w	d4,d0
	subq.w	#1,d0
.rd:	move.w	VDP_DATA,(a2)+
	dbra	d0,.rd
	move.w	(a7)+,sr
	lea	TD_ROW,a2		; anything there?
	move.w	d4,d0
	subq.w	#1,d0
.ck:	move.w	(a2)+,d1
	sub.w	FONTBLK,d1
	andi.w	#$7FF,d1
	bne.s	.mv
	dbra	d0,.ck
	bra.s	.seg
.mv:	bra.s	.blank			; straight: blank source, never copy to box
	tst.w	d5
	beq.s	.blank
	move.w	d5,d2			; copy into the box
	move.w	d6,d3
	bsr.s	.addr
	bsr.w	td_vwrite
	lea	TD_ROW,a2
	move.w	d4,d0
	subq.w	#1,d0
.wr:	move.w	(a2)+,VDP_DATA
	dbra	d0,.wr
	move.w	#1,TD_HASBOX
.blank:	move.w	d7,d0			; blank the source (band blank:
	bsr.w	td_vwrite		; priority, not shadowed)
	move.w	FONTBLK,d1
	ori.w	#$8000,d1
	move.w	d4,d0
	subq.w	#1,d0
.bl:	move.w	d1,VDP_DATA
	dbra	d0,.bl
	bra.w	.seg
.done:	movem.l	(a7)+,d2-d7/a2-a3
.out:	rts
.addr:	move.w	d2,d0			; d0 = $1000 + row*128 + col*2
	lsl.w	#7,d0
	move.w	d3,d1
	add.w	d1,d1
	add.w	d1,d0
	add.w	#$1000,d0
	rts

td_hseg:	; src row, src col, len, dest row (0 = blank only), dest col, pad
	dc.b	21,7,7, 23,22,0		; gold
	dc.b	23,11,6, 24,22,0	; time
	dc.b	24,14,3, 25,22,0	; F/W
	dc.b	25,15,4, 25,25,0	; food / water bars
	dc.b	20,6,4, 0,0,0		; GOLD
	dc.b	22,10,4, 0,0,0		; TIME
	dc.b	0
	even

;=======================================================================
; Tiles. VRAM layout from TD_BASE: 256 map quadrant tiles (tile t ->
; t*4 + TL,TR,BL,BR), 1 void (solid), 4 blob variants x 4 (TL,BL,TR,BR).
;=======================================================================
	ifnd	ISOONLY
td_tiles_check:				; clears TD_TILES if overwritten
	tst.w	TD_TILES
	beq.s	.out
	move.w	TD_BASE,d0		; row 4 of blob tile 0 (TL)
	add.w	#257,d0
	lsl.w	#5,d0
	add.w	#16,d0
	bsr.w	td_vread
	cmpi.w	#$0DDE,d0
	bne.s	.bad
	move.w	TD_BASE,d0		; a word inside map tile 128
	add.w	#128,d0
	lsl.w	#5,d0
	addq.w	#6,d0
	bsr.w	td_vread
	cmp.w	TD_MAPSENT,d0
	bne.s	.bad
	move.w	#(TD_GLY+15)*32,d0	; space glyph solid ground
	bsr.w	td_vread
	cmpi.w	#$DDDD,d0
	bne.s	.bad
	cmpi.w	#$38E,TD_BASE
	bne.s	.out
	move.w	#TD_BTAB+TD_BROW*128,d0	; band table, first band cell
	bsr.w	td_vread
	move.w	TD_BASE,d1
	add.w	#256+$2000,d1
	cmp.w	d1,d0
	beq.s	.out
.bad:	clr.w	TD_TILES
.out:	rts

td_tiles_load:
	movem.l	d2-d7/a2-a4,-(a7)
	move.w	#10,-(a7)		; map tileset record
	jsr	(MAPDECODE).l
	addq.w	#2,a7
	lea	TD_SWAPT,a0		; build the swap and pixel-double
	lea	TD_DBLT,a1		; tables: byte b = (hi, lo) ->
	lea	td_nsw(pc),a2		; nsw[hi] nsw[lo], word hi hi lo lo
	moveq	#0,d0
.tb:	move.w	d0,d1
	lsr.w	#4,d1
	move.b	(a2,d1.w),d2
	lsl.b	#4,d2
	move.w	d0,d3
	andi.w	#15,d3
	or.b	(a2,d3.w),d2
	move.b	d2,(a0)+
	move.w	d1,d2			; hi * $1100 + lo * $0011
	lsl.w	#4,d2
	or.w	d1,d2
	lsl.w	#8,d2
	move.w	d3,d1
	lsl.w	#4,d1
	or.w	d3,d1
	or.w	d1,d2
	move.w	d2,(a1)+
	addq.w	#1,d0
	cmpi.w	#256,d0
	bcs.s	.tb
	lea	DECBUF,a3		; 64 source tiles
	lea	DECBUF+$800,a4		; 256 scaled tiles
	lea	TD_DBLT,a2
	moveq	#64-1,d7
.tile:	moveq	#0,d6			; quadrant 0..3 (TL,TR,BL,BR)
.quad:	move.w	d6,d0			; source bytes: rows (q>>1)*4, cols (q&1)*2
	andi.w	#1,d0
	add.w	d0,d0
	move.w	d6,d1
	lsr.w	#1,d1
	lsl.w	#4,d1			; *4 rows *4 bytes
	add.w	d1,d0
	lea	(a3,d0.w),a0
	moveq	#4-1,d5
.row:	moveq	#0,d0
	move.b	(a0),d0
	add.w	d0,d0
	move.w	(a2,d0.w),d1
	swap	d1
	moveq	#0,d0
	move.b	1(a0),d0
	add.w	d0,d0
	move.w	(a2,d0.w),d1
	move.l	d1,(a4)+
	move.l	d1,(a4)+
	addq.w	#4,a0
	dbra	d5,.row
	addq.w	#1,d6
	cmpi.w	#4,d6
	bcs.s	.quad
	lea	32(a3),a3
	dbra	d7,.tile
	movea.l	a4,a0			; blank + blobs
	movea.w	#4,a1
	bsr.w	td_blobs
	; DMA (256 + 17) tiles to VRAM
	move.w	#(256*32+TD_NGFX)/2,-(a7)
	moveq	#0,d0
	move.w	TD_BASE,d0
	lsl.l	#5,d0
	move.l	d0,-(a7)
	pea	DECBUF+$800
	jsr	(DMAUP).l
	lea	10(a7),a7
	move.w	#$8F02,VDP_CTRL
	; sentinel: word 3 of map tile 128 as uploaded
	lea	DECBUF+$800+128*32+6,a0
	move.w	(a0),TD_MAPSENT
	cmpi.w	#$38E,TD_BASE		; static Plane B table: transparent
	bne.s	.nob			; above the band, parchment in it
	move.w	#TD_BTAB,d0
	bsr.w	td_vwrite
	move.w	#64*TD_BROW-1,d0
.bt:	move.w	FONTBLK,VDP_DATA
	dbra	d0,.bt
	move.w	TD_BASE,d1
	add.w	#256+$2000,d1
	move.w	#64*(32-TD_BROW)-1,d0
.bb:	move.w	d1,VDP_DATA
	dbra	d0,.bb
.nob:	move.w	TD_BASE,d0		; HUD box: 12 solid parchment tiles
	add.w	#TD_BOXT,d0
	lsl.w	#5,d0
	bsr.w	td_vwrite
	moveq	#12*8-1,d0
.bx:	move.l	#$CCCCCCCC,VDP_DATA
	dbra	d0,.bx
	move.w	#TD_GLY,d6
	bsr.w	ta_glyphs		; bottom bar glyphs, straight home
	move.w	#1,TD_TILES
	move.w	sr,-(a7)
	move.w	#$2700,sr
	bsr.w	ta_barbot		; bottom bar at once, no stale glyphs
	move.w	(a7)+,sr
	move.w	#TD_NFC,TD_NFCV
	lea	TD_FC,a0		; figure cache empty (key $FFFF)
	moveq	#TD_NFC-1,d0
.fc:	move.l	#$FFFF0000,(a0)+
	dbra	d0,.fc
	movem.l	(a7)+,d2-d7/a2-a4
	rts

;=======================================================================
; SMOOTH ISO VIEW (#252). The game's own isometric render, run only when
; the camera cell changes and with no figures in it, lands on a global
; 8-px grid (X table shifted so every render aligns), is cut into tiles
; that are deduplicated into a pool (hash table, ages by render), and
; is written to Plane B at global tile positions. The camera glides
; between cells by hardware scroll; figures are the top-down's cached
; images as sprites. A fixed parchment frame in the window hides the
; render's edges (the hole is the camera's cells within +-4).
;=======================================================================

; td_iso_off — leave iso: frame off, top-down reinstalls from scratch.
	endif
td_iso_off:
	bsr.w	td_iso_cancel
	move.w	#1,TD_UNFR
	bsr.w	td_iso_winfix
	clr.w	TD_UNFR
	clr.w	TD_ISO
	clr.w	TD_VALID
	clr.w	TD_TILES
	bra.w	td_unlay

; td_isync — td_sync's tail in iso (td_sync branches here).
td_isync:
	ifd	SIZE8M
	bsr.w	ta_sync
	cmpi.w	#$5A71,TA_ON
	beq.w	ti_rts
	endif
	bsr.w	td_iso_check
	tst.w	TD_TILES
	bne.s	.tok
	bsr.w	td_iso_load
.tok:	tst.w	TD_VALID		; window scan: on install, then every
	beq.s	.wf			; 4th tick (it costs ~2 frames; td_filt
	addq.w	#1,TD_WFC		; catches the game's room-bitmap words)
	move.w	TD_WFC,d0
	andi.w	#3,d0
	bne.s	.nwf
.wf:	subq.w	#1,TD_BUSY		; VBlank updates may run inside the
	bsr.w	td_iso_winfix		; scan (td_vwl)
	addq.w	#1,TD_BUSY
.nwf:
	tst.w	TD_VALID
	beq.w	.full
	bsr.w	td_iso_pcheck
	tst.w	d0
	bne.w	.full
	bsr.w	ti_target		; d6/d7 = the cell to show (one ahead
	tst.w	TD_IRS			; while walking)
	beq.s	.idle
	move.w	TD_IRX,d0		; a render in progress off the camera's
	move.w	TD_IRY,d1		; path (camera cell + 0..2 steps: a turn,
	move.w	$FF0E8E,d2		; a stop, a phase-only render) gives way
	move.w	$FF0E90,d3
	moveq	#3-1,d4
.r1:	cmp.w	d2,d0
	bne.s	.r2
	cmp.w	d3,d1
	beq.s	.onp
.r2:	add.w	TD_DX,d2
	add.w	TD_DY,d3
	dbra	d4,.r1
	bra.s	.drop
.onp:	tst.w	TD_IHLD			; on the path but held back (ti_hold)
	beq.s	.out			; and the camera stopped stepping:
	move.w	FRAME,d0		; the prediction missed, drop it
	sub.w	TD_MVFR,d0
	move.w	TD_PERIOD,d1
	add.w	d1,d1
	cmp.w	d1,d0
	bcs.s	.out
.drop:	bsr.w	td_iso_cancel
	bra.s	.mv
.idle:	cmp.w	TD_ICX,d6		; (td_tick renders it, after this)
	bne.s	.mv
	cmp.w	TD_ICY,d7
	bne.s	.mv
	move.w	$FF0092,d0		; standing still: the terrain phase
	cmp.w	TD_IPH,d0		; (water etc., toggled every tick)
	beq.s	.out			; changed: render it too (#266 item 3)
.mv:	move.w	#1,TD_IREQ
.out:	rts
.full:	bsr.w	td_iso_cancel		; (re)install: camera on the cell,
	ifd	PAGES
	clr.w	TD_PG
	clr.w	TD_PGF
	cmpi.w	#2,MODE			; an 11 x 11 room: built whole, in the
	bne.s	.npg			; dark (td_fdin_poll waits for it)
	movea.l	GRIDPTR,a0
	cmpi.w	#11,(a0)
	bne.s	.npg
	cmpi.w	#11,2(a0)
	bne.s	.npg
	move.w	#1,TD_PG
	clr.w	TD_PSLOT		; (the pool starts empty: ti_cfg)
	tst.w	TD_DK
	bne.s	.npg
	move.w	#1,TD_DK
	move.w	FRAME,TD_DKC
	move.w	#$8134,VDP_CTRL
	move.w	#$8700,VDP_CTRL
.npg:
	endif
	bsr.w	ti_cfg
	clr.w	TD_VALID		; picture by td_tick's render
	move.w	#$8000,TD_PCX		; no prediction yet
	move.w	#1,TD_MAIN
	move.w	#1,TD_CANX
	bsr.w	td_chars
	move.w	#1,TD_IREQ
	rts

; td_iframe — td_frame_go's world update in iso.
td_iframe:
	ifd	SIZE8M
	cmpi.w	#$5A71,TA_ON		; pre-drawn view: its own order
	beq.s	ta_iframe
	bsr.w	ta_ctl
	endif
	bsr.w	td_chars
	bsr.w	td_iso_cam
	bsr.w	td_layers
	bsr.w	td_iso_scroll		; vblank-critical first
	ifd	SIZE8M
	bsr.w	td_sprites
	cmpi.w	#$5A71,TA_ON		; (the game rewrites its pad sprites
	bne.s	.ni			; and its HUD words: off again in
	bsr.w	ta_hud			; this VBlank)
	bra.w	ta_spr
.ni:	rts
	else
	bra.w	td_sprites
	endif

	ifd	SIZE8M
ta_iframe:	; the pre-drawn view's frame in VBlank (#289): last frame's
	; picture (leader images, sprites, scroll: tp_flush, td_frame_go)
	; first, then the queue's VRAM writes in what is left of VBlank; then
	; this frame's picture, staged in TP for next VBlank (it takes longer
	; than VBlank: shown a frame later, with no write after VBlank; the
	; walk step first, ta_ctl, as before), the game's sprite priorities
	; and the HUD's words (queued)
	move.w	TA_WFF,d0		; frames the window is scanned after a
	move.w	d0,d1			; change: one less; every 8th, bit 15
	andi.w	#$7FFF,d1		; asks ta_stream for a scan
	beq.s	.wf
	andi.w	#$8000,d0
	subq.w	#1,d1
	or.w	d1,d0
	andi.w	#7,d1
	bne.s	.wf0
	ori.w	#$8000,d0
.wf0:	move.w	d0,TA_WFF
.wf:
	bsr.w	td_layers		; (tp_flush wrote last frame's picture)
	bsr.w	tb_flush
	bsr.w	ta_ctl
	bsr.w	tb_q			; the picture, written next VBlank
	seq	d0
	ext.w	d0
	move.w	d0,TP_ON
	bsr.w	td_chars
	bsr.w	td_iso_cam
	bsr.w	td_iso_scroll
	move.w	#1,TB_NOG
	bsr.w	td_sprites
	clr.w	TB_NOG
	clr.w	TP_ON			; (his next images: ta_pref, main loop)
	bsr.w	td_gsp
	cmpi.w	#$5A71,TA_ON
	bne.s	.x
	bsr.w	ta_hud
	bra.w	ta_spr
.x:	rts
	endif

td_ilayers:
	move.w	#1,TD_LAY
	clr.w	TD_GSPON
	clr.w	TD_BAND
	clr.w	TD_BOX
	move.w	#TI_CY+TI_HH,TD_YMAX
	ifd	SIZE8M
	cmpi.w	#$5A71,TA_ON		; pre-drawn overworld: whole screen
	bne.s	.nl
	move.w	#224,TD_YMAX
.nl:
	endif
	move.w	#$8B00,VDP_CTRL		; full-screen scroll
	move.w	#$8C81,VDP_CTRL		; no shadow/highlight
	tst.w	TD_DK			; (black while a scene loads)
	bne.s	.dk7
	bsr.w	td_bdrop
.dk7:
	move.w	#$8400,VDP_CTRL		; the game's window over the whole
	move.w	#$9180,VDP_CTRL		; screen, picture on Plane B
	move.w	#$9200,VDP_CTRL
	rts

td_iso_scroll:
	ifd	SIZE8M			; in TP: staged (ta_iframe) or written now
	bsr.w	tb_q
	bne.s	td_isd
	move.w	TD_IGY,d0
	subq.w	#6,d0			; global row 6 = plane line 0
	move.w	d0,TP_SCV
	move.w	TD_IGX,d0
	neg.w	d0
	move.w	d0,TP_SCH
	tst.w	TP_ON
	beq.s	tp_scw
	bset	#1,TP_PF+1
	rts
tp_scw:	bclr	#1,TP_PF+1
	move.l	#$40000010,VDP_CTRL	; VSRAM 0: A, B
	move.w	TP_SCV,d0
	move.w	d0,VDP_DATA
	move.w	d0,VDP_DATA
	move.l	#$60000000,VDP_CTRL	; H-scroll $2000: A, B
	move.w	TP_SCH,d0
	move.w	d0,VDP_DATA
	move.w	d0,VDP_DATA
	rts
td_isd:
	endif
	move.l	#$40000010,VDP_CTRL	; VSRAM 0: A, B
	move.w	TD_IGY,d0
	subq.w	#6,d0			; global row 6 = plane line 0
	move.w	d0,VDP_DATA
	move.w	d0,VDP_DATA
	move.l	#$60000000,VDP_CTRL	; H-scroll $2000: A, B
	move.w	TD_IGX,d0
	neg.w	d0
	move.w	d0,VDP_DATA
	move.w	d0,VDP_DATA
	rts

; td_iso_pcheck -> d0 != 0 if the plane no longer holds our picture
; (two cells of the last render: pool, void or edge tiles only).
td_iso_pcheck:
	ifd	SIZE8M
	cmpi.w	#$5A71,TA_ON
	beq.w	ta_pcheck
	endif
	movem.l	d2-d3,-(a7)
	moveq	#18,d2
	moveq	#11,d3
	bsr.s	.one
	moveq	#12,d2
	moveq	#8,d3
	bsr.s	.one
	moveq	#0,d0
	bra.s	.out
.bad:	addq.w	#4,a7
	moveq	#1,d0
.out:	movem.l	(a7)+,d2-d3
	rts
.one:	add.w	TD_IOY,d3
	andi.w	#31,d3
	lsl.w	#7,d3
	add.w	TD_IOX,d2
	andi.w	#63,d2
	add.w	d2,d2
	add.w	d3,d2
	move.w	d2,d0
	bsr.w	td_vread
	andi.w	#$7FF,d0
	sub.w	TD_BASE,d0
	cmpi.w	#TI_EDGE,d0		; pool, void, blobs or our figures
	bcc.s	.bad
	rts

; td_iso_cam — camera (TD_CMX/CMY, 1/TI_CU cell) -> TD_IGX / TD_IGY
; (global px at screen (0,0), the original's framing of that cell). Each
; step of the game camera is glided over one tick (TD_PERIOD frames), the
; leader figure's own slide timing, so the ground moves at the walking
; pace with no stop-go per cell. The camera stays within one cell of the
; picture on the plane (TD_ICX/ICY) and moves at most TI_CMAX per frame
; (catching up after being held).
td_iso_cam:
	movem.l	d2-d5,-(a7)
	move.w	FRAME,d0
	cmp.w	TD_ICFR,d0
	beq.w	.xy			; one move per frame
	move.w	d0,TD_ICFR
	move.w	$FF0E8E,d0		; a game camera step: glide from here
	move.w	$FF0E90,d1
	cmp.w	TD_CGX,d0
	bne.s	.ns
	cmp.w	TD_CGY,d1
	beq.s	.el
.ns:
	move.w	d0,TD_CGX
	move.w	d1,TD_CGY
	move.w	TD_CMX,TD_CFX
	move.w	TD_CMY,TD_CFY
	move.w	FRAME,TD_CT0
.el:
	ifd	SIZE8M
	cmpi.w	#$5A71,TA_ON		; pre-drawn: ta_clamp owns the easing
	bne.s	.nr
	bsr.w	ta_rub
	bra.s	.xy
.nr:
	endif
	move.w	FRAME,d4
	sub.w	TD_CT0,d4
	bpl.s	.age
	move.w	FRAME,d4		; keep a completed glide expired on wrap
	sub.w	#64,d4
	move.w	d4,TD_CT0
	bra.s	.full
.age:	cmp.w	TD_PERIOD,d4
	bls.s	.e1
.full:	move.w	TD_PERIOD,d4
.e1:
	move.w	TD_CGX,d0
	move.w	TD_ICX,d1
	ifd	PAGES
	tst.w	TD_PGF			; a room built whole: no picture to
	beq.s	.pc1			; stay within a cell of
	move.w	d0,d1
.pc1:
	endif
	move.w	TD_CFX,d5
	lea	TD_CMX,a0
	bsr.s	.ax
	move.w	TD_CGY,d0
	move.w	TD_ICY,d1
	ifd	PAGES
	tst.w	TD_PGF
	beq.s	.pc2
	move.w	d0,d1
.pc2:
	endif
	move.w	TD_CFY,d5
	lea	TD_CMY,a0
	bsr.s	.ax
.xy:	moveq	#0,d0			; (unsigned: x past cell 292 is past
	move.w	TD_CMX,d0		; 32767 units; as a signed word the
	moveq	#0,d1			; east of the map jumped 585 cells
	move.w	TD_CMY,d1		; west, into nothing, #308)
	sub.l	d1,d0
	asr.l	#3,d0			; CW (x - y) / TI_CU
	sub.w	#148,d0
	move.w	d0,TD_IGX
	moveq	#0,d0
	move.w	TD_CMX,d0
	moveq	#0,d1
	move.w	TD_CMY,d1
	add.l	d1,d0
	ifd	SIZE8M
	lsr.l	#4,d0			; TI_CU = 128, unsigned sum / 16
	else
	divu.w	#TI_CU/8,d0		; 8 (x + y) / TI_CU
	endif
	sub.w	#98,d0
	move.w	d0,TD_IGY
	ifd	SIZE8M
	bsr.w	ta_clamp
	endif
	movem.l	(a7)+,d2-d5
	rts
.ax:	mulu.w	#TI_CU,d0		; d0 = game cell, d1 = picture cell,
	mulu.w	#TI_CU,d1		; d5 = glide start, d4 = elapsed
	move.w	d0,d2
	sub.w	(a0),d2			; more than 3 cells away: snap
	bpl.s	.a1
	neg.w	d2
.a1:	cmpi.w	#3*TI_CU,d2
	bls.s	.gl
	move.w	d0,(a0)
	rts
.gl:	cmp.w	TD_PERIOD,d4
	bcc.s	.bound			; already at the target, still clamp it
	sub.w	d5,d0			; want = start + (cell - start) el / T
	muls.w	d4,d0
	divs.w	TD_PERIOD,d0
	add.w	d5,d0
.bound:	sub.w	d1,d0			; clamp the relative offset: the window
	cmpi.w	#-TI_CU,d0		; can straddle $8000 near cell 292
	bge.s	.c1
	move.w	#-TI_CU,d0
.c1:	cmpi.w	#TI_CU,d0
	ble.s	.c2
	move.w	#TI_CU,d0
.c2:	add.w	d1,d0
	sub.w	(a0),d0
	cmpi.w	#TI_CMAX,d0
	ble.s	.m1
	moveq	#TI_CMAX,d0
.m1:	cmpi.w	#-TI_CMAX,d0
	bge.s	.m2
	moveq	#-TI_CMAX,d0
.m2:	add.w	d0,(a0)
	rts

td_iso_glide:	; (the camera follows by itself)
	rts

td_iso_snap:				; camera on the picture's cell now
	move.w	TD_ICX,d0
	mulu.w	#TI_CU,d0
	move.w	d0,TD_CMX
	move.w	TD_ICY,d0
	mulu.w	#TI_CU,d0
	move.w	d0,TD_CMY
	move.w	FRAME,TD_ICFR
	rts

; td_ilift — lift (px) of the target cell of char d7 (slide record a4)
; -> TD_TLIFT, gliding over the slide. Iso: (height + desc bit 7) * 7 +
; desc bit 8 * 4, as map_chunk_pos passes it to hero_track; cached per
; char, read from the map only when game calls are allowed (TD_MAIN).
; Top-down (#297): 8 px per height level, from the cell cache.
td_ilift:
	movem.l	d0-d3/a0-a2,-(a7)
	ifd	SIZE8M
	bsr.w	ta_isldr		; the leader (controller): his cell's
	bne.s	.nl			; lift at once, read ahead by ta_lifts
	move.w	d5,d2			; the cell nearest his drawn place
	addq.w	#8,d2			; (d5/d6): the lift turns at half a
	asr.w	#4,d2			; step (a refused one stops at 1/8:
	move.w	d6,d3			; never a wall's lift)
	addq.w	#8,d3
	asr.w	#4,d3
	bsr.w	ta_ltget
	bmi.s	.nl
	move.w	d0,TD_TLIFT
	move.w	d7,d1			; (the slide state follows, so the
	add.w	d1,d1			; lift is right if the controller
	lea	TD_LFD,a0		; pauses)
	move.w	d0,(a0,d1.w)
	lea	TD_LF0,a0
	move.w	d0,(a0,d1.w)
	lea	TD_LFT,a0
	move.w	8(a4),(a0,d1.w)
	lea	TD_CLK,a1
	adda.w	d1,a1
	move.w	d2,(a1)
	move.w	d3,112(a1)
	move.w	d0,224(a1)
	movem.l	(a7)+,d0-d3/a0-a2
	rts
.nl:
	endif
	move.w	d7,d1
	add.w	d1,d1
	lea	TD_CLK,a1
	adda.w	d1,a1			; +0 cell x, +112 cell y, +224 lift
	tst.w	TD_ISO
	bne.s	.iso
	movem.l	d6-d7,-(a7)		; (a figure on screen is in the cache)
	move.w	(a4),d6
	move.w	2(a4),d7
	bsr.w	td_ccadr
	move.w	(a0),d2
	rol.w	#6,d2
	andi.w	#$38,d2			; height * 8
	movem.l	(a7)+,d6-d7
	move.w	d2,224(a1)
	move.w	#$8000,(a1)		; iso reads its own lift again
	bra.s	.have
.iso:	move.w	(a4),d2
	move.w	2(a4),d3
	cmp.w	(a1),d2
	bne.s	.new
	cmp.w	112(a1),d3
	beq.s	.have
.new:	tst.w	TD_MAIN
	beq.s	.have
	move.w	d2,(a1)
	move.w	d3,112(a1)
	move.l	a1,-(a7)
	move.w	d3,-(a7)
	move.w	d2,-(a7)
	jsr	(CELLREAD).l
	addq.w	#4,a7
	movea.l	(a7)+,a1
	movea.l	d0,a0
	move.w	(a0),d2			; cell word
	move.w	d2,d0
	andi.w	#$1FF,d0
	add.w	d0,d0
	lea	(DESC2).l,a0
	move.w	(a0,d0.w),d1		; descriptor
	rol.w	#3,d2
	andi.w	#7,d2			; height
	move.w	d1,d0
	lsr.w	#7,d0
	andi.w	#1,d0
	add.w	d0,d2
	addq.w	#1,d2			; the game draws its figures 7 px higher
	mulu.w	#TI_CU/16,d2		; than this formula gave (#300)
	lsr.w	#8,d1
	andi.w	#1,d1
	lsl.w	#2,d1
	add.w	d1,d2
	move.w	d2,224(a1)
.have:	move.w	d7,d0			; lift = from + (to - from) * el / T
	add.w	d0,d0			; (d4 = elapsed, from td_slidepos)
	lea	TD_LFT,a0		; a new slide: from the lift drawn last,
	move.w	8(a4),d1		; unless the position snaps too
	cmp.w	(a0,d0.w),d1
	beq.s	.in
	move.w	d1,(a0,d0.w)
	lea	TD_LFD,a0
	move.w	(a0,d0.w),d1
	move.w	(a4),d3
	lsl.w	#4,d3
	cmp.w	4(a4),d3
	bne.s	.gl
	move.w	2(a4),d3
	lsl.w	#4,d3
	cmp.w	6(a4),d3
	bne.s	.gl
	move.w	224(a1),d1
.gl:	lea	TD_LF0,a0
	move.w	d1,(a0,d0.w)
.in:	move.w	224(a1),d2
	cmp.w	TD_PERIOD,d4		; settled: the exact lift, even if a
	bcc.s	.save			; delayed map read just changed it
	lea	TD_LF0,a0
	move.w	(a0,d0.w),d1
	sub.w	d1,d2
	beq.s	.flat
	muls.w	d4,d2
	divs.w	TD_PERIOD,d2
.flat:	add.w	d1,d2
.save:	lea	TD_LFD,a0
	move.w	d2,(a0,d0.w)
	move.w	d2,TD_TLIFT
	movem.l	(a7)+,d0-d3/a0-a2
	rts

; ti_spr_xform — iso: the blob list (top-down cell pixels px, py) to
; (screen x of the sprite, global depth y = 8 (x + y)); figures whose
; cell face is outside the frame's hole are culled (x = $8000).
ti_spr_xform:
	tst.w	TD_XF			; once per list (td_menufmt re-links
	bne.w	ti_rts			; with the same list)
	move.w	#1,TD_XF
	movem.l	d2-d3/d7/a2,-(a7)
	lea	TD_LIST,a2
	move.w	TD_NB,d7
	bra.w	.c
.t:	move.w	(a2),d0
	move.w	2(a2),d1
	cmpi.b	#3,7(a2)		; kind 3 (overlay): global x already
	bne.s	.t3
	sub.w	TD_IGX,d0
	move.w	d0,(a2)
	bra.w	.n
.t3:	move.w	d0,d2
	sub.w	d1,d2
	muls.w	#TI_CU/16,d2
	asr.l	#3,d2			; global x = CW (x - y)
	add.w	d1,d0
	asr.w	#1,d0			; global y = 8 (x + y)
	move.w	d0,2(a2)
	sub.w	TD_IGX,d2
	move.w	d2,(a2)
	ifd	SIZE8M
	cmpi.w	#$5A71,TA_ON		; the pre-drawn view: the whole screen
	bne.w	.hole			; (not the old view's hole: far
	cmpi.w	#-40,d2			; figures showed only close by, #308)
	blt.w	.off
	cmpi.w	#360,d2
	bgt.w	.off
	sub.w	TD_IGY,d0
	cmpi.w	#-64,d0
	blt.w	.off
	cmpi.w	#264,d0
	ble.w	.n
.off:	move.w	#$8000,(a2)
	bra.w	.n
.hole:
	endif
	add.w	#14-TI_CX,d2		; face centre in the hole?
	bpl.s	.a
	neg.w	d2
.a:	mulu.w	#TI_HH,d2
	addq.w	#8,d0
	sub.w	TD_IGY,d0
	sub.w	#TI_CY,d0
	bpl.s	.b
	neg.w	d0
.b:	mulu.w	#TI_HW,d0
	add.l	d2,d0
	cmpi.l	#TI_HW*TI_HH,d0
	bls.s	.n
	move.w	#$8000,(a2)
.n:	addq.w	#8,a2
.c:	dbra	d7,.t
	movem.l	(a7)+,d2-d3/d7/a2
	rts

; ti_fig_ht / ti_fig_pr / ti_spell — map_chunk_pos's figure draws and
; its spell-effect step: skipped while we render the terrain.
ti_fig_ht:
	tst.w	TD_REND
	bne.s	ti_rts
	jmp	($0231D8).l		; hero_track
ti_fig_pr:
	tst.w	TD_REND
	bne.s	ti_rts
	jmp	($02343A).l		; map_promote_record
ti_spell:
	tst.w	TD_REND
	bne.s	ti_rts
	jmp	($03D9F8).l		; spell_effect_step
ti_rts:	rts

;=======================================================================
; td_iso_render — terrain render of the game camera cell into the decode
; buffer, aligned to the global grid, then td_iso_commit. Runs with
; TD_BUSY clear: the VBlank handler keeps the picture gliding while the
; game's composite runs (td_vwl).
;=======================================================================
td_iso_render:
	ifd	SIZE8M
	cmpi.w	#$5A71,TA_ON		; pre-drawn overworld: no render
	beq.w	ti_rts
	endif
	movem.l	d2-d7/a2-a6,-(a7)
	clr.w	TD_INOB
	tst.w	TD_VALID		; first picture: all at once
	bne.s	.go
	move.w	#1,TD_INOB
.go:	tst.w	TD_IRS
	bne.w	.cont
	ifd	SIZE2M
	tst.w	TD_IREQ			; idle, no picture waiting: an
	bne.s	.ob			; occlusion overlay (#278; built also
	bsr.w	ti_obuild		; with one waiting: twice the cases
.ob:					; covered, trail 98.1 -> 97.6 %, Q19)
	endif
	tst.w	TD_IREQ
	beq.w	.out
	clr.w	TD_IREQ
	bsr.w	ti_target		; start: the target cell, alignment shift
	move.w	FRAME,TD_IST
	clr.w	TD_IHLD
	move.w	d6,TD_IRX
	move.w	d7,TD_IRY
	move.w	$FF0092,TD_IRPH
	move.w	d6,d0			; bitmap x of a cell = 14 (X - Y) - Ox,
	sub.w	d7,d0			; Ox = 14 (cx - cy) - 132
	muls.w	#14,d0
	sub.w	#132,d0
	move.w	d0,d1			; shift the X table by e = Ox mod 8
	andi.w	#7,d1			; (taken in -4..2: images stay inside
	cmpi.w	#2,d1			; the 288-px bitmap), so the bitmap's
	bls.s	.e			; columns sit on global tile columns
	subq.w	#8,d1
.e:	move.w	d1,TD_ISH
	sub.w	d1,d0
	asr.w	#3,d0
	move.w	d0,TD_INX
	move.w	d6,d0			; bitmap y = 8 (X + Y) - Oy, Oy = 8 (cx
	add.w	d7,d0			; + cy) - 98 = 6 mod 8: global tile row
	sub.w	#13,d0			; of bitmap row 0 = cx + cy - 13
	move.w	d0,TD_INY
	move.w	TD_ISH,d5
	bsr.w	ti_xshift
	move.w	#1,TD_IRS
	clr.w	TD_IROW
	clr.w	TD_ICOLR
	clr.w	TD_ILIN			; fast streams present: draw linear
	ifd	SIZE2M
	cmpi.l	#$49534F46,ISOFAST	; ('ISOF', 2 MB ROM)
	bne.s	.cl
	move.w	#1,TD_ILIN
	endif
.cl:	bsr.w	ti_clear
.cont:	cmpi.w	#1,TD_IRS
	bne.w	.com
	bsr.w	ti_late			; no time left in this tick?
	bne.w	.out
	move.w	#1,TD_REND		; render rows TD_IROW.. (map_chunk_pos
	clr.w	TD_IBAIL		; stops between rows when the tick's
	ifd	SIZE2M			; time is up: ti_row)
	tst.w	TD_ILIN			; 2 MB: our own cell loop (#283)
	beq.w	.cpos
	ifd	GAMELOOP		; (debug: the game's loop instead)
	bra.s	.cpos
	endif
	ifd	VERIFY283
	move.w	TD_INOB,-(a7)		; debug: whole render both ways,
	move.w	#1,TD_INOB		; compare the bitmaps' sums
	clr.w	TD_IROW
	clr.w	TD_ICOLR
	endif
	bsr.w	ti_loop
	ifd	VERIFY283
	lea	TD_VROW,a1
	bsr.w	ti_vsum
	move.l	d0,TD_VSUM
	bsr.w	ti_clear
	clr.w	TD_IROW
	clr.w	TD_ICOLR
	ifd	VERIFYOWN		; (debug of the debug: ours twice)
	bsr.w	ti_loop
	else
	move.w	TD_IRY,-(a7)
	move.w	TD_IRX,-(a7)
	jsr	(CHUNKPOS).l
	addq.w	#4,a7
	endif
	lea	TD_VROW+92,a1		; (scratch: overwritten next)
	bsr.w	ti_vsum
	addq.w	#1,TD_VOK
	cmp.l	TD_VSUM,d0
	beq.s	.veq
	subq.w	#1,TD_VOK
	addq.w	#1,TD_VBAD
	bsr.w	ti_vdif
.veq:	move.w	(a7)+,TD_INOB
	clr.w	TD_IBAIL
	endif
	bra.s	.rdn
.cpos:
	endif
	move.w	TD_IRY,-(a7)
	move.w	TD_IRX,-(a7)
	jsr	(CHUNKPOS).l
	addq.w	#4,a7
.rdn:	clr.w	TD_REND
	tst.w	TD_IBAIL
	bne.w	.out			; resume next tick
	move.w	TD_ISH,d5
	neg.w	d5
	bsr.w	ti_xshift
	move.w	#2,TD_IRS
	clr.w	TD_IROW
	ifd	PAGES
	tst.w	TD_PG			; (pages share one generation: no
	bne.s	.sg			; slot of an earlier page is taken)
	endif
	addq.w	#1,TD_IGEN
.sg:
.com:	tst.w	TD_IROW			; before the first plane row: a
	bne.s	.cm			; picture ahead of the game camera
	bsr.w	ti_hold			; waits for it (ti_hold)
	bne.w	.out
.cm:	bsr.w	td_iso_commit		; rows TD_IROW.. while time is left
	cmpi.w	#23,TD_IROW
	bcs.w	.out
	clr.w	TD_IRS			; done: the plane shows the new picture
	ifd	SIZE2M
	lea	TD_OVK,a0		; occlusion decided again on it
	moveq	#56/2-1,d0
.ok:	clr.l	(a0)+
	dbra	d0,.ok
	clr.w	TD_OVPK
	endif
	move.w	TD_INX,TD_IOX
	move.w	TD_INY,TD_IOY
	move.w	TD_IRX,TD_ICX
	move.w	TD_IRY,TD_ICY
	move.w	TD_IRPH,TD_IPH
	move.w	FRAME,d0		; how long it took (lookahead)
	sub.w	TD_IST,d0
	move.w	d0,TD_ILAT
	ifd	PAGES
	tst.w	TD_PG
	beq.s	.npg
	tst.w	TD_PGF
	bne.s	.npg
	cmpi.w	#4,TD_PG
	bcc.s	.pgl
	addq.w	#1,TD_PG		; the room's next picture
	move.w	#1,TD_IREQ
	bra.w	.go
.pgl:	move.w	#1,TD_PGF		; the last: show them all
.npg:
	endif
	tst.w	TD_VALID
	bne.s	.gl
	addq.w	#1,TD_BUSY		; first picture: show it
	bsr.w	td_iso_snap
	bsr.w	td_iso_cam
	bsr.w	td_layers
	bsr.w	td_iso_scroll
	move.w	#1,TD_VALID
	subq.w	#1,TD_BUSY
	bra.s	.out
.gl:	bsr.w	td_iso_glide		; glide to the new picture's cell
	bsr.w	ti_target		; the target moved on meanwhile: start
	cmp.w	TD_ICX,d6		; the next picture right away
	bne.s	.nx
	cmp.w	TD_ICY,d7
	beq.s	.out
.nx:	move.w	#1,TD_IREQ
	bra.w	.go
.out:	movem.l	(a7)+,d2-d7/a2-a6
	rts

ti_hold:	; -> d0 != 0: keep the finished render off the plane. A picture
	; is shown only within one cell (per axis) of the game camera:
	; the camera stays within a cell of the picture, so a picture two
	; steps ahead (lookahead, ti_target) shown when the leader stopped
	; pulled the view a cell forward and back (#289). Hold time does
	; not count as render latency (TD_ILAT).
	ifd	PAGES
	tst.w	TD_PG
	bne.s	.go
	endif
	tst.w	TD_VALID
	beq.s	.go
	move.w	TD_IRX,d0
	sub.w	$FF0E8E,d0
	addq.w	#1,d0
	cmpi.w	#2,d0
	bhi.s	.hold
	move.w	TD_IRY,d0
	sub.w	$FF0E90,d0
	addq.w	#1,d0
	cmpi.w	#2,d0
	bhi.s	.hold
.go:	tst.w	TD_IHLD
	beq.s	.z
	move.w	FRAME,d0
	sub.w	TD_IHF,d0
	add.w	d0,TD_IST
	clr.w	TD_IHLD
.z:	moveq	#0,d0
	rts
.hold:	tst.w	TD_IHLD
	bne.s	.h1
	move.w	#1,TD_IHLD
	move.w	FRAME,TD_IHF
.h1:	moveq	#1,d0
	rts

ti_target:	; -> d6/d7 = the cell the next picture shows: the game camera
	ifd	PAGES
	tst.w	TD_PG			; a room built whole: its pages' cells
	beq.s	.np
	tst.w	TD_PGF
	bne.s	.np
	move.w	TD_PG,d0
	add.w	d0,d0
	lea	ti_pgt-2(pc),a0
	moveq	#0,d6
	moveq	#0,d7
	move.b	(a0,d0.w),d6
	move.b	1(a0,d0.w),d7
	rts
.np:
	endif
	; cell, one step further in the direction of its last step while it
	; keeps stepping (last step < 2 tick periods ago), so a picture is
	; ready when the camera gets there. Tracks the camera's steps.
	move.w	$FF0E8E,d6
	move.w	$FF0E90,d7
	cmp.w	TD_PCX,d6
	bne.s	.mv
	cmp.w	TD_PCY,d7
	beq.s	.st
.mv:	move.w	d6,d0
	sub.w	TD_PCX,d0
	move.w	d7,d1
	sub.w	TD_PCY,d1
	move.w	d6,TD_PCX
	move.w	d7,TD_PCY
	move.w	FRAME,TD_MVFR
	addq.w	#1,d0			; a jump (door, scene): no direction
	cmpi.w	#2,d0
	bhi.s	.j
	addq.w	#1,d1
	cmpi.w	#2,d1
	bhi.s	.j
	subq.w	#1,d0
	subq.w	#1,d1
	move.w	d0,TD_DX
	move.w	d1,TD_DY
	bra.s	.st
.j:	clr.w	TD_DX
	clr.w	TD_DY
.st:	move.w	FRAME,d0
	sub.w	TD_MVFR,d0
	move.w	TD_PERIOD,d1
	add.w	d1,d1
	cmp.w	d1,d0
	bcc.s	.x
	add.w	TD_DX,d6		; one step ahead; two when a picture
	add.w	TD_DY,d7		; takes longer than a tick (busy rooms)
	move.w	TD_ILAT,d0
	cmp.w	TD_PERIOD,d0
	bls.s	.x
	add.w	TD_DX,d6
	add.w	TD_DY,d7
.x:	rts

	ifd	PAGES
ti_pgt:	dc.b	4,4, 6,4, 4,6, 6,6	; 11 x 11 room: 4 pictures of 9 x 9 cells
	endif
ti_xshift:	; add d5 to the 100 X-table words
	lea	XTAB,a0
	moveq	#100-1,d0
.x:	add.w	d5,(a0)+
	dbra	d0,.x
	rts

ti_clear:	; the 26,496-byte decode buffer to 0 (12 registers per store:
	; 0.5 frame, clear_decode_buffer takes 1.6)
	move.w	TD_ILIN,d0		; (linear render: its lines only)
ti_clr:	movem.l	d2-d7/a2-a6,-(a7)
	lea	DECBUF+26496,a5
	move.w	#26496/48-1,d2
	tst.w	d0
	beq.s	.a
	lea	DECBUF+TI_LMAX*144,a5
	move.w	#TI_LMAX*144/48-1,d2
.a:	moveq	#0,d0
	move.w	d2,d0
	moveq	#0,d1
	moveq	#0,d2
	moveq	#0,d3
	moveq	#0,d4
	moveq	#0,d5
	moveq	#0,d6
	moveq	#0,d7
	movea.l	d1,a1
	movea.l	d1,a2
	movea.l	d1,a3
	movea.l	d1,a4
	movea.l	d1,a6
.c:	movem.l	d1-d7/a1-a4/a6,-(a5)
	dbra	d0,.c
	movem.l	(a7)+,d2-d7/a2-a6
	rts

ti_cdb:	; clear_decode_buffer for its callers ($012EAA hook, td_tick):
	; the whole buffer the same way, d1/a1 kept and d0, a0 and the
	; flags left as the game's loop leaves them
	movem.l	d1/a1,-(a7)
	moveq	#0,d0
	bsr.s	ti_clr
	movem.l	(a7)+,d1/a1
	lea	DECBUF+26496,a0
	move.l	#$FFFF,d0
	cmp.w	d0,d0
	rts

;=======================================================================
; ti_e358 — entry of map_terrain_tile_lookup ($E358, jmp hook). While
; our iso render runs with the fast streams (TD_REND + TD_ILIN) the
; stream is drawn from its records into the LINEAR bitmap (144 bytes
; per line, no 8x8 tiles), otherwise the game's decoder runs as is.
; Records: tools/iso_fast_streams.py (exact against $E358 for all 944 x
; 2 streams; each record = one run of a line: h bytes with a
; transparent nibble, m opaque bytes, t masked bytes, drawn by stub P).
;=======================================================================
ti_e358:
	ifd	SIZE2M
	tst.w	TD_REND
	beq.w	tf_e358			; original view: the tiled fast form
	tst.w	TD_ILIN
	bne.s	ti_fast
	endif
ti_e3o:	moveq	#0,d2			; the two instructions the hook replaced
	move.w	4(a7),d2
	jmp	(E358+6).l

	ifd	SIZE2M
ti_fast:
	movem.l	d4-d7/a2-a6,-(a7)	; args at 40(a7): stream, x, line, d3
	move.w	44(a7),d1		; line (d1)
	cmpi.w	#-21,d1			; as $E358: far above the top = nothing
	blt.s	.out
	lea	ISOFAST,a6
	move.w	40(a7),d2		; entry = stream * 2 + (d3 != 0)
	add.w	d2,d2
	tst.w	46(a7)
	beq.s	.a
	addq.w	#1,d2
.a:	lsl.w	#3,d2
	movem.l	12(a6,d2.w),a0/a1	; a0 = data, a1 = records (offsets)
	adda.l	a6,a0
	adda.l	a6,a1
	movea.l	4(a6),a2		; stubs
	adda.l	a6,a2
	move.l	8(a6),d7		; pattern lengths (clipped calls)
	add.l	a6,d7
	movem.w	(a1)+,d3/d4		; origin column - x/2, last line + 1
	move.w	42(a7),d0		; column of x = (x & $FFFE) / 2
	lsr.w	#1,d0
	add.w	d3,d0
	lea	DECBUF,a4		; a4 = bitmap + line * 144 + column
	adda.w	d0,a4
	move.w	d1,d3
	muls.w	#144,d3
	adda.l	d3,a4
	lea	MASKT,a3
	tst.w	d1
	bmi.s	.clip
	add.w	d1,d4
	cmpi.w	#TI_LMAX,d4
	bhi.s	.bot
	lea	.rec(pc),a6
.rec:	move.l	(a1)+,d0		; disp.w, stub offset.w
	bmi.s	.out
	swap	d0
	lea	(a4,d0.w),a5
	swap	d0
	jmp	(a2,d0.w)		; stub: draws, then jmp (a6)
.out:	movem.l	(a7)+,d4-d7/a2-a6
	rts
.bot:	move.w	#TI_LMAX,d7		; lines from TI_LMAX on are skipped:
	sub.w	d1,d7			; records come in line order, so stop at
	mulu.w	#144,d7			; the first disp >= (TI_LMAX - line) * 144
	lea	.br(pc),a6
.br:	move.l	(a1)+,d0
	bmi.s	.out
	swap	d0
	cmp.w	d7,d0
	bcc.s	.out
	lea	(a4,d0.w),a5
	swap	d0
	jmp	(a2,d0.w)
.clip:	lea	.cl(pc),a6		; lines outside 0..TI_LMAX-1 are skipped
.cl:	move.l	(a1)+,d0
	bmi.s	.out
	move.l	d0,d5
	swap	d5
	moveq	#0,d6
	move.w	d5,d6
	divu.w	#144,d6			; record line
	add.w	d1,d6
	cmpi.w	#TI_LMAX,d6
	bcc.s	.sk
	lea	(a4,d5.w),a5
	jmp	(a2,d0.w)
.sk:	moveq	#0,d5			; skip its data bytes
	move.w	d0,d5
	divu.w	#24,d5
	movea.l	d7,a5
	moveq	#0,d6
	move.b	(a5,d5.w),d6
	adda.w	d6,a0
	bra.s	.cl

;-----------------------------------------------------------------------
; tf_e358 — the same call in the original (tiled) view, from the fast
; form's bytes: a run list per stream and path, a column table and run
; stubs that step over the tile edges (tools/tile_fast_streams.py,
; at TFAST; exact against $E358 for every call it takes). It takes a
; call only where the original's tables are regular (record and run
; columns 0-143, last line <= 183), otherwise the original runs. It
; saves the original's registers and leaves the last handler address
; the original pushes, so the words below the stack match too. Most of
; the view's calls are for stream 495, which is empty: they return at
; once.
;-----------------------------------------------------------------------
tf_e358:
	moveq	#0,d2
	move.w	4(a7),d2		; stream
	cmpi.w	#944,d2
	bcc.w	ti_e3o
	lea	TFAST+TF_EMPTY,a0	; an empty stream (most calls: stream 495)
	tst.b	(a0,d2.w)		; draws nothing: the original only leaves
	beq.s	.full			; its saved registers below the stack
	movem.l	d4-d6/a3-a6,-28(a7)
	rts
.full:	move.w	8(a7),d1		; line
	cmpi.w	#-21,d1
	blt.w	ti_e3o
	add.w	d2,d2			; entry = stream * 2 + (d3 != 0)
	tst.w	10(a7)
	beq.s	.a
	addq.w	#1,d2
.a:	lsl.l	#5,d2
	lea	TFAST+TF_HDR,a0
	adda.l	d2,a0
	move.w	6(a7),d0		; x & $FFFE in its range, line <= last
	andi.w	#$FFFE,d0
	cmp.w	(a0)+,d0
	blt.w	ti_e3o
	cmp.w	(a0)+,d0
	bgt.w	ti_e3o
	cmp.w	(a0)+,d1
	bgt.w	ti_e3o
	movem.l	d4-d6/a3-a6,-(a7)	; as the original
	moveq	#0,d6			; d6 = its last pushed handler (0: none):
	moveq	#0,d4			; there is one if records > max(0, -line)
	tst.w	d1
	bpl.s	.p
	sub.w	d1,d4
.p:	cmp.w	10(a0),d4
	bcc.s	.np
	moveq	#0,d3			; dispatch index kh | ((x + kl) & 6)
	move.b	13(a0),d3
	add.w	d0,d3
	andi.w	#6,d3
	or.b	12(a0),d3
	add.w	d3,d3
	add.w	d3,d3
	lea	$00DF58,a5
	move.l	(a5,d3.w),d6
.np:	lea	TFAST+TF_XL,a4		; a4 = column table at x / 2 + base
	adda.w	(a0)+,a4
	add.w	d0,d0
	add.w	d0,d0
	adda.w	d0,a4
	movea.l	(a0)+,a1		; runs
	movea.l	(a0),a0			; data
	lea	MASKT,a2
	lea	TFAST+TF_STUBS+$4800,a3
	move.w	d1,d5			; d5 = line table at line, less $80
	ext.l	d5
	add.l	d5,d5
	addi.l	#$436E0-$80,d5
	moveq	#0,d0
	moveq	#0,d2
	tst.w	d1
	bmi.s	.clip
.go:	lea	.nx(pc),a6
.nx:	move.w	(a1)+,d3		; P.b, 8 * column.b / $80 + 2 * line
	move.b	d3,d0
	bmi.s	.mk
	clr.b	d3
	movea.l	(a4,d0.w),a5
	adda.w	d4,a5
	add.w	4(a4,d0.w),d3
	jmp	(a3,d3.w)		; stub: draws, then jmp (a6)
.mk:	cmpi.b	#$FF,d0
	beq.s	.out
	movea.l	d5,a5
	move.w	(a5,d0.w),d4		; the line's offset
	bra.s	.nx
.out:	tst.l	d6
	beq.s	.o2
	move.l	d6,-4(a7)
.o2:	movem.l	(a7)+,d4-d6/a3-a6
	rts
.clip:	moveq	#0,d3			; lines above the top are skipped:
	sub.w	d1,d3			; to the first line $80 + 2 * line
	add.w	d3,d3			; >= $80 - 2 * line
	addi.w	#$80,d3
	lea	TFAST+TF_LENS,a5
.cl:	move.w	(a1),d1
	cmp.b	d3,d1
	bcc.s	.go
	addq.l	#2,a1
.cr:	move.w	(a1),d1
	tst.b	d1
	bmi.s	.cl
	addq.l	#2,a1
	lsr.w	#8,d1
	move.b	(a5,d1.w),d0		; its data bytes
	adda.w	d0,a0
	bra.s	.cr
	endif

;=======================================================================
; ti_ccr — map_chunk_pos's `jsr map_chunk_cache_read; addq #4,a7`
; ($01BA84). While our render runs: the same lookup with two divu
; instead of six divs and three C calls (cell (x, y) wrapped by the
; geometry W, H; chunk = (y'/E) * CPR + x'/E + base; word (y'%E) * E +
; x'%E of its buffer, loaded by map_chunk_load if not cached), copied
; to $FF0248 as the game does. Otherwise the game's routine.
;=======================================================================
	ifd	SIZE2M
;=======================================================================
; ti_loop — map_chunk_pos's 10 x 10 cell loop ($01BA4E) for our linear
; render, without its compiled-C overhead (#283): the same tile word
; (ti_tword = ti_ccr's lookup), props, phase step, height stack, top
; call and figure records (kinds 2/3 drawn by the game's routines,
; 0/1 skipped as ti_fig_ht / ti_fig_pr skip them, kind 1's grid move
; kept); no spell step. Starts at TD_IROW (TD_ICOL if TD_ICOLR), stops
; before a cell when the tick's time is up (TD_IBAIL). Terrain calls
; go straight to ti_fast.
;=======================================================================
TL_YCH		equ -48			; 10 words: chunk row * chunks per row
TL_YIN		equ -68			; 10 words: 2 E (y' mod E)
TL_FY		equ -88			; 10 words: figure grid (H + y + sy) mod H
TL_XCH		equ -90			; row: chunk column
TL_XIN		equ -92			; row: 2 (x' mod E)
TL_FX		equ -96			; row: figure grid 32 ((W + x + sx) mod W)
TL_CB		equ -98			; chunk number base (rooms: LOC + $4D)
ti_loop:
	link	a6,#-100		; -2 stream, -4 tile, -6 props, -8 x,
	movem.l	d4-d7/a3-a4,-(a7)	; -10 y, -12 L, -14 e, -16 d3, -18 h,
	pea	-24(a6)			; -20 rec1, -24/-22 scroll offset,
	jsr	($020D58).l		; -28 grid index (long)
	addq.w	#4,a7			; map_scroll_offset
	movea.l	GRIDPTR,a1		; per render: the 10 y values
	clr.w	TL_CB(a6)		; (ti_ccr's arithmetic, divu once per
	cmpi.w	#$FFFF,LOC		; column, not per cell)
	beq.s	.cb
	move.w	LOC,d0
	add.w	#$4D,d0
	move.w	d0,TL_CB(a6)
.cb:	moveq	#0,d5
.yt:	move.w	TD_IRY,d1
	add.w	d5,d1
	subq.w	#5,d1
	move.w	d1,d2
	add.w	2(a1),d1		; y' = y mod H (ti_ccr: + H, - H ...)
.ym:	cmp.w	2(a1),d1
	blt.s	.yd
	sub.w	2(a1),d1
	bra.s	.ym
.yd:	andi.l	#$FFFF,d1
	divu.w	4(a1),d1
	move.w	d5,d0
	add.w	d0,d0
	lea	TL_YCH(a6),a0
	move.w	d1,d3
	mulu.w	6(a1),d3
	move.w	d3,(a0,d0.w)
	swap	d1
	mulu.w	4(a1),d1
	add.w	d1,d1
	lea	TL_YIN(a6),a0
	move.w	d1,(a0,d0.w)
	add.w	2(a1),d2		; figure grid: (H + y + sy) mod H, divs
	add.w	-22(a6),d2		; as map_chunk_pos
	ext.l	d2
	divs.w	2(a1),d2
	swap	d2
	lea	TL_FY(a6),a0
	move.w	d2,(a0,d0.w)
	addq.w	#1,d5
	cmpi.w	#10,d5
	bcs.s	.yt
	move.w	TD_IROW,d4
.row:	bsr.w	.xr
	moveq	#0,d5
	tst.w	TD_ICOLR
	beq.s	.cell
	move.w	TD_ICOL,d5
	clr.w	TD_ICOLR
.cell:	bsr.w	ti_late
	beq.s	.go
	move.w	d4,TD_IROW
	move.w	d5,TD_ICOL
	move.w	#1,TD_ICOLR
	move.w	#1,TD_IBAIL
	bra.w	.x
.go:	move.w	TD_IRX,d7		; world cell x = cx + row - 5,
	add.w	d4,d7			; y = cy + col - 5
	subq.w	#5,d7
	move.w	TD_IRY,d0
	add.w	d5,d0
	subq.w	#5,d0
	movea.w	d0,a3
	move.w	d5,d0		; tile word: chunk YCH + XCH + base, at
	add.w	d0,d0		; YIN + XIN in it (ti_ccr's lookup)
	lea	TL_YCH(a6),a0
	move.w	(a0,d0.w),d1
	add.w	TL_XCH(a6),d1
	add.w	TL_CB(a6),d1
	lea	TL_YIN(a6),a0
	move.w	(a0,d0.w),d3
	add.w	TL_XIN(a6),d3
	moveq	#0,d2
	move.w	d1,d2
	lsl.l	#2,d2
	lea	($FFA896).l,a0		; chunk buffer pointers
	move.l	(a0,d2.l),d0
	bne.s	.hv
	movem.l	d1-d3,-(a7)
	move.w	d1,-(a7)
	jsr	($019692).l		; map_chunk_load
	addq.w	#2,a7
	movem.l	(a7)+,d1-d3
	lea	($FFA896).l,a0
	move.l	(a0,d2.l),d0
.hv:	movea.l	d0,a0
	move.w	(a0,d3.w),d0
	move.w	d0,($FF0248).l		; (as map_chunk_cache_read leaves it)
	move.w	d4,d1			; the window's words for the occlusion
	mulu.w	#20,d1			; overlays (TI_WIN)
	add.w	d5,d1
	add.w	d5,d1
	lea	TI_WIN,a0
	move.w	d0,(a0,d1.w)
	move.w	d0,-4(a6)
	andi.w	#$1FF,d0
	move.w	d0,-2(a6)
	add.w	d0,d0
	lea	($05EDC4).l,a0		; props
	move.w	(a0,d0.w),d2
	move.w	d2,-6(a6)
	move.w	d4,d0			; X / Y tables
	mulu.w	#20,d0
	add.w	d5,d0
	add.w	d5,d0
	lea	XTAB,a0
	move.w	(a0,d0.w),-8(a6)
	lea	XTAB+200,a0		; (the Y table follows it)
	move.w	(a0,d0.w),-10(a6)
	tst.w	$FF0092			; terrain phase: props bit 9 -> +1,
	beq.s	.ph			; bit 6 -> -1
	btst	#9,d2
	beq.s	.p1
	addq.w	#1,-2(a6)
.p1:	btst	#6,d2
	beq.s	.ph
	subq.w	#1,-2(a6)
.ph:	move.w	-4(a6),d0		; height (tile bits 13-15)
	rol.w	#3,d0
	andi.w	#7,d0
	move.w	d0,-18(a6)
	moveq	#0,d1			; L = -(7 (h + props bit 7) + 4 bit 8)
	btst	#7,d2
	beq.s	.l7
	moveq	#1,d1
.l7:	add.w	d0,d1
	mulu.w	#7,d1
	btst	#8,d2
	beq.s	.l8
	addq.w	#4,d1
.l8:	neg.w	d1
	move.w	d1,-12(a6)
	tst.w	d0
	beq.w	.top
	cmpi.w	#9,d4			; height stack: edge row / column, or
	beq.s	.stk			; tile bit 9
	cmpi.w	#9,d5
	beq.s	.stk
	move.w	-4(a6),d1
	btst	#9,d1
	beq.w	.top
.stk:	btst	#5,d2
	bne.s	.own
	andi.w	#$1F,d2			; filler stream $22F + props & $1F
	add.w	#$22F,d2
	movea.w	d2,a4
	add.w	d2,d2
	lea	($05EDC4).l,a0
	move.w	(a0,d2.w),d1		; its props
	move.w	d1,d2
	andi.w	#$1F,d2
	sub.w	d2,d0
	move.w	d0,-14(a6)
	moveq	#0,d2
	btst	#5,d1
	beq.s	.d0
	move.w	-4(a6),d2
	rol.w	#4,d2
	andi.w	#1,d2
.d0:	move.w	d2,-16(a6)
	bra.s	.lp
.own:	movea.w	-2(a6),a4		; the stream itself
	andi.w	#$1F,d2
	sub.w	d2,d0
	move.w	d0,-14(a6)
	move.w	-4(a6),d2
	rol.w	#4,d2
	andi.w	#1,d2
	move.w	d2,-16(a6)
.lp:	moveq	#0,d6
	bra.s	.lc
.l:	move.w	d6,d0
	muls.w	#7,d0
	move.w	-10(a6),d1
	sub.w	d0,d1
	cmp.w	-14(a6),d6
	blt.s	.f
	move.w	-16(a6),-(a7)
	move.w	d1,-(a7)
	move.w	-8(a6),-(a7)
	move.w	a4,-(a7)
	bra.s	.cf
.f:	clr.w	-(a7)			; below the top layers: filler $230
	move.w	d1,-(a7)
	move.w	-8(a6),-(a7)
	move.w	#$230,-(a7)
.cf:	bsr.w	ti_fast
	addq.w	#8,a7
	addq.w	#1,d6
.lc:	cmp.w	-18(a6),d6
	bcs.s	.l
.top:	move.w	-4(a6),d0		; top: stream, y - 7 h, tile bit 12
	rol.w	#4,d0
	andi.w	#1,d0
	move.w	d0,-(a7)
	move.w	-18(a6),d0
	mulu.w	#7,d0
	move.w	-10(a6),d1
	sub.w	d0,d1
	move.w	d1,-(a7)
	move.w	-8(a6),-(a7)
	move.w	-2(a6),-(a7)
	bsr.w	ti_fast
	addq.w	#8,a7
	move.w	d5,d0		; figure grids: index FX + FY
	add.w	d0,d0
	lea	TL_FY(a6),a0
	move.w	(a0,d0.w),d1
	ext.l	d1
	move.l	TL_FX(a6),d0
	add.l	d1,d0
	move.l	d0,-28(a6)
	lea	($FFB36C).l,a0
	moveq	#0,d1
	move.b	(a0,d0.l),d1
	move.w	d1,-20(a6)		; rec1 (first grid)
	lea	($FFB76C).l,a0
	moveq	#0,d6
	move.b	(a0,d0.l),d6		; rec2 (second grid), drawn first
	move.w	d4,d1			; (both kept for the overlays, TI_WREC)
	mulu.w	#20,d1
	add.w	d5,d1
	add.w	d5,d1
	lea	TI_WREC,a0
	move.b	d6,(a0,d1.w)
	move.b	-19(a6),1(a0,d1.w)
	cmpi.w	#$FF,d6
	beq.s	.r1
	move.w	d6,d0
	bsr.w	ti_frec
.r1:	move.w	-20(a6),d0
	cmpi.w	#$FF,d0
	beq.s	.nx
	bsr.w	ti_frec
	cmpi.w	#1,d1			; kind 1 in the first grid, nothing in
	bne.s	.nx			; the second: the record moves there
	cmpi.w	#$FF,d6
	bne.s	.nx
	move.l	-28(a6),d0
	lea	($FFB36C).l,a0
	move.b	#$FF,(a0,d0.l)
	lea	($FFB76C).l,a0
	move.b	-19(a6),(a0,d0.l)
.nx:	addq.w	#1,d5
	cmpi.w	#10,d5
	blt.w	.cell
	addq.w	#1,d4
	move.w	d4,TD_IROW
	cmpi.w	#10,d4
	blt.w	.row
.x:	movem.l	(a7)+,d4-d7/a3-a4
	unlk	a6
	rts
.xr:	movea.l	GRIDPTR,a1		; per row: x' = x mod W, its chunk
	move.w	TD_IRX,d1		; column and offset; figure grid
	add.w	d4,d1			; 32 ((W + x + sx) mod W)
	subq.w	#5,d1
	move.w	d1,d2
	add.w	(a1),d1
.xm:	cmp.w	(a1),d1
	blt.s	.xd
	sub.w	(a1),d1
	bra.s	.xm
.xd:	andi.l	#$FFFF,d1
	divu.w	4(a1),d1
	move.w	d1,TL_XCH(a6)
	swap	d1
	add.w	d1,d1
	move.w	d1,TL_XIN(a6)
	add.w	(a1),d2
	add.w	-24(a6),d2
	ext.l	d2
	divs.w	(a1),d2
	swap	d2
	ext.l	d2
	asl.l	#5,d2
	move.l	d2,TL_FX(a6)
	rts

;=======================================================================
; Occlusion overlays (#278). A figure is a sprite above the iso plane,
; but in the game's painter order the cells drawn after it (x > Fx, or
; x = Fx and y > Fy) cover it where they paint. For a figure whose
; target cell has such a cell close by that rises above its feet
; (ti_oneed, from the last picture's words, TI_WIN), those cells are
; drawn alone with the game's $E358 into the cleared figure corner of
; the decode buffer, positioned as the picture has them relative to the
; figure's image, and the 4x4 tiles go to a figure-cache slot (key
; $4000 | cell). The overlay is a sprite at the figure's resting place,
; just in front of it (depth + 4, lift + 4: same pixels). Drawn in the
; main loop's spare time while no render owns the buffer (ti_obuild).
; Candidates: every later cell of the picture with |dx - dy| <= 2 whose
; top is not wholly below the box (dx, dy up to 9; a tall cell far south
; still rises into it). All of them, so the overlay holds exactly what
; the picture shows of later cells there.
;=======================================================================
ti_occl:	; td_chars: d7 = char, a4 = its slide (target cell), a2 = list
	ifd	SIZE8M
	cmpi.w	#$5A71,TA_ON		; (no picture of ours to cut)
	beq.w	ti_rts
	endif
	movem.l	d0-d6/a0-a1,-(a7)
	cmpi.w	#TD_NFIG,TD_NB
	bcc.w	.out
	move.w	(a4),d4
	move.w	2(a4),d5
	move.w	d4,d6			; cell key: $8000 | (x & 63) << 6 | y & 63
	andi.w	#63,d6
	lsl.w	#6,d6
	move.w	d5,d0
	andi.w	#63,d0
	or.w	d0,d6
	ori.w	#$8000,d6
	lea	TD_OVK,a1
	adda.w	d7,a1
	adda.w	d7,a1
	move.w	(a1),d2
	move.w	d2,d0
	andi.w	#$BFFF,d0
	cmp.w	d6,d0
	beq.s	.known
	tst.w	TD_IRS			; decide on a finished picture only,
	bne.w	.out			; one figure per update
	tst.w	TD_VALID
	beq.w	.out
	tst.w	TD_OVDN
	bne.w	.out
	move.w	#1,TD_OVDN
	bsr.w	ti_oneed
	move.w	d6,d2
	tst.w	d0
	beq.s	.st
	ori.w	#$4000,d2
.st:	move.w	d2,(a1)
.known:	btst	#14,d2
	beq.w	.out
	move.w	d6,d0			; overlay key: + terrain phase (its
	andi.w	#$0FFF,d0		; water animates; both phases stay
	ori.w	#$4000,d0		; cached while standing)
	tst.w	TD_IPH
	beq.s	.k0
	ori.w	#$1000,d0
.k0:
	move.w	d0,d3
	move.w	TD_CANX,-(a7)		; cached? (lookup only)
	clr.w	TD_CANX
	bsr.w	td_img
	move.w	(a7)+,TD_CANX
	move.w	d0,-(a7)		; the figure's lift at rest, from its
	move.w	d4,d0			; cell in the picture (TD_CLK's may
	move.w	d5,d1			; still be the last cell's)
	bsr.w	ti_wword
	move.w	d0,-(a7)
	bsr.w	ti_olift
	move.w	(a7)+,d1		; + 7 as td_ilift; props bit 8 moves the
					; figure 4 px but not the ground it is
					; placed by (measured against the original)
	andi.w	#$1FF,d1
	add.w	d1,d1
	lea	DESC2,a0
	btst	#0,(a0,d1.w)
	beq.s	.n8
	subq.w	#4,d0
.n8:	addq.w	#7,d0
	move.w	d0,d1
	move.w	(a7)+,d0
	tst.w	d0
	bpl.s	.add
	tst.w	TD_OVPK			; not yet: ask the main loop
	bne.s	.out
	move.w	d4,TD_OVPX
	move.w	d5,TD_OVPY
	move.w	d1,TD_OVPL
	move.w	d3,TD_OVPK
	bra.s	.out
.add:	lsl.w	#4,d4
	addq.w	#4,d4
	move.w	d4,(a2)+		; resting place, depth + 4
	lsl.w	#4,d5
	addq.w	#4,d5
	move.w	d5,(a2)+
	move.w	d0,(a2)+
	addq.w	#4,d1			; lift + 4: the same pixels
	lsl.w	#8,d1
	addq.w	#2,d1			; kind 2: overlay, 32x32
	move.w	d1,(a2)+
	addq.w	#1,TD_NB
.out:	movem.l	(a7)+,d0-d6/a0-a1
	rts

ti_ohole:	; d2/d3 = sprite top-left on screen -> Z set if its 32x32 box
	; lies inside the hole: |x - CX| HH + |y - CY| HW <= HW HH
	movem.l	d0-d1/d4-d5,-(a7)
	moveq	#3,d5			; corners
.c:	move.w	d2,d0
	btst	#0,d5
	beq.s	.x
	add.w	#31,d0
.x:	move.w	d3,d1
	btst	#1,d5
	beq.s	.y
	add.w	#31,d1
.y:	sub.w	#TI_CX,d0
	bpl.s	.a
	neg.w	d0
.a:	mulu.w	#TI_HH,d0
	sub.w	#TI_CY,d1
	bpl.s	.b
	neg.w	d1
.b:	mulu.w	#TI_HW,d1
	add.l	d1,d0
	cmpi.l	#TI_HW*TI_HH,d0
	bhi.s	.no
	dbra	d5,.c
	cmp.w	d0,d0
	bra.s	.o
.no:	andi	#$FB,ccr
.o:	movem.l	(a7)+,d0-d1/d4-d5
	rts

ti_wword:	; d0 = cell x, d1 = y -> d0 = its word in the last picture,
	; d1 = row*20 + col*2; carry set outside the window
	sub.w	TD_IRX,d0
	addq.w	#5,d0
	cmpi.w	#10,d0
	bcc.s	.no
	sub.w	TD_IRY,d1
	addq.w	#5,d1
	cmpi.w	#10,d1
	bcc.s	.no
	mulu.w	#20,d0
	add.w	d1,d1
	add.w	d0,d1
	lea	TI_WIN,a0
	move.w	(a0,d1.w),d0		; (move clears carry)
	rts
.no:	ori	#1,ccr
	rts

ti_oneed:	; d4/d5 = figure cell -> d0 = 1 if a later cell close by
	; rises above its feet: lift - lift f > 8 (dx + dy - 1), lift =
	; 7 (h + props bit 7) + 4 props bit 8 (ti_olift)
	movem.l	d1-d3/d6-d7/a0,-(a7)
	move.w	d4,d0
	move.w	d5,d1
	bsr.s	ti_wword
	bcs.s	.no
	bsr.s	ti_olift
	move.w	d0,d3			; lift f
	moveq	#0,d6			; dx
.dx:	moveq	#-2,d7			; dy
.dy:	bsr.s	ti_ocand
	bne.s	.nx
	move.w	d4,d0
	add.w	d6,d0
	move.w	d5,d1
	add.w	d7,d1
	bsr.s	ti_wword
	bcs.s	.nx
	bsr.s	ti_olift
	sub.w	d3,d0
	ble.s	.nx
	move.w	d6,d2
	add.w	d7,d2
	subq.w	#1,d2
	asl.w	#3,d2
	cmp.w	d2,d0
	bgt.s	.yes
.nx:	addq.w	#1,d7
	cmpi.w	#10,d7
	blt.s	.dy
	addq.w	#1,d6
	cmpi.w	#10,d6
	blt.s	.dx
.no:	moveq	#0,d0
	bra.s	.out
.yes:	moveq	#1,d0
.out:	movem.l	(a7)+,d1-d3/d6-d7/a0
	rts

ti_olift:	; d0 = cell word -> d0 = its lift (uses d1, a0)
	move.w	d0,d1
	andi.w	#$1FF,d1
	add.w	d1,d1
	lea	DESC2,a0
	move.w	(a0,d1.w),d1		; props
	rol.w	#3,d0
	andi.w	#7,d0
	btst	#7,d1
	beq.s	.a
	addq.w	#1,d0
.a:	mulu.w	#TI_CU/16,d0
	btst	#8,d1
	beq.s	.b
	addq.w	#4,d0
.b:	rts

ti_ocand:	; d6 = dx, d7 = dy: Z set if a candidate (drawn later, close)
	tst.w	d6
	bne.s	.a
	tst.w	d7
	ble.s	.n			; same x: only y > Fy is later
.a:	move.w	d6,d0
	sub.w	d7,d0
	bpl.s	.b
	neg.w	d0
.b:	cmpi.w	#2,d0
	bgt.s	.n
	cmp.w	d0,d0
	rts
.n:	andi	#$FB,ccr
	rts

ti_obuild:	; main loop, spare time: draw the requested overlay
	tst.w	TD_OVPK
	beq.w	.r
	tst.w	TD_IRS			; the buffer belongs to a render
	bne.w	.r
	tst.w	TD_VALID
	beq.w	.r
	movem.l	d0-d7/a0-a6,-(a7)
	move.w	LOC,d0			; new location: drop old overlays
	cmp.w	TD_OLOC,d0
	beq.s	.lru
	move.w	d0,TD_OLOC
	lea	TD_FC,a0
	moveq	#TD_NFC-1,d1
.fl:	move.w	(a0),d0
	andi.w	#$C000,d0
	cmpi.w	#$4000,d0
	bne.s	.fn
	move.w	#$FFFF,(a0)
.fn:	addq.l	#4,a0
	dbra	d1,.fl
.lru:	lea	TD_FC,a0		; overlays in the cache: at most 4,
	move.w	TD_NFCV,d1		; so figures keep their slots
	subq.w	#1,d1
	moveq	#0,d5
.n:	move.w	(a0),d0
	andi.w	#$C000,d0
	cmpi.w	#$4000,d0
	bne.s	.n1
	addq.w	#1,d5
.n1:	addq.l	#4,a0
	dbra	d1,.n
	lea	TD_FC,a0		; least recently used slot (td_img),
	move.w	TD_NFCV,d1		; an overlay's if 4 are there
	subq.w	#1,d1
	moveq	#0,d3
	moveq	#-1,d2
	moveq	#0,d4
.l:	cmpi.w	#4,d5
	bcs.s	.l0
	move.w	(a0),d0
	andi.w	#$C000,d0
	cmpi.w	#$4000,d0
	bne.s	.l1
.l0:	cmp.w	2(a0),d2
	bls.s	.l1
	move.w	2(a0),d2
	move.w	d3,d4
.l1:	addq.l	#4,a0
	addq.w	#1,d3
	dbra	d1,.l
	move.w	d4,-(a7)		; slot
	moveq	#5-1,d1			; clear the corner (td_extract)
	lea	DECBUF+(2*36+16)*32,a0
.cr:	moveq	#32-1,d0
	movea.l	a0,a1
.cl:	clr.l	(a1)+
	dbra	d0,.cl
	lea	36*32(a0),a0
	dbra	d1,.cr
	moveq	#0,d6			; candidates in painter order
.dx:	moveq	#-2,d7
.dy:	bsr.w	ti_ocand
	bne.s	.nx
	bsr.s	ti_odraw
.nx:	addq.w	#1,d7
	cmpi.w	#10,d7
	blt.s	.dy
	addq.w	#1,d6
	cmpi.w	#10,d6
	blt.s	.dx
	move.w	(a7)+,d2		; upload, as td_extract (no VBlank
	move.w	sr,-(a7)		; VDP writes in between)
	ori.w	#$0700,sr
	move.w	d2,d0
	bsr.w	td_slot
	lsl.w	#5,d0
	bsr.w	td_vwrite
	lea	DECBUF+(2*36+16)*32,a0
	moveq	#4-1,d1
.cc:	movea.l	a0,a1
	moveq	#4-1,d3
.cr2:	moveq	#8-1,d4
	movea.l	a1,a3
.cw:	move.l	(a3)+,VDP_DATA
	dbra	d4,.cw
	lea	36*32(a1),a1
	dbra	d3,.cr2
	lea	32(a0),a0
	dbra	d1,.cc
	move.w	(a7)+,sr
	lsl.w	#2,d2
	lea	TD_FC,a0
	adda.w	d2,a0
	move.w	TD_OVPK,(a0)
	move.w	TD_STAMP,2(a0)
	clr.w	TD_OVPK
	movem.l	(a7)+,d0-d7/a0-a6
.r:	rts

ti_odraw:	; d6/d7 = dx/dy from TD_OVPX/Y: its stack and top as ti_loop
	; draws them, at x = 192 + 14 (dx - dy), y = 24 + 8 (dx + dy) +
	; lift - 7 k (the figure's image is at 192, 16)
	movem.l	d6-d7,-(a7)
	move.w	TD_OVPX,d0
	add.w	d6,d0
	move.w	TD_OVPY,d1
	add.w	d7,d1
	bsr.w	ti_wword
	bcs.w	.out
	move.w	d1,d5			; window offset row*20 + col*2
	movea.w	d1,a2
	move.w	d0,d4			; word
	move.w	d6,d0
	sub.w	d7,d0
	mulu.w	#14,d0
	add.w	#192,d0
	movea.w	d0,a5			; X
	move.w	d6,d0
	add.w	d7,d0
	asl.w	#3,d0
	add.w	TD_OVPL,d0
	add.w	#24,d0
	movea.w	d0,a6			; Y of layer 0
	move.w	d4,d2
	andi.w	#$1FF,d2
	move.w	d2,d0
	add.w	d0,d0
	lea	DESC2,a0
	move.w	(a0,d0.w),d3		; props
	tst.w	TD_IPH			; terrain phase of the picture
	beq.s	.ph
	btst	#9,d3
	beq.s	.p1
	addq.w	#1,d2
.p1:	btst	#6,d3
	beq.s	.ph
	subq.w	#1,d2
.ph:	movea.w	d2,a4			; stream
	move.w	d4,d6
	rol.w	#3,d6
	andi.w	#7,d6			; h
	move.w	d6,d0			; top wholly below the box: nothing
	mulu.w	#7,d0
	move.w	a6,d1
	sub.w	d0,d1
	cmpi.w	#48,d1			; (its records may still rise into it)
	bge.w	.recs
	tst.w	d6
	beq.w	.top
	move.w	d5,d0			; stack: window edge row / column, or
	cmpi.w	#9*20,d0		; tile bit 9 (as ti_loop)
	bcc.s	.stk
	andi.l	#$FFFF,d0
	divu.w	#20,d0
	swap	d0
	cmpi.w	#18,d0
	beq.s	.stk
	btst	#9,d4
	beq.w	.top
.stk:	btst	#5,d3
	bne.s	.own
	andi.w	#$1F,d3			; filler $22F + props & $1F
	add.w	#$22F,d3
	movea.w	d3,a3
	add.w	d3,d3
	lea	DESC2,a0
	move.w	(a0,d3.w),d1
	move.w	d1,d2
	andi.w	#$1F,d2
	move.w	d6,d7
	sub.w	d2,d7			; e
	moveq	#0,d5
	btst	#5,d1
	beq.s	.lp
	move.w	d4,d5
	rol.w	#4,d5
	andi.w	#1,d5
	bra.s	.lp
.own:	movea.w	a4,a3
	andi.w	#$1F,d3
	move.w	d6,d7
	sub.w	d3,d7
	move.w	d4,d5
	rol.w	#4,d5
	andi.w	#1,d5
.lp:	moveq	#0,d3			; layer k
	bra.s	.lc
.l:	move.w	d3,d0
	mulu.w	#7,d0
	move.w	a6,d2
	sub.w	d0,d2			; y
	move.w	a5,d1			; x
	move.w	a3,d0
	movea.w	d5,a0
	cmp.w	d7,d3
	bge.s	.cf
	move.w	#$230,d0		; below the top layers: filler $230
	suba.l	a0,a0
.cf:	bsr.w	ti_e3
	addq.w	#1,d3
.lc:	cmp.w	d6,d3
	bcs.s	.l
.top:	move.w	d6,d0			; top: stream, y - 7 h, tile bit 12
	mulu.w	#7,d0
	move.w	a6,d2
	sub.w	d0,d2
	move.w	a5,d1
	rol.w	#4,d4
	andi.w	#1,d4
	movea.w	d4,a0
	move.w	a4,d0
	bsr.w	ti_e3
.recs:	move.w	TD_OVPX,d0		; its records (kinds 2 / 3: buildings,
	add.w	2(a7),d0		; objects), as ti_frec: L = -lift
	move.w	TD_OVPY,d1
	add.w	6(a7),d1
	bsr.w	ti_wword
	bsr.w	ti_olift
	neg.w	d0
	move.w	d0,d3
	lea	TI_WREC,a0
	moveq	#0,d0
	move.b	(a0,a2.w),d0		; second grid first
	bsr.s	ti_orec
	moveq	#0,d0
	move.b	1(a0,a2.w),d0
	bsr.s	ti_orec
.out:	movem.l	(a7)+,d6-d7
	rts

ti_orec:	; d0 = record ($FF none), a5 = X, a6 = Y, d3 = L; all kept
	cmpi.w	#$FF,d0
	beq.s	.r
	movem.l	d0-d7/a0-a6,-(a7)
	mulu.w	#12,d0
	add.l	#$FFB0CC,d0
	movea.l	d0,a0
	move.w	10(a0),d1
	cmpi.w	#2,d1
	beq.s	.k
	cmpi.w	#3,d1
	bne.s	.o
.k:	move.w	d1,-(a7)
	move.w	d3,-(a7)
	move.w	a6,-(a7)
	move.w	a5,-(a7)
	move.l	a0,-(a7)
	cmpi.w	#2,d1
	bne.s	.an
	jsr	($0232AC).l		; map_tile_at_offset
	bra.s	.p
.an:	jsr	($0232D2).l		; map_animated_tile
.p:	lea	12(a7),a7
.o:	movem.l	(a7)+,d0-d7/a0-a6
.r:	rts

ti_e3:	; $E358(stream d0, x d1, y d2, flag a0), all registers kept (the
	; game's code keeps only d4-d7/a3-a4 that it uses)
	movem.l	d0-d7/a0-a6,-(a7)
	move.w	a0,-(a7)
	move.w	d2,-(a7)
	move.w	d1,-(a7)
	move.w	d0,-(a7)
	jsr	($00E358).l
	addq.w	#8,a7
	movem.l	(a7)+,d0-d7/a0-a6
	rts

ti_frec:	; d0 = record number, a6 = ti_loop's frame -> d1 = its kind;
	; kinds 2 / 3 drawn (map_tile_at_offset / map_animated_tile)
	mulu.w	#12,d0
	add.l	#$FFB0CC,d0
	movea.l	d0,a0
	move.w	10(a0),d1
	cmpi.w	#2,d1
	beq.s	.k
	cmpi.w	#3,d1
	bne.s	.o
.k:	move.w	d1,-(a7)
	move.w	-12(a6),-(a7)		; (record, x, y, L) as the game
	move.w	-10(a6),-(a7)
	move.w	-8(a6),-(a7)
	move.l	a0,-(a7)
	cmpi.w	#2,d1
	bne.s	.an
	jsr	($0232AC).l		; map_tile_at_offset
	bra.s	.p
.an:	jsr	($0232D2).l		; map_animated_tile
.p:	lea	10(a7),a7
	move.w	(a7)+,d1
.o:	rts

	ifd	VERIFY283
ti_vsum:	; -> d0 = sum of the decode buffer's longs; per 8-line row
	; sums to (a1) (23 longs)
	movem.l	d2-d3,-(a7)
	lea	DECBUF,a0
	moveq	#0,d0
	moveq	#23-1,d3
.r:	moveq	#0,d2
	move.w	#8*144/4-1,d1
.s:	add.l	(a0)+,d2
	rol.l	#1,d2
	dbra	d1,.s
	move.l	d2,(a1)+
	add.l	d2,d0
	rol.l	#3,d0
	dbra	d3,.r
	movem.l	(a7)+,d2-d3
	rts
ti_vdif:	; rows whose sums differ (map_chunk_pos's just written after
	; ours: sums again) -> TD_VDIF mask, TD_VDIF+4/6 = IRX/IRY
	movem.l	d2-d3,-(a7)
	lea	DECBUF,a0
	lea	TD_VROW,a1
	moveq	#0,d3
	moveq	#0,d1
.r:	moveq	#0,d2
	move.w	#8*144/4-1,d0
.s:	add.l	(a0)+,d2
	rol.l	#1,d2
	dbra	d0,.s
	cmp.l	(a1)+,d2
	beq.s	.e
	bset	d1,d3
.e:	addq.w	#1,d1
	cmpi.w	#23,d1
	bcs.s	.r
	move.l	d3,TD_VDIF
	move.w	TD_IRX,TD_VDIF+4
	move.w	TD_IRY,TD_VDIF+6
	movem.l	(a7)+,d2-d3
	rts
	endif
	endif

ti_ccr:
	ifd	SIZE2M
	tst.w	TD_REND
	beq.w	.orig
	movem.l	d2-d3/a2,-(a7)		; args at 16(a7): x, y
	movea.l	GRIDPTR,a2		; +0 W, +2 H, +4 E, +6 chunks per row
	move.w	16(a7),d0
	add.w	(a2),d0
.mx:	cmp.w	(a2),d0
	blt.s	.my0
	sub.w	(a2),d0
	bra.s	.mx
.my0:	move.w	18(a7),d1
	add.w	2(a2),d1
.my:	cmp.w	2(a2),d1
	blt.s	.dv
	sub.w	2(a2),d1
	bra.s	.my
.dv:	andi.l	#$FFFF,d0		; x' % E : x' / E
	divu.w	4(a2),d0
	andi.l	#$FFFF,d1		; y' % E : y' / E
	divu.w	4(a2),d1
	move.w	d1,d2
	mulu.w	6(a2),d2
	add.w	d0,d2
	cmpi.w	#$FFFF,LOC
	beq.s	.b
	add.w	LOC,d2
	add.w	#$4D,d2
.b:	moveq	#0,d3
	move.w	d2,d3
	lsl.l	#2,d3
	lea	($FFA896).l,a0		; chunk buffer pointers
	move.l	(a0,d3.l),d3
	bne.s	.have
	movem.l	d0-d1,-(a7)
	move.w	d2,-(a7)
	jsr	($019692).l		; map_chunk_load
	addq.w	#2,a7
	movem.l	(a7)+,d0-d1
	moveq	#0,d3
	move.w	d2,d3
	lsl.l	#2,d3
	lea	($FFA896).l,a0
	move.l	(a0,d3.l),d3
.have:	swap	d0
	swap	d1
	mulu.w	4(a2),d1
	add.w	d0,d1
	add.w	d1,d1
	movea.l	d3,a0
	move.w	(a0,d1.w),($FF0248).l
	lea	($FF0248).l,a0
	move.l	a0,d0
	movem.l	(a7)+,d2-d3/a2
	move.l	(a7)+,(a7)		; drop the args (the replaced addq)
	rts
	endif
.orig:	move.l	4(a7),-(a7)
	jsr	($01C176).l		; map_chunk_cache_read
	addq.w	#4,a7
	move.l	(a7)+,(a7)
	rts
ti_fend:

ti_late:	; -> Z clear if this tick has < 1 frame left (and limits apply);
	; the render checks it per cell, the commit per row (< 0.5 frame)
	ifd	NOLIMIT			; (debug: CPU per picture)
	bra.s	.no
	endif
	tst.w	TD_INOB
	bne.s	.no
	move.w	FRAME,d0
	sub.w	TD_TICKFR,d0
	addq.w	#1,d0
	cmp.w	TD_PERIOD,d0
	bcc.s	.yes
.no:	moveq	#0,d0
	rts
.yes:	moveq	#1,d0
	rts

; td_iso_cancel — drop a render in progress (scene change, view off).
td_iso_cancel:
	cmpi.w	#1,TD_IRS
	bne.s	.c
	move.w	TD_ISH,d5
	neg.w	d5
	bsr.w	ti_xshift
.c:	clr.w	TD_IRS
	clr.w	TD_IREQ
	clr.w	TD_REND
	clr.w	TD_ICOLR
	rts

; ti_mso — map_chunk_pos's `jsr map_scroll_offset` (+ the removed
; `addq #4,a7; moveq #0,d4`): row d4 starts at TD_IROW while we render.
ti_mso:
	move.l	4(a7),-(a7)
	jsr	($020D58).l		; map_scroll_offset
	addq.w	#4,a7
	moveq	#0,d4
	tst.w	TD_REND
	beq.s	.r
	move.w	TD_IROW,d4
.r:	movea.l	(a7)+,a0		; drop the caller's argument
	addq.w	#4,a7
	jmp	(a0)

; ti_cell — map_chunk_pos's cell head (`move.w d4,d0; add.w 8(a6),d0`,
; $01BA66): while we render, a resumed row starts at the saved column,
; and the render stops before a cell when the tick's time is up (unwind
; to the epilogue at $1C0E4; td_iso_render resumes at TD_IROW/TD_ICOL).
ti_cell:
	tst.w	TD_REND
	beq.s	.go
	tst.w	TD_ICOLR
	beq.s	.t
	move.w	TD_ICOL,d5
	clr.w	TD_ICOLR
.t:	bsr.w	ti_late
	beq.s	.go
	move.w	d4,TD_IROW
	move.w	d5,TD_ICOL
	move.w	#1,TD_ICOLR
	move.w	#1,TD_IBAIL
	addq.w	#4,a7			; drop our return: out of the cell loop
	jmp	($01C0E4).l
.go:	move.w	d4,d0
	add.w	8(a6),d0
	rts

; ti_row — map_chunk_pos's outer row step (`addq #1,d4; cmp #10,d4`):
; while we render, stop after a row when the tick's time is up (unwind
; to its epilogue at $1C0E4; td_iso_render resumes at TD_IROW).
ti_row:
	addq.w	#1,d4
	tst.w	TD_REND
	beq.s	.c
	move.w	d4,TD_IROW
	cmpi.w	#10,d4
	bcc.s	.c
	move.w	d0,-(a7)
	bsr.w	ti_late
	movem.w	(a7)+,d0		; (keeps the flags of ti_late)
	beq.s	.c
	move.w	#1,TD_IBAIL
	addq.w	#4,a7			; drop our return: out of the row loop
	jmp	($01C0E4).l		; (no spell step), back to td_iso_render
.c:	cmpi.w	#10,d4
	rts

;=======================================================================
; td_iso_commit — the bitmap to Plane B at global tile positions, rows
; TD_IROW.. while the tick has time. Only the columns that can show
; through the hole (ti_crow); each tile: blank -> void word, else a
; 16-bit hash -> pool slot (ti_pool); the rest of the plane row is void.
; The interrupt is masked only around VDP address/data sequences, so
; the VBlank glide keeps running (range listed in td_vwl).
;=======================================================================
ti_cstart:
td_iso_commit:
	movem.l	d2-d7/a2-a6,-(a7)
	moveq	#32,d2			; tile step and line stride: tiled
	movea.w	#4,a2
	ifd	SIZE2M
	tst.w	TD_ILIN
	beq.s	.lay
	moveq	#4,d2			; linear bitmap: 144-byte lines
	movea.w	#144,a2
	endif
.lay:	move.w	TD_IROW,d7		; bitmap row
.row:	cmpi.w	#23,d7
	bcc.w	.done
	bsr.w	ti_late
	bne.w	.done
	lea	ti_crow(pc),a0		; only the columns that can show
	move.w	d7,d0			; through the hole (ti_crow)
	add.w	d0,d0
	moveq	#0,d4
	move.b	(a0,d0.w),d4		; first column
	moveq	#0,d5
	move.b	1(a0,d0.w),d5
	sub.w	d4,d5
	addq.w	#1,d5			; count (0: none)
	bgt.s	.hv
	ifd	PAGES
	cmpi.w	#2,TD_PG		; (a later page leaves such a row)
	bcc.w	.vnx
	endif
	bra.w	.vrow
.hv:	bsr.w	ti_oldrow		; a6 -> the plane's name at column 1
	move.w	d7,d0			; a3 = tile (row, first column)
	tst.w	TD_ILIN
	bne.s	.lin
	mulu.w	#36,d0
	add.w	d4,d0
	lsl.l	#5,d0
	bra.s	.ta
.lin:	mulu.w	#8*144,d0
	move.w	d4,d1
	add.w	d1,d1
	add.w	d1,d1
	add.w	d1,d0
.ta:	lea	DECBUF,a3
	adda.l	d0,a3
	lea	TD_NBUF,a4
	move.w	d5,d6
	subq.w	#1,d6
.til:	movea.l	a3,a0			; gather + hash the tile (into TD_TT)
	lea	TD_TT,a1
	moveq	#0,d0			; hash (0 only for a blank tile)
	rept	8
	move.l	(a0),d3
	adda.l	a2,a0
	move.l	d3,(a1)+
	rol.l	#5,d0
	eor.l	d3,d0
	endr
	tst.l	d0
	bne.s	.nb
	move.w	TD_BASE,d0		; blank: void (parchment)
	add.w	#256+$2000,d0
	ifd	PAGES
	cmpi.w	#2,TD_PG		; (a later page keeps what is there)
	bcs.s	.put
	move.w	(a6),d0
	endif
	bra.s	.put
.nb:	move.l	d0,d1			; fold to 16 bits
	swap	d1
	eor.w	d1,d0
	bsr.w	ti_reuse		; the same tile already at this place?
	beq.s	.put
	bsr.w	ti_pool
.put:	move.w	d0,(a4)+
	addq.l	#2,a6
	adda.w	d2,a3
	dbra	d6,.til
.vrow:	bsr.w	ti_rowput
.vnx:	addq.w	#1,d7
	cmpi.w	#23,d7			; picture done: the 9 plane rows below it
	bcs.w	.row			; void too (under the HUD's text)
	ifd	PAGES
	cmpi.w	#2,TD_PG		; (not with a room's later pages)
	bcs.s	.v1
	moveq	#23,d7
	bra.w	.done
.v1:
	endif
	moveq	#0,d5
.vr:	bsr.w	ti_rowput
	addq.w	#1,d7
	cmpi.w	#32,d7
	bcs.s	.vr
	moveq	#23,d7
.done:	move.w	d7,TD_IROW
	movem.l	(a7)+,d2-d7/a2-a6
	rts

ti_oldrow:	; TD_OLD <- plane row (INY + d7) & 31, twice (no wrap);
	; a6 -> its word at column (INX + d4) & 63
	lea	TD_OLD,a6
	move.w	TD_INY,d0
	add.w	d7,d0
	andi.w	#31,d0
	lsl.w	#7,d0
	bsr.w	td_vcmd
	move.w	sr,-(a7)
	ori.w	#$0700,sr
	move.l	d0,VDP_CTRL
	moveq	#32-1,d1
.r:	move.l	VDP_DATA,d0
	move.l	d0,128(a6)
	move.l	d0,(a6)+
	dbra	d1,.r
	move.w	(a7)+,sr
	lea	TD_OLD,a6
	move.w	TD_INX,d0
	add.w	d4,d0
	andi.w	#63,d0
	add.w	d0,d0
	adda.w	d0,a6
	rts

ti_reuse:	; d0.w = hash; (a6) = the name now at this plane place. If it
	; is a pool slot holding this hash: Z set, d0 = that name, slot
	; marked in use by this render; else Z clear, d0 kept. RAM only (VRAM
	; reads stall in active display): a wrong match needs the place's
	; tile to change AND a 16-bit hash collision; a scene's first
	; picture (TD_INOB) always goes through ti_pool's VRAM check.
	tst.w	TD_INOB
	bne.s	.no
	move.w	(a6),d1
	sub.w	TD_BASE,d1
	cmpi.w	#256,d1
	bcs.s	.s
	cmpi.w	#TI_POOLB,d1
	bcs.s	.no
	cmp.w	TD_PEND,d1
	bcc.s	.no
	sub.w	#TI_POOLB-256,d1
.s:	move.l	a0,-(a7)
	lea	TI_PHASH,a0
	add.w	d1,d1
	cmp.w	(a0,d1.w),d0
	bne.s	.ne
	lsr.w	#1,d1
	lea	TI_PGEN,a0
	move.b	TD_IGEN+1,(a0,d1.w)	; in use by this render
	movea.l	(a7)+,a0
	move.w	(a6),d0
	cmp.w	d0,d0			; Z
	rts
.ne:	movea.l	(a7)+,a0
.no:	moveq	#1,d1			; Z clear
	rts

ti_pool:	; d0.w = hash, TD_TT = tile -> d0.w = name word. 24-slot window
	; from hash * (N - 24) / 65536 (no wrap): a hash match is checked against
	; the slot's tile in VRAM; a miss takes the window's oldest slot
	; not used by this render (age 1 = the previous render: last resort).
	movem.l	d1-d6/a0-a2,-(a7)
	move.w	d0,d4
	moveq	#0,d1
	move.w	d4,d1
	mulu.w	TD_PSL24,d1		; first slot = hash * (N - 24) / 65536
	swap	d1
	lea	TI_PHASH,a1
	move.w	d1,d0
	add.w	d0,d0
	lea	(a1,d0.w),a0
	move.w	TD_PWM1,d2
.f:	cmp.w	(a0)+,d4
	dbeq	d2,.f
	bne.s	.miss
	move.l	a0,d1			; slot = (a0 - 2 - a1) / 2
	sub.l	a1,d1
	subq.l	#2,d1
	lsr.l	#1,d1
	bsr.w	ti_same
	beq.s	.hit
	subq.w	#1,d2			; another tile with this hash: go on
	bpl.s	.f
.miss:	lea	TI_PGEN,a2		; first slot in the window not used by
	move.w	TD_IGEN,d3		; this render or the previous one
	moveq	#0,d1
	move.w	d4,d1
	mulu.w	TD_PSL24,d1
	swap	d1
	lea	(a2,d1.w),a0
	move.w	TD_PWM1,d2
.q:	move.b	d3,d6
	sub.b	(a0)+,d6
	cmpi.b	#2,d6
	dbcc	d2,.q
	bcs.s	.old
	move.l	a0,d1			; slot = a0 - 1 - TI_PGEN
	sub.l	a2,d1
	subq.w	#1,d1
	bra.s	.got
.old:	moveq	#-1,d5			; all recent: the oldest of them
	moveq	#0,d0			; its age
	move.w	TD_PWM1,d2
	moveq	#0,d1
	move.w	d4,d1
	mulu.w	TD_PSL24,d1
	swap	d1
.a:	move.b	d3,d6
	sub.b	(a2,d1.w),d6
	cmp.b	d0,d6
	bls.s	.an
	move.b	d6,d0
	move.w	d1,d5
.an:	addq.w	#1,d1
	dbra	d2,.a
	tst.w	d5
	bmi.s	.full
	move.w	d5,d1
.got:	move.w	d1,d2
	add.w	d2,d2
	move.w	d4,(a1,d2.w)
	bsr.w	ti_upload
.hit:	lea	TI_PGEN,a2
	move.b	TD_IGEN+1,(a2,d1.w)	; in use by this render
	bsr.w	ti_stile
	bra.s	.out
.full:	move.w	TD_BASE,d0		; pool full: parchment
	add.w	#256+$2000,d0
.out:	movem.l	(a7)+,d1-d6/a0-a2
	rts

ti_same:	; slot d1's VRAM tile == the 32 bytes at TD_TT -> Z
	movem.l	d0/a0,-(a7)
	bsr.w	ti_stile
	lsl.w	#5,d0
	bsr.w	td_vcmd
	lea	TD_TT,a0
	move.w	sr,-(a7)
	ori.w	#$0700,sr
	move.l	d0,VDP_CTRL
	rept	8
	move.l	VDP_DATA,d0
	cmp.l	(a0)+,d0
	bne.w	.x
	endr
.x:	sne	d0			; $FF: different
	move.w	(a7)+,sr
	tst.b	d0			; Z: the same tile
	movem.l	(a7)+,d0/a0
	rts

ti_stile:	; d1 = slot -> d0 = tile index
	move.w	d1,d0
	cmpi.w	#256,d0
	bcs.s	.a
	add.w	#TI_POOLB-256,d0
.a:	add.w	TD_BASE,d0
	rts

ti_upload:	; slot d1 <- the 32 bytes at TD_TT
	bsr.s	ti_stile
	lsl.w	#5,d0
	bsr.w	td_vcmd
	ori.l	#$40000000,d0
	lea	TD_TT,a0
	move.w	sr,-(a7)
	ori.w	#$0700,sr
	move.l	d0,VDP_CTRL
	rept	8
	move.l	(a0)+,VDP_DATA
	endr
	move.w	(a7)+,sr
	rts

ti_rowput:	; plane row (INY + d7) & 31: void, with the d5 words built at
	; TD_NBUF placed at columns (INX + d4 + k) & 63. Only what differs
	; from the plane is written (VDP writes stall in active display):
	; a void row known void (TD_VMASK) not at all, a row with tiles word
	; by word against TD_OLD (ti_oldrow read it for this row).
	movem.l	d2-d3/a1,-(a7)
	lea	TD_NAMES,a0		; row: void, then the names at their
	move.w	TD_BASE,d2		; columns (wrapping at 64)
	add.w	#256+$2000,d2
	move.w	d2,d0
	swap	d2
	move.w	d0,d2
	moveq	#8-1,d0
.v:	move.l	d2,(a0)+
	move.l	d2,(a0)+
	move.l	d2,(a0)+
	move.l	d2,(a0)+
	dbra	d0,.v
	lea	-128(a0),a0
	ifd	PAGES
	cmpi.w	#2,TD_PG		; a later page of a room: the row as it
	bcs.s	.nov			; is, not void
	lea	TD_OLD,a1
	moveq	#32-1,d0
.co:	move.l	(a1)+,(a0)+
	dbra	d0,.co
	lea	-128(a0),a0
.nov:
	endif
	lea	TD_NBUF,a1		; the names (TD_NBUF)
	move.w	TD_INX,d1
	add.w	d4,d1
	andi.w	#63,d1
	add.w	d1,d1
	move.w	d5,d0
	bra.s	.nc
.n:	move.w	(a1)+,(a0,d1.w)
	addq.w	#2,d1
	andi.w	#126,d1
.nc:	dbra	d0,.n
	move.w	TD_INY,d3
	add.w	d7,d3
	andi.w	#31,d3
	tst.w	d5
	bne.s	.diff
	move.l	TD_VMASK,d0		; all void: skip if it is already
	bset	d3,d0
	bne.s	.out
	move.l	d0,TD_VMASK
	lsl.w	#7,d3
	move.w	d3,d0
	move.w	sr,-(a7)
	ori.w	#$0700,sr
	bsr.w	td_vwrite
	moveq	#32-1,d0
.w:	move.l	(a0)+,VDP_DATA
	dbra	d0,.w
	move.w	(a7)+,sr
	bra.s	.out
.diff:	move.l	TD_VMASK,d0
	bclr	d3,d0
	move.l	d0,TD_VMASK
	lsl.w	#7,d3			; row's VRAM address
	lea	TD_OLD,a1
	moveq	#64,d2			; words left
.d:	subq.w	#1,d2
	bmi.s	.out
	cmpm.w	(a0)+,(a1)+
	beq.s	.d
	moveq	#63,d0			; a run of changed words from here
	sub.w	d2,d0
	add.w	d0,d0
	add.w	d3,d0
	move.w	sr,-(a7)
	ori.w	#$0700,sr
	bsr.w	td_vwrite
	move.w	-2(a0),VDP_DATA
.r:	subq.w	#1,d2
	bmi.s	.re
	cmpm.w	(a0)+,(a1)+
	beq.s	.re
	move.w	-2(a0),VDP_DATA
	bra.s	.r
.re:	move.w	(a7)+,sr
	tst.w	d2
	bpl.s	.d
.out:	movem.l	(a7)+,d2-d3/a1
	rts
ti_cend:

;=======================================================================
; ti_cfg — pool size and figure-cache slots for the scene (#270): rooms
; (<= ~460 distinct tiles per render, many figures) lend the pool's last
; 128 tiles to 8 more figure images; the overworld keeps the whole pool.
; On a change: pool and figure cache emptied, plane rows not known void.
;=======================================================================
ti_cfg:
	move.w	#TI_NSLOT,d0
	moveq	#TI_NFC,d1
	ifd	PAGES
	tst.w	TD_PG			; a room built whole needs the whole pool
	bne.s	.c
	endif
	cmpi.w	#2,MODE
	bne.s	.c
	move.w	#TI_NSLOTR,d0
	moveq	#TI_NFCR,d1
.c:	moveq	#24-1,d2
	ifd	PAGES
	tst.w	TD_PG
	beq.s	.c1
	moveq	#96-1,d2
.c1:
	endif
	cmp.w	TD_PSLOT,d0
	bne.s	.cn
	cmp.w	TD_PWM1,d2
	beq.s	.x
.cn:	move.w	d0,TD_PSLOT
	move.w	d2,TD_PWM1
	move.w	d1,TD_NFCV
	move.w	d0,d1
	sub.w	d2,d1
	subq.w	#1,d1
	move.w	d1,TD_PSL24
	add.w	#TI_POOLB-256,d0
	move.w	d0,TD_PEND
	lea	TI_PHASH,a0		; pool: every slot dead (age 0 vs
	move.w	#(TI_NSLOT*3+1)/2-1,d0	; render 2 on)
.h:	clr.w	(a0)+
	dbra	d0,.h
	move.w	#1,TD_IGEN
	lea	TD_FC,a0
	moveq	#TD_NFC-1,d0
.f:	move.l	#$FFFF0000,(a0)+
	dbra	d0,.f
	clr.l	TD_VMASK
.x:	rts

;=======================================================================
; Iso tiles: pool reset, void + blobs, frame edge tiles, figure cache.
;=======================================================================
td_iso_load:
	move.w	TD_BASE,d0		; void + blob tiles
	add.w	#256,d0
	lsl.w	#5,d0
	bsr.w	td_vwrite
	lea	VDP_DATA,a0
	suba.l	a1,a1
	bsr.w	td_blobs
	move.w	TD_BASE,d0		; edge tiles: bit 1 -> colour 12
	add.w	#TI_EDGE,d0
	lsl.w	#5,d0
	bsr.w	td_vwrite
	lea	ti_etil(pc),a0
	move.w	#TI_NEDGE*8-1,d1
.e:	move.b	(a0)+,d2
	moveq	#0,d0
	moveq	#8-1,d3
.b:	lsl.l	#4,d0
	add.b	d2,d2
	bcc.s	.z
	ori.b	#$C,d0
.z:	dbra	d3,.b
	move.l	d0,VDP_DATA
	dbra	d1,.e
	clr.w	TD_PSLOT		; pool size and figure slots by scene
	bsr.w	ti_cfg
	moveq	#0,d0			; plane: all void (no priority bits
	bsr.w	td_vwrite		; left over from the top-down's tint)
	move.w	TD_BASE,d0
	add.w	#256+$2000,d0
	move.w	#64*32-1,d1
.v:	move.w	d0,VDP_DATA
	dbra	d1,.v
	move.w	#1,TD_TILES
	clr.w	TD_VALID
	move.w	#$8000,TD_ICX
	moveq	#-1,d0
	move.l	d0,TD_VMASK		; every plane row void
	rts

td_iso_check:				; clears TD_TILES if overwritten
	tst.w	TD_TILES
	beq.s	.out
	move.w	TD_BASE,d0		; row 4 of blob tile 0
	add.w	#257,d0
	lsl.w	#5,d0
	add.w	#16,d0
	bsr.w	td_vread
	cmpi.w	#$0DDE,d0
	beq.s	.out
	clr.w	TD_TILES
.out:	rts

;=======================================================================
; td_iso_winfix — once per tick: every window cell that is blank, a
; room-bitmap word or a frame word gets the frame word of its place
; (TD_UNFR: the blank, to take the frame off).
;=======================================================================
td_iso_winfix:
	movem.l	d2-d6/a2-a3,-(a7)
	ifd	SIZE2M
	bsr.w	ti_artchk
	endif
	move.w	#1,TD_INWF
	moveq	#0,d6			; row
	tst.w	TD_UNFR
	beq.s	.row
	bsr.w	ti_erow			; (the frame off: every row the same)
.row:	tst.w	TD_UNFR
	bne.s	.r0
	bsr.w	td_poll_vb
.r0:	bsr.w	ta_barrow
	beq.w	.nr
	move.w	d6,d0
	lsl.w	#7,d0
	add.w	#$1000,d0
	move.w	d0,d5
	bsr.w	td_vcmd
	lea	TD_WROW,a2
	moveq	#20-1,d1
	move.w	sr,-(a7)
	ori.w	#$0700,sr
	move.l	d0,VDP_CTRL
.rd:	move.l	VDP_DATA,(a2)+		; (two words a read)
	dbra	d1,.rd
	move.w	(a7)+,sr
	tst.w	TD_UNFR
	bne.s	.ne
	bsr.w	ti_erow			; the row's frame words (TD_EROW)
.ne:	lea	TD_WROW,a2
	lea	TD_EROW,a3
	moveq	#0,d4
.col:	move.l	(a2)+,d0		; as it should be: two cells, one
	cmp.l	(a3)+,d0		; compare (most cells; per-cell table
	beq.s	.n2			; walks made the scan 6-9 frames, #289)
	subq.l	#4,a2
	subq.l	#4,a3
	bsr.s	.cell
	bsr.s	.cell
	bra.s	.nn
.n2:	addq.w	#2,d4
.nn:	cmpi.w	#40,d4
	bcs.s	.col
	bra.s	.nr
.cell:	move.w	(a2)+,d0
	move.w	(a3)+,d3
	cmp.w	d3,d0
	beq.s	.nx
	bsr.s	ti_blankish
	bne.s	.nx
	move.w	d4,d0
	add.w	d0,d0
	add.w	d5,d0
	move.w	sr,-(a7)
	ori.w	#$0700,sr
	bsr.w	td_vwrite
	move.w	d3,VDP_DATA
	move.w	(a7)+,sr
.nx:	addq.w	#1,d4
	rts
.nr:	addq.w	#1,d6
	cmpi.w	#28,d6
	bcs.w	.row
	clr.w	TD_INWF
	movem.l	(a7)+,d2-d6/a2-a3
	rts
ti_wend:

ti_blankish:	; d0 = window word -> Z set if it is ours to (re)write
	movem.l	d0-d1,-(a7)
	move.w	d0,d1
	sub.w	FONTBLK,d1
	andi.w	#$7FF,d1
	beq.w	.y
	ifd	SIZE8M
	cmpi.w	#$5A71,TA_ON		; pre-drawn: nothing of the game's own
	bne.s	.nt			; picture stays in the window, only
	move.w	d0,d1			; text (the font) and the portrait
	andi.w	#$7FF,d1		; (874-909)
	sub.w	FONTBLK,d1
	cmpi.w	#100,d1
	bcs.s	.kn
	move.w	d0,d1
	andi.w	#$7FF,d1
	sub.w	#874,d1
	cmpi.w	#36,d1
	bcs.s	.kn
	bra.w	.y
.kn:	moveq	#1,d1			; (keep)
	movem.l	(a7)+,d0-d1
	rts
.nt:
	endif
	move.w	d0,d1
	andi.w	#$F800,d1
	beq.w	.room
	ifd	SIZE2M
	cmpi.w	#$2000,d1		; frame art: palette 1, rec 6's tiles
	bcs.s	.na			; (any flips)
	cmpi.w	#$3800,d1
	bhi.s	.na
	move.w	d0,d1
	andi.w	#$7FF,d1
	sub.w	#TI_ARTB&$7FF,d1
	cmpi.w	#438,d1
	bcs.w	.y
.na:	move.w	d0,d1
	andi.w	#$F800,d1
	endif
	cmpi.w	#$2000,d1		; palette 1, no flags: a frame word?
	bne.s	.n
	andi.w	#$7FF,d0
	sub.w	TD_BASE,d0
	cmpi.w	#256,d0
	beq.w	.y
	sub.w	#TI_EDGE,d0
	cmpi.w	#TI_NEDGE,d0
	bcs.w	.y
	bra.s	.n
.room:
	ifd	SIZE8M
	cmpi.w	#$5A71,TA_ON		; pre-drawn: a word on one of our
	bne.s	.rm			; slot tiles is the game's picture
	andi.w	#$7FF,d0		; (shows our tiles, not its own); on
	beq.w	.y			; tile 0 too (our plane table there)
	cmpi.w	#436,d0
	bcs.s	.rb
	cmpi.w	#874,d0
	bcs.w	.y
	cmpi.w	#1834,d0
	bcs.s	.rb
	cmpi.w	#1974,d0
	bcs.w	.y
.rb:	sub.w	TD_BASE,d0
	cmpi.w	#64,d0
	bcs.s	.rm0
	cmpi.w	#273,d0
	bcs.w	.y
	cmpi.w	#401,d0
	bcs.s	.rm0
	cmpi.w	#828,d0
	bcs.w	.y
.rm0:	move.l	(a7),d0
.rm:
	endif
	sub.w	BANKBASE,d0
	cmpi.w	#828,d0
	bcs.w	.y
.n:	moveq	#1,d1
	bra.s	.o
.y:	moveq	#0,d1
.o:	movem.l	(a7)+,d0-d1
	rts

ti_erow:	; d6 = window row -> TD_EROW = its 40 frame words (ti_frameword's
	; for every column; all transparent while the frame comes off)
	movem.l	d1-d3/a0-a1,-(a7)
	lea	TD_EROW,a1
	move.w	TD_BASE,d0		; parchment
	add.w	#256+$2000,d0
	tst.w	TD_UNFR
	beq.s	.f
	move.w	FONTBLK,d0
.f:	moveq	#40-1,d1
.p:	move.w	d0,(a1)+
	dbra	d1,.p
	tst.w	TD_UNFR
	bne.w	.o
	lea	-80(a1),a1
	ifd	SIZE2M
	tst.w	TD_ARTOK		; the original's frame art (rec 9)
	beq.s	.na			; where it is not its transparent land
	move.w	d6,d0
	mulu.w	#80,d0
	lea	ti_art(pc),a0
	adda.w	d0,a0
	moveq	#40-1,d1
.a:	move.w	(a0)+,d0
	move.w	d0,d2
	andi.w	#$7FF,d2
	cmpi.w	#TI_ARTT,d2
	beq.s	.a1
	add.w	#TI_ARTB,d0
	move.w	d0,(a1)
.a1:	addq.w	#2,a1
	dbra	d1,.a
	lea	-80(a1),a1
.na:
	endif
	lea	ti_rows(pc),a0		; the hole's fully inside columns
	move.w	d6,d0
	add.w	d0,d0
	moveq	#0,d1
	move.b	(a0,d0.w),d1
	moveq	#0,d2
	move.b	1(a0,d0.w),d2
	move.w	FONTBLK,d3
	bra.s	.hc
.h:	move.w	d1,d0
	add.w	d0,d0
	move.w	d3,(a1,d0.w)
	addq.w	#1,d1
.hc:	cmp.w	d2,d1
	bls.s	.h
	lea	ti_eoff(pc),a0		; its edge cells
	moveq	#0,d1
	move.b	(a0,d6.w),d1
	moveq	#0,d2
	move.b	1(a0,d6.w),d2
	sub.w	d1,d2
	lea	ti_ecel(pc),a0
	add.w	d1,d1
	adda.w	d1,a0
	move.w	TD_BASE,d3
	add.w	#TI_EDGE+$2000,d3
	bra.s	.ec
.e:	moveq	#0,d0
	move.b	(a0)+,d0
	moveq	#0,d1
	move.b	(a0)+,d1
	add.w	d3,d1
	add.w	d0,d0
	move.w	d1,(a1,d0.w)
.ec:	dbra	d2,.e
.o:	movem.l	(a7)+,d1-d3/a0-a1
	rts

ti_frameword:	; d1 = column, d2 = row -> d0 = frame word (keeps d1-d2)
	movem.l	d1-d3/a0,-(a7)
	lea	ti_rows(pc),a0
	move.w	d2,d0
	add.w	d0,d0
	cmp.b	(a0,d0.w),d1		; first fully inside column
	bcs.s	.e
	cmp.b	1(a0,d0.w),d1		; last
	bhi.s	.e
	move.w	FONTBLK,d0		; inside the hole: transparent
	bra.s	.o
.e:	lea	ti_eoff(pc),a0
	moveq	#0,d3
	move.b	(a0,d2.w),d3
	moveq	#0,d0
	move.b	1(a0,d2.w),d0
	sub.w	d3,d0			; edge cells in this row
	lea	ti_ecel(pc),a0
	add.w	d3,d3
	adda.w	d3,a0
	bra.s	.lc
.l:	cmp.b	(a0),d1
	beq.s	.edge
	addq.w	#2,a0
.lc:	dbra	d0,.l
	ifd	SIZE2M
	tst.w	TD_ARTOK		; outside: the original's frame art
	beq.s	.pp			; (rec 9), its transparent land as
	move.w	d2,d0			; parchment (#306)
	mulu.w	#80,d0
	add.w	d1,d0
	add.w	d1,d0
	lea	ti_art(pc),a0
	move.w	(a0,d0.w),d0
	move.w	d0,d3
	andi.w	#$7FF,d3
	cmpi.w	#TI_ARTT,d3
	beq.s	.pp
	add.w	#TI_ARTB,d0
	bra.s	.o
.pp:
	endif
	move.w	TD_BASE,d0		; outside: parchment
	add.w	#256+$2000,d0
	bra.s	.o
.edge:	moveq	#0,d0
	move.b	1(a0),d0
	add.w	#TI_EDGE+$2000,d0
	add.w	TD_BASE,d0
.o:	movem.l	(a7)+,d1-d3/a0
	rts

; ti_frame data (tools/td_iso_frame.py)
TI_NEDGE	equ 44
ti_crow:	; per bitmap row: first, last column the commit writes
	dc.b	1,0, 18,18, 16,20, 14,21, 12,23, 11,25, 9,27, 7,28
	dc.b	5,30, 4,32, 2,34, 0,35, 0,35, 1,34, 3,33, 5,31
	dc.b	6,29, 8,27, 10,26, 12,24, 1,0, 1,0, 1,0
ti_rows:	; per window row: first, last fully inside column
	dc.b	1,0, 1,0, 1,0, 1,0, 1,0, 19,20, 18,22
	dc.b	16,24, 14,25, 12,27, 11,29, 9,31, 8,32, 10,30
	dc.b	11,28, 13,26, 15,25, 17,23, 18,21, 1,0, 1,0
	dc.b	1,0, 1,0, 1,0, 1,0, 1,0, 1,0, 1,0
ti_eoff:	; per window row: offset of its edge cells in ti_ecel (+ end)
	dc.b	0, 0, 0, 0, 0, 3, 8, 13, 18, 23
	dc.b	28, 33, 38, 42, 47, 52, 57, 62, 67, 72
	dc.b	72, 72, 72, 72, 72, 72, 72, 72, 72
ti_ecel:	; edge cells: column, tile id
	dc.b	19, 0, 20, 1, 21, 2, 17, 3, 18, 4, 21, 5, 22, 6, 23, 7
	dc.b	15, 8, 16, 9, 17, 10, 23, 11, 24, 12, 13, 13, 14, 14, 15, 15
	dc.b	25, 16, 26, 17, 12, 0, 13, 18, 26, 19, 27, 20, 28, 2, 10, 3
	dc.b	11, 4, 28, 5, 29, 6, 30, 7, 8, 8, 9, 9, 10, 10, 30, 11
	dc.b	31, 12, 6, 13, 7, 14, 8, 15, 32, 16, 33, 17, 6, 21, 7, 22
	dc.b	33, 23, 34, 24, 7, 25, 8, 26, 9, 27, 31, 28, 32, 29, 9, 30
	dc.b	10, 31, 29, 32, 30, 33, 31, 34, 11, 35, 12, 36, 27, 37, 28, 38
	dc.b	29, 39, 12, 40, 13, 41, 14, 22, 26, 42, 27, 43, 14, 25, 15, 26
	dc.b	16, 27, 24, 28, 25, 29, 16, 30, 17, 31, 22, 32, 23, 33, 24, 34
ti_etil:	; edge tiles, 1 bit per pixel (1 = parchment), 8 rows each
	dc.b	$FF, $FF, $FF, $FE, $FC, $F0, $C0, $00
	dc.b	$FF, $FF, $9F, $07, $03, $00, $00, $00
	dc.b	$FF, $FF, $FF, $FF, $FF, $FF, $3F, $0F
	dc.b	$FF, $FF, $FF, $FF, $FF, $FC, $F0, $C0
	dc.b	$FE, $F8, $E0, $80, $00, $00, $00, $00
	dc.b	$07, $01, $00, $00, $00, $00, $00, $00
	dc.b	$FF, $FF, $7F, $1F, $0F, $03, $00, $00
	dc.b	$FF, $FF, $FF, $FF, $FF, $FF, $FF, $3F
	dc.b	$FF, $FF, $FF, $FF, $FF, $FF, $FC, $F0
	dc.b	$FF, $FE, $F8, $E0, $C0, $00, $00, $00
	dc.b	$80, $00, $00, $00, $00, $00, $00, $00
	dc.b	$1F, $07, $01, $00, $00, $00, $00, $00
	dc.b	$FF, $FF, $FF, $7F, $3F, $0F, $03, $00
	dc.b	$FF, $FF, $FF, $FF, $FF, $FF, $FF, $FC
	dc.b	$FF, $FF, $FE, $F8, $F0, $C0, $00, $00
	dc.b	$E0, $80, $00, $00, $00, $00, $00, $00
	dc.b	$7F, $1F, $07, $01, $00, $00, $00, $00
	dc.b	$FF, $FF, $FF, $FF, $FF, $3F, $0F, $03
	dc.b	$F8, $E0, $80, $00, $00, $00, $00, $00
	dc.b	$01, $00, $00, $00, $00, $00, $00, $00
	dc.b	$FF, $7F, $1F, $07, $03, $00, $00, $00
	dc.b	$F8, $E0, $E0, $F8, $FC, $FF, $FF, $FF
	dc.b	$00, $00, $00, $00, $00, $00, $C0, $F0
	dc.b	$01, $00, $00, $01, $03, $0F, $3F, $FF
	dc.b	$FF, $7F, $7F, $FF, $FF, $FF, $FF, $FF
	dc.b	$F8, $FE, $FF, $FF, $FF, $FF, $FF, $FF
	dc.b	$00, $00, $80, $E0, $F0, $FC, $FF, $FF
	dc.b	$00, $00, $00, $00, $00, $00, $00, $C0
	dc.b	$00, $00, $00, $00, $00, $03, $0F, $3F
	dc.b	$01, $07, $1F, $7F, $FF, $FF, $FF, $FF
	dc.b	$E0, $F8, $FE, $FF, $FF, $FF, $FF, $FF
	dc.b	$00, $00, $00, $80, $C0, $F0, $FC, $FF
	dc.b	$00, $00, $00, $00, $00, $00, $03, $0F
	dc.b	$00, $01, $07, $1F, $3F, $FF, $FF, $FF
	dc.b	$7F, $FF, $FF, $FF, $FF, $FF, $FF, $FF
	dc.b	$80, $E0, $F8, $FE, $FF, $FF, $FF, $FF
	dc.b	$00, $00, $00, $00, $00, $C0, $F0, $FC
	dc.b	$00, $00, $00, $00, $00, $00, $00, $03
	dc.b	$00, $00, $01, $07, $0F, $3F, $FF, $FF
	dc.b	$1F, $7F, $FF, $FF, $FF, $FF, $FF, $FF
	dc.b	$FE, $FF, $FF, $FF, $FF, $FF, $FF, $FF
	dc.b	$00, $80, $E0, $F8, $FC, $FF, $FF, $FF
	dc.b	$00, $00, $00, $01, $03, $0F, $3F, $FF
	dc.b	$07, $1F, $7F, $FF, $FF, $FF, $FF, $FF
	even
; ti_frame data end

	ifd	SIZE2M
ti_artchk:	; TD_ARTOK = rec 6's signature tile is in VRAM (rec 9's art
	movem.l	d0-d1/a0,-(a7)		; can be shown around the hole)
	move.w	#TI_ARTS*32,d0
	bsr.w	td_vcmd
	lea	ti_artsig(pc),a0
	clr.w	TD_ARTOK
	move.w	sr,-(a7)
	ori.w	#$0700,sr
	move.l	d0,VDP_CTRL
	move.l	VDP_DATA,d0
	move.l	VDP_DATA,d1
	move.w	(a7)+,sr
	cmp.l	(a0)+,d0
	bne.s	.o
	cmp.l	(a0),d1
	bne.s	.o
	move.w	#1,TD_ARTOK
.o:	movem.l	(a7)+,d0-d1/a0
	rts
; ti_art data (tools/td_iso_art.py)
TI_ARTB		equ $2000+436	; rec 6's VRAM base, palette 1
TI_ARTT		equ 131		; parchment here (a tile with transparent pixels)
TI_ARTS		equ 436+31	; signature tile
ti_artsig:	; its first 8 bytes
	dc.b	$4E, $EE, $4E, $EE, $EE, $EE, $EE, $EE
ti_art:	; rec 9, 28 rows x 40 columns
	dc.w	$0000,$0001,$0002,$0003,$0004,$0005,$0006,$0007,$0008,$0009
	dc.w	$000A,$000B,$000C,$000D,$000E,$000F,$0010,$0011,$0012,$0012
	dc.w	$0012,$0012,$0012,$0012,$0012,$0013,$0014,$0015,$0016,$0017
	dc.w	$0018,$0019,$001A,$001B,$001C,$001D,$001E,$001F,$001F,$0800
	dc.w	$001C,$001D,$001E,$0020,$0021,$0022,$0023,$0024,$0025,$0026
	dc.w	$0027,$0028,$0029,$002A,$002B,$002C,$0012,$0012,$0012,$0012
	dc.w	$0012,$0012,$0012,$0012,$0012,$0012,$0012,$002D,$002E,$002F
	dc.w	$0030,$0031,$0032,$0033,$0034,$0035,$0036,$001F,$0037,$0038
	dc.w	$0039,$003A,$003B,$001F,$0037,$0038,$003C,$003D,$003E,$003F
	dc.w	$0040,$0041,$0042,$0043,$0012,$0012,$0012,$0083,$0083,$0083
	dc.w	$0083,$0083,$0083,$0012,$0012,$0012,$0012,$0012,$0047,$0048
	dc.w	$0049,$004A,$004B,$004C,$004D,$004E,$004F,$0050,$0051,$0037
	dc.w	$0052,$0053,$0054,$0055,$0056,$0057,$0058,$0059,$005A,$005B
	dc.w	$005C,$005D,$005E,$0012,$0012,$0083,$0083,$0083,$0083,$0083
	dc.w	$0083,$0083,$0083,$0083,$0083,$0067,$0068,$0069,$0012,$0012
	dc.w	$006A,$006B,$006C,$006D,$006E,$006F,$0070,$0071,$0072,$0073
	dc.w	$0074,$0075,$0076,$0077,$0078,$0079,$007A,$007B,$007C,$007D
	dc.w	$007E,$0012,$0012,$0012,$0083,$0083,$0083,$0083,$0083,$0083
	dc.w	$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0089,$0012,$0012
	dc.w	$0012,$008A,$008B,$008C,$008D,$008E,$008F,$0090,$0091,$0092
	dc.w	$0093,$0094,$0095,$0096,$0097,$0098,$0099,$009A,$009B,$009C
	dc.w	$0012,$0012,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083
	dc.w	$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0012
	dc.w	$0012,$0012,$00A6,$00A7,$00A8,$00A9,$00AA,$00AB,$00AC,$00AD
	dc.w	$00AE,$00AF,$00B0,$00B1,$00B2,$00B3,$00B4,$00B5,$00B6,$00B7
	dc.w	$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083
	dc.w	$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083
	dc.w	$0012,$0012,$00BD,$00BE,$00BF,$00C0,$00C1,$00C2,$00C3,$00C4
	dc.w	$00C5,$00C6,$00C7,$00C8,$00C9,$088A,$0012,$0012,$0083,$0083
	dc.w	$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083
	dc.w	$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083
	dc.w	$0083,$0083,$00D0,$00D1,$00D2,$00D3,$00D4,$00D5,$00D6,$00D7
	dc.w	$00D8,$00D9,$00DA,$00DB,$0012,$0012,$0012,$0083,$0083,$0083
	dc.w	$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083
	dc.w	$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083
	dc.w	$0083,$0083,$0083,$0083,$00E1,$00E2,$0012,$0012,$00E3,$00E4
	dc.w	$00E5,$00E6,$0012,$0012,$0012,$0083,$0083,$0083,$0083,$0083
	dc.w	$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083
	dc.w	$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083
	dc.w	$0083,$0083,$0083,$0083,$0083,$0083,$0012,$0012,$0012,$0012
	dc.w	$005E,$0012,$0012,$0083,$0083,$0083,$0083,$0083,$0083,$0083
	dc.w	$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083
	dc.w	$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083
	dc.w	$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0012,$0012,$0012
	dc.w	$0012,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083
	dc.w	$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083
	dc.w	$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083
	dc.w	$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0012
	dc.w	$0012,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083
	dc.w	$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083
	dc.w	$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083
	dc.w	$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0012
	dc.w	$0012,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083
	dc.w	$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083
	dc.w	$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083
	dc.w	$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0012
	dc.w	$0012,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083
	dc.w	$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083
	dc.w	$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083
	dc.w	$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0012
	dc.w	$0012,$0012,$0012,$0083,$0083,$0083,$0083,$0083,$0083,$0083
	dc.w	$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083
	dc.w	$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083
	dc.w	$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0012,$0012,$0012
	dc.w	$0012,$0012,$0012,$0012,$0012,$0083,$0083,$0083,$0083,$0083
	dc.w	$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083
	dc.w	$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083
	dc.w	$0083,$0083,$0083,$0083,$0083,$0083,$0012,$0012,$0012,$0012
	dc.w	$0012,$0012,$0012,$0012,$0012,$0012,$0012,$0083,$0083,$0083
	dc.w	$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083
	dc.w	$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083
	dc.w	$0083,$0083,$0083,$0083,$0012,$0012,$0012,$0012,$0012,$0012
	dc.w	$0012,$0012,$0012,$0012,$0012,$0012,$0012,$0012,$0083,$0083
	dc.w	$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083
	dc.w	$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083
	dc.w	$0083,$0083,$0012,$0012,$0012,$0012,$0012,$0012,$0012,$0012
	dc.w	$0120,$18E3,$0012,$0012,$0012,$0012,$0012,$0012,$0012,$0012
	dc.w	$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083
	dc.w	$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083
	dc.w	$0012,$0012,$0012,$0012,$0012,$0012,$0012,$0012,$0012,$0012
	dc.w	$0126,$0127,$0128,$0012,$0012,$0012,$0012,$0012,$0012,$0012
	dc.w	$0012,$0012,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083
	dc.w	$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0083,$0012
	dc.w	$0012,$0012,$0012,$0012,$0012,$0012,$0012,$0012,$0012,$185E
	dc.w	$0130,$0131,$0132,$0133,$0134,$0012,$0012,$0012,$0012,$0012
	dc.w	$0012,$0012,$0012,$0012,$0083,$0083,$0083,$0083,$0083,$0083
	dc.w	$0083,$0083,$0083,$0083,$0083,$0139,$013A,$013B,$013C,$013D
	dc.w	$0012,$0012,$0012,$0012,$0012,$0012,$0012,$0012,$013E,$013F
	dc.w	$0140,$0141,$0142,$0143,$0144,$0145,$0146,$0012,$0012,$0012
	dc.w	$0012,$0012,$0012,$0012,$0012,$0083,$0083,$0083,$0083,$0083
	dc.w	$0083,$0083,$0083,$014B,$014C,$014D,$014E,$014F,$0150,$088A
	dc.w	$0012,$0012,$0012,$0012,$0012,$0012,$0012,$0012,$0151,$0152
	dc.w	$0153,$0154,$0155,$0156,$0157,$0158,$0159,$015A,$188A,$0012
	dc.w	$0012,$0012,$0012,$0012,$0012,$0012,$0012,$0083,$0083,$0083
	dc.w	$0083,$015E,$015F,$0160,$0161,$0162,$0163,$0012,$0012,$0012
	dc.w	$0012,$0012,$0012,$0012,$0012,$0012,$0012,$0012,$0164,$0165
	dc.w	$0166,$0167,$0168,$0169,$016A,$016B,$016C,$016D,$016E,$016F
	dc.w	$0012,$188A,$0012,$0012,$0012,$0012,$0012,$0012,$0012,$0012
	dc.w	$0012,$0170,$0171,$0172,$0173,$0012,$0012,$0012,$0012,$0012
	dc.w	$0012,$0012,$0012,$0012,$0012,$0012,$0012,$0012,$0174,$0175
	dc.w	$001C,$001D,$0176,$0177,$0178,$0179,$017A,$017B,$017C,$017D
	dc.w	$017E,$017F,$0012,$0012,$0012,$0012,$0012,$0012,$0012,$0012
	dc.w	$0180,$0181,$0182,$0183,$0184,$0185,$0012,$0012,$0012,$0012
	dc.w	$0012,$0186,$0012,$0012,$0012,$0012,$0012,$0012,$0187,$0188
	dc.w	$0039,$003A,$003B,$001F,$0189,$018A,$018B,$018C,$018D,$018E
	dc.w	$018F,$0190,$0191,$0192,$0012,$0012,$0012,$0012,$0012,$0012
	dc.w	$0193,$0194,$0012,$0012,$0012,$0012,$0012,$0012,$0012,$0195
	dc.w	$0196,$0197,$0198,$0199,$019A,$019B,$019C,$019D,$019E,$019F
	dc.w	$1000,$0053,$003A,$003B,$001F,$01A0,$01A1,$01A2,$01A3,$01A4
	dc.w	$01A5,$01A6,$01A7,$01A8,$01A9,$188A,$0012,$0012,$0012,$0012
	dc.w	$0012,$0012,$0012,$0012,$0012,$0012,$0012,$1811,$01AA,$01AB
	dc.w	$01AC,$01AD,$01AE,$01AF,$01B0,$01B1,$01B2,$01B3,$01B4,$01B5
; ti_art data end
	endif

;=======================================================================
; Data (generated: pixel-double table, blank + blob tiles).
;=======================================================================
td_wtl:	; water map tiles (contain colours 1/2)
	dc.b 9,10,11,12,13,14,15,17,18,19,21,22,23,34,37,38,39,45,46,61
	even
td_nsw:	; nibble with 2 <-> 4 swapped (the shimmer's swap table is built
	; from this into TD_SWAPT at load)
	dc.b	0,1,4,3,2,5,6,7,8,9,10,11,12,13,14,15
TD_NGFX		equ 17*32
td_blobs:	; tile 0 void (solid colour 12 = parchment pink in palette 1),
	; then 4 blob variants x (TL,BL,TR,BR), built from one quadrant:
	; BL/BR bottom up, TR/BR mirrored, highlight (F) in TL only.
	; Longs to (a0), a0 += a1 after each (a1 = 0: a VDP data port).
	movem.l	d2-d7/a2-a3,-(a7)
	moveq	#8-1,d0
.v0:	move.l	#$CCCCCCCC,(a0)
	adda.l	a1,a0
	dbra	d0,.v0
	lea	td_bcol(pc),a2
	lea	td_blob(pc),a3
	moveq	#4-1,d7
.var:	moveq	#0,d6			; quadrant 0..3: TL, BL, TR, BR
.q:	moveq	#0,d5			; row
.r:	move.w	d5,d0
	btst	#0,d6
	beq.s	.t
	eori.w	#7,d0
.t:	lsl.w	#2,d0
	move.l	(a3,d0.w),d1
	moveq	#8-1,d4
.n:	btst	#1,d6
	bne.s	.m
	rol.l	#4,d1			; next pixel from the left
	move.b	d1,d3
	bra.s	.g
.m:	move.b	d1,d3			; ... from the right (mirror)
	ror.l	#4,d1
.g:	andi.w	#$F,d3
	cmpi.b	#$E,d3			; 0, D (outline) kept
	bcs.s	.p
	beq.s	.b
	tst.w	d6			; F: highlight in TL only
	bne.s	.b
	move.b	1(a2),d3
	bra.s	.p
.b:	move.b	(a2),d3			; E: body colour
.p:	lsl.l	#4,d2
	or.b	d3,d2
	dbra	d4,.n
	move.l	d2,(a0)
	adda.l	a1,a0
	addq.w	#1,d5
	cmpi.w	#8,d5
	bcs.s	.r
	addq.w	#1,d6
	cmpi.w	#4,d6
	bcs.s	.q
	addq.w	#2,a2
	dbra	d7,.var
	movem.l	(a7)+,d2-d7/a2-a3
	rts
td_bcol:	; per variant: body, highlight colour
	dc.b	$E,$F, $F,$B, $C,$F, $4,$F
td_blob:	; TL quadrant (body E, highlight F)
	dc.l $0000000D,$0000DDDD,$000DDEEE,$00DDEEEE,$0DDEEFFE,$0DEEFFEE,$0DEEEEEE,$DDEEEEEE

;=======================================================================
; ta_sprw — sprite_write's y word ($011BF6, with its push and pop): in
; the pre-drawn overworld a sprite showing records 16-17 (pad picture,
; gauges) goes off screen, their tiles hold terrain there (#307).
;=======================================================================
;=======================================================================
; ta_dbuf — tile_record_load ($011AE8) and map_decode ($013840): the game
; decodes into DECBUF, where the pre-drawn view keeps its slot tables
; (a portrait with a message does it). Its `pea DECBUF`, and the tables
; are built again on the next frame.
;=======================================================================
ta_dbuf:				; tile_record_load: 36 tiles (1.2 KB)
	tst.w	TA_LOST			; reach the hash heads only
	bne.s	ta_dbuf0
	move.w	#1,TA_LOST
	bra.s	ta_dbuf0
ta_dbuf2:				; map_decode: a text record (small:
	bra.s	ta_dbuf			; the heads too)
ta_dbuf0:
	movea.l	(a7)+,a0
	pea	($FF1EC0).l
	jmp	(a0)

;=======================================================================
; ta_gread — the game's VRAM word read ($01111E): command and read with
; interrupts masked, so a VBlank picture update between them can not
; leave the port in write mode (BlastEm freezes the CPU on that read).
;=======================================================================
ta_gread:
	move.w	sr,-(a7)
	ori.w	#$0700,sr
	move.w	d0,VDP_CTRL
	move.w	#$20,VDP_CTRL
	moveq	#0,d0
	move.w	VDP_DATA,d0
	move.w	(a7)+,sr
	unlk	a6
	rts

ta_sprw:
	move.w	$C(a6),d0
	cmpi.w	#$5A71,TA_ON
	beq.s	.tile
	cmpi.w	#$7D7D,TD_MAGIC		; straight: hide compass markers
	bne.s	.w			; and help icons, slots 55-62
	tst.w	TD_OFF
	bne.s	.w
	tst.w	TD_ISO
	bne.s	.w
	tst.w	TD_ISOU
	bne.s	.w
	tst.w	TD_QUANT
	bne.s	.w
	tst.w	TD_ARN
	bne.s	.w
	cmpi.w	#67,$8(a6)		; direction compass piece
	beq.s	.tile
	cmpi.w	#55,$8(a6)
	bcs.s	.w
	cmpi.w	#63,$8(a6)
	bcc.s	.w
.tile:	move.w	$14(a6),d1
	andi.w	#$7FF,d1
	cmpi.w	#1834,d1
	bcs.s	.w
	cmpi.w	#2038,d1
	bcc.s	.w
	moveq	#0,d0
.w:
	ifd	SIZE8M
	tst.w	TD_ARN
	beq.s	.nar
	jmp	(ar_data).l
.nar:
	endif
	move.w	d0,VDP_DATA
	rts

;=======================================================================
; ta_ctl — the leader controller (pre-drawn view, outside menus and
; combat; once per frame from td_iframe). The figure leaves the game's
; cell as soon as a direction is held, at the walking pace (a cell per
; tick period), facing that way at once; at half a cell the step goes
; to the game (its pad pop gets the direction, its tick starts now); a
; refused step, or a release before half way, slides back; a release
; past half way finishes the step. A tap turns and nudges.
;=======================================================================
	ifd	SIZE8M
ta_ctl:
	cmpi.w	#TD_TF,TD_PERIOD	; flight uses td_slidepos, not one-cell pad steps
	bne.s	.walkctl
	clr.w	TA_CMT			; no pending walk may shorten a flight tick
	clr.w	TA_CF
	bra.w	.off
.walkctl:
	cmpi.w	#$5A71,TA_ON
	bne.w	.off
	tst.w	$FF00AC			; a menu
	bne.w	.off
	tst.w	$FF0110			; a talk or a cutscene: the script
	bne.w	.off			; walks and turns him, the camera is
					; the game's (no pad facing, no glide)
	cmpi.l	#$FFB0BC,GRIDPTR	; combat
	beq.w	.off
	tst.w	TD_QUANT		; quantized mode: the game owns movement,
	bne.w	.off			; pad passes untouched, camera glides
	move.w	FRAME,d0
	cmp.w	TA_CFR,d0
	beq.w	.o
	move.w	d0,d1			; frames since it last ran: a frame the
	sub.w	TA_CFR,d1		; picture skipped (VBlank found the main
	cmpi.w	#3,d1			; loop busy) still moves him, so the walk
	bls.s	.ce			; keeps its pace (longer: a pause)
	moveq	#1,d1
.ce:	move.w	d1,TA_CEL
	move.w	d0,TA_CFR
	movem.l	d2-d6/a0,-(a7)
	bsr.w	ta_who
	cmp.w	TA_WHO,d0		; another figure (a room): start over
	beq.s	.ws			; on its cell
	move.w	d0,TA_WHO
	clr.w	TA_CTL
.ws:	mulu.w	#$34,d0
	lea	CHARS,a0
	adda.l	d0,a0
	move.w	$C(a0),d2		; the game's cell
	move.w	$E(a0),d3
	tst.w	TA_CTL
	bne.s	.on
	move.w	d2,TA_G0X		; switching on: on the cell
	move.w	d3,TA_G0Y
	clr.w	TA_OX
	clr.w	TA_OY
	clr.w	TA_CMT
	clr.w	TA_CF
	clr.w	TA_BLK
	move.w	#-1,TA_LH
	move.w	#1,TA_CTL
	move.w	4(a0),d0		; his facing is the game's now (a script
	cmpi.w	#56,d0			; or a fight turned him while the pad was
	bcc.s	.on			; off): not the pad's old one
	mulu.w	#12,d0
	lea	RECS,a0
	move.w	2(a0,d0.w),d0
	andi.w	#3,d0
	move.w	d0,TA_FACE
	move.w	d0,TA_DFACE
	move.w	d0,TA_DCAND
.on:	move.w	d2,d0			; the cell changed: the offset follows
	sub.w	TA_G0X,d0
	move.w	d3,d1
	sub.w	TA_G0Y,d1
	move.w	d2,TA_G0X
	move.w	d3,TA_G0Y
	move.w	d0,d4
	or.w	d1,d4
	beq.s	.same
	clr.w	TA_CF			; a step (not refused)
	clr.w	TA_BLK
	move.w	d0,d4			; more than a cell: a jump
	bpl.s	.a1
	neg.w	d4
.a1:	cmpi.w	#1,d4
	bhi.s	.jump
	move.w	d1,d4
	bpl.s	.a2
	neg.w	d4
.a2:	cmpi.w	#1,d4
	bhi.s	.jump
	lsl.w	#8,d0
	sub.w	d0,TA_OX
	lsl.w	#8,d1
	sub.w	d1,TA_OY
	bra.s	.same
.jump:	clr.w	TA_OX
	clr.w	TA_OY
.same:	move.w	TA_CF,d0		; handed out > 3 frames ago, no step:
	beq.s	.nb			; refused
	move.w	FRAME,d1
	sub.w	d0,d1
	cmpi.w	#3,d1
	bcs.s	.nb
	clr.w	TA_CF
	move.w	#1,TA_BLK
.nb:	moveq	#0,d5			; the direction held now
	move.b	$FF0018,d5
	andi.w	#$F,d5
	bsr.w	ta_hdir			; -> d4 = 0-3 or -1
	tst.w	d4
	bmi.s	.rl
	move.w	d5,TA_LP
	cmp.w	TA_FACE,d4		; a new facing: the turn shows at once,
	beq.s	.hd			; the step if still held TA_TURN frames
	move.w	FRAME,TA_TRN		; on (its walk images get drawn)
	bra.s	.hd
.rl:	tst.w	TA_BLK			; released: a step under way goes on
	bne.s	.hd			; to the next cell, never back
	move.w	TA_FACE,d0
	add.w	d0,d0
	add.w	d0,d0
	lea	ta_dxy(pc),a0
	move.w	TA_OX,d1
	muls.w	(a0,d0.w),d1
	move.w	TA_OY,d2
	muls.w	2(a0,d0.w),d2
	add.l	d2,d1
	ble.s	.hd
	move.w	TA_FACE,d4
	move.w	TA_LP,d5
.hd:	tst.w	d4
	bmi.s	.nh
	move.w	d4,TA_FACE		; facing: at once (the game's draw
	move.w	TA_WHO,d0		; record too, so it stays when the
	mulu.w	#$34,d0			; controller pauses)
	lea	CHARS,a0
	adda.l	d0,a0
	move.w	4(a0),d0
	cmpi.w	#56,d0
	bcc.s	.nr
	mulu.w	#12,d0
	lea	RECS,a0
	move.w	d4,2(a0,d0.w)
.nr:	cmp.w	TA_LH,d4
	beq.s	.nh
	clr.w	TA_BLK			; another direction: try again
.nh:	move.w	d4,TA_LH
	moveq	#0,d2			; target offset: a cell that way, or 0
	moveq	#0,d3
	tst.w	TA_CMT			; a step handed out goes on whatever
	bne.s	.pd			; the pad does now (no turn back)
	tst.w	TA_CF
	beq.s	.np
.pd:	move.w	TA_CDIR,d4
	bra.s	.go
.np:	tst.w	d4
	bmi.s	.t
	tst.w	TA_BLK
	bne.s	.t
	move.w	FRAME,d0		; turning: not yet
	sub.w	TA_TRN,d0
	cmpi.w	#TA_TURN,d0
	bcs.s	.t
.go:	move.w	d4,d0
	add.w	d0,d0
	add.w	d0,d0
	lea	ta_dxy(pc),a0
	move.w	(a0,d0.w),d2
	move.w	2(a0,d0.w),d3
	lsl.w	#8,d2
	lsl.w	#8,d3
	tst.w	TA_CMT			; handed to the game, not taken yet:
	bne.s	.hw			; no further than TA_CAP (from rest
	tst.w	TA_CF			; 1/4: a step it refuses is a nudge;
					; walking on 1/2: the game is busy)
	beq.s	.t
.hw:	muls.w	TA_CAP,d2		; (past it already: stay there)
	asr.l	#8,d2
	muls.w	TA_CAP,d3
	asr.l	#8,d3
	move.w	TA_OX,d0
	muls.w	d2,d0
	move.w	TA_OY,d1
	muls.w	d3,d1
	add.l	d1,d0
	move.w	TA_CAP,d1
	mulu.w	d1,d1
	cmp.l	d1,d0
	blt.s	.t
	move.w	TA_OX,d2
	move.w	TA_OY,d3
.t:	move.w	TA_OX,TA_POX		; (where he was: the way he moves)
	move.w	TA_OY,TA_POY
	move.l	#256,d6			; speed: a cell per tick period, steady
	divu.w	TD_PERIOD,d6		; (a late tick waits at TA_CAP)
	mulu.w	TA_CEL,d6		; (the frames it missed too)
	clr.w	TA_MOV
	tst.w	d2			; moving along x: y back to 0 first
	beq.s	.ny
	tst.w	TA_OY
	beq.s	.ny
	moveq	#0,d0
	lea	TA_OY,a0
	bsr.w	ta_toward
	bra.s	.cm
.ny:	tst.w	d3			; along y: x back to 0 first
	beq.s	.both
	tst.w	TA_OX
	beq.s	.both
	moveq	#0,d0
	lea	TA_OX,a0
	bsr.w	ta_toward
	bra.s	.cm
.both:	move.w	d2,d0
	lea	TA_OX,a0
	bsr.w	ta_toward
	move.w	d3,d0
	lea	TA_OY,a0
	bsr.w	ta_toward
.cm:	move.w	TA_FACE,d0		; the facing drawn: his motion's
	tst.w	TA_BLK			; (back from a refused step: facing)
	bne.s	.vt
	move.w	TA_OX,d1
	sub.w	TA_POX,d1
	beq.s	.vy
	moveq	#1,d0
	tst.w	d1
	bpl.s	.vf
	moveq	#3,d0
	bra.s	.vf
.vy:	move.w	TA_OY,d1
	sub.w	TA_POY,d1
	beq.s	.vf
	moveq	#2,d0
	tst.w	d1
	bpl.s	.vf
	moveq	#0,d0
.vf:	cmp.w	TA_DFACE,d0		; (a lone frame sideways, as a step
	beq.s	.vk			; is put right, keeps the facing)
	cmp.w	TA_DCAND,d0
	beq.s	.vt
	move.w	d0,TA_DCAND
	tst.w	TA_MOV			; (standing: at once)
	bne.s	.vk
.vt:	move.w	d0,TA_DFACE
.vk:	move.w	TA_DFACE,d0
	tst.w	TA_MOV
	bne.s	.mv
	move.w	FRAME,TA_LMF
.mv:
	tst.w	d4			; the step to the game
	bmi.s	.x
	tst.w	TA_BLK
	bne.s	.x
	tst.w	TA_CMT
	bne.s	.x
	tst.w	TA_CF
	bne.s	.x
	move.w	d4,d0			; progress = offset . direction
	add.w	d0,d0
	add.w	d0,d0
	lea	ta_dxy(pc),a0
	move.w	TA_OX,d1
	muls.w	(a0,d0.w),d1
	move.w	TA_OY,d2
	muls.w	2(a0,d0.w),d2
	add.l	d2,d1
	cmpi.l	#TA_CMTP,d1		; (at once: its answer comes before he
	blt.s	.x			; is far, so a wall stops him short)
	move.w	#64,TA_CAP		; #289: not as far into a wall or a lake
	move.w	FRAME,d0		; before the game says no (was 96 / 192:
	sub.w	TA_LMF,d0		; a refused step went 3/4 of a cell in).
	cmpi.w	#4,d0			; Same caps the ORIGV build uses (#342).
	bls.s	.cp
	move.w	#96,TA_CAP
.cp:	move.w	d4,TA_CDIR
	move.w	d5,TA_CMT
	move.w	FRAME,d0		; and the game's tick now
	sub.w	TD_PERIOD,d0
	move.w	d0,TD_TICKFR
.x:	movem.l	(a7)+,d2-d6/a0
.o:	rts
.off:	clr.w	TA_CTL
	clr.w	TA_MOV
	rts

ta_toward:	; (a0) toward d0 by at most d6; TA_WPH, TA_MOV count it
	move.w	d0,d1
	sub.w	(a0),d1
	beq.s	.o
	bpl.s	.p
	neg.w	d1
	cmp.w	d6,d1
	bls.s	.n
	move.w	d6,d1
.n:	sub.w	d1,(a0)
	bra.s	.c
.p:	cmp.w	d6,d1
	bls.s	.q
	move.w	d6,d1
.q:	add.w	d1,(a0)
.c:	add.w	d1,TA_WPH
	move.w	#1,TA_MOV
.o:	rts

ta_dxy:	dc.w	0,-1, 1,0, 0,1, -1,0

;=======================================================================
; ta_ovl — td_chars: the overlay (ta_occ) as a list entry, kind 3: a
; 32x32 sprite of the terrain painted after the leader's cell, sorted
; just in front of him (depth + 4).
;=======================================================================
ta_ovl:
	cmpi.w	#1,TA_OVPEND		; a new place: in this list (its tiles go
	bne.s	.p			; up with these sprites, td_sprites)
	move.w	#3,TA_OVPEND
.p:	tst.w	TA_OVOK
	beq.s	.o
	tst.w	TD_LEADOK
	beq.s	.o
	cmpi.w	#TD_NFIG,TD_NB
	bcc.s	.o
	movem.l	d0-d1/a0,-(a7)
	move.w	TD_NB,d0
	lsl.w	#3,d0
	lea	TD_LIST,a0
	adda.w	d0,a0
	move.w	TA_OVX,(a0)+		; global x
	move.w	TD_LEADX,d0		; depth y: the leader's + 4
	add.w	TD_LEADY,d0
	asr.w	#1,d0
	addq.w	#4,d0
	move.w	d0,(a0)+
	move.w	#TA_OVT,(a0)+
	subq.w	#8,d0			; "lift": top = depth - 8 - lift
	sub.w	TA_OVY,d0
	cmpi.w	#255,d0
	bhi.s	.x
	lsl.w	#8,d0
	addq.w	#3,d0
	move.w	d0,(a0)+
	addq.w	#1,TD_NB
.x:	movem.l	(a7)+,d0-d1/a0
.o:	rts

;=======================================================================
; ta_ovn, ta_ovls — td_chars, the other figures' overlays (#405).
; ta_ovn: d5/d6 = a listed figure's place, d7 = its char: noted for
; ta_occ. ta_ovls: the overlays ta_occ has for them as list entries
; (kind 3); one whose figure is off the list goes, one whose figure
; stands nearer than it was cut for waits for the new cut.
;=======================================================================
ta_ovn:
	cmpi.w	#$5A71,TA_ON
	bne.s	.o
	move.w	TV_N,d0
	cmpi.w	#TD_NFIG,d0
	bcc.s	.o
	addq.w	#1,TV_N
	lsl.w	#3,d0
	lea	TV_L,a0
	adda.w	d0,a0
	move.w	d5,(a0)+
	move.w	d6,(a0)+
	move.w	TD_TLIFT,(a0)+
	move.w	d7,(a0)
.o:	rts

ta_ovls:
	cmpi.w	#$5A71,TA_ON
	bne.w	.r
	movem.l	d0-d6/a0-a3,-(a7)
	lea	TV_E,a3
	move.w	#$4001,d6		; its cache key
.e:	move.w	(a3),d0
	bmi.w	.n
	lea	TV_L,a1
	move.w	TV_N,d1
	bra.s	.c
.l:	cmp.w	6(a1),d0
	beq.s	.f
	addq.l	#8,a1
.c:	dbra	d1,.l
.drop:	bsr.w	ta_ovrel
	bra.s	.n
.f:	bsr.w	ta_ovsl			; a2 = its cache slot, d2 = the number
	bne.s	.drop			; (an image took it)
	move.w	TD_STAMP,2(a2)
	movem.w	(a1),d0-d1
	move.w	d0,d3
	addq.w	#8,d3
	asr.w	#4,d3
	move.w	d1,d4
	addq.w	#8,d4
	asr.w	#4,d4
	add.w	d4,d3
	cmp.w	6(a3),d3
	bgt.s	.n
	cmpi.w	#TD_NFIG,TD_NB
	bcc.s	.n
	add.w	d1,d0			; as ta_ovl
	asr.w	#1,d0
	move.w	d0,d3
	addq.w	#4,d3			; depth y
	subq.w	#4,d0
	move.w	4(a3),d1
	lsl.w	#3,d1
	addq.w	#6,d1
	sub.w	d1,d0			; "lift"
	cmpi.w	#255,d0
	bhi.s	.n
	lsl.w	#8,d0
	addq.w	#3,d0
	move.w	d0,d4
	move.w	d2,d0
	bsr.w	td_slot
	move.w	TD_NB,d1
	lsl.w	#3,d1
	lea	TD_LIST,a0
	adda.w	d1,a0
	move.w	2(a3),d1
	lsl.w	#3,d1
	move.w	d1,(a0)+
	move.w	d3,(a0)+
	move.w	d0,(a0)+
	move.w	d4,(a0)
	addq.w	#1,TD_NB
.n:	addq.l	#8,a3
	addq.w	#1,d6
	cmpi.w	#$4000+TV_NOV,d6
	bls.w	.e
	movem.l	(a7)+,d0-d6/a0-a3
.r:	rts

ta_ovsl:	; d6 = a cache key -> Z: a2 = its TD_FC entry, d2 = slot
	lea	TD_FC,a2
	moveq	#0,d2
.l:	cmp.w	(a2),d6
	beq.s	.o
	addq.l	#4,a2
	addq.w	#1,d2
	cmp.w	TD_NFCV,d2
	bcs.s	.l
	moveq	#1,d2			; (NZ)
.o:	rts

ta_ovrel:	; a3 = an overlay: free
	move.w	d0,-(a7)
	move.w	(a3),d0
	move.w	#-1,(a3)
	bsr.s	ta_ovk0
	move.w	(a7)+,d0
ta_ovful:	; whoever had none is looked at again
	move.w	d0,-(a7)
	move.w	TV_FULL,d0
	clr.w	TV_FULL
	subq.w	#1,d0
	bsr.s	ta_ovk0
	move.w	(a7)+,d0
	rts
ta_ovk0:	; d0 = char (56 up: none): cut again
	cmpi.w	#56,d0
	bcc.s	.o
	move.l	a0,-(a7)
	add.w	d0,d0
	lea	TD_OVK,a0
	clr.w	(a0,d0.w)
	movea.l	(a7)+,a0
.o:	rts

ta_ovclr:	; every overlay cut again (ta_occ)
	movem.l	d0/a0,-(a7)
	clr.w	TV_FULL
	move.w	#$8000,TA_OVK
	lea	TD_OVK,a0
	moveq	#56/2-1,d0
.l:	clr.l	(a0)+
	dbra	d0,.l
	movem.l	(a7)+,d0/a0
	rts

;=======================================================================
; ta_occ — main loop: the 4x4 plane tiles over a figure, cut to what
; hides it: the pixels of cells painted after his (the game's order:
; deeper cells later) that rise above the level he stands at (ta_front).
; The leader first, then the others in turn: TV_NOV overlays, one cut a
; call. Redone when the tiles, his cell or level, the area or a door
; changes.
;=======================================================================
ta_occ:
	movem.l	d2-d7/a2-a4,-(a7)
	tst.w	TA_CTL
	bne.s	.on
	tst.w	TD_QUANT	; quantized: controller off, but the
	beq.w	.off		; terrain overlay must still occlude Buc
.on:
	tst.w	TD_LEADOK
	beq.w	.off
	move.w	TD_LEADX,d0
	move.w	TD_LEADY,d1
	move.w	TA_BLIFT,d2
	bsr.w	.key
	lea	TA_OVK,a2
	movem.w	(a2),d0-d1/d6-d7
	cmp.w	d0,d2
	bne.s	.new
	cmp.w	d1,d3
	bne.s	.new
	cmp.w	d6,d4
	bne.s	.new
	cmp.w	d7,d5
	bne.s	.new
	move.w	TA_AR,d0
	cmp.w	8(a2),d0
	beq.w	.npc
.new:	tst.w	TA_OVPEND		; (the last one's tiles not yet up:
	bne.w	.x			; OVBUF stays, next frame)
	movem.w	d2-d5,(a2)
	move.w	TA_AR,8(a2)
	bsr.w	.cut
	beq.s	.none
	clr.w	TV_CUR
	move.w	#TA_OVT*32,d2
	bsr.w	.up
	move.w	TV_K,d0
	lsl.w	#3,d0
	move.w	TV_K+2,d1
	lsl.w	#3,d1
	addq.w	#6,d1
	move.w	sr,-(a7)
	move.w	#$2700,sr
	move.w	d0,TA_OVX
	move.w	d1,TA_OVY
	move.w	#1,TA_OVOK
	tst.w	d6
	bpl.s	.uv
	move.w	#1,TA_OVPEND
.uv:	move.w	(a7)+,sr
	bra.w	.x
.none:	clr.w	TA_OVOK
	bra.w	.x
.off:	clr.w	TA_OVOK
	move.w	#$8000,TA_OVK
	tst.w	TV_CUR
	bne.s	.npc
	cmpi.w	#1,TA_OVPEND		; (a new place not in a list yet:
	bne.s	.npc			; dropped)
	clr.w	TA_OVPEND

.npc:	tst.w	TA_OVPEND
	bne.w	.x
	moveq	#3-1,d7			; three figures a call
.f:	move.w	TV_N,d0
	beq.w	.x
	cmp.w	TV_I,d0
	bhi.s	.i
	clr.w	TV_I
.i:	move.w	TV_I,d0
	addq.w	#1,TV_I
	lsl.w	#3,d0
	lea	TV_L,a2
	movem.w	(a2,d0.w),d0-d2/d6	; (at once: td_chars runs in VBlank)
	cmpi.w	#56,d6
	bcc.s	.nx
	cmp.w	TV_LC,d6		; the leader's: done above
	bne.s	.g
	tst.w	TA_CTL
	bne.s	.nx
	tst.w	TD_QUANT
	bne.s	.nx
.g:	bsr.w	.key
	move.w	d2,d0			; what it was cut for, in a word (never
	andi.w	#31,d0			; 0): column, row, depth, level
	lsl.w	#5,d0
	move.w	d3,d1
	andi.w	#31,d1
	or.w	d1,d0
	lsl.w	#3,d0
	move.w	d4,d1
	andi.w	#7,d1
	or.w	d1,d0
	lsl.w	#2,d0
	move.w	d5,d1
	andi.w	#3,d1
	or.w	d1,d0
	add.w	d0,d0
	addq.w	#1,d0
	lea	TD_OVK,a2
	adda.w	d6,a2
	adda.w	d6,a2
	cmp.w	(a2),d0
	bne.s	.cu
.nx:	dbra	d7,.f
	move.w	FRAME,d0		; one went without: a slot may be free now
	andi.w	#15,d0
	bne.s	.x
	bsr.w	ta_ovful
	bra.s	.x
.cu:	move.w	d0,(a2)
	move.w	d6,TV_CH
	bsr.w	.cut
	sne	d7
	move.w	sr,-(a7)
	move.w	#$2700,sr
	lea	TV_E,a3			; his overlay, else a free one
	suba.l	a4,a4
	move.w	TV_CH,d0
	moveq	#TV_NOV-1,d1
.s:	cmp.w	(a3),d0
	beq.s	.his
	tst.w	(a3)
	bpl.s	.s1
	movea.l	a3,a4
.s1:	addq.l	#8,a3
	dbra	d1,.s
	movea.l	a4,a3
	tst.b	d7
	beq.s	.xi
	move.l	a3,d0
	beq.s	.full
	bra.s	.slot
.his:	tst.b	d7
	bne.s	.slot
	bsr.w	ta_ovrel		; nothing in front of him any more
	move.w	TV_CH,d0
	bra.s	.xi
.full:	move.w	TV_CH,TV_FULL
	addq.w	#1,TV_FULL
.xi:	move.w	(a7)+,sr
.x:	movem.l	(a7)+,d2-d7/a2-a4
	rts
.slot:	move.l	a3,d6			; its cache slot, else the one used
	subi.l	#TV_E,d6		; longest ago, if not this frame
	lsr.w	#3,d6
	addi.w	#$4001,d6
	bsr.w	ta_ovsl
	beq.s	.have
	lea	TD_FC,a0
	moveq	#0,d0
	moveq	#-1,d1
.lr:	move.w	2(a0),d3
	cmp.w	TD_STAMP,d3
	beq.s	.l1
	cmp.w	d3,d1
	bls.s	.l1
	move.w	d3,d1
	move.w	d0,d2
	movea.l	a0,a2
.l1:	addq.l	#4,a0
	addq.w	#1,d0
	cmp.w	TD_NFCV,d0
	bcs.s	.lr
	cmpi.w	#-1,d1
	beq.s	.full
	move.w	d6,(a2)
.have:	move.w	TD_STAMP,2(a2)
	move.w	d2,TV_SLT
	andi.w	#3,d6
	move.w	d6,TV_CUR
	move.w	TV_CH,(a3)
	move.w	TV_K,2(a3)
	move.w	TV_K+2,4(a3)
	move.w	TV_K+4,6(a3)
	move.w	d2,d0
	bsr.w	td_slot
	lsl.w	#5,d0
	move.w	d0,d2
	move.w	d2,TV_ADR
	bsr.s	.up
	tst.w	d6
	bpl.w	.xi
	move.w	#1,TA_OVPEND
	bra.w	.xi

.key:	; d0/d1 = place, d2 = lift -> d2 = column, d3 = row of the box over
	; the figure, d4 = the depth of his nearest cell, d5 = its level
	move.w	d2,d5
	lsr.w	#3,d5
	subq.w	#1,d5
	bpl.s	.k0
	moveq	#0,d5
.k0:	move.w	d0,d4
	addq.w	#8,d4
	asr.w	#4,d4
	move.w	d1,d3
	addq.w	#8,d3
	asr.w	#4,d3
	add.w	d3,d4
	move.w	d0,d3			; row (top - 2) / 8 (rows from y 6)
	add.w	d1,d3
	asr.w	#1,d3
	sub.w	d2,d3
	sub.w	#10,d3
	asr.w	#3,d3
	move.w	d0,d2			; column (left + 4) / 8
	sub.w	d1,d2
	muls.w	#TI_CU/16,d2
	asr.l	#3,d2
	addq.w	#4,d2
	asr.w	#3,d2
	rts

.up:	; OVBUF up, with the sprites that show it at its new place, in one
	; VBlank (the old one shows till then: no blinking off): d6 = -1; or
	; now, 64 bytes at a time, to VRAM d2: d6 = 1
	moveq	#-1,d6
	bsr.w	tb_q
	beq.s	.ur
	lea	OVBUF,a0
	moveq	#8-1,d3
.u:	move.w	sr,-(a7)
	ifd	VBCNT
	btst	#3,VDP_CTRL+1
	bne.s	.vbc
	add.l	#32,($FF7EA0+12).l
.vbc:
	endif
	move.w	#$2700,sr
	move.w	d2,d0
	bsr.w	td_vwrite
	lea	VDP_DATA,a1
	moveq	#16-1,d1
.uw:	move.l	(a0)+,(a1)
	dbra	d1,.uw
	move.w	(a7)+,sr
	add.w	#64,d2
	dbra	d3,.u
	moveq	#1,d6
.ur:	rts

.cut:	; d2-d5 = box -> TV_K, OVBUF; NZ: something in front of him
	movem.w	d2-d5,TV_K
	lea	OVBUF,a3
	moveq	#0,d6			; anything in front
	moveq	#0,d3			; i (column)
.ci:	moveq	#0,d2			; j (row)
.rj:	move.w	TV_K,d4
	add.w	d3,d4
	move.w	TV_K+2,d5
	add.w	d2,d5
	move.w	d2,-(a7)
	bsr.w	ta_look
	tst.l	d0
	bmi.s	.zero
	movea.l	d0,a4			; tile id
	bsr.s	ta_front		; d0:d1 = the pixels in front of him
	move.l	d0,d2
	or.l	d1,d2
	beq.s	.zero
	moveq	#1,d6
	move.l	d1,-(a7)
	move.l	d0,-(a7)
	move.l	a4,d1			; tile a4 -> a3
	lea	TD_HB2,a2
	bsr.w	ta_tget
	lea	ta_nib(pc),a1
	moveq	#8-1,d1
.m:	moveq	#0,d0
	move.b	(a7,d1.w),d0		; (rows from the last)
	lsl.w	#2,d0
	move.w	d1,d2
	lsl.w	#2,d2
	move.l	(a1,d0.w),d0
	and.l	(a0,d2.w),d0
	move.l	d0,(a3,d2.w)
	dbra	d1,.m
	addq.l	#8,a7
	lea	32(a3),a3
	bra.s	.nt
.zero:	moveq	#8-1,d1
.z:	clr.l	(a3)+
	dbra	d1,.z
.nt:	move.w	(a7)+,d2
	addq.w	#1,d2
	cmpi.w	#4,d2
	bcs.w	.rj
	addq.w	#1,d3
	cmpi.w	#4,d3
	bcs.w	.ci
	tst.w	d6
	rts

ta_front:	; TA_LDB = a tile's front id, d5 = its plane row, TV_K = who
	; -> d0:d1 = its pixels in front of him, 8 bytes, a bit each (uses
	; d2/a0-a1). The store: tools/ow_atlas.py front_store
	movem.l	d3-d7,-(a7)
	moveq	#0,d6
	moveq	#0,d7
	move.w	TA_LDB,d3
	beq.s	.o
	move.l	ATL+710,d0
	bsr.w	ta_map6
	movea.l	TA_A,a1			; his depth as the parts have it
	move.w	TV_K+4,d5
	sub.w	4+4+2(a7),d5		; (d5 saved: the row)
	sub.w	8(a1),d5
	add.w	#TV_DREL,d5
	lea	4(a0),a1		; its count of parts
	moveq	#4,d4
.n:	cmp.w	(a1),d3
	bcs.s	.h
	addq.l	#8,a1
	addq.w	#4,d4
	bra.s	.n
.h:	mulu.w	d4,d3
	add.l	4(a1),d3
	lea	(a0,d3.l),a1		; the parts
	adda.l	(a0),a0			; the masks
	lsr.w	#2,d4
	subq.w	#1,d4
	move.w	TV_K+6,d3
.p:	moveq	#0,d0
	move.b	(a1)+,d0
	moveq	#0,d1
	move.b	(a1)+,d1
	moveq	#0,d2
	move.w	(a1)+,d2
	cmp.w	d5,d0
	ble.s	.q
	cmp.w	d3,d1
	ble.s	.q
	lsl.l	#3,d2
	or.l	(a0,d2.l),d6
	or.l	4(a0,d2.l),d7
.q:	dbra	d4,.p
.o:	move.l	d6,d0
	move.l	d7,d1
	movem.l	(a7)+,d3-d7
	rts

ta_ovw:	; the overlay's new tiles (OVBUF) into VRAM, with the sprites
	; that show them at their new place (tp_flush, td_sprites)
	tst.w	TA_OVPEND
	beq.s	.x
	clr.w	TA_OVPEND
	cmpi.w	#$5A71,TA_ON
	bne.s	.x
	movem.l	d0-d1/a0-a1,-(a7)
	move.w	#TA_OVT*32,d0
	move.w	TV_CUR,d1		; another figure's: while the cache slot
	beq.s	.v			; is still its
	addi.w	#$4000,d1
	move.w	TV_SLT,d0
	andi.w	#31,d0
	lsl.w	#2,d0
	lea	TD_FC,a0
	cmp.w	(a0,d0.w),d1
	bne.s	.no
	move.w	TV_ADR,d0
.v:	move.w	sr,-(a7)
	move.w	#$2700,sr
	bsr.w	td_vwrite
	lea	OVBUF,a0
	lea	VDP_DATA,a1
	moveq	#16-1,d1
.w:	rept	8
	move.l	(a0)+,(a1)
	endr
	dbra	d1,.w
	move.w	(a7)+,sr
.no:	movem.l	(a7)+,d0-d1/a0-a1
.x:	rts

ta_nib:	; mask byte -> 8 nibbles ($F where the bit is set)
	dc.l	$00000000,$0000000F,$000000F0,$000000FF,$00000F00,$00000F0F,$00000FF0,$00000FFF
	dc.l	$0000F000,$0000F00F,$0000F0F0,$0000F0FF,$0000FF00,$0000FF0F,$0000FFF0,$0000FFFF
	dc.l	$000F0000,$000F000F,$000F00F0,$000F00FF,$000F0F00,$000F0F0F,$000F0FF0,$000F0FFF
	dc.l	$000FF000,$000FF00F,$000FF0F0,$000FF0FF,$000FFF00,$000FFF0F,$000FFFF0,$000FFFFF
	dc.l	$00F00000,$00F0000F,$00F000F0,$00F000FF,$00F00F00,$00F00F0F,$00F00FF0,$00F00FFF
	dc.l	$00F0F000,$00F0F00F,$00F0F0F0,$00F0F0FF,$00F0FF00,$00F0FF0F,$00F0FFF0,$00F0FFFF
	dc.l	$00FF0000,$00FF000F,$00FF00F0,$00FF00FF,$00FF0F00,$00FF0F0F,$00FF0FF0,$00FF0FFF
	dc.l	$00FFF000,$00FFF00F,$00FFF0F0,$00FFF0FF,$00FFFF00,$00FFFF0F,$00FFFFF0,$00FFFFFF
	dc.l	$0F000000,$0F00000F,$0F0000F0,$0F0000FF,$0F000F00,$0F000F0F,$0F000FF0,$0F000FFF
	dc.l	$0F00F000,$0F00F00F,$0F00F0F0,$0F00F0FF,$0F00FF00,$0F00FF0F,$0F00FFF0,$0F00FFFF
	dc.l	$0F0F0000,$0F0F000F,$0F0F00F0,$0F0F00FF,$0F0F0F00,$0F0F0F0F,$0F0F0FF0,$0F0F0FFF
	dc.l	$0F0FF000,$0F0FF00F,$0F0FF0F0,$0F0FF0FF,$0F0FFF00,$0F0FFF0F,$0F0FFFF0,$0F0FFFFF
	dc.l	$0FF00000,$0FF0000F,$0FF000F0,$0FF000FF,$0FF00F00,$0FF00F0F,$0FF00FF0,$0FF00FFF
	dc.l	$0FF0F000,$0FF0F00F,$0FF0F0F0,$0FF0F0FF,$0FF0FF00,$0FF0FF0F,$0FF0FFF0,$0FF0FFFF
	dc.l	$0FFF0000,$0FFF000F,$0FFF00F0,$0FFF00FF,$0FFF0F00,$0FFF0F0F,$0FFF0FF0,$0FFF0FFF
	dc.l	$0FFFF000,$0FFFF00F,$0FFFF0F0,$0FFFF0FF,$0FFFFF00,$0FFFFF0F,$0FFFFFF0,$0FFFFFFF
	dc.l	$F0000000,$F000000F,$F00000F0,$F00000FF,$F0000F00,$F0000F0F,$F0000FF0,$F0000FFF
	dc.l	$F000F000,$F000F00F,$F000F0F0,$F000F0FF,$F000FF00,$F000FF0F,$F000FFF0,$F000FFFF
	dc.l	$F00F0000,$F00F000F,$F00F00F0,$F00F00FF,$F00F0F00,$F00F0F0F,$F00F0FF0,$F00F0FFF
	dc.l	$F00FF000,$F00FF00F,$F00FF0F0,$F00FF0FF,$F00FFF00,$F00FFF0F,$F00FFFF0,$F00FFFFF
	dc.l	$F0F00000,$F0F0000F,$F0F000F0,$F0F000FF,$F0F00F00,$F0F00F0F,$F0F00FF0,$F0F00FFF
	dc.l	$F0F0F000,$F0F0F00F,$F0F0F0F0,$F0F0F0FF,$F0F0FF00,$F0F0FF0F,$F0F0FFF0,$F0F0FFFF
	dc.l	$F0FF0000,$F0FF000F,$F0FF00F0,$F0FF00FF,$F0FF0F00,$F0FF0F0F,$F0FF0FF0,$F0FF0FFF
	dc.l	$F0FFF000,$F0FFF00F,$F0FFF0F0,$F0FFF0FF,$F0FFFF00,$F0FFFF0F,$F0FFFFF0,$F0FFFFFF
	dc.l	$FF000000,$FF00000F,$FF0000F0,$FF0000FF,$FF000F00,$FF000F0F,$FF000FF0,$FF000FFF
	dc.l	$FF00F000,$FF00F00F,$FF00F0F0,$FF00F0FF,$FF00FF00,$FF00FF0F,$FF00FFF0,$FF00FFFF
	dc.l	$FF0F0000,$FF0F000F,$FF0F00F0,$FF0F00FF,$FF0F0F00,$FF0F0F0F,$FF0F0FF0,$FF0F0FFF
	dc.l	$FF0FF000,$FF0FF00F,$FF0FF0F0,$FF0FF0FF,$FF0FFF00,$FF0FFF0F,$FF0FFFF0,$FF0FFFFF
	dc.l	$FFF00000,$FFF0000F,$FFF000F0,$FFF000FF,$FFF00F00,$FFF00F0F,$FFF00FF0,$FFF00FFF
	dc.l	$FFF0F000,$FFF0F00F,$FFF0F0F0,$FFF0F0FF,$FFF0FF00,$FFF0FF0F,$FFF0FFF0,$FFF0FFFF
	dc.l	$FFFF0000,$FFFF000F,$FFFF00F0,$FFFF00FF,$FFFF0F00,$FFFF0F0F,$FFFF0FF0,$FFFF0FFF
	dc.l	$FFFFF000,$FFFFF00F,$FFFFF0F0,$FFFFF0FF,$FFFFFF00,$FFFFFF0F,$FFFFFFF0,$FFFFFFFF

ta_who:	; -> d0 = the char the pad moves: the party leader, or in a room
	; (his cell off this map: the party splits) the first party member
	movem.l	a0-a1,-(a7)
	move.w	LEADER,d0
	mulu.w	#$34,d0
	lea	CHARS,a0
	adda.l	d0,a0
	movea.l	GRIDPTR,a1
	move.w	$C(a0),d0
	cmp.w	(a1),d0
	bcc.s	.r
	move.w	$E(a0),d0
	cmp.w	2(a1),d0
	bcc.s	.r
	move.w	LEADER,d0
	bra.s	.o
.r:	move.w	($FF0E82).l,d0
.o:	movem.l	(a7)+,a0-a1
	rts

ta_hdir:	; d5 = pad nibble (U D L R) -> d4 = direction 0-3, -1 none, as
	; menu_verb_input maps it ($0116: turned layout, $0134: diagonals)
	moveq	#-1,d4
	lea	ta_pad0(pc),a0
	tst.w	$FF0116
	beq.s	.t
	lea	ta_pad1(pc),a0
.t:	move.b	(a0,d5.w),d4
	ext.w	d4
	cmpi.w	#4,d4			; a diagonal: only with $0134
	blt.s	.o
	moveq	#-1,d4
	tst.w	$FF0134
	beq.s	.o
	move.b	(a0,d5.w),d4
	ext.w	d4
	subq.w	#4,d4
	cmpi.w	#4,d4
	blt.s	.o
	moveq	#-1,d4
.o:	rts
ta_pad0:	; nibble 0-15 -> 0-3, 4 + d for a diagonal, 8 none
	dc.b	8,0,2,8, 3,7,6,8, 1,4,5,8, 8,8,8,8
ta_pad1:
	dc.b	8,3,1,8, 2,7,6,8, 0,4,5,8, 8,8,8,8

ta_padf:	; td_pad: d0 = the popped pad byte. With the controller on, the
	; game sees no direction but the step it is handed (once)
	tst.w	TA_CTL
	beq.s	.o
	cmpi.w	#$5A71,TA_ON		; only the walk's own pop (main_loop's
	bne.s	.o			; menu_verb_input, $012FF2), in the
	tst.w	$FF00AC			; pre-drawn view, no menu, no combat:
	bne.s	.o			; menus, talk and the arena keep their
	cmpi.l	#$FFB0BC,GRIDPTR	; arrows
	beq.s	.o
	cmpi.l	#$012FF8,4(a7)
	bne.s	.o
	andi.b	#$F0,d0
	tst.w	TA_CMT
	beq.s	.o
	or.b	TA_CMT+1,d0
	clr.w	TA_CMT
	move.w	FRAME,TA_CF
	bne.s	.o
	move.w	#1,TA_CF		; (frame 0)
.o:	rts

ta_ltget:	; d2/d3 = cell -> d0 = its lift from TA_LT (N set: not there)
	lea	TA_LT,a0
	moveq	#5-1,d0
.l:	cmp.w	(a0),d2
	bne.s	.n
	cmp.w	2(a0),d3
	bne.s	.n
	move.w	4(a0),d0
	rts
.n:	addq.l	#6,a0
	dbra	d0,.l
	moveq	#-1,d0
	rts

ta_lifts:	; main loop: TA_LT <- the leader's cell and its 4 neighbours
	; (only cells not there yet are read: CELLREAD is a game call)
	movem.l	d2-d6/a2,-(a7)
	move.w	TA_WHO,d0
	mulu.w	#$34,d0
	lea	CHARS,a2
	adda.l	d0,a2
	move.w	$C(a2),d4
	move.w	$E(a2),d5
	moveq	#5-1,d6
.c:	move.w	d6,d0			; cell k: 4 = here, 0-3 = ta_dxy
	move.w	d4,d2
	move.w	d5,d3
	cmpi.w	#4,d0
	beq.s	.h
	add.w	d0,d0
	add.w	d0,d0
	lea	ta_dxy(pc),a0
	add.w	(a0,d0.w),d2
	add.w	2(a0,d0.w),d3
.h:	bsr.s	ta_ltget
	bpl.s	.k
	bsr.s	ta_cellift
.k:	move.w	d0,-(a7)
	move.w	d3,-(a7)
	move.w	d2,-(a7)
	dbra	d6,.c
	lea	TA_LT,a0		; (all 5 read first, then stored)
	moveq	#15-1,d0
.s:	move.w	(a7)+,(a0)+
	dbra	d0,.s
	movem.l	(a7)+,d2-d6/a2
	rts

ta_cellift:	; d2/d3 = cell -> d0 = the figure lift there (as td_ilift)
	movem.l	d1-d3/a0-a1,-(a7)
	move.w	d3,-(a7)
	move.w	d2,-(a7)
	jsr	(CELLREAD).l
	addq.w	#4,a7
	movea.l	d0,a0
	move.w	(a0),d2			; cell word
	move.w	d2,d0
	andi.w	#$1FF,d0
	add.w	d0,d0
	lea	(DESC2).l,a0
	move.w	(a0,d0.w),d1		; descriptor
	rol.w	#3,d2
	andi.w	#7,d2			; height
	move.w	d1,d0
	lsr.w	#7,d0
	andi.w	#1,d0
	add.w	d0,d2
	addq.w	#1,d2
	mulu.w	#TI_CU/16,d2
	lsr.w	#8,d1
	andi.w	#1,d1
	lsl.w	#2,d1
	add.w	d1,d2
	move.w	d2,d0
	movem.l	(a7)+,d1-d3/a0-a1
	rts

ta_pref:	; main loop (ta_stream): the leader's images for his facing
	; (standing + 4 walk frames) kept in the figure cache: missing ones
	; drawn now (2 a frame), all of them touched so the cache keeps them,
	; but a little older than what is on screen: the others' images and
	; overlays come first when it is full (#405)
	; (the turn shows at once, no other direction's pose while walking)
	tst.w	TA_CTL
	beq.s	.o
	movem.l	d2-d7/a2-a3,-(a7)
	move.w	TA_WHO,d0
	mulu.w	#$34,d0
	lea	CHARS,a3
	adda.l	d0,a3
	move.w	4(a3),d0		; its record
	cmpi.w	#56,d0
	bcc.s	.x
	mulu.w	#12,d0
	lea	RECS,a2
	adda.w	d0,a2
	moveq	#5,d7			; drawings left this frame
	move.w	TA_DFACE,d5		; (d5: the facing ta_lkey uses)
	moveq	#-1,d6			; the image shown now first:
	tst.w	TA_MOV			; the walk pose (#289) or standing
	beq.s	.f
	moveq	#0,d6
.f:	bsr.s	.one
	moveq	#-1,d6			; then all five
.k:	bsr.s	.one
	addq.w	#1,d6
	cmpi.w	#4,d6
	blt.s	.k
	moveq	#3,d5			; and every facing's standing image
.fl:	moveq	#-1,d6			; (a turn shows at once)
	bsr.s	.one
	dbra	d5,.fl
.x:	clr.w	TD_CANX
	movem.l	(a7)+,d2-d7/a2-a3
.o:	rts
.one:	bsr.s	ta_lkey
	tst.w	d1
	bne.s	.n
	lea	TD_FC,a0
	move.w	TD_NFCV,d1
	subq.w	#1,d1
	moveq	#0,d3			; frames the oldest one is unused
.s:	move.w	TD_STAMP,d2
	sub.w	2(a0),d2
	cmp.w	(a0),d0
	beq.s	.h
	cmp.w	d3,d2
	bls.s	.s1
	move.w	d2,d3
.s1:	addq.l	#4,a0
	dbra	d1,.s
	cmpi.w	#8,d3			; (all in use: none for later ones)
	bcs.s	.n
	move.w	d7,TD_CANX
	beq.s	.n
	bsr.w	td_img
	tst.w	TD_CANX
	bne.s	.n
	subq.w	#1,d7
.n:	rts
.h:	tst.w	d2
	beq.s	.n
	move.w	TD_STAMP,d1
	subq.w	#1,d1
	move.w	d1,2(a0)
	rts

ta_lkey:	; a2 = record, d5 = facing, d6 = walk frame (-1 standing) -> d0 =
	; the image key td_figure would use, d1 = 0 (d1 != 0: none). Uses
	; d2-d3/a0.
	move.w	d5,d0
	add.w	4(a2),d0
	cmpi.w	#56,d0
	bcc.s	.none
	mulu.w	#36,d0
	movea.l	GRIDPTR,a0
	move.w	$A(a0),d1
	andi.w	#3,d1
	lsl.w	#3,d1
	add.w	d1,d0
	lea	($0197B0).l,a0
	adda.w	d0,a0
	move.w	(a0),d2
	move.w	2(a0),d3
	tst.w	d6
	bmi.s	.key
	move.w	d2,d0
	andi.w	#6,d0
	beq.s	.w
	cmpi.w	#6,d0
	bne.s	.key
.w:	andi.w	#8,d2
	lea	td_walk(pc),a0
	add.b	(a0,d6.w),d2
.key:	add.w	(a2),d2
	tst.w	d3
	beq.s	.k1
	ori.w	#$8000,d2
.k1:	move.w	d2,d0
	moveq	#0,d1
	rts
.none:	moveq	#-1,d1
	rts

ta_isldr:	; d7 = char index, a3 = char -> Z if it is the leader's figure
	; and the controller is on (keeps all registers)
	movem.l	d0,-(a7)
	tst.w	TA_CTL
	beq.s	.n
	cmp.w	TA_WHO,d7
	beq.s	.y
	move.w	(a3),d0
	andi.w	#$F,d0
	cmpi.w	#4,d0
	bne.s	.n
	moveq	#0,d0
	move.b	$27(a3),d0
	cmp.w	TA_WHO,d0
	beq.s	.y
.n:	movem.l	(a7)+,d0
	andi	#$FB,ccr
	rts
.y:	movem.l	(a7)+,d0
	ori	#4,ccr
	rts
	endif

;=======================================================================
; ta_pathc — combat_move_unit's step test ($024B6A, 14 bytes: pea,
; jsr move_cost_calc, addq, move d0,d4). In the pre-drawn view, the
; party leader stepping into a wall slides around it: a side step that
; is free and from where the wanted step is free too is taken instead
; (the remaster's path correction, rebuilt, #307). Outside combat.
;=======================================================================
ta_pathc:
	pea	-$22(a6)
	jsr	($01C892).l		; move_cost_calc
	addq.w	#4,a7
	move.w	d0,d4
	ifd	SIZE8M
	bne.w	.o
	cmpi.w	#$5A71,TA_ON
	bne.w	.o
	cmpi.w	#1,d7			; a plain step
	bgt.w	.o
	cmpi.w	#4,d6
	bcc.w	.o
	tst.w	$8(a6)
	bmi.w	.o
	move.w	-$34(a6),d0		; the party leader
	cmp.w	TA_WHO,d0
	bne.w	.o
	cmpi.l	#$FFB0BC,GRIDPTR	; not in a combat arena
	beq.w	.o
	cmpi.w	#$FF,-$A(a6)		; plain ground only: a building, door,
	bne.w	.o			; sign or person is bumped (entered,
	tst.w	-$E(a6)			; read, talked to): the step record's
	bne.w	.o			; +$14 says so (1 place, 2 sign, 4 person)
	move.l	-$22(a6),TA_SXY
	move.w	-$A(a6),TA_SFL
	move.w	TA_LS,d0		; (no ping-pong along a wall)
	cmpi.w	#3,d0
	beq.s	.ls
	moveq	#1,d0
.ls:	move.w	d0,TA_TRY
	move.w	d0,TA_LS
.t:	move.w	d6,d1			; side: direction + 1, then + 3
	add.w	TA_TRY,d1
	andi.w	#3,d1
	move.w	d1,TA_PD
	bsr.w	.free			; the side step free?
	beq.s	.no
	move.w	TA_PD,d1		; from there, the wanted step?
	bsr.w	.dxy
	add.w	d0,-$22(a6)
	add.w	d1,-$20(a6)
	move.w	d6,d1
	bsr.w	.free
	move.l	TA_SXY,-$22(a6)		; (the move sets the flags: test
	tst.w	d0			; the step's answer again)
	beq.s	.no
	move.w	TA_TRY,TA_LS
	move.w	TA_PD,d6		; yes: the side step it is
	move.w	d6,d1
	bsr.w	.dxy
	move.w	d0,-$26(a6)
	move.w	d1,-$24(a6)
	move.w	d6,d1
	bsr.w	.free
	move.w	d0,d4
	bra.s	.o
.no:	move.l	TA_SXY,-$22(a6)
	move.w	TA_TRY,d0
	cmp.w	TA_LS,d0		; tried both?
	bne.s	.fail
	move.w	#4,d0
	sub.w	TA_TRY,d0
	move.w	d0,TA_TRY
	bra.w	.t
.fail:	move.w	d6,d1			; neither: the record as the game left it
	bsr.w	.free
	moveq	#0,d4
	endif
.o:	rts
	ifd	SIZE8M
.free:	; d1 = direction: record deltas and blocked flag, then the test
	; -> d0 = steps (Z if none)
	bsr.s	.dxy
	move.w	d0,-$18(a6)
	move.w	d1,-$16(a6)
	move.w	TA_SFL,-$A(a6)
	pea	-$22(a6)
	jsr	($01C892).l
	addq.w	#4,a7
	tst.w	d0
	rts
.dxy:	; d1 = direction -> d0 = dx, d1 = dy (as world_get_step_delta)
	add.w	d1,d1
	add.w	d1,d1
	lea	.tab(pc),a0
	move.w	(a0,d1.w),d0
	move.w	2(a0,d1.w),d1
	rts
.tab:	dc.w	0,-1, 1,0, 0,1, -1,0
	endif

;=======================================================================
; td_hud_glyph / td_hud_gauge — the game's HUD draw (case 7, $29128)
; writes its words with text_glyph_draw / text_draw_gauge at the
; original cells (rows 20-25). LITERAL DISABLE (Dayset's named method
; for #307 task #3): in the pre-drawn view td_hud_map drops EVERY
; call, so gold / time / food-water are never drawn anywhere — not
; at the original cells, and not in the HUD box either. That also
; starves td_hud: it copies from the source cells, finds them blank
; and moves nothing, so the box stays empty (TD_HASBOX never set by
; it). Not the pre-drawn view: the calls go through unchanged. The
; row/col are the caller's stack args (12(a7) / 10(a7) at entry: ret,
; plane, $40, col, row, str, attr).
;
; These must resolve in every build (hooks.csv), so they live outside
; the SIZE8M block and gate on TA_ON's address directly: TA_ON is
; defined only under SIZE8M (line 229) as TD_ARTOK+2 ($FF7D4E). In
; the 1m/2m builds that word is never $5A71, so nothing remaps there.
;=======================================================================
TD_HUDON	equ	TD_ARTOK+2	; = TA_ON (pre-drawn view on, $5A71)

td_hud_glyph:
	move.w	12(a7),d2		; row
	move.w	10(a7),d3		; col
	bsr.w	td_hud_map
	tst.w	d0
	beq.s	.orig			; 0: as-is
	cmpi.w	#2,d0
	beq.s	.skip			; 2: a label: drop the draw
	move.w	d2,12(a7)		; 1: remapped row
	move.w	d3,10(a7)		;    remapped col
.orig:
	; TAIL CALL: jmp so text_glyph_draw returns straight to the arm.
	; A jsr here would leave a second return address on the stack and
	; shift every a6-relative arg text_glyph_draw reads (plane/row/col/str).
	jmp	($01113C).l		; text_glyph_draw
.skip:
	rts

td_hud_gauge:
	move.w	12(a7),d2		; row
	move.w	10(a7),d3		; col
	bsr.w	td_hud_map
	tst.w	d0
	beq.s	.orig			; 0: as-is
	cmpi.w	#2,d0
	beq.s	.skip			; 2: a label: drop the draw
	move.w	d2,12(a7)		; 1: remapped row
	move.w	d3,10(a7)		;    remapped col
.orig:
	; TAIL CALL: see td_hud_glyph.
	jmp	($011416).l		; text_draw_gauge
.skip:
	rts

td_hud_map:
	; d2 = row, d3 = col -> d0 = 0 as-is, 1 remapped (d2/d3 new,
	; unused under the literal disable), 2 skip. Only when the
	; pre-drawn view is on. td_hseg's rows are all distinct, so the
	; row alone picks the segment; the column must still fall inside
	; it. LITERAL DISABLE: any call matching a HUD segment is
	; dropped outright — no remap to the box, no draw at all.
	cmpi.w	#$5A71,TD_HUDON
	beq.s	.drop
	cmpi.w	#$7D7D,TD_MAGIC		; straight top-down: same literal
	bne.s	.asis			; disable, no HUD words on screen
	tst.w	TD_OFF
	bne.s	.asis
	tst.w	TD_ISO
	bne.s	.asis
	tst.w	TD_ISOU
	bne.s	.asis
	tst.w	TD_QUANT
	bne.s	.asis
	tst.w	TD_ARN
	bne.s	.asis
.drop:
	movem.l	d4-d6,-(a7)
	lea	td_hseg(pc),a0
.seg:
	moveq	#0,d0
	move.b	(a0)+,d0		; src row (0 = end)
	beq.s	.done0
	moveq	#0,d1
	move.b	(a0)+,d1		; src col
	moveq	#0,d4
	move.b	(a0)+,d4		; len
	moveq	#0,d5
	move.b	(a0)+,d5		; dest row
	moveq	#0,d6
	move.b	(a0)+,d6		; dest col
	addq.w	#1,a0			; pad
	cmp.w	d0,d2
	bne.s	.seg
	cmp.w	d1,d3
	bcs.s	.seg
	add.w	d1,d4			; src col + len
	cmp.w	d4,d3
	bcc.s	.seg
	bra.s	.skip			; disable: drop the draw entirely
.skip:
	moveq	#2,d0
	bra.s	.done
.done0:
	moveq	#0,d0
.done:
	movem.l	(a7)+,d4-d6
	rts
.asis:
	moveq	#0,d0
	rts

;=======================================================================
; Pre-drawn overworld (#307, 8 MB): the overworld's tiles come from the
; atlas at ATL (tools/ow_atlas.py) instead of the game's render. A
; 42x30-tile window around the camera is kept on Plane B at its global
; place; a column or row is streamed as the camera crosses a tile, tiles
; go to VRAM through a slot cache (hash by tile id, a slot is free when
; no cell of the window uses it). The atlas is read through the Sega
; mapper: records in slot 6 ($300000), tiles in slot 7 ($380000).
;=======================================================================
	ifd	SIZE8M
	even
ta_want:	; -> d0 = 1 + the area to show (0 none), a0 = its header
	cmpi.l	#$4F574138,ATL		; 'OWA8'
	bne.s	.n
	cmpi.l	#$FFB0BC,GRIDPTR	; a combat arena: none (its own art
	beq.s	.n			; goes where our slots are)
	moveq	#0,d0			; area 0: the overworld,
	move.w	LOC,d1			; 1 + n: location n
	cmpi.w	#$FFFF,d1
	beq.s	.a
	cmpi.w	#175,d1
	bcc.s	.n
	move.w	d1,d0
	addq.w	#1,d0
.a:	move.w	d0,d1
	lsl.w	#2,d1
	lea	ATL+6,a0
	move.l	(a0,d1.w),d1
	beq.s	.n
	movea.l	d1,a0
	addq.w	#1,d0
	rts
.n:	moveq	#0,d0
	rts

ta_sync:	; td_isync, once per tick: enter, change area or leave
	bsr.s	ta_want
	cmpi.w	#$5A71,TA_ON
	bne.s	.off
	cmp.w	TA_AR,d0
	beq.w	.same
	tst.w	d0
	beq.w	.leave
	move.l	a0,TA_A			; another area: all of it again
	move.w	d0,TA_AR
	bsr.w	ta_chsel
	move.w	#1,TD_VALID		; (a new map cleared it)
	bsr.w	ta_reset
	bsr.w	ta_pblank		; (no old area at the new scroll)
	move.w	#120,TA_WFF		; (the game draws its room into the
	move.w	#4,TA_WFQ		; window for a while; its old picture:
	bsr.w	.snap			; off it now, and the next 4 ticks)
	subq.w	#1,TD_BUSY
	bsr.w	td_winfix
	move.w	#1,TD_UNFR
	bsr.w	td_iso_winfix
	clr.w	TD_UNFR
	addq.w	#1,TD_BUSY
	rts
.off:	tst.w	d0
	beq.w	.o
	move.l	a0,TA_A
	move.w	d0,TA_AR
	bsr.w	ta_chsel
	bsr.w	td_iso_cancel
	move.w	#TI_NFC+4,TD_NFCV	; 12 figure images: 8 + 4 in
	move.w	#1974,d1		; VRAM 1974-2037
	sub.w	TD_BASE,d1
	move.w	d1,TD_PEND
	bsr.w	.unfr
	bsr.w	ta_reset
	bsr.w	ta_pblank		; (the game's arena / view words off)
	lea	TD_FC,a0		; figure images: the game wrote over
	moveq	#TD_NFC-1,d1		; them meanwhile (combat): all again
.fc:	move.l	#$FFFF0000,(a0)+
	dbra	d1,.fc
	move.w	#120,TA_WFF		; (and its window words, a while)
	move.w	#$5A71,TA_ON
	move.w	#1,TD_VALID
.snap:	move.w	$FF0E8E,TD_ICX		; camera on the game camera's cell
	move.w	$FF0E90,TD_ICY
	bsr.w	td_iso_snap
	bra.w	td_iso_cam
.leave:	bra.w	ta_out
.same:	move.w	#1,TD_VALID
	bsr.w	ta_fblk			; (writes that miss the sprite table
	tst.w	d0			; land on it: keep it blank)
	tst.w	d0			; on: room-bitmap and frame words the
	beq.w	.o			; game put in the window go blank (they
	bsr.w	ta_hud			; would show our tiles), every 4th tick
	move.w	TD_MSG,d0		; each; the HUD words every tick. A
	cmp.w	TA_MSG0,d0		; message gone or a new area: both
	beq.s	.mq			; every tick for a while (the game puts
	move.w	d0,TA_MSG0		; its old picture back under the box)
	tst.w	d0
	bne.s	.mq
	move.w	#3,TA_WFQ
	move.w	#60,TA_WFF
.mq:	tst.w	TA_WFQ
	beq.s	.nq
	subq.w	#1,TA_WFQ
	subq.w	#1,TD_BUSY
	bsr.w	td_winfix
	move.w	#1,TD_UNFR
	bsr.w	td_iso_winfix
	clr.w	TD_UNFR
	addq.w	#1,TD_BUSY
	rts
.nq:	addq.w	#1,TD_WFC
	move.w	TD_WFC,d0
	andi.w	#3,d0
	beq.s	.unfr
	cmpi.w	#2,d0
	bne.s	.o
	subq.w	#1,TD_BUSY
	bsr.w	td_winfix		; (also: is a message showing)
	addq.w	#1,TD_BUSY
	rts
.unfr:	move.w	#1,TD_UNFR		; the frame off the window
	subq.w	#1,TD_BUSY
	bsr.w	td_iso_winfix
	addq.w	#1,TD_BUSY
	clr.w	TD_UNFR
.o:	rts

ta_out:	; the pre-drawn view off: records 16-17 and 6 back, the game's
	; sprites that show them too, the bars (window rows 0, 27) blank
	move.l	d2,-(a7)
	bsr.w	ta_sprb
	move.w	sr,-(a7)
	move.w	#$2700,sr
	move.w	#$1000,d0
	bsr.w	.bar
	move.w	#$1000+27*128,d0
	bsr.w	.bar
	move.w	(a7)+,sr
	clr.w	TA_ON			; the iso picture's tiles, pool and
	clr.w	TD_VALID		; plane come back (td_iso_load)
	move.w	#1,TD_CINV		; (the game's picture: every row, td_cdma)
	clr.w	TD_TILES
	move.w	#TA_HUD>>19,d0		; records 16-17 back from their copy
	move.w	d0,TA_B7
	move.b	d0,$A130FF
	lea	$380000+(TA_HUD&$7FFFF),a0
	move.w	#1834*32,d0
	move.w	sr,-(a7)
	move.w	#$2700,sr
	bsr.w	td_vwrite
	move.w	#204*8-1,d1
.hr:	move.l	(a0)+,VDP_DATA
	dbra	d1,.hr
	move.w	(a7)+,sr
	move.w	#436*32,d0		; record 6 (frame art) right after it,
	moveq	#7-1,d2			; 64 tiles a go
.r6:	move.w	sr,-(a7)
	move.w	#$2700,sr
	move.w	d0,-(a7)
	bsr.w	td_vwrite
	move.w	#64*8-1,d1
	tst.w	d2
	bne.s	.r7
	move.w	#(438-6*64)*8-1,d1
.r7:	move.l	(a0)+,VDP_DATA
	dbra	d1,.r7
	move.w	(a7)+,d0
	move.w	(a7)+,sr
	add.w	#64*32,d0
	dbra	d2,.r6
	move.w	TD_BASE,d0		; the room bitmap's tiles we used: clear
	add.w	#64,d0			; (the game redraws only its window
	move.w	#209-1,d1		; there; the rest showed our tiles)
	bsr.s	.clr
	move.w	TD_BASE,d0
	add.w	#401,d0
	move.w	#427-1,d1
	bsr.s	.clr
	move.l	(a7)+,d2
	rts
.bar:	bsr.w	td_vwrite
	moveq	#40-1,d1
.b:	move.w	FONTBLK,VDP_DATA
	dbra	d1,.b
	rts
.clr:	; tiles d0.. (d1 + 1 of them) <- 0, 16 a go
	lsl.w	#5,d0
.c0:	move.w	sr,-(a7)
	move.w	#$2700,sr
	move.w	d0,-(a7)
	bsr.w	td_vwrite
	moveq	#16-1,d2
.c1:	moveq	#8-1,d0
.c2:	move.l	#0,VDP_DATA
	dbra	d0,.c2
	subq.w	#1,d1
	bmi.s	.c3
	dbra	d2,.c1
.c3:	move.w	(a7)+,d0
	move.w	(a7)+,sr
	add.w	#16*32,d0
	tst.w	d1
	bpl.s	.c0
	rts

ta_hud:	; no gold, time, food / water words: td_hsrc's cells blank
	tst.w	TD_MSGF			; dialogue drawing: its cells are
	bne.w	.o			; not HUD words to blank
	tst.w	TD_MSG			; (unless a message is in those rows)
	bne.w	.o
	ifd	SIZE8M
	bsr.w	cm_hold			; (or one is being drawn: its words
	bne.w	.o			; are queued, the cells still blank)
	endif
	tst.w	TA_HUDK			; only once the game wrote those rows
	bne.s	.go			; (and every 16th frame): each frame it
	move.w	FRAME,d0		; read 13 VRAM words and queued 40 more,
	andi.w	#15,d0			; in VBlank too
	bne.w	.o
.go:
	movem.l	d2-d3/a2,-(a7)
	move.w	#$1000+20*128+3*2,d2	; a message shows on row 20 where no
.m:	move.w	d2,d0			; HUD word goes (portrait cols 3-5,
	bsr.w	td_vread		; text from col 10): leave it be
	andi.w	#$7FF,d0
	cmp.w	FONTBLK,d0
	bne.w	.x
	addq.w	#2,d2
	cmpi.w	#$1000+20*128+6*2,d2
	bne.s	.m1
	move.w	#$1000+20*128+10*2,d2
.m1:	cmpi.w	#$1000+20*128+22*2,d2
	bcs.s	.m
	tst.w	TB_HMK			; (its words of last time still queued,
	bne.w	.x			; or the queue short of room: next
	move.w	#128,d1			; frame)
	bsr.w	tb_room
	bhi.w	.x
	clr.w	TA_HUDK
	lea	td_hsrc(pc),a2
	moveq	#20,d2			; row
.r:	moveq	#0,d3
	move.b	(a2)+,d3		; first column
	move.w	d2,d0
	lsl.w	#7,d0
	add.w	d3,d0
	add.w	d3,d0
	add.w	#$1000,d0
	move.w	sr,-(a7)
	move.w	#$2700,sr
	bsr.w	tb_q			; (to the queue: tb_*)
	bne.s	.d
	bsr.w	tb_at
	moveq	#0,d0
	move.b	(a2)+,d0
	sub.w	d3,d0
	move.w	FONTBLK,d1
.cq:	bsr.w	tb_w
	dbra	d0,.cq
	bra.s	.cd
.d:
	ifd	VBCNT
	btst	#3,VDP_CTRL+1
	bne.s	.vb8
	moveq	#1,d1
	add.b	(a2),d1
	sub.w	d3,d1
	add.l	d1,($FF7EA0+8).l
.vb8:
	endif
	bsr.w	td_vwrite
	moveq	#0,d1
	move.b	(a2)+,d1
	sub.w	d3,d1
.c:	move.w	FONTBLK,VDP_DATA
	dbra	d1,.c
.cd:	move.w	(a7)+,sr
	addq.w	#1,d2
	cmpi.w	#26,d2
	bcs.s	.r
	move.w	sr,-(a7)		; queued: none more until these are out
	move.w	#$2700,sr
	bsr.w	tb_q
	bne.s	.h
	move.w	TB_TL,TB_HMK
.h:	move.w	(a7)+,sr
.x:	movem.l	(a7)+,d2-d3/a2
.o:	rts

ta_sprb:	; ... and back where the game had them (ta_out)
	movem.l	d1-d5,-(a7)
	move.w	#-$100,d5
	bra.s	ta_spr0
ta_spr:	; the game's sprites showing records 16-17 (pad, gauges): off
	; screen, 256 lines down (their tiles are ours here). They stay
	; there until the game rewrites a sprite (td_gcov's TD_SCVK):
	; 67 slots read with interrupts masked cost 12% of a busy
	; frame, so only then, and every 8th frame to be safe.
	tst.w	TD_SCVK
	bne.s	.run
	move.w	FRAME,d0
	andi.w	#7,d0
	beq.s	.run
	rts
.run:	movem.l	d1-d5,-(a7)
	move.w	#$100,d5
ta_spr0:	; all game slots 1-67, not chain walk: menu_format segments
	; the chain, hide and restore saw different segments and scroll
	; pieces stayed 256 lines below screen
	moveq	#1,d2
	moveq	#67-1,d3
.l:	move.w	d2,d4
	lsl.w	#3,d4
	add.w	SPRBASE,d4
	move.w	sr,-(a7)
	move.w	#$2700,sr
	move.w	d4,d0			; y, link and tile in one read
	bsr.w	td_vcmd
	move.l	d0,VDP_CTRL
	move.w	VDP_DATA,d1
	move.w	VDP_DATA,d0		; link word, ignored
	move.w	VDP_DATA,d0		; tile word
	tst.w	d1
	beq.s	.k
	add.w	d5,d1			; off (back on) screen already
	cmpi.w	#$80,d1
	bcs.s	.k
	cmpi.w	#$200,d1
	bcc.s	.k
	andi.w	#$7FF,d0
	cmpi.w	#1834,d0
	bcs.s	.k
	cmpi.w	#2038,d0
	bcc.s	.k
	move.w	d4,d0
	bsr.w	td_vwrite
	move.w	d1,VDP_DATA
	move.w	#1,TD_SCVK		; (off screen now: td_gcov again)
.k:	move.w	(a7)+,sr
	addq.w	#1,d2
	dbra	d3,.l
	movem.l	(a7)+,d1-d5
	rts

ta_rub:	; Track the controller's figure, else the game camera cell.
	; The projected target is eased once in ta_clamp.
	cmpi.w	#TD_TF,TD_PERIOD	; follow the sliding dragon even with TA_CTL off
	beq.s	.figure
	tst.w	TA_CTL
	beq.s	.cell
.figure:
	tst.w	TD_LEADOK
	beq.s	.cell
	move.w	TD_LEADX,d0		; (past the area's left or top edge,
	bpl.s	.lx			; walking out: the edge. Negative, the
	moveq	#0,d0			; unsigned view math put the camera
.lx:	move.w	TD_LEADY,d1		; 8000 px away: a black redraw of
	bpl.s	.ly			; nowhere before the exit)
	moveq	#0,d1
.ly:	mulu.w	#TI_CU/16,d0
	mulu.w	#TI_CU/16,d1
	bra.s	.set
.cell:	move.w	TD_CGX,d0
	move.w	TD_CGY,d1
	mulu.w	#TI_CU,d0
	mulu.w	#TI_CU,d1
.set:	move.w	d0,TD_CMX
	move.w	d1,TD_CMY
	rts

ta_pcheck:	; td_frame_go: one cell of the window still ours? (-> d0 = 0;
	; if not, the window is filled again)
	cmpi.w	#$8000,TA_L
	beq.s	.o
	movem.l	d4-d5,-(a7)
	move.w	TA_T,d5
	add.w	#14,d5
	move.w	TA_L,d4
	add.w	#20,d4
	bsr.w	ta_cell
	lea	TA_SH,a0
	move.w	(a0,d0.w),d1
	movem.l	(a7)+,d4-d5
	beq.s	.o			; (not written yet)
	move.w	d1,-(a7)
	bsr.w	td_vread		; d0 = the plane word there
	andi.w	#$7FF,d0
	move.w	(a7)+,d1
	move.w	d0,-(a7)
	move.w	FONTBLK,d0
	cmpi.w	#$FFFF,d1
	beq.s	.c
	move.w	d1,d0
	subq.w	#1,d0
	bsr.w	ta_vt
.c:	andi.w	#$7FF,d0
	cmp.w	(a7)+,d0
	beq.s	.o
	move.w	#1,TA_BAD
.o:	moveq	#0,d0
	rts

ta_fblk:	; the font blank tile (every blank window cell) blank again, if
	; anything wrote over it; keeps d0
	movem.l	d0-d1,-(a7)
	move.w	FONTBLK,d0
	lsl.w	#5,d0
	move.w	sr,-(a7)
	move.w	#$2700,sr
	move.w	d0,-(a7)
	bsr.w	td_vread
	move.w	d0,d1
	move.w	(a7)+,d0
	addq.w	#2,d0
	move.w	d0,-(a7)
	bsr.w	td_vread
	or.w	d0,d1
	move.w	(a7)+,d0
	subq.w	#2,d0
	tst.w	d1
	beq.s	.ok
	bsr.w	td_vwrite
	moveq	#8-1,d1
.c:	move.l	#0,VDP_DATA		; (not clr: it reads the port first)
	dbra	d1,.c
.ok:	move.w	(a7)+,sr
	movem.l	(a7)+,d0-d1
	rts

ta_pblank:	; the plane all blank at once (256 cells a go)
	bsr.w	tb_drop			; (queued words would come back)
	movem.l	d2-d4,-(a7)
	moveq	#0,d4			; once (all blank, 256 cells a go):
	moveq	#8-1,d2			; no old area at the new scroll
.pb:	move.w	sr,-(a7)
	move.w	#$2700,sr
	move.w	d4,d0
	bsr.w	td_vwrite
	move.w	FONTBLK,d1
	swap	d1
	move.w	FONTBLK,d1
	moveq	#128-1,d3
.pw:	move.l	d1,VDP_DATA
	dbra	d3,.pw
	move.w	(a7)+,sr
	add.w	#512,d4
	dbra	d2,.pb
	movem.l	(a7)+,d2-d4
	rts

ta_rehash:	; TA_HEAD / TA_NX again from TA_ID
	movem.l	d2-d4/a2,-(a7)
	lea	TA_HEAD,a0
	move.w	#512/2-1,d0
.h:	clr.l	(a0)+
	dbra	d0,.h
	lea	TA_HEAD,a0
	lea	TA_ID,a1
	lea	TA_NX,a2
	moveq	#0,d3			; slot
.s:	move.l	(a1)+,d4
	bmi.s	.n
	bsr.w	ta_hash			; d2 = bucket * 2
	move.w	d3,d0
	add.w	d0,d0
	move.w	(a0,d2.w),(a2,d0.w)
	move.w	d3,d0
	addq.w	#1,d0
	move.w	d0,(a0,d2.w)
.n:	addq.w	#1,d3
	cmpi.w	#TA_N,d3
	bcs.s	.s
	movem.l	(a7)+,d2-d4/a2
	rts

ta_reset:
	bsr.w	tb_drop			; (all drawn again from scratch)
	move.w	#TA_GLY,d6
	bsr.w	ta_glyphs		; (records 16-17 came back meanwhile)
	lea	TA_HEAD,a0
	move.w	#512/2-1,d0
.h:	clr.l	(a0)+
	dbra	d0,.h
	lea	TA_SH,a0
	move.w	#2048/2-1,d0
.s:	clr.l	(a0)+
	dbra	d0,.s
	lea	TA_ID,a0
	move.w	#TA_N-1,d0
.i:	move.l	#-1,(a0)+
	dbra	d0,.i
	bsr.w	ta_norc
	clr.w	TA_HAND
	clr.w	TA_BAD
	move.w	FONTBLK,d0		; the font blank blank again
	lsl.w	#5,d0
	move.w	sr,-(a7)
	move.w	#$2700,sr
	bsr.w	td_vwrite
	moveq	#8-1,d1
.fb:	move.l	#0,VDP_DATA		; (not clr: it reads the port first)
	dbra	d1,.fb
	move.w	(a7)+,sr
	move.w	#-1,TA_PR
	bsr.w	ta_phnow
	move.w	d0,TA_PH
	move.w	#$8000,TA_L
	move.w	#-1,TA_B6
	move.w	#-1,TA_B7
	rts

ta_norc:	; no cell uses any slot
	lea	TA_RC,a0
	move.w	#TA_N-1,d0
.r:	clr.w	(a0)+
	dbra	d0,.r
	rts

ta_clamp:	; td_iso_cam: the camera stays inside the loaded window
	cmpi.w	#$5A71,TA_ON
	bne.w	.o
	move.w	TD_IGX,TA_RGX
	move.w	TD_IGY,TA_RGY
	movem.l	a0-a1/d2,-(a7)
	lea	TD_IGX,a0		; a target 64 px or more away: a snap
	lea	TA_CX,a1		; only when seen twice running (a
	bsr.w	.far			; single wild one, (0,1) while the game
	bne.s	.f1			; is busy, shook the scroll, #308)
	lea	TD_IGY,a0
	lea	TA_CY,a1
	bsr.w	.far
	bne.s	.f1
	clr.w	TA_FARN
	bra.s	.f2
.f1:	tst.w	TA_FARN
	bne.s	.f3
	move.w	#1,TA_FARN		; the first: keep the last view
	move.l	TA_CX,d0
	addq.l	#8,d0
	asr.l	#4,d0
	move.w	d0,TD_IGX
	move.l	TA_CY,d0
	addq.l	#8,d0
	asr.l	#4,d0
	move.w	d0,TD_IGY
	bra.s	.f4
.f3:	clr.w	TA_FARN
.f2:
	lea	TD_IGX,a0		; shown: eased toward the target, a
	lea	TA_CX,a1		; 16th of the way a frame in 1/16 px
	bsr.w	.lim			; (a zigzag of the leader's diagonal
	lea	TD_IGY,a0		; steps comes out a straight glide; the
	lea	TA_CY,a1		; rounding even both ways, #308), at
	bsr.w	.lim			; most 3 px a frame; 64 px or more: a
.f4:	movem.l	(a7)+,a0-a1/d2		; snap. The window follows it
	move.w	TD_IGX,TA_GX
	move.w	TD_IGY,TA_GY
	move.w	TA_L,d0
	cmpi.w	#$8000,d0
	beq.w	.o
	lsl.w	#3,d0			; columns L .. L+41 hold x 8L .. 8L+16
	cmp.w	TD_IGX,d0
	ble.s	.k1
	move.w	d0,TD_IGX
.k1:	add.w	#16+8*(TA_W-42),d0
	cmp.w	TD_IGX,d0
	bge.s	.k2
	move.w	d0,TD_IGX
.k2:	move.w	TA_T,d0			; rows T .. T+27: screen line 8 at
	lsl.w	#3,d0			; plane line IGY + 2
	subq.w	#2,d0
	cmp.w	TD_IGY,d0
	ble.s	.k3
	move.w	d0,TD_IGY
.k3:	add.w	#16,d0
	cmp.w	TD_IGY,d0
	bge.s	.k4
	move.w	d0,TD_IGY
.k4:	moveq	#0,d1			; and inside the window as it was when
	move.w	TB_FL,d0		; the queue was last empty (lines still
	sub.w	TA_L,d0			; queued are not on the plane yet; one
	addq.w	#1,d0			; line apart at most, else not known)
	cmpi.w	#2,d0
	bhi.s	.h2
	move.w	TB_FL,d0
	lsl.w	#3,d0
	cmp.w	TD_IGX,d0
	ble.s	.h1
	move.w	d0,TD_IGX
	moveq	#1,d1
.h1:	add.w	#16+8*(TA_W-42),d0
	cmp.w	TD_IGX,d0
	bge.s	.h2
	move.w	d0,TD_IGX
	moveq	#1,d1
.h2:	move.w	TB_FT,d0
	sub.w	TA_T,d0
	addq.w	#1,d0
	cmpi.w	#2,d0
	bhi.s	.h4
	move.w	TB_FT,d0
	lsl.w	#3,d0
	subq.w	#2,d0
	cmp.w	TD_IGY,d0
	ble.s	.h3
	move.w	d0,TD_IGY
	moveq	#1,d1
.h3:	add.w	#16,d0
	cmp.w	TD_IGY,d0
	bge.s	.h4
	move.w	d0,TD_IGY
	moveq	#1,d1
.h4:
	ifd	VBCNT
	add.l	d1,($FF7EA0+20).l	; (frames the camera waited for VBlank)
	endif
.sm:	clr.w	TA_HELD
	lea	TD_IGX,a0		; held at the window's edge: the
	lea	TA_CX,a1		; easing goes on from there
	bsr.s	.rs
	lea	TD_IGY,a0
	lea	TA_CY,a1
.rs:	move.l	(a1),d0
	addq.l	#8,d0
	asr.l	#4,d0
	cmp.w	(a0),d0
	beq.s	.rs1
	move.w	(a0),d0
	ext.l	d0
	asl.l	#4,d0
	move.l	d0,(a1)
	move.w	#1,TA_HELD
.rs1:	rts
.far:	move.w	(a0),d0			; Z clear: (a0) 64 px or more from
	ext.l	d0			; the eased view (a1)
	asl.l	#4,d0
	sub.l	(a1),d0
	bpl.s	.fa
	neg.l	d0
.fa:	cmpi.w	#TD_TF,TD_PERIOD	; (the dragon: 4-6 cells a step
	beq.s	.fd			; glide too, #308)
	cmpi.l	#64*16,d0
	bra.s	.fe
.fd:	cmpi.l	#192*16,d0
.fe:	scc	d0
	tst.b	d0
	rts
.lim:	move.w	(a0),d0
	ext.l	d0
	asl.l	#4,d0			; target, 1/16 px
	move.l	d0,d1
	sub.l	(a1),d1			; how far
	move.l	d1,d2
	bpl.s	.l1
	neg.l	d2
.l1:	move.l	d3,-(a7)
	moveq	#3*16,d3		; at most 3 px a frame, 64 px: a snap
	cmpi.w	#TD_TF,TD_PERIOD	; (the dragon: 8, 192)
	bne.s	.ld
	cmpi.l	#192*16,d2
	bcc.s	.sx
	move.l	#8*16,d3		; +128 is outside MOVEQ's signed byte
	bra.s	.le
.ld:	cmpi.l	#64*16,d2
	bcc.s	.sx
.le:	addq.l	#8,d2			; a 16th, rounded, the sign put back
	tst.w	TD_QUANT	; quantized: an 8th, so the camera
	beq.s	.le16		; settles inside one step instead of
	tst.w	$FF0110		; surging after each teleport and
	bne.s	.le16		; decaying till the next (uneven pace)
	lsr.l	#3,d2
	bra.s	.lecap
.le16:	lsr.l	#4,d2
.lecap:
	cmp.l	d3,d2
	bls.s	.l2
	move.l	d3,d2
.l2:	move.l	(a7)+,d3
	tst.l	d1
	bpl.s	.l3
	neg.l	d2
.l3:	add.l	(a1),d2
	move.l	d2,d0
	bra.s	.sn
.sx:	move.l	(a7)+,d3
.sn:	move.l	d0,(a1)
	addq.l	#8,d0			; shown: the nearest pixel
	asr.l	#4,d0
	move.w	d0,(a0)
.o:	rts

ta_start:
ta_stream:	; main loop, every frame: the window follows the camera
	cmpi.w	#$5A71,TA_ON
	bne.w	.x
	movem.l	d2-d7/a2-a6,-(a7)
	tst.w	TA_LOST			; the game decoded into DECBUF: a short
	beq.s	.nlo			; decode (a portrait) only hit the hash
	cmpi.w	#1,TA_LOST		; heads (TA_LOST 1): them again from the
	bne.s	.lo			; slots; else all from scratch
	clr.w	TA_LOST
	bsr.w	ta_rehash
	bra.s	.g
.lo:	clr.w	TA_LOST
	bsr.w	ta_reset
	move.w	#$8000,TA_L
	bra.s	.g
.nlo:	tst.w	TA_BAD
	beq.s	.g
	clr.w	TA_BAD
	move.w	#$8000,TA_L
	lea	TA_SH,a0		; (nothing on the plane is known)
	move.w	#2048/2-1,d0
.z:	clr.l	(a0)+
	dbra	d0,.z
.g:
	move.w	$FF0E8E,TD_ICX		; the glide: no picture to stay near
	bsr.w	ta_spr
	move.w	$FF0E90,TD_ICY
	move.w	TA_GX,d6
	asr.w	#3,d6			; d6/d7 = wanted left column, top row
	sub.w	#(TA_W-42)/2,d6
	move.w	TA_GY,d7		; (rows 1-26 show the picture, 0 and
	addq.w	#2,d7			; 27 are the bars: ta_bar)
	asr.w	#3,d7
	cmpi.w	#$8000,TA_L
	beq.w	.full
	moveq	#8,d1			; (in VBlank: one line at most)
	tst.w	TA_INV
	beq.s	.mx
	moveq	#1,d1
.mx:	move.w	d6,d0
	sub.w	TA_L,d0
	bpl.s	.a
	neg.w	d0
.a:	cmp.w	d1,d0			; a jump: all of it again
	bhi.w	.full
	move.w	d7,d0
	sub.w	TA_T,d0
	bpl.s	.b
	neg.w	d0
.b:	cmp.w	d1,d0
	bhi.w	.full
.lp:	tst.w	TB_PK			; a line under way: its rest first
	beq.s	.lp0
	bsr.w	ta_line
	bne.w	.done			; (the queue is short of room: next
.lp0:	move.w	TA_L,d0			; frame; the camera waits at the edge)
	cmp.w	d6,d0
	beq.s	.ly
	move.w	d0,d1			; one line past what VBlank has written
	sub.w	TB_FL,d1		; at most (each way): the next waits for
	cmp.w	d6,d0			; the queue to empty
	blt.s	.rt
	cmpi.w	#-1,d1
	bne.s	.left
	bra.s	.ly
.rt:	cmpi.w	#1,d1
	bne.s	.right
.ly:	move.w	TA_T,d0
	cmp.w	d7,d0
	beq.w	.done
	move.w	d0,d1
	sub.w	TB_FT,d1
	cmp.w	d7,d0
	blt.s	.dn
	cmpi.w	#-1,d1
	bne.s	.up
	bra.w	.done
.dn:	cmpi.w	#1,d1
	beq.w	.done
.down:	move.w	TA_T,d5
	bsr.w	ta_drow
	moveq	#3,d0
	bra.s	.st
.right:	move.w	TA_L,d4
	bsr.w	ta_dcol
	moveq	#1,d0
	bra.s	.st
.left:	move.w	TA_L,d4
	add.w	#TA_W-1,d4
	bsr.w	ta_dcol
	moveq	#2,d0
	bra.s	.st
.up:	move.w	TA_T,d5
	add.w	#TA_H-1,d5
	bsr.w	ta_drow
	moveq	#4,d0
.st:	move.w	d0,TB_PK		; the line in: ta_line, cell by cell
	clr.w	TB_PI
	bra.w	.lp
.full:
	tst.w	TA_INV			; not from VBlank: the main thread's
	bne.w	.vx			; job
	ifd	HELDPC
	move.w	FRAME,($FF7E30).l
	endif
	bsr.w	ta_norc
	move.w	d6,TA_L
	move.w	d7,TA_T
	clr.w	TB_PK
	addq.w	#1,TD_BUSY		; (no picture updates meanwhile: all
	move.w	#$8134,VDP_CTRL		; (the screen off meanwhile: a jump
	bsr.w	tb_all			; (the queue first, then directly)
	move.w	#1,TB_DIR
	moveq	#TA_H-1,d3		; of it at once is quicker), from the
.fr:	moveq	#0,d5			; middle out: the leader's surroundings
	lea	ta_mid(pc),a0		; first (#308)
	move.b	(a0,d3.w),d5
	add.w	TA_T,d5
	bsr.w	ta_frow
	cmpi.w	#10,d3			; the game's picture in the window
	beq.s	.fw			; (drawn meanwhile): off, twice
	cmpi.w	#20,d3
	bne.s	.fn
.fw:	move.w	#1,TD_UNFR
	bsr.w	td_iso_winfix
	clr.w	TD_UNFR
.fn:	dbra	d3,.fr
	clr.w	TB_DIR
	move.w	TA_L,TB_FL
	move.w	TA_T,TB_FT
	cmpi.w	#1,TD_DK		; showed old and new mixed, #308);
	beq.s	.dk			; loading in the dark: td_fadein lights
	move.w	#$8174,VDP_CTRL		; it (on here, the new place flashed
.dk:	subq.w	#1,TD_BUSY		; at full colour, then went black)
	ifd	HELDPC
	move.w	FRAME,($FF7E32).l
	endif
.done:	tst.w	TA_INV			; from VBlank: the line, nothing else
	bne.w	.vx			; (ta_want / ta_lifts call the game,
	bsr.w	ta_want			; which the main thread is inside;
					; the scans take a frame; #308)
	cmp.w	TA_AR,d0
	bne.s	.end
	tst.w	TA_PR			; terrain phase (water): a changed
	bpl.s	.sw			; phase is swept in, 3 rows a frame
	bra.s	.end			; no tile animation in the pre-drawn
	bsr.w	ta_phnow		; view: the row sweep showed (#308)
	cmp.w	TA_PH,d0
	beq.s	.end
	move.w	d0,TA_PH
	clr.w	TA_PR
.sw:	moveq	#3-1,d3
.sr:	move.w	TA_T,d5
	add.w	TA_PR,d5
	bsr.w	ta_rerow
	addq.w	#1,TA_PR
	cmpi.w	#TA_H,TA_PR
	bcs.s	.sn
	move.w	#-1,TA_PR
	bra.s	.end
.sn:	dbra	d3,.sr
.end:	bsr.w	ta_pref			; the leader's images ready
	bsr.w	ta_shim			; shallow water
	bsr.w	ta_chest		; chests the game opened
	tst.w	TA_CTL			; his neighbours' lifts
	beq.s	.nl
	bsr.w	ta_lifts
.nl:	bsr.w	ta_hud			; no HUD words, every frame
	bsr.w	ta_bar			; the bars and their numbers
	bsr.w	ta_occ			; terrain in front of the leader
	tst.w	TA_WFF			; the window, often after a change
	bpl.s	.nw			; (every 8th frame, ta_iframe counts:
	bclr	#7,TA_WFF		; this loop misses frames when busy)
	bsr.w	td_winfix
	move.w	#1,TD_UNFR
	bsr.w	td_iso_winfix
	clr.w	TD_UNFR
.vx:
.nw:	movem.l	(a7)+,d2-d7/a2-a6
.x:	rts

ta_chsel:	; TA_AR = the area to show: its chest block (ATL+758: a table
	; by area; the chests shown as the ROM's picture has them)
	movem.l	d0-d1/a0,-(a7)
	clr.l	TA_CHA
	clr.w	TA_CHD
	clr.w	TA_CHI
	clr.w	TA_CHN
	lea	TA_CHS,a0
	moveq	#80/2-1,d1
.z:	clr.w	(a0)+
	dbra	d1,.z
	move.l	ATL+758,d0
	beq.s	.o
	movea.l	d0,a0
	move.w	TA_AR,d1
	subq.w	#1,d1
	lsl.w	#2,d1
	move.l	(a0,d1.w),d0
	beq.s	.o
	move.l	d0,TA_CHA
	movea.l	d0,a0
	move.w	2(a0),TA_CHN
	move.w	(a0),d1
	mulu.w	#6,d1
	lea	4(a0,d1.w),a0
	move.l	a0,TA_CHE
.o:	movem.l	(a7)+,d0-d1/a0
	rts

ta_chest:	; main loop: 4 chests a call: the game's cell (chest 0x107 closed,
	; 0x108 open; door 0x112 / 0x113, a key swaps them) against the way
	; the atlas draws it; a change: that chest's or door's tiles in the
	; window again (the game opens it in a room)
	tst.l	TA_CHA
	beq.w	.r
	tst.w	TB_PK			; (a line under way, or the queue short
	bne.w	.r			; of room for a chest's cells: next frame)
	move.w	#256,d1
	bsr.w	tb_room
	bhi.w	.r
	movem.l	d0-d7/a0-a3,-(a7)
	movea.l	TA_CHA,a2
	move.w	(a2),d6
	move.w	TA_CHI,d5
	moveq	#4-1,d7
.l:	cmp.w	d6,d5
	bcs.s	.i
	moveq	#0,d5
.i:	move.w	d5,d0
	mulu.w	#6,d0
	lea	4(a2,d0.w),a3		; (x, y, open in the atlas)
	move.w	2(a3),-(a7)
	move.w	(a3),-(a7)
	jsr	(CELLREAD).l
	addq.w	#4,a7
	movea.l	d0,a0
	move.w	(a0),d0
	andi.w	#$1FF,d0
	move.w	4(a3),d1		; closed tile << 4 | open in the atlas
	move.w	d1,d2
	lsr.w	#4,d2
	sub.w	d2,d0			; 0 closed, 1 open
	cmpi.w	#1,d0
	bhi.s	.n			; (neither: as it was)
	andi.w	#1,d1
	eor.w	d1,d0			; 1 = the other way round
	lea	TA_CHS,a0
	cmp.b	(a0,d5.w),d0
	beq.s	.n
	move.b	d0,(a0,d5.w)
	tst.b	d0
	beq.s	.d
	addq.w	#1,TA_CHD
	bra.s	.u
.d:	subq.w	#1,TA_CHD
.u:	move.w	d5,d3
	bsr.s	ta_chdraw
.n:	addq.w	#1,d5
	dbra	d7,.l
	move.w	d5,TA_CHI
	movem.l	(a7)+,d0-d7/a0-a3
.r:	rts

ta_chdraw:	; d3 = chest, a2 = the block: its cells in the window again
	bsr.w	ta_ovclr		; (and the overlays)
	movem.l	d2-d7/a0-a3,-(a7)	; (to the queue: VBlank writes them)
	movea.l	TA_CHE,a3
	move.w	TA_CHN,d6
	beq.s	.x
	subq.w	#1,d6
.l:	move.l	4(a3),d0		; chest << 24 | tile id
	rol.l	#8,d0
	cmp.b	d3,d0
	bne.s	.n
	movea.l	TA_A,a1
	move.l	(a3),d0			; atlas row << 16 | column
	move.w	d0,d4
	sub.w	10(a1),d4
	swap	d0
	move.w	d0,d5
	sub.w	8(a1),d5
	move.w	d4,d0
	sub.w	TA_L,d0
	bmi.s	.n
	cmpi.w	#TA_W,d0
	bge.s	.n
	move.w	d5,d0
	sub.w	TA_T,d0
	bmi.s	.n
	cmpi.w	#TA_H,d0
	bge.s	.n
	move.l	a3,-(a7)
	move.w	d6,-(a7)
	bsr.w	ta_drop
	bsr.w	ta_fill
	move.w	(a7)+,d6
	movea.l	(a7)+,a3
.n:	addq.l	#8,a3
	dbra	d6,.l
.x:	movem.l	(a7)+,d2-d7/a0-a3
	rts

ta_shim:	; main loop: every 20 frames the shallow water (tile ids from
	; ATL+746: colours 2 / 4 of the blue tiles, and from ATL+750 the
	; fire, flag and fountain tiles) turns to its other phase, TA_SW;
	; the slots in use follow, a sweep of up to 240 slots and 20
	; uploads a frame (the swap is a wave, not a jump; #330). A busy room
	; (TV_BUSY figures listed or more) holds the water while he walks and
	; sweeps half as many slots a frame: the walk's work comes first
	cmpi.w	#TV_BUSY,TV_N
	bcs.s	.nb
	tst.w	TA_MOV
	beq.s	.nb
	rts
.nb:	movem.l	d0-d7/a0-a2,-(a7)
	move.w	FRAME,d0
	sub.w	TA_SWT,d0
	cmpi.w	#20,d0
	bcs.s	.sw
	move.w	FRAME,TA_SWT
	eori.w	#1,TA_SW
	clr.w	TA_SWC
.sw:	move.w	TA_SWC,d3
	cmpi.w	#TA_N,d3
	bcc.s	.s			; (the sweep is done: most frames)
	moveq	#20-1,d5
	cmpi.w	#TV_BUSY,TV_N
	bcs.s	.f
	moveq	#10-1,d5
.f:	move.w	#240-1,d6
	bsr.s	.ptr
.n:	cmpi.w	#TA_N,d3
	bcc.s	.s
	move.l	(a1),d4
	bmi.s	.k
	cmp.l	d7,d4
	bcs.s	.k
	tst.w	(a2)
	beq.s	.k
	move.w	#36+TB_SZ-TB_IDLE,d1	; (the queue busy with the walk: the
	bsr.w	tb_room			; rest of the sweep next frame)
	bhi.s	.s
	move.w	d3,d0
	bsr.w	ta_up
	subq.w	#1,d5
	bmi.s	.nx
	bsr.s	.ptr
.k:	addq.w	#1,d3
	addq.l	#4,a1
	addq.l	#2,a2
	dbra	d6,.n
	bra.s	.s
.nx:	addq.w	#1,d3
.s:	move.w	d3,TA_SWC
.o:	movem.l	(a7)+,d0-d7/a0-a2
	rts
.ptr:	move.l	ATL+746,d7		; the sweep's pointers: this slot's
	move.w	d3,d1			; id (a1) and count (a2)
	lsl.w	#2,d1
	lea	TA_ID,a1
	adda.w	d1,a1
	move.w	d3,d1
	add.w	d1,d1
	lea	TA_RC,a2
	adda.w	d1,a2
	rts

ta_vstream:	; VBlank, the main thread busy in game logic (a long tick
	; in a big room) and the camera held at the window's edge: the
	; window catches up here, not when the tick ends (the stop and go
	; of the scroll, #308). Only in routines that leave DECBUF alone.
	; The overlays too: cut only when the tick ended, they came up to 15
	; frames after the step (#405).
	cmpi.w	#$5A71,TA_ON
	bne.s	.x
	move.l	66+4(a7),d0		; interrupted PC (our caller's frame)
	lea	ta_vsl(pc),a0
.l:	move.l	(a0)+,d1
	beq.s	.x
	move.l	(a0)+,d2
	cmp.l	d1,d0
	bcs.s	.l
	cmp.l	d2,d0
	bcc.s	.l
	tst.w	TA_LOST			; only a line or so here: a refill
	bne.s	.x			; from VBlank took frames, and the
	tst.w	TA_BAD			; next VBlank did it again: the game
	bne.s	.x			; never ran (the freeze in the academy
	tst.w	TA_HELD			; cutscene, #308)
	beq.w	ta_occ
	move.w	#1,TA_INV
	bsr.w	ta_stream
	clr.w	TA_INV
.x:	rts
ta_vsl:	dc.l	$02155E,$021FE6		; world_tick
	dc.l	$0226BC,$0231D8		; combat_turn_run
	dc.l	$024676,$024916		; map_grid_place_chars
	dc.l	$01C83E,$01D9BA		; location_divide, move_cost_calc
	dc.l	$00DE8E,$00DF58		; mul32 .. math_udiv32
	dc.l	mg_find,mg_fend		; the grid search
	dc.l	0

ta_pfetch:	; idle frames: the 3 lines of tiles past the window ahead of
	; the camera into the slot cache (no plane words): a column or row
	; the walk brings in then needs no uploads that frame (#308)
	cmpi.w	#$5A71,TA_ON
	bne.w	.x
	cmpi.w	#$8000,TA_L
	beq.w	.x
	movem.l	d2-d7,-(a7)
	move.w	TA_GX,d0		; the camera's way (the larger axis)
	sub.w	TA_PFGX,d0
	move.w	TA_GX,TA_PFGX
	move.w	TA_GY,d1
	sub.w	TA_PFGY,d1
	move.w	TA_GY,TA_PFGY
	move.w	d0,d2
	bpl.w	.a0
	neg.w	d2
.a0:	move.w	d1,d3
	bpl.w	.a1
	neg.w	d3
.a1:	move.w	TA_PFD,d4
	cmpi.w	#64,d2			; (a jump: not a way)
	bcc.w	.kd
	cmpi.w	#64,d3
	bcc.w	.kd
	cmp.w	d3,d2
	bcs.w	.vy
	tst.w	d0
	beq.w	.kd
	moveq	#1,d4
	tst.w	d0
	bpl.w	.kd
	moveq	#2,d4
	bra.w	.kd
.vy:	moveq	#3,d4
	tst.w	d1
	bpl.w	.kd
	moveq	#4,d4
.kd:	cmp.w	TA_PFD,d4		; a new way or window: from the start
	bne.w	.rs
	move.w	TA_L,d0
	cmp.w	TA_PFL,d0
	bne.w	.rs
	move.w	TA_T,d0
	cmp.w	TA_PFT,d0
	beq.w	.go
.rs:	move.w	d4,TA_PFD
	move.w	TA_L,TA_PFL
	move.w	TA_T,TA_PFT
	clr.w	TA_PFP
.go:	tst.w	d4
	beq.w	.o
	moveq	#TA_H,d6		; line length: a column TA_H, a row TA_W
	cmpi.w	#3,d4
	bcs.w	.ll
	moveq	#TA_W,d6
.ll:	moveq	#6-1,d7			; 6 tiles a frame
.l:	move.w	#36+TB_SZ-TB_IDLE,d1	; (the queue busy with the walk: no
	bsr.w	tb_room			; prefetch)
	bhi.w	.o
	move.w	TA_PFP,d0
	move.w	d6,d1
	mulu.w	#3,d1
	cmp.w	d1,d0
	bcc.w	.o
	addq.w	#1,TA_PFP
	ext.l	d0
	divu.w	d6,d0			; d0 = line, high word = place
	move.l	d0,d1
	swap	d1
	move.w	TA_PFD,d2
	cmpi.w	#2,d2
	bhi.w	.row
	move.w	TA_T,d5			; columns: row = top + place
	add.w	d1,d5
	move.w	TA_L,d4
	cmpi.w	#1,d2
	bne.w	.lf
	add.w	#TA_W,d4		; right: past the last column
	add.w	d0,d4
	bra.w	.f
.lf:	subq.w	#1,d4			; left: before the first
	sub.w	d0,d4
	bra.w	.f
.row:	move.w	TA_L,d4			; rows: column = left + place
	add.w	d1,d4
	move.w	TA_T,d5
	cmpi.w	#3,d2
	bne.w	.up
	add.w	#TA_H,d5
	add.w	d0,d5
	bra.w	.f
.up:	subq.w	#1,d5
	sub.w	d0,d5
.f:	bsr.w	ta_look
	tst.l	d0
	bmi.w	.n
	bsr.w	ta_get
.n:	dbra	d7,.l
.o:	movem.l	(a7)+,d2-d7
.x:	rts

ta_phnow:	; -> d0 = the game's terrain phase (0/1)
	moveq	#0,d0
	tst.w	$FF0092
	beq.s	.o
	moveq	#1,d0
.o:	rts

ta_rerow:	; d5 = row: its cells again (the phase changed)
	movem.l	d3-d4,-(a7)
	move.w	TA_L,d4
	moveq	#TA_W-1,d3
.l:	bsr.w	ta_drop
	bsr.w	ta_fill
	addq.w	#1,d4
	dbra	d3,.l
	movem.l	(a7)+,d3-d4
	rts

ta_mid:	; .full row order (indexed by the count down): the middle out
	dc.b	0,27,1,26,2,25,3,24,4,23,5,22,6,21,7,20,8,19,9,18,10,17,11,16,12,15,13,14
	even

ta_line:	; the line TB_PK in, from its cell TB_PI, while the queue has
	; room for a cell (an upload and a word) -> Z set: in, TA_L / TA_T
	; moved; Z clear: the rest next frame
	movem.l	d3-d5,-(a7)
.l:	move.w	TB_PI,d3
	move.w	TB_PK,d0
	cmpi.w	#3,d0
	bcc.s	.r
	cmpi.w	#TA_H,d3		; a column: TA_H cells from TA_T
	bcc.s	.in
	move.w	TA_T,d5
	add.w	d3,d5
	move.w	TA_L,d4
	cmpi.w	#1,d0
	bne.s	.lf
	add.w	#TA_W,d4
	bra.s	.f
.lf:	subq.w	#1,d4
	bra.s	.f
.r:	cmpi.w	#TA_W,d3		; a row: TA_W cells from TA_L
	bcc.s	.in
	move.w	TA_L,d4
	add.w	d3,d4
	move.w	TA_T,d5
	cmpi.w	#3,d0
	bne.s	.up
	add.w	#TA_H,d5
	bra.s	.f
.up:	subq.w	#1,d5
.f:	moveq	#36+6,d1
	bsr.w	tb_room
	bhi.w	.wt
	bsr.w	ta_fill
	addq.w	#1,TB_PI
	bra.s	.l
.in:	move.w	TB_PK,d0
	clr.w	TB_PK
	subq.w	#2,d0
	bcs.s	.i1
	beq.s	.i2
	subq.w	#1,d0
	beq.s	.i3
	subq.w	#1,TA_T
	bra.s	.i
.i1:	addq.w	#1,TA_L
	bra.s	.i
.i2:	subq.w	#1,TA_L
	bra.s	.i
.i3:	addq.w	#1,TA_T
.i:	move.w	sr,-(a7)		; nothing queued: on the plane already
	move.w	#$2700,sr
	move.w	TB_TL,TB_MK		; queued: shown once flushed (tb_flush)
	bne.s	.q
	move.w	TA_L,TB_FL
	move.w	TA_T,TB_FT
.q:	move.w	TA_L,TB_ML
	move.w	TA_T,TB_MT
	move.w	(a7)+,sr
	moveq	#0,d0
	bra.s	.o
.wt:	moveq	#1,d0
.o:	movem.l	(a7)+,d3-d5
	rts

ta_frow:	; d5 = row: its 42 cells from TA_L
	movem.l	d3-d4,-(a7)
	move.w	TA_L,d4
	moveq	#TA_W-1,d3
.l:	bsr.w	ta_fill
	addq.w	#1,d4
	dbra	d3,.l
	movem.l	(a7)+,d3-d4
	rts

ta_fcol:	; d4 = column: its TA_H cells from TA_T
	movem.l	d3/d5,-(a7)
	move.w	TA_T,d5
	moveq	#TA_H-1,d3
.l:	bsr.w	ta_fill
	addq.w	#1,d5
	dbra	d3,.l
	movem.l	(a7)+,d3/d5
	rts

ta_drow:	; d5 = row leaves the window
	movem.l	d3-d4,-(a7)
	move.w	TA_L,d4
	moveq	#TA_W-1,d3
.l:	bsr.s	ta_drop
	addq.w	#1,d4
	dbra	d3,.l
	movem.l	(a7)+,d3-d4
	rts

ta_dcol:	; d4 = column leaves the window
	movem.l	d3/d5,-(a7)
	move.w	TA_T,d5
	moveq	#TA_H-1,d3
.l:	bsr.s	ta_drop
	addq.w	#1,d5
	dbra	d3,.l
	movem.l	(a7)+,d3/d5
	rts

ta_cell:	; d5 = row, d4 = column -> d0 = plane cell * 2
	move.w	d5,d0
	andi.w	#31,d0
	lsl.w	#6,d0
	move.w	d4,d1
	andi.w	#63,d1
	or.w	d1,d0
	add.w	d0,d0
	rts

ta_drop:	; the cell (d5, d4) stops using its slot
	bsr.s	ta_cell
	lea	TA_SH,a0
	move.w	(a0,d0.w),d0
	beq.s	.o
	cmpi.w	#$FFFF,d0
	beq.s	.o
	subq.w	#1,d0
	add.w	d0,d0
	lea	TA_RC,a0
	subq.w	#1,(a0,d0.w)
.o:	rts

ta_fill:	; the cell (d5, d4) <- its atlas tile (keeps d2-d7)
	tst.w	TQ_TL			; game text waiting, and VBlank: out
	beq.s	.nt			; first (#289: a refill after a
	btst	#3,VDP_CTRL+1		; conversation's portrait ran 35 frames
	beq.s	.nt			; and the next question's words waited,
	move.w	sr,-(a7)		; the box blank meanwhile)
	move.w	#$2700,sr
	bsr.w	tq_flush
	move.w	(a7)+,sr
.nt:
	movem.l	d2-d3/a2,-(a7)
	bsr.w	ta_look
	tst.l	d0
	bmi.s	.blank
	bsr.w	ta_get
	tst.w	d0
	bmi.s	.blank
	lea	TA_RC,a0
	add.w	d0,d0
	addq.w	#1,(a0,d0.w)
	lsr.w	#1,d0
	addq.w	#1,d0
	bra.s	.put
.blank:	move.w	#$FFFF,d0
.put:	move.w	d0,d3
	bsr.w	ta_cell
	lea	TA_SH,a2
	cmp.w	(a2,d0.w),d3
	beq.s	.o
	move.w	d3,(a2,d0.w)
	move.w	d0,d2			; plane B address (table $0000)
	move.w	FONTBLK,d1
	cmpi.w	#$FFFF,d3
	beq.s	.w
	move.w	d3,d0
	subq.w	#1,d0
	bsr.w	ta_vt
	move.w	d0,d1
.w:	move.w	d2,d0
	move.w	sr,-(a7)
	move.w	#$2700,sr
	bsr.w	tb_q			; (to the queue: tb_*)
	bne.s	.d
	bsr.w	tb_at
	bsr.w	tb_w
	bra.s	.dd
.d:
	ifd	VBCNT			; (count: the beam is drawing)
	btst	#3,VDP_CTRL+1
	bne.s	.vb4
	addq.l	#1,($FF7EA0+4).l
.vb4:
	endif
	bsr.w	td_vwrite
	move.w	d1,VDP_DATA
.dd:	move.w	(a7)+,sr
.o:	movem.l	(a7)+,d2-d3/a2
	rts

ta_vt:	; d0 = slot -> d0 = its VRAM tile: bank 64-272 (0-63: the game
	; writes its message there), 401-827, rec 6's 436-873
	cmpi.w	#209,d0
	bcs.s	.b
	cmpi.w	#636,d0
	bcs.s	.c
	cmpi.w	#1074,d0
	bcs.s	.r6
	add.w	#1834-1074,d0
	rts
.r6:	add.w	#436-636,d0
	rts
.c:	add.w	#401-209-64,d0
.b:	add.w	#64,d0
	add.w	TD_BASE,d0
	rts

ta_look:	; d5 = row, d4 = column -> d0.l = tile id, -1 blank
	; (uses d1-d2/a0-a1; TA_LDB = its front id)
	tst.w	TA_CHD			; a chest the other way round than the
	beq.w	ta_look1		; atlas has it: the tile of that way
	bsr.w	ta_look1
	tst.l	d0
	bmi.w	.o
	movem.l	d3/d6/a2,-(a7)
	movea.l	TA_A,a1
	move.w	d5,d1
	add.w	8(a1),d1		; key: atlas row << 16 | column
	swap	d1
	move.w	d4,d1
	add.w	10(a1),d1
	movea.l	TA_CHE,a2
	moveq	#0,d2			; entries lo .. hi (byte offsets)
	move.w	TA_CHN,d3
	lsl.w	#3,d3
.b:	cmp.w	d3,d2
	bcc.s	.n
	move.w	d2,d6
	add.w	d3,d6
	lsr.w	#1,d6
	andi.w	#$FFF8,d6		; the middle one
	cmp.l	(a2,d6.w),d1
	beq.s	.h
	bcs.s	.l
	addq.w	#8,d6
	move.w	d6,d2
	bra.s	.b
.l:	move.w	d6,d3
	bra.s	.b
.h:	tst.w	d6			; a tile of several chests: the run of
	beq.s	.f			; entries with this key, the last chest
	cmp.l	-8(a2,d6.w),d1		; that is the other way round wins
	bne.s	.f
	subq.w	#8,d6
	bra.s	.h
.f:	move.w	TA_CHN,d3
	lsl.w	#3,d3
	lea	TA_CHS,a0
.r:	move.l	4(a2,d6.w),d2		; chest << 24 | tile id
	rol.l	#8,d2
	andi.w	#$FF,d2
	tst.b	(a0,d2.w)
	beq.s	.x
	move.l	4(a2,d6.w),d0
	andi.l	#$FFFFFF,d0
	move.w	d6,d2			; its front id, after the entries
	lsr.w	#2,d2
	add.w	d3,d2
	move.w	(a2,d2.w),TA_LDB
.x:	addq.w	#8,d6
	cmp.w	d3,d6
	bcc.s	.n
	cmp.l	(a2,d6.w),d1
	beq.s	.r
.n:	movem.l	(a7)+,d3/d6/a2
.o:	rts
ta_look1:
	cmpi.w	#1,TA_AR		; the world (area 0) wraps both ways,
	bne.s	ta_look0		; 352 x 224 cells: cell (x, y) is at
	tst.w	d4			; (no lap either way, the usual: no
	bmi.s	.sl			; divisions; x - y is d4 / 2 here)
	move.w	d4,d0
	lsr.w	#1,d0
	move.w	d5,d1
	add.w	d0,d1
	cmpi.w	#2*352,d1
	bcc.s	.sl
	move.w	d5,d2
	sub.w	d0,d2
	cmpi.w	#2*224,d2
	bcs.s	ta_look0
.sl:
	movem.l	d4-d5,-(a7)		; row x + y, column 14 (x - y) / 8, so
	move.w	d4,d0			; a lap is (352, 44 CU/8) or (224, -28 CU/8)
	lsl.w	#3,d0			; tiles: a tile past an edge is the
	addq.w	#4,d0			; one that many laps back (#308)
	ext.l	d0
	divs.w	#TI_CU/8,d0		; x - y (the tile's middle)
	move.w	d5,d1
	add.w	d0,d1			; 2x
	ext.l	d1
	divs.w	#2*352,d1
	swap	d1
	tst.w	d1
	swap	d1
	bpl.s	.w1
	subq.w	#1,d1			; laps east (floor)
.w1:	move.w	d5,d2
	sub.w	d0,d2			; 2y
	ext.l	d2
	divs.w	#2*224,d2
	swap	d2
	tst.w	d2
	swap	d2
	bpl.s	.w2
	subq.w	#1,d2			; laps south (floor)
.w2:	move.w	d1,d0
	muls.w	#352,d0
	sub.w	d0,d5
	move.w	d2,d0
	muls.w	#224,d0
	sub.w	d0,d5
	move.w	d1,d0
	muls.w	#44*TI_CU/8,d0
	sub.w	d0,d4
	move.w	d2,d0
	muls.w	#28*TI_CU/8,d0
	add.w	d0,d4
	bsr.s	ta_look0
	movem.l	(a7)+,d4-d5
	rts
ta_look0:
	movea.l	TA_A,a1
	move.w	d5,d1
	add.w	8(a1),d1		; atlas row
	tst.w	d1
	bmi.w	.out
	cmp.w	(a1),d1
	bcc.w	.out
	move.w	d4,d2
	add.w	10(a1),d2		; atlas column
	bmi.w	.out
	cmp.w	2(a1),d2
	bcc.w	.out
.in:	move.w	d1,d0			; block (row / 16) * BC + column / 16
	lsr.w	#4,d0
	mulu.w	6(a1),d0
	move.w	d2,-(a7)
	lsr.w	#4,d2
	add.w	d2,d0
	move.w	(a7)+,d2
	lsl.w	#2,d0
	lea	20(a1),a0
	move.l	(a0,d0.w),d0
	beq.w	.bl
	move.w	d1,-(a7)
	bsr.w	ta_map6
	move.w	(a7)+,d1		; its pair: u8 at (r & 15) 16 + c & 15
	andi.w	#15,d1
	lsl.w	#4,d1
	andi.w	#15,d2
	or.w	d2,d1
	moveq	#0,d0
	move.b	(a0,d1.w),d0		; pair k
	lea	256(a0),a0
	move.w	(a0)+,d2		; m: pairs 0..m-1 differ by phase
	move.w	(a0)+,d1		; pairs, then their front ids
	add.w	d0,d0
	move.w	(a0,d0.w),TA_LDB
	lsr.w	#1,d0
	add.w	d1,d1
	adda.w	d1,a0
	move.w	d0,d1			; 3 k
	add.w	d0,d0
	add.w	d1,d0
	cmp.w	d2,d1
	bcc.s	.p0			; k >= m: the same in both phases
	tst.w	TA_PH
	bne.s	.rd			; phase 1: the k-th u24 of m
.p0:	add.w	d2,d0			; phase 0: past the m phase-1 ids
	add.w	d2,d0
	add.w	d2,d0
.rd:	adda.w	d0,a0			; (u24 at any address: by bytes)
	moveq	#0,d0
	move.b	(a0)+,d0
	swap	d0
	move.b	(a0)+,d1
	lsl.w	#8,d1
	move.b	(a0),d1
	move.w	d1,d0
.o:	rts
.out:	; past the canvas of a zone that repeats (#308): its picture at
	; atlas row % period rows, column % period columns
	movea.l	16(a1),a0
	tst.w	-8(a0)
	beq.w	.bl
	ext.l	d1
	divs.w	-8(a0),d1
	swap	d1
	tst.w	d1
	bpl.s	.r1
	add.w	-8(a0),d1
.r1:	move.w	d4,d2
	add.w	10(a1),d2
	ext.l	d2
	divs.w	-6(a0),d2
	swap	d2
	tst.w	d2
	bpl.s	.c1
	add.w	-6(a0),d2
.c1:	bsr.w	.in
	clr.w	TA_LDB			; (nothing in front of anyone)
	rts
.bl:	; past the canvas, or a block not stored: the filler pattern (no
	; pink void), tile (row % pr) pc + column % pc of the area's 2 x
	; pr x pc (pr, pc at -4, -2 of the ids: 2 x 7 lattice, a
	; building's 5 x 11 stars)
	movea.l	16(a1),a0
	move.w	d5,d1
	add.w	8(a1),d1		; atlas row, column (either sign)
	move.w	d4,d2
	add.w	10(a1),d2
	move.w	-4(a0),d0
	mulu.w	#2000,d0
	add.w	d0,d1
	andi.l	#$FFFF,d1
	divu.w	-4(a0),d1
	swap	d1			; row % pr
	mulu.w	-2(a0),d1
	move.w	-2(a0),d0
	mulu.w	#2000,d0
	add.w	d0,d2
	andi.l	#$FFFF,d2
	divu.w	-2(a0),d2
	swap	d2			; column % pc
	add.w	d2,d1
	tst.w	TA_PH
	beq.s	.b0
	move.w	-4(a0),d0
	mulu.w	-2(a0),d0
	add.w	d0,d1			; phase 1: pr * pc further
.b0:	lsl.w	#2,d1
	move.l	(a0,d1.w),d0
	clr.w	TA_LDB			; (nothing in front of anyone)
	rts

ta_map6:	; d0 = ROM address -> a0 = where the CPU sees it (slot 6)
	cmpi.l	#$300000,d0
	bcs.s	.d
	move.l	d0,d1
	swap	d1
	lsr.w	#3,d1			; 512 KB bank
	cmp.w	TA_B6,d1
	beq.s	.s
	move.w	d1,TA_B6
	move.b	d1,$A130FD
.s:	andi.l	#$7FFFF,d0
	addi.l	#$300000,d0
.d:	movea.l	d0,a0
	rts

ta_get:	; d0.l = tile id -> d0.w = its slot (uploaded), -1 none free
	movem.l	d2-d4/a2,-(a7)
	move.l	d0,d4
	bsr.w	ta_hash			; d2 = bucket * 2
	lea	TA_HEAD,a0
	move.w	(a0,d2.w),d0
	lea	TA_ID,a1
	lea	TA_NX,a2
.f:	tst.w	d0
	beq.s	.miss
	subq.w	#1,d0
	move.w	d0,d1
	lsl.w	#2,d1
	cmp.l	(a1,d1.w),d4
	beq.w	.o
	add.w	d0,d0
	move.w	(a2,d0.w),d0
	bra.s	.f
.miss:	lea	TA_RC,a2		; a free slot from the hand on (a tight
	move.w	TA_HAND,d0		; scan: with the window full it walked
	move.w	d0,d1			; most of the slots, a quarter of a big
	add.w	d1,d1			; room's time, #308)
	lea	(a2,d1.w),a0
	move.w	#TA_N-1,d3
	sub.w	d0,d3
.s:	tst.w	(a0)+
	dbeq	d3,.s
	beq.s	.fnd
	movea.l	a2,a0			; then from the start to the hand
	move.w	d0,d3
	subq.w	#1,d3
	bmi.s	.none
.s2:	tst.w	(a0)+
	dbeq	d3,.s2
	beq.s	.fnd
.none:	moveq	#-1,d0
	bra.s	.o
.fnd:	move.l	a0,d0
	sub.l	a2,d0
	lsr.w	#1,d0
	subq.w	#1,d0
.got:	move.w	d0,d1
	addq.w	#1,d1
	cmpi.w	#TA_N,d1
	bcs.s	.g1
	moveq	#0,d1
.g1:	move.w	d1,TA_HAND
	bsr.s	ta_unlink
	lea	TA_ID,a1		; the slot: id, first in its bucket
	move.w	d0,d1
	lsl.w	#2,d1
	move.l	d4,(a1,d1.w)
	lea	TA_HEAD,a0
	lea	TA_NX,a2
	move.w	d0,d1
	add.w	d1,d1
	move.w	(a0,d2.w),(a2,d1.w)
	move.w	d0,d1
	addq.w	#1,d1
	move.w	d1,(a0,d2.w)
	bsr.w	ta_up
.o:	movem.l	(a7)+,d2-d4/a2
	rts

ta_hash:	; d4.l = id -> d2 = bucket * 2 (uses d1)
	move.l	d4,d1
	lsr.l	#8,d1
	lsr.l	#1,d1
	move.w	d4,d2
	eor.w	d1,d2
	andi.w	#511,d2
	add.w	d2,d2
	rts

ta_unlink:	; d0 = slot: out of its bucket (keeps d0, d2, d4)
	movem.l	d0/d2/d4,-(a7)
	move.w	d0,d3
	lsl.w	#2,d0
	lea	TA_ID,a1
	move.l	(a1,d0.w),d4
	bmi.s	.o			; free
	bsr.s	ta_hash
	lea	TA_HEAD,a0
	adda.w	d2,a0			; a0 -> the link holding slot + 1
	lea	TA_NX,a2
	move.w	d3,d1
	addq.w	#1,d1
.w:	move.w	(a0),d0
	beq.s	.o
	cmp.w	d1,d0
	beq.s	.cut
	subq.w	#1,d0
	add.w	d0,d0
	lea	(a2,d0.w),a0
	bra.s	.w
.cut:	add.w	d3,d3
	move.w	(a2,d3.w),(a0)
.o:	movem.l	(a7)+,d0/d2/d4
	rts

ta_shal:	; d1.l = shallow tile id, a2 = buffer -> a0 = its 32 bytes with
	; colours 2 and 4 swapped (the water's second phase: no palette
	; line is free, so the tile data itself changes, in the slot)
	lsl.l	#5,d1
	movea.l	TA_A,a0
	add.l	12(a0),d1
	bsr.w	ta_t7
	move.l	a1,-(a7)
	move.l	a2,-(a7)
	lea	ta_n24(pc),a1
	moveq	#32-1,d2
.l:	moveq	#0,d1
	move.b	(a0)+,d1
	move.b	(a1,d1.w),(a2)+
	dbra	d2,.l
	movea.l	(a7)+,a0
	movea.l	(a7)+,a1
	rts

ta_n24:	; byte -> byte with pixel values 2 and 4 swapped
	dc.b	0,1,4,3,2,5,6,7,8,9,10,11,12,13,14,15
	dc.b	16,17,20,19,18,21,22,23,24,25,26,27,28,29,30,31
	dc.b	64,65,68,67,66,69,70,71,72,73,74,75,76,77,78,79
	dc.b	48,49,52,51,50,53,54,55,56,57,58,59,60,61,62,63
	dc.b	32,33,36,35,34,37,38,39,40,41,42,43,44,45,46,47
	dc.b	80,81,84,83,82,85,86,87,88,89,90,91,92,93,94,95
	dc.b	96,97,100,99,98,101,102,103,104,105,106,107,108,109,110,111
	dc.b	112,113,116,115,114,117,118,119,120,121,122,123,124,125,126,127
	dc.b	128,129,132,131,130,133,134,135,136,137,138,139,140,141,142,143
	dc.b	144,145,148,147,146,149,150,151,152,153,154,155,156,157,158,159
	dc.b	160,161,164,163,162,165,166,167,168,169,170,171,172,173,174,175
	dc.b	176,177,180,179,178,181,182,183,184,185,186,187,188,189,190,191
	dc.b	192,193,196,195,194,197,198,199,200,201,202,203,204,205,206,207
	dc.b	208,209,212,211,210,213,214,215,216,217,218,219,220,221,222,223
	dc.b	224,225,228,227,226,229,230,231,232,233,234,235,236,237,238,239
	dc.b	240,241,244,243,242,245,246,247,248,249,250,251,252,253,254,255

ta_tget:	; d1.l = tile id, a2 = 32-byte buffer -> a0 = its 32 bytes
	; (uses d1-d2): ids from ATL+714 on are half-width, 16 bytes at
	; ATL+718 on, each pixel doubled here; from ATL+722 on: material
	; noise, made here from the one field all materials share (#308)
	cmp.l	ATL+734,d1		; a composite: ground + overlay
	bcc.w	ta_comp
	cmp.l	ATL+722,d1
	bcc.w	.g
	cmp.l	ATL+714,d1
	bcc.s	.h
	tst.w	TA_SW
	beq.s	.f
	cmp.l	ATL+746,d1		; shallow water, second phase (#330)
	bcs.s	.f
	cmp.l	ATL+750,d1		; fire, flags, fountains: an id of its own
	bcs.w	ta_shal			; (frame 0's pixels) and the other
	sub.l	ATL+750,d1		; frame's tile id in the partner table
	lsl.l	#2,d1
	movea.l	ATL+754,a0
	move.l	(a0,d1.l),d1
.f:	lsl.l	#5,d1
	movea.l	TA_A,a0
	add.l	12(a0),d1		; ROM address, in slot 7's window
	bra.w	ta_t7
.h:	sub.l	ATL+714,d1
	lsl.l	#4,d1
	add.l	ATL+718,d1
	bsr.w	ta_t7
	move.l	a1,-(a7)
	move.l	a2,-(a7)
	move.l	a3,-(a7)
	lea	ta_dbl(pc),a1		; even rows p p q q, odd rows p q p q
	lea	512(a1),a3		; (a dither where the half pixels
	moveq	#4-1,d2			; change: detail back, #308)
.e:	moveq	#0,d1
	move.b	(a0)+,d1
	add.w	d1,d1
	move.w	(a1,d1.w),(a2)+
	moveq	#0,d1
	move.b	(a0)+,d1
	add.w	d1,d1
	move.w	(a1,d1.w),(a2)+
	moveq	#0,d1
	move.b	(a0)+,d1
	add.w	d1,d1
	move.w	(a3,d1.w),(a2)+
	moveq	#0,d1
	move.b	(a0)+,d1
	add.w	d1,d1
	move.w	(a3,d1.w),(a2)+
	dbra	d2,.e
	movea.l	(a7)+,a3
	movea.l	(a7)+,a0
	movea.l	(a7)+,a1
	rts
.g:	sub.l	ATL+722,d1		; material 8 + variant
ta_gen:	; d1 = material 8 + variant, a2 = buffer -> a0 = a2, its noise
	movem.l	d0/d3-d6/a1-a3,-(a7)
	moveq	#7,d2
	and.w	d1,d2
	lsr.l	#3,d1
	lsl.l	#3,d1
	movea.l	ATL+726,a1
	adda.l	d1,a1			; c0 c1 c2 c3 t1 t2 t3 shift
	sub.b	7(a1),d2		; field row (variant - shift) & 7
	andi.w	#7,d2
	lsl.w	#6,d2
	movea.l	ATL+730,a0
	adda.w	d2,a0
	movea.l	a2,a3
	move.b	4(a1),d3
	move.b	5(a1),d4
	move.b	6(a1),d5
	moveq	#32-1,d6
.gp:	bsr.s	.px			; left pixel
	lsl.b	#4,d1
	move.b	d1,d2
	bsr.s	.px
	or.b	d1,d2
	move.b	d2,(a3)+
	dbra	d6,.gp
	movea.l	a2,a0
	movem.l	(a7)+,d0/d3-d6/a1-a3
	rts
.px:	moveq	#0,d1			; colour of the next field byte
	move.b	(a0)+,d0
	cmp.b	d3,d0
	bcs.s	.p
	addq.w	#1,d1
	cmp.b	d4,d0
	bcs.s	.p
	addq.w	#1,d1
	cmp.b	d5,d0
	bcs.s	.p
	addq.w	#1,d1
.p:	move.b	(a1,d1.w),d1
	rts
ta_comp:	; d1 = composite id: material noise, the object overlay over it
	sub.l	ATL+734,d1		; overlay 128 + material
	movem.l	d0/d3-d6/a1/a3,-(a7)
	move.l	d1,d6
	lsr.l	#7,d6			; d6 = overlay
	andi.l	#127,d1
	lsl.w	#3,d1
	moveq	#7,d0			; variant: the overlay's low bits
	and.w	d6,d0
	or.w	d0,d1
	bsr.w	ta_gen			; the ground into (a2)
	move.l	d6,d0			; its group of 8: address
	lsr.l	#3,d0
	lsl.l	#2,d0
	add.l	ATL+738,d0
	bsr.w	ta_map6
	move.l	(a0),d1
	bsr.w	ta_t7			; a0 = the group (one bank)
	lea	ta_pop(pc),a1
	moveq	#7,d5
	and.w	d6,d5
	bra.s	.sk1
.sk:	moveq	#0,d3			; skip one: 8 mask bytes + pixels
	moveq	#8-1,d4
.sc:	moveq	#0,d0
	move.b	(a0)+,d0
	add.b	(a1,d0.w),d3
	dbra	d4,.sc
	addq.w	#1,d3
	lsr.w	#1,d3
	adda.w	d3,a0
.sk1:	dbra	d5,.sk
	lea	8(a0),a1		; a1 = its pixels, 2 a byte
	movea.l	a2,a3
	moveq	#0,d5			; nibble: 0 high next
	moveq	#8-1,d6
.mb:	move.b	(a0)+,d3
	moveq	#4-1,d4
.pb:	add.b	d3,d3
	bcc.s	.h0
	bsr.s	.nib
	lsl.b	#4,d0
	andi.b	#$0F,(a3)
	or.b	d0,(a3)
.h0:	add.b	d3,d3
	bcc.s	.l0
	bsr.s	.nib
	andi.b	#$F0,(a3)
	or.b	d0,(a3)
.l0:	addq.l	#1,a3
	dbra	d4,.pb
	dbra	d6,.mb
	movea.l	a2,a0
	movem.l	(a7)+,d0/d3-d6/a1/a3
	rts
.nib:	move.b	(a1),d0
	not.b	d5
	beq.s	.lo
	lsr.b	#4,d0
	rts
.lo:	andi.b	#$0F,d0
	addq.l	#1,a1
	rts

tp_full:	; -> ne: no room to stage another leader image (uses d1;
	; the main loop's prefetch leaves the last one to the picture)
	moveq	#0,d1
	bsr.w	tb_q
	bne.s	.r			; (written directly)
	moveq	#TP_MAXI-1,d1
	tst.w	TP_ON
	beq.s	.c
	addq.w	#1,d1
.c:	cmp.w	TP_NI,d1
	shi	d1
	not.b	d1
	ext.w	d1
.r:	tst.w	d1
	rts

tp_img:	; d0 = VRAM address, d1 = ROM address of a 512-byte image
	; (interrupts masked) -> eq: staged for tp_flush; ne: write it now
	movem.l	d2/a0,-(a7)
	moveq	#1,d2
	bsr.w	tb_q
	bne.s	.x
	move.w	TP_NI,d2
	cmpi.w	#TP_MAXI,d2
	bcc.s	.x
	addq.w	#1,TP_NI
	lsl.w	#3,d2
	lea	TP_IM,a0
	adda.w	d2,a0
	move.l	d1,(a0)+
	move.w	d0,(a0)
	moveq	#0,d2
.x:	movem.l	(a7)+,d2/a0		; (flags kept)
	rts

tp_flush:	; VBlank's start (td_frame_go): the picture staged last frame
	; (ta_iframe; leader images also from the main loop, ta_pref)
	bsr.w	tb_q			; (TP is the queue's RAM: only while
	bne.w	.o			; it is ours)
	tst.w	TP_NI
	bne.s	.go
	tst.w	TP_PF
	beq.w	.o
.go:	move.w	sr,-(a7)
	move.w	#$2700,sr
	movem.l	d0-d3/a0-a2,-(a7)
	move.w	TP_NI,d3
	beq.s	.ni
	cmpi.w	#TP_MAXI,d3		; (RAM the game wrote over: none)
	bhi.s	.bad
	move.w	TA_B7,-(a7)
	lea	TP_IM,a2
	lea	VDP_DATA,a1
	subq.w	#1,d3
.im:	move.l	(a2)+,d1
	move.w	(a2)+,d0
	addq.w	#2,a2
	bsr.w	ta_t7			; a0 = the image
	bsr.w	td_vwrite
	moveq	#16-1,d1
.pc:	rept	8
	move.l	(a0)+,(a1)
	endr
	dbra	d1,.pc
	dbra	d3,.im
	move.w	(a7)+,d2		; slot 7 back as it was
	bmi.s	.bad
	move.w	d2,TA_B7
	move.b	d2,$A130FF
.bad:	clr.w	TP_NI
.ni:	btst	#0,TP_PF+1
	beq.s	.ns
	bsr.s	tp_sat
	cmpi.w	#2,TA_OVPEND		; the overlay's new tiles with the
	bne.s	.ns			; sprites that show them
	bsr.w	ta_ovw
.ns:	btst	#1,TP_PF+1
	beq.s	.nv
	bsr.w	tp_scw
.nv:	movem.l	(a7)+,d0-d3/a0-a2
	move.w	(a7)+,sr
.o:	rts

tp_sat:	; our TP_N sprites (TP_SAT) into slots TD_SLOT0.., linked
	movem.l	d0-d2/a0-a1,-(a7)
	bclr	#0,TP_PF+1
	moveq	#0,d0
	move.w	TP_N,d1
	beq.s	.l
	cmpi.w	#TD_NSLOT+2,d1		; (RAM the game wrote over: none)
	bhi.s	.x
	lea	TP_SAT,a0
	move.w	#TD_SLOT0*8,d0
	add.w	SPRBASE,d0
	bsr.w	td_vwrite
	lea	VDP_DATA,a1
	move.w	d1,d2
	subq.w	#1,d2
.c:	move.l	(a0)+,(a1)
	move.l	(a0)+,(a1)
	dbra	d2,.c
	move.w	-6(a0),d0		; the last one's size
.l:	bsr.s	tp_lnk
.x:	movem.l	(a7)+,d0-d2/a0-a1
	rts

tp_lnk:	; d1 = our sprites in slots TD_SLOT0.., d0 = the last one's size
	; (<< 8): after sprite 0, before the game's first sprite (TD_GHEAD)
	movem.l	d0-d3,-(a7)
	move.w	d0,d2
	andi.w	#$0F00,d2
	move.w	SPRBASE,d0		; sprite 0's link: the game's first
	addq.w	#2,d0			; sprite, unless it points at us
	bsr.w	td_vread
	move.w	d0,d3			; sprite 0 word 1
	andi.w	#$7F,d0
	cmpi.w	#TD_SLOT0,d0
	bcc.s	.ours
	move.w	d0,TD_GHEAD
.ours:	tst.w	d1
	beq.s	.none
	moveq	#TD_SLOT0-1,d0		; last sprite -> game's first sprite
	add.w	d1,d0
	move.w	d0,TD_STAIL		; (tq_s0: the game's sprite 0 link writes,
	or.w	d2,TD_STAIL		; sprite_set_link once a step while the pad
	lsl.w	#3,d0			; walks, cut ours off mid-frame: the
	add.w	SPRBASE,d0		; figures blinked)
	addq.w	#2,d0
	bsr.w	td_vwrite
	or.w	TD_GHEAD,d2
	move.w	d2,VDP_DATA
	moveq	#TD_SLOT0,d2		; sprite 0 -> first of ours
	bra.s	.lk
.none:	clr.w	TD_STAIL
	move.w	TD_GHEAD,d2
.lk:	andi.w	#$FF80,d3
	or.w	d2,d3
	move.w	SPRBASE,d0
	addq.w	#2,d0
	bsr.w	td_vwrite
	move.w	d3,VDP_DATA
	movem.l	(a7)+,d0-d3
	rts

ta_t7:	move.l	d1,d2			; d1 = ROM address -> a0 (slot 7)
	swap	d2
	lsr.w	#3,d2
	cmp.w	TA_B7,d2
	beq.s	.s
	move.w	d2,TA_B7
	move.b	d2,$A130FF
.s:	andi.l	#$7FFFF,d1
	addi.l	#$380000,d1
	movea.l	d1,a0
	rts

ta_up:	; slot d0 <- the 32 bytes of tile d4 (keeps d0): to the queue
	; (tb_*), written directly only with the screen off
	movem.l	d0/d2/a2,-(a7)
	move.l	d4,d1
	lea	TD_HB1,a2
	bsr.w	ta_tget
	bsr.w	ta_vt
	lsl.w	#5,d0
	move.w	sr,-(a7)
	move.w	#$2700,sr
	bsr.w	tb_q
	bne.s	.d
	cmpa.l	#$400000,a0		; from ROM: only where to read it
	bcc.s	.ram
	bsr.w	tb_rom
	bra.s	.o
.ram:	bsr.w	tb_at
	bsr.w	tb_32
	bra.s	.o
.d:
	ifd	VBCNT			; (count: the beam is drawing)
	btst	#3,VDP_CTRL+1
	bne.s	.vb0
	add.l	#16,($FF7EA0+0).l
.vb0:
	endif
	bsr.w	td_vwrite
	lea	VDP_DATA,a1
	move.l	(a0)+,(a1)
	move.l	(a0)+,(a1)
	move.l	(a0)+,(a1)
	move.l	(a0)+,(a1)
	move.l	(a0)+,(a1)
	move.l	(a0)+,(a1)
	move.l	(a0)+,(a1)
	move.l	(a0)+,(a1)
.o:	move.w	(a7)+,sr
	movem.l	(a7)+,d0/d2/a2
	rts

ta_pop:	; bits set per byte
	dc.b	0,1,1,2,1,2,2,3,1,2,2,3,2,3,3,4
	dc.b	1,2,2,3,2,3,3,4,2,3,3,4,3,4,4,5
	dc.b	1,2,2,3,2,3,3,4,2,3,3,4,3,4,4,5
	dc.b	2,3,3,4,3,4,4,5,3,4,4,5,4,5,5,6
	dc.b	1,2,2,3,2,3,3,4,2,3,3,4,3,4,4,5
	dc.b	2,3,3,4,3,4,4,5,3,4,4,5,4,5,5,6
	dc.b	2,3,3,4,3,4,4,5,3,4,4,5,4,5,5,6
	dc.b	3,4,4,5,4,5,5,6,4,5,5,6,5,6,6,7
	dc.b	1,2,2,3,2,3,3,4,2,3,3,4,3,4,4,5
	dc.b	2,3,3,4,3,4,4,5,3,4,4,5,4,5,5,6
	dc.b	2,3,3,4,3,4,4,5,3,4,4,5,4,5,5,6
	dc.b	3,4,4,5,4,5,5,6,4,5,5,6,5,6,6,7
	dc.b	2,3,3,4,3,4,4,5,3,4,4,5,4,5,5,6
	dc.b	3,4,4,5,4,5,5,6,4,5,5,6,5,6,6,7
	dc.b	3,4,4,5,4,5,5,6,4,5,5,6,5,6,6,7
	dc.b	4,5,5,6,5,6,6,7,5,6,6,7,6,7,7,8

ta_dbl:	; byte -> word, each pixel doubled
	dc.w	$0000,$0011,$0022,$0033,$0044,$0055,$0066,$0077,$0088,$0099,$00AA,$00BB,$00CC,$00DD,$00EE,$00FF
	dc.w	$1100,$1111,$1122,$1133,$1144,$1155,$1166,$1177,$1188,$1199,$11AA,$11BB,$11CC,$11DD,$11EE,$11FF
	dc.w	$2200,$2211,$2222,$2233,$2244,$2255,$2266,$2277,$2288,$2299,$22AA,$22BB,$22CC,$22DD,$22EE,$22FF
	dc.w	$3300,$3311,$3322,$3333,$3344,$3355,$3366,$3377,$3388,$3399,$33AA,$33BB,$33CC,$33DD,$33EE,$33FF
	dc.w	$4400,$4411,$4422,$4433,$4444,$4455,$4466,$4477,$4488,$4499,$44AA,$44BB,$44CC,$44DD,$44EE,$44FF
	dc.w	$5500,$5511,$5522,$5533,$5544,$5555,$5566,$5577,$5588,$5599,$55AA,$55BB,$55CC,$55DD,$55EE,$55FF
	dc.w	$6600,$6611,$6622,$6633,$6644,$6655,$6666,$6677,$6688,$6699,$66AA,$66BB,$66CC,$66DD,$66EE,$66FF
	dc.w	$7700,$7711,$7722,$7733,$7744,$7755,$7766,$7777,$7788,$7799,$77AA,$77BB,$77CC,$77DD,$77EE,$77FF
	dc.w	$8800,$8811,$8822,$8833,$8844,$8855,$8866,$8877,$8888,$8899,$88AA,$88BB,$88CC,$88DD,$88EE,$88FF
	dc.w	$9900,$9911,$9922,$9933,$9944,$9955,$9966,$9977,$9988,$9999,$99AA,$99BB,$99CC,$99DD,$99EE,$99FF
	dc.w	$AA00,$AA11,$AA22,$AA33,$AA44,$AA55,$AA66,$AA77,$AA88,$AA99,$AAAA,$AABB,$AACC,$AADD,$AAEE,$AAFF
	dc.w	$BB00,$BB11,$BB22,$BB33,$BB44,$BB55,$BB66,$BB77,$BB88,$BB99,$BBAA,$BBBB,$BBCC,$BBDD,$BBEE,$BBFF
	dc.w	$CC00,$CC11,$CC22,$CC33,$CC44,$CC55,$CC66,$CC77,$CC88,$CC99,$CCAA,$CCBB,$CCCC,$CCDD,$CCEE,$CCFF
	dc.w	$DD00,$DD11,$DD22,$DD33,$DD44,$DD55,$DD66,$DD77,$DD88,$DD99,$DDAA,$DDBB,$DDCC,$DDDD,$DDEE,$DDFF
	dc.w	$EE00,$EE11,$EE22,$EE33,$EE44,$EE55,$EE66,$EE77,$EE88,$EE99,$EEAA,$EEBB,$EECC,$EEDD,$EEEE,$EEFF
	dc.w	$FF00,$FF11,$FF22,$FF33,$FF44,$FF55,$FF66,$FF77,$FF88,$FF99,$FFAA,$FFBB,$FFCC,$FFDD,$FFEE,$FFFF
ta_dbl2:	; odd rows: p q p q
	dc.w	$0000,$0101,$0202,$0303,$0404,$0505,$0606,$0707,$0808,$0909,$0A0A,$0B0B,$0C0C,$0D0D,$0E0E,$0F0F
	dc.w	$1010,$1111,$1212,$1313,$1414,$1515,$1616,$1717,$1818,$1919,$1A1A,$1B1B,$1C1C,$1D1D,$1E1E,$1F1F
	dc.w	$2020,$2121,$2222,$2323,$2424,$2525,$2626,$2727,$2828,$2929,$2A2A,$2B2B,$2C2C,$2D2D,$2E2E,$2F2F
	dc.w	$3030,$3131,$3232,$3333,$3434,$3535,$3636,$3737,$3838,$3939,$3A3A,$3B3B,$3C3C,$3D3D,$3E3E,$3F3F
	dc.w	$4040,$4141,$4242,$4343,$4444,$4545,$4646,$4747,$4848,$4949,$4A4A,$4B4B,$4C4C,$4D4D,$4E4E,$4F4F
	dc.w	$5050,$5151,$5252,$5353,$5454,$5555,$5656,$5757,$5858,$5959,$5A5A,$5B5B,$5C5C,$5D5D,$5E5E,$5F5F
	dc.w	$6060,$6161,$6262,$6363,$6464,$6565,$6666,$6767,$6868,$6969,$6A6A,$6B6B,$6C6C,$6D6D,$6E6E,$6F6F
	dc.w	$7070,$7171,$7272,$7373,$7474,$7575,$7676,$7777,$7878,$7979,$7A7A,$7B7B,$7C7C,$7D7D,$7E7E,$7F7F
	dc.w	$8080,$8181,$8282,$8383,$8484,$8585,$8686,$8787,$8888,$8989,$8A8A,$8B8B,$8C8C,$8D8D,$8E8E,$8F8F
	dc.w	$9090,$9191,$9292,$9393,$9494,$9595,$9696,$9797,$9898,$9999,$9A9A,$9B9B,$9C9C,$9D9D,$9E9E,$9F9F
	dc.w	$A0A0,$A1A1,$A2A2,$A3A3,$A4A4,$A5A5,$A6A6,$A7A7,$A8A8,$A9A9,$AAAA,$ABAB,$ACAC,$ADAD,$AEAE,$AFAF
	dc.w	$B0B0,$B1B1,$B2B2,$B3B3,$B4B4,$B5B5,$B6B6,$B7B7,$B8B8,$B9B9,$BABA,$BBBB,$BCBC,$BDBD,$BEBE,$BFBF
	dc.w	$C0C0,$C1C1,$C2C2,$C3C3,$C4C4,$C5C5,$C6C6,$C7C7,$C8C8,$C9C9,$CACA,$CBCB,$CCCC,$CDCD,$CECE,$CFCF
	dc.w	$D0D0,$D1D1,$D2D2,$D3D3,$D4D4,$D5D5,$D6D6,$D7D7,$D8D8,$D9D9,$DADA,$DBDB,$DCDC,$DDDD,$DEDE,$DFDF
	dc.w	$E0E0,$E1E1,$E2E2,$E3E3,$E4E4,$E5E5,$E6E6,$E7E7,$E8E8,$E9E9,$EAEA,$EBEB,$ECEC,$EDED,$EEEE,$EFEF
	dc.w	$F0F0,$F1F1,$F2F2,$F3F3,$F4F4,$F5F5,$F6F6,$F7F7,$F8F8,$F9F9,$FAFA,$FBFB,$FCFC,$FDFD,$FEFE,$FFFF
ta_end:
	endif

; Only the command filter at $D432 sees zero depth. The real queue and
; MORE indicator remain intact. A6 is main_loop's frame here.
td_command_depth:
	ifd	SIZE8M
	btst	#0,$FF010F		; low byte of combat flags
	beq.s	.native
	tst.w	$FF0110			; never bypass scripted text
	bne.s	.native
	tst.w	$FF00AC
	bne.s	.allow
	cmpi.b	#$14,-4(a6)		; START opens combat options
	bne.s	.native
.allow:	moveq	#0,d0
	rts
	endif
.native:	jmp	($01E49A).l

	ifd	SIZE8M
td_turn_gate:
	cmpi.l	#$FFB0BC,GRIDPTR
	bne.s	.turn
	btst	#0,$FF010F
	beq.s	.turn
	tst.w	$FF0110
	bne.s	.turn
	tst.w	$FF00AC			; no attacks while choosing
	bne.s	.hold
	cmpi.w	#2,TD_ARN		; main_loop skipped menu_verb_input
	bne.s	.turn
	tst.w	$FF0112
	bne.s	.turn
	move.w	#1,TD_ARN
	move.w	FRAME,d1
.wait:	btst	#7,$FF0018
	bne.s	.start
	move.w	FRAME,d0
	sub.w	d1,d0
	cmpi.w	#90,d0
	bcs.s	.wait
.turn:	movea.l	GRIDPTR,a0
	move.w	10(a0),TD_TPH
	jmp	($0226BC).l
.hold:	movea.l	GRIDPTR,a0		; no turn, so no phase either (world_tick
	move.w	TD_TPH,10(a0)		; counted it): a walker that misses phase 0
	rts				; steps on the map once more than its own
					; position, and two in one cell are error 21
.start:	bsr.s	.hold
	move.b	#$80,$FF0244		; consume the Start edge
	move.w	#10,-(a7)		; same as native dispatch at $D524
	move.w	#$17,-(a7)
	jsr	($020A36).l
	addq.w	#4,a7
.end:	rts
	endif

	ifd	SIZE8M
;=======================================================================
; ar_* — more colours in a fight. The arena's picture (tools/arena_art.py)
; uses palette line 3 for the floor. That line is the portrait's, which
; starts at screen line 160; above it the game leaves it idle. VBlank loads
; the floor's shades, the H interrupt puts the portrait's back during lines
; 144-155 and changes two of the sky's entries further up. It runs only
; while the arena is up; everywhere else it stays off, as in the game.
;
; The main loop writes the VDP at any line. An interrupt that writes it too
; loses the address the game has open, so in the arena the game's own
; writers (all behind four routines) keep a copy of it and the interrupts
; write it back.
;=======================================================================
ar_ev:	; line the new colours count from, then the counter for the gap
	; after the next event (the one after this is loaded already), CRAM
	; address, words' place, lines - 1 (two words a line: more than that
	; does not fit in one HBlank and shows as dots)
	dc.w	40,$8A27
	dc.l	$C0480000
	dc.w	AR_BD&$FFFF,0
	dc.w	80,$8A17
	dc.l	$C0480000
	dc.w	(AR_BD+4)&$FFFF,0
	dc.w	120,$8A07
	dc.l	$C0480000
	dc.w	(AR_BD+8)&$FFFF,0
	dc.w	144,$8AFF
	dc.l	$C0600000
	dc.w	AR_B3&$FFFF,3
	dc.w	152,$8AFF
	dc.l	$C0700000
	dc.w	(AR_B3+16)&$FFFF,3
	dc.w	0
AR_FIRST	equ $8A27	; the first event, in the line before

ar_none:	; spurious interrupt vector (0 in the game): BlastEm takes it when a
	; register write calls off an H interrupt it had planned
	rte

ar_hint:	; level 4 vector
	movem.l	d0-d3/a0-a2,-(a7)
	lea	VDP_CTRL,a2
	tst.w	(a2)			; (a first address word is dropped)
	movea.l	AR_PTR,a0
	move.w	(a0),d3
	beq.s	.out
	move.w	d3,d1
	subq.w	#3,d1
	cmp.b	4(a2),d1		; its line is not near yet (two events
	bcc.s	.out			; came as one before): its own will come
.ev:	addq.w	#2,a0
	move.w	(a0)+,(a2)
	move.l	(a0)+,d0
	movea.w	(a0)+,a1
	move.w	(a0)+,d2
.ln:	move.l	(a1)+,d1
	cmp.b	4(a2),d3		; late (line d3 has begun): at once
	bcs.s	.w
.w1:	btst	#2,1(a2)		; the end of this line's HBlank, then
	bne.s	.w1			; the next one
.w2:	btst	#2,1(a2)
	beq.s	.w2
.w:	move.l	d0,(a2)
	move.l	d1,-4(a2)
	addi.l	#$00040000,d0
	addq.w	#1,d3
	dbra	d2,.ln
	move.w	(a0),d3			; one more due already?
	beq.s	.end
	move.w	d3,d1
	subq.w	#2,d1
	cmp.b	4(a2),d1
	bcs.s	.ev
.end:	move.l	a0,AR_PTR
.out:	move.l	30(a7),d0		; interrupted PC
	bsr.w	ar_back
	movem.l	(a7)+,d0-d3/a0-a2
	rte

ar_back:	; the game's open address again (a2 = VDP_CTRL, d0 = the
	; interrupted PC; uses d1)
	move.l	AR_CMD,d1
	cmpi.l	#ar_dp,d0		; counted, not written yet
	bne.s	.n
	subi.l	#$00020000,d1
.n:	tst.w	AR_PEND
	beq.s	.l
	swap	d1
	move.w	d1,(a2)
	rts
.l:	move.l	d1,(a2)
	rts

ar_vbl:	; from td_vint, first thing in VBlank
	cmpi.w	#$A7C0,AR_ON
	bne.s	.x
	movem.l	d0-d3/a0-a2,-(a7)
	lea	VDP_CTRL,a2
	tst.w	(a2)
	tst.w	AR_DIRTY
	beq.s	.same
	clr.w	AR_DIRTY
	lea	AR_NEW,a0
	lea	AR_SHOW,a1
	moveq	#AR_SZ/2-1,d0
.c:	move.w	(a0)+,(a1)+
	dbra	d0,.c
.same:	move.w	#$8F02,(a2)
	lea	AR_SHOW,a0
	lea	VDP_DATA,a1
	move.l	#$C0600000,(a2)
	moveq	#8-1,d0
.t:	move.l	(a0)+,(a1)
	dbra	d0,.t
	move.l	#$C0480000,(a2)
	moveq	#9-1,d0
.u:	move.w	(a0)+,(a1)
	dbra	d0,.u
	move.w	#AR_FIRST,(a2)
	move.w	#$8014,(a2)		; H interrupt on
	move.l	#ar_ev,AR_PTR
	move.l	28+4+4+2(a7),d0
	bsr.w	ar_back
	movem.l	(a7)+,d0-d3/a0-a2
.x:	rts

; the game's writers, in the arena (d0 as theirs)
ar_data:	; vdp_data_write, the word d0
	addq.w	#2,AR_CMD
ar_dp:	move.w	d0,VDP_DATA
	rts
ar_ctl:	; vdp_ctrl_write, the word d0
	move.w	sr,-(a7)
	ori.w	#$0700,sr
	tst.w	AR_PEND
	bne.s	.two
	move.w	d0,-(a7)
	andi.w	#$C000,(a7)
	cmpi.w	#$8000,(a7)+
	beq.s	.reg
	move.w	d0,AR_CMD
	move.w	#1,AR_PEND
	bra.s	.w
.two:	move.w	d0,AR_CMD+2
	clr.w	AR_PEND
	bra.s	.w
.reg:	move.w	d0,-(a7)		; a layout: another screen
	andi.w	#$FF00,(a7)
	cmpi.w	#$8200,(a7)+
	bne.s	.w
	bsr.w	ar_off
.w:	move.w	d0,VDP_CTRL
	move.w	(a7)+,sr
	rts
ar_addr:	; vdp_set_write_addr, VRAM address d0
	move.w	d0,d1
	rol.w	#2,d1
	andi.w	#3,d1
	andi.w	#$3FFF,d0
	ori.w	#$4000,d0
	move.w	sr,-(a7)
	ori.w	#$0700,sr
	clr.w	AR_PEND
	move.w	d0,AR_CMD
	move.w	d1,AR_CMD+2
	move.w	d0,VDP_CTRL
	move.w	d1,VDP_CTRL
	move.w	(a7)+,sr
	rts
ar_scr:	; vdp_set_scroll ($00DC16), its first two instructions
	move.w	4(a7),d0
	move.w	6(a7),d1
	tst.w	TD_ARN
	bne.s	.m
	jmp	($00DC1E).l
.m:	move.w	8(a7),d2
	move.w	10(a7),d3
	move.w	sr,-(a7)
	ori.w	#$0700,sr
	move.l	#$40000010,VDP_CTRL
	move.w	d0,VDP_DATA
	move.w	d1,VDP_DATA
	move.l	#$60000000,VDP_CTRL
	move.w	d2,VDP_DATA
	move.w	d3,VDP_DATA
	move.w	(a7)+,sr
	rts
ar_dma:	; dma_upload ($00DA12: move.w sr,-(a7) / move.w #$8F02,VDP_CTRL),
	; d2 = words. In the arena in one piece, and not across lines
	; 142-156: the 68000 stands still during it, the portrait's colours
	; would come late. A portrait (576 words) in VBlank, so its colours
	; change in the same frame
	subq.l	#2,a7
	move.l	2(a7),(a7)
	move.w	sr,4(a7)
	tst.w	TD_ARN
	beq.s	.go
	cmpi.w	#$A7C0,AR_ON
	bne.s	.m
	movem.l	d0-d1,-(a7)
	cmpi.w	#576,d2
	bne.s	.part
.v1:	btst	#3,VDP_CTRL+1
	beq.s	.v1
	cmpi.b	#$F8,($C00008).l	; (not at its very end)
	bcc.s	.v1
	bra.s	.ok
.part:	move.w	d2,d1
	lsr.w	#3,d1			; lines it takes
	addq.w	#3,d1
.v:	btst	#3,VDP_CTRL+1
	bne.s	.ok
	moveq	#0,d0
	move.b	($C00008).l,d0
	cmpi.w	#157,d0
	bcc.s	.ok
	add.w	d1,d0
	cmpi.w	#142,d0
	bcc.s	.v
.ok:	movem.l	(a7)+,d0-d1
.m:	ori.w	#$0700,sr
.go:	move.w	#$8F02,VDP_CTRL
	rts

ar_snd:	; sound_upload's copy ($0EB862, 5494 bytes, more than a frame) and
	; z80_song_chunk_set's ($0EBAA4), all interrupts masked in the game.
	; In the arena the colours go on meanwhile (td_vint, ar_hint)
	move.w	#$1576-1,d0
	bra.s	ar_snc
ar_sndc:
	move.b	#$16,($A000DA).l
ar_snc:	tst.w	TD_ARN
	beq.s	ar_snp
	cmpi.w	#$A7C0,AR_ON
	bne.s	ar_snp
	move.w	#$2300,sr
ar_sn0:	move.b	(a1)+,(a2)+
	dbra	d0,ar_sn0
ar_sn1:	move.w	#$2700,sr
	rts
ar_snp:	move.b	(a1)+,(a2)+
	dbra	d0,ar_snp
	rts

ar_cdma:	; td_cdma in the arena. A transfer that runs past VBlank holds
	; the 68000, and the H interrupt with it, for up to 64 lines a row. So
	; the picture is compared in quarter rows (9 tiles), only the changed
	; ones go, and only as many tiles as VBlank has time for; the rest in
	; the next one
	movem.l	d2-d7/a2-a4,-(a7)
	move.l	8+36(a7),d6		; VRAM
	lea	($FF1EC0).l,a2
	lea	AR_SUM,a3
	lea	AR_SEG,a4
	move.w	#92-1,d5
.sum:	moveq	#0,d0
	moveq	#0,d1
	moveq	#288/32-1,d3
.s8:	rept	8
	add.l	(a2)+,d0
	add.l	d0,d1
	endr
	dbra	d3,.s8
	swap	d0
	eor.l	d0,d1
	tst.w	TD_CINV
	bne.s	.chg
	cmp.l	(a3),d1
	beq.s	.same
.chg:	move.l	d1,(a3)+
	st	(a4)+
	dbra	d5,.sum
	bra.s	.send
.same:	addq.w	#4,a3
	clr.b	(a4)+
	dbra	d5,.sum
.send:	clr.b	(a4)			; (the end)
	clr.w	TD_CINV
	lea	AR_SEG,a4
	moveq	#0,d7			; bytes into the picture
	moveq	#92-1,d5
.r:	tst.b	(a4)+
	beq.s	.nx
	move.w	#144,d3			; words: this one and the changed ones
.j:	tst.b	(a4)			; right after it
	beq.s	.s
	addi.w	#144,d3
	addq.w	#1,a4
	subq.w	#1,d5
	bra.s	.j
.s:	bsr.s	.fit
	cmpi.w	#64,d0
	bcc.s	.go
	move.w	FRAME,d1		; wait for the next VBlank (bounded)
	move.l	#100000,d2
.wv:	cmp.w	FRAME,d1
	bne.s	.s
	subq.l	#1,d2
	bne.s	.wv
	move.w	d3,d0
.go:	cmp.w	d3,d0
	bls.s	.n
	move.w	d3,d0
.n:	andi.w	#$FFF0,d0		; whole tiles
	move.w	d0,-(a7)		; (kept; dma_upload uses d0-d2)
	move.w	d0,-(a7)		; words
	move.l	d6,d0
	add.l	d7,d0
	move.l	d0,-(a7)		; VRAM
	move.l	#$00FF1EC0,d0
	add.l	d7,d0
	move.l	d0,-(a7)		; source
	jsr	(DMAUP).l
	lea	10(a7),a7
	moveq	#0,d1
	move.w	(a7)+,d1
	sub.w	d1,d3
	add.l	d1,d1
	add.l	d1,d7
	tst.w	d3
	bne.s	.s
	dbra	d5,.r
	bra.s	.done
.nx:	addi.l	#288,d7
	dbra	d5,.r
.done:	movem.l	(a7)+,d2-d7/a2-a4
	rts
.fit:	; -> d0 = words a DMA sends in what is left of VBlank (96 a line;
	; the line counter shows $E5-$EA twice: taken as the later)
	btst	#3,VDP_CTRL+1
	beq.s	.none
	move.w	#256-2,d0
	moveq	#0,d1
	move.b	($C00008).l,d1
	cmpi.w	#$E5,d1
	bcs.s	.early
	sub.w	d1,d0
	bls.s	.none
	mulu.w	#96,d0
	rts
.early:	move.w	#30*96,d0
	rts
.none:	moveq	#0,d0
	rts

ar_pal:	; pal_load_set ($011082): slot 4(a7), 16 words at 6(a7)
	tst.w	TD_ARN
	bne.s	.arn
	cmpi.w	#1,TD_DK		; location_pic_draw's white, back from a
	bne.s	.own			; fight: not while the screen is dark
	cmpi.l	#$0CCAF8,6(a7)
	bne.s	.own
	rts
.arn:
	cmpi.w	#$A7C0,AR_ON
	bne.s	.own
	movea.l	6(a7),a0
	cmpi.w	#3,4(a7)
	beq.s	.three
	cmpi.w	#2,4(a7)
	bne.s	.own
	cmpa.l	#$0CCD98,a0		; the usual one: the new shades
	bne.s	.p
	suba.l	a0,a0
.p:	move.l	a0,AR_P2
	bsr.s	ar_build
.own:	link.w	a6,#-2
	move.w	8(a6),d0
	jmp	($01108A).l
.three:	lea	AR_BOT,a1
	moveq	#8-1,d0
.c:	move.l	(a0)+,(a1)+
	dbra	d0,.c
	bsr.s	ar_build
	cmpi.w	#8,AR_LVL		; this frame already, unless they are
	bcs.s	.x			; going out now
	move.w	sr,-(a7)
	ori.w	#$0700,sr
	moveq	#0,d0
	move.b	($C00008).l,d0
	subi.w	#136,d0
	cmpi.w	#24,d0
	bcs.s	.late
	lea	AR_BOT,a0
	lea	AR_B3,a1
	moveq	#8-1,d0
.d:	move.l	(a0)+,(a1)+
	dbra	d0,.d
.late:	move.w	(a7)+,sr
.x:	rts

ar_build:	; the colours of AR_P2, AR_BOT, AR_LVL -> AR_NEW, shown from
	; the next VBlank
	movem.l	d0-d4/a0-a3,-(a7)
	clr.w	AR_DIRTY
	lea	AR_NEW,a1
	move.l	AR_P2,d0
	bne.s	.other
	lea	ART_3,a0
	moveq	#16-1,d0
.a:	move.w	(a0)+,(a1)+
	dbra	d0,.a
	lea	ART_2+8,a0
	moveq	#9-1,d0
.b:	move.w	(a0)+,(a1)+
	dbra	d0,.b
	lea	ART_B+4,a0
	moveq	#6-1,d0
.c:	move.w	(a0)+,(a1)+
	dbra	d0,.c
	bra.s	.bot
.other:	movea.l	d0,a2			; a flash: each shade as the entry it
	lea	ART_P+16,a0		; stands in for
	moveq	#16-1,d0
	bsr.w	.map
	lea	ART_P+4,a0
	moveq	#9-1,d0
	bsr.w	.map
	moveq	#3-1,d2
.d:	lea	ART_P+4,a0
	moveq	#2-1,d0
	bsr.w	.map
	dbra	d2,.d
.bot:	lea	AR_BOT,a0
	moveq	#16-1,d0
.e:	move.w	(a0)+,(a1)+
	dbra	d0,.e
	move.w	AR_LVL,d0
	cmpi.w	#8,d0
	bcc.s	.done
	lea	(td_fdt).l,a2		; fading: every channel by its table
	lsl.w	#3,d0
	adda.w	d0,a2
	lea	AR_NEW,a1
	moveq	#AR_SZ/2-1,d0
.f:	move.w	(a1),d1
	move.w	d1,d2			; red
	lsr.w	#1,d2
	andi.w	#7,d2
	moveq	#0,d4
	move.b	(a2,d2.w),d4
	add.w	d4,d4
	move.w	d1,d2			; green
	lsr.w	#5,d2
	andi.w	#7,d2
	moveq	#0,d3
	move.b	(a2,d2.w),d3
	lsl.w	#5,d3
	or.w	d3,d4
	lsr.w	#8,d1			; blue
	lsr.w	#1,d1
	andi.w	#7,d1
	moveq	#0,d3
	move.b	(a2,d1.w),d3
	lsl.w	#8,d3
	add.w	d3,d3
	or.w	d3,d4
	move.w	d4,(a1)+
	dbra	d0,.f
.done:	move.w	#1,AR_DIRTY
	movem.l	(a7)+,d0-d4/a0-a3
	rts
.map:	moveq	#0,d1
	move.b	(a0)+,d1
	add.w	d1,d1
	move.w	(a2,d1.w),(a1)+
	dbra	d0,.map
	rts

ar_fade:	; d1 = level (td_fdstep)
	tst.w	TD_ARN
	beq.s	.x
	cmpi.w	#$A7C0,AR_ON
	bne.s	.x
	move.w	d1,AR_LVL
	bra.w	ar_build
.x:	rts

ar_off:	; the arena is left: the H interrupt off, the palette lines as the
	; game has them
	cmpi.w	#$A7C0,AR_ON
	bne.s	.x
	movem.l	d0-d1/a0-a2,-(a7)
	move.w	sr,-(a7)
	ori.w	#$0700,sr
	clr.w	AR_ON
	lea	VDP_CTRL,a2
	lea	VDP_DATA,a1
	tst.w	(a2)
	move.w	#$8004,(a2)
	move.w	#$8AFF,(a2)
	move.w	#$8F02,(a2)
	move.l	#$C0600000,(a2)
	lea	AR_BOT,a0
	moveq	#8-1,d0
.t:	move.l	(a0)+,(a1)
	dbra	d0,.t
	move.l	#$C0480000,(a2)
	move.l	AR_P2,d0
	bne.s	.p
	move.l	#$0CCD98,d0
.p:	movea.l	d0,a0
	addq.l	#8,a0
	moveq	#9-1,d0
.u:	move.w	(a0)+,(a1)
	dbra	d0,.u
	bsr.w	ar_back
	move.w	(a7)+,sr
	movem.l	(a7)+,d0-d1/a0-a2
.x:	rts

ar_load:	; location_pic_draw's arena branch ($017908), the palettes white:
	; our tiles and map in place of records 34 and 35
	tst.w	TD_ARN
	bne.s	.go
	move.w	#$119,-(a7)		; (not our arena: as in the game)
	move.w	($FF8676).l,-(a7)
	jmp	($017912).l
.go:	movem.l	d0-d7/a0-a6,-(a7)
	move.w	ART_N,d0
	lsl.w	#4,d0
	move.w	d0,-(a7)
	moveq	#0,d1
	move.w	($FF8676).l,d1
	lsl.l	#5,d1
	move.l	d1,-(a7)
	pea	(ART_T).l
	jsr	(DMAUP).l
	lea	10(a7),a7
	lea	ART_M,a0
	lea	VDP_DATA,a1
	move.w	($FF8676).l,d3
	moveq	#0,d2			; row
.row:	move.w	d2,d0
	lsl.w	#7,d0
	move.w	sr,-(a7)
	ori.w	#$0700,sr
	jsr	(td_vwrite).l
	moveq	#40-1,d1
.col:	move.w	(a0)+,d0
	add.w	d3,d0
	move.w	d0,(a1)
	dbra	d1,.col
	move.w	(a7)+,sr
	addq.w	#1,d2
	cmp.w	ART_N+2,d2
	bcs.s	.row
	move.l	#$0CCAF8,AR_P2		; white until the game loads line 2
	lea	AR_BOT,a0
	moveq	#8-1,d0
.w:	move.l	#$0EEE0EEE,(a0)+
	dbra	d0,.w
	move.w	#8,AR_LVL
	bsr.w	ar_build
	move.w	#1,TD_CINV		; (ar_cdma has no sums yet)
	move.w	#$A7C0,AR_ON
	movem.l	(a7)+,d0-d7/a0-a6
	jmp	($01795E).l
	endif
