/* CoCo port configuration; original SoftFloat sources remain unmodified. */
#ifndef COCO_SOFTFLOAT_PLATFORM_H
#define COCO_SOFTFLOAT_PLATFORM_H
#if defined(__BYTE_ORDER__) && __BYTE_ORDER__ == __ORDER_LITTLE_ENDIAN__
#define LITTLEENDIAN 1
#endif
#define INLINE static inline
/* Use portable 32-bit memory operations, not native __int128 or fast-int64. */
#endif
