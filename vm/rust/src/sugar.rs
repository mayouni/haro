//! A program that loads a language's declaration writes the language's name where a type's name stands (doc/TYPES.md, T7):
//!
//! - `signal.Judge(tText)` reads `HaroLang("signal").Judge(tText)`, and so does every other method of a language, `signal.Never("lamp")` (v0.114);
//! - `signal'red'`, in any of the three quotes, reads `HaroLang("signal").Judge('red')`, and is judged here, when the program is compiled: a text
//!   its court refuses is the file's fault, at its line, in the court's words;
//! `of signal`, which says what a name or an answer holds, is the token pass's to read (plan.rs).
//!
//! Texts and comments are left alone, and what is put in is kept as inserts, in the file's bytes.
use crate::plan::{Fault, Insert, find, in_profile, trim};
use crate::plant::planted;
use crate::promise;

const R_JUDGE: &str =
    "UNJUDGED_DOOR -- in the proof profile a program writes its doors, doors'DEFINE ROOT ...', and judges no other text as its own; written";

pub struct Sugar {
    pub text: Vec<u8>,
    pub inserts: Vec<Insert>,
    pub fault: Option<Fault>,
}

/// Whether a `.haro` file is a language's declaration: its first word is DEFINE.
pub fn is_declaration(src: &[u8]) -> bool {
    let mut i = 0;
    while i < src.len() {
        if b" \t\r\n".contains(&src[i]) {
            i += 1;
        } else if src[i] == b'#' || src[i..].starts_with(b"--") {
            i = find(src, i, b'\n').unwrap_or(src.len());
        } else {
            break;
        }
    }
    src[i..].starts_with(b"DEFINE ") || src[i..].starts_with(b"DEFINE\t")
}

/// the name after `DEFINE LANGUAGE`
pub fn declared_language(src: &[u8]) -> Option<&[u8]> {
    let key = b"DEFINE LANGUAGE";
    let rest = &src[src.windows(key.len()).position(|w| w == key)? + key.len()..];
    let rest = &rest[rest.iter().take_while(|b| matches!(b, b' ' | b'\t')).count()..];
    let n = rest.iter().take_while(|b| word_byte(**b)).count();
    (n > 0).then(|| &rest[..n])
}

/// the text after the first VERSION, empty when there is none
pub fn declared_version(src: &[u8]) -> &[u8] {
    let of = || {
        let at = src.windows(7).position(|w| w == b"VERSION")?;
        let from = find(src, at, b'"')? + 1;
        Some(&src[from..find(src, from, b'"')?])
    };
    of().unwrap_or_default()
}

/// The words and the signs of a declaration, in order: what its texts and its comments hold is none of them
fn words_of(src: &[u8]) -> impl Iterator<Item = &[u8]> {
    let mut i = 0;
    std::iter::from_fn(move || {
        while i < src.len() {
            let from = i;
            i = match src[i] {
                q @ (b'"' | b'\'' | b'`') => find(src, i + 1, q).map_or(src.len(), |at| at + 1),
                b'#' => find(src, i, b'\n').unwrap_or(src.len()),
                b'-' if src[i..].starts_with(b"--") => find(src, i, b'\n').unwrap_or(src.len()),
                b if word_byte(b) => i + src[i..].iter().take_while(|b| word_byte(**b)).count(),
                _ => i + 1,
            };
            if !matches!(src[from], b'"' | b'\'' | b'`' | b'#' | b' ' | b'\t' | b'\r' | b'\n') && !src[from..i].starts_with(b"--") {
                return Some(&src[from..i]);
            }
        }
        None
    })
}

/// The doors that a declaration says its language NEEDS, as the bits of promise.rs
pub fn declared_needs(src: &[u8]) -> u16 {
    let language = words_of(src).skip_while(|w| *w != b"LANGUAGE").take_while(|w| *w != b"DEFINE");
    let listed = language.skip_while(|w| *w != b"NEEDS").skip(1).take_while(|w| *w != b"]");
    listed.filter_map(|w| promise::DOORS.iter().position(|d| d.as_bytes() == w)).fold(0, |all, d| all | 1 << d)
}

/// What the proof profile refuses of a declaration of doors: a root that is no folder
pub fn anywhere(src: &[u8]) -> Option<String> {
    let all: Vec<&[u8]> = words_of(src).collect();
    let has = all.windows(2).any(|w| w == [&b"ANYWHERE"[..], b"yes"]);
    has.then(|| "ROOT_ANYWHERE: in the proof profile a root is a folder, and this declaration has one that is ANYWHERE".into())
}

