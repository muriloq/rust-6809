.text
.globl main
main:
 leax buffer,pc
 rts
.bss
buffer:
.space 0x4100
