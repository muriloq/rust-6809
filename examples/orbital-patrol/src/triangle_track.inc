/* Three seven-byte voices: phase, phase increment, relative score cursor,
 * and remaining fields. Both overlays share this 21-byte packet. */
.set TRIANGLE_HANDOFF, 0x4c50
.set TRIANGLE_SIZE, 21
#if defined(ORBITAL_VIOLIN) || defined(ORBITAL_SQUARE)
.set REST_PHASE, 0
#else
.set REST_PHASE, 0x4000
#endif

.Ltriangle_reset:
        pshs y
        ldy #.Ltriangle_data
        leau ,x
        ldb #3
        pshs b
.Ltriangle_reset_voice:
        ldd #REST_PHASE
        std ,u
        ldd #0
        std 2,u
        ldd ,y++
        std 4,u
        lda #1
        sta 6,u
        leau 7,u
        dec ,s
        bne .Ltriangle_reset_voice
        leas 1,s
        puls y,pc

/* Update the voice at Y; consume one field. In the opening the idle
 * path is padded to fit the same horizontal-sync slot as a score read. */
.Ltriangle_lane:
        dec 6,y
        beq .Ltriangle_load
#ifdef TRIANGLE_RASTER
        ldb #20
.Ltriangle_hold:
        decb
        bne .Ltriangle_hold
#endif
        rts
.Ltriangle_load:
        ldd 4,y
        addd #.Ltriangle_data
        tfr d,u
        ldb ,u+
        bne .Ltriangle_row
        ldd ,u
        addd #.Ltriangle_data
        tfr d,u
        ldb ,u+
.Ltriangle_row:
        pshs b
        tfr u,d
        subd #.Ltriangle_data
        std 4,y
        puls b
        clra
        lslb
        rola
        ldu #.Ltriangle_dictionary
        ldd d,u
        sta 6,y
        clra
        lslb
        rola
        ldu #.Ltriangle_steps
        ldd d,u
        std 2,y
        bne .Ltriangle_live
        ldd #REST_PHASE
        std ,y
.Ltriangle_live:
        rts

/* A signed accumulator index selects the common waveform. Mix in low
 * bits and scale once. Three four-bit voices can sum to at most 45. */
.Ltriangle_mix:
        ldu #.Ltriangle_wave+128
        clr ,-s
.irp voice,0,7,14
        ldd \voice,x
        addd \voice+2,x
        std \voice,x
        lda a,u
        adda ,s
        sta ,s
.endr
        puls a
#if !defined(ORBITAL_VIOLIN) && !defined(ORBITAL_SQUARE)
        lsla
#endif
        adda #6
        lsla
        lsla
        rts

.macro triangle_data
.Ltriangle_data:
        .incbin ORBITAL_TRIANGLES
.set .Ltriangle_dictionary, .Ltriangle_data+6
.set .Ltriangle_steps, .Ltriangle_data+518
.Ltriangle_wave:
#ifdef ORBITAL_VIOLIN
#include "violin_wave.inc"
#elif defined(ORBITAL_SQUARE)
        .fill 128,1,3
        .byte 8              /* Neutral output when a voice rests. */
        .fill 127,1,13
#else
        .set phase,128
        .rept 256
        .if (phase & 128)
        .byte ((255-(phase & 255)) >> 4)
        .else
        .byte ((phase & 127) >> 4)
        .endif
        .set phase,phase+1
        .endr
#endif
.endm
