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
