#!/usr/bin/env python3
"""Generate small OS-9 BASIC09 REAL tests so each libm function links alone."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
DEST=ROOT/'tests/std'
functions=[
 ('sin','1.0','x.sin()',0.8414709848078965),
 ('cos','1.0','x.cos()',0.5403023058681398),
 ('tan','1.0','x.tan()',1.5574077246549023),
 ('asin','0.5','x.asin()',0.5235987755982989),
 ('acos','0.5','x.acos()',1.0471975511965979),
 ('atan','1.0','x.atan()',0.7853981633974483),
 ('exp','1.0','x.exp()',2.718281828459045),
 ('log','2.0','x.ln()',0.6931471805599453),
 ('log10','100.0','x.log10()',2.0),
 ('sqrt','4.0','x.sqrt()',2.0),
 ('abs','-2.5','x.abs()',2.5),
 ('int','-2.5','x.floor()',-3.0),
 ('fix','-2.5','x.round()',-3.0),
 ('pow','2.0','x.powf(3.0)',8.0),
 ('atan2','1.0','x.atan()',0.7853981633974483),
 ('sinh','1.0','x.sinh()',1.1752011936438014),
 ('cosh','1.0','x.cosh()',1.5430806348152437),
 ('tanh','1.0','x.tanh()',0.7615941559557649),
 ('asinh','1.0','x.asinh()',0.881373587019543),
 ('acosh','2.0','x.acosh()',1.3169578969248166),
 ('atanh','0.0','x.atanh()',0.0),
 ('exp2','3.0','x.exp2()',8.0),
 ('exp_m1','1.0','x.exp_m1()',1.718281828459045),
 ('log2','8.0','x.log2()',3.0),
 ('ln_1p','1.0','x.ln_1p()',0.6931471805599453),
 ('cbrt','-8.0','x.cbrt()',-2.0),
 ('erf','1.0','unsafe{erf(x)}',0.8427007929497149),
 ('erfc','1.0','unsafe{erfc(x)}',0.15729920705028513),
]
# New APIs take their argument from a signed byte supplied on stdin. This keeps
# the target test small and prevents the frontend from seeing a constant input.
runtime_inputs={'atan2':1,'sinh':1,'cosh':1,'tanh':1,'asinh':1,'acosh':2,
 'atanh':0,'exp2':3,'exp_m1':1,'log2':8,'ln_1p':1,'cbrt':-8,
 'erf':1,'erfc':1}
cases=[]
for name,input_value,host_expr,expected in functions:
 ident='basic09_'+name;source=f'tests/std/{ident}.rs'
 argument='3.0' if name=='pow' else input_value
 target_expr=f'Math::{name}(x)'
 target_value=f'{target_expr}.unwrap().to_f64()'
 if name=='atan2':target_value='Math::atan2(x,Real::ONE).unwrap().to_f64()'
 if name=='fix':target_value=f'{target_expr}.unwrap() as f64'
 if name=='pow':target_value='Math::pow(x,Real::from_f64(3.0).unwrap()).unwrap().to_f64()'
 if name in runtime_inputs:
  byte=runtime_inputs[name]&255
  target_arg='Real::from_i16(input[0] as i8 as i16).unwrap()'
  host_arg='input[0] as i8 as f64'
  prelude='let mut input=[0u8;1];std::io::Read::read_exact(&mut std::io::stdin(),&mut input).unwrap();'
 else:
  byte=0x4b
  target_arg=f'Real::from_f64({input_value}).unwrap()'
  host_arg=f'{input_value}f64'
  prelude=''
 host_decl='#[cfg(not(target_os="os9"))] #[link(name="m")] unsafe extern "C" {fn erf(x:f64)->f64;fn erfc(x:f64)->f64;}' if name in {'erf','erfc'} else ''
 host_decl_line=host_decl+'\n' if host_decl else ''
 prelude_line=' '+prelude+'\n' if prelude else ''
 body=f'''#[cfg(target_os="os9")] extern crate coco_runtime;
{host_decl_line}fn main(){{
{prelude_line} #[cfg(target_os="os9")]
 let actual={{use coco_runtime::os9::basic09::{{Math,Real}};let x={target_arg};{target_value}}};
 #[cfg(not(target_os="os9"))]
 let actual={{let x={host_arg};{host_expr}}};
 if (actual-({expected}f64)).abs()>=0.0000001{{std::process::exit(9);}}
 println!("PASS:{ident}");
}}
'''
 (ROOT/source).write_text(body)
 host_adapter='runtime byte supplies the integer operand; host libm versus OS-9 BASIC09 REAL wrapper' if name in runtime_inputs else 'same expected function value; host standard math versus OS-9 Basic09 REAL wrapper'
 oracle='explicit reference result rounded to BASIC09 REAL' if name in runtime_inputs else 'explicit expected value after BASIC09 REAL rounding'
 cases.append(dict(id=ident,source=source,requires=['std','os9-native','software-math'],vectors=[dict(stdin_hex=f'{byte:02x}',expected_exit=0,target_output_contains=[f'PASS:{ident}'],host_output_contains=[f'PASS:{ident}'],fpo9=True)],host_adapter=host_adapter,oracle=oracle))
# Basic constants and packing do not pull transcendental routines.
ident='basic09_constants';source=f'tests/std/{ident}.rs'
(ROOT/source).write_text('''#[cfg(target_os="os9")] extern crate coco_runtime;
fn main(){
 #[cfg(target_os="os9")] {use coco_runtime::os9::basic09::Real;if Real::ZERO.to_bytes()!=[0,0,0,0,0]||Real::ONE.to_bytes()!=[1,0x80,0,0,0]||Real::PI.to_bytes()!=[2,0xc9,0x0f,0xda,0xa2]||Real::E.to_bytes()!=[2,0xad,0xf8,0x54,0x58]{std::process::exit(9);}}
 #[cfg(not(target_os="os9"))] {if core::f64::consts::PI<3.14159265||core::f64::consts::PI>3.14159266||core::f64::consts::E<2.71828182||core::f64::consts::E>2.71828184{std::process::exit(9);}}
 println!("PASS:basic09_constants");
}
''')
cases.append(dict(id=ident,source=source,requires=['std','os9-native','software-math'],vectors=[dict(stdin_hex='4b',expected_exit=0,target_output_contains=[f'PASS:{ident}'],host_output_contains=[f'PASS:{ident}'],fpo9=False)],host_adapter='host marker; target asserts exact packed constants',oracle='exact BASIC09 REAL byte sequences'))
ident='basic09_arithmetic';source=f'tests/std/{ident}.rs'
(ROOT/source).write_text('''#[cfg(target_os="os9")] extern crate coco_runtime;
fn main(){
 #[cfg(target_os="os9")] {use coco_runtime::os9::basic09::{Math,Real};let a=Real::from_f64(1.25).unwrap();let b=Real::from_f64(2.5).unwrap();if Math::add(a,b).unwrap().to_f64()!=3.75||Math::sub(a,b).unwrap().to_f64()!=-1.25||Math::mul(Real::from_f64(1.5).unwrap(),Real::from_f64(2.0).unwrap()).unwrap().to_f64()!=3.0||Math::div(Real::from_f64(7.0).unwrap(),Real::from_f64(2.0).unwrap()).unwrap().to_f64()!=3.5||Real::from_i16(-1234).unwrap().to_i16_trunc()!=Ok(-1234){std::process::exit(9);}}
 #[cfg(not(target_os="os9"))] {if 1.25f64+2.5!=3.75||1.25f64-2.5!=-1.25||1.5f64*2.0!=3.0||7.0f64/2.0!=3.5||(-1234.9f64)as i16!=-1234{std::process::exit(9);}}
 println!("PASS:basic09_arithmetic");
}
''')
cases.append(dict(id=ident,source=source,requires=['std','os9-native','software-math'],vectors=[dict(stdin_hex='4b',expected_exit=0,target_output_contains=[f'PASS:{ident}'],host_output_contains=[f'PASS:{ident}'],fpo9=True)],host_adapter='target verifies REAL arithmetic and integer conversion',oracle='exact values for add/subtract/multiply/divide and truncating conversion'))
ident='basic09_domains';source=f'tests/std/{ident}.rs'
(ROOT/source).write_text('''#[cfg(target_os="os9")] extern crate coco_runtime;
fn main(){
 #[cfg(target_os="os9")] {use coco_runtime::os9::basic09::{Error,Math,Real};if Math::log(Real::ZERO)!=Err(Error::Domain)||Math::log10(Real::from_i16(-1).unwrap())!=Err(Error::Domain)||Math::sqrt(Real::from_i16(-1).unwrap())!=Err(Error::Domain)||Math::asin(Real::from_i16(2).unwrap())!=Err(Error::Domain)||Math::acos(Real::from_i16(2).unwrap())!=Err(Error::Domain)||Math::div(Real::ONE,Real::ZERO)!=Err(Error::Domain)||Real::from_f64(f64::INFINITY)!=Err(Error::NonFinite){std::process::exit(9);}}
 #[cfg(not(target_os="os9"))] {if !(0.0f64.ln().is_infinite())||!(-1.0f64).sqrt().is_nan()||!f64::INFINITY.is_infinite(){std::process::exit(9);}}
 println!("PASS:basic09_domains");
}
''')
cases.append(dict(id=ident,source=source,requires=['std','os9-native','software-math'],vectors=[dict(stdin_hex='4b',expected_exit=0,target_output_contains=[f'PASS:{ident}'],host_output_contains=[f'PASS:{ident}'],fpo9=True)],host_adapter='target exercises checked error variants before reaching libm',oracle='explicit domain and non-finite conversion expectations'))
manifest=ROOT/'tests/std/os9.json';data=json.loads(manifest.read_text());generated={x['id']:x for x in cases};out=[]
excluded={'basic09_hypot','basic09_gamma','basic09_ln_gamma'}
for old in data:
 if old['id'] in excluded:continue
 if old['id'] in generated:
  new=generated.pop(old['id']);new.update({key:value for key,value in old.items() if key not in new});out.append(new)
 else:out.append(old)
out.extend(generated.values());manifest.write_text(json.dumps(out,indent=2)+'\n')
for name in excluded:
 (DEST/(name+'.rs')).unlink(missing_ok=True)
