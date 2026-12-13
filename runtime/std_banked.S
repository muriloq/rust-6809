/* 64 KiB Disk BASIC profile. Every instruction executed with ROM enabled
 * lives below $8000. The original CRT, DECB format and BASIC EXEC are retained.
 * The extra LBSR makes both normal CRT return and coco_service_exit return
 * through the same ROM/CC restoration trampoline. */
.section .text.std_bridge,"ax",@progbits
.globl std_banked_start
std_banked_start:
 tfr cc,a
 sta std_banked_cc,pc
 orcc #$50
 ldx $c006
 stx std_banked_vars,pc
 clr $ffdf
 lbsr _start
.globl std_banked_resume
std_banked_resume:
 clr $ffde
 lda std_banked_cc,pc
 tfr a,cc
 rts
.globl coco_decb_transfer
coco_decb_transfer:
 pshs cc,d,dp,x,y,u
 clra
 tfr a,dp
 ldx [$c006]
 jsr [$c004]
 puls cc,d,dp,x,y,u,pc
.globl coco_service_exit
coco_service_exit:
 stx coco_exit_status,pc
 lda __decb_entry_dp,pc
 tfr a,dp
 lds __decb_entry_sp,pc
 rts
.section .data.std_bridge,"aw",@progbits
.globl std_banked_vars
std_banked_vars: .word 0
std_banked_cc: .byte 0
.globl coco_exit_status
coco_exit_status: .word 0
