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
    puls y,pc
    .size os9_locations,.-os9_locations
