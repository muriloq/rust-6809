target triple = "mc6809-unknown-decb"

; GlobalISel emits this shape for a bit-test switch on a four-case enum (such
; as Result's discriminant). The i4 amount must be widened before selection.
define i1 @shift_amount_i4(i4 %count) {
entry:
  %bits = lshr i4 -7, %count
  %flag = trunc i4 %bits to i1
  ret i1 %flag
}
