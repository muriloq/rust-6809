/* Core atomics for the single-CPU CoCo runtime.
 *
 * LLVM expands atomic IR to these helpers because the 6809 has no atomic
 * instructions. Every operation saves CC and masks IRQ/FIRQ through the
 * existing critical-section ABI. This protects Rust atomic objects shared
 * with interrupt handlers on one CoCo CPU; it is not an SMP/process ABI.
 */
#include <stdbool.h>
#include <stdint.h>

extern uint8_t coco_critical_enter(void);
extern void coco_critical_restore(uint8_t cc);

static inline void compiler_barrier(void) {
  __asm__ __volatile__("" ::: "memory");
}

#define DEFINE_ATOMIC(T, S)                                                   \
  T coco_core_atomic_load_##S(volatile T *ptr, uint32_t order)                \
      __asm__("__atomic_load_" #S);                                           \
  T coco_core_atomic_load_##S(volatile T *ptr, uint32_t order) {              \
    (void)order;                                                              \
    uint8_t cc = coco_critical_enter();                                       \
    compiler_barrier();                                                       \
    T old = *ptr;                                                             \
    compiler_barrier();                                                       \
    coco_critical_restore(cc);                                               \
    return old;                                                               \
  }                                                                           \
  void coco_core_atomic_store_##S(volatile T *ptr, T value, uint32_t order)   \
      __asm__("__atomic_store_" #S);                                          \
  void coco_core_atomic_store_##S(volatile T *ptr, T value, uint32_t order) { \
    (void)order;                                                              \
    uint8_t cc = coco_critical_enter();                                       \
    compiler_barrier();                                                       \
    *ptr = value;                                                             \
    compiler_barrier();                                                       \
    coco_critical_restore(cc);                                               \
  }                                                                           \
  T coco_core_atomic_exchange_##S(volatile T *ptr, T value, uint32_t order)  \
      __asm__("__atomic_exchange_" #S);                                      \
  T coco_core_atomic_exchange_##S(volatile T *ptr, T value, uint32_t order) { \
    (void)order;                                                              \
    uint8_t cc = coco_critical_enter();                                       \
    compiler_barrier();                                                       \
    T old = *ptr;                                                             \
    *ptr = value;                                                             \
    compiler_barrier();                                                       \
    coco_critical_restore(cc);                                               \
    return old;                                                               \
  }                                                                           \
  bool coco_core_atomic_compare_exchange_##S(volatile T *ptr, T *expected,   \
                                               T desired, uint32_t success,   \
                                               uint32_t failure)              \
      __asm__("__atomic_compare_exchange_" #S);                               \
  bool coco_core_atomic_compare_exchange_##S(                                 \
      volatile T *ptr, T *expected, T desired, uint32_t success,              \
      uint32_t failure) {                                                      \
    (void)success;                                                            \
    (void)failure;                                                            \
    uint8_t cc = coco_critical_enter();                                       \
    compiler_barrier();                                                       \
    T old = *ptr;                                                             \
    bool matched = old == *expected;                                          \
    if (matched)                                                              \
      *ptr = desired;                                                         \
    else                                                                      \
      *expected = old;                                                        \
    compiler_barrier();                                                       \
    coco_critical_restore(cc);                                               \
    return matched;                                                           \
  }                                                                           \
  T coco_core_atomic_fetch_add_##S(volatile T *ptr, T value, uint32_t order) \
      __asm__("__atomic_fetch_add_" #S);                                     \
  T coco_core_atomic_fetch_add_##S(volatile T *ptr, T value, uint32_t order) {\
    (void)order;                                                              \
    uint8_t cc = coco_critical_enter();                                       \
    compiler_barrier();                                                       \
    T old = *ptr;                                                             \
    *ptr = (T)(old + value);                                                  \
    compiler_barrier();                                                       \
    coco_critical_restore(cc);                                               \
    return old;                                                               \
  }                                                                           \
  T coco_core_atomic_fetch_sub_##S(volatile T *ptr, T value, uint32_t order) \
      __asm__("__atomic_fetch_sub_" #S);                                     \
  T coco_core_atomic_fetch_sub_##S(volatile T *ptr, T value, uint32_t order) {\
    (void)order;                                                              \
    uint8_t cc = coco_critical_enter();                                       \
    compiler_barrier();                                                       \
    T old = *ptr;                                                             \
    *ptr = (T)(old - value);                                                  \
    compiler_barrier();                                                       \
    coco_critical_restore(cc);                                               \
    return old;                                                               \
  }                                                                           \
  T coco_core_atomic_fetch_and_##S(volatile T *ptr, T value, uint32_t order) \
      __asm__("__atomic_fetch_and_" #S);                                     \
  T coco_core_atomic_fetch_and_##S(volatile T *ptr, T value, uint32_t order) {\
    (void)order;                                                              \
    uint8_t cc = coco_critical_enter();                                       \
    compiler_barrier();                                                       \
    T old = *ptr;                                                             \
    *ptr = (T)(old & value);                                                  \
    compiler_barrier();                                                       \
    coco_critical_restore(cc);                                               \
    return old;                                                               \
  }                                                                           \
  T coco_core_atomic_fetch_or_##S(volatile T *ptr, T value, uint32_t order)  \
      __asm__("__atomic_fetch_or_" #S);                                      \
  T coco_core_atomic_fetch_or_##S(volatile T *ptr, T value, uint32_t order) { \
    (void)order;                                                              \
    uint8_t cc = coco_critical_enter();                                       \
    compiler_barrier();                                                       \
    T old = *ptr;                                                             \
    *ptr = (T)(old | value);                                                  \
    compiler_barrier();                                                       \
    coco_critical_restore(cc);                                               \
    return old;                                                               \
  }                                                                           \
  T coco_core_atomic_fetch_xor_##S(volatile T *ptr, T value, uint32_t order) \
      __asm__("__atomic_fetch_xor_" #S);                                     \
  T coco_core_atomic_fetch_xor_##S(volatile T *ptr, T value, uint32_t order) {\
    (void)order;                                                              \
    uint8_t cc = coco_critical_enter();                                       \
    compiler_barrier();                                                       \
    T old = *ptr;                                                             \
    *ptr = (T)(old ^ value);                                                  \
    compiler_barrier();                                                       \
    coco_critical_restore(cc);                                               \
    return old;                                                               \
  }                                                                           \
  T coco_core_atomic_fetch_nand_##S(volatile T *ptr, T value, uint32_t order)\
      __asm__("__atomic_fetch_nand_" #S);                                    \
  T coco_core_atomic_fetch_nand_##S(volatile T *ptr, T value, uint32_t order) {\
    (void)order;                                                              \
    uint8_t cc = coco_critical_enter();                                       \
    compiler_barrier();                                                       \
    T old = *ptr;                                                             \
    *ptr = (T)~(old & value);                                                 \
    compiler_barrier();                                                       \
    coco_critical_restore(cc);                                               \
    return old;                                                               \
  }

DEFINE_ATOMIC(uint8_t, 1)
DEFINE_ATOMIC(uint16_t, 2)
