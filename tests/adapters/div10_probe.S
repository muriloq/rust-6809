/* u16 probe(const u64 *n, u8 *out). Independent C-ABI caller of compiler-rt. */
.text
.globl coco_div10_probe
.type coco_div10_probe,@function
coco_div10_probe:
 pshs u,y,x,dp
 leas -26,s
 ldd ,x
 std ,s
 ldd 2,x
 std 2,s
 ldd 4,x
 std 4,s
 ldd 6,x
 std 6,s
 clra
 clrb
 std 8,s
 std 10,s
 std 12,s
 ldd #10
 std 14,s
 sts 24,s
 ldy #0x5a39
 ldu #0x79a5
 leax 16,s
 lbsr __udivdi3
 tfr s,d
 cmpd 24,s
 bne 1f
 cmpy #0x5a39
 bne 1f
 cmpu #0x79a5
 bne 1f
 tfr dp,a
 cmpa 26,s
 bne 1f
 clra
 clrb
 bra 2f
1:
 ldd #1
2:
 std 24,s
 ldx 35,s
 ldd 16,s
 std ,x
 ldd 18,s
 std 2,x
 ldd 20,s
 std 4,x
 ldd 22,s
 std 6,x
 ldx 24,s
 leas 26,s
 puls dp
 leas 2,s
 puls y,u,pc
.size coco_div10_probe,.-coco_div10_probe
