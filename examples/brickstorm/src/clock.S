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
