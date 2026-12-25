/* Full-frame NTSC Wobblemode cover and user-supplied tracker/PCM playback.
 * Runs only before game startup,
 * overlaying the framebuffer RAM. HS IRQ edges wake SYNC with IRQ masked. */
.section .text,"ax",@progbits
.globl brickstorm_opening,brickstorm_opening_fsync,brickstorm_opening_field
.globl brickstorm_opening_delay,brickstorm_opening_audio
.globl brickstorm_opening_phase,brickstorm_opening_step,brickstorm_opening_remaining
.globl brickstorm_opening_voices,brickstorm_opening_handoff
.globl brickstorm_opening_score,brickstorm_opening_cursor,brickstorm_opening_update
.globl pcm_cutoff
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
 /* Save and configure the shared DAC; the foreground mixer sums three tone parts to mono, with priority PCM. */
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
 ldx #59
 stx first_edges
 ldx #144
 stx second_edges
 ldy #pcm_silence
 sty pcm_loop
 sty pcm_cutoff
 leax 1,y
 stx pcm_end
 ldx #brickstorm_opening_score
 stx brickstorm_opening_cursor
 lda #1
 sta brickstorm_opening_remaining
 ldx #brickstorm_opening_voices
 ldb #15
 clra
reset_voices:
 sta ,x+
 decb
 bne reset_voices
 tst <$02
brickstorm_opening_fsync:
 tst <$03
 bpl brickstorm_opening_fsync
 tst <$02
 sta <$c4
 lda sg
 sta <$22
 /* The update always consumes nine HS edges, including rests/end. */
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
 eora #(59^62)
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
 /* Keep a separate black SG4 page visible while BASIC EXEC and the
  * Rust initialization run. Game framebuffer clears never touch this page. */
 ldx #$4a00
 lda #$80
handoff_black:
 sta ,x+
 cmpx #$4c00
 bne handoff_black
 lda sg
 sta <$22
 clr <$c0
 clr <$c2
 clr <$c4
 sta <$c7
 clr <$c8
 sta <$cb
 clr <$cc
 clr <$ce
 sta <$d1
 clr <$d2
 puls d
 stb <$02
 puls d
 sta <$01
 stb <$03
brickstorm_opening_handoff:
 puls u,y,x,dp,cc,pc
/* Sum three signed AY tone amplitudes into one mono sample.
 * All phases keep advancing when active PCM takes over the output.
 * PCM has its own cursor and loop/end, including a one-byte silent tail.
 * The bounded mixer always reaches the fifth HS edge before continuing. */
edges:
 tst <$00
 sync
.irp voice,0,5,10
 ldd brickstorm_opening_voices+\voice
 addd brickstorm_opening_voices+\voice+2
 std brickstorm_opening_voices+\voice
 asla
 lda brickstorm_opening_voices+\voice+4
 bcc positive_\voice
 nega
positive_\voice:
 .if \voice != 0
 adda tone_mono
 .endif
 sta tone_mono
.endr
 cmpy pcm_end
 blo pcm_ready
 ldy pcm_loop
pcm_ready:
 cmpy pcm_cutoff
 bhs tone_only
 lda ,y+
 bra sample_ready
tone_only:
 lda tone_mono
 nop
sample_ready:
 /* Match the original DAC store window so SYNC catches the same HS. */
 .rept 9
 nop
 .endr
 asra
 adda #32
 lsla
 lsla
 ora dac_low
brickstorm_opening_audio:
 sta <$20
 .rept 2
 nop
 .endr
 tst <$00
 sync
 leax -5,x
 cmpx #4
 bhi edges
 cmpx #0
 beq edges_done
short_tail:
 tst <$00
 sync
 leax -1,x
 bne short_tail
edges_done:
 rts

/* Packed commands: duration in the high nibble (15 adds a duration byte),
 * changed-channel mask in the low nibble, then biased dictionary IDs and an
 * optional PCM ID. Every decode path occupies the same eight-HS slot. */
