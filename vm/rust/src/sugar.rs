//! A program that loads a language's declaration writes the language's name where a type's name stands (doc/TYPES.md, T7):
//!
//! - `signal.Judge(tText)` reads `HaroLang("signal").Judge(tText)`;
//! - `signal'red'`, in any of the three quotes, reads `HaroLang("signal").Judge('red')`, and is judged here, when the program is compiled: a text
//!   its court refuses is the file's fault, at its line, in the court's words;
//! - `of signal` on a definition's header is read as blanks and kept as a mark, from which the parser writes the check (parse.rs); `of` before a
//!   word that is no language of the file is the file's fault.
//!
//! Texts and comments are left alone, and what is put in is kept as inserts, in the file's bytes.
use crate::parse::OfMark;
use crate::plan::{Fault, Insert, find, trim};

pub struct Sugar {
    pub text: Vec<u8>,
    pub inserts: Vec<Insert>,
    pub ofs: Vec<OfMark>,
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

struct Out<'s> {
    src: &'s [u8],
    text: Vec<u8>,
    inserts: Vec<Insert>,
    row: u32,
    line_start: usize,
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
        if let Some(nl) = s.iter().rposition(|&b| b == b'\n') {
            self.line_start = from + nl + 1;
        }
    }
}

/// Read the names of `langs` in a text. `judge` asks a language's court of a literal, and answers its refusal.
pub fn read(src: &[u8], langs: &[Vec<u8>], judge: &mut dyn FnMut(&[u8], &[u8]) -> Option<String>) -> Sugar {
    // a file that loads no language is read as it stands: an `of` there is the parser's to refuse
    if langs.is_empty() {
        return Sugar { text: src.to_vec(), inserts: vec![], ofs: vec![], fault: None };
    }
    let mut o = Out { src, text: Vec::with_capacity(src.len() + 64), inserts: vec![], row: 0, line_start: 0 };
    let mut ofs = vec![];
    let mut fault: Option<Fault> = None;
    let mut before: &[u8] = b"";
    let mut i = 0;
    while i < src.len() {
        let ch = src[i];
        if ch == b'\n' {
            before = b"";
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
        if is_lang(word) && src[e..].starts_with(b".Judge(") {
            o.put(i, b"HaroLang(\"");
            o.copy(i, e);
            o.put(e, b"\")");
            (i, before) = (e, word);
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
            (i, before) = (q + 1, word);
            continue;
        }
        if word == b"of" && !before.is_empty() {
            let head = &src[o.line_start..i];
            let head = &head[head.iter().take_while(|b| matches!(b, b' ' | b'\t')).count()..];
            let on_header = head.starts_with(b"func ") || head.starts_with(b"def ");
            let w = e + src[e..].iter().take_while(|b| matches!(b, b' ' | b'\t')).count();
            // a capital names a choice, which the token pass reads (plan.rs)
            let n = if src.get(w).is_some_and(u8::is_ascii_uppercase) { 0 } else { src[w..].iter().take_while(|b| word_byte(**b)).count() };
            let named = &src[w..w + n];
            let blank = |o: &mut Out| o.text.resize(o.text.len() + (w + n - i), b' ');
            if is_lang(named) && on_header {
                // inside the parentheses it is the parameter before it; after them, the definition's answer
                let count = |c: u8| src[o.line_start..i].iter().filter(|&&b| b == c).count();
                let inside = count(b'(') > count(b')');
                ofs.push(OfMark { row: o.row, name: inside.then(|| before.to_vec()), lang: named.to_vec() });
                blank(&mut o);
                i = w + n;
                continue;
            }
            let mut refuse = |why: &'static str, word: &[u8]| {
                fault.get_or_insert_with(|| Fault { why: why.into(), word: word.to_vec(), row: o.row });
            };
            if is_lang(named) {
                refuse("`of` stands on a definition's header, for a parameter or for its answer; written", b"of");
            } else if on_header && !named.is_empty() {
                // the header is read as it would be without the two words, so nothing else is said of it. The word stays in the text, by which
                // the fault's line is found, as a comment
                refuse("`of` names a language this file loads; written", named);
                blank(&mut o);
                let line = find(src, w + n, b'\n').unwrap_or(src.len());
                o.copy(w + n, line);
                o.put(line, b" # ");
                o.put(line, named);
                i = line;
                continue;
            }
        }
        o.copy(i, e);
        (i, before) = (e, word);
    }
    Sugar { text: o.text, inserts: o.inserts, ofs, fault }
}
