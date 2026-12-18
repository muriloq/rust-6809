/* CoCo 1/2 public Color BASIC vectors. Preserve Y/U/DP and interrupt masks.
 * BASIC RAM must already be initialized. Never call from interrupt callbacks.
 */
.section .text.coco_basic_putc,"ax",@progbits
.globl coco_basic_putc
coco_basic_putc:
 pshs cc,dp,y,u
 orcc #0x50
 clra
 tfr a,dp
 lda >0x006f
 pshs a
 clr >0x006f
 tfr b,a
 cmpa #10
 bne 1f
 lda #13
1:
 jsr [0xa002]
 puls a
 sta >0x006f
 puls cc,dp,y,u,pc
.section .text.coco_basic_poll,"ax",@progbits
.globl coco_basic_poll
coco_basic_poll:
 pshs cc,dp,y,u
 orcc #0x50
 clra
 tfr a,dp
 jsr [0xa000]
 tfr a,b
 puls cc,dp,y,u,pc
.section .text.coco_basic_joysticks,"ax",@progbits
.globl coco_basic_joysticks
coco_basic_joysticks:
 pshs cc,dp,x,y,u
 orcc #0x50
 clra
 tfr a,dp
 leas -4,s
 lda 0xff01
 sta ,s
 lda 0xff03
 sta 1,s
 lda 0xff23
 sta 2,s
 lda 0xff20
 sta 3,s
 jsr [0xa00a]
 ldx 6,s                        /* saved X: four locals + CC + DP */
 ldd >0x015a
 std ,x
 ldd >0x015c
 std 2,x
 lda #0xff                     /* neutral keyboard strobe, do not read/ack B */
 sta 0xff02
 lda 0xff00
 coma
 anda #3
 sta 4,x
 lda 3,s
 sta 0xff20
 lda 2,s
 sta 0xff23
 lda 1,s
 sta 0xff03
 lda ,s
 sta 0xff01
 leas 4,s
 puls cc,dp,x,y,u,pc

/* Requests use one pointer argument so Rust and Clang agree on the C ABI.
 * Arithmetic request: op, packed lhs[5], packed rhs[5], packed result[5]. */
.section .text.coco_basic_fp_from_i16,"ax",@progbits
.globl coco_basic_fp_from_i16
coco_basic_fp_from_i16:
 pshs cc,dp,y,u
 orcc #0x50
 clra
 tfr a,dp
 pshs x                         /* retain the C ABI request pointer explicitly */
 ldx ,s
 ldd ,x
 jsr $b4f4                     /* GIVABF: D -> FPA0 */
 ldx ,s
 leax 2,x
 jsr $bc35                     /* pack FPA0 at request+2 */
 puls x
 puls cc,dp,y,u,pc

.section .text.coco_basic_fp_to_i16,"ax",@progbits
.globl coco_basic_fp_to_i16
coco_basic_fp_to_i16:
 pshs cc,dp,y,u
 orcc #0x50
 clra
 tfr a,dp
 pshs x                         /* retain input pointer */
 lda <0x42
 pshs a                         /* preserve BASIC VALTYP */
 clr <0x42                     /* INTCNV requires a numeric value */
 ldx 1,s
 jsr $bc14                     /* unpack input into FPA0 */
 jsr $b3ed                     /* INTCNV: FPA0 -> signed D */
 tfr d,x                        /* C ABI returns i16 in X */
 lda ,s
 sta <0x42
 leas 3,s
 puls cc,dp,y,u,pc

.section .text.coco_basic_fp_binary,"ax",@progbits
.globl coco_basic_fp_binary
coco_basic_fp_binary:
 pshs cc,dp,y,u
 orcc #0x50
 clra
 tfr a,dp
 pshs x                         /* retain the C ABI request pointer explicitly */
 ldx ,s                         /* keep request base across ROM calls */
 lda ,x
 cmpa #0
 beq .Lbasic_fp_add
 cmpa #1
 beq .Lbasic_fp_sub
 cmpa #2
 beq .Lbasic_fp_mul
 bra .Lbasic_fp_div
