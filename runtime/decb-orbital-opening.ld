OUTPUT_FORMAT(decb-program)
ENTRY(orbital_opening)
SECTIONS { .text 0x2800 : { *(.text) } }
ASSERT(SIZEOF(.text) <= 0x100, "Orbital Patrol opening exceeds its reserved page")
