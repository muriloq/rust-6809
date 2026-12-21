/* NTSC CoCo 1/2, 144 Wobblemode lines and 48 PMODE4 lines.
 * The SAM reloads its video address at FS. Keep one contiguous video
 * region and change only the VDG pins in the visible footer. */
.section .text.std_bridge,"ax",@progbits
.globl tiny_wobble_start,tiny_wobble_hold,tiny_wobble_stop,tiny_wobble_tick,tiny_wobble_scan
.globl tiny_wobble_to_pmode,tiny_wobble_scan_done,tiny_wobble_blank

tiny_wobble_start:
 pshs cc,dp
 orcc #$50
 lda #$ff
 tfr a,dp
 tst tiny_wobble_active
 bne .Lstart_saved
#ifdef TINY_ADVENTURE_MUSIC
 clr music_on
#endif
 lda <$01
 sta tiny_wobble_saved_ca
 lda <$03
 sta tiny_wobble_saved_cb
 lda <$22
 sta tiny_wobble_saved_pia
 anda #7
 ora #$08
 sta tiny_wobble_sg
 anda #7
 ora #$f0
 sta tiny_wobble_pm
#ifdef TINY_EBDT_FULL
 sta .Lpcm_reload_mode+1
 sta .Lpcm_reload_last_mode+1
#endif
 lda #1
 sta tiny_wobble_active
#ifdef TINY_OPENING_VOICE
 sta tiny_title_row_pending
#endif
.Lstart_saved:
#ifdef TINY_EBDT_FULL
 lbsr tiny_music_resume
#endif
 lda #38
 sta tiny_wobble_delay
 /* FS falling marks the end of visible video. Program the split
  * while no pixels are being fetched, then arm the rising edge that
  * reloads the SAM counter and starts the first raster field. */
 lda #$34
 sta <$03
 lda <$02
.Lstart_fs:
 lda <$03
 bpl .Lstart_fs
 lda <$02
#ifdef TINY_OPENING_VOICE
 tst tiny_title_row_pending
 beq .Ltitle_row_ready
 clr tiny_title_row_pending
 /* The last row of the blank $0E00 page shares the first row
  * of the title. Install the staged row after visible video ends. */
 pshs x
 ldx #$2840
 .set title_byte, 0
 .rept 16
 ldd title_byte,x
 std $0fe0+title_byte
 .set title_byte, title_byte+2
 .endr
 puls x
.Ltitle_row_ready:
#endif
 /* SAM base $1000: the preceding physical row starts at $0FE0. */
 clr <$c6
 clr <$c8
 clr <$ca
 clr <$cc
 clr <$ce
 clr <$d0
 clr <$d2
 sta <$cd
 clr <$c0
 sta <$c3
 sta <$c5
 lda tiny_wobble_sg
 sta <$22
 lda #$36
 sta <$03
 lda <$02
 lda <$01
 ora #1
 sta <$01
 lda <$00
#if defined(TINY_ADVENTURE_MUSIC) && !defined(TINY_EBDT_FULL)
 lbsr tiny_music_resume
#endif
 puls dp,cc,pc

/* The last tick has finished the PMODE4 scanlines and restored the
 * scene's SAM/VDG mode. Replace the footer now, while the beam is in
 * blanking or the upper scene. Waiting for another FS here can let
 * the VDG fetch the bitmap once as alpha characters. */
tiny_wobble_hold:
 pshs cc,dp,x,y,u
 orcc #$50
 lda #$ff
 tfr a,dp
 lda <$01
 anda #$fe
 sta <$01
 lda <$00
#if defined(TINY_ADVENTURE_MUSIC) && !defined(TINY_EBDT_FULL)
 lbsr tiny_music_pause
#endif
 ldx #$2200
 ldd #$8080
.Lloading_clear:
 std ,x
 std 2,x
 std 4,x
 std 6,x
 std 8,x
 std 10,x
 std 12,x
 std 14,x
 leax 16,x
 cmpx #$2800
 bne .Lloading_clear
 ldx #$238b
 ldu #.Lloading_text
 ldb #10
