//! PT: Máscaras pré-rasterizadas, sem operações por pixel no destino.
//! EN: Prerasterized masks without per-pixel destination operations.
use crate::{Error,Result};
/// PT: Expande pares `(contagem, máscara)` sobre todo o destino. Valida antes de escrever.
/// EN: Expand `(count, mask)` pairs over the complete destination, validating before writing.
/// Each output byte is `(mask & foreground) | (!mask & background)`.
/// Callers supply native packed color patterns; SG needs the same ink attribute
/// in both patterns, with black versus ink selected by the low block bits.
pub fn paint_mask_runs(destination:&mut[u8],runs:&[u8],foreground:u8,background:u8)->Result<()>{
    #[cfg(target_arch="mc6809")]
    {return match crate::kernels::mask_runs(destination,runs,foreground,background){0=>Ok(()),1=>Err(Error::InvalidInput),_=>Err(Error::BufferTooSmall)};}
    #[cfg(not(target_arch="mc6809"))]
    {
    if runs.len()%2!=0{return Err(Error::InvalidInput);}
    let mut count=0usize;
    for pair in runs.chunks_exact(2){
        if pair[0]==0{return Err(Error::InvalidInput);}
        count=count.checked_add(pair[0]as usize).ok_or(Error::InvalidInput)?;
    }
    if count!=destination.len(){return Err(Error::BufferTooSmall);}
    let mut offset=0;
    for pair in runs.chunks_exact(2){
        let end=offset+pair[0]as usize;
        let value=(pair[1]&foreground)|(!pair[1]&background);
        crate::kernels::fill(&mut destination[offset..end],value);offset=end;
    }
    Ok(())
    }
}
