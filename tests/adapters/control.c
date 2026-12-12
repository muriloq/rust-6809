/* Toolchain/loader control only; never counted as a Rust execution case. */
#include <stdint.h>
uint32_t rust_entry(uint16_t a, uint16_t b, uint16_t c) {
    return (uint32_t)a + b + c;
}
