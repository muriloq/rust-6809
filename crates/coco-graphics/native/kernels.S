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

/* Lookup-table palette remap. Full physical buffer, IRQ-safe S stack.
 * Packet: destination:u16, byte_count:u16, table:u16. */
.section .text.coco_gfx_remap,"ax",@progbits
.globl coco_gfx_remap
coco_gfx_remap:
 pshs y,u
 ldu ,x
 ldy 2,x
 beq 2f
 ldx 4,x
 clra
1:
 ldb ,u
 ldb d,x
 stb ,u+
 leay -1,y
 bne 1b
2:
 puls y,u,pc

/* General raw SG transform. Packet: destination:u16, bytes:u16,
 * xor:u8, attribute:u8. All low-nibble patterns retain their exact meaning. */
.section .text.coco_gfx_remap_sg,"ax",@progbits
.globl coco_gfx_remap_sg
coco_gfx_remap_sg:
 pshs y,u
 ldu ,x
 ldy 2,x
 beq 4f
 ldd 4,x
 pshs d
1:
 ldb ,u
 andb #15
 eorb ,s
 beq 2f
 orb 1,s
 bra 3f
2:
 ldb #128
3:
 stb ,u+
 leay -1,y
 bne 1b
 leas 2,s
4:
 puls y,u,pc

/* Canonical SG pairs need only four entries, with no per-byte validation.
 * Packet: destination:u16, bytes:u16, table:u16. */
.section .text.coco_gfx_remap_sg_pairs,"ax",@progbits
.globl coco_gfx_remap_sg_pairs
coco_gfx_remap_sg_pairs:
 pshs y,u
 ldu ,x
 ldy 2,x
 beq 2f
 ldx 4,x
 clra
1:
 ldb ,u
 andb #3
 ldb d,x
 stb ,u+
 leay -1,y
 bne 1b
2:
 puls y,u,pc

/* Native console glyph, one packet pointer in X. S always remains a normal
 * IRQ-safe stack. Source rows are MSB-first; clipping/palette are prevalidated.
 * 0 dst:u16, 2 glyph:u16, 4 stride, 5 glyph_rows, 6 vertical_repeat,
 * 7 bytes_per_row, 8 stride_minus_bytes, 9 kind (0 mono/1 indexed/3 SG/4 SG8),
 * 10 plane_shift, 11 first_mask, 12 last_mask, 13 fg_byte, 14 bg_byte,
 * 15 glyph_mask, 16 bold, 17 decoration (0/1/2), 18 x_mod4, 19 bottom_rows.
 * Locals: packet(2), rows, repeats, bytes, base_plane(2), plane(2), temp,
 *         fg_xor_bg, bg, sg_invert, sg_attribute, stage, spare. */
.section .text.coco_gfx_glyph,"ax",@progbits
.globl coco_gfx_glyph
coco_gfx_glyph:
 pshs y,u
 leas -16,s
 stx ,s
 ldu ,x
 ldy 2,x
 lda 5,x
 sta 2,s
 lda 13,x
 eora 14,x
 sta 10,s
 lda 14,x
 sta 11,s
 lda 13,x
 anda #15
 eora #15
 sta 12,s
 lda 13,x
 ora 14,x
 anda #0xf0
 sta 13,s
 clr 14,s
coco_glyph_source:
 ldx ,s
 lda 2,s
 cmpa 19,x
 bls 9f
 lda ,y+
 bra 8f
9:
 leay 1,y
 clra
8:
 tst 16,x
 beq 1f
 sta 9,s
 lsra
 ora 9,s
1:
 anda 15,x
 ldb 9,x
 cmpb #1
 beq coco_glyph_indexed
 cmpb #4
 beq coco_glyph_tripled
 clrb
 std 5,s
 bra coco_glyph_shift
coco_glyph_indexed:
 sta 9,s
 lsra
 lsra
 lsra
 lsra
 leax coco_gfx_expand4,pcr
 lda a,x
 sta 5,s
 lda 9,s
 anda #15
 lda a,x
 sta 6,s
 bra coco_glyph_shift
coco_glyph_tripled:
 lsra
 lsra
 lsra
 lsla
 tfr a,b
 clra
 leax coco_gfx_triples,pcr
 ldd d,x
 std 5,s