brickstorm_opening_update:
 dec brickstorm_opening_remaining
 beq load_row
 lda brickstorm_opening_remaining
 cmpa #1
 bne normal_hold
 ldx brickstorm_opening_cursor
 tst ,x
 bne normal_hold
 /* The final row is a silent rest. Reset oscillator phases in its
  * last field so the restart does not overrun the raster decode slot. */
 ldd #0
.irp voice,0,5,10
 std brickstorm_opening_voices+\voice
.endr
 ldb #67
 bra update_hold
normal_hold:
 ldb #75
update_hold:
 decb
 bne update_hold
 rts
load_row:
 ldx brickstorm_opening_cursor
 ldb ,x+
 bne decode_row
 /* The terminal rest has zero steps and amplitudes. Its final
  * field already reset phases, so here only the PCM cursor needs reset. */
 ldy #pcm_silence
 sty pcm_loop
 sty pcm_cutoff
 leax 1,y
 stx pcm_end
 ldx #brickstorm_opening_score
 ldb ,x+
decode_row:
 stb row_mask
 lsrb
 lsrb
 lsrb
 lsrb
 cmpb #15
 blo short_duration
 ldb ,x+
short_duration:
 stb brickstorm_opening_remaining
.irp voice,0,5,10
 lda row_mask
 .if \voice == 0
 bita #1
 .elseif \voice == 5
 bita #2
 .else
 bita #4
 .endif
 beq skip_voice_\voice
 ldb ,x+
 ldu #voice_table+128
 lda b,u
 sta brickstorm_opening_voices+\voice+2
 ldu #voice_table+BRICKSTORM_VOICE_COUNT+128
 lda b,u
 sta brickstorm_opening_voices+\voice+3
 ldu #voice_table+2*BRICKSTORM_VOICE_COUNT+128
 lda b,u
 sta brickstorm_opening_voices+\voice+4
 bra voice_done_\voice
skip_voice_\voice:
 ldb #8
voice_hold_\voice:
 decb
 bne voice_hold_\voice
 .rept 3
 nop
 .endr
voice_done_\voice:
.endr
 lda row_mask
 bita #8
 beq pcm_continue
 ldb ,x+
 stx brickstorm_opening_cursor
 clra
 lslb
 rola
 ldu #percussion_table
 ldd d,u
 addd #pcm_data
 tfr d,y
 ldd ,y++
 leau 2,y
 leau d,u
 stu pcm_end
 ldd ,y++
 leax d,y
 stx pcm_loop
 /* A loop on the final zero byte is a one-shot envelope. End
  * priority before that byte. A cymbal loop holds until note-off. */
 leau 1,x
 cmpu pcm_end
 beq pcm_cutoff_ready
 ldx pcm_end
pcm_cutoff_ready:
 stx pcm_cutoff
 ldb #8
pcm_attack_hold:
 decb
 bne pcm_attack_hold
 rts
pcm_continue:
 stx brickstorm_opening_cursor
 ldb #29
pcm_hold:
 decb
 bne pcm_hold
 rts
sg: .byte 0
held: .byte 0
brickstorm_opening_delay: .byte 0
old_control: .byte 0
old_direction: .byte 0
old_dac: .byte 0
old_gate: .byte 0
dac_low: .byte 0
tone_mono: .byte 0
row_mask: .byte 0
first_edges: .word 59
second_edges: .word 144
brickstorm_opening_voices: .space 15
.set brickstorm_opening_phase,brickstorm_opening_voices
.set brickstorm_opening_step,brickstorm_opening_voices+2
brickstorm_opening_remaining: .byte 1
brickstorm_opening_cursor: .word 0
pcm_loop: .word pcm_silence
pcm_end: .word pcm_silence+1
pcm_cutoff: .word pcm_silence
pcm_silence: .byte 0
voice_table:
 .incbin BRICKSTORM_OPENING_VOICES
percussion_table:
 .incbin BRICKSTORM_OPENING_PERCUSSION_TABLE
pcm_data:
 .incbin BRICKSTORM_OPENING_PCM
/* The score borrows the sprite cache only before the Rust game starts. */
.section .opening_score,"a",@progbits
brickstorm_opening_score:
 .incbin BRICKSTORM_OPENING_MUSIC
