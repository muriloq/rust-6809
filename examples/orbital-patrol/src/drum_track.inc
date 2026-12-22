/* X points to three sample pointers, the score pointer, the 30 Hz row
 * countdown, and a one-byte field divider. Both players use this layout. */
.set DRUM_HANDOFF, 0x4c60
.set DRUM_READY, 0xa5

.Ldrum_reset:
        ldd #.Ldrum_samples
        std ,x
        std 2,x
        std 4,x
        ldd #.Ldrum_score
        std 6,x
        ldd #0x0102
        std 8,x
        rts

.macro trigger offset
        andb #7
        beq .Lno_hit\@
        lda #128
        mul
        addd #.Ldrum_samples
        std \offset,x
#ifdef DRUM_RASTER_TIMING
        bra .Ltrigger_done\@
.Lno_hit\@:
        .rept 12
        nop
        .endr
.Ltrigger_done\@:
#else
.Lno_hit\@:
#endif
.endm

.Ldrum_frame:
        dec 8,x
#ifdef DRUM_RASTER_TIMING
        beq .Ldrum_load
        /* Match a decoded row closely enough to stay within the same HS. */
        ldb #34
.Ldrum_hold:
        decb
        bne .Ldrum_hold
        rts
.Ldrum_load:
#else
        bne .Ldrum_unchanged
#endif
        ldu 6,x
        ldb ,u+
#ifdef DRUM_RASTER_TIMING
        beq .Ldrum_loop
        .rept 3
        nop
        .endr
        bra .Ldrum_row
.Ldrum_loop:
#else
        bne .Ldrum_row
#endif
        ldu #.Ldrum_score
        ldb ,u+
.Ldrum_row:
        stu 6,x
        clra
        ldu #.Ldrum_dictionary
        ldd d,u
        pshs d
        lsra
        sta 8,x
        trigger 0
        ldb 1,s
        lsrb
        lsrb
        lsrb
        trigger 2
        /* Join the top two bits in B with the low bit in A. */
        ldd ,s
        lslb
        rola
        lslb
        rola
        tfr a,b
        trigger 4
        leas 2,s
.Ldrum_unchanged:
        rts

/* Equal-length paths for a live sample and its end marker. */
.macro mix_drum offset
        ldu \offset,x
        ldb ,u
        bmi .Ldrum_silent\@
        leau 1,u
        bra .Ldrum_keep\@
.Ldrum_silent\@:
        ldb #10
        nop
        nop
        nop
.Ldrum_keep\@:
        stu \offset,x
        pshs b
        adda ,s+
.endm

.Ldrum_mix:
        clra
        mix_drum 0
        mix_drum 2
        mix_drum 4
        lsla
        lsla
        rts

.macro drum_data
.Ldrum_samples:
        .incbin ORBITAL_PCM
.Ldrum_dictionary:
        .incbin ORBITAL_SCORE, 0, 256
.Ldrum_score:
        .incbin ORBITAL_SCORE, 256
.endm
