; Regression: outgoing stack arguments must not alias aligned local spills.
target triple = "mc6809-unknown-unknown"
declare ptr @native_fill(ptr, i8, i16)
define i32 @aligned_call(i8 %byte, i16 %count) {
entry:
  %buffer = alloca [32 x i8], align 16
  %pointer = call ptr @native_fill(ptr %buffer, i8 %byte, i16 %count)
  %value = load volatile i32, ptr %pointer, align 1
  ret i32 %value
}
