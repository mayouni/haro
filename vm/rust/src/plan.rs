//! The token pass of a `.haro` file: what its tokens say before it is parsed.
//!
//! In a `.haro` file every block and every definition ends with `end`, so the file's structure is in its tokens: each opener is closed by the
//! next `end` (`again` for a `do`) that no inner opener took. This pass finds that structure, and the words whose reading depends on where they
//! stand: a line's `print`, a `maybe` that ends a header, an `else` that resolves a maybe, a map's `:`, a `record`, a `choice`, an argument's
//! name, a parameter's default, a range's `to`. The parser (parse.rs) reads the file's own text and takes these from here.
//!
//! A file whose structure the tokens do not close is refused: the first fault, with its word and its line.
use crate::compile::Compiler;
use crate::kind::K;
use crate::order::InOrder;
use crate::plant::planted;
use crate::promise;
use std::borrow::Cow;
use std::collections::HashMap;

/// A text put in before byte `pos` of a file: `len` bytes. A list of them is in the order of the text.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Insert {
    pub pos: u32,
    pub len: u32,
}

/// The byte of the file that byte `at` of the text with its inserts came from; a byte that was put in is the place it was put.
pub fn file_byte(inserts: &[Insert], at: u32) -> u32 {
    let mut shift = 0;
    for x in inserts {
        let start = x.pos + shift;
        if at < start {
            break;
        }
        if at < start + x.len {
            return x.pos;
        }
        shift += x.len;
    }
    at - shift
}

/// Why a file is refused, what was written there, and its line, from 0.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Fault {
    pub why: Cow<'static, str>,
    pub word: Vec<u8>,
    pub row: u32,
}

pub const R_OF: &str = "`of` names a language this file loads, a choice, or a place, an endpoint or an invocation; written";
pub const R_OFAWAY: &str = "`of` stands after a parameter, after the header of a definition that answers, or after an attribute where its class declares it; written";
pub const R_NOEND: &str = "a definition ends with `end`, and this one has none; written";
pub const R_STRAY: &str = "an `end` closes nothing here; written";
pub const R_ONELINE: &str = "a definition's body starts on the line after its header; written";
pub const R_HEADLINE: &str = "a definition's header is written on one line; written";
pub const R_ENDWORD: &str = "one spelling: `end`; written";
pub const R_RECDEF: &str = "a record holds fields and no method; written";
pub const R_CHOICE: &str = "a choice holds names, one a line, each beginning with a capital; written";
pub const R_CHOICE2: &str = "a choice names each value once; written";
pub const R_CHOICE3: &str = "a choice of this name is declared already, with other values; written";
pub const R_DOOR: &str =
    "DOOR_UNKNOWN -- a door is filesystem, process, network, environment, dynamic_load, gpio, threads, clock or inference; written";
pub const R_DOORTWICE: &str = "a door is named once; written";
pub const R_USES: &str =
    "what a function uses is a list of doors on its header's line -- uses [filesystem, clock], and uses [] for none; written";
pub const R_HEADORDER: &str = "a header ends with `of`, `maybe`, `unjudged`, `uses [...]` and `total`, in this order; written";
pub const R_PROFILE: &str = "a profile is one line: profile proof, profile proof needs [filesystem], or profile proof of doors; written";
pub const R_PROFILENAME: &str = "PROFILE_UNKNOWN -- a profile is `proof`; written";
pub const R_PROFILEFIRST: &str = "a profile stands before every other statement of its file; written";
pub const R_PROFILEOF: &str = "`of` names a language that this file loads; written";
pub const R_PROFILELOAD: &str = "NOT_CLOSED -- a library that is loaded while the program runs is outside the proof profile; written";
pub const R_DEFAULT: &str = "a default is a literal -- a number, a text, true, false, [], [:] or a choice's value -- so a call that leaves it out evaluates nothing; written";

/// what a definition's header ends with when its answer came through a door
const UNJUDGED: &[u8] = b"unjudged";

/// Whether a file is in the proof profile, asked before it is read: its first statement says it
pub fn in_profile(src: &[u8]) -> bool {
    let from = first_code(src);
    let rest = |w: &[u8], at: usize| src[at..].starts_with(w).then(|| at + w.len());
    let named = rest(b"profile", from).map(|at| (at, past_blank(src, at))).filter(|x| x.1 > x.0).and_then(|x| rest(b"proof", x.1));
    named.is_some_and(|at| !src.get(at).copied().is_some_and(word_byte))
}

/// where a file's first statement begins: after its byte order mark, its first comments and its empty lines
pub fn first_code(src: &[u8]) -> usize {
    let mut i = if src.starts_with(BOM) { BOM.len() } else { 0 };
    loop {
        i = past(src, i, b" \t\r\n");
        if i == src.len() {
            return i;
        }
        let to = if line_comment(src, i) {
            find(src, i, b'\n')
        } else if src[i..].starts_with(b"/*") {
            find_close(src, i + 2).map(|at| at + 2)
        } else {
            return i;
        };
        let Some(to) = to else { return src.len() };
        i = to;
    }
}

const BOM: &[u8] = b"\xEF\xBB\xBF";

/// where the code of a line ends, read from `i` on: before its comment, and the blanks before that
fn code_end(src: &[u8], i: usize) -> usize {
    let (mut j, mut last) = (i, i);
    while j < src.len() && src[j] != b'\n' && !line_comment(src, j) {
        if quote(src[j]) {
            let Some(close) = find(src, j + 1, src[j]) else { break };
            j = close;
            last = close + 1;
        } else if !matches!(src[j], b' ' | b'\t' | b'\r') {
            last = j + 1;
        }
        j += 1;
    }
    last
}

