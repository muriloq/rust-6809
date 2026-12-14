/* Original MC6809 only. i64 sret ABI: X=result, 2,S dividend, 10,S divisor.
 * Dispatch preserves the SDK generic implementation for every other divisor.
 * Each radix-256 step has n=256*r+byte <=2559, r<10. Its initial digit is
 * min(255, floor(n*205/2048)); it is exact or one too large. One subtraction
 * and correction give n=10*q+r, 0<=r<10. Three hardware MULs per byte.
 * Copy all input bytes before output so overlapping argument/result storage
 * is safe. Preserve X/Y/U and DP; no global scratch and no 6309 instructions.
 */
.section .text.__udivdi3,"ax",@progbits
.globl __udivdi3
.type __udivdi3,@function
__udivdi3:
 pshs d
 ldd 12,s
 bne 1f
 ldd 14,s
 bne 1f
 ldd 16,s
 bne 1f
 ldd 18,s
 cmpd #10
 bne 1f
 puls d
 lbra __coco_udivdi10
1:
 puls d
 lbra __coco_generic_udivdi3
.size __udivdi3,.-__udivdi3

.section .text.__coco_udivdi10,"ax",@progbits
.globl __coco_udivdi10
.type __coco_udivdi10,@function
__coco_udivdi10:
 pshs u,y,x
 leas -16,s
 ldd 24,s
 std 8,s
 ldd 26,s
 std 10,s
 ldd 28,s
 std 12,s
 ldd 30,s
 std 14,s
 leay 8,s
 clr ,s
 ldb #8
 stb 6,s
2:
 lda ,s
 ldb ,y+
 tfr d,u
 lda #205
 mul
 sta 4,s
 lda #205
 ldb ,s
 mul
 addb 4,s
 adca #0
 lsra
 rorb
 lsra
 rorb
 lsra
 rorb
 cmpd #256
 bne 3f
 ldd #255
3:
 std 2,s
 lda 3,s
 ldb #10
 mul
 std 4,s
 tfr u,d
 subd 4,s
 bpl 4f
 addd #10
 dec 3,s
4:
 stb ,s
 ldb 3,s
 stb ,x+
 dec 6,s
 bne 2b
 leas 16,s
 puls x,y,u,pc
.size __coco_udivdi10,.-__coco_udivdi10
