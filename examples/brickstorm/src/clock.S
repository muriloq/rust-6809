/* Game-local all-RAM IRQ: the CPU has already saved all registers on entry. */
.section .text.brickstorm_clock,"ax",@progbits
.globl brickstorm_clock_start
brickstorm_clock_start:
 tfr cc,a
 sta saved_cc,pc
 orcc #$50
 lda $010c
 sta saved_irq_op,pc
 ldd $010d
 std saved_irq,pc
 lda $ff01
 sta saved_pia0a,pc
 anda #$fe
 sta $ff01
 lda $ff21
 sta saved_pia1a,pc
 anda #$fe
 sta $ff21
 lda $ff23
 sta saved_pia1b,pc
 anda #$fe
 sta $ff23
 lda $ff03
 sta saved_pia0b,pc
 anda #$fc
 ora #$05
 sta $ff03
 lda $ff02
 leax field_irq,pc
 stx $010d
 lda #$7e
 sta $010c
 clra
 clrb
 std brickstorm_fields,pc
 lbsr brickstorm_reset_arm
 andcc #$ef
 rts
field_irq:
 lda $ff03
 bpl field_done
 lda $ff02
 ldd brickstorm_fields,pc
 addd #1
 std brickstorm_fields,pc
field_done:
 rti
.globl brickstorm_clock_stop
brickstorm_clock_stop:
 orcc #$50
 lbsr brickstorm_reset_disarm
 ldd saved_irq,pc
 std $010d
 lda saved_irq_op,pc
 sta $010c
 lda saved_pia0a,pc
 sta $ff01
 lda saved_pia0b,pc
 sta $ff03
 lda saved_pia1a,pc
 sta $ff21
 lda saved_pia1b,pc
 sta $ff23
 lda saved_cc,pc
 tfr a,cc
 rts
.section .data.std_bridge,"aw",@progbits
.globl brickstorm_fields
brickstorm_fields: .word 0
saved_irq: .word 0
saved_irq_op: .byte 0
saved_cc: .byte 0
saved_pia0a: .byte 0
saved_pia0b: .byte 0
saved_pia1a: .byte 0
saved_pia1b: .byte 0
/* Six-bit PCM output; bounded to 48 samples, delay independent of Rust codegen.
 * IRQ remains enabled so the field clock continues during sound. */
.section .text.brickstorm_pcm,"ax",@progbits
.globl brickstorm_pcm_play
brickstorm_pcm_play:
 pshs u
 ldu #48
 lda $ff20
 anda #3
 sta pcm_low,pc
pcm_loop:
 lda ,x+
 lsla
 lsla
 ora pcm_low,pc
 sta $ff20
 ldb #36
pcm_delay:
 decb
 bne pcm_delay
 leau -1,u
 cmpu #0
 bne pcm_loop
 lda #128
 ora pcm_low,pc
 sta $ff20
 puls u,pc
.section .data.brickstorm_pcm,"aw",@progbits
pcm_low: .byte 0

/* Eight-step triangle for the round-start phrase. X points at
 * [sample delay, period count high, period count low]. No synthesis or mixing
 * runs in Rust; IRQ stays enabled and the caller owns the scoped DAC guard.
 * Each period takes 322 + 40 * delay CPU cycles, excluding field IRQs. */
.section .text.brickstorm_round_tone,"ax",@progbits
.globl brickstorm_round_tone
brickstorm_round_tone:
 pshs y,u
 ldb ,x+
 stb round_delay,pc
 ldu ,x
 lda $ff20
 anda #3
 sta pcm_low,pc
round_period:
 leax round_triangle,pc
 ldy #8
round_sample:
 lda ,x+
 ora pcm_low,pc
 sta $ff20
 ldb round_delay,pc
round_wait:
 decb
 bne round_wait
 leay -1,y
 bne round_sample
 leau -1,u
 cmpu #0
 bne round_period
 lda #128
 ora pcm_low,pc
 sta $ff20
 puls y,u,pc
round_triangle:
 .byte 0,64,128,192,252,192,128,64
.section .data.brickstorm_round_tone,"aw",@progbits
round_delay: .byte 0

/* Right joystick threshold ADC. Exclusive Hardware ownership is held by Rust.
 * Save every altered PIA register, mask IRQ for the shared DAC/mux probe,
 * mute the DAC and preserve its data direction and low two output bits.
 * Return X: bit0 left, bit1 right, bit2 fire. Analog movement activates on
 * the first fire press, so an unplugged joystick cannot move keyboard play. */
