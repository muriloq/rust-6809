//! Two conservative dirty clusters, shared by render and geometry tests.
use crate::game::Point;

#[derive(Clone, Copy, Default)]
#[repr(C)]
pub(crate) struct Bounds {
    pub left: u8,
    pub right: u8,
    pub top: u8,
    pub bottom: u8,
}

impl Bounds {
    pub fn sprite(at: Point, width: i16, height: i16) -> Self {
        Self {
            left: (at.x.clamp(0,128)/4) as u8,
            right: ((at.x+width+3).clamp(0,128)/4) as u8,
            top: at.y.clamp(0,192) as u8,
            bottom: (at.y+height).clamp(0,192) as u8,
        }
    }

    #[inline(always)]
    pub fn include(&mut self, other: Self) -> bool {
        if self.top == self.bottom {
            *self = other;
            return false;
        }
        let overlaps = self.overlaps(other);
        self.left = self.left.min(other.left);
        self.right = self.right.max(other.right);
        self.top = self.top.min(other.top);
        self.bottom = self.bottom.max(other.bottom);
        overlaps
    }

    pub fn overlaps(self, other: Self) -> bool {
        self.left < other.right && other.left < self.right
            && self.top < other.bottom && other.top < self.bottom
    }

    #[cfg(target_arch = "mc6809")]
    pub fn erase(self, memory: &mut [u8]) {
        crate::blit::clear(memory,self.left,self.right,self.top,self.bottom);
    }
}

#[derive(Clone, Copy, Default)]
pub(crate) struct Regions(pub [Bounds; 2]);

impl Regions {
    pub fn include(&mut self, bounds: Bounds) -> bool {
        #[cfg(target_arch="mc6809")]
        {
            unsafe extern "C" { fn orbital_regions(packet:*const u8)->u8; }
            let [hi,lo]=(self as *mut Self as u16).to_be_bytes();
            let packet=[hi,lo,bounds.left,bounds.right,bounds.top,bounds.bottom];
            return unsafe { orbital_regions(packet.as_ptr()) != 0 };
        }
        #[cfg(not(target_arch="mc6809"))]
        {
        if self.0[0].top == self.0[0].bottom {
            self.0[0] = bounds;
            return false;
        }
        // Attach touching objects to the first cluster. Keep independent
        // objects in the second cluster instead of growing a distant hull.
        if self.0[0].overlaps(bounds) {
            self.0[0].include(bounds);
            true
        } else {
            self.0[1].include(bounds)
        }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn clusters_cover_every_old_pixel_and_never_miss_an_overlap() {
        let mut seed=6809u32;
        for _ in 0..1000 {
            let mut regions=Regions::default();
            let mut painted=[0u32;192];
            for _ in 0..13 {
                let mut next=|| { seed=seed.wrapping_mul(1664525).wrapping_add(1013904223);seed };
                let left=(next()%31) as u8;
                let right=(left+1+(next()%u32::from(32-left)) as u8).min(32);
                let top=(next()%191) as u8;
                let bottom=(top+1+(next()%u32::from(192-top)) as u8).min(192);
                let bounds=Bounds{left,right,top,bottom};
                let mask=(u32::MAX>>(32-(right-left)))<<left;
                let overlap=painted[usize::from(top)..usize::from(bottom)].iter().any(|row|row&mask!=0);
                let actual=regions.include(bounds);
                assert!(!overlap||actual,"missed existing pixels");
                for row in &mut painted[usize::from(top)..usize::from(bottom)] {*row|=mask;}
                let mut erased=[0u32;192];
                for b in regions.0 {
                    if b.top==b.bottom {continue;}
                    let mask=(u32::MAX>>(32-(b.right-b.left)))<<b.left;
                    for row in &mut erased[usize::from(b.top)..usize::from(b.bottom)] {*row|=mask;}
                }
                assert!(painted.iter().zip(erased).all(|(before,after)|before&!after==0),"dirty history lost pixels");
            }
        }
    }
}
