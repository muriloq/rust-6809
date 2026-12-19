/* NTSC CoCo 1/2 only. No ROM calls or interrupt callbacks in the raster loop.
 * FS falls at the end of active line 191. Next active line 144 starts 214 HS
 * pulses later (70 blank/border + 144 active). Count 213, then use a separate
 * fast final poll. DP=$FF puts the last PIA store within the left blanking.
 * CoCo inverts HS before PIA0 CA1: physical HS falling = CA1 rising.
 */
.section .text.mixed_raster_run,"ax",@progbits
.globl mixed_raster_run,mixed_sg_start,mixed_after_sg,mixed_pmode_start,mixed_after_pmode,mixed_raster_exit
mixed_raster_run:
 pshs cc,dp,y,u
 orcc #$50
 lda #$ff
 tfr a,dp
 lda <$01
 sta mixed_saved_ca
 anda #$fc
 ora #6
 sta <$01
 lda <$03
 sta mixed_saved_cb
 anda #$fc
 ora #4
 sta <$03
 lda <$02
 sta mixed_saved_rows
 lda <$22
 sta mixed_saved_pia
 anda #7
 sta mixed_sg_value
 ora #$f0
 sta mixed_pm_value
 clr $2602
 clr $2603
 lda <$00
 lda <$02
 clr <$c0
 clr <$c3
 clr <$c5
 clr <$c7
 clr <$c9
 clr <$cb
 clr <$cc
 clr <$ce
 clr <$d0
 clr <$d2
/* Synchronize only after setup so all 214 HS pulses are counted. */
 lda <$00
 lda <$02
1:
 lda <$03
 bpl 1b
 lda <$02
 bra mixed_begin_frame
mixed_wait_frame:
 lda <$02
2:
 lda <$03
 bpl 2b
 lda <$02
mixed_begin_frame:
 lda mixed_sg_value
mixed_sg_start:
 sta <$22
mixed_after_sg:
 ldx $2602
 leax 1,x
 stx $2602
 lda #1
 sta $2600
 lda <$00
 ldb #213
3:
 lda <$01
 bpl 3b
 lda <$00
 decb
 bne 3b
 ldb mixed_pm_value
4:
 lda <$01
 bpl 4b
mixed_pmode_start:
 stb <$22
mixed_after_pmode:
 lda #2
 sta $2600
/* Poll Q once per field, well away from the next split. Q = column 1,row 2. */
 lda #$fd
 sta <$02
 lda <$00
 bita #4
 beq mixed_raster_exit
 lda mixed_saved_rows
 sta <$02
 bra mixed_wait_frame
mixed_raster_exit:
/* Restore the BASIC display and every PIA control / CPU register we own. */
 clr <$c0
 clr <$c2
 clr <$c4
 clr <$c6
 clr <$c9
 clr <$ca
 clr <$cc
 clr <$ce
 clr <$d0
 clr <$d2
 lda mixed_saved_pia
 sta <$22
 lda mixed_saved_rows
 sta <$02
 lda mixed_saved_ca
 sta <$01
 lda mixed_saved_cb
 sta <$03
 lda #3
 sta $2600
 ldx #0
 puls cc,dp,y,u,pc
.section .bss.mixed_raster,"aw",@nobits
mixed_saved_ca: .space 1
mixed_saved_cb: .space 1
mixed_saved_rows: .space 1
mixed_saved_pia: .space 1
mixed_sg_value: .space 1
mixed_pm_value: .space 1
