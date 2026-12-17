/* Observe the existing Rust entry ABI. Markers and collection stay outside it. */
#include <stdint.h>
extern uint32_t __real_rust_entry(uint16_t,uint16_t,uint16_t);
extern void alloc_heap_reset(void),alloc_heap_stats(uint16_t *);
extern void coco_profile_begin(uint16_t *),coco_profile_end(uint16_t *),coco_profile_ready(uint16_t *);
static uint16_t words[10];
uint32_t __wrap_rust_entry(uint16_t a,uint16_t b,uint16_t c){
 uint32_t result;
 alloc_heap_reset();alloc_heap_stats(words);coco_profile_begin(words);
 result=__real_rust_entry(a,b,c);
 coco_profile_end(words);alloc_heap_stats(words+5);coco_profile_ready(words);
 return result;
}
