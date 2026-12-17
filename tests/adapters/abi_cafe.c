#include <stdint.h>

enum { CAPACITY = 4096 };
volatile uint8_t abi_trace[CAPACITY];
volatile uint16_t abi_trace_used;
volatile uint16_t abi_done;
volatile uint8_t abi_fault;
extern void do_test(void);

static void record(uint8_t kind, uint8_t side, uint16_t index,
                   const uint8_t *value, uint16_t size) {
    uint16_t pos = abi_trace_used;
    if (abi_fault)
        return;
    if (side > 1) {
        abi_fault = 1;
        return;
    }
    if (pos > CAPACITY - 6 || size > CAPACITY - 6 - pos) {
        abi_fault = 2;
        return;
    }
    abi_trace[pos++] = kind;
    abi_trace[pos++] = side;
    abi_trace[pos++] = (uint16_t)index >> 8;
    abi_trace[pos++] = (uint8_t)index;
    abi_trace[pos++] = (uint16_t)size >> 8;
    abi_trace[pos++] = (uint8_t)size;
    for (uint16_t i = 0; i < (uint16_t)size; ++i)
        abi_trace[pos++] = value[i];
    abi_trace_used = pos;
}

void abi_set_func(uint8_t side, uint16_t index) {
    record(0, side, index, 0, 0);
}
void abi_write_val(uint8_t side, uint16_t index, const uint8_t *value, uint16_t size) {
    record(1, side, index, value, size);
}
__attribute__((noreturn)) void abi_panic(void) {
    for (;;) {
        /* The debugger stops at the function entry. */
    }
}

int main(void) {
    do_test();
    abi_done = 0x600d;
    return 0;
}
