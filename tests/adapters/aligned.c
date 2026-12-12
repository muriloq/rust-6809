#include <stdint.h>

struct __attribute__((aligned(2))) State {
    uint16_t *first;
    uint16_t *second;
    uint16_t (*operation)(uint16_t);
    uint16_t select;
};

void aligned_shuffle(struct State *state) {
    if (state->select & 1) state->first = state->second;
}
