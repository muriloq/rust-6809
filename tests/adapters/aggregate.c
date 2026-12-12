#include <stdint.h>
struct Pair { uint8_t tag; uint16_t value; };
extern struct Pair rust_aggregate(struct Pair);

uint32_t c_aggregate(uint16_t a, uint16_t b) {
    struct Pair original = {(uint8_t)a, b};
    struct Pair result = rust_aggregate(original);
    return ((uint32_t)original.value << 16) | result.value;
}
