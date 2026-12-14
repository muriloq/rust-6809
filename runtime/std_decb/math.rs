//! Pinned compiler-builtins/libm pure-Rust algorithms, with C symbol adapters
//! for LLVM's math libcalls. No host libm or hardware floating instructions.
macro_rules! unary {($($name:ident),*)=>{$(#[cfg_attr(not(target_os="os9"),unsafe(no_mangle))]pub extern "C" fn $name(x:f64)->f64{libm::$name(x)})*};}
macro_rules! unaryf {($($name:ident),*)=>{$(#[cfg_attr(not(target_os="os9"),unsafe(no_mangle))]pub extern "C" fn $name(x:f32)->f32{libm::$name(x)})*};}
macro_rules! binary {($($name:ident),*)=>{$(#[cfg_attr(not(target_os="os9"),unsafe(no_mangle))]pub extern "C" fn $name(x:f64,y:f64)->f64{libm::$name(x,y)})*};}
macro_rules! binaryf {($($name:ident),*)=>{$(#[cfg_attr(not(target_os="os9"),unsafe(no_mangle))]pub extern "C" fn $name(x:f32,y:f32)->f32{libm::$name(x,y)})*};}
unary!(acos,acosh,asin,asinh,atan,atanh,cbrt,ceil,cos,cosh,erf,erfc,exp,exp2,expm1,fabs,floor,log,log2,log10,log1p,rint,round,roundeven,sin,sinh,sqrt,tan,tanh,tgamma,trunc);
unaryf!(acosf,acoshf,asinf,asinhf,atanf,atanhf,cbrtf,ceilf,cosf,coshf,erff,erfcf,expf,exp2f,expm1f,fabsf,floorf,logf,log2f,log10f,log1pf,rintf,roundf,roundevenf,sinf,sinhf,sqrtf,tanf,tanhf,tgammaf,truncf);
binary!(atan2,copysign,fdim,fmax,fmin,fmod,hypot,pow,remainder,fminimum,fmaximum,fminimum_num,fmaximum_num);
binaryf!(atan2f,copysignf,fdimf,fmaxf,fminf,fmodf,hypotf,powf,remainderf,fminimumf,fmaximumf,fminimum_numf,fmaximum_numf);
#[cfg_attr(not(target_os="os9"),unsafe(no_mangle))]pub extern "C" fn fma(x:f64,y:f64,z:f64)->f64{libm::fma(x,y,z)}
#[cfg_attr(not(target_os="os9"),unsafe(no_mangle))]pub extern "C" fn fmaf(x:f32,y:f32,z:f32)->f32{libm::fmaf(x,y,z)}
pub fn lgamma_r(x:f64,sign:&mut i32)->f64{let(value,s)=libm::lgamma_r(x);*sign=s;value}
pub fn lgammaf_r(x:f32,sign:&mut i32)->f32{let(value,s)=libm::lgammaf_r(x);*sign=s;value}
#[cfg_attr(not(target_os="os9"),unsafe(no_mangle))]pub extern "C" fn __powisf2(mut x:f32,n:i32)->f32{let mut e=n.unsigned_abs();let mut r=1.0;while e!=0{if e&1!=0{r*=x;}e>>=1;if e!=0{x*=x;}}if n<0{1.0/r}else{r}}
#[cfg_attr(not(target_os="os9"),unsafe(no_mangle))]pub extern "C" fn __powidf2(mut x:f64,n:i32)->f64{let mut e=n.unsigned_abs();let mut r=1.0;while e!=0{if e&1!=0{r*=x;}e>>=1;if e!=0{x*=x;}}if n<0{1.0/r}else{r}}

#[cfg_attr(not(target_os="os9"),unsafe(no_mangle))]pub unsafe extern "C" fn sincosf(x:f32,s:*mut f32,c:*mut f32){let(a,b)=libm::sincosf(x);unsafe{s.write(a);c.write(b);}}
#[cfg_attr(not(target_os="os9"),unsafe(no_mangle))]pub unsafe extern "C" fn sincos(x:f64,s:*mut f64,c:*mut f64){let(a,b)=libm::sincos(x);unsafe{s.write(a);c.write(b);}}