/// Whether the line that holds `at` is a definition's header, and its name stands before `at`
fn def_line(src: &[u8], at: usize) -> bool {
    let from = src[..at].iter().rposition(|&b| b == b'\n').map_or(0, |nl| nl + 1);
    let line = trim(&src[from..at], b" \t");
    let name = line.strip_prefix(b"func").or_else(|| line.strip_prefix(b"def")).map(|n| trim(n, b" \t"));
    name.is_some_and(|n| !n.is_empty() && matches!(line[line.len() - n.len() - 1], b' ' | b'\t'))
}

/// What the parser reads otherwise than it is written, in bytes of the file.
#[derive(Debug, Default)]
pub struct Plan {
    /// where each definition's header ends, in order, and where its `end` stands
    pub heads: Vec<u32>,
    pub ends: Vec<u32>,
    pub prints: Vec<u32>,
    pub maybes: Vec<u32>,
    /// each `else` that resolves a maybe
    pub elses: Vec<u32>,
    /// a map's `:` between a key and its value, and the one of the empty map
    pub map_commas: Vec<u32>,
    pub map_blanks: Vec<u32>,
    pub records: Vec<u32>,
    /// what is read as nothing: an argument's name with its `:`, a default with its `=`, a choice
    pub blanks: Vec<(u32, u32)>,
    pub tos: Vec<u32>,
}

/// A name an argument is given by (`pos` is where its value begins), a parameter's default or its `of` (`pos` is where its name begins).
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Mark {
    pub pos: u32,
    pub text: Vec<u8>,
}

/// `choice Direction ... end`: its name, its values in order, the row it begins on.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Choice {
    pub name: Vec<u8>,
    pub values: Vec<Vec<u8>>,
    pub row: u32,
}

/// The first line of a file in the proof profile (D159), `profile proof needs [clock]`: the doors that the file needs, as it lists them, or as the
/// language that it is `of` NEEDS them; neither when it says nothing.
#[derive(Clone, Debug, Default, PartialEq, Eq)]
pub struct Profile {
    pub row: u32,
    pub doors: u16,
    pub listed: bool,
    pub of: Vec<u8>,
}

/// What the compiler reads beside the tree.
#[derive(Debug, Default)]
pub struct Marks {
    pub profile: Option<Profile>,
    /// the rows that end with `maybe`
    pub maybe_rows: Vec<u32>,
    /// the rows of the definitions whose header ends with `unjudged`: what they answer came from outside
    pub unjudged_rows: Vec<u32>,
    /// the rows of the definitions that promise something, and what: the bits of promise.rs
    pub promises: Vec<(u32, u16)>,
    /// the row and column of each `else` that resolves a maybe, and of each map's `[`
    pub else_at: Vec<(u32, u32)>,
    pub record_rows: Vec<u32>,
    pub map_at: Vec<(u32, u32)>,
    pub labels: Vec<Mark>,
    pub defaults: Vec<Mark>,
    /// what each `of` says, at the name it is said of -- a parameter, an attribute, or the definition that answers: the letter of what holds it
    /// (`s` a sentence, `k` a choice's value, `h` a place, an endpoint or an invocation), then the word written
    pub ofs: Vec<Mark>,
    pub tos: bool,
    pub choices: Vec<Choice>,
}

/// The choice each name names, over every file read, with the file that declares it.
pub type Choices = HashMap<Vec<u8>, (String, Choice)>;

/// Whose text is read. An `Eval`'s is no file: the function it is compiled in is written by the compiler, without an `end`, and the choices it
/// declares are its own.
#[derive(Clone, Copy, PartialEq, Eq)]
pub enum Who<'a> {
    File(&'a str),
    Eval,
}

/// What the pass knows where a line begins, for `haro fmt`: the blocks open there, the line each open bracket was opened on, whether the line
/// begins inside a text or a comment, and the last byte of code before it.
#[derive(Debug, Default)]
pub struct Line {
    pub start: u32,
    pub depth: u32,
    pub rows: Vec<u32>,
    pub raw: bool,
    pub last: Option<u32>,
}

/// Kept for `haro fmt` alone: the lines, and the first block closed by a word that Haro no longer writes, with its row.
#[derive(Default)]
pub struct Lay {
    pub lines: Vec<Line>,
    pub old_end: Option<(Vec<u8>, u32)>,
}

const fn bytes(not: &[u8]) -> [bool; 256] {
    let mut t = [true; 256];
    let mut i = 0;
    while i < not.len() {
        t[not[i] as usize] = false;
        i += 1;
    }
    t
}

/// a byte of a name: anything but a blank and the signs, quotes and comment characters
static NAME: [bool; 256] = bytes(b" \t\n\r;\"'`#+*/%.,()=<>![]{}:&|~^?-");

pub fn name_byte(b: u8) -> bool {
    NAME[b as usize]
}

fn word_byte(b: u8) -> bool {
    b.is_ascii_alphanumeric() || b == b'_'
}

/// the place of a byte at or after `from`
pub fn find(src: &[u8], from: usize, b: u8) -> Option<usize> {
    src.get(from..)?.iter().position(|&x| x == b).map(|i| from + i)
}

/// where the `*/` of a comment stands, at or after `from`
pub fn find_close(src: &[u8], from: usize) -> Option<usize> {
    src.get(from..)?.windows(2).position(|w| w == b"*/").map(|i| from + i)
}

/// the first byte at or after `i` that is none of `skip`
fn past(src: &[u8], mut i: usize, skip: &[u8]) -> usize {
    while i < src.len() && skip.contains(&src[i]) {
        i += 1;
    }
    i
}

