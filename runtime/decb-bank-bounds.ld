/* RAM-only code may occupy ROM's address range only with the banked gates. */
ASSERT(__bss_end <= 0xfe00, "banked DECB exceeds application RAM below $fe00")
ASSERT(__std_bridge_end < 0x8000, "banked firmware gate escaped low RAM")
