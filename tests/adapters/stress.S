/* X=first word, subsequent words at 2,S and 4,S. U remains fixed on OS-9. */
    .text
    .globl stress_stack_probe
    .type stress_stack_probe,@function
stress_stack_probe:
    pshs y,u
    leas -12,s
    stx 2,s
    ldd 18,s
    std 4,s
    ldd 20,s
    std 6,s
    tfr s,y
    sty ,y
    stu 8,y
    ldd 6,y
    beq stress_stack_success
stress_stack_loop:
    ldd 2,y
    addd 4,y
    eora #0x5a
    eorb #0x5a
    std 10,y
    ldd 4,y
    pshs d
    ldx 2,y
    lbsr stress_stack_callee
    leas 2,s
    cmpx 10,y
    bne stress_stack_fail
    tfr s,d
    cmpd ,y
    bne stress_stack_fail
    cmpu 8,y
    bne stress_stack_fail
    ldd 2,y
    addd #0x101
    std 2,y
    ldd 6,y
    subd #1
    std 6,y
    bne stress_stack_loop
stress_stack_success:
    ldx #0x600d
    bra stress_stack_return
stress_stack_fail:
    ldx #0xbadc
stress_stack_return:
    tfr y,s
    leas 12,s
    puls y,u,pc
    .size stress_stack_probe,.-stress_stack_probe
