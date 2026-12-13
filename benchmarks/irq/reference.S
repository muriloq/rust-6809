/* ROM-only VSYNC IRQ adapter. Original 6809 IRQ stacks hardware registers.
 * Compiler's 24-byte direct-page register bank is additional software state.
 * Entry/stop require the ROM startup's DP=$20 and masked IRQ/FIRQ.
 */
.section .text.coco_irq_start,"ax",@progbits
.globl coco_irq_start
coco_irq_start:
 orcc #0x50
 ldx #0x010c
 stx coco_irq_saved
 lda 0x010e
 sta coco_irq_saved+2
 lda 0xff01
 sta coco_irq_saved+3
 anda #0xfe
 sta 0xff01
 lda 0xff03
 sta coco_irq_saved+4
 lda #0x7e
 sta 0x010c
 ldx #coco_irq_entry
 stx 0x010d
 lda 0xff02
 lda 0xff03
 ora #0x01
 sta 0xff03
 andcc #0xef
 rts
.section .text.coco_irq_stop,"ax",@progbits
.globl coco_irq_stop
coco_irq_stop:
 orcc #0x50
 lda coco_irq_saved+3
 sta 0xff01
 lda coco_irq_saved+4
 sta 0xff03
 ldx coco_irq_saved
 stx 0x010c
 lda coco_irq_saved+2
 sta 0x010e
 rts
.section .text.coco_irq_entry,"ax",@progbits
.globl coco_irq_entry
coco_irq_entry:
 lda #0x20
 tfr a,dp
 leas -24,s
 ldx #0x2000
 leay ,s
 ldb #24
1:
 lda ,x+
 sta ,y+
 decb
 bne 1b
 lda 0xff02
 jsr coco_irq_callback
 ldx #0x2000
 leay ,s
 ldb #24
2:
 lda ,y+
 sta ,x+
 decb
 bne 2b
 leas 24,s
.globl coco_irq_return
coco_irq_return:
 rti
.section .bss.coco_irq_saved,"aw",@nobits
coco_irq_saved:
 .space 5
