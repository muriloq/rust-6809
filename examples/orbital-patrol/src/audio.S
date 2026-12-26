/* X is a zero-terminated buffer of nonzero six-bit samples. The Rust
 * Firmware::audio guard owns the analog port. Preserve its low two bits. */
.section .text.orbital_pcm_burst,"ax",@progbits
.globl orbital_pcm_burst
orbital_pcm_burst:
        ldb $ff20
        andb #3
        pshs b
.Lpcm_sample:
        lda ,x+
        beq .Lpcm_end
        lsla
        lsla
        ora ,s
        sta $ff20
        ldb #18
.Lpcm_delay:
        decb
        bne .Lpcm_delay
        bra .Lpcm_sample
.Lpcm_end:
        leas 1,s
        rts


/* X points to a phase step and a sample count. Period and levels match
 * the fixed-length two-level bursts, with a midpoint on the last sample. */
.section .text.orbital_tone_burst,"ax",@progbits
.globl orbital_tone_burst
orbital_tone_burst:
        ldb $ff20
        andb #3
        clra
        pshs d                        /* phase, PIA low bits */
        ldd ,x
        pshs d                        /* step, remaining samples */
.Ltone_sample:
        lda 2,s
        adda ,s
        sta 2,s
        bmi .Ltone_low
        lda #152
        bra .Ltone_write
.Ltone_low:
        lda #104
        nop
.Ltone_write:
        ora 3,s
        sta $ff20
        ldb #15
.Ltone_delay:
        decb
        bne .Ltone_delay
        dec 1,s
        bne .Ltone_sample
        lda #128
        ora 3,s
        sta $ff20
        leas 4,s
        rts

#ifdef ORBITAL_TRIANGLES
#include "triangle_menu.inc"
#else
/* X is an exclusive ten-byte packet. The opening publishes score-relative
 * cursors in low RAM because the two overlays link the same assets at
 * different addresses. The title consumes the handoff at most once. */
.section .text.orbital_menu_mix,"ax",@progbits
#include "drum_track.inc"
.globl orbital_menu_prepare
orbital_menu_prepare:
        lda DRUM_HANDOFF
        cmpa #DRUM_READY
        lbne .Ldrum_reset
        clr DRUM_HANDOFF
.irp lane,0,2,4
        ldd DRUM_HANDOFF+1+\lane
        addd #.Ldrum_samples
        std \lane,x
.endr
        ldd DRUM_HANDOFF+7
        addd #.Ldrum_score
        std 6,x
        ldd DRUM_HANDOFF+9
        orb #$80
        std 8,x
        rts

/* The Firmware guard keeps the DAC routed across input scans. U is
 * internal to the mixer. Y bounds the wait if field sync is absent. */
.globl orbital_menu_mix, orbital_menu_sample
orbital_menu_mix:
        pshs y,u
        leas -3,s
        lda $ff03
        anda #$3f
        sta 1,s
        anda #$3c
        ora #4
        sta $ff03
        tst $ff02
        ldb 9,x
        andb #3
        stb 2,s
        lda $ff20
        anda #3
        sta ,s
        tst 9,x
        bpl .Lmenu_advance
        lda #2
        sta 9,x
        bra .Lmenu_ready
.Lmenu_advance:
        lbsr .Ldrum_frame
.Lmenu_ready:
        ldy #240
.Lmenu_sample:
        lbsr .Ldrum_mix
        ora ,s
orbital_menu_sample:
        sta $ff20
        tst $ff03
        bpl .Lmenu_delay_init
        tst $ff02
        dec 2,s
        beq .Lmenu_done
.Lmenu_delay_init:
        nop
        nop
        ldb #23
.Lmenu_delay:
        decb
        bne .Lmenu_delay
        leay -1,y
        bne .Lmenu_sample
.Lmenu_done:
        lda 1,s
        sta $ff03
        leas 3,s
        puls y,u,pc

.section .rodata.orbital_menu_pcm,"a",@progbits
.globl orbital_drum_score, orbital_drum_samples
.set orbital_drum_score, .Ldrum_score
.set orbital_drum_samples, .Ldrum_samples
        drum_data
#endif
