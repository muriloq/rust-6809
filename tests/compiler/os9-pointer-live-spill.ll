target datalayout = "E-p:16:8-p1:8:8-S8-m:e-i1:8-i8:8-i16:8-i32:8-i64:8-f32:8-f64:8-a:0-n8:16"
target triple = "mc6809-unknown-os9"

define i1 @main(ptr %m.i, i16 %_9.i.i.i.i.i.i, i8 %_0.i.i.i.i.i.i) {
top:
  %args.i.i = alloca [4 x i8], align 2
  %0 = load ptr, ptr %m.i, align 1
  %_0.i.i.i.i.i.i.i.i = getelementptr [4 x i8], ptr %0, i16 %_9.i.i.i.i.i.i
  br label %bb7.i.i.i.i.i

bb7.i.i.i.i.i:                                    ; preds = %bb10.i.i.i.i.i, %top
  %iter.sroa.0.0.i.i.i.i.i3 = phi ptr [ %0, %top ], [ null, %bb10.i.i.i.i.i ]
  %_0.i.i.i1.i.i.i.i.i = icmp eq ptr %iter.sroa.0.0.i.i.i.i.i3, %_0.i.i.i.i.i.i.i.i
  br i1 %_0.i.i.i1.i.i.i.i.i, label %common.ret, label %bb10.i.i.i.i.i

bb10.i.i.i.i.i:                                   ; preds = %bb7.i.i.i.i.i
  switch i8 %_0.i.i.i.i.i.i, label %common.ret [
    i8 1, label %bb7.i.i.i.i.i
    i8 0, label %bb10.i.i.i.i.i.bb7.i.i.i.i13.i_crit_edge
  ]

bb10.i.i.i.i.i.bb7.i.i.i.i13.i_crit_edge:         ; preds = %bb10.i.i.i.i.i
  br label %bb7.i.i.i.i13.i

common.ret:                                       ; preds = %bb27.i, %bb10.i.i.i.i.i, %bb7.i.i.i.i.i
  %common.ret.op = phi i1 [ false, %bb27.i ], [ false, %bb10.i.i.i.i.i ], [ false, %bb7.i.i.i.i.i ]
  ret i1 %common.ret.op

bb7.i.i.i.i13.i:                                  ; preds = %bb7.i.i.i.i13.i, %bb10.i.i.i.i.i.bb7.i.i.i.i13.i_crit_edge
  %_4.i.i.i.i.i20.i.pre.pre.pre = load i32, ptr %0, align 1
  %cond1 = icmp eq i32 %_4.i.i.i.i.i20.i.pre.pre.pre, 0
  br i1 %cond1, label %bb27.i, label %bb7.i.i.i.i13.i

bb27.i:                                           ; preds = %bb7.i.i.i.i13.i
  %1 = call fastcc i1 @_RNvNtCsatCB19z8Ktb_4core3fmt5write(ptr %args.i.i)
  br label %common.ret
}

declare fastcc i1 @_RNvNtCsatCB19z8Ktb_4core3fmt5write(ptr)
