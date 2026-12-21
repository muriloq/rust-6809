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
 lda tiny_wobble_pm
 sta .Lprobe_reload_entry+1
 sta .Lprobe_reload_advanced+1
 sta .Lprobe_reload_first+1
 sta .Lprobe_reload_second+1
 sta .Lprobe_reload_middle+1
 sta .Lprobe_reload_last+1
 anda #$17
 sta probe_border_mode
 lda $ff23
 anda #$3f
 sta probe_saved_sound
 lda #1
 sta music_on
 puls x
 bra tiny_music_resume

tiny_music_pause:
 tst music_on
 beq .Lprobe_silent
 lda probe_saved_sound
 anda #$f7
 sta $ff23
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
 lda #\sample
 ora probe_dac_low
 sta $ff20
 tst $ff00
.endm

.macro probe_copy_line sample
 sync
 probe_immediate_dac \sample
 pulu d,dp,x,y
 pshs d,dp,x,y
 leau -14,u
.endm

.macro probe_copy_setup source,dest,sample
 sync
 probe_immediate_dac \sample
 ldu tiny_footer_sources+\source
 leau 217,u
 lds #(\dest+224)
.endm

#include "scanline_tone.inc"

tiny_probe_wait_phase:
 ldx #probe_tone_samples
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
 probe_scroll_copy
 /* This edge also restores the stack and direct page. */
 sync
 probe_immediate_dac probe_restore_sample
 lds probe_saved_stack
 lda #$ff
 tfr a,dp
 ldx #(probe_tone_samples+2*probe_after_copy)
 ldb probe_scene_count
 subb #probe_after_copy
 clr tiny_footer_pending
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
 lbra .Lfooter_done

.section .bss.tiny_wobble_probe,"aw",@nobits
probe_saved_dac: .space 1
probe_saved_sound: .space 1
probe_border_mode: .space 1
probe_dac_low: .space 1
probe_lead_dac: .space 1
probe_scene_count: .space 1
probe_saved_stack: .space 2