.Lbasic_fp_add:
 ldx ,s
 leax 1,x
 jsr $bc14                     /* lhs -> FPA0 */
 ldx ,s
 leax 6,x
 jsr $bb2f                     /* rhs -> FPA1, exponents in A/B */
 lda <0x5c
 ldb <0x4f
 jsr $b9c5                     /* add FPA0 and FPA1 */
 bra .Lbasic_fp_pack
.Lbasic_fp_sub:
 ldx ,s
 leax 6,x
 jsr $bc14
 ldx ,s
 leax 1,x
 jsr $bb2f
 lda <0x5c
 ldb <0x4f
 jsr $b9bc                     /* subtract FPA0 from FPA1 */
 bra .Lbasic_fp_pack
.Lbasic_fp_mul:
 ldx ,s
 leax 1,x
 jsr $bc14
 ldx ,s
 leax 6,x
 jsr $baca                     /* FPA0 * packed value at X */
 bra .Lbasic_fp_pack
.Lbasic_fp_div:
 ldx ,s
 leax 6,x
 jsr $bc14                     /* denominator -> FPA0 */
 ldx ,s
 leax 1,x
 jsr $bb8f                     /* numerator at X / FPA0 */
.Lbasic_fp_pack:
 ldx ,s
 leax 11,x
 jsr $bc35                     /* pack FPA0 into result */
 puls x
 puls cc,dp,y,u,pc

/* Unary request: op, packed input[5], packed result[5]. op follows the
 * Extended BASIC secondary function table: SIN,COS,TAN,ATN,EXP,LOG,SQR,FIX. */
.section .text.coco_basic_fp_unary,"ax",@progbits
.globl coco_basic_fp_unary
coco_basic_fp_unary:
 pshs cc,dp,y,u
 orcc #0x50
 clra
 tfr a,dp
 pshs x                         /* keep request pointer across BASIC calls */
 ldx ,s
 leax 1,x
 jsr $bc14                     /* packed input -> FPA0 */
 ldx ,s
 lda ,x
 cmpa #0
 beq .Lbasic_fp_sin
 cmpa #1
 beq .Lbasic_fp_cos
 cmpa #2
 beq .Lbasic_fp_tan
 cmpa #3
 beq .Lbasic_fp_atn
 cmpa #4
 beq .Lbasic_fp_exp
 cmpa #5
 beq .Lbasic_fp_log
 cmpa #6
 beq .Lbasic_fp_sqr
 cmpa #7
 beq .Lbasic_fp_fix
 bra .Lbasic_fp_unary_done
.Lbasic_fp_sin:
 clr <0x0a                      /* RELFLG: parser normally clears this */
 jsr $bf78                     /* Color BASIC SIN */
 bra .Lbasic_fp_unary_pack
.Lbasic_fp_cos:
 clr <0x0a
 jsr $8378                     /* ECB COS */
 bra .Lbasic_fp_unary_pack
.Lbasic_fp_tan:
 clr <0x0a
 jsr $8381                     /* ECB TAN */
 bra .Lbasic_fp_unary_pack
.Lbasic_fp_atn:
 jsr $83b0                     /* ECB ATN */
 bra .Lbasic_fp_unary_pack
.Lbasic_fp_exp:
 jsr $84f2                     /* ECB EXP */
 bra .Lbasic_fp_unary_pack
.Lbasic_fp_log:
 jsr $8446                     /* ECB LOG, natural logarithm */
 bra .Lbasic_fp_unary_pack
.Lbasic_fp_sqr:
 jsr $8480                     /* ECB SQR */
 bra .Lbasic_fp_unary_pack
.Lbasic_fp_fix:
 jsr $8524                     /* ECB FIX */
.Lbasic_fp_unary_pack:
 ldx ,s
 leax 6,x
 jsr $bc35                     /* pack result */
.Lbasic_fp_unary_done:
 puls x
 puls cc,dp,y,u,pc
