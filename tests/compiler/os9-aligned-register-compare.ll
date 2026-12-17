; O0 loaded pointer comparison with unrelated values live across the join.
; Volatile load deliberately forbids folding the pointer into the comparison.
target datalayout = "E-p:16:8-p1:8:8-S8-m:e-i1:8-i8:8-i16:8-i32:8-i64:8-f32:8-f64:8-a:0-n8:16"
target triple = "mc6809-unknown-os9"
define i16 @aligned_register_compare(i16 %a, i16 %b, ptr %expected, ptr %slot) {
entry:
  %frame = alloca [288 x i8], align 16
  store volatile i16 %a, ptr %frame, align 16
  %actual = load volatile ptr, ptr %slot, align 1
  %equal = icmp eq ptr %expected, %actual
  %add = add i16 %a, %b
  %sub = sub i16 %a, %b
  %result = select i1 %equal, i16 %add, i16 %sub
  ret i16 %result
}
