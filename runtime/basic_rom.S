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
