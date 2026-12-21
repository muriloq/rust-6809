// Each voice has a resident stream and a 256-byte history ring.
// Cursor:u16, run:u8, token:u8, write index:u8, copy index:u8.
.set music_frames, $283b
.set music_pcm_pos, $283d
.set music_copied, $283e
.set music_gap,    $283f

.macro advance_phase phase,step
 lda \step+2
 ldb music_gap
 mul
 tfr d,x
 lda \step+1
 ldb music_gap
 mul
 tfr b,a
 clrb
 leax d,x
 tfr x,d
 addd \phase+1
 std \phase+1
.endm

// Eight samples before the scene, two slots at the SAM split,
// 28 scene samples, 20 slots through the last footer sample and
// one more sample in idle blanking. A supplies the remaining
// slot count before rounding for the field parity.
// A scroll field has eight early samples, one skipped slot, four
// spaced copy samples (eight slots each).
tiny_ebdt_skip:
 tst music_on
 beq .Lebdt_skip_done
 ldb tiny_wobble_delay
 lsrb
 adca #0
 tst music_copied
 beq .Lebdt_gap_ready
 clr music_copied
 adda #18
.Lebdt_gap_ready:
 sta music_gap
 advance_phase tiny_music_phase_a,tiny_music_step_a
 advance_phase tiny_music_phase_b,tiny_music_step_b
 advance_phase tiny_music_phase_c,tiny_music_step_c
 lda music_pcm_pos
 adda music_gap
 bcc .Lebdt_pcm_advanced
 lda #$ff
.Lebdt_pcm_advanced:
 sta music_pcm_pos
.Lebdt_skip_done:
 rts

.macro advance_hs phase,step,power
 music_hs
 ldd \step+1
 .rept \power
 lslb
 rola
 .endr
 addd \phase+1
 std \phase+1
.endm

// Advance the two inaudible sample slots between the early mixer
// and the next scene sample, using three HS before the SAM switch.
tiny_ebdt_between_windows:
 tst music_copied
 bne .Lebdt_scroll_bridge
 advance_hs tiny_music_phase_a,tiny_music_step_a,1
 advance_hs tiny_music_phase_b,tiny_music_step_b,1
 advance_hs tiny_music_phase_c,tiny_music_step_c,1
 lda music_pcm_pos
 adda #2
 bra .Lebdt_early_pcm_clip
.Lebdt_scroll_bridge:
 advance_hs tiny_music_phase_a,tiny_music_step_a,0
 advance_hs tiny_music_phase_b,tiny_music_step_b,0
 advance_hs tiny_music_phase_c,tiny_music_step_c,0
 lda music_pcm_pos
 adda #1
.Lebdt_early_pcm_clip:
 bcc .Lebdt_early_pcm_ready
 lda #$ff
.Lebdt_early_pcm_ready:
 sta music_pcm_pos
 rts

.macro footer_voice phase,step,immediate
 ldd \phase+1
 .if \immediate
\step:
 addd #0
 .else
 addd \step
 .endif
 std \phase+1
 lda a,x
.endm

.macro footer_sample step_a,step_b,step_c,immediate=0,direct=0
 footer_voice tiny_music_phase_a,\step_a,\immediate
 .if \direct
 sta <$34
 .else
 sta music_mix
 .endif
 footer_voice tiny_music_phase_b,\step_b,\immediate
 .if \direct
 adda <$34
 sta <$34
 .else
 adda music_mix
 sta music_mix
 .endif
 footer_voice tiny_music_phase_c,\step_c,\immediate
 .if \direct
 adda <$34
 .else
 adda music_mix
 .endif
 adda ,y+
 .if \direct
 ora <$39
 .else
 ora music_low
 .endif
 sta ,u+
.endm

// Anchor on the first HS after the scene DAC write. Buffer twelve
// footer samples and one blanking sample in a fixed-cycle block.
// Acknowledge the pending HS before returning to the raster. The 6809
// clocks 57 cycles per HS. The mix loop never branches on sample data.
// The first playback point is nine sample periods after the scene
// DAC write. The footer then emits samples every four HS.
tiny_ebdt_prepare_footer:
 pshs b,dp
 music_hs
 lda #$28
 tfr a,dp
 ldx #tiny_ebdt_triangle+128
 ldu #tiny_ebdt_footer
 ldy tiny_ebdt_pcm_base+1
 leay -128,y
 clra
 ldb music_pcm_pos
