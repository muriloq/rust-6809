/* Independent fixtures: bounded delay, stack/mask probes and hostile callbacks. */
.section .text.coco_test_stack,"ax",@progbits
.globl coco_test_stack
coco_test_stack:
 tfr s,x
 rts
.section .text.coco_test_dp,"ax",@progbits
.globl coco_test_dp
coco_test_dp:
 clra
 tfr dp,b
 rts
.section .text.coco_test_restore_masks,"ax",@progbits
.globl coco_test_restore_masks
coco_test_restore_masks:
 pshs cc
 andb #0x50
 lda ,s
 anda #0xaf
 pshs b
 ora ,s+
 sta ,s
 puls cc,pc
.section .text.coco_test_pending_delay,"ax",@progbits
.globl coco_test_pending_delay
coco_test_pending_delay:
 ldx #32768
1:
 lda >0xff03 /* status only: reading the control port does not acknowledge IRQ */
 leax -1,x
 bne 1b
 rts
.section .text.coco_combo_irq,"ax",@progbits
.globl coco_combo_irq
coco_combo_irq:
 ldd coco_combo_irq_count
 addd #1
 std coco_combo_irq_count
 inc combo_irq_seen
 jmp coco_interrupt_clobber
.section .text.coco_combo_firq,"ax",@progbits
.globl coco_combo_firq
coco_combo_firq:
 ldd coco_combo_firq_count
 addd #1
 std coco_combo_firq_count
 inc combo_firq_seen
 jmp coco_interrupt_clobber
.section .bss.coco_combo,"aw",@nobits
.globl coco_combo_irq_count
coco_combo_irq_count: .space 2
.globl coco_combo_firq_count
coco_combo_firq_count: .space 2
combo_irq_seen: .space 1
combo_firq_seen: .space 1
combo_stack: .space 2
.section .text.coco_combo_register_probe,"ax",@progbits
.globl coco_combo_register_probe
coco_combo_register_probe:
 pshs cc,dp,y,u
 orcc #0x50
 ldd <0
 pshs d
 ldd <2
 pshs d
 ldd <4
 pshs d
 ldd <6
 pshs d
 ldd <8
 pshs d
 ldd <10
 pshs d
 ldd <12
 pshs d
 ldd <14
 pshs d
 ldd <16
 pshs d
 ldd <18
 pshs d
 ldd <20
 pshs d
 ldd <22
 pshs d
 sts combo_stack
 clr combo_irq_seen
 clr combo_firq_seen
 ldd #0xa5a5
 std <0
 std <2
 std <4
 std <6
 std <8
 std <10
 std <12
 std <14
 std <16
 std <18
 std <20
 std <22
 ldd #0x4567
 ldx #0x89ab
 ldy #0xcdef
 ldu #0x1234
 andcc #0xaf
1:
 tst combo_irq_seen
 beq 1b
 tst combo_firq_seen
 beq 1b
 cmpd #0x4567
 bne combo_bad
 cmpx #0x89ab
 bne combo_bad
 cmpy #0xcdef
 bne combo_bad
 cmpu #0x1234
 bne combo_bad
 tfr dp,b
 cmpb #0x20
 bne combo_bad
 tfr s,x
 cmpx combo_stack
 bne combo_bad
 ldx #0x2000
2:
 lda ,x+
 cmpa #0xa5
 bne combo_bad
 cmpx #0x2018
 blo 2b
 ldx #0
 bra combo_restore
combo_bad:
 ldx #1
combo_restore:
 lda #0x20
 tfr a,dp
 puls d
 std <22
 puls d
 std <20
 puls d
 std <18
 puls d
 std <16
 puls d
 std <14
 puls d
 std <12
 puls d
 std <10
 puls d
 std <8
 puls d
 std <6
 puls d
 std <4
 puls d
 std <2
 puls d
 std <0
 puls cc,dp,y,u,pc
