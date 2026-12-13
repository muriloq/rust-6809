#[macro_use]mod support;
use std::collections::{VecDeque,LinkedList,BinaryHeap};
fn main(){let k=support::input();let mut v=vec![k,2,1,k];v.sort();assert_eq!(v,[1,2,k,k]);v.dedup();assert_eq!(v,[1,2,k]);
let mut q=VecDeque::new();q.push_back(k);q.push_front(7);assert_eq!(q.pop_back(),Some(k));assert_eq!(q.pop_front(),Some(7));
let mut list=LinkedList::new();list.push_back(k);list.push_front(1);assert_eq!(list.pop_back(),Some(k));assert_eq!(list.pop_front(),Some(1));
let mut heap=BinaryHeap::new();heap.push(k);heap.push(3);assert_eq!(heap.pop(),Some(k));assert_eq!(heap.pop(),Some(3));support::done("collections_seq");}
