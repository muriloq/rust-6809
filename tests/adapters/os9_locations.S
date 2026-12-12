/* Independent snapshot of process storage, DP, S, and relocated code. */
    .text
    .globl os9_locations
    .type os9_locations,@function
os9_locations:
    pshs y
    stu ,x
    tfr dp,a
    sta 2,x
    sts 3,x
    leay _start,pcr
    sty 5,x
#ifdef OS9_COCO3
    /* GIME MMU task-one registers. Upper two bits are floating bus bits. */
    ldd 0xffa8
    anda #63
    andb #63
    std 7,x
    ldd 0xffaa
    anda #63
    andb #63
    std 9,x
    ldd 0xffac
    anda #63
    andb #63
    std 11,x
    ldd 0xffae
    anda #63
    andb #63
    std 13,x
#endif
    puls y,pc
    .size os9_locations,.-os9_locations
