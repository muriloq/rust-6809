import math
from pathlib import Path
p=Path(__file__).resolve().parents[1]/'examples/brickstorm/src/motion.rs'
# 32 first-quadrant directions, with minimum components ~1/6.
a=[math.atan(1/6)+(math.pi/2-2*math.atan(1/6))*i/31 for i in range(32)]
ratio=[min(range(32),key=lambda i:abs(math.atan(r/256)-a[i]))for r in range(257)]
speeds=[int((1024+64*i)*s)for s in [1,.75]for i in range(9)]
s='//! Generated fixed-point direction/speed and contact lookup tables.\n'
s+='const RATIO:[u8;257]='+str(ratio).replace(' ','')+';\n'
s+='const VELOCITY:[[(i16,i16);32];18]=[\n'
for speed in speeds:s+='['+','.join(f'({round(math.cos(t)*speed)},{round(math.sin(t)*speed)})'for t in a)+'],\n'
s+='];\n'
s+='''pub fn normalize(x:i32,y:i32,speed:i32)->(i32,i32){
 let ax=x.unsigned_abs();let ay=y.unsigned_abs();
 let (ratio,swap)=if ax>=ay {((ay*256/ax.max(1))as usize,false)}else{((ax*256/ay.max(1))as usize,true)};
 let direction=RATIO[ratio]as usize;
 let (slow,base)=if speed<1024 {(9,(speed*4/3-1024)/64)}else if speed%64!=0 {(9,(speed*4/3-1024)/64)}else{(0,(speed-1024)/64)};
 let (a,b)=VELOCITY[slow+base.clamp(0,8)as usize][direction];
 let (a,b)=if swap{(b,a)}else{(a,b)};
 (if x<0{-(a as i32)}else{a as i32},if y<0{-(b as i32)}else{b as i32})
}
'''
# slow speeds overlap normal speeds (e.g.1152) -> determine by exact lookup first both identical speed so same normalized table fine; normal integer maps okay
# Paddle radius six plus the ball's four-physical-pixel cap radius.
# Store only nonnegative X: reflection reuses these exact normals on the left.
radius=10
s+=f'pub const CONTACT_RADIUS:i32={radius};\n'
s+=f'pub const CONTACT:[[(i16,i16);{radius+1}];{radius+1}]=[\n'
for x in range(radius+1):
 row=[]
 for y in range(-radius,1):
  d=math.hypot(x,y)
  row.append('(0,0)'if d==0 or d>=radius else f'({round(x/d*256)},{round(y/d*256)})')
 s+='['+','.join(row)+'],\n'
s+='];\n';existing=p.read_text() if p.exists() else '';tests=existing[existing.index('#[cfg(test)]'):] if '#[cfg(test)]' in existing else '';p.write_text(s+tests)