#ifdef TINY_EBDT_FAST
 addd #9
#else
 addd #8
#endif
 leay d,y
 footer_sample footer_first_a,footer_first_b,footer_first_c,0,1
.Lebdt_footer_next:
 footer_sample buffer_step_a,buffer_step_b,buffer_step_c,1,1
 cmpu #tiny_ebdt_footer+13
 bne .Lebdt_footer_next
 lda music_pcm_pos
#ifdef TINY_EBDT_FAST
 adda #22
#else
 adda #21
#endif
 bcc .Lebdt_footer_cursor
 lda #$ff
.Lebdt_footer_cursor:
 sta music_pcm_pos
tiny_ebdt_footer_buffered:
 lda $ff00
 puls b,dp
 subb #26
#ifdef TINY_EBDT_FAST
 // The three-HS loop hands off on different edges in the two fields.
 lda tiny_wobble_delay
 bita #1
 bne .Lfooter_clock_ready
 decb
.Lfooter_clock_ready:
#endif
 rts

.macro footer_first_step destination,scroll
 pshs d
 .rept 3
 lslb
 rola
 .endr
 std \scroll
 addd ,s
#ifdef TINY_EBDT_FAST
 addd ,s
#endif
 std \destination
 puls d
.endm

#ifdef TINY_EBDT_FAST
// Thirty-six samples in 108 HS. The decoder supplies a 3/4 phase
// increment for this window. The PCM source is read three times per
// four writes, so its normal-speed cursor stays in the same units.
tiny_music_fast_scene:
 pshs b
 ldx #tiny_ebdt_triangle+128
 ldu tiny_ebdt_pcm_base+1
 leau -128,u
 clra
 ldb music_pcm_pos
 leau d,u
 ldy #36
.Lfast_next:
 music_hs
 ldd tiny_music_phase_a+1
fast_step_a:
 addd #0
 std tiny_music_phase_a+1
 lda a,x
 adda ,u
 sta music_mix
 music_hs
 ldd tiny_music_phase_b+1
fast_step_b:
 addd #0
 std tiny_music_phase_b+1
 lda a,x
 adda music_mix
 sta music_mix
 tfr y,d
 bitb #3
 beq .Lfast_pcm_same
 leau 1,u
.Lfast_pcm_same:
 music_hs
 ldd tiny_music_phase_c+1
fast_step_c:
 addd #0
 std tiny_music_phase_c+1
 lda a,x
 adda music_mix
 ora music_low
.globl tiny_music_fast_write
tiny_music_fast_write:
 sta <$20
 leay -1,y
 bne .Lfast_next
 lda music_pcm_pos
 adda #27
 bcc .Lfast_cursor
 lda #$ff
.Lfast_cursor:
 sta music_pcm_pos
 puls b
 subb #108
 lbra tiny_ebdt_prepare_footer
#endif

// Each row starts at an HS edge. Its fixed-cycle copy plus this
// mixer gives enough time to run the next row on the 32nd edge.
tiny_ebdt_scroll_row_audio:
 pshs u
 ldx #tiny_ebdt_triangle+128
 ldu #tiny_ebdt_scroll_output
 ldy tiny_ebdt_pcm_base+1
 leay -128,y
 clra
 ldb music_pcm_pos
 addd #7
 leay d,y
 footer_sample scroll_step_a,scroll_step_b,scroll_step_c
 lda tiny_ebdt_scroll_output
.globl tiny_music_scroll_write
tiny_music_scroll_write:
 sta <$20
 lda music_pcm_pos
 adda #8
 bcc .Lscroll_pcm_ready
 lda #$ff
.Lscroll_pcm_ready:
 sta music_pcm_pos
 lda <$00
 puls u,pc

tiny_music_blank:
 lda tiny_ebdt_footer+12
.globl tiny_music_blank_write
tiny_music_blank_write:
 sta <$20
 rts

tiny_ebdt_reset:
 ldx #tiny_ebdt_state
 ldy #tiny_ebdt_streams
.Lebdt_reset_voice:
 ldd ,y++
 std ,x
 clra
 clrb
 std 2,x
 std 4,x
 leax 6,x
 cmpx #tiny_ebdt_state+24
 bne .Lebdt_reset_voice
 ldd #tiny_ebdt_frame_count
 std music_frames
 rts

