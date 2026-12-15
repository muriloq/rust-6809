#[macro_use]mod support;
fn main(){
 let with_args=support::input()!=0;let count=if with_args{3}else{1};
 let mut raw=std::env::args_os();assert_eq!(raw.len(),count);assert!(!raw.next().unwrap().is_empty());
 if with_args{assert_eq!(raw.next_back().unwrap(),"Z9");assert_eq!(raw.next().unwrap(),"alpha");}
 assert!(raw.next().is_none());assert!(raw.next_back().is_none());assert_eq!(raw.len(),0);
 let mut text=std::env::args();assert_eq!(text.len(),count);assert!(!text.next().unwrap().is_empty());
 if with_args{assert_eq!(text.next().unwrap(),"alpha");assert_eq!(text.next_back().unwrap(),"Z9");}assert!(text.next().is_none());assert!(text.next_back().is_none());
 assert_eq!(std::env::args().count(),count);support::done("os9_arguments");
}