.Lloading_char:
 lda ,u+
 ldy #12
.Lloading_row:
 sta ,x
 leax 32,x
 leay -1,y
 bne .Lloading_row
 leax -383,x
 decb
 bne .Lloading_char
#ifdef TINY_EBDT_FULL
 lbsr tiny_music_pause
#endif
 puls u,y,x,dp,cc,pc
.Lloading_text:
 .byte $0c,$0f,$01,$04,$09,$0e,$07,$2e,$2e,$2e

/* Only used after the disk transfer and text layout are complete.
 * Move video to a black text page before writing PMODE4 bytes. */
tiny_wobble_blank:
 pshs cc,dp,x
 orcc #$50
 lda #$ff
 tfr a,dp
 ldx #$0400
 ldd #$8080
.Lblank_text:
 std ,x++
 cmpx #$0600
 bne .Lblank_text
 clr <$cc
 sta <$c9
 lda <$02
.Lblank_fs:
 lda <$03
 bpl .Lblank_fs
 lda <$02
 clr <$c0
 clr <$c2
 clr <$c4
 lda tiny_wobble_saved_pia
 anda #7
 sta <$22
 puls x,dp,cc,pc

tiny_wobble_stop:
 pshs cc,dp,x
#ifdef TINY_ADVENTURE_MUSIC
 lbsr tiny_music_stop
#endif
 orcc #$50
 lda #$ff
 tfr a,dp
 ldx #$0400
 ldb #$60
.Lexit_text:
 stb ,x+
 cmpx #$0600
 bne .Lexit_text
 lbsr .Lrestore_video
 clr tiny_wobble_active
 puls x,dp,cc,pc

.Lrestore_video:
 clr <$c0
 clr <$c2
 clr <$c4
 clr <$c6
 clr <$c8
 clr <$ca
 clr <$cc
 clr <$ce
 clr <$d0
 clr <$d2
 sta <$c9
 lda tiny_wobble_saved_pia
 sta <$22
 lda tiny_wobble_saved_ca
 sta <$01
 lda tiny_wobble_saved_cb
 sta <$03
 lda <$00
 lda <$02
 rts

tiny_wobble_tick:
 pshs cc,dp,x,y,u
 orcc #$50
 lda #$ff
 tfr a,dp
tiny_wobble_wait_fs:
 lda <$03
 bpl tiny_wobble_wait_fs
 lda <$02
 clr <$c4
 /* In both phases reach the same HS before entering the footer loop. */
 ldb tiny_wobble_delay
#ifdef TINY_EBDT_FULL
 tst music_on
 beq tiny_wobble_wait_hs
 pshs b
 tst <$00
 lbsr tiny_music_pre_scene
 lbsr tiny_ebdt_between_windows
 puls b
 subb #36
 /* The first remaining edge can already be latched when the
  * mixer returns. Count it before the ordinary SYNC loop clears it. */
.Learly_last_edge:
 lda <$01
 bpl .Learly_last_edge
#endif
tiny_wobble_wait_hs:
 tst <$00
 sync
 decb
 bne tiny_wobble_wait_hs
 lda tiny_wobble_delay
 eora #1
 sta tiny_wobble_delay
 sta <$c5
 ldb #143
 bita #1
 bne .Lscene_count
 decb
.Lscene_count:
 tst tiny_footer_pending
.Lscene_branch:
 beq .Lscene_wait
 /* Discard the pending phase-setting edge before choosing a copy
  * path, so that neither path can accidentally discard the next HS. */
 lda <$00
#ifdef TINY_EBDT_FULL
 tst music_on
 lbne .Lcopy_with_audio
#endif
 /* The copy runs while the VDG fetches only the scene. Start on a
  * fresh HS and resume the raster count 112 scanlines later. */
 /* Account for the fresh HS and the 112 scanlines used by the copy. */
 subb #114
 pshs b
 ldx tiny_footer_sources
 ldu #$2260
