/* PCLEAR 8 reserves exactly $0E00..$3DFF, leaving firmware workspace intact.
 * BASIC program starts at $3E00; CLEAR 200,$43FF bounds its stack/variables.
 * $4400..$4BFF lookup tables, $4C00 mailbox, $4D00 DP, $4E00 code. */
__coco_graphics_front = 0x0e00;
__coco_graphics_back = 0x2600;
__coco_graphics_buffer_bytes = 6144;
ASSERT(__coco_graphics_front + __coco_graphics_buffer_bytes <= __coco_graphics_back, "graphics buffers overlap")
ASSERT(__coco_graphics_back + __coco_graphics_buffer_bytes == 0x3e00, "graphics buffers overlap BASIC")
SECTIONS { .coco_lut 0x4400 : { __coco_lut_start = .; *(.coco_lut.*) __coco_lut_end = .; } } INSERT BEFORE .dp;
ASSERT(__coco_lut_end <= 0x4c00, "lookup tables overlap diagnostic mailbox")
ASSERT(ADDR(.text) >= 0x4e00, "double buffer application overlaps BASIC/stack/mailbox")
