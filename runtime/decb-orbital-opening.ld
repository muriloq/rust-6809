OUTPUT_FORMAT(decb-program)
ENTRY(orbital_opening)
SECTIONS { .text 0x2800 : { *(.text) } }
ASSERT(SIZEOF(.text) <= 0x1500, "Orbital Patrol opening exceeds its reserved graphics RAM")
