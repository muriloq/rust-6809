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

/* X: two mutable 16-bit phases followed by two big-endian phase increments.
 * Mix until the second field edge. U bounds the wait if FS is absent. */
.section .text.orbital_menu_mix,"ax",@progbits
.globl orbital_menu_mix
orbital_menu_mix:
        pshs u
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
        ldd ,x
        addd 4,x
        std ,x
        bpl .Lbass_positive
        coma
        bra .Lbass_folded
.Lbass_positive:
        nop
        bra .Lbass_folded
.Lbass_folded:
        lsra
        lsra
        lsra
        sta ,s
        ldd 2,x
        addd 6,x
        std 2,x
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
        adda #8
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
        ldb #13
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
        puls u,pc
