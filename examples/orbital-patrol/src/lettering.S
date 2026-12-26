/* X = destination, seven left-aligned packed rows, repeated ink, phase.
 * Shift each row into its destination, preserving the gaps. */
.section .text.orbital_glyph,"ax",@progbits
.globl orbital_glyph
orbital_glyph:
        pshs y,u
        ldy ,x
        ldu 2,x
        lda 4,x
        ldb #7
        pshs d                          /* ink, rows remaining */
        lda 5,x
        lsla
        lsla
        nega
        leax .Lglyph_draw,pcr
        leax a,x                        /* choose the shift entry once */
.Lglyph_row:
        ldd ,u++
        andb #$c0                       /* discard packed width metadata */
        jmp ,x
        /* Each phase occupies exactly four bytes; fall through to draw. */
.Lglyph_phase3:
        lsra
        rorb
        lsra
        rorb
.Lglyph_phase2:
        lsra
        rorb
        lsra
        rorb
.Lglyph_phase1:
        lsra
        rorb
        lsra
        rorb
.Lglyph_draw:
        tsta
        beq .Lglyph_right
#ifdef ORBITAL_PMODE3
        pshs a
        coma
        anda ,y
        sta ,y
        puls a
#endif
        anda ,s
        ora ,y
        sta ,y
.Lglyph_right:
        tstb
        beq .Lglyph_next
#ifdef ORBITAL_PMODE3
        pshs b
        comb
        andb 1,y
        stb 1,y
        puls b
#endif
        andb ,s
        orb 1,y
        stb 1,y
.Lglyph_next:
        leay 32,y
        dec 1,s
        bne .Lglyph_row
        leas 2,s
        puls y,u,pc

/* X = row base, text pointer, mutable length, mutable x ($ffff=center), ink.
 * One reusable glyph packet replaces per-character Rust setup/copies. */
.section .text.orbital_text,"ax",@progbits
.globl orbital_text
orbital_text:
        pshs x,y,u
        leas -6,s                       /* reusable glyph packet */
        ldd 4,x
        lbeq .Ltext_done
        ldu 2,x
        lda 8,x
        sta 4,s
        ldd 6,x
        cmpd #$ffff
        bne .Ltext_positioned
        ldd 4,x
        pshs d                          /* remaining characters */
        clra
        clrb
        pshs d                          /* accumulated width */
.Ltext_measure:
        ldd 2,s
        beq .Ltext_center
        subd #1
        std 2,s
        lda ,u+
        lbsr .Ltext_lookup
        tstb
        bne .Ltext_advance_width
        ldb #3                          /* a blank advances four pixels */
.Ltext_advance_width:
        incb
        clra
        addd ,s
        std ,s
        bra .Ltext_measure
.Ltext_center:
        puls d
        leas 2,s
        cmpd #0
        beq .Ltext_center_width
        subd #1                         /* no trailing inter-glyph gap */
.Ltext_center_width:
        cmpd #128
        bhi .Ltext_left
        coma
        comb
        addd #129                       /* 128 - width */
        lsra
        rorb
        bra .Ltext_set_x
.Ltext_left:
        clra
        clrb
.Ltext_set_x:
        std 6,x
        ldu 2,x
.Ltext_positioned:
        ldd 4,x
        beq .Ltext_done
        subd #1
        std 4,x
        lda ,u+
        lbsr .Ltext_lookup
        tstb
        beq .Ltext_space
        addb 7,x
        lda 6,x
        adca #0
        cmpd #128
        bhi .Ltext_done
        pshs d                          /* glyph end before one-pixel gap */
        ldb 7,x
        andb #3
        stb 7,s                         /* packet phase, below saved end */
        ldd 6,x
        lsra
        rorb
        lsra
        rorb
        addd ,x
        std 2,s                         /* packet destination */
        sty 4,s                         /* packet source rows */
        puls d
        addd #1
        std 6,x
