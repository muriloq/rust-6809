; Rust's defined saturating casts and a truncating store from i32 to i16.
define i32 @sat_signed(double %x) {
 %r = call i32 @llvm.fptosi.sat.i32.f64(double %x)
 ret i32 %r
}
define i32 @sat_unsigned(float %x) {
 %r = call i32 @llvm.fptoui.sat.i32.f32(float %x)
 ret i32 %r
}
define void @trunc_store(ptr %p, i32 %x) {
 %v = trunc i32 %x to i16
 store i16 %v, ptr %p, align 1
 ret void
}
declare i32 @llvm.fptosi.sat.i32.f64(double)
declare i32 @llvm.fptoui.sat.i32.f32(float)
define i32 @load24(ptr %p) {
 %v = load i24, ptr %p, align 1
 %r = zext i24 %v to i32
 ret i32 %r
}
define void @store24(ptr %p,i32 %x) {
 %v = trunc i32 %x to i24
 store i24 %v, ptr %p, align 1
 ret void
}
