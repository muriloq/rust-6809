; Reduced from the valid shared collections_tree O2 regression.
; A realigned OS-9 frame leaves only X; fold the spilled left pointer.
target datalayout = "E-p:16:8-p1:8:8-S8-m:e-i1:8-i8:8-i16:8-i32:8-i64:8-f32:8-f64:8-a:0-n8:16"
target triple = "mc6809-unknown-os9"

define i1 @main(i16 %_9.i.i.i.i.i.i, i8 %_0.i.i.i.i.i.i, ptr %0) {
top:
  %args.i.i.sroa.0 = alloca i8, align 2
  br label %bb7.i.i.i.i.i

bb7.i.i.i.i.i:                                    ; preds = %bb10.i.i.i.i.i, %top
  %iter.sroa.0.0.i.i.i.i.i3 = phi ptr [ %0, %top ], [ null, %bb10.i.i.i.i.i ]
  %_0.i.i.i.i.i.i.i.i = getelementptr [4 x i8], ptr %0, i16 %_9.i.i.i.i.i.i
  %_0.i.i.i1.i.i.i.i.i = icmp eq ptr %iter.sroa.0.0.i.i.i.i.i3, %_0.i.i.i.i.i.i.i.i
  br i1 %_0.i.i.i1.i.i.i.i.i, label %common.ret, label %bb10.i.i.i.i.i

bb10.i.i.i.i.i:                                   ; preds = %bb7.i.i.i.i.i
  switch i8 %_0.i.i.i.i.i.i, label %common.ret [
    i8 1, label %bb7.i.i.i.i.i
    i8 0, label %bb11.i.i
  ]

common.ret:                                       ; preds = %bb11.i.i, %bb10.i.i.i.i.i, %bb7.i.i.i.i.i
  %common.ret.op = phi i1 [ false, %bb11.i.i ], [ false, %bb10.i.i.i.i.i ], [ false, %bb7.i.i.i.i.i ]
  ret i1 %common.ret.op

bb11.i.i:                                         ; preds = %bb10.i.i.i.i.i
  %args.i.i.sroa.0.0.args.i.i.sroa.0.0.args.i.i.sroa.0.0. = load volatile i1, ptr %args.i.i.sroa.0, align 2
  br label %common.ret
}
