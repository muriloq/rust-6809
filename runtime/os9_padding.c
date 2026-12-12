/* Keep code resident on Level 1, and code plus a process data block on Level 2. */
#ifdef OS9_COCO3
extern _Noreturn void os9_padding_sleep(void);
int main(void) { os9_padding_sleep(); }
#else
int main(void) { return 0; }
#endif