.Lcopy_hs:
 lda <$01
 bpl .Lcopy_hs
 lda <$00
 lbsr .Lcopy_row
 leau 96,u
 ldx tiny_footer_sources+2
 lbsr .Lcopy_row
 leau 96,u
 ldx tiny_footer_sources+4
 lbsr .Lcopy_row
 leau 96,u
 ldx tiny_footer_sources+6
 lbsr .Lcopy_row
 clr tiny_footer_pending
 puls b
#ifdef TINY_ADVENTURE_MUSIC
#ifdef TINY_EBDT_FULL
 bra .Lscene_ack
#else
 bra .Lscene_ack
#endif
.Lmusic_dispatch:
 /* Account for the phase-setting edge, still pending. The first
  * sample group starts on the next edge regardless of phase. */
 lda <$00
 decb
 lbsr tiny_music_scene
#ifdef TINY_EBDT_FULL
 ldx #tiny_ebdt_footer-2
.Lscene_music_tail:
 lda <$01
 bpl .Lscene_music_tail
 lda <$00
 decb
 bne .Lscene_music_tail
 lbra .Lpcm_footer
#else
 bra .Lscene_wait
#endif
.Lscene_ack:
#endif
 lda <$00
.Lscene_wait:
 lda <$01
 bpl .Lscene_wait
 lda <$00
 decb
 bne .Lscene_wait

tiny_wobble_to_pmode:
 /* The mixed SG24/PMODE4 scanline kernel keeps the SAM base fixed.
  * On the advanced field only, repeat one blank row to realign text. */
 ldy #48
 lda tiny_wobble_pm
 ldb tiny_wobble_pm
 andb #$17
 pshs a
 lda tiny_wobble_delay
 bita #1
 puls a
 bne .Ladvanced_phase
 sync
 tst <$00
 .rept 15
 nop
 .endr
 stb <$22
 bra .Lfooter_sync
.Ladvanced_phase:
 sync
 tst <$00
 .rept 15
 nop
 .endr
 stb <$22
 /* Hold the advanced SAM row for the first, blank footer line.
  * The two writes occupy the same four cycles as the ordinary padding. */
 sync
 sta <$c4
 nop
 nop
 sta <$22
 tst <$00
 leay -1,y
 orcc #0
 .rept 4
 nop
 .endr
 orcc #0
 nop
 stb <$22
 sync
 sta <$c5
 nop
 nop
 sta <$22
 tst <$00
 leay -1,y
 orcc #0
 .rept 4
 nop
 .endr
 orcc #0
 nop
 stb <$22
 bra .Lfooter_sync
.Lfooter_sync:
 sync
 .rept 2
 nop
 .endr
 nop
 nop
 sta <$22
 tst <$00
 leay -1,y
 beq .Lfooter_last
 .rept 4
 nop
 .endr
 orcc #0
 nop
 stb <$22
 bra .Lfooter_sync
.Lfooter_last:
 .rept 4
 nop
 .endr
 orcc #0
 nop
 stb <$22
.Lfooter_done:
 lda tiny_wobble_sg
 sta <$22
 lbsr tiny_wobble_scan
#ifdef TINY_ADVENTURE_MUSIC
#ifdef TINY_EBDT_FULL
 /* A key transition can hand control to the foreground for scrolling
  * or a scene change. Leave that field's blanking time to the game. */
 cmpb music_key
 beq .Lmusic_normal_field
 stb music_key
 clr music_copied
 bra .Lmusic_after_frame
.Lmusic_normal_field:
 pshs b
 tst music_on
 beq .Lmusic_skip
 tst music_copied
 bne .Lmusic_skip
 tstb
 bne .Lmusic_skip
 lbsr tiny_music_blank
.Lmusic_skip:
 lda #6
 lbsr tiny_ebdt_skip
#else
 pshs b
#endif
 lbsr tiny_music_frame
 puls b
