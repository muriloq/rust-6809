/* Full-frame NTSC Wobblemode cover and local MIDI triangle/PCM playback.
 * Runs only before game startup,
 * overlaying the framebuffer RAM. HS IRQ edges wake SYNC with IRQ masked. */
.section .text,"ax",@progbits
.globl brickstorm_opening,brickstorm_opening_fsync,brickstorm_opening_field
.globl brickstorm_opening_delay,brickstorm_opening_audio
.globl brickstorm_opening_phase,brickstorm_opening_step,brickstorm_opening_remaining
.globl brickstorm_opening_score,brickstorm_opening_cursor,brickstorm_opening_update
brickstorm_opening:
 pshs cc,dp,x,y,u
 orcc #$50
 lda #$ff
 tfr a,dp
 lda <$01
 ldb <$03
 pshs d
 lda <$22
 ldb <$02
 pshs d
 anda #7
 ora #8
 sta sg
 /* Save and configure the shared DAC; the foreground mixer has one triangle and one PCM lane. */
 lda <$21
 sta old_control
 ora #4
 sta <$21
 lda <$20
 sta old_dac
 anda #3
 sta dac_low
 lda old_control
 anda #$fb
 sta <$21
 lda <$20
 sta old_direction
 ora #$fc
 sta <$20
 lda old_control
 ora #4
 sta <$21
 lda <$23
 sta old_gate
 anda #$c7
 ora #$38
 sta <$23
 /* The CoCo sound mux uses CA2=CB2=0. */
 lda #$34
 sta <$03
 lda #$35
 sta <$01
 tst <$00
 ldu #$0e00
 lda #$80
black:
 sta ,u+
 cmpu #$0fe0
 bne black
 clr <$c6
 clr <$c8
 clr <$ca
 sta <$cd
 clr <$ce
 clr <$d0
 clr <$d2
 clr <$c0
 sta <$c3
 sta <$c5
 lda sg
 sta <$22
 clr $4c8e
 lda #1
 sta held
 lda #68
 sta brickstorm_opening_delay
 ldx #64
 stx first_edges
 ldx #144
 stx second_edges
 ldy #pcm_silence
 ldu #triangle_wave+128
 ldx #brickstorm_opening_score
 stx brickstorm_opening_cursor
 ldd #1
 std brickstorm_opening_remaining
 ldd #0
 std brickstorm_opening_step
 ldd #$4000
 std brickstorm_opening_phase
 tst <$02
brickstorm_opening_fsync:
 tst <$03
 bpl brickstorm_opening_fsync
 tst <$02
 sta <$c4
 lda sg
 sta <$22
 /* The update always consumes four HS edges, including rests/end. */
 tst <$00
 sync
 lbsr brickstorm_opening_update
 tst <$00
 sync
 ldx first_edges
 lbsr edges
 sta <$c5
brickstorm_opening_field:
 inc $4c8e
 ldx second_edges
 lbsr edges
 ldx #47
 lbsr edges
 lda #$ff
 sta <$02
 nop
 lda <$00
 coma
 anda #3
 bne pressed
 lda #$7f
 sta <$02
 nop
 lda <$00
 coma
 anda #8
 bne pressed
 clr held
 bra next
pressed:
 tst held
 beq done
next:
 lda brickstorm_opening_delay
 eora #(68^71)
 sta brickstorm_opening_delay
 lda first_edges+1
 eora #(64^67)
 sta first_edges+1
 lda second_edges+1
 eora #(144^141)
 sta second_edges+1
 lbra brickstorm_opening_fsync
done:
 /* Restore the DAC latch, data direction, sound gate and control byte. */
 lda old_control
 anda #$fb
 sta <$21
 lda old_direction
 sta <$20
 lda old_control
 ora #4
 sta <$21
 lda old_dac
 sta <$20
 lda old_control
 sta <$21
 lda old_gate
 sta <$23
 /* Restore BASIC text SAM mode and its original video/keyboard controls. */
 clr <$c0
 clr <$c2
 clr <$c4
 clr <$c6
 sta <$c9
 clr <$ca
 clr <$cc
 clr <$ce
 clr <$d0
 clr <$d2
 puls d
 sta <$22
 stb <$02
 puls d
 sta <$01
 stb <$03
 puls u,y,x,dp,cc,pc
/* One mixed DAC sample per three horizontal edges. The bounded mixer
 * fits between the first and third edge; exit leaves time for the SAM write.
 * Short tails finish with one or two unmodified horizontal edges. */
edges:
 tst <$00
 sync
 ldd brickstorm_opening_phase
 addd brickstorm_opening_step
 std brickstorm_opening_phase
 lda a,u
 ldb ,y+
 cmpb #$80
 bne pcm_live
 leay -1,y
 clrb
pcm_live:
 pshs b
 adda ,s+
 lsla
 lsla
 ora dac_low
brickstorm_opening_audio:
 sta <$20
 tst <$00
 sync
 leax -3,x
 cmpx #2
 bhi edges
 beq two_edges
 cmpx #1
 beq one_edge
 rts
two_edges:
 tst <$00
 sync
one_edge:
 tst <$00
 sync
 rts

/* RLE commands contain [field count, phase step, PCM attack offset].
 * Zero attack offset continues the PCM tail; zero duration ends playback.
 * Every path occupies the same three-HS computation slot. */
brickstorm_opening_update:
 ldd brickstorm_opening_remaining
 subd #1
 std brickstorm_opening_remaining
 beq load_note
 ldb #22
update_hold:
 decb
 bne update_hold
 rts
load_note:
 ldx brickstorm_opening_cursor
 ldd ,x++
 beq score_done
 std brickstorm_opening_remaining
 ldd ,x++
 std brickstorm_opening_step
 bne update_live
 ldd #$4000
 std brickstorm_opening_phase
 bra update_pcm
update_live:
 .rept 3
 nop
 .endr
update_pcm:
 ldd ,x++
 stx brickstorm_opening_cursor
 cmpd #0
 beq pcm_continue
 addd #pcm_data
 tfr d,y
 rts
pcm_continue:
 .rept 5
 nop
 .endr
 rts
score_done:
 ldd #$ffff
 std brickstorm_opening_remaining
 ldd #0
 std brickstorm_opening_step
 ldd #$4000
 std brickstorm_opening_phase
 ldy #pcm_silence
 ldb #12
end_hold:
 decb
 bne end_hold
 rts
sg: .byte 0
held: .byte 0
brickstorm_opening_delay: .byte 0
old_control: .byte 0
old_direction: .byte 0
old_dac: .byte 0
old_gate: .byte 0
dac_low: .byte 0
first_edges: .word 64
second_edges: .word 144
brickstorm_opening_phase: .word $4000
brickstorm_opening_step: .word 0
brickstorm_opening_remaining: .word 1
brickstorm_opening_cursor: .word 0
triangle_wave:
 .set phase,128
 .rept 256
 .if (phase & 128)
 .byte 16+((255-(phase & 255)) >> 2)
 .else
 .byte 16+((phase & 127) >> 2)
 .endif
 .set phase,phase+1
 .endr
pcm_silence: .byte $80
pcm_data:
 .incbin BRICKSTORM_OPENING_PCM
brickstorm_opening_score:
 .incbin BRICKSTORM_OPENING_MUSIC
