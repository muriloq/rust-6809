; GlobalISel callbr outputs must be captured on every outgoing edge.
target triple = "mc6809-unknown-none"

define i16 @goto_void(i8 %a) {
entry:
  callbr void asm sideeffect "bita #1\0Albne ${1:l}", "{a},!i,~{cc}"(i8 %a)
      to label %fall [label %taken]
fall:
  ret i16 90
taken:
  ret i16 91
}

define i16 @goto_physical(i16 %a) {
entry:
  %value = callbr i16 asm sideeffect "addd #37\0Abita #1\0Albne ${2:l}", "={d},0,!i,~{cc}"(i16 %a)
      to label %fall [label %taken]
fall:
  ret i16 %value
taken:
  %adjusted = xor i16 %value, 1234
  ret i16 %adjusted
}

define i16 @goto_virtual(i16 %a) {
entry:
  %value = callbr i16 asm sideeffect "lea${0} 3,${0}\0Acmp${0} #32768\0Albhs ${2:l}", "=a,0,!i,~{cc}"(i16 %a)
      to label %fall [label %taken]
fall:
  ret i16 %value
taken:
  %adjusted = xor i16 %value, 1234
  ret i16 %adjusted
}

define i16 @goto_shared_default(i16 %a, i1 %choose) {
entry:
  br i1 %choose, label %run, label %join
run:
  %value = callbr i16 asm sideeffect "addd #37\0Abita #1\0Albne ${2:l}", "={d},0,!i,~{cc}"(i16 %a)
      to label %join [label %taken]
join:
  %result = phi i16 [42, %entry], [%value, %run]
  ret i16 %result
taken:
  ret i16 %value
}

define i16 @goto_duplicate(i16 %a) {
entry:
  %value = callbr i16 asm sideeffect "addd #37\0Abita #1\0Albne ${2:l}\0Abita #2\0Albne ${3:l}", "={d},0,!i,!i,~{cc}"(i16 %a)
      to label %join [label %join, label %join]
join:
  ret i16 %value
}

define i16 @goto_multiple(i8 %a, i8 %b) {
entry:
  %pair = callbr {i8, i8} asm sideeffect "inca\0Aincb\0Abita #1\0Albne ${4:l}", "={a},={b},0,1,!i,~{cc}"(i8 %a, i8 %b)
      to label %fall [label %taken]
fall:
  %lo = extractvalue {i8, i8} %pair, 1
  %wide = zext i8 %lo to i16
  ret i16 %wide
taken:
  %hi = extractvalue {i8, i8} %pair, 0
  %other = zext i8 %hi to i16
  ret i16 %other
}

define i16 @goto_loop(i16 %a) {
entry:
  br label %loop
loop:
  %current = phi i16 [%a, %entry], [%next, %again]
  %value = callbr i16 asm sideeffect "addd #1\0Abita #1\0Albne ${2:l}", "={d},0,!i,~{cc}"(i16 %current)
      to label %done [label %again]
again:
  %next = add i16 %value, 1
  br label %loop
done:
  ret i16 %value
}

; The Localizer must not sink incoming PHI constants below INLINEASM_BR.
define i32 @goto_phi_values(i8 %a, i1 %choose) {
entry:
  br i1 %choose, label %run, label %other
run:
  callbr void asm sideeffect "bita #1\0Albne ${1:l}", "{a},!i,~{cc}"(i8 %a)
      to label %fall [label %join]
fall:
  br label %join
other:
  br label %join
join:
  %value = phi i32 [91, %run], [90, %fall], [0, %other]
  ret i32 %value
}
