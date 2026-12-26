/* Exclusive Firmware ownership; preserve IRQ masks, mux, DAC latch and DDR.
 * Buttons are polled after the keyboard scan with PIA0 data registers selected.
 * Each port arms on its first fire press. Unplugged axes never arm themselves. */
.section .text.orbital_joystick_buttons,"ax",@progbits
.globl orbital_joystick_buttons
orbital_joystick_buttons:
        pshs cc
        orcc #$50
        lda $ff02
        pshs a
        lda #$ff
        sta $ff02
        ldb $ff00
        comb
        andb #3
        pshs b
        orb .Ljoy_armed,pc
        stb .Ljoy_armed,pc
        puls b
        puls a
        sta $ff02
        puls cc,pc

/* Return B bits: 0 left, 1 right, 2 down. Horizontal neutral is 24..39/63.
 * PIA0 CA2 chooses X/Y; CB2 chooses the right/left joystick port.
 * Only gameplay calls the ADC; menu fire polling leaves audio uninterrupted. */
.section .text.orbital_joystick_axes,"ax",@progbits
.globl orbital_joystick_axes
orbital_joystick_axes:
        clrb
        tst .Ljoy_armed,pc
        bne .Ljoy_sample
        rts
.Ljoy_sample:
        pshs cc,y,u
        orcc #$50
        ldy #$ff00
        lda 1,y
        pshs a
        anda #$c7
        ora #$34
        sta 1,y
        lda 3,y
        pshs a
        anda #$c7
        ora #$34
        sta 3,y
        lda $ff23
        pshs a
        anda #$c7
        ora #$30
        sta $ff23
        lda $ff21
        pshs a
        ora #4
        sta $ff21
        lda $ff20
        pshs a
        lda $ff21
        anda #$fb
        sta $ff21
        lda $ff20
        pshs a
        ora #$fc
        sta $ff20
        lda $ff21
        ora #4
        sta $ff21
        lda .Ljoy_armed,pc
        bita #1
        beq .Ljoy_left_port
        bsr .Ljoy_port
.Ljoy_left_port:
        lda .Ljoy_armed,pc
        bita #2
        beq .Ljoy_restore
        lda 3,y
        ora #8
        sta 3,y
        bsr .Ljoy_port
.Ljoy_restore:
        lda $ff21
        anda #$fb
        sta $ff21
        puls a
        sta $ff20
        lda $ff21
        ora #4
        sta $ff21
        puls a
        sta $ff20
        puls a
        sta $ff21
        puls a
        sta $ff23
        puls a
        sta 3,y
        puls a
        sta 1,y
        puls u,y,cc,pc
.Ljoy_port:
        lda 1,y
        anda #$f7
        sta 1,y
        lda 3,s
        anda #3
        ora #96
        bsr .Ljoy_adc
        bmi .Ljoy_not_left
        orb #1
        bra .Ljoy_y
.Ljoy_not_left:
        lda 3,s
        anda #3
        ora #160
        bsr .Ljoy_adc
        bpl .Ljoy_y
        orb #2
.Ljoy_y:
        lda 1,y
        ora #8
        sta 1,y
        lda 3,s
        anda #3
        ora #160
        bsr .Ljoy_adc
        bpl .Ljoy_port_done
        orb #4
.Ljoy_port_done:
        rts
.Ljoy_adc:
        sta $ff20
        nop
        nop
        nop
        nop
        tst ,y
        rts

.section .bss.orbital_joystick,"aw",@nobits
.Ljoy_armed: .space 1
