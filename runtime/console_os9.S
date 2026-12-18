/* Original 6809 C ABI, one pointer argument. Preserve DP/Y/U on every path. */
.text
/* [path,format,color]. Binary graphics-mode request; preserve embedded NULs. */
.globl coco_console_os9_graphics
coco_console_os9_graphics:
 pshs dp,y,u
 ldd 1,x
 pshs d
 lda #15
 pshs a
 lda ,x
 leax ,s
 ldy #3
 swi2
 .byte 0x8a
 leas 3,s
 bcs 3f
 cmpy #3
 bne 2f
 ldx #0
 puls dp,y,u,pc
2:
 ldb #245
1:
 clra
 tfr d,x
 puls dp,y,u,pc
3:
 /* Some CoVDG versions restore D after a failed F$MapBlk, losing its
  * error byte. Carry still signals failure: never turn B=0 into success. */
 tstb
 beq 2b
 bra 1b

/* [path,set,code,A,X_hi,X_lo,Y_hi,Y_lo]. Return X=0 or OS error. */
.globl coco_console_os9_stat
coco_console_os9_stat:
 pshs dp,x,y,u
 lda ,x
 ldb 2,x
 ldy 6,x
 tst 1,x
 bne 1f
 ldx 4,x
 swi2
 .byte 0x8d
 bra 2f
1:
 ldx 4,x
 swi2
 .byte 0x8e
2:
 bcs 3f
 ldu 1,s
 sta 3,u
 stx 4,u
 sty 6,u
 ldx #0
 bra 4f
3:
 clra
 tfr d,x
4:
 puls dp
 leas 2,s
 puls y,u,pc

/* [path,set,options[32]]. Return X=0 or OS error. */
.globl coco_console_os9_options
coco_console_os9_options:
 pshs dp,y,u
 lda ,x
 ldb #0
 tst 1,x
 bne 1f
 leax 2,x
 swi2
 .byte 0x8d
 bra 2f
1:
 leax 2,x
 swi2
 .byte 0x8e
2:
 bcs 3f
 ldx #0
 puls dp,y,u,pc
3:
 clra
 tfr d,x
 puls dp,y,u,pc

/* F$ID then F$GPrDsc into a caller-provided 512-byte buffer. Level 2 only. */
.globl coco_console_os9_process
coco_console_os9_process:
 pshs dp,x,y,u
 swi2
 .byte 0x0c
 ldx 1,s
 swi2
 .byte 0x18
 bcs 1f
 ldx #0
 bra 2f
1:
 clra
 tfr d,x
2:
 puls dp
 leas 2,s
 puls y,u,pc

/* F$ClrBlk: undo only mappings created by this display guard. */
.globl coco_console_os9_unmap
coco_console_os9_unmap:
 pshs dp,y,u
 tfr x,u
 ldb #1
 swi2
 .byte 0x50
 bcs 1f
 ldx #0
 puls dp,y,u,pc
1:
 clra
 tfr d,x
 puls dp,y,u,pc
