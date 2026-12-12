/* Keep a second process's data block allocated during MMU relocation tests. */
    .text
    .globl os9_start_padding
    .type os9_start_padding,@function
os9_start_padding:
    pshs y,u
    leax mmu_padding_name,pcr
    leau mmu_padding_params,pcr
    ldy #1
    lda #0x11
    clrb
    swi2
    .byte 3
    bcs mmu_padding_failed
    tfr a,b
    clra
    tfr d,x
    puls y,u,pc
mmu_padding_failed:
    ldx #0
    puls y,u,pc
    .size os9_start_padding,.-os9_start_padding

    .globl os9_stop_padding
    .type os9_stop_padding,@function
os9_stop_padding:
    pshs y,u
    tfr x,d
    tfr b,a
    pshs a
    clrb                           /* signal zero: unconditional termination */
    swi2
    .byte 8                        /* F$Send */
    bcs mmu_padding_stop_failed
    swi2
    .byte 4                        /* F$Wait */
    bcs mmu_padding_stop_failed
    cmpa ,s+
    bne mmu_padding_wrong_child
    ldx #0
    puls y,u,pc
mmu_padding_stop_failed:
    leas 1,s
    lda #1
    tfr d,x
    puls y,u,pc
mmu_padding_wrong_child:
    ldx #0x200
    puls y,u,pc
    .size os9_stop_padding,.-os9_stop_padding

    .globl os9_padding_sleep
    .type os9_padding_sleep,@function
os9_padding_sleep:
    ldx #0
    swi2
    .byte 10                       /* F$Sleep until signalled */
    bra os9_padding_sleep
    .size os9_padding_sleep,.-os9_padding_sleep
mmu_padding_name:
    .ascii "padding\r"
mmu_padding_params:
    .byte 13
