/* Executed by the shell after the supervisor returns on legacy systems
 * that do not provide a standalone echo command. */
#include <fcntl.h>
#include <stdint.h>
#include <unistd.h>

int main(void) {
    const char packet[] = {'D', 'O', 'N', 'E', ' ', 13};
    int path = open("/dd/done", O_WRONLY | O_CREAT | O_TRUNC, 3);
    if (path < 0) return 2;
    unsigned position = 0;
    while (position < sizeof packet) {
        int count = write(path, packet + position, sizeof packet - position);
        if (count <= 0) { close(path); return 3; }
        position += count;
    }
    if (close(path)) return 4;
#ifdef OS9_EMULATOR_COMPLETE
    /* Read-only completion strobe for the XRoar regression adapter. $FF7E is
     * unassigned on the configured CoCo + RS-DOS cartridge machines (no MPI
     * or extra hardware). All result files are closed before this access.
     * With no emulator trap, this harmless read simply returns to the shell. */
    (void)*(volatile uint8_t *)0xff7e;
#endif
    return 0;
}
