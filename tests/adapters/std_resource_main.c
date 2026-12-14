/* Test-only envelope. Markers leave X pointing at the five-word heap packets. */
#include <stdint.h>
extern int __real_main(int,char **);
extern void __coco_std_heap_reset(void);
extern void __coco_std_heap_stats(uint16_t *);
extern void coco_profile_begin(uint16_t *),coco_profile_end(uint16_t *),coco_profile_ready(uint16_t *);
static uint16_t words[10];
int __wrap_main(int argc,char **argv){
 int status;
 __coco_std_heap_reset();__coco_std_heap_stats(words);
 coco_profile_begin(words);
 status=__real_main(argc,argv);
 coco_profile_end(words);
 __coco_std_heap_stats(words+5);coco_profile_ready(words);
 return status;
}
