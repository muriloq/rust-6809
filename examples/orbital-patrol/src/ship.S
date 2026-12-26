#include "artifact_phase.inc"

.set SHIP_SCANLINES, 16

/* X points to (destination word, phase 0..3, pose 0..10).
 * A resource scanline contains one span descriptor and its native bytes.
 * Draw only its occupied byte span on both physical rows. */
.section .text.orbital_draw_ship,"ax",@progbits
.globl orbital_draw_ship
orbital_draw_ship:
        pshs y,u
        ldy ,x
        ldb 3,x
        lslb
        ldu #ORBITAL_SHIP_ADDRESS+1
        ldu b,u
        lda 2,x
        pshs a
        lsla
        lsla
        nega
        leax .Lship_pixel,pcr
        leax a,x
        ldb #SHIP_SCANLINES
        pshs b
.Lship_row:
        lda ,u+
        beq .Lship_next
        pshs y
        tfr a,b
        lsra
        lsra
        lsra
        lsra
        leay a,y
        andb #15
        clra
        pshs d                     /* carry, bytes remaining */
.Lship_byte:
        lda ,u+
#if ORBITAL_SHIP_BACKGROUND
        eora #ORBITAL_SHIP_BACKGROUND
#endif
        clrb
        jmp ,x
.Lship_phase3:
        lsra
        rorb
        lsra
        rorb
.Lship_phase2:
        lsra
        rorb
        lsra
        rorb
.Lship_phase1:
        lsra
        rorb
        lsra
        rorb
.Lship_pixel:
        ora ,s
#if ORBITAL_SHIP_BACKGROUND
        eora #ORBITAL_SHIP_BACKGROUND
#endif
        sta 32,y
        sta ,y+
        stb ,s
        dec 1,s
        bne .Lship_byte
        tst 5,s                     /* Non-aligned spans have a final byte. */
        beq .Lship_end
        tfr b,a
#if ORBITAL_SHIP_BACKGROUND
        eora #ORBITAL_SHIP_BACKGROUND
#endif
        sta 32,y
        sta ,y
.Lship_end:
        leas 2,s
        puls y
.Lship_next:
        leay 64,y
        dec ,s
        bne .Lship_row
        leas 2,s
        puls u,y,pc

#ifdef ORBITAL_PMODE4
/* The phase byte arrives as zero on every resource load. Swap the
 * pixel pairs once, leaving all row descriptors and pointers intact. */
.section .text.orbital_ship_phase,"ax",@progbits
.globl orbital_ship_phase
orbital_ship_phase:
        lda ORBITAL_ARTIFACT_PHASE
        cmpa ORBITAL_SHIP_ADDRESS
        beq .Lship_phase_done
        sta ORBITAL_SHIP_ADDRESS
        ldx ORBITAL_SHIP_ADDRESS+1
        ldd #11*SHIP_SCANLINES      /* One descriptor per pose scanline. */
        pshs d
.Lship_phase_row:
        ldb ,x+
        andb #15
        beq .Lship_phase_next
.Lship_phase_byte:
        bsr .Lship_swap_pixel
        decb
        bne .Lship_phase_byte
.Lship_phase_next:
        ldd ,s
        subd #1
        std ,s
        bne .Lship_phase_row
        leas 2,s
        ldx #ORBITAL_KAIJU_ADDRESS
.Lkaiju_phase_byte:
        bsr .Lship_swap_pixel
        cmpx #ORBITAL_KAIJU_ADDRESS+432
        bne .Lkaiju_phase_byte
.Lship_phase_done:
        rts
.Lship_swap_pixel:
        lda ,x
        lsla
        anda #$aa
        pshs a
        lda ,x
        lsra
        anda #$55
        ora ,s+
        sta ,x+
        rts
#endif

/* X = destination, source, and source row width in bytes.
 * Double each pixel and write each source row four times. */
.section .text.orbital_scale_boss,"ax",@progbits
.globl orbital_scale_boss
orbital_scale_boss:
        pshs y,u
        ldy ,x
        ldu 2,x
        ldb 4,x
        tfr b,a
        lsla
        lsla
        pshs d                     /* Source row count and width. */
        leax .Lboss_pairs,pcr
.Lboss_row:
        lda 1,s
        pshs a
.Lboss_byte:
        ldb ,u+
        tfr b,a
        lsra
        lsra
        lsra
        lsra
        anda #15
        lda a,x
        andb #15
        ldb b,x
        std ,y++
        std 30,y
        std 62,y
        std 94,y
        dec ,s
        bne .Lboss_byte
        leas 1,s
        ldb 1,s
        lslb
        negb
        leay 128,y
        leay b,y
        dec ,s
        bne .Lboss_row
        leas 2,s
        puls u,y,pc

.Lboss_pairs:
.set pair, 0
.rept 16
        .byte ((pair >> 2) * 0x50) | ((pair & 3) * 5)
        .set pair, pair + 1
.endr

/* Cover the full 48×48 Kaiju rectangle with nine enlarged copies of the
 * normal explosion pose. The first five stack bytes form the blit packet. */
.section .text.orbital_kaiju_blast,"ax",@progbits
.globl orbital_kaiju_blast
orbital_kaiju_blast:
        leas -7,s
        ldd ,x
        std ,s
        ldd 2,x
        std 2,s
        ldd #$0203                  /* Two source bytes, three tile rows. */
        std 4,s
.Lblast_tile_row:
        lda #3
        sta 6,s
.Lblast_tile:
        tfr s,x
        lbsr orbital_scale_boss
        ldd ,s
        addd #4
        std ,s
        dec 6,s
        bne .Lblast_tile
        ldd ,s
        addd #1012                  /* 32 screen rows minus three tiles. */
        std ,s
        dec 5,s
        bne .Lblast_tile_row
        leas 7,s
        rts
