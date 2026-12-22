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

/* Keep the game's frame and nested calls off the Disk BASIC stack.
 * These entry points are below $8000 and are visible in both SAM maps. */
.section .text.coco_main,"ax",@progbits
.set BASIC_RESET_FLAG, 0x0071
.set BASIC_RESET_VECTOR, 0x0072
.set CPU_RESET_VECTOR, 0xfffe
.globl coco_main
.globl orbital_title_reset_arm, orbital_title_reset_disarm, orbital_title_reset
.globl orbital_title_reset_ram
coco_main:
        pshs u
        tfr s,u
        stu .Lbasic_stack
        tfr dp,a
        sta .Lgame_dp
.Lcall_game:
        lds #$4c00
        pshs u
        jsr orbital_game_main
        pshs d
        bsr orbital_title_reset_disarm
        puls d
        puls u
        tfr u,s
        puls u,pc

orbital_title_reset_arm:
        tst .Ltitle_reset_armed
        bne .Ltitle_reset_done
        lda BASIC_RESET_FLAG
        sta .Lprior_flag
        ldd BASIC_RESET_VECTOR
        std .Lprior_vector
        ldd CPU_RESET_VECTOR
        std .Lprior_ram_vector
        ldd #orbital_title_reset
        std BASIC_RESET_VECTOR
        ldd #orbital_title_reset_ram
        std CPU_RESET_VECTOR
        lda #$55
        sta BASIC_RESET_FLAG
        sta .Ltitle_reset_armed
        rts

orbital_title_reset_disarm:
        tst .Ltitle_reset_armed
        beq .Ltitle_reset_done
        ldd .Lprior_ram_vector
        std CPU_RESET_VECTOR
        ldd .Lprior_vector
        std BASIC_RESET_VECTOR
        lda .Lprior_flag
        sta BASIC_RESET_FLAG
        clr .Ltitle_reset_armed
.Ltitle_reset_done:
        rts

/* A CPU-only reset may still see the RAM vector. Run the ROM's normal
 * startup in that case too, so the PIA directions are initialized. */
orbital_title_reset_ram:
        orcc #$50
        clr $ffde
        jmp [CPU_RESET_VECTOR]

orbital_title_reset:
        nop                             /* Color BASIC warm-start signature. */
        orcc #$50
        clr $ffda
        sta $ffdd                       /* Restore 64 KiB SAM addressing. */
        clr $ffd4
        sta $ffdf                       /* Remap the game, already in RAM. */
        clr $4c50
        clr $4c60                       /* Restart title music from the beginning. */
        lda .Lgame_dp
        tfr a,dp
        ldu .Lbasic_stack
        lbra .Lcall_game

.Lbasic_stack:       .word 0
.Lgame_dp:           .byte 0
.Ltitle_reset_armed: .byte 0
.Lprior_flag:        .byte 0
.Lprior_vector:      .word 0
.Lprior_ram_vector:  .word 0
