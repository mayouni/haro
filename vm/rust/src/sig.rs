//! Named arguments and defaults: what a function says of its parameters, and where a call's arguments go. The compiler places the arguments
//! of a call whose function it knows; the machine those of a call it finds when the program runs. Both ask here, so both give one answer in
//! the same words.
//!
//! A signature is one text, carried by the `sig` word that stands before the function's code: the function's name, then each parameter's name
//! as a caller writes it (`piStartingAt` is StartingAt), parted by SEP, each followed by DEF and its default when it has one: `i` and an
//! integer, `k` and a constant's place, `v` an empty vector, `m` an empty map.
//!
//! A call's names are one text too, carried by the `labels` word before the call: one part for each argument, empty for one given by position.
use crate::words;

pub const SEP: u8 = 1;
pub const DEF: u8 = 2;
const MAX: usize = 64;
/// the longest fault is said in so many bytes
const LONG: usize = 1024;

/// A parameter: its name for a caller, and its default.
pub struct Param<'a> {
    pub label: &'a [u8],
    pub default: Option<&'a [u8]>,
}

pub struct Sig<'a> {
    pub name: &'a [u8],
    pub params: Vec<Param<'a>>,
}

impl<'a> Sig<'a> {
    pub fn read(text: &'a [u8]) -> Sig<'a> {
        let mut parts = text.split(|&b| b == SEP);
        let name = parts.next().unwrap_or_default();
        let param = |p: &'a [u8]| match p.iter().position(|&b| b == DEF) {
            Some(d) => Param { label: &p[..d], default: Some(&p[d + 1..]) },
            None => Param { label: p, default: None },
        };
        Sig { name, params: parts.take(MAX).map(param).collect() }
    }

    pub fn has_defaults(&self) -> bool {
        self.params.iter().any(|p| p.default.is_some())
    }
}

/// A parameter's name as a caller writes it: without `p`, its type's letter, and a vector's letter of its elements.
pub fn label(name: &[u8]) -> &[u8] {
    let from = matches!(name.first(), Some(b'$' | b'@')) as usize;
    match name[from..].iter().position(u8::is_ascii_uppercase) {
        Some(i) => &name[from + i..],
        None => name,
    }
}

pub struct Fault {
    pub code: &'static str,
    pub words: Vec<u8>,
}

/// Where each parameter's value comes from: the place of an argument, or None for its default. `names` is the call's names, or None for a call
/// by position.
pub fn place(s: &Sig, argc: usize, names: Option<&[u8]>) -> Result<Vec<Option<usize>>, Fault> {
    let fault = |code, mut words: Vec<u8>| {
        if words.len() > LONG {
            words = b"the call does not fit the function's parameters".to_vec();
        }
        Err(Fault { code, words })
    };
    let mut slots = vec![None; s.params.len()];
    let mut given = names.unwrap_or_default().split(|&b| b == SEP);
    for a in 0..argc {
        let nm = if names.is_some() { given.next().unwrap_or_default() } else { b"" };
        let mut p = a;
        if !nm.is_empty() {
            let mut found = 0;
            for (k, x) in s.params.iter().enumerate() {
                if x.label == nm {
                    found += 1;
                    p = k;
                }
            }
            if found == 0 {
                let mut w = words!["`", s.name, "` has no parameter ", nm, " -- its parameters are "];
                w.extend(s.params.iter().map(|p| p.label).collect::<Vec<_>>().join(&b", "[..]));
                w.truncate(LONG);
                return Err(Fault { code: "UNKNOWN_NAMED_ARGUMENT", words: w });
            }
            if found > 1 {
                return fault("ARGUMENT_AMBIGUOUS", words!["`", s.name, "` has ", found, " parameters named ", nm, ": give them by position"]);
            }
        }
        match slots.get_mut(p) {
            None => return fault("R20", b"Calling function with extra number of parameters".to_vec()),
            Some(Some(_)) => return fault("ARGUMENT_TWICE", words!["`", s.name, "` is given ", s.params[p].label, " twice"]),
            Some(slot) => *slot = Some(a),
        }
    }
    match s.params.iter().zip(&slots).find(|(p, slot)| slot.is_none() && p.default.is_none()) {
        Some((p, _)) => fault("ARGUMENT_MISSING", words!["`", s.name, "` is not given ", p.label, ", which has no default"]),
        None => Ok(slots),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn arguments_go_where_they_are_named() {
        let s = Sig::read(b"Find\x01What\x01StartingAt\x02i1\x01Case\x02k4");
        assert!(s.has_defaults() && s.params[1].default == Some(b"i1"));
        assert_eq!(place(&s, 2, Some(b"\x01Case")).ok(), Some(vec![Some(0), None, Some(1)]));
        let why = |argc, names| place(&s, argc, names).err().map(|f| (f.code, String::from_utf8(f.words).unwrap()));
        assert_eq!(why(0, None).unwrap().0, "ARGUMENT_MISSING");
        assert_eq!(why(4, None).unwrap().0, "R20");
        assert_eq!(why(2, Some(b"\x01What")).unwrap(), ("ARGUMENT_TWICE", "`Find` is given What twice".into()));
        assert_eq!(why(2, Some(b"\x01Row")).unwrap().1, "`Find` has no parameter Row -- its parameters are What, StartingAt, Case");
        assert_eq!((label(b"piStartingAt"), label(b"$x")), (&b"StartingAt"[..], &b"$x"[..]));
    }
}
