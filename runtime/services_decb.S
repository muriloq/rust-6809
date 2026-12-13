/* Original 6809 only. C ABI. Firmware sector call and abort-to-BASIC. */
.text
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
.bss
.globl coco_exit_status
coco_exit_status:
 .space 2