fn past_blank(src: &[u8], i: usize) -> usize {
    past(src, i, b" \t")
}

fn past_while(src: &[u8], mut i: usize, is: fn(u8) -> bool) -> usize {
    while i < src.len() && is(src[i]) {
        i += 1;
    }
    i
}

fn line_comment(src: &[u8], i: usize) -> bool {
    src[i] == b'#' || (src[i] == b'/' && src.get(i + 1) == Some(&b'/'))
}

fn quote(b: u8) -> bool {
    matches!(b, b'"' | b'\'' | b'`')
}

pub fn trim<'a>(t: &'a [u8], skip: &[u8]) -> &'a [u8] {
    let from = past(t, 0, skip);
    let mut to = t.len();
    while to > from && skip.contains(&t[to - 1]) {
        to -= 1;
    }
    &t[from..to]
}

/// whether nothing but a comment follows on the line
fn ends_line(src: &[u8], from: usize) -> bool {
    let i = past(src, from, b" \t\r");
    i >= src.len() || src[i] == b'\n' || src[i] == b'#'
}

/// where the next token begins at or after `from`: blanks, line ends and comments passed over
fn next_code(src: &[u8], from: usize) -> usize {
    let mut i = from;
    while i < src.len() {
        if b" \t\r\n".contains(&src[i]) {
            i += 1;
        } else if line_comment(src, i) {
            i = find(src, i, b'\n').unwrap_or(src.len());
        } else if src[i..].starts_with(b"/*") {
            match find_close(src, i + 2) {
                Some(c) => i = c + 2,
                None => return src.len(),
            }
        } else {
            return i;
        }
    }
    i
}

/// a definition's or a block's opener, until its `end`
struct Open {
    def: bool,
    row: u32,
    head_end: u32,
    name: (usize, usize),
    braced: bool,
    record: bool,
    /// a class or a record: a name at the head of a line in it is an attribute
    class: bool,
    choice: bool,
}

struct Bracket {
    ch: u8,
    row: u32,
    col: u32,
    map: bool,
    call: bool,
}

/// whether a `(` after the word opens a group and not a call
fn group_word(w: &[u8]) -> bool {
    matches!(w, b"print" | b"in" | b"to" | b"step" | b"maybe" | b"or" | b"record") || K::word_any_case(w).is_some_and(K::is_keyword)
}

/// Whether src[from..last] is a list of names with commas between, and nothing else. The first is no keyword, since a keyword there starts a
/// statement.
fn bare_list(src: &[u8], from: usize, last: usize) -> bool {
    let src = &src[..last];
    let mut g = from;
    let mut first = true;
    loop {
        let s = g;
        g = past_while(src, g, name_byte);
        let w = &src[s..g];
        if w.is_empty() || (first && (matches!(w, b"print" | b"maybe" | b"uses" | b"total") || K::word_any_case(w).is_some_and(K::is_keyword))) {
            return false;
        }
        first = false;
        g = past_blank(src, g);
        if g == last {
            return true;
        }
        if src[g] != b',' {
            return false;
        }
        g = past_blank(src, g + 1);
    }
}

/// whether `t` is a literal, which a parameter's default must be
fn default_literal(t: &[u8]) -> bool {
    let Some(&first) = t.first() else { return false };
    if quote(first) {
        return t.len() >= 2 && find(t, 1, first) == Some(t.len() - 1);
    }
    if matches!(t, b"true" | b"false") {
        return true;
    }
    if first == b'[' {
        let inside = trim(&t[1..], b" \t");
        return inside == b"]" || (inside.len() >= 2 && inside[0] == b':' && trim(&inside[1..], b" \t") == b"]");
    }
    if first.is_ascii_uppercase() {
        let Some(dot) = find(t, 0, b'.') else { return false };
        return t.get(dot + 1).is_some_and(u8::is_ascii_uppercase) && t.iter().enumerate().all(|(i, &b)| i == dot || word_byte(b));
    }
    let k = past(t, (first == b'-') as usize, b" ");
    if !t.get(k).is_some_and(u8::is_ascii_digit) {
        return false;
    }
    let hex = t[k] == b'0' && matches!(t.get(k + 1), Some(b'x' | b'X'));
    (k..t.len()).all(|i| word_byte(t[i]) || t[i] == b'.' || (matches!(t[i], b'+' | b'-') && !hex && matches!(t[i - 1], b'e' | b'E')))
}

struct Pass<'a> {
    src: &'a [u8],
    plan: Plan,
    marks: Marks,
    stack: Vec<Open>,
    brackets: Vec<Bracket>,
    /// the values of the choice being read
    values: Vec<Vec<u8>>,
    langs: Option<&'a [Vec<u8>]>,
    /// where each `of` that was read stands
    ofs_read: Vec<usize>,
    /// where what the header being read promises stands, `uses [...]` and `total`
    promise: Option<(usize, usize)>,
}

/// The token pass: the plan and the marks of a text, or the fault it is refused for. `langs` are the languages the file loads, or None where that is not known: `haro fmt` reads a file alone.
pub fn read(src: &[u8], who: Who, choices: &mut Choices, langs: Option<&[Vec<u8>]>, lay: Option<&mut Lay>) -> Result<(Plan, Marks), Fault> {
    let mut p = Pass { langs, ofs_read: vec![], promise: None, src, plan: Plan::default(), marks: Marks::default(), stack: vec![], brackets: vec![], values: vec![] };
    p.scan(who, choices, lay)?;
    // the function an Eval's text is compiled in is written by the compiler, without an `end`
    if let Some(o) = p.stack.iter().find(|o| o.def && !(o.row == 0 && who == Who::Eval)) {
        return Err(Fault { why: R_NOEND.into(), word: src[o.name.0..o.name.1].to_vec(), row: o.row });
    }
    p.plan.heads.ordered();
    p.marks.ofs.in_order(|m| m.pos);
    p.marks.tos = !p.plan.tos.is_empty();
    Ok((p.plan, p.marks))
}

