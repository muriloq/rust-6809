/* CoCo cartridge entry. BASIC may launch us; nothing below calls BASIC. */
    .section .text.cartridge_start,"ax",@progbits
    .globl _start
_start:
    orcc #0x50
    lds #0x3d00
    lda #0x20
    tfr a,dp
#ifdef ROM_TEST_POISON
    /* Regression adapter: prove data-copy and BSS-zeroing replace RAM bytes. */
    ldx #__data_start
    lda #0x5a
1:
    cmpx #__bss_end
    beq 2f
    sta ,x+
    bra 1b
2:
#endif
    jsr __do_zero_bss
    jsr __do_copy_data
    ldx #0x3500
    lda #0xa5
3:
    sta ,x+
    cmpx #0x3510
    bne 3b
    jsr main
    .globl rom_complete
rom_complete:
    bra rom_complete

    .text
    .globl __do_zero_bss
__do_zero_bss:
    ldx #0x2000
4:
    clr ,x+
    cmpx #0x2100
    bne 4b
    ldx #__bss_start
5:
    cmpx #__bss_end
    beq 6f
    clr ,x+
    bra 5b
6:
    rts

    .globl __do_copy_data
__do_copy_data:
    ldx #__data_load
    ldy #__data_start
7:
    cmpy #__data_end
    beq 8f
    lda ,x+
    sta ,y+
    bra 7b
8:
    rts