coco_glyph_shift:
 ldx ,s
 lda 10,x
 beq coco_glyph_shift_done
 cmpa #1
 beq coco_glyph_load_shift1
 cmpa #2
 beq coco_glyph_load_shift2
 cmpa #3
 beq coco_glyph_load_shift3
 cmpa #4
 beq coco_glyph_load_shift4
 cmpa #5
 beq coco_glyph_load_shift5
 cmpa #6
 beq coco_glyph_load_shift6
 cmpa #7
 beq coco_glyph_load_shift7
 /* Preserve the generic packet contract for shifts above seven. */
 sta 9,s
 ldd 5,s
coco_glyph_shift_fallback:
 lsra
 rorb
 dec 9,s
 bne coco_glyph_shift_fallback
 std 5,s
 bra coco_glyph_shift_done
coco_glyph_load_shift1:
 ldd 5,s
 bra coco_glyph_fixed_shift1
coco_glyph_load_shift2:
 ldd 5,s
 bra coco_glyph_fixed_shift2
coco_glyph_load_shift3:
 ldd 5,s
 bra coco_glyph_fixed_shift3
coco_glyph_load_shift4:
 ldd 5,s
 bra coco_glyph_fixed_shift4
coco_glyph_load_shift5:
 ldd 5,s
 bra coco_glyph_fixed_shift5
coco_glyph_load_shift6:
 ldd 5,s
 bra coco_glyph_fixed_shift6
coco_glyph_load_shift7:
 ldd 5,s
 bra coco_glyph_fixed_shift7
coco_glyph_fixed_shift7:
 lsra
 rorb
coco_glyph_fixed_shift6:
 lsra
 rorb
coco_glyph_fixed_shift5:
 lsra
 rorb
coco_glyph_fixed_shift4:
 lsra
 rorb
coco_glyph_fixed_shift3:
 lsra
 rorb
coco_glyph_fixed_shift2:
 lsra
 rorb
coco_glyph_fixed_shift1:
 lsra
 rorb
 std 5,s
coco_glyph_shift_done:
 lda 6,x
 sta 3,s
coco_glyph_row:
 ldd 5,s
 std 7,s
 ldx ,s
 lda 7,x
 sta 4,s
 /* X remains the packet throughout the mono/indexed byte loop. */
 lda 9,x
 cmpa #3
 bhs coco_glyph_sg
coco_glyph_byte:
 ldd 7,s
 stb 7,s
 clr 8,s
 anda 10,s
 eora 11,s
 ldb 4,s
 cmpb 7,x
 bne 1f
 ldb 11,x
 bra 2f
1:
 ldb 12,x
2:
 cmpb #255
 beq coco_glyph_mono_store
 /* Ink/old xor identity; A/B and scratch are dead at the loop tail.
  * Framebuffer is private ordinary RAM while painting. */
 eora ,u
 stb 9,s
 anda 9,s
 eora ,u
coco_glyph_mono_store:
 sta ,u+
 dec 4,s
 bne coco_glyph_byte
 bra coco_glyph_row_done
coco_glyph_sg:
 ldd 7,s
 sta 9,s
 aslb
 rola
 aslb
 rola
 std 7,s
 lda 9,s
 lsra
 lsra
 lsra
 lsra
 lsra
 lsra
 leax coco_gfx_pair,pcr
 lda a,x
 eora 12,s
 beq 1f
 ora 13,s
 bra coco_glyph_store
1:
 lda #0x80
coco_glyph_store:
 sta ,u+
coco_glyph_next_byte:
 dec 4,s
 bne coco_glyph_sg
coco_glyph_row_done:
 ldx ,s
 ldb 8,x
 clra
 leau d,u
 lda 14,s
 bne coco_glyph_decoration_done
 dec 3,s
 lbne coco_glyph_row
 dec 2,s
 lbne coco_glyph_source
 lda #1
 sta 14,s
 ldd #0
 std 5,s
 bra coco_glyph_single_row
coco_glyph_decoration_done:
 cmpa #1
 beq coco_glyph_decoration
 cmpa #2
 beq coco_glyph_bottom
 leas 16,s
 puls y,u,pc
coco_glyph_decoration:
 inc 14,s
 lda 17,x
 beq coco_glyph_blank
 cmpa #1
 bne 1f
 ldd #0xffff
 bra coco_glyph_plane_ready
1:
 lda 9,x
 cmpa #1
 bne 2f
 ldd #0xfcfc
 bra coco_glyph_plane_ready
2:
 ldd #0xeeee
 lda 9,x
 cmpa #3
 blo 3f
 lda 18,x
 bita #2
 beq 3f
 ldd #0xbbbb
 bra coco_glyph_plane_ready
