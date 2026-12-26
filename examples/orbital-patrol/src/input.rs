//! Combine the keyboard with either armed joystick, retaining keyboard priority.
use crate::game::Input;

pub fn controls(keyboard:Input,directions:u8,fire:bool)->Input{
    let keyboard_moves=keyboard.left||keyboard.right;
    Input{
        left:keyboard.left||!keyboard_moves&&directions&1!=0,
        right:keyboard.right||!keyboard_moves&&directions&2!=0,
        shield:keyboard.shield||directions&4!=0||fire,
    }
}

#[cfg(test)]
mod tests{
    use super::*;
    #[test]
    fn keyboard_overrides_axes_without_disabling_either_shield(){
        for keys in 0..8{for axes in 0..8{for fire in [false,true]{
            let keyboard=Input{left:keys&1!=0,right:keys&2!=0,shield:keys&4!=0};
            let result=controls(keyboard,axes,fire);
            assert_eq!(result.left,if keys&3!=0{keyboard.left}else{axes&1!=0});
            assert_eq!(result.right,if keys&3!=0{keyboard.right}else{axes&2!=0});
            assert_eq!(result.shield,keyboard.shield||axes&4!=0||fire);
        }}}
    }
}
