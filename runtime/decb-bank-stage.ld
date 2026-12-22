OUTPUT_FORMAT(decb-program)
ENTRY(std_bank_stage)
__stage_address = DEFINED(__coco_stage_address) ? __coco_stage_address : 0x2500;
SECTIONS { .text __stage_address : { *(.text) } }
ASSERT(SIZEOF(.text) <= 0x100, "bank staging gate exceeds reserved page")