3:
 ldd #0xeeee
 bra coco_glyph_plane_ready
coco_glyph_bottom:
 inc 14,s
coco_glyph_blank:
 ldd #0
coco_glyph_plane_ready:
 std 5,s
coco_glyph_single_row:
 lda #1
 sta 3,s
 lbra coco_glyph_row
.section .rodata.coco_gfx_expand4,"a",@progbits
coco_gfx_expand4:
 .byte 0,3,12,15,48,51,60,63,192,195,204,207,240,243,252,255
coco_gfx_pair:
 .byte 0,5,10,15
.globl coco_gfx_triples
coco_gfx_triples:
 .short 0x0,0xe,0x70,0x7e,0x380,0x38e,0x3f0,0x3fe,0x1c00,0x1c0e,0x1c70,0x1c7e,0x1f80,0x1f8e,0x1ff0,0x1ffe,0xe000,0xe00e,0xe070,0xe07e,0xe380,0xe38e,0xe3f0,0xe3fe,0xfc00,0xfc0e,0xfc70,0xfc7e,0xff80,0xff8e,0xfff0,0xfffe

/* Borrowed sprite byte compositor. Packet: dst:u16, src:u16, ANDmask:u16
 * (zero = color key), stride:u8, rows:u8, repeats:u8, shift:u8,
 * kind:u8 (0=1bpp,1=2bpp,3=SG24; bit7=opaque), repeated transparent code:u8.
 * Caller validates complete bounds and whole source bytes. RecolorGroup only.
 * No DP scratch; Y/U and the real interrupt-safe stack are preserved. */
.section .text.coco_gfx_sprite,"ax",@progbits
.globl coco_gfx_sprite
coco_gfx_sprite:
 pshs y,u
 leas -14,s
 ldy ,x
 sty 12,s
 ldu 2,x
 ldd 4,x
 std 10,s
 lda 7,x
 sta 1,s
.Lspr_row:
 lda 6,x
 sta ,s
.Lspr_byte:
 lda ,u+
 sta 3,s
 ldb 10,x
 andb #0x7f
 cmpb #3
 lbeq .Lspr_sg
 tst 10,x
 bmi .Lspr_opaque_occ
 tst 10,s
 bne .Lspr_mask
 tst 11,s
 bne .Lspr_mask
 eora 11,x
 tst 10,x
 beq .Lspr_occ
 sta 5,s
 lsra
 ora 5,s
 anda #0x55
 sta 5,s
 lsla
 ora 5,s
 bra .Lspr_occ
.Lspr_opaque_occ:
 lda #255
 bra .Lspr_occ
.Lspr_mask:
 pshs u
 ldu 12,s
 lda ,u+
 stu 12,s
 puls u
 coma
.Lspr_occ:
 tsta
 lbeq .Lspr_nextbyte
 sta 4,s
 anda 3,s
 clrb
 std 6,s
 lda 4,s
 std 8,s
 ldb 9,x
 lbeq .Lspr_bitmap_ready
 cmpb #1
 lbeq .Lspr_shift_1
 cmpb #2
 lbeq .Lspr_shift_2
 cmpb #3
 lbeq .Lspr_shift_3
 cmpb #4
 lbeq .Lspr_shift_4
 cmpb #5
 lbeq .Lspr_shift_5
 cmpb #6
 lbeq .Lspr_shift_6
 cmpb #7
 lbeq .Lspr_shift_7
.Lspr_shift_1:
 ldd 6,s
 lsra
 rorb
 std 6,s
 ldd 8,s
 lsra
 rorb
 std 8,s
 lbra .Lspr_bitmap_ready
.Lspr_shift_2:
 ldd 6,s
 lsra
 rorb
 lsra
 rorb
 std 6,s
 ldd 8,s
 lsra
 rorb
 lsra
 rorb
 std 8,s
 lbra .Lspr_bitmap_ready
.Lspr_shift_3:
 ldd 6,s
 lsra
 rorb
 lsra
 rorb
 lsra
 rorb
 std 6,s
 ldd 8,s
 lsra
 rorb
 lsra
 rorb
 lsra
 rorb
 std 8,s
 lbra .Lspr_bitmap_ready
.Lspr_shift_4:
 lda 6,s
 ldb #16
 mul
 std 6,s
 lda 8,s
 ldb #16
 mul
 std 8,s
 lbra .Lspr_bitmap_ready
