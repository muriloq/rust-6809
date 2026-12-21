/* A bounded 256-byte copy gate called by the existing Disk BASIC random-file
 * reader. Source descriptor is firmware-owned RAM; destination is a validated
 * application load record. Parameters: $26f0=source, $26f2=destination. */
.text
.globl std_bank_stage
std_bank_stage:
 pshs cc,d,dp,x,y,u
 orcc #$50
 ldx $26f0
 ldu $26f2
#ifdef COCO_PACKED_STAGE
 /* Each record ends with 0. 1..127 copies literals; $80..$FF copies
  * 3..66 bytes with an 8-bit offset or 4..67 bytes with a 16-bit
  * offset. Keep U across records. */
 clr $ffdf
.Ltoken:
 ldb ,x+
 beq .Ldone
 bmi .Lmatch
.Lliteral:
 lda ,x+
 sta ,u+
 decb
 bne .Lliteral
 bra .Ltoken
.Lmatch:
 cmpb #0xc0
 bhs .Llong
 andb #63
 addb #3
 pshs b
 clra
 ldb ,x+
 coma
 comb
 bra .Ldistance
.Llong:
 andb #63
 addb #4
 pshs b
 ldd ,x++
.Ldistance:
 leay d,u
 puls b
.Lback:
 lda ,y+
 sta ,u+
 decb
 bne .Lback
 bra .Ltoken
.Ldone:
 stu $26f2
#else
 ldy #256
 clr $ffdf
1:
 lda ,x+
 sta ,u+
 leay -1,y
 bne 1b
#endif
 clr $ffde
 puls cc,d,dp,x,y,u,pc
