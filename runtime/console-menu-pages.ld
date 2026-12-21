/* 64 KiB menu: PCLEAR 8 reserves two video pages before BASIC at $3E00.
 * CLEAR 200,&H4BFF leaves the mailbox, glyph caches, font and stack alone. */
ASSERT(__dp_base_addr == 0x6500, "paged console direct page must start at $6500")
ASSERT(ADDR(.text) >= 0x6600, "paged console code overlaps its buffers or stack")
ASSERT(__std_bridge_end <= 0x8000, "paged console ROM bridge must remain below BASIC ROM")
