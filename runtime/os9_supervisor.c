/* Native process supervisor. The child inherits binary stdin/stdout. */
#include <stdint.h>
#include <fcntl.h>
#include <unistd.h>

extern uint16_t os9_run_child(void);
extern void *os9_load_padding(void);
extern void os9_release_padding(void *);
extern uint16_t os9_start_padding(void);
extern uint16_t os9_stop_padding(uint16_t);

int main(void) {
#ifdef OS9_PAD
#ifdef OS9_COCO3
    uint16_t padding = os9_start_padding();
#else
    void *padding = os9_load_padding();
#endif
    if (!padding) return 7;
#endif
    uint16_t status = os9_run_child();
#ifdef OS9_PAD
#ifdef OS9_COCO3
    if (os9_stop_padding(padding)) return 8;
#else
    os9_release_padding(padding);
#endif
#endif
    uint8_t packet[6] = {'E', 'X', 'I', 'T', status >> 8, status};
    int path = open("/dd/status", O_WRONLY | O_CREAT | O_TRUNC, 3);
    if (path < 0) return 4;
    unsigned position = 0;
    while (position < sizeof packet) {
        int count = write(path, packet + position, sizeof packet - position);
        if (count <= 0) { close(path); return 5; }
        position += count;
    }
    if (close(path)) return 6;
    return 0;
}
