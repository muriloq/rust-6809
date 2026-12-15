/* Test fixture: attach the child's fd 0 to the kernel console. The parent's
 * redirected paths and the existing output/status transport are unchanged. */
#ifdef __os9__
#include <fcntl.h>
#include <unistd.h>
extern int coco_std_dup(int);
int coco_test_stdin_terminal(void) {
    int terminal = open("/term", O_RDONLY);
    if (terminal < 0) return 1;
    if (close(0)) { close(terminal); return 2; }
    int copied = coco_std_dup(terminal);
    close(terminal);
    return copied == 0 ? 0 : 3;
}
#endif
