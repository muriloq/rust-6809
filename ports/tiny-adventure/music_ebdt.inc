// SPDX-License-Identifier: GPL-3.0-only
// Adapted from Murilo Saraiva de Queiroz's CoCo EBDT player:
// CoCo/port/musica_irq.inc and musica_player.inc.
// The same immediate DDS operands, square-wave summation and LFSR are
// scheduled on separate HS pulses here, with no asynchronous raster IRQ.
.section .text.tiny_music,"ax",@progbits
.set music_on,     $2830
.set music_clock,  $2831
.set music_cursor, $2832
.set music_mix,    $2834
.set music_dac,    $2835
.set music_sound,  $2836
.set music_noise,  $2837
.set music_lfsr,   $2838
.set music_low,    $2839

.globl tiny_music_start
tiny_music_start:
 lda $ff20
 sta music_dac
 anda #3
 sta music_low
 lda $ff23
 anda #$3f
 sta music_sound
 lda #$a5
 sta music_lfsr
 clr music_noise
 lda #1
 sta music_on
 // Redirect the ordinary no-copy branch only once the game is playing.
 lda #.Lmusic_dispatch-.Lscene_branch-2
 sta .Lscene_branch+1
 lda #67
 sta music_clock
 ldx #tiny_music_score
 stx music_cursor
 lbsr tiny_music_frame
 lbra tiny_music_resume

tiny_music_resume:
 tst music_on
 beq .Lmusic_idle
 lda music_sound
 ora #8
 sta $ff23
.Lmusic_idle:
 rts

tiny_music_pause:
 tst music_on
 beq .Lmusic_idle
 lda music_sound
 anda #$f7
 sta $ff23
 rts

tiny_music_stop:
 tst music_on
 beq .Lmusic_idle
 clr music_on
 lda music_dac
 sta $ff20
 lda music_sound
 sta $ff23
 rts

// EBDT's 5/6 frame-to-tracker ratio. One packed row represents two
// Vortex rows of six ticks each (72 accumulator units).
tiny_music_frame:
 tst music_on
 beq .Lmusic_idle
 tst music_noise
 beq .Lmusic_clock
 dec music_noise
.Lmusic_clock:
 lda music_clock
 adda #5
 cmpa #72
 blo .Lmusic_update_clock
 suba #72
 sta music_clock
 ldx music_cursor
 cmpx #tiny_music_end
 blo .Lmusic_row
 ldx #tiny_music_score
.Lmusic_row:
 ldy #tiny_music_pitch
 ldb ,x+
 beq .Lmusic_pitch_b
 ldd b,y
 std tiny_music_step_a+1
.Lmusic_pitch_b:
 ldb ,x+
 beq .Lmusic_pitch_c
 ldd b,y
 std tiny_music_step_b+1
.Lmusic_pitch_c:
 ldb ,x+
 beq .Lmusic_row_done
 cmpb #$ff
 bne .Lmusic_bass
 lda #4
 sta music_noise
 bra .Lmusic_row_done
.Lmusic_bass:
 ldd b,y
 std tiny_music_step_c+1
.Lmusic_row_done:
 stx music_cursor
 rts
.Lmusic_update_clock:
 sta music_clock
 rts

.macro music_hs
.Laudio_hs\@:
 lda <$01
 bpl .Laudio_hs\@
 lda <$00
.endm

// B is the number of HS pulses before the split. Consume four per
// group and return with the remainder, leaving the final lines to
// the original driver. A new sample always lands on the fourth HS.
tiny_music_scene:
 tst music_on
 beq .Lmusic_end
 cmpb #12
 blo .Lmusic_end
.Lmusic_group:
 pshs b
 music_hs
tiny_music_phase_a:
 ldd #0
tiny_music_step_a:
 addd #0
 std tiny_music_phase_a+1
 anda #$80
 lsra
 sta music_mix

 music_hs
tiny_music_phase_b:
 ldd #0
tiny_music_step_b:
 addd #0
 std tiny_music_phase_b+1
 anda #$80
 lsra
 lsra
 adda music_mix
 sta music_mix

 music_hs
tiny_music_phase_c:
 ldd #0
tiny_music_step_c:
 addd #0
 std tiny_music_phase_c+1
 anda #$80
 lsra
 lsra
 lsra
 adda music_mix
 sta music_mix

 music_hs
 lda music_lfsr
 lsla
 bcc .Lmusic_lfsr
 eora #$1d
.Lmusic_lfsr:
 sta music_lfsr
 ldb music_noise
 beq .Lmusic_no_noise
 anda #8
 bra .Lmusic_mix_out
.Lmusic_no_noise:
 clra
.Lmusic_mix_out:
 adda music_mix
 ora music_low
.globl tiny_music_dac_write
tiny_music_dac_write:
 sta <$20
 puls b
 subb #4
 cmpb #12
 bhs .Lmusic_group
.Lmusic_end:
 rts

#include "music_score.inc"
