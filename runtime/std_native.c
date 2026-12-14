/* Native Disk BASIC standard-library adapter. All error kinds use this runtime's
 * errno definitions, rather than assuming host/Linux numbers. */
#include <errno.h>
extern int coco_exit_status;
void coco_std_record_exit(int code){coco_exit_status=code;}
int coco_std_error_kind(int code){switch(code){
 case ENOENT:return 1;case EACCES:case EPERM:return 2;case EEXIST:return 3;
 case EINVAL:return 4;case ENOMEM:return 5;case ENOSPC:return 6;
 case ENOTDIR:return 7;case EISDIR:return 8;case ENOSYS:return 9;
#if defined(ENOTSUP) && ENOTSUP != ENOSYS
 case ENOTSUP:return 9;
#endif
 case EFBIG:return 14;case ESPIPE:return 15;case EXDEV:return 16;
 case ENOTEMPTY:return 17;
 case EPIPE:return 10;case EINTR:return 11;case EAGAIN:return 12;case EBUSY:return 13;
 default:return 0;
}}
