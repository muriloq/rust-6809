/* X = destination, seven left-aligned packed rows, repeated ink, phase.
 * Shift each row to its destination and OR through the transparent gaps. */
.section .text.orbital_glyph,"ax",@progbits
.globl orbital_glyph
orbital_glyph:
        pshs y,u
        ldy ,x
        ldu 2,x
        lda #7
        pshs a
.Lglyph_row:
        ldd ,u++
        tst 5,x
        beq .Lglyph_draw
        lsra
        rorb
        lsra
        rorb
        pshs b
        ldb 5,x
        decb
        puls b
        beq .Lglyph_draw
        lsra
        rorb
        lsra
        rorb
        pshs b
        ldb 5,x
        cmpb #2
        puls b
        beq .Lglyph_draw
        lsra
        rorb
        lsra
        rorb
.Lglyph_draw:
        tsta
        beq .Lglyph_right
        anda 4,x
        ora ,y
        sta ,y
.Lglyph_right:
        tstb
        beq .Lglyph_next
        andb 4,x
        orb 1,y
        stb 1,y
.Lglyph_next:
        leay 32,y
        dec ,s
        bne .Lglyph_row
        leas 1,s
        puls y,u,pc

/* X = hidden destination, visible source, number of 32-byte rows. */
.section .text.orbital_copy_rows,"ax",@progbits
.globl orbital_copy_rows
orbital_copy_rows:
        pshs y,u
        ldu ,x
        ldy 2,x
        ldb 4,x
        beq .Lcopy_done
        pshs b
.Lcopy_row:
        .rept 16
        ldd ,y++
        std ,u++
        .endr
        dec ,s
        bne .Lcopy_row
        leas 1,s
.Lcopy_done:
        puls y,u,pc

/* Keep the game's frame and nested calls off the Disk BASIC stack. */
.section .text.coco_main,"ax",@progbits
.globl coco_main
coco_main:
        pshs u
        tfr s,u
        lds #$4c00
        pshs u
        jsr orbital_game_main
        puls u
        tfr u,s
        puls u,pc
