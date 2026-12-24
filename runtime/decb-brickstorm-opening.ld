OUTPUT_FORMAT(decb-program)
ENTRY(brickstorm_opening)
SECTIONS { .text 0x2800 : { *(.text) } }
ASSERT(SIZEOF(.text) <= 0x1500, "Brickstorm opening exceeds framebuffer overlay RAM")
