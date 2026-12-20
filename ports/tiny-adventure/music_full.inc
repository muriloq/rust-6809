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
// 28 scene samples and 19 slots through the last footer sample.
// Carry the remaining 8/9 slots into the following field.
// Console publication consumes the scene and footer audio windows.
tiny_ebdt_skip:
 tst music_on
 beq .Lebdt_skip_done
 lda tiny_wobble_delay
 anda #1
 adda #8
 tst music_copied
 beq .Lebdt_gap_ready
 clr music_copied
 adda #47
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

.macro advance_two_hs phase,step
 music_hs
 ldd \step+1
 lslb
 rola
 addd \phase+1
 std \phase+1
.endm

// Advance the two inaudible sample slots between the early mixer
// and the next scene sample, using three HS before the SAM switch.
tiny_ebdt_between_windows:
 advance_two_hs tiny_music_phase_a,tiny_music_step_a
 advance_two_hs tiny_music_phase_b,tiny_music_step_b
 advance_two_hs tiny_music_phase_c,tiny_music_step_c
 lda music_pcm_pos
 adda #2
 bcc .Lebdt_early_pcm_ready
 lda #$ff
.Lebdt_early_pcm_ready:
 sta music_pcm_pos
 rts

.macro footer_voice phase,step,double
 music_hs
 ldd \step
 .if \double
 lslb
 rola
 .endif
 addd \phase+1
 std \phase+1
 lda a,x
.endm

.macro footer_sample step_a,step_b,step_c,double
 footer_voice tiny_music_phase_a,\step_a,\double
 sta music_mix
 footer_voice tiny_music_phase_b,\step_b,\double
 adda music_mix
 sta music_mix
 footer_voice tiny_music_phase_c,\step_c,\double
 adda music_mix
 sta music_mix
 music_hs
 lda ,y
 leay 2,y
 adda music_mix
 ora music_low
 sta ,u+
.endm

// Use one HS to set up and four HS per buffered sample. The first
// playback point is about nine sample periods after the scene DAC
// write. Further footer updates are every eight HS (two periods).
tiny_ebdt_prepare_footer:
 pshs b
 music_hs
 ldx #tiny_ebdt_triangle+128
 ldu #tiny_ebdt_footer
 ldy tiny_ebdt_pcm_base+1
 leay -128,y
 clra
 ldb music_pcm_pos
 addd #8
 leay d,y
 footer_sample footer_first_a,footer_first_b,footer_first_c,0
.Lebdt_footer_next:
 footer_sample tiny_music_step_a+1,tiny_music_step_b+1,tiny_music_step_c+1,1
 cmpu #tiny_ebdt_footer+6
 bne .Lebdt_footer_next
 lda music_pcm_pos
 adda #19
 bcc .Lebdt_footer_cursor
 lda #$ff
.Lebdt_footer_cursor:
 sta music_pcm_pos
 puls b
 subb #25
 rts

.macro footer_first_step destination
 pshs d
 .rept 3
 lslb
 rola
 .endr
 addd ,s
 std \destination
 puls d
.endm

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
 footer_first_step footer_first_a
 cmpd #0
 bne .Lebdt_voice_b
 clr tiny_music_phase_a+1
.Lebdt_voice_b:
 leax 6,x
 leau 256,u
 lbsr tiny_ebdt_byte
 lbsr tiny_ebdt_pitch
 std tiny_music_step_b+1
 footer_first_step footer_first_b
 cmpd #0
 bne .Lebdt_voice_c
 clr tiny_music_phase_b+1
.Lebdt_voice_c:
 leax 6,x
 leau 256,u
 lbsr tiny_ebdt_byte
 lbsr tiny_ebdt_pitch
 std tiny_music_step_c+1
 footer_first_step footer_first_c
 cmpd #0
 bne .Lebdt_percussion
 clr tiny_music_phase_c+1
.Lebdt_percussion:
 leax 6,x
 leau 256,u
 lbsr tiny_ebdt_byte
 cmpa music_noise
 beq .Lebdt_percussion_done
 sta music_noise
 asla
 ldx #tiny_ebdt_pcm_tables
 ldd a,x
 std tiny_ebdt_pcm_base+1
 clr music_pcm_pos
.Lebdt_percussion_done:
 rts

tiny_ebdt_pitch:
 tfr a,b
 clra
 aslb
 rola
 ldy #tiny_music_pitch
 ldd d,y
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
tiny_ebdt_footer: .space 6
footer_first_a: .space 2
footer_first_b: .space 2
footer_first_c: .space 2
tiny_ebdt_state: .space 24
tiny_ebdt_history: .space 1024
