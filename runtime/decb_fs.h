#ifndef COCO_DECB_FS_H
#define COCO_DECB_FS_H
int coco_decb_open(const char *,int);
int coco_decb_close(int);
int coco_decb_read(int,void *,unsigned);
int coco_decb_write(int,const void *,unsigned);
int coco_decb_remove(const char *);
int coco_decb_dir_open(const char *);
int coco_decb_dir_next(int,char *);
#endif
