/* Independently known 6809 instruction timing and stack-depth controls. */
 .text
 .globl main
main:
 clr 0xffd6
 clr 0xffd8
 clr 0x3e02
 clr 0x3e03
 lda #0x68
 sta 0x3e00
 lda #9
 sta 0x3e01
 .globl calibration_ready
calibration_ready:
 ldd 0x3e02
 beq calibration_ready
 lbsr clock_nop1
 lbsr clock_nop10
 lbsr clock_loop
 lbsr stack_depth
 lbsr resource_bitmap
 rts
 .globl clock_nop1
clock_nop1:
 nop
 rts
 .globl clock_nop10
clock_nop10:
 .rept 10
 nop
 .endr
 rts
 .globl clock_loop
clock_loop:
 ldb #10
1:
 nop
 decb
 bne 1b
 rts
 .globl stack_depth
stack_depth:
 pshs y,u
 leas -129,s
 leas 129,s
 puls y,u,pc
 .globl resource_bitmap
resource_bitmap:
 lda #0xff
 sta 0x3e20
 clr 0x3e20
 rts
