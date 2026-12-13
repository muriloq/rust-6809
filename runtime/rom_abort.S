/* Freestanding fatal exit: no BASIC services or OS calls. */
.section .text.rom_abort,"ax",@progbits
.globl abort
.globl _exit
.globl rom_abort
abort:
_exit:
rom_abort:
 orcc #0x50
1:
 bra 1b
