; Regression: core float formatting exposed unlegalized G_XOR s15.
; This tests an integer legalizer rule, independently of floating-point support.
target triple = "mc6809-unknown-decb"

define i16 @and_computed_words(i16 %a, i16 %b) {
  %x = add i16 %a, %b
  %y = sub i16 %a, %b
  %out = and i16 %x, %y
  ret i16 %out
}

declare i64 @llvm.umulh.i64(i64, i64)
declare i64 @llvm.smulh.i64(i64, i64)
declare {i16, i1} @llvm.uadd.with.overflow.i16(i16, i16)

define i1 @overflow_return(i16 %a, i16 %b) {
  %pair = call {i16, i1} @llvm.uadd.with.overflow.i16(i16 %a, i16 %b)
  %flag = extractvalue {i16, i1} %pair, 1
  ret i1 %flag
}

define i1 @overflow_phi(i16 %a, i16 %b, i1 %condition) {
entry:
  %pair = call {i16, i1} @llvm.uadd.with.overflow.i16(i16 %a, i16 %b)
  %flag = extractvalue {i16, i1} %pair, 1
  br i1 %condition, label %left, label %right
left:
  br label %exit
right:
  br label %exit
exit:
  %selected = phi i1 [false, %left], [%flag, %right]
  ret i1 %selected
}

define i64 @wide_unsigned_high(i64 %a, i64 %b) {
  %high = call i64 @llvm.umulh.i64(i64 %a, i64 %b)
  ret i64 %high
}

define i64 @wide_signed_high(i64 %a, i64 %b) {
  %high = call i64 @llvm.smulh.i64(i64 %a, i64 %b)
  ret i64 %high
}

define i16 @odd_xor(i16 %a, i16 %b) {
  %x = trunc i16 %a to i15
  %y = trunc i16 %b to i15
  %z = xor i15 %x, %y
  %out = zext i15 %z to i16
  ret i16 %out
}

define i16 @odd_compare(i16 %a, i16 %b) {
  %x = trunc i16 %a to i15
  %y = trunc i16 %b to i15
  %same = icmp slt i15 %x, %y
  %out = zext i1 %same to i16
  ret i16 %out
}

define i16 @odd_freeze() {
  %x = freeze i15 poison
  %out = zext i15 %x to i16
  ret i16 %out
}

define i16 @odd_phi(i1 %condition, i16 %a, i16 %b) {
entry:
  br i1 %condition, label %left, label %right
left:
  %x = trunc i16 %a to i15
  br label %exit
right:
  %y = trunc i16 %b to i15
  br label %exit
exit:
  %selected = phi i15 [%x, %left], [%y, %right]
  %out = zext i15 %selected to i16
  ret i16 %out
}
