/* Foreground glyph helper uses same 5x7 to PMODE4 row packet as Wobble. */
.section .text.tiny_footer,"ax",@progbits
.globl tiny_footer_glyph
tiny_footer_glyph:
 pshs y,u
 ldu ,x
 ldy 2,x
 ldx 4,x
 ldb ,y+
 lsrb
 lsrb
 clra
 ldd d,x
 ora ,u
 sta ,u
 orb 1,u
 stb 1,u
 leau 32,u
 ldb ,y+
 lsrb
 lsrb
 clra
 ldd d,x
 ora ,u
 sta ,u
 orb 1,u
 stb 1,u
 leau 32,u
 ldb ,y+
 lsrb
 lsrb
 clra
 ldd d,x
 ora ,u
 sta ,u
 orb 1,u
 stb 1,u
 leau 32,u
 ldb ,y+
 lsrb
 lsrb
 clra
 ldd d,x
 ora ,u
 sta ,u
 orb 1,u
 stb 1,u
 leau 32,u
 ldb ,y+
 lsrb
 lsrb
 clra
 ldd d,x
 ora ,u
 sta ,u
 orb 1,u
 stb 1,u
 leau 32,u
 ldb ,y+
 lsrb
 lsrb
 clra
 ldd d,x
 ora ,u
 sta ,u
 orb 1,u
 stb 1,u
 leau 32,u
 ldb ,y+
 lsrb
 lsrb
 clra
 ldd d,x
 ora ,u
 sta ,u
 orb 1,u
 stb 1,u
 /* PSHS/PULS encode register masks and preserve both registers. */
 puls u,y,pc

/* Foreground only: no raster waits, DAC writes or IRQ state changes.
 * Packet X: destination+1, 40 cells, indexed font, four 64-byte tables.
 * Locals after PSHS: phase 0,S; remaining 1,S; tables 2,S; font 4,S.
 * Glyph body saves Y/U, shifting these local offsets by four bytes. */
.section .text.tiny_footer_row,"ax",@progbits
.globl tiny_footer_row
tiny_footer_row:
 pshs d,x,y,u
 ldy 2,x
 ldu ,x
 ldd 4,x
 pshs d
 ldx 6,x
 pshs x
 clra
 ldb #40
 pshs d
.Lfooter_cell:
 ldb ,y+
 cmpb #32
 lbls .Lfooter_skip
 pshs y,u
 subb #32
 lda #7
 mul
 addd 8,s
 tfr d,y
 clra
 ldb 4,s
 addd 6,s
 tfr d,x
 ldb ,y+
 clra
 ldd d,x
 ora ,u
 sta ,u
 orb 1,u
 stb 1,u
 leau 32,u
 ldb ,y+
 clra
 ldd d,x
 ora ,u
 sta ,u
 orb 1,u
 stb 1,u
 leau 32,u
 ldb ,y+
 clra
 ldd d,x
 ora ,u
 sta ,u
 orb 1,u
 stb 1,u
 leau 32,u
 ldb ,y+
 clra
 ldd d,x
 ora ,u
 sta ,u
 orb 1,u
 stb 1,u
 leau 32,u
 ldb ,y+
 clra
 ldd d,x
 ora ,u
 sta ,u
 orb 1,u
 stb 1,u
 leau 32,u
 ldb ,y+
 clra
 ldd d,x
 ora ,u
 sta ,u
 orb 1,u
 stb 1,u
 leau 32,u
 ldb ,y+
 clra
 ldd d,x
 ora ,u
 sta ,u
 orb 1,u
 stb 1,u
 puls y,u
.Lfooter_skip:
 lda ,s
 adda #64
 sta ,s
 cmpa #64
 beq .Lfooter_same_byte
 leau 1,u
.Lfooter_same_byte:
 dec 1,s
 lbne .Lfooter_cell
 leas 6,s
 puls d,x,y,u,pc
