/* Small direct OS-9 Level I/II calls, original implementation, C ABI X result. */
.text
.globl coco_os9_pid
coco_os9_pid:
 pshs y,u
 swi2
 .byte 0x0c /* F$ID: A=process ID, Y=user ID */
 tfr a,b
 clra
 tfr d,x
 puls y,u,pc
.globl coco_os9_sleep
coco_os9_sleep:
 pshs y,u
 swi2
 .byte 0x0a /* F$Sleep: X=ticks; Rust adapter rejects zero */
 puls y,u,pc
.globl coco_os9_time
coco_os9_time:
 pshs y,u
 swi2
 .byte 0x15 /* F$Time: X=6-byte output buffer */
 bcs 1f
 ldx #0
 puls y,u,pc
1:
 clra
 tfr d,x
 puls y,u,pc
/* I$GetStt SS.Ready: never touch IRQ masks or the PIA in user mode.
 * X=path, result X=0 not ready, 1 ready, 0x100|OS error otherwise. */
.globl coco_os9_ready
coco_os9_ready:
 pshs dp,y,u
 tfr x,d
 tfr b,a
 ldb #1
 swi2
 .byte 0x8d
 bcs 1f
 ldx #1
 puls dp,y,u,pc
1:
 cmpb #0xf6
 bne 2f
 ldx #0
 puls dp,y,u,pc
2:
 lda #1
 tfr d,x
 puls dp,y,u,pc
/* X points to [path,side,buttons,x_hi,x_lo,y_hi,y_lo]. SS.Joy is
 * driver-dependent; unsupported/error returns propagate to Rust unchanged. */
.globl coco_os9_joystick
coco_os9_joystick:
 pshs dp,x,y,u
 lda ,x
 pshs a
 ldb 1,x
 clra
 tfr d,x
 puls a
 ldb #0x13
 swi2
 .byte 0x8d
 bcs 1f
 pshs a,x,y
 ldu 6,s /* five temporary bytes + saved DP, then original X */
 sta 2,u
 stx 3,u
 sty 5,u
 leas 5,s
 ldx #0
 bra 2f
1:
 clra
 tfr d,x
2:
 puls dp
 leas 2,s
 puls y,u,pc