#ifdef ORBITAL_GLYPH_ADDRESS
        /* Expand the compact rows into the normal glyph packet on the
         * stack. Walk backwards so the pushes produce top-to-bottom rows. */
        pshs u
        leau 7,y
        ldy #7
        leax .Ltext_row_masks,pcr
.Ltext_unpack:
        lda ,-u
        tfr a,b
        lsra
        lsra
        lsra
        lsra
        lda a,x
        andb #8
        beq .Ltext_push_row
        ldb #$c0
.Ltext_push_row:
        pshs d
        leay -1,y
        bne .Ltext_unpack
        leax 16,s
        sts 2,x
        jsr orbital_glyph
        leas 14,s
        puls u
#else
        tfr s,x
        jsr orbital_glyph
#endif
        ldx 6,s
        bra .Ltext_positioned
.Ltext_space:
        ldd 6,x
        addd #4
        std 6,x
        bra .Ltext_positioned
.Ltext_done:
        leas 6,s
        puls x,y,u,pc
.Ltext_lookup:
        anda #127
#ifdef ORBITAL_GLYPH_ADDRESS
        /* Records are digits, uppercase, lowercase, then punctuation.
         * Decode the three consecutive ranges without a 128-byte RAM table. */
        cmpa #48
        blo .Ltext_punctuation
        cmpa #57
        bls .Ltext_digit
        cmpa #65
        blo .Ltext_punctuation
        cmpa #90
        bls .Ltext_upper
        cmpa #97
        blo .Ltext_punctuation
        cmpa #122
        bhi .Ltext_punctuation
        suba #97-36
        bra .Ltext_index
.Ltext_digit:
        suba #48
        bra .Ltext_index
.Ltext_upper:
        suba #65-10
        bra .Ltext_index
.Ltext_punctuation:
        leay .Ltext_punctuation_chars,pcr
        ldb #62
.Ltext_punctuation_next:
        cmpa ,y+
        beq .Ltext_punctuation_found
        incb
        cmpb #62 + .Ltext_punctuation_end - .Ltext_punctuation_chars
        blo .Ltext_punctuation_next
        clrb                           /* Unsupported characters use glyph 0. */
.Ltext_punctuation_found:
        tfr b,a
.Ltext_index:
        ldb #7
        mul
        ldy #ORBITAL_GLYPH_ADDRESS
#else
        leay orbital_lookup,pcr
        lda a,y
        ldb #14
        mul
        leay orbital_glyphs,pcr
#endif
        leay d,y
#ifdef ORBITAL_GLYPH_ADDRESS
        ldb ,y
#else
        ldb 1,y
#endif
        andb #7
        rts
#ifdef ORBITAL_GLYPH_ADDRESS
.Ltext_punctuation_chars:
        .ascii " .+/_->!:,"
.Ltext_punctuation_end:
.Ltext_row_masks:
.set bits, 0
.rept 16
        .byte ((bits & 8)*24) | ((bits & 4)*12) | ((bits & 2)*6) | ((bits & 1)*3)
        .set bits, bits+1
.endr
#endif

/* X = byte progress, byte route length. Return min(progress*8/length,7)
 * in B. Carry retains the ninth bit of each doubled byte remainder. */
.section .text.orbital_pitch,"ax",@progbits
.globl orbital_pitch
orbital_pitch:
        lda ,x
        cmpa 1,x
        bhs .Lpitch_last
        lda #3
        pshs a
        lda ,x
        clrb
.Lpitch_bit:
        lslb
        lsla
        bcs .Lpitch_subtract
        cmpa 1,x
        blo .Lpitch_next
.Lpitch_subtract:
        suba 1,x
        incb
.Lpitch_next:
        dec ,s
        bne .Lpitch_bit
        leas 1,s
        rts
.Lpitch_last:
        ldb #7
        rts

