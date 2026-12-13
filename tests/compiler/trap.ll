; Regression: custom legalization must handle an operand-free trap without
; reading a nonexistent destination register while considering wide arithmetic.
target triple = "mc6809-unknown-unknown"
declare void @llvm.trap()
define void @trap_only() {
 call void @llvm.trap()
 unreachable
}
