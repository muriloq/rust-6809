/* Executed by the shell after the supervisor returns on legacy systems
 * that do not provide a standalone echo command. */
#include <fcntl.h>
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
    return close(path) ? 4 : 0;
}