.Lmusic_after_frame:
#endif
 puls u,y,x,dp,cc,pc

#ifdef TINY_EBDT_FULL
/* Keep the 13-cycle slot between LEAY/branch and the SG4 write.
 * On one line of four it writes a buffered sample, and on the
 * previous line it advances the buffer pointer. */
.macro pcm_line_start
 sync
 .rept 4
 nop
 .endr
 sta <$22
 tst <$00
 leay -1,y
.endm

.macro pcm_padding
 .rept 4
 nop
 .endr
 orcc #0
 nop
.endm

.macro pcm_plain next
 pcm_line_start
 orcc #0
 pcm_padding
 stb <$22
 bra \next
.endm

.Lpcm_footer:
 ldy #48
 ldb tiny_wobble_pm
 andb #$17
 lda tiny_wobble_delay
 bita #1
 bne .Lpcm_advanced
 lda tiny_wobble_pm
 sync
 tst <$00
 .rept 15
 nop
 .endr
 stb <$22
 bra .Lpcm_line0
.Lpcm_advanced:
 lda tiny_wobble_pm
 sync
 tst <$00
 .rept 15
 nop
 .endr
 stb <$22
 sync
 sta <$c4
 nop
 nop
 sta <$22
 tst <$00
 leay -1,y
 orcc #0
 pcm_padding
 stb <$22
 sync
 sta <$c5
 nop
 nop
 sta <$22
 tst <$00
 leay -1,y
 orcc #0
 pcm_padding
 stb <$22
 bra .Lpcm_line2
.Lpcm_line0:
 pcm_plain .Lpcm_line1
.Lpcm_line1:
 pcm_plain .Lpcm_line2
.Lpcm_line2:
 pcm_line_start
 orcc #0
 leax 1,x
 .rept 4
 nop
 .endr
 stb <$22
 bra .Lpcm_line3
.Lpcm_line3:
 pcm_line_start
 beq .Lpcm_last
 lda 1,x
.globl tiny_ebdt_footer_write
tiny_ebdt_footer_write:
 sta <$20
.Lpcm_reload_mode:
 lda #$f0
 nop
 stb <$22
 lbra .Lpcm_line0
.Lpcm_last:
 lda 1,x
.globl tiny_ebdt_footer_last_write
tiny_ebdt_footer_last_write:
 sta <$20
.Lpcm_reload_last_mode:
 lda #$f0
 nop
 stb <$22
 lbra .Lfooter_done
#endif

#ifdef TINY_EBDT_FULL
.Lcopy_with_audio:
 subb #129
 pshs b
 ldx tiny_footer_sources
 ldu #$2260
 bsr .Lcopy_audio_row
 leau 96,u
 ldx tiny_footer_sources+2
 bsr .Lcopy_audio_row
 leau 96,u
 ldx tiny_footer_sources+4
 bsr .Lcopy_audio_row
 leau 96,u
 ldx tiny_footer_sources+6
 bsr .Lcopy_audio_row
 clr tiny_footer_pending
 puls b
 lbra .Lscene_wait
.Lcopy_audio_row:
 lda <$01
 bpl .Lcopy_audio_row
 lda <$00
 lbsr .Lcopy_row
 lbra tiny_ebdt_scroll_row_audio
#endif

/* 4 + (14 * 112) + 5 = 1577 cycles per call, excluding LBSR. */
.Lcopy_row:
 ldy #14
1:
 ldd ,x
 std ,u
 ldd 2,x
 std 2,u
 ldd 4,x
 std 4,u
 ldd 6,x
 std 6,u
 ldd 8,x
 std 8,u
 ldd 10,x
 std 10,u
 ldd 12,x
 std 12,u
 ldd 14,x
 std 14,u
 leax 16,x
 leau 16,u
 leay -1,y
 bne 1b
 rts
/* Publish four 16-bit row addresses, then set the pending flag. */
.globl tiny_footer_queue
tiny_footer_queue:
 ldd ,x
 std tiny_footer_sources
 ldd 2,x
 std tiny_footer_sources+2
 ldd 4,x
 std tiny_footer_sources+4
 ldd 6,x
 std tiny_footer_sources+6
 lda #1
