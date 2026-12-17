/* Fault injection only: bypass the process gate around pending-signal reads. */
.section .text.__wrap_coco_os9_signal_take,"ax",@progbits
.globl __wrap_coco_os9_signal_take
__wrap_coco_os9_signal_take:
 pshs x
 lbsr coco_os9_atomic_enter
 pshs b
 clrb
 lbsr coco_os9_atomic_restore
 ldx 1,s
 lbsr __real_coco_os9_signal_take
 pshs x
 ldb 2,s
 lbsr coco_os9_atomic_restore
 puls x
 leas 3,s
 rts
