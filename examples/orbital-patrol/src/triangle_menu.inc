.section .text.orbital_menu_mix,"ax",@progbits
#include "triangle_track.inc"

.globl orbital_menu_prepare
orbital_menu_prepare:
        ldb TRIANGLE_HANDOFF
        cmpb #$a5
        beq .Ltriangle_resume
        pshs u
        lbsr .Ltriangle_reset
        puls u,pc
.Ltriangle_resume:
        clr TRIANGLE_HANDOFF
        pshs y,u
        ldu #TRIANGLE_HANDOFF+1
        leay ,x
        ldb #TRIANGLE_SIZE
.Ltriangle_import:
        lda ,u+
        sta ,y+
        decb
        bne .Ltriangle_import
        puls y,u,pc

.globl orbital_menu_mix, orbital_menu_sample
orbital_menu_mix:
        pshs y,u
        leas -2,s
        lda $ff03
        anda #$3f
        sta 1,s
        anda #$3c
        ora #4
        sta $ff03
        tst $ff02
        lda $ff20
        anda #3
        sta ,s
.irp voice,0,7,14,21
        leay \voice,x
        lbsr .Ltriangle_lane
.endr
        lbsr .Ltimpani_tick
        ldy #100
.Lmenu_sample:
        lbsr .Ltriangle_mix
        ora ,s
orbital_menu_sample:
        sta $ff20
        tst $ff03
        bmi .Lmenu_end
        /* Match the opening's 342-cycle sample period. */
        orcc #0
#if !defined(ORBITAL_VIOLIN) && !defined(ORBITAL_SQUARE)
        nop
        nop
#endif
        ldb #17
.Lmenu_delay:
        decb
        bne .Lmenu_delay
        leay -1,y
        bne .Lmenu_sample
.Lmenu_end:
        tst $ff02
        lda 1,s
        sta $ff03
        leas 2,s
        puls y,u,pc

.section .rodata.orbital_triangle_data,"a",@progbits
        triangle_data
