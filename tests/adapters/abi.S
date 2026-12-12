/* Independent physical ABI oracle: X=first u16, B=first u8,
 * next u16 at 2,S; Y and U are callee-saved. */
    .text
    .globl asm_mix
    .type asm_mix,@function
asm_mix:
    pshs y,u
    pshs b
    tfr x,d
    addd 7,s
    addb ,s
    adca #0
    tfr d,x
    leas 1,s
    puls y,u,pc
    .size asm_mix,.-asm_mix

    .globl asm_preserve
    .type asm_preserve,@function
asm_preserve:
    pshs y,u
    ldd 6,s
    pshs d
    ldy #0x1357
#ifndef __os9__
    ldu #0x2468
#endif
#ifdef __os9__
    lbsr rust_callee                 /* module loads at an arbitrary address */
#else
    jsr rust_callee
#endif
    leas 2,s
    cmpy #0x1357
    bne 1f
#ifdef __os9__
    cmpu 2,s                       /* OS-9's process data base stays fixed */
#else
    cmpu #0x2468
#endif
    bne 1f
    puls y,u,pc
1:
    ldx #0xbad
    puls y,u,pc
    .size asm_preserve,.-asm_preserve
