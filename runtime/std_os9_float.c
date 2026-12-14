/* IEEE binary32/64 ordering through bytes: no floating arithmetic, ROM,
 * allocation or fenv API. The assembly adapters implement compiler-rt's
 * signed 32-bit compare-result convention, including unordered polarity. */
static int is_nan(const unsigned char *p,unsigned n){
 unsigned i,tail,mask=n==4?0x7f:0x0f,exponent=n==4?0x80:0xf0;
 if((p[0]&0x7f)!=0x7f||(p[1]&exponent)!=exponent)return 0;
 tail=p[1]&mask;for(i=2;i<n;i++)tail|=p[i];return tail!=0;
}
static int is_zero(const unsigned char *p,unsigned n){unsigned i,b=p[0]&0x7f;for(i=1;i<n;i++)b|=p[i];return !b;}
int coco_std_fp_compare(const unsigned char *a,const unsigned char *b,unsigned n){
 unsigned i,negative=a[0]&0x80;
 if(is_nan(a,n)||is_nan(b,n))return 2;
 if(is_zero(a,n)&&is_zero(b,n))return 0;
 if(negative!=(b[0]&0x80))return negative?-1:1;
 for(i=0;i<n;i++)if(a[i]!=b[i]){int less=a[i]<b[i];return (less!=!!negative)?-1:1;}
 return 0;
}
