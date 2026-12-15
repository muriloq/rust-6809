/* Original 6809. C ABI byte argument/result in B. No firmware calls. */
.section .text.coco_critical_enter,"ax",@progbits
.globl coco_critical_enter
coco_critical_enter:
 tfr cc,b
 pshs b
 orcc #0x50
 ldd coco_critical_depth
 addd #1
 std coco_critical_depth
 puls b
 rts
.section .text.coco_critical_restore,"ax",@progbits
.globl coco_critical_restore
coco_critical_restore:
 pshs b
 orcc #0x50
 ldd coco_critical_depth
 subd #1
 std coco_critical_depth
 puls b
 tfr b,cc
 rts
.section .text.coco_interrupt_masks,"ax",@progbits
.globl coco_interrupt_masks
coco_interrupt_masks:
 tfr cc,b
 andb #0x50
 rts

.section .bss.coco_critical_depth,"aw",@nobits
.globl coco_critical_depth
coco_critical_depth:
 .space 2
