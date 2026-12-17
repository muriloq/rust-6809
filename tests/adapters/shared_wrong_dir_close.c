/* Fault injection only: deliberately confuse the two descriptor namespaces. */
extern int coco_std_close(int);
int __wrap_coco_service_dir_close(int fd){return coco_std_close(fd);}
