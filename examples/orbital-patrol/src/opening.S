/* NTSC Wobblemode/PMODE4 split. The 70/71-edge SAM phase follows Simon
 * Jonassen. Audio runs in bounded five-HS groups in the foreground; no
 * interrupt handler or firmware call can delay a video mode write. */

.section .text,"ax",@progbits
.globl orbital_opening, orbital_opening_field, orbital_opening_buttons
.globl orbital_opening_audio, orbital_opening_split, orbital_opening_note
.globl orbital_opening_fsync, orbital_opening_delay
orbital_opening:
        pshs cc,dp,x,y,u
        orcc #$50
        lda #$ff
        tfr a,dp
        lda <$01
        ldb <$03
        pshs d
        lda #$34
        sta <$03
        lda <$22
        ldb <$02
        pshs d
        anda #7
        ora #8
        sta .Lsg
        ora #$f0
        sta .Lpm
        /* Keep CSS high across the transition so the first graphics
         * cells inherit black while the VDG latches the new mode. */
        anda #$1f
        sta .Lborder
        lda <$21
        sta .Lold_da
        ora #4
        sta <$21
        lda <$20
        sta .Lold_dac
        anda #3
        sta .Ldac_low
        lda <$21
        anda #$3b
        sta <$21
        lda <$20
        sta .Lold_ddr
        ora #$fc
        sta <$20
        lda .Lold_da
        ora #4
        sta <$21
        lda <$23
        sta .Lold_gate
        anda #$c7
        ora #$38
        sta <$23
        lda #$35
        sta <$01
        tst <$00
        clr <$c6
        clr <$c8
        clr <$ca
        sta <$cd
        clr <$ce
        clr <$d0
        clr <$d2
        clr <$c0
        sta <$c3
        sta <$c5
        lda .Lsg
        sta <$22
        ldx #.Ldrums
        lbsr .Ldrum_reset
        lbsr .Ldrum_frame
        inc 9,x                /* The first field already has its row. */
        lda #1
        sta .Lheld
        lda #68
        sta orbital_opening_delay
        tst <$02
orbital_opening_fsync:
        tst <$03
        bpl orbital_opening_fsync
        tst <$02
        sta <$c4
        lda .Lsg
        sta <$22
        /* Score rows are serviced between two HS edges in vertical blank.
         * Match the work and idle paths so the second SYNC always takes
         * the same edge. The remaining delay still lands on the SAM phase. */
        tst <$00
        sync
        tst <$00
        lbsr orbital_opening_note
        tst <$00
        sync
        ldb orbital_opening_delay
        subb #5                /* HS edges spent in the score slot. */
        lbsr .Lsegment
        sta <$c5
orbital_opening_field:
        ldb #212
        subb orbital_opening_delay
        lbsr .Lsegment
orbital_opening_split:
        ldy #47
        lda .Lpm
        ldb .Lborder
        pshs a
        lda orbital_opening_delay
        cmpa #68
        puls a
        bne .Lfooter_begin
        /* Realign the earlier SAM field over the blank footer seam. */
        tst <$00
        sync
        sta <$c4
        nop
        nop
        stb <$22
        tst <$00
        leay -1,y
        orcc #0
        .rept 7
        nop
        .endr
        stb <$22
        sync
        sta <$c5
        nop
        nop
        stb <$22
        tst <$00
        leay -1,y
        orcc #0
        .rept 7
        nop
        .endr
        stb <$22
        bra .Lfooter_sync
.Lfooter_begin:
        /* Both fields display the blank seam in semigraphics. */
        tst <$00
        .rept 2
        sync
        .rept 4
        nop
        .endr
        stb <$22
        tst <$00
        leay -1,y
        .rept 7
        nop
        .endr
        stb <$22
        .endr
.Lfooter_sync:
        sync
        .rept 4
        nop
        .endr
        sta <$22
        tst <$00
        leay -1,y
        beq .Lfooter_last
        .rept 7
        nop
        .endr
        stb <$22
        bra .Lfooter_sync
.Lfooter_last:
        .rept 7
        nop
        .endr
        stb <$22

        lda #$ff
        sta <$02
        nop
orbital_opening_buttons:
        lda <$00
        coma
        anda #3
        bne .Lopening_pressed
        lda #$7f
        sta <$02
        nop
        lda <$00
        coma
        anda #8
        bne .Lopening_pressed
        clr .Lheld
        bra .Lnext_field
.Lopening_pressed:
        tst .Lheld
        beq .Lopening_exit
.Lnext_field:
        lda orbital_opening_delay
        eora #(68^71)
        sta orbital_opening_delay
        lbra orbital_opening_fsync

.Lopening_exit:
        /* Hand the title the row state for the next field. */
        lbsr orbital_opening_note
        lbsr .Lexport_drums
        lda .Lold_gate
        sta <$23
        lda .Lold_da
        anda #$3b
        sta <$21
        lda .Lold_ddr
        sta <$20
        lda .Lold_da
        ora #4
        sta <$21
        lda .Lold_dac
        sta <$20
        lda .Lold_da
        sta <$21
        clr <$c0
        clr <$c2
        clr <$c4
        clr <$c6
        sta <$c9
        clr <$ca
        clr <$cc
        clr <$ce
        clr <$d0
        clr <$d2
        puls d
        sta <$22
        stb <$02
        puls d
        sta <$01
        stb <$03
        puls u,y,x,dp,cc,pc

/* Five horizontal edges per ordinary sample. The mixer and padding
 * consume between three and four full scanlines after the first edge.
 * Acknowledging the pending flag then leaves the fifth edge to SYNC.
 * Leave up to five plain edges to keep the video endpoint independent
 * of the number of sample groups. */
.Lsegment:
        stb .Lsegment_left
.Lgroups:
        cmpb #6
        blo .Ltail_edges
        subb #5
        stb .Lsegment_left
        tst <$00
        sync
        tst <$00
        lbsr .Ldrum_mix
        ora .Ldac_low
orbital_opening_audio:
        sta <$20
        .rept 23
        nop
        .endr
        tst <$00
        sync
        ldb .Lsegment_left
        bra .Lgroups
.Ltail_edges:
        tst <$00
        sync
        decb
        bne .Ltail_edges
        rts

orbital_opening_note:
        dec 9,x
        beq .Lopening_advance
        ldb #38
.Lopening_idle:
        decb
        bne .Lopening_idle
        rts
.Lopening_advance:
        lda #2
        sta 9,x
        lbra .Ldrum_frame

.Lexport_drums:
.irp lane,0,2,4
        ldd \lane,x
        subd #.Ldrum_samples
        std DRUM_HANDOFF+1+\lane
.endr
        ldd 6,x
        subd #.Ldrum_score
        std DRUM_HANDOFF+7
        ldd 8,x
        std DRUM_HANDOFF+9
        lda #DRUM_READY
        sta DRUM_HANDOFF
        rts

.Lsg:           .byte 0
.Lpm:           .byte 0
.Lborder:       .byte 0
.Lold_da:       .byte 0
.Lold_dac:      .byte 0
.Lold_ddr:      .byte 0
.Lold_gate:     .byte 0
.Ldac_low:      .byte 0
orbital_opening_delay:        .byte 0
.Lheld:         .byte 0
.Lsegment_left: .byte 0
.Ldrums:        .space 10
#define DRUM_RASTER_TIMING
#include "drum_track.inc"
        drum_data
