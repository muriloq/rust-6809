/* NTSC CoCo 1/2, all-RAM application. ROM IRQ vector points to RAM trampoline $010C.
 * ROM/disk calls must be bracketed by stop/start. ISR touches no Rust DP state.
 * Footer commits occupy time otherwise spent waiting for HS; copy timing is
 * fixed: Four cached 224-byte rows take exactly 6384 cycles (112 HS periods).
 * Starting on fresh HS #2 finishes on HS #114. Count 66 more to HS #180,
 * finish the SG24 line at HS #181, then draw footer lines HS #182..#229.
 * Each footer scanline keeps AG on only between CPU cycles 16 and 47.
 */
.section .text.std_bridge,"ax",@progbits
.globl tiny_raster_hold,tiny_raster_blank,tiny_raster_start,tiny_raster_stop,tiny_raster_irq,tiny_raster_after_sg,tiny_raster_after_pmode,tiny_raster_copy
 tiny_raster_start:
 /* FS rising (start of vertical sync): never change mode at the first
  * bottom-border line, whose sampling straddles the FS falling edge. */
 pshs cc,dp,y,u
 orcc #$50
 lda #$ff
 tfr a,dp
 lda <$01
 sta tiny_saved_ca
 anda #$fc
 ora #6
 sta <$01
 lda <$03
 sta tiny_saved_cb
 anda #$fc
 ora #6
 sta <$03
 lda <$02
 sta tiny_saved_rows
 lda <$22
 sta tiny_saved_pia
 anda #7
 sta tiny_sg_value
 ora #$f0
 sta tiny_pm_value
 ldx >$010d
 stx tiny_saved_irq
 lda >$010c
 sta tiny_saved_irq_opcode
 ldx #tiny_raster_irq
 stx >$010d
 lda #$7e
 sta >$010c
 clr <$c0
 clr <$c3
 clr <$c5
 clr <$c7
 clr <$c9
 clr <$cb
 clr <$cc
 clr <$ce
 clr <$d0
 clr <$d2
 lda tiny_sg_value
 sta <$22
 clr $2601
 clr $2607
 lda #1
 sta $261d
 clr tiny_wobble_phase
 lda <$00
 lda <$02
 lda <$03
 ora #1
 sta <$03
 lda ,s
 anda #$ef
 ora #$40
 sta ,s
 puls cc,dp,y,u,pc

/* IRQ hardware frame already preserves A/B/DP/X/Y/U/PC/CC. ACK HS first:
 * even a longest foreground instruction leaves this before the next HS. */
tiny_raster_irq:
 lda #$ff
 tfr a,dp
 lda <$00
 lda <$02
 lda tiny_sg_value
 sta <$22
tiny_raster_after_sg:
 ldx $2602
 leax 1,x
 stx $2602
 lda #1
 sta $2600
 ldx $2620
 ldu #$2080
 /* Discard pending HS #1 and synchronize to fresh HS #2. */
 lda <$00
1:
 lda <$01
 bpl 1b
 lda <$00
 /* Wobble image mode 2: V1=1, V2=0 over the upper scene. */
 lda #1
 sta <$c3
 clr <$c4
 tst $261c
 beq tiny_raster_no_copy
/* Copy only seven glyph scanlines per row; the three margin lines stay
 * black. Source pointers are published together by the foreground. */
tiny_raster_copy:
 lbsr tiny_raster_copy_row
 leau 96,u
 ldx $2622
 lbsr tiny_raster_copy_row
 leau 96,u
 ldx $2624
 lbsr tiny_raster_copy_row
 leau 96,u
 ldx $2626
 lbsr tiny_raster_copy_row
 /* 6377 cycles above + 7 padding = exactly 112 scanlines. */
 orcc #0
 nop
 nop
 clr $261c
 lda <$00
 tst tiny_wobble_phase
 beq tiny_wobble_set_v2
tiny_wobble_wait_extra_hs:
 lda <$01
 bpl tiny_wobble_wait_extra_hs
 lda <$00
tiny_wobble_set_v2:
 lda #1
 sta <$c5
 ldb #30
 tst tiny_wobble_phase
 beq tiny_wobble_to_console
 decb
 bra tiny_wobble_to_console
 tiny_raster_no_copy:
 ldb #112
 tst tiny_wobble_phase
 beq tiny_wobble_wait_v2
 incb