#ifdef TINY_EBDT_FULL
 sta music_copied
#endif
 sta tiny_footer_pending
 rts

/* Scan the CoCo PIA keyboard. Return ASCII in B. */
tiny_wobble_scan:
 pshs dp,x,u
 lda #$ff
 tfr a,dp
 ldb #$fe
 ldu #tiny_wobble_keymap
tiny_wobble_scan_row:
 stb <$02
 lda <$00
 coma
 anda #$7f
 bne tiny_wobble_scan_column
 leau 7,u
 orcc #1
 rolb
 cmpb #$ff
 bne tiny_wobble_scan_row
 clra
 bra .Ltiny_wobble_scan_finish
tiny_wobble_scan_column:
 lsra
 bcs tiny_wobble_scan_found
 leau 1,u
 bra tiny_wobble_scan_column
tiny_wobble_scan_found:
 lda ,u
.Ltiny_wobble_scan_finish:
 ldb #$ff
 stb <$02
 tfr a,b
tiny_wobble_scan_done:
 puls u,x,dp,pc

.section .rodata.tiny_wobble_console_keymap,"a",@progbits
tiny_wobble_keymap:
 .byte 64,72,80,88,48,56,13
 .byte 65,73,81,89,49,57,12
 .byte 66,74,82,90,50,58,3
 .byte 67,75,83,94,51,59,0
 .byte 68,76,84,10,52,44,0
 .byte 69,77,85,8,53,45,0
 .byte 70,78,86,9,54,46,0
 .byte 71,79,87,32,55,47,0

/* Foreground glyph helper uses same 5x7 to PMODE4 row packet as Wobble. */
.section .text.tiny_footer,"ax",@progbits
.globl tiny_footer_glyph
tiny_footer_glyph:
 pshs y,u
 ldu ,x
 ldy 2,x
 ldx 4,x
 ldb ,y+
 lsrb
 lsrb
 clra
 ldd d,x
 ora ,u
 sta ,u
 orb 1,u
 stb 1,u
 leau 32,u
 ldb ,y+
 lsrb
 lsrb
 clra
 ldd d,x
 ora ,u
 sta ,u
 orb 1,u
 stb 1,u
 leau 32,u
 ldb ,y+
 lsrb
 lsrb
 clra
 ldd d,x
 ora ,u
 sta ,u
 orb 1,u
 stb 1,u
 leau 32,u
 ldb ,y+
 lsrb
 lsrb
 clra
 ldd d,x
 ora ,u
 sta ,u
 orb 1,u
 stb 1,u
 leau 32,u
 ldb ,y+
 lsrb
 lsrb
 clra
 ldd d,x
 ora ,u
 sta ,u
 orb 1,u
 stb 1,u
 leau 32,u
 ldb ,y+
 lsrb
 lsrb
 clra
 ldd d,x
 ora ,u
 sta ,u
 orb 1,u
 stb 1,u
 leau 32,u
 ldb ,y+
 lsrb
 lsrb
 clra
 ldd d,x
 ora ,u
 sta ,u
 orb 1,u
 stb 1,u
 /* PSHS/PULS encode register masks and preserve both registers. */
 puls u,y,pc

.section .bss.tiny_wobble_console,"aw",@nobits
tiny_wobble_delay: .space 1
tiny_wobble_saved_ca: .space 1
tiny_wobble_saved_cb: .space 1
tiny_wobble_saved_pia: .space 1
tiny_wobble_active: .space 1
#ifdef TINY_OPENING_VOICE
tiny_title_row_pending: .space 1
#endif
tiny_wobble_sg: .space 1
tiny_wobble_pm: .space 1
tiny_footer_pending: .space 1
tiny_footer_sources: .space 8

#ifdef TINY_ADVENTURE_MUSIC
#include "music_ebdt.inc"
#endif
