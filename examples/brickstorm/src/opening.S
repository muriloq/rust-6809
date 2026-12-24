/* Silent full-frame NTSC Wobblemode cover. Runs only before game startup,
 * overlaying the framebuffer RAM. HS IRQ edges wake SYNC with IRQ masked. */
.section .text,"ax",@progbits
.globl brickstorm_opening,brickstorm_opening_fsync,brickstorm_opening_field
.globl brickstorm_opening_delay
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
 tst <$02
brickstorm_opening_fsync:
 tst <$03
 bpl brickstorm_opening_fsync
 tst <$02
 sta <$c4
 lda sg
 sta <$22
 ldb brickstorm_opening_delay
 bsr edges
 sta <$c5
brickstorm_opening_field:
 inc $4c8e
 ldb #212
 subb brickstorm_opening_delay
 bsr edges
 ldb #47
 bsr edges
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
 bra brickstorm_opening_fsync
done:
 /* Restore BASIC text SAM mode and its original video/keyboard controls. */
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
edges:
 tst <$00
 sync
 decb
 bne edges
 rts
sg: .byte 0
held: .byte 0
brickstorm_opening_delay: .byte 0
