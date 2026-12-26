/* Four seven-byte voices followed by a PCM voice. All cursors are relative
 * so the opening and menu can share the packet even at different addresses. */
.set TRIANGLE_HANDOFF, 0x4c50
.set TRIANGLE_VOICES, 4
.set TIMPANI_LEFT, 28
.set TIMPANI_CURSOR, 30
.set TIMPANI_POSITION, 32
.set TIMPANI_STEP, 34
.set TIMPANI_LENGTH, 56
.set TRIANGLE_SIZE, 36
#if defined(ORBITAL_VIOLIN) || defined(ORBITAL_SQUARE)
.set REST_PHASE, 0
#else
.set REST_PHASE, 0x4000
#endif

.Ltriangle_reset:
        pshs y
        ldy #.Ltriangle_data
        leau ,x
        ldb #TRIANGLE_VOICES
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
        ldd #$0100
        std TIMPANI_LEFT,x
        clra
        std TIMPANI_CURSOR,x
        std TIMPANI_STEP,x
        lda #TIMPANI_LENGTH
        std TIMPANI_POSITION,x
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

.Ltimpani_tick:
        dec TIMPANI_LEFT,x
        beq .Ltimpani_next
#ifdef TRIANGLE_RASTER
        ldb #21
.Ltimpani_hold:
        decb
        bne .Ltimpani_hold
#endif
        rts
.Ltimpani_next:
        ldd TIMPANI_CURSOR,x
        ldu #.Ltimpani_score
        leau d,u
        lda ,u+
        bne .Ltimpani_row
        ldu #.Ltimpani_score
        lda ,u+
.Ltimpani_row:
        tfr a,b
        lsra
        lsra
        lsra
        sta TIMPANI_LEFT,x
        andb #7
        pshs b
        tfr u,d
        subd #.Ltimpani_score
        std TIMPANI_CURSOR,x
        puls b
        tstb
        beq .Ltimpani_tick_done
        clra
        lslb
        ldu #.Ltimpani_steps-2
        ldd d,u
        std TIMPANI_STEP,x
        ldd #0
        std TIMPANI_POSITION,x
.Ltimpani_tick_done:
        rts

/* A signed accumulator index selects the common waveform. Mix in low
 * bits and scale once. The first voice seeds the sum and the last
 * consumes it directly, keeping four voices within the raster slot. */
.Ltriangle_mix:
        ldu #.Ltriangle_wave+128
.irp voice,0,7,14,21
        ldd \voice,x
        addd \voice+2,x
        std \voice,x
        lda a,u
        .if \voice == 0
        pshs a
        .elseif \voice == 21
        adda ,s+
        .else
        adda ,s
        sta ,s
        .endif
.endr
        /* Always advance the tones. An active PCM strike owns the DAC
         * until its tail completes, even when its current sample is zero. */
#if !defined(ORBITAL_VIOLIN) && !defined(ORBITAL_SQUARE)
        lsla
#endif
        pshs a
.globl orbital_timpani_mix
orbital_timpani_mix:
        lda TIMPANI_POSITION,x
        cmpa #TIMPANI_LENGTH
        bhs .Ltimpani_mix_silent
        ldu #.Ltimpani_sample
        ldb a,u
        addb #32
        stb ,s
        ldd TIMPANI_POSITION,x
        addd TIMPANI_STEP,x
        std TIMPANI_POSITION,x
        bra .Ltimpani_mix_done
.Ltimpani_mix_silent:
        ldb #6
.Ltimpani_mix_wait:
        decb
        bne .Ltimpani_mix_wait
        nop
        nop
.Ltimpani_mix_done:
        /* Preserve the original DAC write slot in both raster and menu. */
        ldb #2
.Ltriangle_mix_wait:
        decb
        bne .Ltriangle_mix_wait
        nop
        nop
#if defined(ORBITAL_VIOLIN) || defined(ORBITAL_SQUARE)
        nop
        nop
        nop
#endif
        puls a
        lsla
        lsla
        rts

.macro triangle_data
.Ltriangle_data:
        .incbin ORBITAL_TRIANGLES
.set .Ltriangle_dictionary, .Ltriangle_data+2*TRIANGLE_VOICES+2
.set .Ltriangle_steps, .Ltriangle_data+ORBITAL_STEP_OFFSET
.Ltimpani_steps:
        .incbin ORBITAL_TIMPANI
.set .Ltimpani_sample, .Ltimpani_steps+14
.set .Ltimpani_score, .Ltimpani_sample+TIMPANI_LENGTH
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
