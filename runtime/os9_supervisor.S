/* Independent OS-9 process/exit-status oracle. Original 6809 only. */
    .text
    .globl os9_run_child
    .type os9_run_child,@function
os9_run_child:
    pshs y,u
    leax child_name,pcr
    leau child_params,pcr
    ldy #child_params_end-child_params
    lda #0x11
    clrb
    swi2
    .byte 3                         /* F$Fork */
    bcs fork_failed
    pshs a
    swi2
    .byte 4                         /* F$Wait: A=PID, B=exit status */
    bcs wait_failed
    cmpa ,s+
    bne wrong_child
    clra
    tfr d,x
    puls y,u,pc
wait_failed:
    leas 1,s
fork_failed:
    lda #1
    tfr d,x
    puls y,u,pc
wrong_child:
    ldx #0x200
    puls y,u,pc
    .size os9_run_child,.-os9_run_child
child_name:
    .ascii "regression\r"
child_params:
#ifdef OS9_TEST_PARAMS
    .ascii OS9_TEST_PARAMS
#endif
    .byte 13
child_params_end:

    .globl os9_load_padding
    .type os9_load_padding,@function
os9_load_padding:
    pshs y,u
    leax padding_name,pcr
    lda #0x11
    swi2
    .byte 1                         /* F$Load returns the module in U */
    bcs load_failed
    tfr u,x
    puls y,u,pc
load_failed:
    ldx #0
    puls y,u,pc
    .size os9_load_padding,.-os9_load_padding

    .globl os9_release_padding
    .type os9_release_padding,@function
os9_release_padding:
    pshs u
    tfr x,u
    swi2
    .byte 2                         /* F$UnLink */
    puls u,pc
    .size os9_release_padding,.-os9_release_padding
padding_name:
    .ascii "padding\r"
