/* Supplement the existing DECB script; LOADM has no BSS load record. */
ASSERT(__bss_end <= 0x8000, "DECB BSS exceeds writable CoCo RAM below BASIC ROM ($8000)")