/* X = six current ASCII digits, old 24-bit score. Return first change B. */
.section .text.orbital_score_change,"ax",@progbits
.globl orbital_score_change
orbital_score_change:
        pshs y,u
        ldu ,x
        leas -12,s                      /* six digits and decimal packet */
        tfr s,d
        std 6,s
        ldd 2,x
        std 8,s
        lda 4,x
        sta 10,s
        lda #6
        sta 11,s
        leax 6,s
        jsr orbital_decimal
        leay ,s
        clrb
.Lscore_compare:
        lda ,y+
        cmpa ,u+
        bne .Lscore_changed
        incb
        cmpb #6
        bne .Lscore_compare
.Lscore_changed:
        leas 12,s
        puls y,u,pc

/* X = two-region pointer, incoming left/right/top/bottom. Return overlap B.
 * Intersecting sprites join the first cluster; others join the second. */
.section .text.orbital_regions,"ax",@progbits
.globl orbital_regions
orbital_regions:
        pshs u
        ldu ,x
        lda 2,u
        cmpa 3,u
        beq .Lregions_first
        bsr .Lregions_overlap
        tstb
        bne .Lregions_merge
        leau 4,u
        lda 2,u
        cmpa 3,u
        beq .Lregions_first
        bsr .Lregions_overlap
.Lregions_merge:
        lda 2,x
        cmpa ,u
        bhs .Lregions_right
        sta ,u
.Lregions_right:
        lda 3,x
        cmpa 1,u
        bls .Lregions_top
        sta 1,u
.Lregions_top:
        lda 4,x
        cmpa 2,u
        bhs .Lregions_bottom
        sta 2,u
.Lregions_bottom:
        lda 5,x
        cmpa 3,u
        bls .Lregions_done
        sta 3,u
.Lregions_done:
        puls u,pc
.Lregions_first:
        ldd 2,x
        std ,u
        ldd 4,x
        std 2,u
        clrb
        puls u,pc
.Lregions_overlap:
        clrb
        lda ,u
        cmpa 3,x
        bhs .Lregions_overlap_done
        lda 2,x
        cmpa 1,u
        bhs .Lregions_overlap_done
        lda 2,u
        cmpa 5,x
        bhs .Lregions_overlap_done
        lda 4,x
        cmpa 3,u
        bhs .Lregions_overlap_done
        incb
.Lregions_overlap_done:
        rts

/* X = hidden destination, visible source, byte columns, row count. */
.section .text.orbital_copy_rect,"ax",@progbits
.globl orbital_copy_rect
orbital_copy_rect:
        pshs y,u
        ldu ,x
        ldy 2,x
        ldd 4,x
        beq .Lrect_copy_done
        tsta
        beq .Lrect_copy_done
        tstb
        beq .Lrect_copy_done
        pshs d
.Lrect_copy_row:
        ldb ,s
        lsrb
        beq .Lrect_copy_tail
        clra
        tfr d,x
.Lrect_copy_word:
        ldd ,y++
        std ,u++
        leax -1,x
        bne .Lrect_copy_word
.Lrect_copy_tail:
        lda ,s
        bita #1
        beq .Lrect_copy_stride
        lda ,y+
        sta ,u+
.Lrect_copy_stride:
        ldb #32
        subb ,s
        leay b,y
        leau b,u
        dec 1,s
        bne .Lrect_copy_row
        leas 2,s
.Lrect_copy_done:
        puls y,u,pc

/* X = output pointer, mutable 24-bit value (0..999999), field width (0..6).
 * Subtract six decimal places and retain only the requested trailing digits.
 * No division helper, scratch RAM or leading-zero special case is needed. */
.section .text.orbital_decimal,"ax",@progbits
.globl orbital_decimal
orbital_decimal:
        pshs y,u
        ldy ,x
        leau .Ldecimal_places,pcr
        ldb #6
        subb 5,x
        lda #6
        pshs d                          /* places remaining, skipped places */
.Ldecimal_place:
        ldb #'0'
        pshs b                          /* ASCII digit */
.Ldecimal_subtract:
        ldd 3,x
        subd 1,u
        pshs d
        lda 2,x
        sbca ,u
        bcs .Ldecimal_digit
        sta 2,x
        puls d
        std 3,x
        inc ,s
        bra .Ldecimal_subtract
