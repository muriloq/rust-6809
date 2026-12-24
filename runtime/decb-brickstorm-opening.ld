OUTPUT_FORMAT(decb-program)
ENTRY(brickstorm_opening)
SECTIONS {
 .text 0x2800 : { *(.text) }
 .opening_score 0x4400 : { *(.opening_score) }
}
ASSERT(SIZEOF(.text) <= 0x1500, "Brickstorm opening exceeds its graphics RAM overlay")
ASSERT(SIZEOF(.opening_score) <= 0x600, "Opening score overlaps the black handoff page at $4A00")
