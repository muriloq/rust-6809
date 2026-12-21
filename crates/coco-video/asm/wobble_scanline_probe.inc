/* Experimental premixed tone. Keep the ordinary Goblin player selectable.
 * The sample table holds one prepared DAC byte per horizontal edge and uses
 * two bytes per entry so the footer load fits its existing 13-cycle slot.
 */
.set music_on, $2830
.section .text.std_bridge,"ax",@progbits

.globl tiny_music_start
tiny_music_start:
 pshs x
 lda $ff20
 sta probe_saved_dac
 anda #3
 sta probe_dac_low
#ifndef TINY_SCANLINE_MUSIC
 ora #probe_lead_sample
 sta probe_lead_dac
 ldx #probe_tone_samples
.Lprobe_prepare:
 lda ,x
 anda #$fc
 ora probe_dac_low
 sta ,x++
 cmpx #probe_tone_end
 bne .Lprobe_prepare
#endif
 lda tiny_wobble_pm
 sta .Lprobe_reload_entry+1
 sta .Lprobe_reload_advanced+1
 sta .Lprobe_reload_first+1
 sta .Lprobe_reload_second+1
 sta .Lprobe_reload_middle+1
 sta .Lprobe_reload_last+1
 anda #$17
 sta probe_border_mode
#ifdef TINY_SCANLINE_MUSIC
 clr probe_phrase_ready
 lda probe_dac_low
 ora #124
 sta probe_lead_dac
#endif
 lda $ff23
 anda #$3f
 sta probe_saved_sound
 lda #1
 sta music_on
 puls x
#ifdef TINY_SCANLINE_MUSIC
 /* The game holds the title before loading its first scene. Prepare the
  * resident music tables on that native LOADING screen. */
 rts
#else
 bra tiny_music_resume
#endif

tiny_music_pause:
 tst music_on
 beq .Lprobe_silent
 lda probe_saved_sound
 anda #$f7
 sta $ff23
#ifdef TINY_SCANLINE_MUSIC
 tst probe_phrase_ready
 bne .Lprobe_silent
 ldx #probe_tone_samples
.Lprobe_prepare_phrase:
 lda ,x
 anda #$fc
 ora probe_dac_low
 sta ,x++
 cmpx #probe_tone_end
 bne .Lprobe_prepare_phrase
 lbsr probe_phrase_reset
 inc probe_phrase_ready
#endif
.Lprobe_silent:
 rts
tiny_music_resume:
 tst music_on
 beq .Lprobe_silent
 lda probe_saved_sound
 ora #8
 sta $ff23
 rts
.globl tiny_music_stop
tiny_music_stop:
 tst music_on
 beq .Lprobe_silent
 clr music_on
 lda probe_saved_dac
 sta $ff20
 lda probe_saved_sound
 sta $ff23
 rts

/* DP can contain a pixel byte during the stack copy. Never access the PIA
 * through DP while copying. S points into the hidden footer only during a
 * row copy. IRQ/FIRQ are masked and the loop does not make subroutine calls.
 */
.macro probe_immediate_dac sample
#ifdef TINY_SCANLINE_MUSIC
 ldx probe_phrase_scroll
 lda \sample-128,x
 sta $ff20
 ldb $ff00
#else
 lda #\sample
 ora probe_dac_low
 sta $ff20
 tst $ff00
#endif
.endm

.macro probe_copy_line sample,last=0
 sync
 probe_immediate_dac \sample
 pulu d,dp,x,y
 pshs d,dp,x,y
 .if \last == 0
 leau -14,u
 .endif
.endm

.macro probe_copy_setup source,dest,sample
 sync
 probe_immediate_dac \sample
 ldu tiny_footer_sources+\source
 leau 217,u
 lds #(\dest+224)
.endm

#ifdef TINY_SCANLINE_MUSIC
#include "scanline_phrase.inc"

/* One record per held chord: number of video fields and a PCM pointer.
 * The call from the quiet part of the field preserves the keyboard result.
 */
probe_phrase_reset:
 ldx #probe_phrase_sequence
 bra .Lprobe_phrase_record
probe_phrase_next_field:
 dec probe_phrase_left
 bne .Lprobe_phrase_return
 ldx probe_phrase_cursor
 tst ,x
 beq probe_phrase_reset
.Lprobe_phrase_record:
 lda ,x+
 sta probe_phrase_left
 ldd ,x++
 stx probe_phrase_cursor
 std probe_phrase_current
 tfr d,x
 leax 128,x
 stx probe_phrase_scroll
 leax 2*probe_after_copy-128,x
 stx probe_phrase_after_copy
.Lprobe_phrase_return:
 rts