// One complete 50 Hz row; called in blanking, outside the HS/DAC loop.
tiny_ebdt_frame:
 ldd music_frames
 bne .Lebdt_next
.globl tiny_ebdt_song_loop
tiny_ebdt_song_loop:
 lbsr tiny_ebdt_reset
 ldd music_frames
.Lebdt_next:
 subd #1
 std music_frames
 ldx #tiny_ebdt_state
 ldu #tiny_ebdt_history
 lbsr tiny_ebdt_byte
 lbsr tiny_ebdt_pitch
 std tiny_music_step_a+1
 std buffer_step_a+1
 footer_first_step footer_first_a,scroll_step_a
#ifdef TINY_EBDT_FAST
 ldd 2,y
 std fast_step_a+1
 ldd ,y
#endif
 cmpd #0
 bne .Lebdt_voice_b
 clr tiny_music_phase_a+1
.Lebdt_voice_b:
 leax 6,x
 leau 256,u
 lbsr tiny_ebdt_byte
 lbsr tiny_ebdt_pitch
 std tiny_music_step_b+1
 std buffer_step_b+1
 footer_first_step footer_first_b,scroll_step_b
#ifdef TINY_EBDT_FAST
 ldd 2,y
 std fast_step_b+1
 ldd ,y
#endif
 cmpd #0
 bne .Lebdt_voice_c
 clr tiny_music_phase_b+1
.Lebdt_voice_c:
 leax 6,x
 leau 256,u
 lbsr tiny_ebdt_byte
 lbsr tiny_ebdt_pitch
 std tiny_music_step_c+1
 std buffer_step_c+1
 footer_first_step footer_first_c,scroll_step_c
#ifdef TINY_EBDT_FAST
 ldd 2,y
 std fast_step_c+1
 ldd ,y
#endif
 cmpd #0
 bne .Lebdt_percussion
 clr tiny_music_phase_c+1
.Lebdt_percussion:
 leax 6,x
 leau 256,u
 lbsr tiny_ebdt_byte
 cmpa music_noise
 beq .Lebdt_percussion_unchanged
 sta music_noise
 asla
 ldx #tiny_ebdt_pcm_tables
 ldd a,x
 std tiny_ebdt_pcm_base+1
 clr music_pcm_pos
// Regression marker for the PCM trigger and release, outside the raster loop.
tiny_ebdt_pcm_selected:
 rts
.Lebdt_percussion_unchanged:
 rts

tiny_ebdt_pitch:
 tfr a,b
 clra
 aslb
 rola
 ldy #tiny_music_pitch
#ifdef TINY_EBDT_FAST
 aslb
 rola
 leay d,y
 ldd ,y
#else
 ldd d,y
#endif
 rts

tiny_ebdt_byte:
 tst 2,x
 bne .Lebdt_read
 ldy ,x
 lda ,y+
 sta 3,x
 bmi .Lebdt_match
 inca
 sty ,x
 bra .Lebdt_count
.Lebdt_match:
 ldb ,y+
 negb
 addb 4,x
 stb 5,x
 sty ,x
 anda #$7f
 adda #3
.Lebdt_count:
 sta 2,x
.Lebdt_read:
 tst 3,x
 bmi .Lebdt_copy
 ldy ,x
 lda ,y+
 sty ,x
 bra .Lebdt_store
.Lebdt_copy:
 clra
 ldb 5,x
 lda d,u
 inc 5,x
.Lebdt_store:
 pshs a
 clra
 ldb 4,x
 leay d,u
 puls a
 sta ,y
 inc 4,x
 dec 2,x
 rts

tiny_ebdt_streams:
 .short tiny_ebdt_voice_0,tiny_ebdt_voice_1,tiny_ebdt_voice_2,tiny_ebdt_voice_3
tiny_ebdt_pcm_tables:
 .short tiny_ebdt_silencio+128,tiny_ebdt_fechado+128,tiny_ebdt_aberto+128

.section .bss.tiny_ebdt,"aw",@nobits
music_key: .space 1
music_faded: .space 1
music_fade_level: .space 1
tiny_ebdt_footer: .space 13
footer_first_a: .space 2
footer_first_b: .space 2
footer_first_c: .space 2
scroll_step_a: .space 2
scroll_step_b: .space 2
scroll_step_c: .space 2
tiny_ebdt_scroll_output: .space 1
tiny_ebdt_state: .space 24
tiny_ebdt_history: .space 1024
