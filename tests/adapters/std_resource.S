 .text
 .globl coco_profile_begin,coco_profile_end,coco_profile_ready
coco_profile_begin:
 lda #0x5a
 sta 0xff7d
 rts
coco_profile_end:
 lda #0x5b
 sta 0xff7d
 rts
coco_profile_ready:
 lda #0x5c
 sta 0xff7d
 rts
