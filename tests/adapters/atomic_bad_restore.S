/* Fault injection: corrupt the saved FIRQ mask only in this test executable. */
.section .text.__wrap_coco_critical_restore,"ax",@progbits
.globl __wrap_coco_critical_restore
__wrap_coco_critical_restore:
 eorb #0x40
 jmp __real_coco_critical_restore
