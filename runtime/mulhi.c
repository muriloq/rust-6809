/* High halves of 64x64 products using existing 64-bit runtime operations.
 * Each partial product/addition fits in uint64_t; no 128-bit operation occurs.
 * Keep this implementation out of the optimization that creates UMULH itself.
 */
#include <stdint.h>

__attribute__((noinline,optnone))
uint64_t __rust6809_umulh64(uint64_t a, uint64_t b) {
    uint64_t a0 = (uint32_t)a, a1 = a >> 32;
    uint64_t b0 = (uint32_t)b, b1 = b >> 32;
    uint64_t w0 = a0 * b0;
    uint64_t t = a1 * b0 + (w0 >> 32);
    uint64_t w1 = (uint32_t)t;
    uint64_t w2 = t >> 32;
    w1 += a0 * b1;
    return a1 * b1 + w2 + (w1 >> 32);
}

__attribute__((noinline,optnone))
int64_t __rust6809_smulh64(int64_t a, int64_t b) {
    uint64_t high = __rust6809_umulh64((uint64_t)a, (uint64_t)b);
    if (a < 0) high -= (uint64_t)b;
    if (b < 0) high -= (uint64_t)a;
    return (int64_t)high;
}
