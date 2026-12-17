target triple = "mc6809-unknown-decb"

define i8 @atomic_i8(ptr %p, i8 %value) {
entry:
  fence seq_cst
  fence syncscope("singlethread") seq_cst
  %loaded = load atomic i8, ptr %p seq_cst, align 1
  store atomic i8 %value, ptr %p seq_cst, align 1
  %x = atomicrmw xchg ptr %p, i8 %value seq_cst
  %a = atomicrmw add ptr %p, i8 %value seq_cst
  %s = atomicrmw sub ptr %p, i8 %value seq_cst
  %b = atomicrmw and ptr %p, i8 %value seq_cst
  %o = atomicrmw or ptr %p, i8 %value seq_cst
  %q = atomicrmw xor ptr %p, i8 %value seq_cst
  %n = atomicrmw nand ptr %p, i8 %value seq_cst
  %c = cmpxchg ptr %p, i8 %n, i8 %value seq_cst seq_cst, align 1
  %old = extractvalue { i8, i1 } %c, 0
  %sum = add i8 %loaded, %x
  %sum2 = add i8 %sum, %a
  %sum3 = add i8 %sum2, %s
  %sum4 = add i8 %sum3, %b
  %sum5 = add i8 %sum4, %o
  %sum6 = add i8 %sum5, %q
  %sum7 = add i8 %sum6, %old
  ret i8 %sum7
}

define i16 @atomic_i16(ptr %p, i16 %value) {
entry:
  fence seq_cst
  fence syncscope("singlethread") seq_cst
  %loaded = load atomic i16, ptr %p seq_cst, align 2
  store atomic i16 %value, ptr %p seq_cst, align 2
  %x = atomicrmw xchg ptr %p, i16 %value seq_cst
  %a = atomicrmw add ptr %p, i16 %value seq_cst
  %s = atomicrmw sub ptr %p, i16 %value seq_cst
  %b = atomicrmw and ptr %p, i16 %value seq_cst
  %o = atomicrmw or ptr %p, i16 %value seq_cst
  %q = atomicrmw xor ptr %p, i16 %value seq_cst
  %n = atomicrmw nand ptr %p, i16 %value seq_cst
  %c = cmpxchg ptr %p, i16 %n, i16 %value seq_cst seq_cst, align 2
  %old = extractvalue { i16, i1 } %c, 0
  %sum = add i16 %loaded, %x
  %sum2 = add i16 %sum, %a
  %sum3 = add i16 %sum2, %s
  %sum4 = add i16 %sum3, %b
  %sum5 = add i16 %sum4, %o
  %sum6 = add i16 %sum5, %q
  %sum7 = add i16 %sum6, %old
  ret i16 %sum7
}
