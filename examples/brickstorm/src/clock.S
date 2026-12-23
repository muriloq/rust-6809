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
.section .data.brickstorm_clock,"aw",@progbits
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
