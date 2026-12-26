/* NTSC Wobblemode with foreground audio synchronized to horizontal
 * edges. The semigraphics footer uses the same video mode as the scene. */

.section .text,"ax",@progbits
.globl orbital_opening, orbital_opening_field, orbital_opening_buttons
.globl orbital_opening_audio, orbital_opening_note
.globl orbital_opening_fsync, orbital_opening_delay
.globl orbital_opening_reset
.set BASIC_RESET_FLAG, 0x0071
.set BASIC_RESET_VECTOR, 0x0072
#ifdef ORBITAL_PMODE4
#include "artifact_phase.inc"
#endif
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
        sts .Lreturn_stack
        lda BASIC_RESET_FLAG
        sta .Lold_reset_flag
        ldd BASIC_RESET_VECTOR
        std .Lold_reset_vector
        ldd #orbital_opening_reset
        std BASIC_RESET_VECTOR
        lda #$55
        sta BASIC_RESET_FLAG
        bra .Lstart_cover

orbital_opening_reset:
        nop                 /* Color BASIC checks this opcode before jumping. */
        orcc #$50
        lda #$ff
        tfr a,dp
        /* The ROM has initialized the PIA directions and may have selected
         * 16 KiB SAM addressing. Restore the loader's 64 KiB ROM mapping
         * before using the saved BASIC stack or handing off to the game. */
        clr <$da
        sta <$dd
        clr <$d4
        clr <$de
#ifdef ORBITAL_PMODE4
        orbital_flip_artifact_phase
#endif
        lds .Lreturn_stack
        lda #$34
        sta <$03
        lda .Lold_da
        anda #$3b
        sta <$21
        lda .Lold_ddr
        ora #$fc
        sta <$20
        lda .Lold_da
        ora #4
        sta <$21
        lda .Lold_dac
        sta <$20
.Lstart_cover:
        lda .Lold_gate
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
        ldu #$0e00
        lda #$80
.Lblack_page:
        sta ,u+
        cmpu #$1000
        bne .Lblack_page
        lda .Lsg
        sta <$22
        ldx #.Ldrums
#ifdef ORBITAL_TRIANGLES
        lbsr .Ltriangle_reset
#else
        lbsr .Ldrum_reset
        lbsr .Ldrum_frame
        inc 9,x                /* The first field already has its row. */
#endif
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
#ifdef ORBITAL_TRIANGLES
        /* Each voice has its own slot in vertical blank. */
        leay ,x
        lda #TRIANGLE_VOICES
        sta .Lvoices_left
.Lvoice_slot:
        tst <$00
        sync
        tst <$00
        lbsr .Ltriangle_lane
        tst <$00
        sync
        leay 7,y
        dec .Lvoices_left
        bne .Lvoice_slot
        tst <$00
        sync
        tst <$00
        lbsr .Ltimpani_tick
        tst <$00
        sync
        ldb orbital_opening_delay
        subb #4*(TRIANGLE_VOICES+1)
#else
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
#endif
        lbsr .Lsegment
        sta <$c5
orbital_opening_field:
#ifdef ORBITAL_TRIANGLES
        ldb #213
#else
        ldb #212
#endif
        subb orbital_opening_delay
        lbsr .Lsegment
        /* Hold the established DAC level through the footer and keep
         * the field and input scan at the same horizontal edges. */
        ldb #47
        lbsr .Ltail_edges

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
        ldd .Lold_reset_vector
        std BASIC_RESET_VECTOR
        lda .Lold_reset_flag
        sta BASIC_RESET_FLAG
        /* Hand the title the row state for the next field. */
#ifndef ORBITAL_TRIANGLES
        lbsr orbital_opening_note
#endif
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
        /* A reserved 512-byte SG4 page gives the BASIC loader a black
         * display while it transfers control to the Rust title. */
        lda .Lsg
        sta <$22
        clr <$c0
        clr <$c2
        clr <$c4
        sta <$c7
        sta <$c9
        sta <$cb
        clr <$cc
        clr <$ce
        clr <$d0
        clr <$d2
        puls d
        stb <$02
        puls d
        sta <$01
        stb <$03
        puls u,y,x,dp,cc,pc

/* Five horizontal edges per drum sample or six per triangle sample.
 * The mixer and padding
 * consume between three and four full scanlines after the first edge.
 * Acknowledge the pending flag before the final edge of the group.
 * Leave up to five plain edges to keep the video endpoint independent
 * of the number of sample groups. */
.Lsegment:
        stb .Lsegment_left
.Lgroups:
#ifdef ORBITAL_TRIANGLES
        cmpb #7
        blo .Ltail_edges
        subb #6
#else
        cmpb #6
        blo .Ltail_edges
        subb #5
#endif
        stb .Lsegment_left
        tst <$00
        sync
        tst <$00
#ifdef ORBITAL_TRIANGLES
        lbsr .Ltriangle_mix
#else
        lbsr .Ldrum_mix
#endif
        ora .Ldac_low
orbital_opening_audio:
        sta <$20
#ifdef ORBITAL_TRIANGLES
        /* The five-voice mix reaches the fifth scanline. One more
         * horizontal edge completes the six-edge group. */
        nop
        tst <$00
        sync
#else
        .rept 23
        nop
        .endr
        tst <$00
        sync
#endif
        ldb .Lsegment_left
        bra .Lgroups
.Ltail_edges:
        tst <$00
        sync
        decb
        bne .Ltail_edges
        rts

#ifdef ORBITAL_TRIANGLES
orbital_opening_note:
.Lexport_drums:
        leay ,x
        ldu #TRIANGLE_HANDOFF+1
        ldb #TRIANGLE_SIZE
.Ltriangle_export:
        lda ,y+
        sta ,u+
        decb
        bne .Ltriangle_export
        lda #$a5
        sta TRIANGLE_HANDOFF
        rts
.Lvoices_left: .byte 0
#else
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

#endif
.Lsg:           .byte 0
.Lold_da:       .byte 0
.Lold_dac:      .byte 0
.Lold_ddr:      .byte 0
.Lold_gate:     .byte 0
.Lold_reset_flag:   .byte 0
.Lold_reset_vector: .word 0
.Lreturn_stack:    .word 0
.Ldac_low:      .byte 0
orbital_opening_delay:        .byte 0
.Lheld:         .byte 0
.Lsegment_left: .byte 0
.Ldrums:
#ifdef ORBITAL_TRIANGLES
        .space TRIANGLE_SIZE
#define TRIANGLE_RASTER
#include "triangle_track.inc"
        triangle_data
#else
        .space 10
#define DRUM_RASTER_TIMING
#include "drum_track.inc"
        drum_data
#endif