#else
#include "scanline_tone.inc"
#endif

tiny_probe_wait_phase:
#ifdef TINY_SCANLINE_MUSIC
 ldx probe_phrase_current
#else
 ldx #probe_tone_samples
#endif
 ldy #49
 ldb tiny_wobble_delay
 decb
.Lprobe_wait_hs:
 tst <$00
 sync
 decb
 bne .Lprobe_wait_hs
 lda tiny_wobble_delay
 eora #1
 sta tiny_wobble_delay
 ldb #142
.globl tiny_probe_scene
tiny_probe_scene:
 bita #1
 bne .Lprobe_advanced_align
 decb
 /* This phase reaches the SAM switch one line later. Use the last
  * byte of the preceding period at the start of that edge. Padding
  * keeps the SAM write at cycle 21 in either phase. */
 lda probe_lead_dac
 tst <$00
 sync
 sta <$20
 .rept 5
 nop
 .endr
 orcc #0
 sta <$c5
 bra .Lprobe_start_scene
.Lprobe_advanced_align:
 tst <$00
 sync
 .rept 7
 nop
 .endr
 orcc #0
 sta <$c5
.Lprobe_start_scene:
 lda <$00
 tst tiny_footer_pending
 lbeq .Lprobe_scene_loop
 stb probe_scene_count
 sts probe_saved_stack
 sync
 lda ,x++
 sta <$20
 tst <$00
#ifdef TINY_SCANLINE_MUSIC
 clr tiny_footer_pending
#endif
 probe_scroll_copy
 /* This edge also restores the stack and direct page. */
 sync
 probe_immediate_dac probe_restore_sample
 lds probe_saved_stack
 lda #$ff
 tfr a,dp
#ifdef TINY_SCANLINE_MUSIC
 ldx probe_phrase_after_copy
#else
 ldx #(probe_tone_samples+2*probe_after_copy)
#endif
 ldb probe_scene_count
 subb #probe_after_copy
#ifndef TINY_SCANLINE_MUSIC
 clr tiny_footer_pending
#endif
 ldy #49
.Lprobe_scene_loop:
 sync
 lda ,x++
.globl tiny_probe_scene_write
tiny_probe_scene_write:
 sta <$20
 tst <$00
 decb
 bne .Lprobe_scene_loop

/* The mode-switch timings are the existing PCM footer timings, with the
 * load, DAC write and immediate VDG-mode reload occupying the same slots. */
.macro probe_footer_dac reload
 lda ,x++
 sta <$20
\reload:
 lda #$f0
.endm

 ldb probe_border_mode
 lda tiny_wobble_delay
 lsra
 bcs .Lprobe_footer_advanced
 sync
 tst <$00
 .rept 4
 nop
 .endr
 probe_footer_dac .Lprobe_reload_entry
 .rept 3
 nop
 .endr
 orcc #0
 stb <$22
 bra .Lprobe_footer_loop

.Lprobe_footer_advanced:
 sync
 tst <$00
 .rept 4
 nop
 .endr
 probe_footer_dac .Lprobe_reload_advanced
 .rept 3
 nop
 .endr
 orcc #0
 stb <$22
 sync
 sta <$c4
 nop
 nop
 sta <$22
 tst <$00
 leay -1,y
 orcc #0
 probe_footer_dac .Lprobe_reload_first
 stb <$22
 sync
 sta <$c5
 nop
 nop
 sta <$22
 tst <$00
 leay -1,y
 orcc #0
 probe_footer_dac .Lprobe_reload_second
 stb <$22

.Lprobe_footer_loop:
 sync
 .rept 4
 nop
 .endr
 sta <$22
 tst <$00
 leay -1,y
 beq .Lprobe_footer_last
 probe_footer_dac .Lprobe_reload_middle
 stb <$22
 bra .Lprobe_footer_loop
.Lprobe_footer_last:
 probe_footer_dac .Lprobe_reload_last
 stb <$22
#ifdef TINY_SCANLINE_MUSIC
 lda -2,x
 sta probe_lead_dac
#endif
 lbra .Lfooter_done

.section .bss.tiny_wobble_probe,"aw",@nobits
probe_saved_dac: .space 1
probe_saved_sound: .space 1
probe_border_mode: .space 1
probe_dac_low: .space 1
probe_lead_dac: .space 1
probe_scene_count: .space 1
probe_saved_stack: .space 2
#ifdef TINY_SCANLINE_MUSIC
probe_phrase_ready: .space 1
probe_phrase_left: .space 1
probe_phrase_cursor: .space 2
.globl probe_phrase_current
probe_phrase_current: .space 2
probe_phrase_scroll: .space 2
probe_phrase_after_copy: .space 2
#endif
