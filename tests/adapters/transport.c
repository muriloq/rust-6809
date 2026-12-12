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
    uint8_t guard;
    for (guard = 0; guard < 16; ++guard) {
        ((volatile uint8_t *)0x3df0)[guard] = 0xa5;
        BOX[16 + guard] = 0x5a;
    }
    BOX[2] = 0; BOX[3] = 0;
    BOX[0] = 0x68; BOX[1] = 0x09;
    /* Keep this breakpoint reachable until inputs arrive. GDB can attach
     * while the marker is being written and miss the first call. */
    do { inputs_ready(); } while (get16(2) == 0);
    result = rust_entry(get16(4), get16(6), get16(8));
    BOX[12] = result >> 24; BOX[13] = result >> 16;
    BOX[14] = result >> 8; BOX[15] = result;
    BOX[10] = BOX[2]; BOX[11] = BOX[3];
    BOX[0] = 0x60; BOX[1] = 0x0d;
    results_ready();
    return 0;
}

/* Freestanding abort is a real trap. It is distinct from the Rust panic marker
 * and cannot satisfy an expected-panic case. Some unoptimized core paths retain
 * an abort reference even when the exceptional branch is not taken. */
__attribute__((noreturn,noinline)) void native_trap(void) {
    BOX[0] = 0xba; BOX[1] = 0xd0;
    for (;;) { __asm__ __volatile__("nop"); }
}
__attribute__((noreturn)) void abort(void) { native_trap(); }
__attribute__((noreturn)) void _exit(int code) { (void)code; native_trap(); }
