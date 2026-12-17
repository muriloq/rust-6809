/* CRT arguments captured before Rust main; shared by no_std and std. */
#include <errno.h>
static int captured,argument_count;
static const char *const *argument_values;
int coco_runtime_capture_args(int count,const char *const *values){
 int i;
 if(count<0||(count&&!values)){errno=EINVAL;return -1;}
 if(captured){if(count==argument_count&&values==argument_values)return 0;errno=EINVAL;return -1;}
 for(i=0;i<count;i++)if(!values[i]){errno=EINVAL;return -1;}
 argument_count=count;argument_values=values;captured=1;return 0;
}
int coco_runtime_argc(void){if(!captured){errno=EINVAL;return -1;}return argument_count;}
const char *coco_runtime_arg(int i){return captured&&i>=0&&i<argument_count?argument_values[i]:0;}
