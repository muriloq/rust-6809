/* Original 6809. BASIC RAM vector hooks; callbacks run with IRQ/FIRQ masked. */
.section .text.coco_vsync_install,"ax",@progbits
.globl coco_vsync_install
coco_vsync_install:
 pshs cc,y,u
 orcc #0x50
 ldd coco_critical_depth
 lbne coco_vsync_busy
 tst coco_vsync_state
 lbne coco_vsync_busy
 /* Reject unowned interrupt sources instead of entering an IRQ storm. */
 lda >0xff01
 bita #1
 lbne coco_vsync_source
 bita #0x20
 bne 8f
 bita #8
 lbne coco_vsync_source
8:
 lda >0xff03
 bita #0x20
 bne 9f
 bita #8
 lbne coco_vsync_source
9:
 lda >0x010c
 cmpa #0x7e
 lbne coco_vsync_bad
 ldy >0x010d
 cmpy #0x8000
 lblo coco_vsync_bad
#if defined(COCO_DECB) || defined(__decb__)
 /* Disk BASIC extends the firmware IRQ chain into its $C000-$DFFF ROM. */
 cmpy #0xe000
#else
 cmpy #0xc000
#endif
 lbhs coco_vsync_bad
 stx coco_vsync_state+6
 tfr dp,a
 sta coco_vsync_state+1
 lda ,s
 anda #0x10
 sta coco_vsync_state+2
 lda >0xff03
 anda #1
 sta coco_vsync_state+3
 ldx >0x010d
 stx coco_vsync_state+4
 ldx #coco_vsync_entry
 stx >0x010d
 lda #1
 sta coco_vsync_state
 lda >0xff03
 ora #1
 sta >0xff03
 lda ,s
 anda #0xef
 sta ,s
 ldx #0
 puls cc,y,u,pc
coco_vsync_busy:
 ldx #1
 puls cc,y,u,pc
coco_vsync_bad:
 ldx #2
 puls cc,y,u,pc
coco_vsync_source:
 ldx #3
 puls cc,y,u,pc
.section .text.coco_vsync_stop,"ax",@progbits
.globl coco_vsync_stop
coco_vsync_stop:
 pshs cc,y,u
 orcc #0x50
 tst coco_vsync_state
 beq 1f
 lda >0xff03
 anda #0xfe
 ora coco_vsync_state+3
 sta >0xff03
 ldx coco_vsync_state+4
 stx >0x010d
 ldd coco_critical_depth
 bne 2f
 lda ,s
 anda #0xef
 ora coco_vsync_state+2
 sta ,s
2:
 clr coco_vsync_state
1:
 puls cc,y,u,pc
.section .text.coco_vsync_entry,"ax",@progbits
.globl coco_vsync_entry
coco_vsync_entry:
 orcc #0x50
 lda coco_vsync_state+1
 tfr a,dp
 ldd <0x00
 pshs d
 ldd <0x02
 pshs d
 ldd <0x04
 pshs d
 ldd <0x06
 pshs d
 ldd <0x08
 pshs d
 ldd <0x0a
 pshs d
 ldd <0x0c
 pshs d
 ldd <0x0e
 pshs d
 ldd <0x10
 pshs d
 ldd <0x12
 pshs d
 ldd <0x14
 pshs d
 ldd <0x16
 pshs d
 lda >0xff03
 bpl coco_vsync_no_callback
 jsr [coco_vsync_state+6]
coco_vsync_no_callback:
 lda coco_vsync_state+1
 tfr a,dp
 puls d
 std <0x16
 puls d
 std <0x14
 puls d
 std <0x12
 puls d
 std <0x10
 puls d
 std <0x0e
 puls d
 std <0x0c
 puls d
 std <0x0a
 puls d
 std <0x08
 puls d
 std <0x06
 puls d
 std <0x04
 puls d
 std <0x02
 puls d
 std <0x00
 clra
 tfr a,dp
.globl coco_vsync_return
coco_vsync_return:
 jmp [coco_vsync_state+4]
