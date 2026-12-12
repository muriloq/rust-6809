/* Runtime transport only. Test computation is compiled from shared Rust bodies. */
#include <stdint.h>

#define BOX ((volatile uint8_t *)0x3e00)
extern uint32_t rust_entry(uint16_t, uint16_t, uint16_t);

__attribute__((noinline)) void inputs_ready(void) { __asm__ __volatile__("nop"); }
__attribute__((noinline)) void results_ready(void) { __asm__ __volatile__("nop"); }

static uint16_t get16(uint8_t offset) {
    return ((uint16_t)BOX[offset] << 8) | BOX[offset + 1];
}

int main(void) {
    uint32_t result;
    BOX[2] = 0; BOX[3] = 0;
    BOX[0] = 0x68; BOX[1] = 0x09;
    inputs_ready();
    /* XRoar can finish booting before GDB attaches. Wait for real inputs. */
    while (get16(2) == 0) { }
    result = rust_entry(get16(4), get16(6), get16(8));
    BOX[12] = result >> 24; BOX[13] = result >> 16;
    BOX[14] = result >> 8; BOX[15] = result;
    BOX[10] = BOX[2]; BOX[11] = BOX[3];
    BOX[0] = 0x60; BOX[1] = 0x0d;
    results_ready();
    return 0;
}
