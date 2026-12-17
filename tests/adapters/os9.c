/* Process-owned buffers; six big-endian input bytes, four output bytes.
 * Run with redirected binary files on OS-9, not terminal line input.
 */
#include <stdint.h>
#include <unistd.h>
#include <fcntl.h>

extern uint32_t rust_entry(uint16_t, uint16_t, uint16_t);
extern void os9_locations(uint8_t *packet);

#ifdef OS9_COCO3
enum { LOCATION_WIDTH = 15 };
#else
enum { LOCATION_WIDTH = 7 };
#endif

#ifdef OS9_DEBUG_HOLD
static volatile uint8_t debug_hold = 1;
__attribute__((noinline)) void os9_debug_wait(volatile uint8_t *flag) {
    while (*flag) { }
}
#endif

_Noreturn void os9_abort(void) {
    const char marker[] = {'P', 'N', 'I', 'C'};
    unsigned position = 0;
    while (position < sizeof marker) {
        int count = write(1, marker + position, sizeof marker - position);
        if (count <= 0) _exit(102);
        position += count;
    }
    _exit(101);
}

#ifdef COCO_RUNTIME_ARGS
extern int coco_runtime_capture_args(int,const char *const *);
#endif
#ifdef COCO_OS9_ATOMICS
extern int coco_os9_signals_install(void);
#endif
#ifdef COCO_OS9_SIGNAL_CHILD
extern unsigned coco_os9_sleep(unsigned ticks);
extern unsigned coco_os9_signal_send(const unsigned char *packet);
extern unsigned char coco_os9_atomic_enter(void);
#endif
int main(int argc,char **argv) {
#ifdef COCO_OS9_SIGNAL_CHILD
 if(argc==3&&argv[1][0]=='s'){
  unsigned pid=0,i,retry;const char *p=argv[2];unsigned char packet[2];
  while(*p){if(*p<'0'||*p>'9')return 38;pid=pid*10+(*p++-'0');}
  if(!pid||pid>255)return 39;
  if(coco_os9_atomic_enter()!=0x80)return 41; /* child's data must be private/uninitialized */
  packet[0]=pid;packet[1]=130;
  for(i=0;i<4;i++){coco_os9_sleep(2);for(retry=0;retry<32;retry++){if(!coco_os9_signal_send(packet))break;coco_os9_sleep(1);}if(retry==32)return 40;}
  return 37;
 }
#endif
#ifdef COCO_OS9_ATOMICS
 if(coco_os9_signals_install())return 8;
#endif
#ifdef COCO_PROCESS_PROBE
 if(argc==2&&argv[1][0]=='c')return 37; /* independent child exit oracle */
#endif
#ifdef COCO_RUNTIME_ARGS
    if(coco_runtime_capture_args(argc,(const char *const*)argv))return 7;
#else
    (void)argc;(void)argv;
#endif
    uint8_t in[6], out[4];
    uint8_t locations[LOCATION_WIDTH * 2];
    unsigned offset = 0;
    while (offset < sizeof in) {
        int count = read(0, in + offset, sizeof in - offset);
        if (count <= 0) return 2;
        offset += count;
    }
#ifdef OS9_DEBUG_HOLD
    os9_debug_wait(&debug_hold);
#endif
    os9_locations(locations);
    uint32_t result = rust_entry(((uint16_t)in[0] << 8) | in[1],
                                ((uint16_t)in[2] << 8) | in[3],
                                ((uint16_t)in[4] << 8) | in[5]);
    os9_locations(locations + LOCATION_WIDTH);
    int path = open("/dd/locations", O_WRONLY | O_CREAT | O_TRUNC, 3);
    if (path < 0) return 4;
    offset = 0;
    while (offset < sizeof locations) {
        int count = write(path, locations + offset, sizeof locations - offset);
        if (count <= 0) { close(path); return 5; }
        offset += count;
    }
    if (close(path)) return 6;
    out[0] = result >> 24; out[1] = result >> 16;
    out[2] = result >> 8; out[3] = result;
    offset = 0;
    while (offset < sizeof out) {
        int count = write(1, out + offset, sizeof out - offset);
        if (count <= 0) return 3;
        offset += count;
    }
    return 0;
}