impl Pass<'_> {
    fn push(&mut self, def: bool, row: u32, head_end: usize, name: (usize, usize)) -> &mut Open {
        self.stack.push(Open { def, row, head_end: head_end as u32, name, braced: false, record: false, class: false, choice: false });
        self.stack.last_mut().expect("just pushed")
    }

    fn scan(&mut self, who: Who, choices: &mut Choices, mut lay: Option<&mut Lay>) -> Result<(), Fault> {
        let src = self.src;
        let n = src.len();
        let fault = |why: &'static str, at: std::ops::Range<usize>, row| Err(Fault { why: why.into(), word: src[at].to_vec(), row });
        // a byte order mark stands before the first line, and not on it
        let mut i = if src.starts_with(BOM) && !planted("bom-line") { BOM.len() } else { 0 };
        let mut row = 0u32;
        let mut line_start = 0;
        // the last byte of code before this one, blanks left out: a line's end when nothing stands before it on its line. `a` stands for a
        // word, a quote for a text
        let mut prev = b'\n';
        // the same, line ends left out too
        let mut solid = 0u8;
        // the last word, when it is the last thing read, and the byte of code before it
        let mut word = (0, 0);
        let mut word_after = 0u8;
        // the word before this one opened a definition: this one is its name
        let mut after_def = false;
        // the bracket depth of a `for` whose own `to` is still to come
        let mut for_to: Option<usize> = None;
        let mut last_code: Option<u32> = None;
        while i < n {
            let ch = src[i];
            if ch == b'\n' {
                row += 1;
                prev = b'\n';
                i += 1;
                line_start = i;
                if let Some(l) = &mut lay {
                    let rows = self.brackets.iter().map(|b| b.row).collect();
                    l.lines.push(Line { start: i as u32, depth: self.stack.len() as u32, rows, raw: false, last: last_code });
                }
                continue;
            }
            if matches!(ch, b' ' | b'\t' | b'\r') {
                i += 1;
                continue;
            }
            let in_choice = self.stack.last().is_some_and(|o| o.choice);
            if in_choice && !word_byte(ch) && ch != b'#' {
                return fault(R_CHOICE, i..i + 1, row);
            }
            if quote(ch) {
                let Some(close) = find(src, i + 1, ch) else { return Ok(()) };
                row += lines_in(src, i, close, &mut lay);
                last_code = Some(close as u32);
                i = close + 1;
                (prev, solid, word) = (ch, ch, (0, 0));
                continue;
            }
            if line_comment(src, i) {
                i = find(src, i, b'\n').unwrap_or(n);
                continue;
            }
            if src[i..].starts_with(b"/*") {
                let Some(close) = find_close(src, i + 2) else { return Ok(()) };
                row += lines_in(src, i, close + 2, &mut lay);
                i = close + 2;
                continue;
            }
            last_code = Some(i as u32);
            if !word_byte(ch) && ch != b'$' && ch != b'@' {
                let w = &src[word.0..word.1];
                match ch {
                    b'[' | b'(' | b'{' => {
                        let call = ch == b'(' && !w.is_empty() && !group_word(w);
                        self.brackets.push(Bracket { ch, row, col: (i - line_start) as u32, map: false, call });
                    }
                    b']' | b')' | b'}' => {
                        self.brackets.pop();
                    }
                    b':' => self.map_colon(i, prev),
                    _ => {}
                }
                // `StartingAt:` where an argument of a call begins. A value's name begins with a small letter, so a capital there is no
                // range's left side
                if ch == b':'
                    && w.first().is_some_and(u8::is_ascii_uppercase)
                    && matches!(word_after, b'(' | b',')
                    && self.brackets.last().is_some_and(|b| b.call)
                    && !src[word.0..i].contains(&b'\n')
                {
                    self.marks.labels.push(Mark { pos: next_code(src, i + 1) as u32, text: w.to_vec() });
                    self.plan.blanks.push((word.0 as u32, i as u32 + 1));
                    (prev, solid, word) = (word_after, word_after, (0, 0));
                    i += 1;
                    continue;
                }
                // a block opened with a brace on its own line is closed by a brace: the compiler refuses both, naming `end`
                if ch == b'{' {
                    if let Some(o) = self.stack.last_mut().filter(|o| !o.def && o.row == row) {
                        o.braced = true;
                    }
                } else if ch == b'}' && self.stack.last().is_some_and(|o| o.braced) {
                    self.stack.pop();
                }
                (prev, solid, word) = (ch, ch, (0, 0));
                i += 1;
                continue;
            }
            let s = i;
            i = past_while(src, i + matches!(ch, b'$' | b'@') as usize, word_byte);
            let w = &src[s..i];
            last_code = Some(i as u32 - 1);
            let line_prev = prev;
            let was = word;
            let before = &src[was.0..was.1];
            word_after = solid;
            word = (s, i);
            solid = b'a';
            let named = !(matches!(prev, b'.' | b':') || matches!(ch, b'$' | b'@') || ch.is_ascii_digit());
            prev = b'a';
            if in_choice {
                self.choice_word((s, i), line_prev, row, who, choices)?;
                continue;
            }
            if !named {
                continue;
            }
            if let Some((_, to)) = self.promise.filter(|p| p.0 == s) {
                self.plan.blanks.push((s as u32, to as u32));
                last_code = Some(to as u32 - 1);
                i = to;
                after_def = false;
                continue;
            }
            match w {
                b"for" | b"foreach" => for_to = Some(self.brackets.len()),
                b"in" if for_to == Some(self.brackets.len()) => for_to = None,
                b"to" if for_to == Some(self.brackets.len()) => for_to = None,
                b"to" => {
                    // between two values it is a range's; after a keyword, or before what no value begins with, it is a name
                    let next = src.get(past_blank(src, i));
                    let value = matches!(before, b"true" | b"false" | b"this" | b"self") || !group_word(before);
                    let valued = matches!(line_prev, b')' | b']' | b'"' | b'\'' | b'`') || (line_prev == b'a' && !before.is_empty() && value);
                    if valued && !next.is_some_and(|b| b"=,)].:".contains(b)) {
                        self.plan.tos.push(s as u32);
                        (prev, solid, word) = (b'<', b'<', (0, 0));
                        continue;
                    }
                }
                b"profile" if line_prev == b'\n' && self.brackets.is_empty() => {
                    if let Some(to) = self.profile((s, i), row, word_after == 0 && who != Who::Eval)? {
                        last_code = Some(to as u32 - 1);
                        (i, word) = (to, (0, 0));
                        continue;
                    }
                }
                b"choice" if line_prev == b'\n' => {
                    let k = past_blank(src, i);
                    let e = past_while(src, k, word_byte);
                    if e > k && src[k].is_ascii_uppercase() && ends_line(src, e) {
                        self.push(true, row, 0, (k, e)).choice = true;
                        self.plan.blanks.push((s as u32, e as u32));
                        i = e;
                        last_code = Some(e as u32 - 1);
                        continue;
                    }
                }
                _ => {}
            }
            // a definition begins its line; `func` anywhere else is a function written in place, closed by its brace, and no `end` is its
            let def = matches!(w, b"func" | b"def" | b"class" | b"package" | b"record")
                && line_prev == b'\n'
                && src.get(past_blank(src, i)) != Some(&b'{');
            if matches!(w, b"func" | b"def") {
                let q = past_blank(src, past_while(src, past_blank(src, i), name_byte));
                if src.get(q) == Some(&b'(')
                    && let Some(bad) = self.defaults(q, row)
                {
                    return Err(bad);
                }
            }
            if def {
                after_def = self.header((s, i), row)?;
                continue;
            }
            match w {
                b"if" | b"while" | b"for" | b"foreach" | b"switch" | b"try" | b"do" => {
                    self.push(false, row, 0, (s, i));
                    continue;
                }
                b"within" | b"using" => {
                    // a block when a header follows on its line: a name, then `=`
                    let k = past_blank(src, i);
                    let e = past_while(src, k + matches!(src.get(k), Some(b'$' | b'@')) as usize, word_byte);
                    let q = past_blank(src, e);
                    if e > k && src.get(q) == Some(&b'=') && src.get(q + 1) != Some(&b'=') {
                        self.push(false, row, 0, (s, i));
                    }
                    continue;
                }
                b"endfunc" | b"endfunction" | b"endclass" | b"endpackage" => return fault(R_ENDWORD, s..i, row),
                b"maybe" => {
                    // the last word of its line, after something: a definition's header or an attribute's declaration says it may hold none
                    let mut q = past(src, i, b" \t\r");
                    if def_line(src, s) && src[q..].starts_with(UNJUDGED) && !src.get(q + UNJUDGED.len()).copied().is_some_and(word_byte) {
                        q = past(src, q + UNJUDGED.len(), b" \t\r");
                    }
                    q = self.past_promise(q);
                    if (q >= n || src[q] == b'\n' || line_comment(src, q)) && line_prev != b'\n' {
                        self.plan.maybes.push(s as u32);
                        self.marks.maybe_rows.push(row);
                        after_def = false;
                        continue;
                    }
                }
                b"of" if line_prev == b'a' && !before.is_empty() && !group_word(before) && !self.ofs_read.contains(&s) => {
                    if let Some(w) = of_word(src, s) {
                        // an attribute begins its line, in its class
                        let first = src[line_start..was.0].iter().all(|b| matches!(b, b' ' | b'\t'));
                        if first && self.brackets.is_empty() && self.stack.last().is_some_and(|o| o.class) {
                            self.read_of(Some(was), s, w, was.0, row)?;
                            self.plan.blanks.push((was.1 as u32, w.1 as u32));
                            (i, word) = (w.1, was);
                            last_code = Some(i as u32 - 1);
                            continue;
                        }
                        if self.kind_of(&src[w.0..w.1]).is_some() && !planted("ofaway") {
                            return fault(R_OFAWAY, s..i, row);
                        }
                    }
                }
                b"unjudged" if line_prev != b'\n' && def_line(src, s) => {
                    // the last word of a definition's header, after its name: what it answers came through a door
                    let q = self.past_promise(past(src, i, b" \t\r"));
                    if q >= n || src[q] == b'\n' || line_comment(src, q) {
                        self.plan.blanks.push((s as u32, i as u32));
                        self.marks.unjudged_rows.push(row);
                        after_def = false;
                        continue;
                    }
                }
                b"else" if line_prev != b'\n' => {
                    // an else after something on its line resolves a maybe -- unless an if opened on this line, whose else it is
                    if !self.stack.last().is_some_and(|o| !o.def && o.row == row) {
                        self.plan.elses.push(s as u32);
                        let from = src[..s].iter().rposition(|&b| b == b'\n').map_or(0, |nl| nl + 1);
                        self.marks.else_at.push((row, (s - from) as u32));
                        continue;
                    }
                }
                b"print" => {
                    // a definition's name is no statement: `def print` is a method called print
                    if !after_def {
                        self.plan.prints.push(s as u32);
                    }
                    after_def = false;
                    continue;
                }
                _ => {}
            }
            after_def = false;
            match w {
                b"again" => {
                    self.stack.pop();
                }
                // a block's end word in another spelling closes the block: the compiler refuses it, naming `end`
                b"ok" | b"next" | b"off" | b"done" | b"endif" | b"endwhile" | b"endfor" | b"endswitch" | b"endtry" => {
                    if self.stack.last().is_some_and(|o| !o.def) {
                        self.stack.pop();
                        if let Some(l) = &mut lay {
                            l.old_end.get_or_insert_with(|| (w.to_vec(), row));
                        }
                    }
                }
                b"end" => {
                    let Some(o) = self.stack.pop() else { return fault(R_STRAY, s..i, row) };
                    if o.def {
                        if o.row == row {
                            return fault(R_ONELINE, o.name.0..o.name.1, row);
                        }
                        self.plan.ends.push(s as u32);
                        self.plan.heads.push(o.head_end);
                    }
                }
                _ => {}
            }
        }
        Ok(())
    }

    /// The `:` of a map literal, after a key or in the empty map.
    fn map_colon(&mut self, i: usize, prev: u8) {
        let Some(top) = self.brackets.last_mut().filter(|b| b.ch == b'[') else { return };
        let empty = prev == b'[' && self.src.get(past_blank(self.src, i + 1)) == Some(&b']');
        if !empty && !matches!(prev, b'"' | b'\'' | b'`' | b'a' | b')' | b']') {
            return;
        }
        if empty { &mut self.plan.map_blanks } else { &mut self.plan.map_commas }.push(i as u32);
        if !top.map {
            top.map = true;
            self.marks.map_at.push((top.row, top.col));
        }
    }

    /// A word in a choice: a value of it, or its `end`.
    fn choice_word(&mut self, (s, e): (usize, usize), line_prev: u8, row: u32, who: Who, choices: &mut Choices) -> Result<(), Fault> {
        let src = self.src;
        let w = &src[s..e];
        self.plan.blanks.push((s as u32, e as u32));
        if w == b"end" && line_prev == b'\n' {
            let o = self.stack.pop().expect("a choice is open");
            let c = Choice { name: src[o.name.0..o.name.1].to_vec(), values: std::mem::take(&mut self.values), row: o.row };
            let why = if c.values.is_empty() {
                Some(R_CHOICE)
            } else if let Who::File(f) = who {
                // another file's choice of the same name must have the same values
                match choices.get(&c.name) {
                    Some((of, was)) if of != f => (was.values != c.values).then_some(R_CHOICE3),
                    _ => {
                        choices.insert(c.name.clone(), (f.to_string(), c.clone()));
                        None
                    }
                }
            } else {
                None
            };
            if let Some(why) = why {
                return Err(Fault { why: why.into(), word: c.name, row: c.row });
            }
            self.marks.choices.push(c);
            return Ok(());
        }
        let why = if line_prev != b'\n' || !w[0].is_ascii_uppercase() || !ends_line(src, e) {
            R_CHOICE
        } else if self.values.iter().any(|v| v == w) {
            R_CHOICE2
        } else {
            self.values.push(w.to_vec());
            return Ok(());
        };
        Err(Fault { why: why.into(), word: w.to_vec(), row })
    }

    /// The header of a definition, from the end of its first word: whether its name is still to come, or the fault.
    fn header(&mut self, (s, i): (usize, usize), row: u32) -> Result<bool, Fault> {
        let src = self.src;
        let w = &src[s..i];
        let fault = |why: &'static str, at: std::ops::Range<usize>| Err(Fault { why: why.into(), word: src[at].to_vec(), row });
        let last = code_end(src, i);
        let k = past_blank(src, i);
        let e = past_while(src, k, word_byte);
        let name = if e > k { (k, e) } else { (s, i) };
        let record = w == b"record";
        let method = matches!(w, b"func" | b"def");
        // `record` is a definition only before its name: `record = 5` gives a value to a name
        if record && e == k {
            return Ok(false);
        }
        if method && self.stack.iter().rev().find(|o| o.def).is_some_and(|o| o.record) {
            return fault(R_RECDEF, name.0..name.1);
        }
        // A function's or a method's header ends with its name, its parameter list and the words that say more; anything else on its line is refused. A brace
        // there is left to the rule that names it. The name is read by a name's own bytes, since it may hold `@` and begin with it.
        let ne = past_while(&src[..last.max(k)], k, name_byte);
        if method && ne > k {
            let line = &src[..last];
            let mut h = past_blank(line, ne);
            if line.get(h) == Some(&b'(') {
                match list_end(line, h) {
                    Some(end) => h = end,
                    None => return fault(R_HEADLINE, k..ne),
                }
            } else if h < last && bare_list(src, h, last) {
                // names with commas and no parentheses are a parameter list written the older way, which the compiler refuses by name
                h = last;
            }
            h = past_blank(line, h);
            if let Some(of) = of_word(line, h) {
                self.read_of(None, h, of, k, row)?;
                self.plan.blanks.push((h as u32, of.1 as u32));
                h = past_blank(line, of.1);
            }
            for said in [&b"maybe"[..], UNJUDGED] {
                if line[h.min(last)..].starts_with(said) && !line.get(h + said.len()).copied().is_some_and(word_byte) {
                    h = past_blank(line, h + said.len());
                }
            }
            h = self.promised(line, h, row)?;
            if h < last && src[h] != b'{' {
                return fault(R_ONELINE, k..ne);
            }
        }
        if record {
            self.plan.records.push(s as u32);
            self.marks.record_rows.push(row);
        }
        let class = record || w == b"class";
        let o = self.push(true, row, last, name);
        (o.record, o.class) = (record, class);
        Ok(true)
    }

    /// `profile proof needs [clock]`, its first word at `(s, i)`: where its line ends, or None where the word is a name as any other.
    fn profile(&mut self, (s, i): (usize, usize), row: u32, first: bool) -> Result<Option<usize>, Fault> {
        let line = &self.src[..code_end(self.src, i)];
        let fault = |why: &'static str, at: (usize, usize)| Err(Fault { why: why.into(), word: line[at.0..at.1.max(at.0 + 1)].to_vec(), row });
        let word = |at: usize| (at, past_while(line, at, word_byte));
        let name = word(past_blank(line, i));
        let said = &line[name.0..name.1];
        if name.0 == i || said.is_empty() || said == b"of" || said[0].is_ascii_digit() || group_word(said) {
            return Ok(None);
        }
        if !first && !planted("profile-first") {
            return fault(R_PROFILEFIRST, (s, i));
        }
        if said != b"proof" && !planted("profile-name") {
            return fault(R_PROFILENAME, name);
        }
        let mut p = Profile { row, ..Profile::default() };
        let mut h = past_blank(line, name.1);
        let w = word(h);
        match &line[w.0..w.1] {
            b"needs" => {
                let (doors, to) = match self.doors(line, w, row) {
                    Err(f) if f.why == R_USES => return fault(R_PROFILE, w),
                    Ok((0, _)) => return fault(R_PROFILE, w),
                    read => read?,
                };
                if doors & promise::DYNAMIC_LOAD != 0 && !planted("profile-load") {
                    return Err(Fault { why: R_PROFILELOAD.into(), word: b"dynamic_load".to_vec(), row });
                }
                (p.doors, p.listed) = (doors, true);
                h = past_blank(line, to);
            }
            b"of" => {
                let Some(l) = of_word(line, h) else { return fault(R_PROFILE, w) };
                p.of = line[l.0..l.1].to_vec();
                if self.langs.is_some_and(|all| !all.contains(&p.of)) && !planted("profile-of") {
                    return fault(R_PROFILEOF, l);
                }
                h = past_blank(line, l.1);
            }
            _ => {}
        }
        if h < line.len() {
            return fault(R_PROFILE, word(h));
        }
        self.plan.blanks.push((s as u32, line.len() as u32));
        self.marks.profile = Some(p);
        Ok(Some(line.len()))
    }

    /// What a header promises, from `h` on its line: `uses [...]`, then `total`. Where it ends.
    fn promised(&mut self, line: &[u8], h: usize, row: u32) -> Result<usize, Fault> {
        let fault = |why: &'static str, word: (usize, usize)| Err(Fault { why: why.into(), word: line[word.0..word.1].to_vec(), row });
        let word = |at: usize| (at, past_while(line, at.min(line.len()), word_byte));
        let (from, mut h, mut said, mut ends) = (h, h, 0, h);
        loop {
            let w = word(h);
            match &line[w.0.min(line.len())..w.1] {
                b"uses" if said == 0 => {
                    let (doors, to) = self.doors(line, w, row)?;
                    (said, ends) = (promise::USES | doors, to);
                }
                b"total" if said & promise::TOTAL == 0 => {
                    said |= promise::TOTAL;
                    ends = w.1;
                }
                b"uses" | b"total" | b"of" | b"maybe" | b"unjudged" if said != 0 && !planted("headorder") => return fault(R_HEADORDER, w),
                _ => break,
            }
            h = past_blank(line, ends);
        }
        if said != 0 {
            self.promise = Some((from, ends));
            self.marks.promises.push((row, said));
        }
        Ok(h)
    }

    /// the doors of the list after `uses`, and where it ends
    fn doors(&self, line: &[u8], uses: (usize, usize), row: u32) -> Result<(u16, usize), Fault> {
        let fault = |why: &'static str, w: &[u8]| Err(Fault { why: why.into(), word: w.to_vec(), row });
        let form = || fault(R_USES, &line[uses.0..uses.1]);
        let mut h = past_blank(line, uses.1);
        if line.get(h) != Some(&b'[') {
            return form();
        }
        h = past_blank(line, h + 1);
        let mut doors = 0;
        if line.get(h) == Some(&b']') {
            return Ok((doors, h + 1));
        }
        loop {
            let to = past_while(line, h, word_byte);
            if to == h {
                return form();
            }
            let name = &line[h..to];
            let Some(d) = promise::DOORS.iter().position(|d| d.as_bytes() == name) else { return fault(R_DOOR, name) };
            if doors >> d & 1 == 1 && !planted("doortwice") {
                return fault(R_DOORTWICE, name);
            }
            doors |= 1 << d;
            h = past_blank(line, to);
            match line.get(h) {
                Some(b']') => return Ok((doors, h + 1)),
                Some(b',') => h = past_blank(line, h + 1),
                _ => return form(),
            }
        }
    }

    /// after what the header being read promises, when that stands at `q`
    fn past_promise(&self, q: usize) -> usize {
        self.promise.filter(|p| p.0 == q).map_or(q, |p| past(self.src, p.1, b" \t\r"))
    }

    /// The letter of what a word after `of` names, when it names something: a language the file loads, a choice, or one of the three things a
    /// program's doors judge.
    fn kind_of(&self, w: &[u8]) -> Option<u8> {
        match w {
            [b'A'..=b'Z', ..] => Some(b'k'),
            _ if self.langs.is_some_and(|l| l.iter().any(|l| l == w)) => Some(b's'),
            b"place" | b"endpoint" | b"invocation" => Some(b'h'),
            _ => (self.langs.is_none() && !planted("ofalone")).then_some(b's'),
        }
    }

    /// `of signal` at the byte `at`, its word at `w`: kept as a mark at `pos`. `holder` is the name that holds the value, where one does -- a
    /// parameter or an attribute, which must have the letter of what it holds.
    fn read_of(&mut self, holder: Option<(usize, usize)>, at: usize, w: (usize, usize), pos: usize, row: u32) -> Result<(), Fault> {
        let word = &self.src[w.0..w.1];
        let Some(kind) = self.kind_of(word).or_else(|| planted("ofword").then_some(b's')) else {
            return Err(Fault { why: R_OF.into(), word: word.to_vec(), row });
        };
        if let Some(name) = holder.map(|h| &self.src[h.0..h.1])
            && Compiler::letter_of(name) != Some(kind)
            && !planted("ofletter")
        {
            let why = format!("{} is held by a name lettered {}; written", held(kind, word), kind as char);
            return Err(Fault { why: why.into(), word: name.to_vec(), row });
        }
        let text = [&[kind], word].concat();
        self.marks.ofs.push(Mark { pos: pos as u32, text });
        self.ofs_read.push(at);
        Ok(())
    }

    /// The defaults and the `of`s of the parameter list whose `(` stands at `open`: each is read as nothing and marked at its parameter's name.
    /// Answers the fault of the first that is no literal, or that says `of` something else than it holds.
    fn defaults(&mut self, open: usize, row: u32) -> Option<Fault> {
        let src = self.src;
        let mut i = open + 1;
        let mut depth = 1;
        // where the parameter being read begins, and its `=`
        let mut item = i;
        let mut sign: Option<usize> = None;
        while i < src.len() {
            let b = src[i];
            if quote(b) {
                i = find(src, i + 1, b)? + 1;
                continue;
            }
            if matches!(b, b'(' | b'[' | b'{') {
                depth += 1;
            }
            if b == b'=' && depth == 1 && sign.is_none() {
                sign = Some(i);
            }
            let closes = matches!(b, b')' | b']' | b'}');
            if (b == b',' || closes) && depth == 1 {
                let upto = sign.unwrap_or(i);
                let s = past(&src[..upto], item, b" \t\r\n");
                let e = past_while(&src[..upto], s, name_byte);
                // `pkDir of Direction`
                let mut after = e;
                let t = trim(&src[e..upto], b" \t");
                let of = past_blank(src, e);
                if e > s
                    && let Some(w) = of_word(src, of).filter(|w| w.1 == of + t.len())
                {
                    if let Err(f) = self.read_of(Some((s, e)), of, w, s, row) {
                        return Some(f);
                    }
                    after = w.1;
                    if sign.is_none() {
                        self.plan.blanks.push((e as u32, after as u32));
                    }
                }
                if let Some(sign) = sign {
                    let literal = trim(&src[sign + 1..i], b" \t\r\n");
                    if e == s || !trim(&src[after..sign], b" \t").is_empty() || src[e..i].contains(&b'\n') || !default_literal(literal) {
                        let at = if e > s { s..e } else { sign..sign + 1 };
                        return Some(Fault { why: R_DEFAULT.into(), word: src[at].to_vec(), row });
                    }
                    self.marks.defaults.push(Mark { pos: s as u32, text: literal.to_vec() });
                    self.plan.blanks.push((e as u32, i as u32));
                }
                sign = None;
                item = i + 1;
            }
            if closes {
                depth -= 1;
                if depth == 0 {
                    return None;
                }
            }
            i += 1;
        }
        None
    }
}

