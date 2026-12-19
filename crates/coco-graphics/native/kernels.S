/* PT: Kernels 6809, ABI de um ponteiro; preservam DP/Y/U.
 * EN: 6809 kernels, one-pointer ABI; preserve DP/Y/U. */
.section .text.coco_gfx_fill,"ax",@progbits
.globl coco_gfx_fill
/* packet: destination:u16, count:u16, byte:u8 */
coco_gfx_fill:
 pshs y,u
 ldu ,x
 ldy 2,x
 beq 4f
 /* U-stack blasting: S stays valid for IRQ/FIRQ and normal calls. */
 tfr y,d
 leau d,u
 ldb 4,x
 tfr b,a
 pshs y
 tfr d,x
 tfr d,y
 ldd ,s
 cmpd #6
 tfr x,d
 blo 2f
1:
 pshu d,x,y
 ldd ,s
 subd #6
 std ,s
 cmpd #6
 tfr x,d
 bhs 1b
2:
 ldy ,s
 beq 3f
2:
 stb ,-u
 leay -1,y
 bne 2b
3:
 leas 2,s
4:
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

.section .text.coco_gfx_mask_runs,"ax",@progbits
.globl coco_gfx_mask_runs
/* packet: destination:u16, bytes:u16, runs:u16, run_bytes:u16, fg:u8,bg:u8.
 * Validate the complete stream before writing. Return X=0/1/2 (OK/input/size).
 * Paint runs backwards, blasting four repeated bytes via U; S remains valid. */
coco_gfx_mask_runs:
 pshs y,u
 ldd 6,x
 lsra
 rorb
 pshs d
 lbcs 8f
 ldu 4,x
 ldy #0
 cmpd #0
 beq 2f
1:
 tst ,u
 lbeq 8f
 tfr y,d
 addb ,u+
 adca #0
 lbcs 8f
 tfr d,y
 leau 1,u
 ldd ,s
 subd #1
 std ,s
 bne 1b
2:
 cmpy 2,x
 lbne 9f
 leas 2,s
 ldu ,x
 ldd 2,x
 leau d,u
 ldy 4,x
 ldd 6,x
 leay d,y
 pshs d
 ldb 8,x
 eorb 9,x
 pshs b
 ldb 9,x
 pshs b
3:
 ldd 2,s
 beq 7f
 subd #2
 std 2,s
 leay -2,y
 clra
 ldb ,y
 pshs d
 ldb 1,y
 andb 3,s
 eorb 2,s
 tfr b,a
 tfr d,x
 ldd ,s
 cmpd #4
 tfr x,d
 blo 5f
4:
 pshu d,x
 ldd ,s
 subd #4
 std ,s
 cmpd #4
 tfr x,d
 bhs 4b
5:
 ldx ,s
 beq 6f
5:
 stb ,-u
 leax -1,x
 bne 5b
6:
 leas 2,s
 bra 3b
7:
 leas 4,s
 ldx #0
 puls y,u,pc
8:
 leas 2,s
 ldx #1
 puls y,u,pc
9:
 leas 2,s
 ldx #2
 puls y,u,pc

.section .text.coco_gfx_sg24_color_rows,"ax",@progbits
.globl coco_gfx_sg24_color_rows
/* Unsafe native helper: packet=(VRAM:u16,attributes:u16), disjoint valid
 * 6144-byte canonical SG24 buffer and 192 attribute bytes (0x80..0xf0).
 * Preserve block masks, including canonical duplicated bits, and DP/Y/U.
 * One color per physical scanline; S remains valid for firmware interrupts. */
coco_gfx_sg24_color_rows:
 pshs y,u
 ldu ,x
 ldy 2,x
 ldx #192
1:
 lda ,y+
 pshs a
 ldb #32
2:
 lda ,u
 anda #15
 ora ,s
 sta ,u+
 decb
 bne 2b
 leas 1,s
 leax -1,x
 bne 1b
 puls y,u,pc
