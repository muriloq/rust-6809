target triple = "mc6809-unknown-none"
@payload = global i16 0
@flag = global i8 0
define i16 @compiler_fence_probe(i16 %value) {
 store i16 %value, ptr @payload
 fence syncscope("singlethread") release
 store i8 1, ptr @flag
 fence syncscope("singlethread") acquire
 %loaded = load i16, ptr @payload
 fence syncscope("singlethread") acq_rel
 store i16 %loaded, ptr @payload
 fence syncscope("singlethread") seq_cst
 ret i16 %loaded
}
