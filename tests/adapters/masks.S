.section .text.coco_mask_probe,"ax",@progbits
.globl coco_mask_probe
coco_mask_probe:
 pshs cc,y,u
 orcc #0x50
 lda >0xff01
 pshs a
 anda #0xfe
 sta >0xff01
 lda >0xff03
 pshs a
 anda #0xfe
 sta >0xff03
 lda >0xff21
 pshs a
 anda #0xfe
 sta >0xff21
 lda >0xff23
 pshs a
 anda #0xfe
 sta >0xff23
 ldy #mask_table
mask_next:
 ldb ,y+
 stb mask_expected
 tfr b,cc
 jsr coco_critical_enter
 stb mask_outer
 tfr cc,a
 anda #0x50
 cmpa #0x50
 bne mask_bad
 ldd coco_critical_depth
 cmpd #1
 bne mask_bad
 jsr coco_critical_enter
 stb mask_inner
 ldd coco_critical_depth
 cmpd #2
 bne mask_bad
 ldb mask_inner
 jsr coco_critical_restore
 tfr cc,a
 anda #0x50
 cmpa #0x50
 bne mask_bad
 ldd coco_critical_depth
 cmpd #1
 bne mask_bad
 ldb mask_outer
 jsr coco_critical_restore
 tfr cc,a
 anda #0x50
 cmpa mask_expected
 bne mask_bad
 ldd coco_critical_depth
 bne mask_bad
 cmpy #mask_end
 blo mask_next
 ldx #0
 bra mask_finish
mask_bad:
 ldx #1
mask_finish:
 orcc #0x50
 puls a
 sta >0xff23
 puls a
 sta >0xff21
 puls a
 sta >0xff03
 puls a
 sta >0xff01
 puls cc,y,u,pc
.section .rodata.mask_table,"a",@progbits
mask_table: .byte 0,0x10,0x40,0x50
mask_end:
.section .bss.mask_probe,"aw",@nobits
mask_expected: .space 1
mask_outer: .space 1
mask_inner: .space 1
.section .text.coco_source_probe,"ax",@progbits
.globl coco_source_probe
coco_source_probe:
 pshs cc,y,u
 orcc #0x50
 lda >0xff01
 pshs a
 ora #1
 sta >0xff01
 ldx #probe_callback
 jsr coco_vsync_install
 cmpx #3
 beq 1f
 jsr coco_vsync_stop
 puls a
 sta >0xff01
 ldx #1
 puls cc,y,u,pc
1:
 puls a
 sta >0xff01
 lda >0xff21
 pshs a
 ora #1
 sta >0xff21
 ldx #probe_callback
 jsr coco_firq_install
 cmpx #3
 beq 2f
 jsr coco_firq_stop
 puls a
 sta >0xff21
 ldx #2
 puls cc,y,u,pc
2:
 puls a
 sta >0xff21
 ldd >0x010d
 pshs d
 ldd #0x2000
 std >0x010d
 ldx #probe_callback
 jsr coco_vsync_install
 cmpx #2
 beq 3f
 jsr coco_vsync_stop
 puls d
 std >0x010d
 ldx #3
 puls cc,y,u,pc
3:
 puls d
 std >0x010d
 ldx #0
 puls cc,y,u,pc
probe_callback:
 rts
