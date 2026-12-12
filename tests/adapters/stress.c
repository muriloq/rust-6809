/* Opaque native barriers and independent ABI probes, compiled separately. */
#include <stdint.h>

volatile uint8_t stress_sink;

void stress_observe(uint8_t *data) { stress_sink = *(volatile uint8_t *)data; }

uint16_t stress_clobber(uint8_t *data, uint16_t length, uint16_t selector) {
    uint16_t i;
    for (i = 0; i < length; ++i) ((volatile uint8_t *)data)[i] = 0xcc;
    return selector;
}

extern uint16_t stress_frame_read(const uint8_t *, const uint8_t *, uint16_t);
uint16_t stress_frame_bridge(uint8_t *data, uint16_t selector) {
    return stress_frame_read(data, data + 129, selector);
}

#ifndef __mc6809__
extern uint16_t stress_stack_callee(uint16_t, uint16_t);
uint16_t stress_stack_probe(uint16_t a, uint16_t b, uint16_t count) {
    while (count--) {
        if (stress_stack_callee(a, b) != (uint16_t)((uint16_t)(a + b) ^ 0x5a5a)) return 0xbadc;
        a = (uint16_t)(a + 0x101);
    }
    return 0x600d;
}
#endif

uint16_t stress_page_check(const uint8_t *p, uint16_t n) {
    return (((uintptr_t)p & 255) + n) > 256;
}

uint16_t stress_identity(uint16_t x) { return x; }
