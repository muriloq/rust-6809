; Optimized boolean packing uses internal i24 values. Keep the public ABI at
; native Rust's fixed-width i32, so this tests shift selection, not an i24 ABI.
target triple = "mc6809-unknown-unknown"
define i32 @odd_shift(i32 %value, i8 %n) {
 %x = trunc i32 %value to i24
 %a = zext i8 %n to i24
 %valid = and i24 %a, 23
 %r = lshr i24 %x, %valid
 %out = zext i24 %r to i32
 ret i32 %out
}
