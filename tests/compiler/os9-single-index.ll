target triple = "mc6809-unknown-os9"
declare void @consume(ptr)
define void @aligned_pointer_store(ptr %out, ptr %value) {
  %slot = alloca [4 x i8], align 2
  store ptr %value, ptr %out, align 1
  call void @consume(ptr %slot)
  ret void
}

; The callee address and first pointer argument cannot both occupy X when
; the OS-9 data base and a realigned frame reserve U and Y.
define i16 @aligned_indirect_call(ptr %callee, ptr %argument) {
  %slot = alloca [4 x i8], align 2
  call void @consume(ptr %slot)
  %result = call i16 %callee(ptr %argument)
  ret i16 %result
}

; Both the loaded pointer and the advanced source remain live.
define ptr @aligned_pointer_advance(ptr %src, ptr %out) {
  %slot = alloca [4 x i8], align 2
  %value = load ptr, ptr %src, align 1
  %next = getelementptr i8, ptr %src, i16 2
  store ptr %next, ptr %out, align 1
  call void @consume(ptr %slot)
  ret ptr %value
}

; Auto-increment must not force a second index value while the original
; destination remains live for later field accesses.
define void @aligned_word_copy(ptr %src, ptr %dst) {
  %slot = alloca [4 x i8], align 2
  %a = load i16, ptr %src, align 1
  store i16 %a, ptr %dst, align 1
  %second = getelementptr i8, ptr %dst, i16 2
  store i16 %a, ptr %second, align 1
  %third = getelementptr i8, ptr %dst, i16 4
  store i16 %a, ptr %third, align 1
  call void @consume(ptr %slot)
  ret void
}
