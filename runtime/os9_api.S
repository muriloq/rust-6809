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
