OUTPUT_FORMAT(decb-program)
ENTRY(std_bank_stage)
SECTIONS { .text 0x2500 : { *(.text) } }
ASSERT(SIZEOF(.text) <= 0x100, "bank staging gate exceeds reserved page")
