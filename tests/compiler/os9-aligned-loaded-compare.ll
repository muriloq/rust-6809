; Regression: U is OS-9 data, Y is the aligned frame, only X can index.
; Both pointer arguments are valid runtime inputs; the aligned store is defined.
target datalayout = "E-p:16:8-p1:8:8-S8-m:e-i1:8-i8:8-i16:8-i32:8-i64:8-f32:8-f64:8-a:0-n8:16"
target triple = "mc6809-unknown-os9"
define i1 @aligned_loaded_pointer_compare(ptr %left, ptr %slot, i16 %input) {
entry:
  %frame = alloca [288 x i8], align 16
  store volatile i16 %input, ptr %frame, align 16
  %right = load ptr, ptr %slot, align 1
  %equal = icmp eq ptr %left, %right
  ret i1 %equal
}
