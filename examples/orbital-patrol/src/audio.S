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