/// Every file a text loads by a line that begins with `load`, as the line writes it.
pub fn loads(src: &[u8]) -> impl Iterator<Item = &[u8]> {
    src.split(|&b| b == b'\n').filter_map(|line| {
        let rest = trim(trim(line, b" \t\r").strip_prefix(b"load")?, b" \t");
        let q = *rest.first().filter(|b| matches!(b, b'"' | b'\'' | b'`'))?;
        let end = find(rest, 1, q)?;
        (end > 1).then(|| &rest[1..end])
    })
}

fn word_byte(b: u8) -> bool {
    b.is_ascii_alphanumeric() || b == b'_'
}

/// Whether a language is asked something where its name ends: `.Judge(`, and since v0.114 `.Example(` and every other method of a language
fn asks(rest: &[u8]) -> bool {
    let Some(name) = rest.strip_prefix(b".") else { return false };
    let n = name.iter().take_while(|b| word_byte(**b)).count();
    n > 0 && name.get(n) == Some(&b'(') && (name.starts_with(b"Judge(") || !planted("asks-only-judge"))
}

struct Out<'s> {
    src: &'s [u8],
    text: Vec<u8>,
    inserts: Vec<Insert>,
    row: u32,
}

impl Out<'_> {
    fn put(&mut self, at: usize, s: &[u8]) {
        self.text.extend(s);
        self.inserts.push(Insert { pos: at as u32, len: s.len() as u32 });
    }

    /// the file's own bytes, the lines among them counted
    fn copy(&mut self, from: usize, to: usize) {
        let s = &self.src[from..to];
        self.text.extend(s);
        self.row += s.iter().filter(|&&b| b == b'\n').count() as u32;
    }
}

/// Read the names of `langs` in a text. `judge` asks a language's court of a literal, and answers its refusal.
pub fn read(src: &[u8], langs: &[Vec<u8>], judge: &mut dyn FnMut(&[u8], &[u8]) -> Option<String>) -> Sugar {
    // a file that loads no language is read as it stands
    if langs.is_empty() {
        return Sugar { text: src.to_vec(), inserts: vec![], fault: None };
    }
    let proof = in_profile(src);
    let mut o = Out { src, text: Vec::with_capacity(src.len() + 64), inserts: vec![], row: 0 };
    let mut fault: Option<Fault> = None;
    let mut i = 0;
    while i < src.len() {
        let ch = src[i];
        if ch == b'\n' {
            o.copy(i, i + 1);
            i += 1;
            continue;
        }
        if matches!(ch, b'"' | b'\'' | b'`') {
            let e = find(src, i + 1, ch).unwrap_or(src.len() - 1) + 1;
            o.copy(i, e);
            i = e;
            continue;
        }
        if ch == b'#' {
            let e = find(src, i, b'\n').unwrap_or(src.len());
            o.copy(i, e);
            i = e;
            continue;
        }
        if !word_byte(ch) || (i > 0 && (word_byte(src[i - 1]) || matches!(src[i - 1], b'.' | b'$'))) {
            o.text.push(ch);
            i += 1;
            continue;
        }
        let e = i + src[i..].iter().take_while(|b| word_byte(**b)).count();
        let word = &src[i..e];
        let is_lang = |w: &[u8]| langs.iter().any(|l| l == w);
        if is_lang(word) && asks(&src[e..]) {
            if proof && word == b"doors" && src[e..].starts_with(b".Judge(") && fault.is_none() && !planted("own-doors") {
                fault = Some(Fault { why: R_JUDGE.into(), word: b"Judge".to_vec(), row: o.row });
            }
            o.put(i, b"HaroLang(\"");
            o.copy(i, e);
            o.put(e, b"\")");
            i = e;
            continue;
        }
        if is_lang(word) && matches!(src.get(e), Some(b'"' | b'\'' | b'`')) {
            // a literal: the text runs to the next quote of its kind
            let q = find(src, e + 1, src[e]).unwrap_or(src.len() - 1);
            if fault.is_none()
                && let Some(refusal) = judge(word, src.get(e + 1..q).unwrap_or(b""))
            {
                let why = format!("the court of {} refuses this literal -- {refusal}; written", String::from_utf8_lossy(word));
                let line = find(src, e, b'\n').unwrap_or(src.len());
                fault = Some(Fault { why: why.into(), word: src[e..(q + 1).min(line)].to_vec(), row: o.row });
            }
            o.put(i, b"HaroLang(\"");
            o.copy(i, e);
            o.put(e, b"\").Judge(");
            o.copy(e, q + 1);
            o.put(q + 1, b")");
            i = q + 1;
            continue;
        }
        o.copy(i, e);
        i = e;
    }
    Sugar { text: o.text, inserts: o.inserts, fault }
}
