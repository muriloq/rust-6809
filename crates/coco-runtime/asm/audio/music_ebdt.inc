// SPDX-License-Identifier: GPL-3.0-only
// Adapted from Murilo Saraiva de Queiroz's CoCo EBDT player:
// CoCo/port/musica_irq.inc and musica_player.inc.
// Split the DDS mixer over separate HS pulses without raster IRQs.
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
.set music_length, $283a

.macro music_hs
.Laudio_hs\@:
 lda <$01
 bpl .Laudio_hs\@
 lda <$00
.endm

.globl tiny_music_start
tiny_music_start:
 pshs x,y,u
 lda $ff20
 sta music_dac
 anda #3
 sta music_low
 lda $ff23
 anda #$3f
 sta music_sound
#ifdef TINY_EBDT_FULL
 clr music_pcm_pos
 clr music_copied
 clr music_key
 clr music_faded
 lda music_low
 sta $ff20
 ldd #tiny_ebdt_silencio+128
 std tiny_ebdt_pcm_base+1
#else
 lda #$a5
 sta music_lfsr
#endif
 clr music_noise
 ldd #0
 std tiny_music_phase_a+1
 std tiny_music_phase_b+1
 std tiny_music_phase_c+1
 lda #1
 sta music_on
 // Redirect the ordinary no-copy branch only once the game is playing.
 lda #.Lmusic_dispatch-.Lscene_branch-2
 sta .Lscene_branch+1
 lda #1
 sta music_clock
#ifdef TINY_EBDT_FULL
 lbsr tiny_ebdt_reset
#else
 sta music_length
 ldx #tiny_music_score
 stx music_cursor
#endif
 lbsr tiny_music_frame
 lbsr tiny_music_resume
 puls u,y,x,pc

tiny_music_resume:
 tst music_on
 beq .Lmusic_idle
 lda music_sound
 ora #8
 sta $ff23
#ifdef TINY_EBDT_FULL
 tst music_faded
 beq .Lmusic_idle
 clr music_faded
 lda <$00
 ldb #1
.Lfade_in:
 lbsr .Lfade_step
 incb
 cmpb #9
 blo .Lfade_in
#endif
.Lmusic_idle:
 rts

tiny_music_pause:
 tst music_on
 beq .Lmusic_idle
#ifdef TINY_EBDT_FULL
 lda <$20
 anda #$fc
 sta music_fade_level
 lda #1
 sta music_faded
 lda <$00
 ldb #7
.Lfade_out:
 lbsr .Lfade_step
 decb
 bpl .Lfade_out
#endif
 lda music_sound
 anda #$f7
 sta $ff23
 rts

#ifdef TINY_EBDT_FULL
// Fade the held sample over 32 HS. Keep the DAC control bits and
// leave the score and oscillators untouched during disk service.
.Lfade_step:
 pshs b
 .rept 4
 music_hs
 .endr
 lda music_fade_level
 mul
 .rept 3
 lsra
 rorb
 .endr
 andb #$fc
 orb music_low
.globl tiny_music_fade_write
tiny_music_fade_write:
 stb <$20
 puls b,pc
#endif

.globl tiny_music_stop
tiny_music_stop:
 tst music_on
 beq .Lmusic_idle
 clr music_on
 lda #.Lscene_wait-.Lscene_branch-2
 sta .Lscene_branch+1
 lda music_dac
 sta $ff20
 lda music_sound
 sta $ff23
 rts

// EBDT's 5/6 frame-to-tracker ratio. Each packed row specifies how
// many 50 Hz ticks it lasts before the next three pitch commands.
tiny_music_frame:
 tst music_on
 beq .Lmusic_idle
#ifndef TINY_EBDT_FULL
 tst music_noise
 beq .Lmusic_clock
 dec music_noise
.Lmusic_clock:
#endif
 lda music_clock
 adda #5
 cmpa #6
 blo .Lmusic_update_clock
 suba #6
 sta music_clock
#ifdef TINY_EBDT_FULL
 lbra tiny_ebdt_frame
#else
 dec music_length
 bne .Lmusic_idle
 ldx music_cursor
 cmpx #tiny_music_end
 blo .Lmusic_row
 ldx #tiny_music_score
.Lmusic_row:
 lda ,x+
 sta music_length
 ldy #tiny_music_pitch
 ldb ,x+
 beq .Lmusic_pitch_b
 ldd b,y
 std tiny_music_step_a+1
 bne .Lmusic_pitch_b
 clr tiny_music_phase_a+1
.Lmusic_pitch_b:
 ldb ,x+
 beq .Lmusic_pitch_c
 ldd b,y
 std tiny_music_step_b+1
 bne .Lmusic_pitch_c
 clr tiny_music_phase_b+1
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
 bne .Lmusic_row_done
 clr tiny_music_phase_c+1
.Lmusic_row_done:
 stx music_cursor
 rts
#endif
.Lmusic_update_clock:
 sta music_clock
 rts

// B is the number of HS pulses before the split. Consume four per
// group and return with the remainder, leaving the final lines to
// the original driver. A new sample always lands on the fourth HS.
#ifdef TINY_EBDT_FULL
tiny_music_pre_scene:
 ldy #0
 // Eight groups share the scene loop's stop count of 33.
 ldb #61
 bra .Lmusic_group
#endif
tiny_music_scene:
#ifdef TINY_EBDT_FAST
 lbra tiny_music_fast_scene
#endif
 tst music_on
 beq .Lmusic_end
#ifdef TINY_EBDT_FULL
 cmpb #33
#else
 cmpb #12
#endif
 blo .Lmusic_end
#ifdef TINY_EBDT_FULL
 ldy #1
#endif
.Lmusic_group:
 pshs b
 music_hs
tiny_music_phase_a:
 ldd #0
tiny_music_step_a:
 addd #0
 std tiny_music_phase_a+1
#ifdef TINY_EBDT_FULL
 ldx #tiny_ebdt_triangle+128
 lda a,x
#else
 anda #$80
 lsra
#endif
 sta music_mix

 music_hs
tiny_music_phase_b:
 ldd #0
tiny_music_step_b:
 addd #0
 std tiny_music_phase_b+1
#ifdef TINY_EBDT_FULL
 lda a,x
#else
 anda #$80
 lsra
 lsra
#endif
 adda music_mix
 sta music_mix

 music_hs
tiny_music_phase_c:
 ldd #0
tiny_music_step_c:
 addd #0
 std tiny_music_phase_c+1
#ifdef TINY_EBDT_FULL
 lda a,x
#else
 anda #$80
 lsra
 lsra
 lsra
#endif
 adda music_mix
 sta music_mix

 music_hs
#ifdef TINY_EBDT_FULL
 ldb music_pcm_pos
 cmpb #$ff
 beq .Lpcm_end
 inc music_pcm_pos
.Lpcm_end:
 eorb #$80
tiny_ebdt_pcm_base:
 ldx #tiny_ebdt_silencio+128
 lda b,x
#else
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
#endif
 adda music_mix
 ora music_low
.globl tiny_music_dac_write
tiny_music_dac_write:
 sta <$20
 puls b
 subb #4
#ifdef TINY_EBDT_FULL
 cmpb #33
#else
 cmpb #12
#endif
 bhs .Lmusic_group
#ifdef TINY_EBDT_FULL
 cmpy #1
 bne .Lmusic_end
 lbra tiny_ebdt_prepare_footer
#endif
.Lmusic_end:
 rts

#include "music_score.inc"
#ifdef TINY_EBDT_FULL
#include "music_full.inc"
#endif
