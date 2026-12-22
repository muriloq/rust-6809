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
 * One menu burst fits inside two NTSC fields, including the next key scan. */
.section .text.orbital_menu_mix,"ax",@progbits
.globl orbital_menu_mix
orbital_menu_mix:
        pshs u
        leas -2,s
        lda $ff20
        anda #3
        sta 1,s
        ldu #124
.Lmenu_sample:
        ldd ,x
        addd 4,x
        std ,x
        bpl .Lbass_positive
        coma
.Lbass_positive:
        lsra
        lsra
        lsra
        sta ,s
        ldd 2,x
        addd 6,x
        std 2,x
        bpl .Llead_positive
        coma
.Llead_positive:
        lsra
        lsra
        lsra
        adda ,s
        adda #16
        lsla
        lsla
        ora 1,s
        sta $ff20
        ldb #17
.Lmenu_delay:
        decb
        bne .Lmenu_delay
        leau -1,u
        cmpu #0
        bne .Lmenu_sample
        leas 2,s
        puls u,pc
