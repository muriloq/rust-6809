//! Byte-oriented regular expressions for dgrep and the line editor.
use crate::support::Result;
use alloc::{vec, vec::Vec};
use core::ops::Range;

enum Atom {
    Start,
    End,
    Literal(u8),
    Any,
    Alpha,
    Digit,
    Alnum,
    Space,
    Class {
        negated: bool,
        ranges: Vec<(u8, u8)>,
    },
}

#[derive(Clone, Copy)]
enum Repeat {
    One,
    Optional,
    Star,
    Plus,
}

pub struct Pattern {
    terms: Vec<(Atom, Repeat)>,
    insensitive: bool,
}

impl Atom {
    fn accepts(&self, byte: u8, insensitive: bool) -> bool {
        let fold = |value: u8| {
            if insensitive {
                value.to_ascii_lowercase()
            } else {
                value
            }
        };
        match self {
            Self::Literal(value) => fold(*value) == fold(byte),
            Self::Any => byte != b'\n',
            Self::Alpha => byte.is_ascii_alphabetic(),
            Self::Digit => byte.is_ascii_digit(),
            Self::Alnum => byte.is_ascii_alphanumeric(),
            Self::Space => byte <= b' ',
            Self::Class { negated, ranges } => {
                let selected = ranges
                    .iter()
                    .any(|&(low, high)| fold(low) <= fold(byte) && fold(byte) <= fold(high));
                selected != *negated
            }
            Self::Start | Self::End => false,
        }
    }
}

impl Pattern {
    pub fn compile(bytes: &[u8], dgrep: bool) -> Result<Self> {
        let mut terms = Vec::new();
        let mut cursor = 0;
        while let Some(&code) = bytes.get(cursor) {
            cursor += 1;
            let atom = match code {
                b'^' if terms.is_empty() => Atom::Start,
                b'$' if cursor == bytes.len() => Atom::End,
                b'.' => Atom::Any,
                b'\\' => Atom::Literal(take(bytes, &mut cursor)?),
                b':' if dgrep => match take(bytes, &mut cursor)? {
                    b'a' => Atom::Alpha,
                    b'd' => Atom::Digit,
                    b'n' => Atom::Alnum,
                    b' ' => Atom::Space,
                    _ => return Err(b"unknown pattern class"),
                },
                b'[' => {
                    let negated = bytes.get(cursor) == Some(&b'^');
                    cursor += usize::from(negated);
                    let mut ranges = Vec::new();
                    while bytes.get(cursor) != Some(&b']') || ranges.is_empty() {
                        let low = class_byte(bytes, &mut cursor)?;
                        let high = if bytes.get(cursor) == Some(&b'-')
                            && bytes.get(cursor + 1) != Some(&b']')
                        {
                            cursor += 1;
                            class_byte(bytes, &mut cursor)?
                        } else {
                            low
                        };
                        ranges.push((low, high));
                    }
                    cursor += 1;
                    Atom::Class { negated, ranges }
                }
                b'*' | b'+' if dgrep => return Err(b"repetition needs an atom"),
                _ => Atom::Literal(code),
            };
            let repeat = if matches!(atom, Atom::Start | Atom::End) {
                Repeat::One
            } else {
                match bytes.get(cursor) {
                    Some(b'*') => Repeat::Star,
                    Some(b'+') if dgrep => Repeat::Plus,
                    Some(b'-') if dgrep => Repeat::Optional,
                    _ => Repeat::One,
                }
            };
            cursor += usize::from(!matches!(repeat, Repeat::One));
            terms.push((atom, repeat));
        }
        Ok(Self {
            terms,
            insensitive: dgrep,
        })
    }

    pub fn find(&self, line: &[u8], start: usize) -> Option<Range<usize>> {
        if start > line.len() {
            return None;
        }
        // The table holds the longest matching end plus one for each possible
        // start, or zero for failure. Two columns suffice for concatenation.
        // Walking backward keeps repetitions bounded by the line length.
        let len = line.len();
        let mut next: Vec<usize> = (1..=len + 1).collect();
        let mut current = vec![0; len + 1];
        for (atom, repeat) in self.terms.iter().rev() {
            for pos in (start..=len).rev() {
                current[pos] = match atom {
                    Atom::Start => {
                        if pos == 0 {
                            next[pos]
                        } else {
                            0
                        }
                    }
                    Atom::End => {
                        if pos == len {
                            next[pos]
                        } else {
                            0
                        }
                    }
                    _ => {
                        let accept = line
                            .get(pos)
                            .is_some_and(|&byte| atom.accepts(byte, self.insensitive));
                        let consume = if accept { next[pos + 1] } else { 0 };
                        match repeat {
                            Repeat::One => consume,
                            Repeat::Optional => consume.max(next[pos]),
                            Repeat::Star => {
                                if accept {
                                    current[pos + 1].max(next[pos])
                                } else {
                                    next[pos]
                                }
                            }
                            Repeat::Plus => {
                                if accept {
                                    current[pos + 1].max(consume)
                                } else {
                                    0
                                }
                            }
                        }
                    }
                };
            }
            core::mem::swap(&mut current, &mut next);
        }
        next[start..].iter().position(|&end| end != 0).map(|index| {
            let begin = start + index;
            begin..next[begin] - 1
        })
    }
}

fn take(bytes: &[u8], cursor: &mut usize) -> Result<u8> {
    let byte = *bytes.get(*cursor).ok_or(b"incomplete pattern" as &[u8])?;
    *cursor += 1;
    Ok(byte)
}

fn class_byte(bytes: &[u8], cursor: &mut usize) -> Result<u8> {
    let byte = take(bytes, cursor)?;
    if byte == b'\\' {
        take(bytes, cursor)
    } else {
        Ok(byte)
    }
}
