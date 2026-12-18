/* Opt-in CoCo 1/2 standalone DECB console layout. BASIC must reserve the
 * region before LOADM: PCLEAR 7:CLEAR 200,&H3EFF. No BASIC program/variables
 * may occupy these pages while the console owns them. Code/DP/stack retain
 * the existing DECB layout. These symbols do not allocate application BSS. */
__coco_console_framebuffer = 0x0e00;
__coco_console_framebuffer_end = 0x2600;
__coco_console_canvas = 0x2600;
__coco_console_canvas_end = 0x3800;
ASSERT((__coco_console_framebuffer & 511) == 0, "console framebuffer is not SAM aligned")
ASSERT(__coco_console_framebuffer_end <= __coco_console_canvas, "console buffers overlap")
ASSERT(__coco_console_canvas_end <= 0x3d00, "console canvas overlaps transport/DP/stack guards")
ASSERT(ADDR(.text) >= 0x4000, "console low RAM overlaps program text")
