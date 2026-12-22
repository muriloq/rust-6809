/* NTSC Wobblemode/PMODE4 split. The 70/71-edge SAM phase follows Simon
 * Jonassen. Audio runs in bounded five-HS groups in the foreground; no
 * interrupt handler or firmware call can delay a video mode write. */
#include "pcm_voice.inc"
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
        ldx #.Lphases
        lbsr .Lrewind
        lda #1
        sta .Lheld
        lda #68
        sta orbital_opening_delay
        lda #1
        sta .Lmusic_div
        tst <$02
orbital_opening_fsync:
        tst <$03
        bpl orbital_opening_fsync
        tst <$02
        sta <$c4
        lda .Lsg
        sta <$22
        ldb orbital_opening_delay
        lbsr .Lsegment
        sta <$c5
orbital_opening_field:
        ldb #212
        subb orbital_opening_delay
        lbsr .Lsegment
orbital_opening_split:
        lda .Lpm
        sta <$22
        ldb #33
        lda orbital_opening_delay
        cmpa #68
        bne .Lfooter_continue
        /* Repeat the advanced field's blank seam so the footer starts
         * from the same address in both fields. */
        tst <$00
        sync
        sta <$c4
        tst <$00
        sync
        sta <$c5
        subb #2
.Lfooter_continue:
        lbsr .Lsegment

        dec .Lmusic_div
        bne .Lopening_scan
        lda #4
        sta .Lmusic_div
        lbsr orbital_opening_note
.Lopening_scan:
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
        bra orbital_opening_fsync

.Lopening_exit:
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
        pcm_voice 0,6,orbital_bass_pcm
        sta .Lsum
        pcm_voice 2,8,orbital_counterbass_pcm
        adda .Lsum
        sta .Lsum
        ldd 4,x
        addd 10,x
        std 4,x
        bpl .Llead_positive
        coma
.Llead_positive:
        lsra
        lsra
        adda .Lsum
        adda #4
        lsla
        lsla
        ora .Ldac_low
orbital_opening_audio:
        sta <$20
        .rept 20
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

.Lrewind:
        ldu #.Lscore+4
        stu .Lvoice0
        ldd .Lscore
        leau d,u
        stu .Lvoice1
        ldd .Lscore+2
        leau d,u
        stu .Lvoice2
        ldd #$ff00
        std ,x
        std 2,x
        ldd #$4000
        std 4,x
        clra
        clrb
        std 6,x
        std 8,x
        std 10,x
        lda #1
        sta .Lvoice0+2
        sta .Lvoice1+2
        sta .Lvoice2+2
        rts

.macro next_note voice, phase, increment, pcm
        dec \voice+2
        bne .Lnext_note\@
        ldu \voice
        ldb ,u+
        beq .Lscore_loop
        stb \voice+2
        ldd ,u++
        stu \voice
        std \increment,x
.if \pcm
        beq .Lpcm_silent\@
        clra
        clrb
        bra .Lpcm_set\@
.Lpcm_silent\@:
        ldd #$ff00
.Lpcm_set\@:
        std \phase,x
.else
        bne .Lnext_note\@
        ldd #$4000
        std \phase,x
.endif
.Lnext_note\@:
.endm

/* Uncompressed duration+phase words allow three bounded updates during
 * the lower part of the footer, with no decompression in the raster. */
orbital_opening_note:
        next_note .Lvoice0,0,6,1
        next_note .Lvoice1,2,8,1
        next_note .Lvoice2,4,10,0
        rts
.Lscore_loop:
        lbsr .Lrewind
        bra orbital_opening_note

.Lsg:           .byte 0
.Lpm:           .byte 0
.Lold_da:       .byte 0
.Lold_dac:      .byte 0
.Lold_ddr:      .byte 0
.Lold_gate:     .byte 0
.Ldac_low:      .byte 0
orbital_opening_delay:        .byte 0
.Lheld:         .byte 0
.Lsegment_left: .byte 0
.Lsum:          .byte 0
.Lmusic_div:    .byte 0
.Lvoice0:       .space 3
.Lvoice1:       .space 3
.Lvoice2:       .space 3
.Lphases:       .space 12
orbital_bass_pcm:
        .incbin ORBITAL_PCM, 0, 256
orbital_counterbass_pcm:
        .incbin ORBITAL_PCM, 256, 256
.Lscore:
        .incbin ORBITAL_OPENING_SCORE