.section .bss.coco_vsync_state,"aw",@nobits
coco_vsync_state:
 .space 8
.section .text.coco_firq_install,"ax",@progbits
.globl coco_firq_install
coco_firq_install:
 pshs cc,y,u
 orcc #0x50
 ldd coco_critical_depth
 lbne coco_firq_busy
 tst coco_firq_state
 lbne coco_firq_busy
 /* Reject unowned interrupt sources instead of entering an IRQ storm. */
 lda >0xff21
 bita #1
 lbne coco_firq_source
 bita #0x20
 bne 8f
 bita #8
 lbne coco_firq_source
8:
 lda >0xff23
 bita #0x20
 bne 9f
 bita #8
 lbne coco_firq_source
9:
 lda >0x010f
 cmpa #0x7e
 lbne coco_firq_bad
 ldy >0x0110
 cmpy #0x8000
 lblo coco_firq_bad
#if defined(COCO_DECB) || defined(__decb__)
 /* Disk BASIC extends the firmware IRQ chain into its $C000-$DFFF ROM. */
 cmpy #0xe000
#else
 cmpy #0xc000
#endif
 lbhs coco_firq_bad
 stx coco_firq_state+6
 tfr dp,a
 sta coco_firq_state+1
 lda ,s
 anda #0x40
 sta coco_firq_state+2
 lda >0xff23
 anda #1
 sta coco_firq_state+3
 ldx >0x0110
 stx coco_firq_state+4
 ldx #coco_firq_entry
 stx >0x0110
 lda #1
 sta coco_firq_state
 lda >0xff23
 ora #1
 sta >0xff23
 lda ,s
 anda #0xbf
 sta ,s
 ldx #0
 puls cc,y,u,pc
coco_firq_busy:
 ldx #1
 puls cc,y,u,pc
coco_firq_bad:
 ldx #2
 puls cc,y,u,pc
coco_firq_source:
 ldx #3
 puls cc,y,u,pc
.section .text.coco_firq_stop,"ax",@progbits
.globl coco_firq_stop
coco_firq_stop:
 pshs cc,y,u
 orcc #0x50
 tst coco_firq_state
 beq 1f
 lda >0xff23
 anda #0xfe
 ora coco_firq_state+3
 sta >0xff23
 ldx coco_firq_state+4
 stx >0x0110
 ldd coco_critical_depth
 bne 2f
 lda ,s
 anda #0xbf
 ora coco_firq_state+2
 sta ,s
2:
 clr coco_firq_state
1:
 puls cc,y,u,pc
.section .text.coco_firq_entry,"ax",@progbits
.globl coco_firq_entry
coco_firq_entry:
 orcc #0x50
 pshs d,dp,x,y,u
 lda coco_firq_state+1
 tfr a,dp
 ldd <0x00
 pshs d
 ldd <0x02
 pshs d
 ldd <0x04
 pshs d
 ldd <0x06
 pshs d
 ldd <0x08
 pshs d
 ldd <0x0a
 pshs d
 ldd <0x0c
 pshs d
 ldd <0x0e
 pshs d
 ldd <0x10
 pshs d
 ldd <0x12
 pshs d
 ldd <0x14
 pshs d
 ldd <0x16
 pshs d
 lda >0xff23
 bpl coco_firq_no_callback
 lda >0xff22
 jsr [coco_firq_state+6]
coco_firq_no_callback:
 lda coco_firq_state+1
 tfr a,dp
 puls d
 std <0x16
 puls d
 std <0x14
 puls d
 std <0x12
 puls d
 std <0x10
 puls d
 std <0x0e
 puls d
 std <0x0c
 puls d
 std <0x0a
 puls d
 std <0x08
 puls d
 std <0x06
 puls d
 std <0x04
 puls d
 std <0x02
 puls d
 std <0x00
 puls d,dp,x,y,u
.globl coco_firq_return
coco_firq_return:
 rti
.section .bss.coco_firq_state,"aw",@nobits
coco_firq_state:
 .space 8