.section .text.brickstorm_joystick,"ax",@progbits
.globl brickstorm_joystick
brickstorm_joystick:
 pshs cc,y,u
 orcc #$50
 ldy #$ff00
 lda 1,y
 ldb 3,y
 pshs d
 anda #$c7
 ora #$30
 sta 1,y
 tfr b,a
 anda #$c7
 ora #$30
 sta 3,y
 lda 2,y
 pshs a
 lda #$ff
 sta 2,y
 ldx #0
 lda ,y
 bita #1
 bne joy_button_up
 ldx #4
 lda #1
 sta joy_active,pc
joy_button_up:
 tst joy_active,pc
 lbeq joy_restore_mux
 lda $ff23
 pshs a
 anda #$c7
 ora #$30
 sta $ff23
 lda $ff21
 pshs a
 ora #4
 sta $ff21
 lda $ff20
 pshs a
 lda $ff21
 anda #$fb
 sta $ff21
 lda $ff20
 pshs a
 ora #$fc
 sta $ff20
 lda $ff21
 ora #4
 sta $ff21
 lda 1,s
 anda #3
 ora #96
 sta $ff20
 nop
 nop
 nop
 nop
 tst ,y
 bmi joy_not_left
 leax 1,x
 bra joy_adc_done
joy_not_left:
 lda 1,s
 anda #3
 ora #160
 sta $ff20
 nop
 nop
 nop
 nop
 tst ,y
 bpl joy_adc_done
 leax 2,x
joy_adc_done:
 lda $ff21
 anda #$fb
 sta $ff21
 puls a
 sta $ff20
 lda $ff21
 ora #4
 sta $ff21
 puls a
 sta $ff20
 puls a
 sta $ff21
 puls a
 sta $ff23
joy_restore_mux:
 puls a
 sta 2,y
 puls d
 sta 1,y
 stb 3,y
 puls u,y,cc,pc
.section .bss.brickstorm_joystick,"aw",@nobits
joy_active: .space 1

/* These reset entries and saved vectors must remain below $8000: hardware
 * reset re-enables the BASIC ROM before its warm-start callback executes. */
.section .text.std_bridge.brickstorm_reset,"ax",@progbits
.globl brickstorm_reset_arm,brickstorm_reset_disarm
.globl brickstorm_warm_reset,brickstorm_ram_reset
brickstorm_reset_arm:
 lda $0071
 sta reset_flag,pc
 ldd $0072
 std reset_vector,pc
 ldd $fffe
 std reset_ram_vector,pc
 leax brickstorm_warm_reset,pc
 stx $0072
 leax brickstorm_ram_reset,pc
 stx $fffe
 lda #$55
 sta $0071
 rts
brickstorm_reset_disarm:
 ldd reset_ram_vector,pc
 std $fffe
 ldd reset_vector,pc
 std $0072
 lda reset_flag,pc
 sta $0071
 rts
brickstorm_ram_reset:
 orcc #$50
 clr $ffde
 jmp [$fffe]
brickstorm_warm_reset:
 nop                         /* Color BASIC validates this warm-start tag. */
 pshs cc,d
 orcc #$50
 ldd saved_irq,pc
 std $010d
 lda saved_irq_op,pc
 sta $010c
 /* ROM reset has initialized PIAs and the screen. Restore only the RAM
  * vectors, then continue the original Disk BASIC warm-start callback. */
 clr $ffda
 sta $ffdd
 clr $ffd4
 clr $ffdf
 lbsr brickstorm_reset_disarm
 clr $ffde
 puls d,cc
 jmp [$0072]
.section .data.std_bridge,"aw",@progbits
reset_flag: .byte 0
reset_vector: .word 0
reset_ram_vector: .word 0

/* Game-local scoped DAC setup. Hardware ownership excludes concurrent PIA
 * users, and the field IRQ only reads PIA0B. Preserve all controls, DDR and
 * DAC latch exactly as the runtime guard; mask IRQ/FIRQ only while switching.
 */
.section .text.brickstorm_audio_guard,"ax",@progbits
.globl brickstorm_audio_start
brickstorm_audio_start:
 pshs cc,d
 orcc #$50
 lda $ff01
 sta audio_saved,pc
 lda $ff03
 sta audio_saved+1,pc
 lda $ff23
 sta audio_saved+2,pc
 lda $ff21
 sta audio_saved+3,pc
 ora #4
 sta $ff21
 ldb $ff20
 stb audio_saved+4,pc
 anda #$fb
 sta $ff21
 ldb $ff20
 stb audio_saved+5,pc
 orb #$fc
 stb $ff20
 ora #4
 sta $ff21
 lda audio_saved,pc
 anda #$c7
 ora #$30
 sta $ff01
 lda audio_saved+1,pc
 anda #$c7
 ora #$30
 sta $ff03
 lda audio_saved+2,pc
 anda #$c7
 ora #$38
 sta $ff23
 puls cc,d,pc
