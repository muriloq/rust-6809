/* Bounded PackBits decoder, MIT OR Apache-2.0.
 * C ABI: X points to {source, size, tail, tail_size, output, capacity}, all
 * 16-bit fields. Sources and output must not overlap. Returns X=0/$FFFF.
 * Supports literals, runs and $80 no-ops, including trailing no-ops. Exactly
 * capacity bytes must be produced. Y/U and compiler DP registers are kept.
 */
.section .text.tiny_rle,"ax",@progbits
.globl tiny_rle
tiny_rle:
 pshs y,u
 leas -8,s
 /* locals: tail start, tail end, output end, current input end. */
 ldd 4,x
 std ,s
 addd 6,x
 bcs tiny_rle_bad
 std 2,s
 ldu 8,x
 tfr u,d
 addd 10,x
 bcs tiny_rle_bad
 std 4,s
 ldd ,x
 addd 2,x
 bcs tiny_rle_bad
 std 6,s
 ldx ,x
tiny_rle_next:
 cmpu 4,s
 beq tiny_rle_done
 bsr tiny_rle_byte
 bcs tiny_rle_bad
 tsta
 bmi tiny_rle_run
 tfr a,b
 incb
tiny_rle_literal:
 bsr tiny_rle_byte
 bcs tiny_rle_bad
 cmpu 4,s
 bhs tiny_rle_bad
 sta ,u+
 decb
 bne tiny_rle_literal
 bra tiny_rle_next
tiny_rle_run:
 cmpa #$80
 beq tiny_rle_next
 nega
 tfr a,b
 incb
 bsr tiny_rle_byte
 bcs tiny_rle_bad
tiny_rle_repeat:
 cmpu 4,s
 bhs tiny_rle_bad
 sta ,u+
 decb
 bne tiny_rle_repeat
 bra tiny_rle_next
tiny_rle_done:
 bsr tiny_rle_byte
 bcs tiny_rle_ok
 cmpa #$80
 beq tiny_rle_done
tiny_rle_bad:
 ldx #$ffff
 bra tiny_rle_return
tiny_rle_ok:
 ldx #0
tiny_rle_return:
 leas 8,s
 puls y,u,pc

/* Next byte in A, carry set on EOF; preserve B/X source cursor otherwise. */
tiny_rle_byte:
 cmpx 8,s
 blo 1f
 ldx 2,s
 beq 2f
 ldy 4,s
 sty 8,s
 clr 2,s
 clr 3,s
 cmpx 8,s
 bhs 2f
1:
 lda ,x+
 andcc #$fe
 rts
2:
 orcc #1
 rts
