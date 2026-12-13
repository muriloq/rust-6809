/* Independently check positions, not merely a commutative checksum. */
 .text
 .globl combinations_words
 .type combinations_words,@function
combinations_words:
 pshs x,y
 ldy 20,s
 clr ,y
 ldd ,s
 eora 6,s
 eorb 7,s
 cmpd 10,s
 bne combinations_bad
 ldd 6,s
 eora 8,s
 eorb 9,s
 cmpd 12,s
 bne combinations_bad
 ldd ,s
 eora 8,s
 eorb 9,s
 cmpd 14,s
 bne combinations_bad
 ldd ,s
 addd 8,s
 cmpd 16,s
 bne combinations_bad
 ldd 6,s
 subd 8,s
 cmpd 18,s
 bne combinations_bad
 ldd ,s
 eora 6,s
 eorb 7,s
 eora 8,s
 eorb 9,s
 eora 10,s
 eorb 11,s
 eora 12,s
 eorb 13,s
 eora 14,s
 eorb 15,s
 eora 16,s
 eorb 17,s
 eora 18,s
 eorb 19,s
 tfr d,x
 bra combinations_return
combinations_bad:
 inc ,y
 ldx #0
combinations_return:
 leas 2,s
 puls y,pc
 .size combinations_words,.-combinations_words
