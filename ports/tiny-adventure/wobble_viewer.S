/* Full-frame Wobblemode viewer. This is the VBLANK kernel from
 * wobblemode-writeup-v7.pdf, Appendix A, with HS delay stored in RAM. */
.section .text.std_bridge,"ax",@progbits
.globl tiny_wobble_start,tiny_wobble_stop,tiny_wobble_tick,tiny_wobble_scan
.globl tiny_wobble_io_begin,tiny_wobble_io_end
.globl tiny_wobble_select_frame_a,tiny_wobble_select_frame_b
.globl tiny_wobble_apply_frame_a,tiny_wobble_apply_frame_b

tiny_wobble_start:
 pshs cc,dp,x
 orcc #$50
 lda #$ff
 tfr a,dp
 lda <$01
 sta tiny_wobble_saved_ca
 lda <$03
 sta tiny_wobble_saved_cb
 lda <$22
 sta tiny_wobble_saved_pia
 /* SAM base $8200 (base/512 = 65); clear F0..F6 before setting F0 and F6.
  * Merely setting these bits leaves the Disk BASIC page bits active. */
 clr <$c6
 clr <$c8
 clr <$ca
 clr <$cc
 clr <$ce
 clr <$d0
 clr <$d2
 sta <$c7
 sta <$d3
 /* V1=V2=1, V0=0: SAM mode 6 / 32 bytes per scanline. */
 clr <$c0
 sta <$c3
 sta <$c5
 lda tiny_wobble_saved_pia
 anda #7
 ora #$08
 sta <$22
 /* Appendix A: select FS falling edge and enable HS IRQ as SYNC source. */
 lda #$34
 sta <$03
 lda <$02
 lda <$01
 ora #$01
 sta <$01
 lda <$00
 lda #$46
 sta tiny_wobble_delay
 clr tiny_wobble_pending_frame
 /* Keep CPU IRQ masked while showing Wobblemode. */
 puls x,dp
 leas 1,s
 rts

tiny_wobble_stop:
 pshs cc,dp,x
 orcc #$50
 lda #$ff
 tfr a,dp
 lda #$36
 sta <$01
 /* Restore SAM text base $0400 and VDG state for Disk BASIC. */
 clr <$c0
 clr <$c2
 clr <$c4
 clr <$c6
 clr <$c8
 clr <$ca
 clr <$cc
 clr <$ce
 clr <$d0
 clr <$d2
 sta <$c9
 lda tiny_wobble_saved_pia
 sta <$22
 lda tiny_wobble_saved_ca
 sta <$01
 lda tiny_wobble_saved_cb
 sta <$03
 lda <$00
 lda <$02
 puls x,dp
 leas 1,s
 andcc #$af
 rts

/* Disk BASIC's ROM file services need IRQs. Keep the Wobblemode SAM setup,
 * suppress its HS interrupt source, and briefly let the DOS IRQ handler run
 * during filesystem calls. */
tiny_wobble_io_begin:
 pshs cc,dp
 orcc #$50
 lda #$ff
 tfr a,dp
 lda <$01
 anda #$fe
 sta <$01
 andcc #$ef
 puls dp
 leas 1,s
 rts

tiny_wobble_io_end:
 pshs cc,dp
 orcc #$50
 lda #$ff
 tfr a,dp
 lda <$00
 lda <$02
 lda <$01
 ora #$01
 sta <$01
 puls dp
 leas 1,s
 orcc #$50
 rts

/* Request an atomic front-buffer switch. The next field handler applies the
 * SAM base during field blanking, before active video resumes. */
tiny_wobble_select_frame_a:
 lda #1
 sta tiny_wobble_pending_frame
 rts

tiny_wobble_select_frame_b:
 lda #2
 sta tiny_wobble_pending_frame
 rts

/* One complete field: wait FS, clear V2, wait 70/71 HS with SYNC, set V2. */
tiny_wobble_tick:
 pshs cc,dp,x,u
 orcc #$50
 lda #$ff
 tfr a,dp
tiny_wobble_wait_fs:
 lda <$03
 bpl tiny_wobble_wait_fs
 lda <$02
 clr <$c4
 lda tiny_wobble_pending_frame
 beq tiny_wobble_no_frame_switch
 clr tiny_wobble_pending_frame
 cmpa #1
 beq tiny_wobble_apply_frame_a
tiny_wobble_apply_frame_b:
 clr <$c6
 clr <$c8
 clr <$ca
 clr <$cc
 clr <$ce
 clr <$d0
 clr <$d2
 lda #$ff
 /* Hidden frame B starts at $99E0 (SAM base $9A00). */
 sta <$c7
 sta <$cb
 sta <$cd
 sta <$d3
 bra tiny_wobble_no_frame_switch
tiny_wobble_apply_frame_a:
 clr <$c6
 clr <$c8
 clr <$ca
 clr <$cc
 clr <$ce
 clr <$d0
 clr <$d2
 lda #$ff
 /* Frame A starts at $81E0 (SAM base $8200). */
 sta <$c7
 sta <$d3
tiny_wobble_no_frame_switch:
 ldb tiny_wobble_delay
tiny_wobble_wait_hs:
 tst <$00
 sync
 decb
 bne tiny_wobble_wait_hs
 lda tiny_wobble_delay
 eora #1
 sta tiny_wobble_delay
 lda #$ff
 sta <$c5

 lbsr tiny_wobble_scan
 puls u,x,dp,cc,pc

/* Scan the CoCo keyboard without waiting for another video field. */
tiny_wobble_scan:
 pshs dp,x,u
 lda #$ff
 tfr a,dp
 ldb #$fe
 ldu #tiny_wobble_keymap
tiny_wobble_scan_row:
 stb <$02
 lda <$00
 coma
 anda #$7f
 bne tiny_wobble_scan_column
 leau 7,u
 orcc #1
 rolb
 cmpb #$ff
 bne tiny_wobble_scan_row
 clra
 bra .Ltiny_wobble_scan_finish
tiny_wobble_scan_column:
 lsra
 bcs tiny_wobble_scan_found
 leau 1,u
 bra tiny_wobble_scan_column
tiny_wobble_scan_found:
 lda ,u
.Ltiny_wobble_scan_finish:
 ldb #$ff
 stb <$02
 tfr a,b
tiny_wobble_scan_done:
 puls u,x,dp,pc

.section .rodata.tiny_wobble_keymap,"a",@progbits
tiny_wobble_keymap:
 .byte 64,72,80,88,48,56,13
 .byte 65,73,81,89,49,57,12
 .byte 66,74,82,90,50,58,3
 .byte 67,75,83,94,51,59,0
 .byte 68,76,84,10,52,44,0
 .byte 69,77,85,8,53,45,0
 .byte 70,78,86,9,54,46,0
 .byte 71,79,87,32,55,47,0

.section .bss.tiny_wobble,"aw",@nobits
tiny_wobble_delay: .space 1
tiny_wobble_saved_ca: .space 1
tiny_wobble_saved_cb: .space 1
tiny_wobble_saved_pia: .space 1
tiny_wobble_pending_frame: .space 1
