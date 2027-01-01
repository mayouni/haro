//! `haro fmt` on a `.haro` file: the blanks at the two ends of each line, and nothing else.
//!
//! A `.haro` file has one form for each construct, so its layout is a tab for each open block, one for the lines inside brackets, and one for a
//! statement that goes on from the line before. The lines come from the token pass that gives the parser its blocks (plan.rs), so the two cannot
//! disagree about where a block ends. A line that begins inside a text or a comment is left as it is.
//!
//! It refuses, and prints nothing: a file whose blocks do not close, one that closes a block with a word other than `end`, one the parser reads
//! with an error, a declaration. And what it made is not trusted: its bytes without blanks must be the file's, and its tree the file's tree.
use crate::parse::{self, Comments};
use crate::plan::{self, Choices, Fault, Lay, Line, Who, trim};
use crate::plant::planted;
use crate::tree::Tree;

/// The text of a `.haro` file laid out, or the words it is refused in.
pub fn format(src: &[u8], path: &str) -> Result<Vec<u8>, String> {
    if is_declaration(src) {
        return Err("a declaration is no code, and is left as it is".into());
    }
    let bom = if src.starts_with(b"\xEF\xBB\xBF") { 3 } else { 0 };
    let mut found = Lay { lines: vec![Line { start: bom, ..Line::default() }], old_end: None };
    plan::read(src, Who::File(path), &mut Choices::new(), None, Some(&mut found)).map_err(|f| said(&f))?;
    if let Some((word, row)) = found.old_end {
        return Err(format!("a block ends with `end`; written `{}`, line {}", String::from_utf8_lossy(&word), row + 1));
    }
    let before = tree_of(src, path)?;
    let out = lay(src, &found.lines, bom as usize);
    if !planted("fmtbytes") && !same_bytes(src, &out) {
        return Err("the layout would change the program's text".into());
    }
    let after = tree_of(&out, path)?;
    if !planted("fmttree") && !same_tree(&before, &after) {
        return Err("the layout would change how the program is read".into());
    }
    Ok(out)
}

fn said(f: &Fault) -> String {
    format!("{} `{}`, line {}", f.why, String::from_utf8_lossy(&f.word), f.row + 1)
}

/// whether the first word of the file's code is DEFINE
fn is_declaration(src: &[u8]) -> bool {
    let mut lines = src.split(|&b| b == b'\n').map(|l| trim(l, b" \t\r"));
    lines.find(|l| !(l.is_empty() || l[0] == b'#' || l.starts_with(b"--") || l.starts_with(b"//"))).is_some_and(|l| l.starts_with(b"DEFINE "))
}

fn tree_of(text: &[u8], path: &str) -> Result<Tree, String> {
    let r = parse::read(text, Who::File(path), &mut Choices::new(), None, Comments::All);
    if !r.tree.root().has_error() {
        return Ok(r.tree);
    }
    let why = "the parser reports an error in the file";
    Err(r.fault.map_or(why.into(), |f| format!("{why}: {}", said(&f))))
}

fn same_tree(x: &Tree, y: &Tree) -> bool {
    x.root().walk().map(|n| (n.kind(), n.count())).eq(y.root().walk().map(|n| (n.kind(), n.count())))
}

fn blank(b: &u8) -> bool {
    matches!(b, b' ' | b'\t' | b'\r' | b'\n')
}

fn same_bytes(x: &[u8], y: &[u8]) -> bool {
    x.iter().filter(|b| !blank(b)).eq(y.iter().filter(|b| !blank(b)))
}

fn word_byte(b: &u8) -> bool {
    b.is_ascii_alphanumeric() || *b == b'_'
}

/// how far in a line of code stands
fn level(src: &[u8], l: &Line, body: &[u8]) -> usize {
    // the brackets still open once those the line begins by closing are closed; each line that opened some counts once
    let closed = body.iter().filter(|b| !blank(b)).take_while(|b| matches!(b, b')' | b']' | b'}')).count();
    let mut rows = l.rows[..l.rows.len().saturating_sub(closed)].to_vec();
    rows.dedup();
    let word = &body[..body.iter().take_while(|b| word_byte(b)).count()];
    let divides = matches!(word, b"end" | b"again" | b"else" | b"elseif" | b"case" | b"catch" | b"finally");
    let depth = (l.depth as usize).saturating_sub(divides as usize);
    depth + rows.len() + (l.rows.is_empty() && goes_on(src, l, body, word)) as usize
}

/// whether the line goes on with the statement of the line of code before it
fn goes_on(src: &[u8], l: &Line, body: &[u8], word: &[u8]) -> bool {
    let Some(last) = l.last.map(|x| x as usize) else { return false };
    if (body[0] == b'.' && body.get(1).is_some_and(|b| !b.is_ascii_digit())) || matches!(word, b"and" | b"or") {
        return true;
    }
    let b = src[last];
    if b.is_ascii_alphanumeric() {
        let n = src[..last].iter().rev().take_while(|b| word_byte(b)).count();
        return matches!(&src[last - n..=last], b"and" | b"or" | b"not");
    }
    if matches!(b, b'+' | b'-') && last > 0 && src[last - 1] == b {
        return false; // `iN++` ends there
    }
    b"+-*/%=<>&|^,.".contains(&b)
}

fn lay(src: &[u8], lines: &[Line], bom: usize) -> Vec<u8> {
    let mut out = src[..bom].to_vec();
    // the text up to its last line that holds something
    let mut keep = out.len();
    let mut eol: &[u8] = b"\n";
    for (i, l) in lines.iter().enumerate() {
        let next = lines.get(i + 1);
        let next_raw = next.is_some_and(|n| n.raw);
        let whole = &src[l.start as usize..next.map_or(src.len(), |n| n.start as usize - 1)];
        let crlf = next.is_some() && whole.last() == Some(&b'\r');
        if i == 0 && crlf {
            eol = b"\r\n";
        }
        // the line's end is the program's own when the next line begins inside the same text or comment
        let end = whole.iter().rposition(|b| !matches!(b, b' ' | b'\t' | b'\r')).map_or(0, |x| x + 1);
        let text = if next_raw && !planted("fmtraw") { whole } else { &whole[..end] };
        let body = if l.raw && !planted("fmtraw") { text } else { &text[text.iter().take_while(|b| matches!(b, b' ' | b'\t')).count()..] };
        if !body.is_empty() {
            if !l.raw {
                out.resize(out.len() + level(src, l, body), b'\t');
            }
            out.extend(body);
        }
        if !body.is_empty() || l.raw || next_raw {
            keep = out.len();
        }
        if next.is_some() {
            out.extend(if crlf && !next_raw { &b"\r\n"[..] } else { b"\n" });
        }
    }
    out.truncate(keep);
    if keep > bom {
        out.extend(eol);
    }
    out
}
