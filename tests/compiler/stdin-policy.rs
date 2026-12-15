#[path="../../runtime/std_decb/io/stdin_policy.rs"] mod stdin_policy;
#[test] fn redirected_input_is_byte_exact(){
    let actual:Vec<u8>=(0..=255u8).map(|b|stdin_policy::input_byte(b,false)).collect();
    assert_eq!(actual,(0..=255u8).collect::<Vec<_>>());
}
#[test] fn terminal_enter_keeps_text_behavior(){
    assert_eq!(stdin_policy::input_byte(13,true),10);
    for b in (0..=255u8).filter(|b|*b!=13){assert_eq!(stdin_policy::input_byte(b,true),b);}
}
