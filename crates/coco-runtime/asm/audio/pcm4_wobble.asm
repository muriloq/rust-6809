; Packed 4-bit PCM with a Wobblemode split clock.
; The wide mode uses two HS edges per sample, the original uses four.
; Caller supplies caption_data (24x32 SG24 bytes), speech_data and speech_end.
        pshs    cc,dp,x,y,u
        orcc    #$50
        lda     #$ff
        tfr     a,dp
        ifdef GOBLIN_WIDE_VOICE
        ; The 64 KiB loader enters from ROM with its stack below $3400.
        ; Expand into the RAM normally hidden by ROM before loading the
        ; game. No firmware calls occur until the ROM mapping is restored.
        clr     <$df
        ldx     #speech_data
        ldu     #$8000
expand  lda     ,x+
        bne     literal
        ldb     ,x+
        beq     literal
        lda     #$88
silence sta     ,u+
        decb
        bne     silence
        bra     next_token
literal sta     ,u+
next_token
        cmpx    #speech_end
        blo     expand
        endc
        lda     <$01
        sta     saved_ca
        lda     <$03
        sta     saved_cb
        lda     <$20
        sta     saved_dac
        anda    #3
        sta     high_low+1
        sta     low_low+1
        ora     #$80
        sta     <$20
        lda     <$23
        anda    #$3f
        sta     saved_sound
        ora     #8
        sta     <$23
        lda     <$22
        sta     saved_video
        anda    #7
        ora     #8
        sta     <$22
        ldx     #$2200
        ldd     #$8080
clear   std     ,x++
        cmpx    #$2800
        bne     clear
        ; Double each SG24 caption row vertically in the lower panel.
        ldx     #caption_data
        ldu     #$2200
        ldy     #24
caption_row
        ldb     #32
caption_byte
        lda     ,x+
        sta     ,u+
        sta     31,u
        decb
        bne     caption_byte
        leau    32,u
        leay    -1,y
        bne     caption_row
        ldd     #$8080
        ; Save the first title row until playback is finished.
        ldx     #$0e00
blank   std     ,x++
        cmpx    #$0fe0
        bne     blank
        clr     <$c0
        sta     <$c3
        sta     <$c5
        clr     <$c6
        clr     <$c8
        clr     <$ca
        sta     <$cd
        clr     <$ce
        clr     <$d0
        clr     <$d2
        lda     #$36
        sta     <$01
        sta     <$03
        ifdef GOBLIN_WIDE_VOICE
        ; With IRQ masked, SYNC still wakes on the enabled HS edge.
        inc     <$01
        endc
        tst     <$00
        tst     <$02
        ifdef GOBLIN_WIDE_VOICE
        ldx     #$8000
wide_play_clock macro
        ldb     <$00
        ldb     <$03
        bpl     visible@
        ldb     <$02
        stb     <$c4
        ldb     phase
        eorb    #1
        stb     phase
        addb    #38
        stb     to_split
        bra     clock_done@
visible@ ldb   to_split
        beq     clock_done@
        decb
        stb     to_split
        bne     clock_done@
        stb     <$c5
clock_done@
        endm

; Inline the four HS edges. Unpacking uses the idle edge before each DAC
; write, leaving the FS/SAM bookkeeping a full horizontal period.
play    sync
        wide_play_clock
        lda     ,x+
        sta     packed_pair
        anda    #$f0
high_low ora    #0
        sync
voice_sample_high
        sta     <$20
        wide_play_clock
        sync
        wide_play_clock
        lda     packed_pair
        lsla
        lsla
        lsla
        lsla
low_low ora     #0
        sync
voice_sample_low
        sta     <$20
        wide_play_clock
        cmpx    #$8000+GOBLIN_VOICE_BYTES
        lbne    play
        else
        ldx     #speech_data
        ldu     #speech_end
play    lda     ,x+
        bsr     lines4
        pshs    a
        anda    #$f0
high_low ora    #0
        sta     <$20
        puls    a
        bsr     lines4
        lsla
        lsla
        lsla
        lsla
low_low ora     #0
        sta     <$20
        pshs    u
        cmpx    ,s++
        bne     play
        endc
voice_done
        lda     saved_sound
        sta     <$23
        lda     saved_dac
        sta     <$20
        ; Return to BASIC with the VDG on the graphics reserve, away
        ; from the BASIC text screen. Switch during vertical blank.
        lda     #$34
        sta     <$03
        tst     <$02
wait_fs tst     <$03
        bpl     wait_fs
        tst     <$02
        ldx     #$0fe0
        ldd     #$8080
lastrow std     ,x++
        cmpx    #$1000
        bne     lastrow
        clr     <$c0
        clr     <$c2
        clr     <$c4
        sta     <$c7
        sta     <$c9
        sta     <$cb
        clr     <$cc
        lda     saved_video
        anda    #7
        sta     <$22
        lda     saved_ca
        sta     <$01
        lda     saved_cb
        sta     <$03
        tst     <$00
        tst     <$02
        ifdef GOBLIN_WIDE_VOICE
        clr     <$de
        endc
        puls    cc,dp,x,y,u,pc

        ifndef GOBLIN_WIDE_VOICE
; Preserve the packed byte in A. Count the SAM split from FS without
; suspending the sample clock between Wobblemode fields.
lines4  ldy     #4
hs      ldb     <$01
        bpl     hs
        ldb     <$00
        ldb     <$03
        bpl     visible
        ldb     <$02
        stb     <$c4
        ldb     phase
        eorb    #1
        stb     phase
        addb    #38
        stb     to_split
        bra     next
visible ldb     to_split
        beq     next
        decb
        stb     to_split
        bne     next
        stb     <$c5
next    leay    -1,y
        bne     hs
        rts
        endc

saved_ca    fcb 0
saved_cb    fcb 0
saved_dac   fcb 0
saved_sound fcb 0
saved_video fcb 0
phase       fcb 0
to_split    fcb 0
        ifdef GOBLIN_WIDE_VOICE
packed_pair fcb 0
        endc
