target triple = "mc6809-unknown-decb"
define internal void @unreachable_leaf(ptr sret([4 x i8]) align 1 %out, ptr %input) "nonreentrant" {
  %length = getelementptr i8, ptr %input, i16 2
  %n = load i16, ptr %length, align 1
  %half = lshr i16 %n, 1
  %odd = and i16 %n, 1
  store i16 %half, ptr %out, align 1
  %tail = getelementptr i8, ptr %out, i16 2
  store i16 %odd, ptr %tail, align 1
  ret void
}
