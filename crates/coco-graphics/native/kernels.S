/* PT: Kernels 6809, ABI de um ponteiro; preservam DP/Y/U.
 * EN: 6809 kernels, one-pointer ABI; preserve DP/Y/U. */
.section .text.coco_gfx_fill,"ax",@progbits
.globl coco_gfx_fill
/* packet: destination:u16, count:u16, byte:u8 */
coco_gfx_fill:
 pshs y,u
 ldu ,x
 ldy 2,x
 beq 2f
 ldb 4,x
1:
 stb ,u+
 leay -1,y
 bne 1b
2:
 puls y,u,pc

.section .text.coco_gfx_copy,"ax",@progbits
.globl coco_gfx_copy
/* packet: destination:u16, source:u16, count:u16; memmove semantics */
coco_gfx_copy:
 pshs y,u
 ldd 4,x
 beq 5f
 pshs d
 ldu ,x
 ldy 2,x
 pshs y
 cmpu ,s++
 bls 3f
 leau d,u
 leay d,y
1:
 lda ,-y
 sta ,-u
 ldd ,s
 subd #1
 std ,s
 bne 1b
 bra 4f
3:
 lda ,y+
 sta ,u+
 ldd ,s
 subd #1
 std ,s
 bne 3b
4:
 leas 2,s
5:
 puls y,u,pc