.Lspr_shift_5:
 lda 6,s
 ldb #8
 mul
 std 6,s
 lda 8,s
 ldb #8
 mul
 std 8,s
 lbra .Lspr_bitmap_ready
.Lspr_shift_6:
 ldb 6,s
 clra
 aslb
 rola
 aslb
 rola
 std 6,s
 ldb 8,s
 clra
 aslb
 rola
 aslb
 rola
 std 8,s
 lbra .Lspr_bitmap_ready
.Lspr_shift_7:
 ldb 6,s
 clra
 aslb
 rola
 std 6,s
 ldb 8,s
 clra
 aslb
 rola
 std 8,s
 lbra .Lspr_bitmap_ready
.Lspr_bitmap_ready:
 pshs y
 lda 8,x
 sta 4,s  /* local repeat at old offset 2 */
.Lspr_bitmap_repeat:
 lda 10,s /* mask high */
 beq .Lspr_bitmap_second
 coma
 anda ,y
 ora 8,s /* data high */
 sta ,y
.Lspr_bitmap_second:
 lda 11,s
 beq .Lspr_bitmap_nextrepeat
 coma
 anda 1,y
 ora 9,s
 sta 1,y
.Lspr_bitmap_nextrepeat:
 leay 32,y
 dec 4,s
 bne .Lspr_bitmap_repeat
 puls y
 lbra .Lspr_nextbyte
.Lspr_sg:
 tst 10,x
 lbmi .Lspr_sg_opaque
 anda #15
 lbeq .Lspr_nextbyte
 lda 8,x
 sta 2,s
 pshs y
 tst 9,x
 bne .Lspr_sg_odd
.Lspr_sg_aligned:
 lda ,y
 anda #15
 ora 5,s  /* source at old offset 3 */
 sta ,y
 leay 32,y
 dec 4,s
 bne .Lspr_sg_aligned
 bra .Lspr_sg_done
.Lspr_sg_odd:
 lda 5,s
 anda #10
 beq .Lspr_sg_right
 lda ,y
 anda #15
 ora #5
 sta 7,s
 lda 5,s
 anda #0xf0
 ora 7,s
 sta ,y
.Lspr_sg_right:
 lda 5,s
 anda #5
 beq .Lspr_sg_odd_next
 lda 1,y
 anda #15
 ora #10
 sta 7,s
 lda 5,s
 anda #0xf0
 ora 7,s
 sta 1,y
.Lspr_sg_odd_next:
 leay 32,y
 dec 4,s
 bne .Lspr_sg_odd
.Lspr_sg_done:
 puls y
 lbra .Lspr_nextbyte
.Lspr_sg_opaque:
 lda 8,x
 sta 2,s
 pshs y
 tst 9,x
 bne .Lspr_opaque_odd
.Lspr_opaque_aligned:
 lda 5,s
 anda #15
 bne .Lspr_opaque_nonblack
 lda #128
 bra .Lspr_opaque_store
.Lspr_opaque_nonblack:
 lda 5,s
.Lspr_opaque_store:
 sta ,y
 leay 32,y
 dec 4,s
 bne .Lspr_opaque_aligned
 bra .Lspr_opaque_done
.Lspr_opaque_odd:
 lda 5,s
 anda #10
 beq .Lspr_opaque_clear_right
 lda ,y
 anda #15
 ora #5
 sta 7,s
 lda 5,s
 anda #0xf0
 ora 7,s
 bra .Lspr_opaque_store_right
.Lspr_opaque_clear_right:
 lda ,y
 anda #0xfa
 bita #15
 bne .Lspr_opaque_store_right
 lda #128
.Lspr_opaque_store_right:
 sta ,y
 lda 5,s
 anda #5
 beq .Lspr_opaque_clear_left
 lda 1,y
 anda #15
 ora #10
 sta 7,s
 lda 5,s
 anda #0xf0
 ora 7,s
 bra .Lspr_opaque_store_left
.Lspr_opaque_clear_left:
 lda 1,y
 anda #0xf5
 bita #15
 bne .Lspr_opaque_store_left
 lda #128
.Lspr_opaque_store_left:
 sta 1,y
 leay 32,y
 dec 4,s
 bne .Lspr_opaque_odd
.Lspr_opaque_done:
 puls y
.Lspr_nextbyte:
 leay 1,y
 dec ,s
 lbne .Lspr_byte
 ldb 8,x
 lda #32
 mul
 addd 12,s
 std 12,s
 tfr d,y
 dec 1,s
 lbne .Lspr_row
 leas 14,s
 puls y,u,pc