.Ldecimal_digit:
        leas 2,s                        /* discard the underflowed trial */
        puls a
        tst 1,s
        beq .Ldecimal_store
        dec 1,s
        bra .Ldecimal_next
.Ldecimal_store:
        sta ,y+
.Ldecimal_next:
        leau 3,u
        dec ,s
        bne .Ldecimal_place
        leas 2,s
        puls y,u,pc
.Ldecimal_places:
        .byte 1,134,160                  /* 100000 */
        .byte 0,39,16                   /* 10000 */
        .byte 0,3,232                   /* 1000 */
        .byte 0,0,100
        .byte 0,0,10
        .byte 0,0,1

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
#ifdef ORBITAL_PMODE4
#include "artifact_phase.inc"
#endif
.globl coco_main
.globl orbital_title_reset_arm, orbital_title_reset_disarm, orbital_title_reset
.globl orbital_title_reset_ram
coco_main:
        pshs u
        tfr s,u
        stu .Lbasic_stack
        tfr dp,a
        sta .Lgame_dp
#ifdef ORBITAL_PMODE4
        /* The low phase byte belongs to the score overlay's load range.
         * The already-applied phase and artwork both survive in upper RAM. */
        lda $4c80
        cmpa #3
        bne .Lcall_game
        lda .Lpacked_phase
        sta ORBITAL_ARTIFACT_PHASE
#endif
.Lcall_game:
        lds #$4c00
        pshs u
#ifdef ORBITAL_PMODE4
        lbsr .Lapply_artifact_phase
        lbsr orbital_ship_phase
#endif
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
#ifdef ORBITAL_PMODE4
        orbital_flip_artifact_phase
#endif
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

#ifdef ORBITAL_PMODE4
/* Keep the packed art and its applied phase in the same initialized
 * section. Swap at entry; gameplay can use its normal packed copies. */
.Lapply_artifact_phase:
        lda ORBITAL_ARTIFACT_PHASE
        cmpa .Lpacked_phase
        beq .Lartifact_done
        sta .Lpacked_phase
        ldx #orbital_pmode4_art
.Lartifact_byte:
        bsr .Lartifact_swap
        cmpx #.Lpacked_phase
        bne .Lartifact_byte
        leax orbital_pmode4_earth,pcr
.Learth_swap_group:
        ldb ,x+
        beq .Lartifact_done
        bmi .Learth_swap_run
.Learth_swap_literal:
        bsr .Lartifact_swap
        decb
        bne .Learth_swap_literal
        bra .Learth_swap_group
.Learth_swap_run:
        bsr .Lartifact_swap
        bra .Learth_swap_group
.Lartifact_done:
        rts
.Lartifact_swap:
        pshs b
        lda ,x
        tfr a,b
        lsra
        anda #$55
        lslb
        andb #$aa
        pshs b
        ora ,s+
        sta ,x+
        puls b,pc

.section .text.orbital_pmode4_planet,"ax",@progbits
.globl orbital_pmode4_planet
orbital_pmode4_planet:
        pshs y
        leay orbital_pmode4_earth,pcr
.Learth_group:
        ldb ,y+
        beq .Learth_done
        bmi .Learth_run
.Learth_literal:
        lda ,y+
        sta ,x+
        decb
        bne .Learth_literal
        bra .Learth_group
.Learth_run:
        andb #127
        lda ,y+
.Learth_fill:
        sta ,x+
        decb
        bne .Learth_fill
        bra .Learth_group
.Learth_done:
        puls y,pc

.section .data.orbital_pmode4_art,"aw",@progbits
.globl orbital_pmode4_art, orbital_pmode4_earth
orbital_pmode4_art:
        .incbin ORBITAL_ART
.Lpacked_phase:
        .byte 0
orbital_pmode4_earth:
        .incbin ORBITAL_EARTH
#endif
