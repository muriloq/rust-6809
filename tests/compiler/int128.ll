; Native signed widening and arithmetic helper selection regressions.
target triple = "mc6809-unknown-unknown"
declare i128 @llvm.abs.i128(i128, i1 immarg)
define i128 @widen16(i16 %x) {
 %r=sext i16 %x to i128
 ret i128 %r
}
define i128 @widen64(i64 %x) {
 %r=sext i64 %x to i128
 ret i128 %r
}
define i128 @absolute(i128 %x) {
 %r=call i128 @llvm.abs.i128(i128 %x,i1 false)
 ret i128 %r
}
define i128 @wide_multiply(i128 %x,i128 %y) {
 %r=mul i128 %x,%y
 ret i128 %r
}
