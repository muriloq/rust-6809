//! Late LLVM math calls and std methods share one lazily linked Rust archive.
#[link(name="coco_math",kind="static",modifiers="-bundle")]
unsafe extern "C" {}
macro_rules! unary {($($name:ident),*)=>{unsafe extern "C"{$(pub safe fn $name(x:f64)->f64;)*}};}
macro_rules! unaryf {($($name:ident),*)=>{unsafe extern "C"{$(pub safe fn $name(x:f32)->f32;)*}};}
macro_rules! binary {($($name:ident),*)=>{unsafe extern "C"{$(pub safe fn $name(x:f64,y:f64)->f64;)*}};}
macro_rules! binaryf {($($name:ident),*)=>{unsafe extern "C"{$(pub safe fn $name(x:f32,y:f32)->f32;)*}};}
unary!(acos,acosh,asin,asinh,atan,atanh,cbrt,ceil,cos,cosh,erf,erfc,exp,exp2,expm1,fabs,floor,log,log2,log10,log1p,rint,round,roundeven,sin,sinh,sqrt,tan,tanh,tgamma,trunc);
unaryf!(acosf,acoshf,asinf,asinhf,atanf,atanhf,cbrtf,ceilf,cosf,coshf,erff,erfcf,expf,exp2f,expm1f,fabsf,floorf,logf,log2f,log10f,log1pf,rintf,roundf,roundevenf,sinf,sinhf,sqrtf,tanf,tanhf,tgammaf,truncf);
binary!(atan2,copysign,fdim,fmax,fmin,fmod,hypot,pow,remainder,fminimum,fmaximum,fminimum_num,fmaximum_num);
binaryf!(atan2f,copysignf,fdimf,fmaxf,fminf,fmodf,hypotf,powf,remainderf,fminimumf,fmaximumf,fminimum_numf,fmaximum_numf);
unsafe extern "C"{
 pub safe fn fma(x:f64,y:f64,z:f64)->f64;pub safe fn fmaf(x:f32,y:f32,z:f32)->f32;
 pub safe fn lgamma_r(x:f64,sign:&mut i32)->f64;pub safe fn lgammaf_r(x:f32,sign:&mut i32)->f32;
 pub safe fn __powisf2(x:f32,n:i32)->f32;pub safe fn __powidf2(x:f64,n:i32)->f64;
 pub fn sincosf(x:f32,s:*mut f32,c:*mut f32);pub fn sincos(x:f64,s:*mut f64,c:*mut f64);
}
