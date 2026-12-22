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

/* X: three mutable phases, then the three big-endian increments.
 * The two bass voices play finite PCM attacks; the lead is a triangle.
 * Mix until the second field edge. U bounds the wait if FS is absent. */
.macro pcm_voice phase, increment, samples
        ldd \phase,x
        addd \increment,x
        bcc .Lpcm_active\@
        ldd #$ff00
        clr \increment,x
        clr \increment+1,x
.Lpcm_active\@:
        std \phase,x
        eora #$80
        ldy #\samples+128
        lda a,y
.endm
.section .text.orbital_menu_mix,"ax",@progbits
.globl orbital_menu_mix
orbital_menu_mix:
        pshs y,u
        leas -4,s
        lda $ff03
        anda #$3f
        sta 2,s
        anda #$3c
        ora #4
        sta $ff03
        tst $ff02
        lda #2
        sta 3,s
        lda $ff20
        anda #3
        sta 1,s
        ldu #240
.Lmenu_sample:
        pcm_voice 0,6,orbital_bass_pcm
        sta ,s
        pcm_voice 2,8,orbital_counterbass_pcm
        adda ,s
        sta ,s
        ldd 4,x
        addd 10,x
        std 4,x
        bpl .Llead_positive
        coma
        bra .Llead_folded
.Llead_positive:
        nop
        bra .Llead_folded
.Llead_folded:
        lsra
        lsra
        adda ,s
        adda #4
        lsla
        lsla
        ora 1,s
        sta $ff20
        tst $ff03
        bpl .Lmenu_delay_init
        tst $ff02
        dec 3,s
        beq .Lmenu_done
.Lmenu_delay_init:
        ldb #11
.Lmenu_delay:
        decb
        bne .Lmenu_delay
        leau -1,u
        cmpu #0
        bne .Lmenu_sample
.Lmenu_done:
        lda 2,s
        sta $ff03
        leas 4,s
        puls y,u,pc


.section .rodata.orbital_menu_pcm,"a",@progbits
.globl orbital_bass_pcm, orbital_counterbass_pcm
orbital_bass_pcm:
        .incbin ORBITAL_PCM, 0, 256
orbital_counterbass_pcm:
        .incbin ORBITAL_PCM, 256, 256