.globl brickstorm_audio_stop
brickstorm_audio_stop:
 pshs cc,d
 orcc #$50
 lda audio_saved+3,pc
 anda #$fb
 sta $ff21
 ldb audio_saved+5,pc
 stb $ff20
 ora #4
 sta $ff21
 ldb audio_saved+4,pc
 stb $ff20
 lda audio_saved+3,pc
 anda #$3f
 sta $ff21
 lda $ff01
 anda #7
 ldb audio_saved,pc
 andb #$38
 stb audio_bits,pc
 ora audio_bits,pc
 sta $ff01
 lda $ff03
 anda #7
 ldb audio_saved+1,pc
 andb #$38
 stb audio_bits,pc
 ora audio_bits,pc
 sta $ff03
 lda $ff23
 anda #7
 ldb audio_saved+2,pc
 andb #$38
 stb audio_bits,pc
 ora audio_bits,pc
 sta $ff23
 puls cc,d,pc
.section .data.brickstorm_audio_guard,"aw",@progbits
audio_saved: .space 6
audio_bits: .byte 0

/* Atomic 16-bit snapshot: preserve the caller's interrupt mask exactly.
 * The IRQ increments the same word and never calls this entry point.
 */
.section .text.brickstorm_field_count,"ax",@progbits
.globl brickstorm_field_count
brickstorm_field_count:
 pshs cc
 orcc #$50
 ldx brickstorm_fields,pc
 puls cc,pc

/* SG24 glyph, with left/right clipping and one or two writes per source row.
 * Packet: destination, 3-bit glyph rows, ink, flags (phase=4, clip=1/2), lines. */
.section .text.brickstorm_text_pair,"ax",@progbits
.globl brickstorm_text_pair
brickstorm_text_pair:
        pshs y,u
        ldy ,x
        ldu 2,x
        ldd 4,x
        pshs d
        lda 6,x
        pshs a
.Ltext_row:
        ldb ,u+
        lda 2,s
        bita #4
        beq .Ltext_even
        addb #8
.Ltext_even:
        leax .Ltext_masks,pcr
        aslb
        ldd b,x
        pshs d
        ldb 4,s
        bitb #1
        bne .Ltext_second
        tsta
        beq .Ltext_second
        ora 3,s
        ldb ,y
        andb #15
        pshs a
        orb ,s+
        stb ,y
        ldb 2,s
        cmpb #1
        beq .Ltext_second
        ldb 32,y
        andb #15
        pshs a
        orb ,s+
        stb 32,y
.Ltext_second:
        lda 4,s
        bita #2
        bne .Ltext_next
        lda 1,s
        beq .Ltext_next
        ora 3,s
        ldb 1,y
        andb #15
        pshs a
        orb ,s+
        stb 1,y
        ldb 2,s
        cmpb #1
        beq .Ltext_next
        ldb 33,y
        andb #15
        pshs a
        orb ,s+
        stb 33,y
.Ltext_next:
        leas 2,s
        leay 64,y
        lda ,s
        suba #2
        sta ,s
        bgt .Ltext_row
        leas 3,s
        puls y,u,pc
.Ltext_masks:
        .byte 0,0,0,10,5,0,5,10,10,0,10,10,15,0,15,10
        .byte 0,0,0,5,0,10,0,15,5,0,5,5,5,10,5,15

/* Ten 32-byte-stride rows. The caller checks the complete footprint. */
.section .text.brickstorm_ball_clear,"ax",@progbits
.globl brickstorm_ball_clear
brickstorm_ball_clear:
        lda 2,x
        ldx ,x
        cmpa #3
        beq .Lball_clear_three
        ldd #$8080
        .irp offset,0,32,64,96,128,160,192,224,256,288
        std \offset,x
        .endr
        rts
.Lball_clear_three:
        ldd #$8080
        .irp offset,0,32,64,96,128,160,192,224,256,288
        std \offset,x
        sta \offset+2,x
        .endr
        rts

/* Packet: destination, shift flag. The rounded caps retain the established
 * whole-pair attributes and selectively preserve the exterior occupancy. */
.section .text.brickstorm_ball_draw,"ax",@progbits
.globl brickstorm_ball_draw
brickstorm_ball_draw:
        lda 2,x
        ldx ,x
        tsta
        bne .Lball_shift
        ldd #$c5ca
        std ,x
        std 288,x
        ldd #$cfcf
        std 32,x
        std 64,x
        std 96,x
        std 128,x
        std 160,x
        std 192,x
        std 224,x
        std 256,x
        rts
.Lball_shift:
        bsr .Lball_cap
        ldb #8
