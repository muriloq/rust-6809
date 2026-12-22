/* Full-screen NTSC Wobblemode phase loop following Simon Jonassen's
 * 70/71-HS method. Disk BASIC reserves $0fe0..$27ff for both field phases. */
.section .text,"ax",@progbits
.globl orbital_opening, orbital_opening_field, orbital_opening_buttons
orbital_opening:
        pshs cc,dp,x,y,u
        orcc #$50
        lda #$ff
        tfr a,dp
        lda <$01
        ldb <$03
        pshs d
        lda #$34
        sta <$03
        lda <$22
        ldb <$02
        pshs d
        anda #7
        ora #8
        sta <$22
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
        lda <$01
        ora #1
        sta <$01
        tst <$00
        ldy #70
        ldu #1
.Lopening_fs:
        tst <$03
        bpl .Lopening_fs
        tst <$02
        sta <$c4
        tfr y,d
.Lopening_hs:
        tst <$00
        sync
        decb
        bne .Lopening_hs
        sta <$c5
orbital_opening_field:
        tfr y,d
        eorb #1
        tfr d,y
        /* Sample the fire buttons with all keyboard columns high. Then
         * select Space only. The active-low joystick rows are PA0/PA1. */
        lda #$ff
        sta <$02
        nop
orbital_opening_buttons:
        lda <$00
        coma
        anda #3
        bne .Lopening_pressed
        lda #$7f
        sta <$02
        nop
        lda <$00
        coma
        anda #8
        bne .Lopening_pressed
        ldu #0
        bra .Lopening_fs
.Lopening_pressed:
        cmpu #0
        bne .Lopening_fs
        /* Release the raster to BASIC's text page and pin configuration. */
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
