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
 ldy #256
 clr $ffdf
1:
 lda ,x+
 sta ,u+
 leay -1,y
 bne 1b
 clr $ffde
 puls cc,d,dp,x,y,u,pc