tiny_wobble_wait_v2:
 lda <$01
 bpl tiny_wobble_wait_v2
 lda <$00
 decb
 bne tiny_wobble_wait_v2
 lda #1
 sta <$c5
 ldb #30
 tst tiny_wobble_phase
 beq tiny_wobble_to_console
 decb
tiny_wobble_to_console:
 lda <$01
 bpl tiny_wobble_to_console
 lda <$00
 decb
 bne tiny_wobble_to_console
 /* Restore the original SAM mode 0 before the PMODE4 footer. */
 clr <$c4
 clr <$c2
 ldb #36
 tiny_raster_count:
 lda <$01
 bpl tiny_raster_count
 lda <$00
 decb
 bne tiny_raster_count
 com tiny_wobble_phase
 /* Enter the HS-locked footer loop while still on line 143. SYNC wakes
  * on the masked HS interrupt, without nesting IRQ stack frames. */
 lda <$01
 ora #1
 sta <$01
 ldy #48
 lda tiny_pm_value
 ldb tiny_sg_value
 orb #$10
 /* Finish the last SG24 scanline before selecting external data for
  * the empty bitmap margin bytes. Masked SYNC wakes eight CPU cycles after HS. */
 sync
 tst <$00
 .rept 15
 nop
 .endr
 stb <$22
 tiny_footer_sync:
 sync
 .rept 2
 nop
 .endr
 sta <$22
 tst <$00
 leay -1,y
 beq tiny_footer_last
 .rept 5
 nop
 .endr
 orcc #0
 stb <$22
 bra tiny_footer_sync
 tiny_footer_last:
 .rept 5
 nop
 .endr
 orcc #0
 stb <$22
 /* Keep the vertical borders in ordinary SG24, with HS IRQ disabled. */
 lda <$01
 anda #$fe
 sta <$01
 lda tiny_sg_value
 sta <$22
tiny_raster_after_pmode:
 lda #2
 sta $2600
 /* Scan the keyboard without invoking ROM or disabling the next IRQ. */
 ldb #$fe
 ldu #tiny_keymap
3:
 stb <$02
 lda <$00
 coma
 anda #$7f
 bne 5f
 leau 7,u
 orcc #1
 rolb
 cmpb #$ff
 bne 3b
 clra
 bra 7f
5:
 lsra
 bcs 6f
 leau 1,u
 bra 5b
6:
 lda ,u
7:
 ldb #$ff
 stb <$02
 tsta
 bne 8f
 clr $2605
 clr $2607
 rti
8:
 cmpa $2605
 bne tiny_new_key
 cmpa #8
 beq tiny_repeat_key
 cmpa #9
 beq tiny_repeat_key
 cmpa #10
 beq tiny_repeat_key
 cmpa #94
 beq tiny_repeat_key
 cmpa #32
 beq tiny_repeat_key
 rti
 tiny_repeat_key:
 tst $2607
 beq 9f
 dec $2607
 rti
9:
 ldb #4
 bra tiny_emit_key
 tiny_new_key:
 sta $2605
 ldb #18
 tiny_emit_key:
 stb $2607
 tst $2601
 bne 10f
 sta $2601
 ldx $261e
 leax 1,x
 stx $261e
10:
 rti

/* ROM floppy I/O cannot run the mixed raster IRQ. Keep the old SG24
 * illustration visible instead of blanking it. A native VDG footer works
 * without CPU service: duplicate each character over its twelve scanlines. */
tiny_raster_hold:
 pshs cc,dp,y,u
 orcc #$50
 lda #$ff
 tfr a,dp
 lda <$02
1:
 lda <$03
 bpl 1b
 jsr tiny_raster_stop
 /* stop restores BASIC; reselect SG24 while still in vertical blank. */
 clr <$c0
 clr <$c3
 clr <$c5
 clr <$c7
 clr <$c9
 clr <$cb
 ldx #$2000
 ldd #$2020
2:
 std ,x++
 cmpx #$2600
 bne 2b
 ldu #tiny_loading_text
 ldx #$218b
 ldb #10
3:
 lda ,u+
 anda #$3f
 ldy #12
4:
 sta ,x
 leax 32,x
 leay -1,y
 bne 4b
 leax -383,x
 decb
 bne 3b
 lda ,s
 ora #$50
 sta ,s
 puls cc,dp,y,u,pc

