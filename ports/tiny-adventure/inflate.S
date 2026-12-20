/* 6809 C ABI: first argument in X, further words above the return PC.
 * Preserve Y/U and the compiler's DP virtual registers. struct offsets are
 * asserted in inflate.c. Hot bit/Huffman loops use only native registers.
 */
.section .text.tiny_inflate_fast,"ax",@progbits
.globl tiny_inflate_get,tiny_inflate_symbol
/* Bits* in X, count at 2,S. Return the little-endian bit value in X. */
tiny_inflate_get:
 pshs y,u
 ldy 6,s
 ldu #0
 ldd #1
 pshs d
 cmpy #0
 beq 3f
1:
 lbsr tiny_inflate_bit
 bcc 2f
 tfr u,d
 ora ,s
 orb 1,s
 tfr d,u
2:
 lsl 1,s
 rol ,s
 leay -1,y
 bne 1b
3:
 tfr u,x
 leas 2,s
 puls y,u,pc

/* Next bit in carry; preserve X/Y/U/B. */
tiny_inflate_bit:
 tst 11,x
 bne 2f
 pshs u
 ldu ,x
 cmpu 2,x
 bne 1f
 ldu 4,x
 beq 3f
 stu ,x
 ldu 6,x
 stu 2,x
 clr 4,x
 clr 5,x
 ldu ,x
 cmpu 2,x
 beq 3f
1:
 lda ,u+
 stu ,x
 sta 9,x
 lda #8
 sta 11,x
 puls u
2:
 dec 11,x
 lsr 9,x
 rts
3:
 puls u
 lda #1
 sta 13,x
 andcc #$fe
 rts

/* Bits* in X, Tree* at 2,S. Return symbol in X, or $FFFF on failure. */
tiny_inflate_symbol:
 pshs y,u
 ldy 6,s
 ldu 32,y
 pshs u
 leau 32,y
 pshs u
 ldd #0
 pshs d
 pshs d
 /* locals: code, index, end of counts, symbol base; U=first code. */
 leay 2,y
 ldu #0
1:
 lbsr tiny_inflate_bit
 rol 1,s
 rol ,s
 tst 13,x
 bne 4f
 pshs u
 ldd 2,s
 subd ,s
 puls u
 bcs 2f
 cmpd ,y
 blo 3f
2:
 tfr u,d
 addd ,y++
 aslb
 rola
 tfr d,u
 ldd 2,s
 addd -2,y
 std 2,s
 cmpy 4,s
 bne 1b
4:
 ldx #$ffff
 bra 5f
3:
 addd 2,s
 aslb
 rola
 addd 6,s
 tfr d,x
 ldx ,x
5:
 leas 8,s
 puls y,u,pc
