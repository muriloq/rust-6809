/* MC6809 direct-page aliases adapted from LLVM-MC6809's DECB linker script.
 * SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
 * Physical cartridge is 16 KiB; $FF00-$FFFF is CoCo I/O/vector space.
 */
ENTRY(_start)
MEMORY {
    ram (rw) : ORIGIN = 0x2000, LENGTH = 0x1500
    rom (rx) : ORIGIN = 0xc000, LENGTH = 0x3f00
}
__dp_base = 0x20;
__dp_base_addr = 0x2000;
PROVIDE(__rc0  = __dp_base_addr + 0x00);
PROVIDE(__rc1  = __dp_base_addr + 0x01);
PROVIDE(__rc2  = __dp_base_addr + 0x02);
PROVIDE(__rc3  = __dp_base_addr + 0x03);
PROVIDE(__rc4  = __dp_base_addr + 0x04);
PROVIDE(__rc5  = __dp_base_addr + 0x05);
PROVIDE(__rc6  = __dp_base_addr + 0x06);
PROVIDE(__rc7  = __dp_base_addr + 0x07);
PROVIDE(__rs0  = __dp_base_addr + 0x08);
PROVIDE(__rs1  = __dp_base_addr + 0x0A);
PROVIDE(__rs2  = __dp_base_addr + 0x0C);
PROVIDE(__rs3  = __dp_base_addr + 0x0E);
PROVIDE(__rs0hi = __rs0); PROVIDE(__rs0lo = __rs0 + 1);
PROVIDE(__rs1hi = __rs1); PROVIDE(__rs1lo = __rs1 + 1);
PROVIDE(__rs2hi = __rs2); PROVIDE(__rs2lo = __rs2 + 1);
PROVIDE(__rs3hi = __rs3); PROVIDE(__rs3lo = __rs3 + 1);
PROVIDE(__rc8  = __dp_base_addr + 0x10);
PROVIDE(__rc9  = __dp_base_addr + 0x11);
PROVIDE(__rc10 = __dp_base_addr + 0x12);
PROVIDE(__rc11 = __dp_base_addr + 0x13);
PROVIDE(__rc12 = __dp_base_addr + 0x14);
PROVIDE(__rc13 = __dp_base_addr + 0x15);
PROVIDE(__rc14 = __dp_base_addr + 0x16);
PROVIDE(__rc15 = __dp_base_addr + 0x17);
SECTIONS {
    .text 0xc000 : {
        KEEP(*(.text.cartridge_start))
        *(.text .text.*)
        *(.rodata .rodata.*)
    } > rom
    .data 0x2100 : AT(ADDR(.text) + SIZEOF(.text)) {
        __data_start = .;
        *(.data .data.*)
        __data_end = .;
    } > ram
    __data_load = LOADADDR(.data);
    .dp 0x2000 (NOLOAD) : {
        . += 0x18;
        *(.dp.bss .dp.bss.*)
        . = MAX(., 0x2100);
    } > ram
    .bss (ADDR(.data) + SIZEOF(.data)) (NOLOAD) : {
        __bss_start = .;
        *(.bss .bss.*) *(COMMON)
        __bss_end = .;
    } > ram
    .unsupported_dp : { *(.dp.data .dp.data.* .dp.rodata .dp.rodata.*) } > ram
    .rom_padding 0xfeff : { BYTE(0xff) } > rom
    ASSERT(SIZEOF(.unsupported_dp) == 0, "initialized direct-page data is not supported by cartridge startup")
    ASSERT(SIZEOF(.dp) <= 256, "cartridge direct page overflow")
    ASSERT(__bss_end <= 0x3500, "cartridge RAM overlaps stack guard")
    ASSERT(__data_load + SIZEOF(.data) <= 0xfeff, "cartridge code/data exceed ROM window")
    /DISCARD/ : { *(.comment) *(.note*) *(.eh_frame*) *(.debug*) }
}