.Lball_body:
        leax 32,x
        lda ,x
        anda #10
        ora #$c5
        sta ,x
        lda #$cf
        sta 1,x
        lda 2,x
        anda #5
        ora #$ca
        sta 2,x
        decb
        bne .Lball_body
        leax 32,x
.Lball_cap:
        lda ,x
        anda #10
        ora #$c0
        sta ,x
        lda #$cf
        sta 1,x
        lda 2,x
        anda #5
        ora #$c0
        sta 2,x
        rts

/* Find and acknowledge the first changed brick in the remaining prefix.
 * Packet: old codes, repr(C) Brick pairs, bonuses, remaining count (byte).
 * B returns zero on a full match or the remaining count at the change. */
.section .text.brickstorm_changed_brick,"ax",@progbits
.globl brickstorm_changed_brick
brickstorm_changed_brick:
        pshs y,u
        ldu 2,x
        ldy 4,x
        ldb 6,x
        ldx ,x
.Lbrick_poll:
        lda ,u+
        lsla
        lsla
        lsla
        lsla
        ora ,u+
        tst ,y+
        beq .Lbrick_compare
        ora #128
.Lbrick_compare:
        cmpa ,x+
        bne .Lbrick_change
        decb
        bne .Lbrick_poll
        puls y,u,pc
.Lbrick_change:
        sta -1,x
        puls y,u,pc

/* SG24 paddle packet: destination, six cap mask/ink pairs per row, four center
 * fill rows, signed first byte column, center width, row stride remainder.
 * X may point left/right of the visible row but only clipped columns write.
 * Stack: row-pattern pointer, center table, column/count, stride, work count. */
.section .text.brickstorm_long_paddle,"ax",@progbits
.globl brickstorm_long_paddle
brickstorm_long_paddle:
        pshs y,u
        leas -8,s
        ldy #.Lpaddle_pattern
        sty ,s
        ldu 2,x
        ldd 4,x
        std 2,s
        ldd 6,x
        std 4,s
        lda 8,x
        sta 6,s
        ldx ,x
.Lpaddle_row:
        lda 4,s
        ldb #3
        bsr .Lpaddle_cap
        ldb 5,s
        beq .Lpaddle_right
        ldy ,s
        ldb ,y
        ldy 2,s
        leay b,y
        ldb 5,s
.Lpaddle_center:
        cmpa #32
        bhs .Lpaddle_center_skip
        pshs a
        lda ,y
        sta ,x
        puls a
.Lpaddle_center_skip:
        leay 1,y
        leax 1,x
        inca
        decb
        bne .Lpaddle_center
.Lpaddle_right:
        ldb #3
        bsr .Lpaddle_cap
        ldb 6,s
        leax b,x
        ldy ,s
        leay 1,y
        sty ,s
        cmpy #.Lpaddle_pattern_end
        blo .Lpaddle_row
        leas 8,s
        puls y,u,pc
/* A is the clipped column, B the byte count. U advances through cap tokens. */
.Lpaddle_cap:
        pshs a
        stb 10,s
.Lpaddle_cap_byte:
        lda ,s
        cmpa #32
        bhs .Lpaddle_cap_clipped
        ldd ,u++
        beq .Lpaddle_cap_next
        tsta
        beq .Lpaddle_cap_opaque
        anda ,x
        pshs b
        ora ,s+
        sta ,x
        bra .Lpaddle_cap_next
.Lpaddle_cap_opaque:
        stb ,x
        bra .Lpaddle_cap_next
.Lpaddle_cap_clipped:
        leau 2,u
.Lpaddle_cap_next:
        leax 1,x
        inc ,s
        dec 10,s
        bne .Lpaddle_cap_byte
        puls a,pc
.Lpaddle_pattern:
        .byte 0,5,5,5,10,15,10,15,10,15,10,0,0
.Lpaddle_pattern_end:
/* Clear 1..30 bytes per row. Dispatch once per row into a suffix of
 * 15 two-byte STD opcodes. The odd byte uses the same end pointer. */
.section .text.brickstorm_blank_words,"ax",@progbits
.globl brickstorm_blank_words
brickstorm_blank_words:
        pshs y,u
        ldu 4,x
        ldb 3,x
        ldx ,x
        tfr b,a
        anda #1
        pshs a
        andb #$fe
        negb
        leay .Lblank_words_end,pcr
        leay b,y
        pshs y
        ldd #$8080
.Lblank_words_row:
        tfr x,y
        jmp [,s]
        .rept 15
        std ,y++
        .endr
.Lblank_words_end:
        tst 2,s
        beq .Lblank_words_next
        sta ,y
.Lblank_words_next:
        leax 32,x
        leau -1,u
        cmpu #0
        bne .Lblank_words_row
        leas 3,s
        puls y,u,pc