/// The word after the `of` that stands at `at`, on its line.
fn of_word(src: &[u8], at: usize) -> Option<(usize, usize)> {
    let from = past_blank(src, at + 2);
    let to = past_while(src, from, word_byte);
    (src.get(at..)?.starts_with(b"of") && from > at + 2 && to > from).then_some((from, to))
}

/// What a name of `of` holds, by its kind and its word, as a refusal says it: `a sentence of signal`, `a value of Direction`, `a place`.
pub fn held(kind: u8, word: &[u8]) -> String {
    let word = String::from_utf8_lossy(word);
    match kind {
        b's' => format!("a sentence of {word}"),
        b'k' => format!("a value of {word}"),
        _ => format!("{} {word}", if word == "place" { "a" } else { "an" }),
    }
}

/// How many lines begin between two bytes, inside a text or a comment, each kept for `haro fmt`.
fn lines_in(src: &[u8], from: usize, to: usize, lay: &mut Option<&mut Lay>) -> u32 {
    let mut count = 0;
    for (k, _) in src[from..to].iter().enumerate().filter(|x| *x.1 == b'\n') {
        count += 1;
        if let Some(l) = lay {
            l.lines.push(Line { start: (from + k) as u32 + 1, raw: true, ..Line::default() });
        }
    }
    count
}

/// Past the `)` that closes the list opened at `h`, or None when the line does not close it.
fn list_end(line: &[u8], mut h: usize) -> Option<usize> {
    let mut depth = 0;
    while h < line.len() {
        match line[h] {
            q if quote(q) => h = find(line, h + 1, q)?,
            b'(' => depth += 1,
            b')' => {
                depth -= 1;
                if depth == 0 {
                    return Some(h + 1);
                }
            }
            _ => {}
        }
        h += 1;
    }
    None
}
