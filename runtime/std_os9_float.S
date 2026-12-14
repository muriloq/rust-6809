/* Original 6809 compiler-rt ABI: X points to an i32/f32/f64 result;
 * floating operands are copied on the hardware stack. Y/U are preserved. */
.macro CMP_GROUP suffix, size
.section .text.coco_cmp\suffix,"ax",@progbits
.globl __cmp\suffix, __lt\suffix, __le\suffix, __eq\suffix, __ne\suffix
__cmp\suffix:
__lt\suffix:
__le\suffix:
__eq\suffix:
__ne\suffix:
 lda #\size
 clrb
 lbra coco_compare_entry
.section .text.coco_gt\suffix,"ax",@progbits
.globl __gt\suffix, __ge\suffix
__gt\suffix:
__ge\suffix:
 lda #\size
 ldb #1
 lbra coco_compare_entry
.section .text.coco_unord\suffix,"ax",@progbits
.globl __unord\suffix
__unord\suffix:
 lda #\size
 ldb #2
 lbra coco_compare_entry
.endm
CMP_GROUP sf2,4
CMP_GROUP df2,8

.section .text.coco_compare_entry,"ax",@progbits
coco_compare_entry:
 pshs u,y,x,d
 leay 10,s
 tfr a,b
 clra
 leau d,y
 pshs d
 pshs u
 tfr y,x
 lbsr coco_std_fp_compare
 leas 4,s
 ldb 1,s
 cmpb #2
 bne 1f
 cmpx #2
 bne 2f
 ldd #1
 bra 5f
2:
 clra
 clrb
 bra 5f
1:
 cmpx #2
 bne 4f
 cmpb #1
 beq 3f
 ldd #1
 bra 5f
3:
 ldd #-1
 bra 5f
4:
 tfr x,d
5:
 ldx 2,s
 std 2,x
 tsta
 bmi 6f
 clra
 clrb
 bra 7f
6:
 ldd #-1
7:
 std ,x
 leas 2,s
 puls x,y,u,pc

.macro UNARY name,size,operation,mask
.section .text.\name,"ax",@progbits
.weak \name
\name:
 pshs u,y,x
 leay 8,s
 lda ,y+
 \operation #\mask
 sta ,x+
 ldb #(\size-1)
1:
 lda ,y+
 sta ,x+
 decb
 bne 1b
 puls x,y,u,pc
.endm
UNARY __negsf2,4,eora,0x80
UNARY __negdf2,8,eora,0x80
UNARY __abssf2,4,anda,0x7f
UNARY __absdf2,8,anda,0x7f