/* Called only after all disk I/O and rendering have finished. */
tiny_raster_blank:
 clr $ffc0
 clr $ffc2
 clr $ffc4
 clr $ffc6
 clr $ffc9
 clr $ffca
 lda #3
 sta $2600
 rts

 tiny_raster_stop:
 pshs cc,dp,y,u
 orcc #$50
 lda #$ff
 tfr a,dp
 lda tiny_saved_cb
 anda #$fe
 sta <$03
 ldx tiny_saved_irq
 stx >$010d
 lda tiny_saved_irq_opcode
 sta >$010c
 clr <$c0
 clr <$c2
 clr <$c4
 clr <$c6
 clr <$c9
 clr <$ca
 clr <$cc
 clr <$ce
 clr <$d0
 clr <$d2
 lda tiny_saved_pia
 sta <$22
 lda tiny_saved_rows
 sta <$02
 lda tiny_saved_ca
 sta <$01
 lda tiny_saved_cb
 sta <$03
 clr $261d
 lda ,s
 ora #$50
 sta ,s
 puls cc,dp,y,u,pc

/* 4 + (14 * 112) + 5 = 1577 cycles per call, excluding LBSR. */
tiny_raster_copy_row:
 ldy #14
1:
 ldd ,x
 std ,u
 ldd 2,x
 std 2,u
 ldd 4,x
 std 4,u
 ldd 6,x
 std 6,u
 ldd 8,x
 std 8,u
 ldd 10,x
 std 10,u
 ldd 12,x
 std 12,u
 ldd 14,x
 std 14,u
 leax 16,x
 leau 16,u
 leay -1,y
 bne 1b
 rts
/* Publish four precomputed document row pointers (C ABI, X=first row).
 * Called only after any previous commit has completed. */
.section .text.tiny_footer_pointers,"ax",@progbits
.globl tiny_footer_pointers
tiny_footer_pointers:
 ldd ,x
 std $2620
 ldd 2,x
 std $2622
 ldd 4,x
 std $2624
 ldd 6,x
 std $2626
 rts
/* Fast foreground glyph/cache operations. IRQ saves all physical registers.
 * Glyph packet: destination, seven font rows, phase lookup table. */
.section .text.tiny_footer,"ax",@progbits
.globl tiny_footer_glyph
tiny_footer_glyph:
 pshs y,u
 ldu ,x
 ldy 2,x
 ldx 4,x
 ldb ,y+
 lsrb
 lsrb
 clra
 ldd d,x
 ora ,u
 sta ,u
 orb 1,u
 stb 1,u
 leau 32,u
 ldb ,y+
 lsrb
 lsrb
 clra
 ldd d,x
 ora ,u
 sta ,u
 orb 1,u
 stb 1,u
 leau 32,u
 ldb ,y+
 lsrb
 lsrb
 clra
 ldd d,x
 ora ,u
 sta ,u
 orb 1,u
 stb 1,u
 leau 32,u
 ldb ,y+
 lsrb
 lsrb
 clra
 ldd d,x
 ora ,u
 sta ,u
 orb 1,u
 stb 1,u
 leau 32,u
 ldb ,y+
 lsrb
 lsrb
 clra
 ldd d,x
 ora ,u
 sta ,u
 orb 1,u
 stb 1,u
 leau 32,u
 ldb ,y+
 lsrb
 lsrb
 clra
 ldd d,x
 ora ,u
 sta ,u
 orb 1,u
 stb 1,u
 leau 32,u
 ldb ,y+
 lsrb
 lsrb
 clra
 ldd d,x
 ora ,u
 sta ,u
 orb 1,u
 stb 1,u
 puls y,u,pc
.section .rodata.tiny_keymap,"a",@progbits
/* Column major, native CoCo rows 0..6. */
tiny_loading_text:
 .ascii "LOADING..."
tiny_keymap:
 .byte 64,72,80,88,48,56,13
 .byte 65,73,81,89,49,57,12
 .byte 66,74,82,90,50,58,3
 .byte 67,75,83,94,51,59,0
 .byte 68,76,84,10,52,44,0
 .byte 69,77,85,8,53,45,0
 .byte 70,78,86,9,54,46,0
 .byte 71,79,87,32,55,47,0
.section .bss.tiny_raster,"aw",@nobits
tiny_saved_ca: .space 1
tiny_saved_cb: .space 1
tiny_saved_rows: .space 1
tiny_saved_pia: .space 1
tiny_sg_value: .space 1
tiny_pm_value: .space 1
tiny_wobble_phase: .space 1
tiny_saved_irq: .space 2
tiny_saved_irq_opcode: .space 1
