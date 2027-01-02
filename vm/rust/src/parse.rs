//! Haro's own parser of `.haro` files (doc/PARSER.md): recursive descent over the file's own text, giving the kinds of nodes, the children and the
//! fields the compiler reads, with every span in the file's bytes. A token the token pass found to be another (plan.rs) keeps the bytes it stands
//! on, and a token no byte stands for -- a header's brace, the parentheses a `not` or a `catch e` is read with -- is empty, where it would be.
//!
//! What it cannot read it refuses by name, at its line: the first form that goes wrong, in Haro's words, with what was written. Reading stops
//! there, since nothing after a form that was not read can be read for certain, and nothing of the program runs.
use crate::kind::{F, K};
use crate::order::InOrder;
use crate::plan::{self, Choices, Fault, Marks, Plan, Who, find, find_close, name_byte};
use crate::plant::planted;
use crate::tree::{Data, Point, Said, Tree};

const W_VALUE: &str = "a value is missing after this; written";
const W_CLOSED: &str = "this bracket is never closed; written";
const W_COMMA: &str = "a comma is missing before this; written";
const W_SECOND: &str = "parentheses hold one value, and this is a second; written";
const W_INDEX: &str = "an index is one value, and this is a second; written";
const W_STRAY: &str = "this bracket closes nothing; written";
const W_BLOCK: &str = "a block ends with `end`, and this one has none; written";
const W_AGAIN: &str = "a `do` ends with `again` and its condition, and this one does not; written";
const W_TRY: &str = "a `try` has a `catch` or a `finally`, and this one has neither; written";
const W_FOR: &str = "a `for` is written `for iN = 1 to 10` or `for xItem in vItems`; written";
const W_CLAUSE: &str = "this word belongs to a block, and none it belongs to is open here; written";
const W_KEYWORD: &str = "this word is a keyword and no value; written";
const W_STMT: &str = "no statement begins with this; written";
const W_LOAD: &str = "`load` takes the name of a file, in quotes; written";
const W_GIVE: &str = "`give` takes the name that receives the line; written";
const W_NAME: &str = "a name is missing after this; written";
const W_PARAM: &str = "a parameter is a name; written";
const W_PLACE: &str = "a function written in place has its body in braces; written";
const W_SWITCH: &str = "a `switch` holds its cases, and this stands before the first; written";
const W_TEXT: &str = "a text is never closed; written";
const W_COMMENT: &str = "a comment is never closed; written";
const W_DEEP: &str = "this nests deeper than 1,000 levels; written";
const W_REQUIRES: &str = "a condition stands after `requires`, on its line; written";
const W_ENSURES: &str = "a condition stands after `ensures`, on its line; written";
const W_INVARIANT: &str = "a condition stands after `invariant`, on its line; written";
const W_ALONE: &str = "a contract's clause stands alone on its line; written";
const W_EACH: &str = "a quantifier is written `all nMark in vMarks where nMark > 0`; written";

const MAX_DEPTH: u32 = 1000;
/// a chain of operators or of members is read in a loop, and its tree is as deep as it is long
const MAX_CHAIN: u32 = 10_000;

/// A text that was read: its tree, what the compiler reads beside it, and the fault it is refused for.
pub struct Reading {
    pub tree: Tree,
    pub marks: Marks,
    pub fault: Option<Fault>,
}

/// Where the comments of a text go: into the tree, each in the deepest node with tokens on both its sides; or, for the compiler, everywhere but
/// among the operands of an expression, where a comment would be taken for one.
#[derive(Clone, Copy, PartialEq, Eq)]
pub enum Comments {
    All,
    NoOperand,
}

/// Read a `.haro` text. `langs` are the languages its file loads, or None where that is not known.
pub fn read(text: &[u8], who: Who, choices: &mut Choices, langs: Option<&[Vec<u8>]>, comments: Comments) -> Reading {
    let lines = std::iter::once(0).chain(text.iter().enumerate().filter(|x| *x.1 == b'\n').map(|x| x.0 as u32 + 1)).collect();
    let mut p = Parser::new(text, lines);
    // a text or a comment the file never closes: every token after it is a guess, the token pass's too
    if !planted("unclosed")
        && let Some(at) = unclosed(text)
    {
        let why = if text[at] == b'/' { W_COMMENT } else { W_TEXT };
        let fault = Fault { why: why.into(), word: line_text(text, at).to_vec(), row: p.point(at as u32).row };
        return p.nothing(fault);
    }
    // a byte order mark before the first token is no token
    if text.starts_with(b"\xEF\xBB\xBF") && !planted("bom") {
        p.pos = 3;
    }
    let mut marks = Marks::default();
    if !planted("plan") {
        match plan::read(text, who, choices, langs, None) {
            // its blocks do not close, so where a definition ends is a guess
            Err(fault) => return p.nothing(fault),
            Ok((plan, m)) => {
                p.take_plan(plan);
                marks = m;
            }
        }
    }
    let root = p.source_file();
    if let Some(f) = p.fault.clone() {
        // the statement that was not read is one error with nothing in it: no reader of the tree may take half a statement for one
        let (from, n) = p.nodes[root as usize].kids;
        let kept: Vec<u32> = p.kids[from as usize..(from + n.saturating_sub(1)) as usize].to_vec();
        let at = kept.last().map_or(p.lines[f.row as usize], |&k| p.nodes[k as usize].end);
        let e = p.error(&[]);
        p.place(e, at, at);
        p.set_kids(root, &[&kept, &[e]]);
        p.comments.clear();
    }
    // the comments past the last statement
    p.peek();
    if !planted("comments") {
        p.place_comments(root, comments);
    }
    let from = p.kids_of(root).first().map_or(p.nodes[root as usize].start, |&k| p.nodes[k as usize].start);
    p.place(root, from, text.len() as u32);
    let fault = p.fault.take();
    let not = text.contains(&b'!') || text.windows(3).any(|w| w.eq_ignore_ascii_case(b"not"));
    let mut b = Build { tree: p.tree(root), lines: std::mem::take(&mut p.lines) };
    if not && !planted("notlift") && b.lift_nots() {
        b.tree.finish();
    }
    Reading { tree: b.tree, marks, fault }
}

/// The file a program loads first, as it writes it, when that is its first statement: whether a kept library stands under a program is asked
/// before the program is parsed.
pub fn first_load(src: &[u8]) -> Option<&[u8]> {
    let mut i = if src.starts_with(b"\xEF\xBB\xBF") { 3 } else { 0 };
    while i < src.len() {
        if b" \t\r\n".contains(&src[i]) {
            i += 1;
        } else if src[i] == b'#' || src[i..].starts_with(b"//") {
            i = find(src, i, b'\n')?;
        } else if src[i..].starts_with(b"/*") {
            i = find_close(src, i + 2)? + 2;
        } else {
            break;
        }
    }
    let rest = src[i..].strip_prefix(b"load")?;
    let rest = &rest[rest.iter().position(|b| !matches!(b, b' ' | b'\t'))?..];
    let q = *rest.first().filter(|b| matches!(b, b'"' | b'\'' | b'`'))?;
    let end = find(rest, 1, q)?;
    (end > 1).then(|| &rest[1..end])
}

/// what stands on the line from `s`, its comment and the blanks at its end left out
fn line_text(src: &[u8], s: usize) -> &[u8] {
    let mut i = s + if src[s..].starts_with(b"/*") { 2 } else { 0 };
    while i < src.len() && src[i] != b'\n' {
        if src[i] == b'#' || src[i..].starts_with(b"//") || src[i..].starts_with(b"/*") {
            break;
        }
        if matches!(src[i], b'"' | b'\'' | b'`') {
            let end = find(src, i, b'\n').unwrap_or(src.len());
            i = find(&src[..end], i + 1, src[i]).map_or(end, |c| c + 1);
            continue;
        }
        i += 1;
    }
    let mut to = i;
    while to > s && matches!(src[to - 1], b' ' | b'\t' | b'\r') {
        to -= 1;
    }
    &src[s..to]
}

/// where the text or the comment begins that the file never closes
fn unclosed(s: &[u8]) -> Option<usize> {
    let mut i = 0;
    while i < s.len() {
        match s[i] {
            q @ (b'"' | b'\'' | b'`') => match find(s, i + 1, q) {
                Some(c) => i = c + 1,
                None => return Some(i),
            },
            b'#' => i = find(s, i, b'\n')?,
            b'/' if s.get(i + 1) == Some(&b'/') => i = find(s, i, b'\n')?,
            b'/' if s.get(i + 1) == Some(&b'*') => match find_close(s, i + 2) {
                Some(c) => i = c + 2,
                None => return Some(i),
            },
            _ => i += 1,
        }
    }
    None
}

// ---------------------------------------------------------------- tokens

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum T {
    /// a word of the grammar: a keyword only where the parser can take it, and a name anywhere else
    Word(K),
    Name,
    Number,
    Text,
    Sign(K),
    Bad,
    End,
}

#[derive(Clone, Copy, Debug)]
struct Tok {
    t: T,
    s: u32,
    e: u32,
    /// where reading goes on: past a word read as another, whose span is the shorter one
    next: u32,
    said: Said,
    /// what stood between the token before and this one: a line's end, a semicolon, a carriage return, a blank, a comment
    nl: bool,
    semi: bool,
    cr: bool,
    ws: bool,
    cmt: bool,
    /// the brace a definition's header is given
    head: bool,
}

impl Tok {
    fn is(&self, k: K) -> bool {
        matches!(self.t, T::Word(x) | T::Sign(x) if x == k)
    }

    fn word(&self) -> Option<K> {
        if let T::Word(k) = self.t { Some(k) } else { None }
    }

    /// a word, keyword or not
    fn worded(&self) -> bool {
        matches!(self.t, T::Word(_) | T::Name)
    }

    /// a word that is no keyword wherever it stands
    fn plain(&self) -> bool {
        self.t == T::Name || matches!(self.t, T::Word(k) if !k.is_keyword())
    }

    fn stray(&self) -> bool {
        matches!(self.t, T::Sign(K::RParen | K::RBracket | K::RBrace))
    }
}

/// What the token pass says of the byte a token begins at.
#[derive(Clone, Copy, Debug)]
enum Act {
    End,
    Print,
    Or,
    Record,
    Blank,
    MapComma,
    To,
    /// read as nothing, up to a byte
    Skip(u32),
}

/// The word before a `(` or a `[` that begins a line: a call or an index goes on over lines only while a chain is open.
#[derive(Clone, Copy, PartialEq, Eq)]
enum Last {
    None,
    Word,
    Chain,
}

/// a word that opens, divides or closes a block or a statement: none is a value
fn hard(k: K) -> bool {
    use K::*;
    matches!(k, If | Elseif | Else | While | For | Do | Again | Switch | Case | Try | Catch | Finally | Return | Exit | Loop | End | Load)
}

/// a word that belongs to an open block
fn clause(k: K) -> bool {
    use K::*;
    matches!(k, Elseif | Else | Case | Catch | Finally | Again | End)
}

/// a word that ends a list of statements
fn closing(k: K) -> bool {
    use K::*;
    matches!(
        k,
        End | Ok | Next | Off | Done | Again | Else | Elseif | But | Other | Catch | Finally | Case | On | Endif | Endwhile | Endfor | Endswitch
            | Endtry | Endfunc | Endfunction | Endclass | Endpackage
    )
}

/// a word that begins a statement and no value
fn statement_word(k: K) -> bool {
    use K::*;
    matches!(
        k,
        If | While | For | Foreach | Do | Switch | Try | Load | Import | See | Put | Give | Get | Return | Exit | Break | Loop | Continue | Bye
            | Class | Package | Private | And | Or
    )
}

fn assigns(t: &Tok) -> bool {
    use K::*;
    matches!(
        t.t,
        T::Sign(Assign | PlusEq | MinusEq | StarEq | SlashEq | PercentEq | AmpEq | PipeEq | CaretEq | ShlEq | ShrEq | PowEq | Pow2Eq)
    )
}

/// how tight a binary operator binds; 0 for what is none
fn tightness(t: &Tok) -> u8 {
    use K::*;
    let (T::Word(k) | T::Sign(k)) = t.t else { return 0 };
    match k {
        Or | PipePipe => 2,
        And | AmpAmp => 3,
        Assign | NotEq => 5,
        Lt | Gt | Le | Ge => 6,
        Pipe | Caret => 7,
        Amp => 9,
        Shl | Shr => 10,
        Plus | Minus => 11,
        Star | Slash | Percent | Pow | Pow2 => 12,
        Colon => 13,
        _ => 0,
    }
}

fn ident_byte(b: u8) -> bool {
    name_byte(b) && !matches!(b, 0x0b | 0x0c)
}

/// past the digits from `j`, single `_`s or more between them, or None when none begins there
fn digits(s: &[u8], j: usize, is: fn(&u8) -> bool) -> Option<usize> {
    s.get(j).filter(|b| is(b))?;
    let mut j = j + 1;
    loop {
        let mut k = j;
        while s.get(k) == Some(&b'_') {
            k += 1;
        }
        if !s.get(k).is_some_and(is) {
            return Some(j);
        }
        j = k + 1;
    }
}

/// the length of the longest number at `i`, or 0: `0xFF`, `12`, `12.50`, `1.5e-3`, each of the last three also with an `f`
fn number_len(s: &[u8], i: usize) -> usize {
    let mut best = i;
    if s[i] == b'0' {
        let mut j = i;
        while s.get(j) == Some(&b'0') {
            j += 1;
        }
        if matches!(s.get(j), Some(b'x' | b'X'))
            && let Some(e) = digits(s, j + 1, u8::is_ascii_hexdigit)
        {
            best = e;
        }
    }
    let float = |e: usize| e + matches!(s.get(e), Some(b'f' | b'F')) as usize;
    let Some(whole) = digits(s, i, u8::is_ascii_digit) else { return best - i };
    best = best.max(float(whole));
    let fraction = if s.get(whole) == Some(&b'.') { digits(s, whole + 1, u8::is_ascii_digit) } else { None };
    let mantissa = fraction.unwrap_or(whole);
    best = best.max(float(mantissa));
    if matches!(s.get(mantissa), Some(b'e' | b'E')) {
        let j = mantissa + 1 + matches!(s.get(mantissa + 1), Some(b'+' | b'-')) as usize;
        if let Some(e) = digits(s, j, u8::is_ascii_digit) {
            best = best.max(float(e));
        }
    }
    best - i
}

/// the sign that begins with these bytes, the longest first
fn sign_at(s: &[u8]) -> Option<K> {
    use K::*;
    let at = |i: usize| s.get(i).copied().unwrap_or(0);
    let (a, b, c) = (at(0), at(1), at(2));
    Some(match (a, b, c) {
        (b'<', b'<', b'=') => ShlEq,
        (b'>', b'>', b'=') => ShrEq,
        (b'*', b'*', b'=') => PowEq,
        (b'^', b'^', b'=') => Pow2Eq,
        (b'+', b'=', _) => PlusEq,
        (b'-', b'=', _) => MinusEq,
        (b'*', b'=', _) => StarEq,
        (b'/', b'=', _) => SlashEq,
        (b'%', b'=', _) => PercentEq,
        (b'&', b'=', _) => AmpEq,
        (b'|', b'=', _) => PipeEq,
        (b'^', b'=', _) => CaretEq,
        (b'+', b'+', _) => PlusPlus,
        (b'-', b'-', _) => MinusMinus,
        (b'|', b'|', _) => PipePipe,
        (b'&', b'&', _) => AmpAmp,
        (b'!', b'=', _) => NotEq,
        (b'<', b'=', _) => Le,
        (b'>', b'=', _) => Ge,
        (b'<', b'<', _) => Shl,
        (b'>', b'>', _) => Shr,
        (b'*', b'*', _) => Pow,
        (b'^', b'^', _) => Pow2,
        (b'=', ..) => Assign,
        (b'<', ..) => Lt,
        (b'>', ..) => Gt,
        (b'+', ..) => Plus,
        (b'-', ..) => Minus,
        (b'*', ..) => Star,
        (b'/', ..) => Slash,
        (b'%', ..) => Percent,
        (b'&', ..) => Amp,
        (b'|', ..) => Pipe,
        (b'^', ..) => Caret,
        (b'~', ..) => Tilde,
        (b'!', ..) => Bang,
        (b'?', ..) => Question,
        (b':', ..) => Colon,
        (b'.', ..) => Dot,
        (b',', ..) => Comma,
        (b'(', ..) => LParen,
        (b')', ..) => RParen,
        (b'[', ..) => LBracket,
        (b']', ..) => RBracket,
        (b'{', ..) => LBrace,
        (b'}', ..) => RBrace,
        _ => return None,
    })
}

// ---------------------------------------------------------------- the parser

/// Which value stands here.
#[derive(Clone, Copy, PartialEq, Eq)]
enum Mode {
    /// `=` is equality; a compound assignment is an assignment
    Expr,
    /// a statement's own: its `=` is an assignment
    Stmt,
    /// a condition, a bound: no assignment, and no `{` after the value
    Simple,
    /// the right side of an assignment
    Right,
    /// what `give` takes: a name, a member, an index
    Give,
}

/// Where a list of statements stands: a definition is one of them only where the context takes one.
#[derive(Clone, Copy, PartialEq, Eq)]
enum Ctx {
    Top,
    Class,
}

struct Parser<'s> {
    src: &'s [u8],
    lines: Vec<u32>,
    nodes: Vec<Data>,
    kids: Vec<u32>,
    pos: u32,
    /// where each definition's header ends, and the next of them
    heads: Vec<u32>,
    hi: usize,
    /// what the token pass says, in the order of the text, and where the last question stood
    acts: Vec<(u32, Act)>,
    act_at: usize,
    peeked: Option<Tok>,
    last: Last,
    comments: Vec<u32>,
    comment_upto: u32,
    /// The first form that could not be read. Once it is set the file ends: `peek` answers the end of the file.
    fault: Option<Fault>,
    /// the last token taken: a value or a name missing is missing after it
    prev: Option<Tok>,
    depth: u32,
    /// whether the condition of a contract is being read: `all`, `some`, `contains` and the words that ask a value are its own
    stating: bool,
}

impl<'s> Parser<'s> {
    fn new(src: &'s [u8], lines: Vec<u32>) -> Self {
        Parser {
            src,
            lines,
            nodes: Vec::with_capacity(src.len() / 4 + 8),
            kids: Vec::with_capacity(src.len() / 4 + 8),
            pos: 0,
            heads: vec![],
            hi: 0,
            acts: vec![],
            act_at: 0,
            peeked: None,
            last: Last::None,
            comments: vec![],
            comment_upto: 0,
            fault: None,
            prev: None,
            depth: 0,
            stating: false,
        }
    }

    fn take_plan(&mut self, pl: Plan) {
        let mut acts: Vec<(u32, Act)> = vec![];
        let lists = [
            (pl.ends, Act::End),
            (pl.prints, Act::Print),
            (pl.elses, Act::Or),
            (pl.records, Act::Record),
            (pl.maybes, Act::Blank),
            (pl.map_commas, Act::MapComma),
            (pl.map_blanks, Act::Blank),
            (pl.tos, Act::To),
        ];
        for (at, act) in lists {
            acts.extend(at.into_iter().map(|x| (x, act)));
        }
        for (from, to) in pl.blanks {
            // the span's first byte of code: a name, or a default's `=`
            let code = (from..to).find(|&x| !matches!(self.src[x as usize], b' ' | b'\t')).unwrap_or(to);
            acts.push((code, Act::Skip(to)));
        }
        acts.in_order(|a| a.0);
        self.acts = acts;
        self.heads = pl.heads;
    }

    fn act(&mut self, at: u32) -> Option<Act> {
        while self.act_at > 0 && self.acts[self.act_at - 1].0 >= at {
            self.act_at -= 1;
        }
        while self.acts.get(self.act_at).is_some_and(|a| a.0 < at) {
            self.act_at += 1;
        }
        self.acts.get(self.act_at).filter(|a| a.0 == at).map(|a| a.1)
    }

    /// a file nothing of which was read
    fn nothing(mut self, fault: Fault) -> Reading {
        let e = self.error(&[]);
        let root = self.node(K::SourceFile, &[e]);
        Reading { tree: self.tree(root), marks: Marks::default(), fault: Some(fault) }
    }

    fn tree(&mut self, root: u32) -> Tree {
        let (nodes, kids) = (std::mem::take(&mut self.nodes), std::mem::take(&mut self.kids));
        let mut t = Tree { nodes, kids, root, texts: vec![self.src.to_vec()] };
        t.finish();
        t
    }

    // ---- refusals

    /// Refuse the file: `why`, and what was written from byte `s`.
    fn refuse(&mut self, why: &'static str, s: u32, word: &[u8], kids: &[u32]) -> u32 {
        if self.fault.is_none() && !planted("refuse") {
            self.fault = Some(Fault { why: why.into(), word: word.to_vec(), row: self.point(s).row });
            self.peeked = None;
        }
        self.error(kids)
    }

    fn refuse_tok(&mut self, why: &'static str, t: Tok, kids: &[u32]) -> u32 {
        let src = self.src;
        self.refuse(why, t.s, &src[t.s as usize..t.next.max(t.s) as usize], kids)
    }

    /// ... with the rest of the line from `s`: a block's header, an open bracket and what follows it
    fn refuse_line(&mut self, why: &'static str, s: u32, kids: &[u32]) -> u32 {
        let src = self.src;
        self.refuse(why, s, line_text(src, s as usize), kids)
    }

    /// something is missing after the last token taken
    fn refuse_after(&mut self, why: &'static str, kids: &[u32]) -> u32 {
        let t = self.prev.unwrap_or_else(|| self.peek());
        self.refuse_tok(why, t, kids)
    }

    /// The bracket opened at `s` stops at a token that neither closes it nor goes on: when its closer still comes, the token is refused; when none
    /// comes, the bracket is.
    fn refuse_bracket(&mut self, why: &'static str, s: u32, close: K, kids: &[u32]) -> u32 {
        let t = self.peek();
        if self.closes_later(close) { self.refuse_tok(why, t, kids) } else { self.refuse_line(W_CLOSED, s, kids) }
    }

    /// whether `close` comes before a line that begins a statement, the brackets between them matched
    fn closes_later(&mut self, close: K) -> bool {
        if self.fault.is_some() {
            return false;
        }
        let back = (self.mark(), self.prev);
        let mut open = 0;
        let found = loop {
            let t = self.peek();
            if matches!(t.t, T::End | T::Bad) || t.head || (t.nl && (t.word().is_some_and(hard) || t.is(K::Question))) {
                break false;
            }
            if open == 0 && t.is(close) {
                break true;
            }
            if matches!(t.t, T::Sign(K::LParen | K::LBracket | K::LBrace)) {
                open += 1;
            }
            if t.stray() {
                if open == 0 {
                    break false;
                }
                open -= 1;
            }
            self.advance();
        };
        self.back(back.0);
        self.prev = back.1;
        found
    }

    /// where reading stands, to come back to
    fn mark(&self) -> (u32, Option<Tok>, usize, Last) {
        (self.pos, self.peeked, self.hi, self.last)
    }

    fn back(&mut self, m: (u32, Option<Tok>, usize, Last)) {
        (self.pos, self.peeked, self.hi, self.last) = m;
    }

    fn point(&self, at: u32) -> Point {
        point_in(&self.lines, at)
    }

    // ---- lexing

    fn peek(&mut self) -> Tok {
        if self.fault.is_some() {
            return self.end_token();
        }
        if let Some(t) = self.peeked {
            return t;
        }
        let t = self.lex(self.pos);
        self.peeked = Some(t);
        t
    }

    fn end_token(&self) -> Tok {
        let n = self.src.len() as u32;
        let said = Said::Written;
        Tok { t: T::End, s: n, e: n, next: n, said, nl: false, semi: false, cr: false, ws: false, cmt: false, head: false }
    }

    fn lex(&mut self, from: u32) -> Tok {
        let s = self.src;
        let mut i = from as usize;
        let mut t = self.end_token();
        loop {
            while self.heads.get(self.hi).is_some_and(|&h| h < from) {
                self.hi += 1;
            }
            if let Some(&h) = self.heads.get(self.hi).filter(|&&h| h as usize <= i) {
                return Tok { t: T::Sign(K::LBrace), s: h, e: h, next: i as u32, said: Said::Open, head: true, ..t };
            }
            let Some(&ch) = s.get(i) else { return t };
            match ch {
                b' ' | b'\t' | 0x0b | 0x0c => t.ws = true,
                b'\r' => t.cr = true,
                b'\n' => t.nl = true,
                b';' => t.semi = true,
                _ => {
                    let comment = if ch == b'#' || s[i..].starts_with(b"//") {
                        Some(find(s, i, b'\n').unwrap_or(s.len()))
                    } else if s[i..].starts_with(b"/*") {
                        find_close(s, i + 2).map(|c| c + 2)
                    } else {
                        None
                    };
                    if let Some(e) = comment {
                        self.add_comment(i as u32, e as u32);
                        t.cmt = true;
                        i = e;
                        continue;
                    }
                    let at = i as u32;
                    let is = |t: Tok, k: T, e: usize| Tok { t: k, s: at, e: e as u32, next: e as u32, ..t };
                    if ident_byte(ch) {
                        let mut e = i;
                        while e < s.len() && ident_byte(s[e]) {
                            e += 1;
                        }
                        let n = if ch.is_ascii_digit() { number_len(s, i) } else { 0 };
                        if n > 0 && n >= e - i {
                            return is(t, T::Number, i + n);
                        }
                        let w = is(t, K::word(&s[i..e]).map_or(T::Name, T::Word), e);
                        return match self.act(at) {
                            None | Some(Act::MapComma) => w,
                            Some(Act::Blank) => {
                                i = e;
                                continue;
                            }
                            Some(Act::Skip(to)) => {
                                i = to as usize;
                                continue;
                            }
                            Some(Act::End) => Tok { t: T::Sign(K::RBrace), e: at + 1, said: Said::Brace, ..w },
                            Some(Act::Print) => Tok { t: T::Sign(K::Question), e: at + 1, said: Said::Question, ..w },
                            Some(Act::To) => Tok { t: T::Sign(K::Shl), said: if planted("rangeword") { Said::Shift } else { Said::Written }, ..w },
                            Some(Act::Or) => Tok { t: T::Word(K::Or), e: at + 2, said: Said::Or, ..w },
                            Some(Act::Record) => Tok { t: T::Word(K::Class), e: at + 5, said: Said::Class, ..w },
                        };
                    }
                    if matches!(ch, b'"' | b'\'' | b'`') {
                        return match find(s, i + 1, ch) {
                            Some(c) => is(t, T::Text, c + 1),
                            None => is(t, T::Bad, i + 1),
                        };
                    }
                    if matches!(ch, b':' | b'=') {
                        match self.act(at) {
                            Some(Act::Blank) => {
                                i += 1;
                                continue;
                            }
                            Some(Act::MapComma) => return Tok { said: Said::Comma, ..is(t, T::Sign(K::Comma), i + 1) },
                            Some(Act::Skip(to)) => {
                                i = to as usize;
                                continue;
                            }
                            _ => {}
                        }
                    }
                    return match sign_at(&s[i..]) {
                        Some(k) => is(t, T::Sign(k), i + k.name().len()),
                        None => is(t, T::Bad, i + 1),
                    };
                }
            }
            i += 1;
        }
    }

    fn add_comment(&mut self, s: u32, e: u32) {
        if s >= self.comment_upto {
            self.comment_upto = e;
            let c = self.leaf(K::Comment, true, s, e);
            self.comments.push(c);
        }
    }

    fn advance(&mut self) -> Tok {
        let t = self.peek();
        self.peeked = None;
        self.pos = t.next;
        if t.head {
            self.hi += 1;
        } else if t.t != T::End {
            self.prev = Some(t);
        }
        // these words end a chain over lines, wherever they stand; every other word or number leaves it as it was
        if matches!(t.t, T::Word(K::To | K::In | K::From | K::Step)) || (planted("scanlast") && (t.worded() || t.t == T::Number)) {
            self.last = Last::Word;
        }
        t
    }

    // ---- nodes

    fn leaf(&mut self, kind: K, named: bool, s: u32, e: u32) -> u32 {
        let d = Data::new(kind, named, s, e, self.point(s), self.point(e));
        self.nodes.push(d);
        self.nodes.len() as u32 - 1
    }

    fn token(&mut self, t: Tok, kind: K, named: bool) -> u32 {
        let id = self.leaf(kind, named, t.s, t.e);
        self.nodes[id as usize].said = t.said;
        id
    }

    fn named_as(&mut self, t: Tok, f: Option<F>) -> u32 {
        let id = self.token(t, K::Identifier, true);
        self.nodes[id as usize].field = f;
        id
    }

    /// the next token, taken as a token of its own spelling
    fn take(&mut self) -> u32 {
        let t = self.advance();
        let k = if let T::Word(k) | T::Sign(k) = t.t { k } else { K::Error };
        debug_assert!(k != K::Error || self.fault.is_some(), "a token that is a word or a sign");
        self.token(t, k, false)
    }

    fn node(&mut self, kind: K, kids: &[u32]) -> u32 {
        let (s, e) = match kids {
            [first, .., last] => (self.nodes[*first as usize].start, self.nodes[*last as usize].end),
            [one] => (self.nodes[*one as usize].start, self.nodes[*one as usize].end),
            [] => (self.pos, self.pos),
        };
        let id = self.leaf(kind, true, s, e);
        self.set_kids(id, &[kids]);
        id
    }

    fn set_kids(&mut self, id: u32, kids: &[&[u32]]) {
        let from = self.kids.len() as u32;
        for k in kids {
            self.kids.extend_from_slice(k);
        }
        self.nodes[id as usize].kids = (from, self.kids.len() as u32 - from);
    }

    fn kids_of(&self, id: u32) -> &[u32] {
        let (from, n) = self.nodes[id as usize].kids;
        &self.kids[from as usize..(from + n) as usize]
    }

    fn place(&mut self, id: u32, s: u32, e: u32) {
        let (sp, ep) = (self.point(s), self.point(e));
        let d = &mut self.nodes[id as usize];
        (d.start, d.end, d.sp, d.ep) = (s, e, sp, ep);
    }

    fn field(&mut self, id: u32, f: F) -> u32 {
        self.nodes[id as usize].field = Some(f);
        id
    }

    fn error(&mut self, kids: &[u32]) -> u32 {
        let id = self.node(K::Error, kids);
        self.nodes[id as usize].error = true;
        id
    }

    fn kind(&self, id: u32) -> K {
        self.nodes[id as usize].kind
    }

    // ---- token tests

    fn at(&mut self, k: K) -> bool {
        self.peek().is(k)
    }

    fn at_word(&mut self, is: fn(K) -> bool) -> bool {
        self.peek().word().is_some_and(is)
    }

    /// A `(` that calls what stands before it, or a `[` that indexes it: on its line, or on a later line while a chain is open.
    fn opens(&mut self, k: K) -> bool {
        let t = self.peek();
        t.is(k) && !t.semi && (!t.nl || self.last == Last::Chain)
    }

    // ---- the file

    fn source_file(&mut self) -> u32 {
        let mut kids = vec![];
        while self.peek().t != T::End {
            self.item(&mut kids, Ctx::Top);
        }
        self.node(K::SourceFile, &kids)
    }

    /// One item of a file, a class or a package: a definition, or a statement.
    fn item(&mut self, kids: &mut Vec<u32>, ctx: Ctx) {
        let id = match self.peek().word() {
            Some(K::Func | K::Function | K::Def) if self.definition_ahead() => self.function_definition(),
            Some(K::Class) => self.class_definition(),
            Some(K::Package) => self.package_definition(),
            Some(K::Private) if ctx == Ctx::Class => self.private_section(),
            _ => return self.statement(kids),
        };
        kids.push(id);
    }

    /// `func` followed by a name is a definition; followed by `(` or `{`, a function written in place
    fn definition_ahead(&mut self) -> bool {
        let back = self.mark();
        self.advance();
        let n = self.peek();
        // `func ""`, a definition named by a text and ended by its `end`: nothing can call it, and `haro check` names it
        let nameless = n.t == T::Text && self.heads.get(self.hi) == Some(&n.e) && !planted("nameless");
        self.back(back);
        n.worded() || nameless
    }

    fn function_definition(&mut self) -> u32 {
        let mut kids = vec![self.take()];
        let name = self.advance();
        kids.push(self.named_as(name, Some(F::Name)));
        let t = self.peek();
        if t.is(K::LParen) && !t.nl && !t.semi {
            // this parenthesis is no node of the tree
            self.advance();
            self.last = Last::Chain;
            if !self.at(K::RParen) {
                let list = self.param_list();
                kids.push(self.field(list, F::Parameters));
            }
            if !self.at(K::RParen) {
                let t = self.peek();
                return self.refuse_tok(W_PARAM, t, &kids);
            }
            kids.push(self.take());
        } else if t.plain_or_from() && t.ws && !t.nl && !t.semi && !t.cr && !t.cmt {
            let list = self.param_list();
            kids.push(self.field(list, F::Parameters));
            self.last = Last::Word;
        }
        self.function_body(&mut kids);
        self.node(K::FunctionDefinition, &kids)
    }

    fn function_body(&mut self, kids: &mut Vec<u32>) {
        if self.at(K::LBrace) {
            kids.push(self.take());
            loop {
                let t = self.peek();
                if t.t == T::End {
                    return;
                }
                if t.is(K::RBrace) {
                    kids.push(self.take());
                    return;
                }
                self.statement(kids);
            }
        }
        // a body without braces: statements until a definition, `end`, or what no statement starts
        loop {
            let t = self.peek();
            if t.t == T::End || t.is(K::RBrace) {
                return;
            }
            match t.word() {
                Some(K::Func | K::Function | K::Def | K::Class | K::Package | K::Private) => return,
                Some(K::End | K::Endfunc | K::Endfunction) => {
                    kids.push(self.take());
                    return;
                }
                _ => self.statement(kids),
            }
        }
    }

    fn param_list(&mut self) -> u32 {
        let mut kids = vec![];
        loop {
            let t = self.peek();
            if !t.worded() {
                self.refuse_tok(W_PARAM, t, &[]);
                break;
            }
            let first = self.advance();
            let next = self.peek();
            if next.worded() && !next.nl {
                let name = self.advance();
                let pair = [self.named_as(first, Some(F::Type)), self.named_as(name, Some(F::Name))];
                kids.push(self.node(K::TypedParameter, &pair));
            } else {
                kids.push(self.named_as(first, None));
            }
            if !self.at(K::Comma) {
                break;
            }
            kids.push(self.take());
        }
        self.node(K::ParamList, &kids)
    }

    fn class_definition(&mut self) -> u32 {
        let mut kids = vec![self.take()];
        let t = self.peek();
        if !t.worded() || t.nl {
            return self.refuse_after(W_NAME, &kids);
        }
        let name = self.advance();
        kids.push(self.named_as(name, Some(F::Name)));
        let t = self.peek();
        if (t.is(K::From) && !t.nl && !t.semi && !t.cr) || t.is(K::Colon) || t.is(K::Lt) {
            let pair = [self.take(), self.qualified()];
            let parent = self.node(K::ClassParent, &pair);
            kids.push(self.field(parent, F::Parent));
        }
        if self.at(K::LBrace) {
            self.braced_items(&mut kids, Ctx::Class);
        } else {
            loop {
                let t = self.peek();
                if t.t == T::End || t.is(K::RBrace) || matches!(t.word(), Some(K::Class | K::Package)) {
                    break;
                }
                if matches!(t.word(), Some(K::Endclass | K::End)) {
                    kids.push(self.take());
                    break;
                }
                self.item(&mut kids, Ctx::Class);
            }
        }
        self.node(K::ClassDefinition, &kids)
    }

    /// `{`, the items, and `}` when the file has one
    fn braced_items(&mut self, kids: &mut Vec<u32>, ctx: Ctx) {
        kids.push(self.take());
        while self.peek().t != T::End {
            if self.at(K::RBrace) {
                kids.push(self.take());
                break;
            }
            self.item(kids, ctx);
        }
    }

    fn private_section(&mut self) -> u32 {
        let mut kids = vec![self.take()];
        loop {
            let t = self.peek();
            if t.t == T::End || t.is(K::RBrace) || matches!(t.word(), Some(K::Endclass | K::End | K::Class | K::Package)) {
                break;
            }
            self.item(&mut kids, Ctx::Class);
        }
        self.node(K::PrivateSection, &kids)
    }

    fn package_definition(&mut self) -> u32 {
        let mut kids = vec![self.take()];
        let name = self.qualified();
        kids.push(self.field(name, F::Name));
        if self.at(K::LBrace) {
            self.braced_items(&mut kids, Ctx::Top);
        }
        self.node(K::PackageDefinition, &kids)
    }

    fn qualified(&mut self) -> u32 {
        if !self.peek().worded() {
            return self.refuse_after(W_NAME, &[]);
        }
        let first = self.advance();
        let mut kids = vec![self.named_as(first, None)];
        while self.at(K::Dot) {
            let (pos, peeked) = (self.pos, self.peeked);
            let dot = self.advance();
            if !self.peek().worded() {
                (self.pos, self.peeked) = (pos, peeked);
                break;
            }
            kids.push(self.token(dot, K::Dot, false));
            let name = self.advance();
            kids.push(self.named_as(name, None));
        }
        self.node(K::QualifiedIdentifier, &kids)
    }

    // ---- statements

    /// a statement and its optional comma
    fn statement(&mut self, kids: &mut Vec<u32>) {
        kids.push(self.statement_node());
        if self.at(K::Comma) {
            kids.push(self.take());
        }
    }

    fn statement_node(&mut self) -> u32 {
        self.depth += 1;
        let id = self.statement_inner();
        self.depth -= 1;
        id
    }

    fn statement_inner(&mut self) -> u32 {
        use K::*;
        let t = self.peek();
        if self.depth > MAX_DEPTH && !planted("deep") {
            return self.refuse_tok(W_DEEP, t, &[]);
        }
        match t.t {
            T::Word(If) => return self.if_statement(),
            T::Word(While) => return self.while_statement(),
            T::Word(For | Foreach) => return self.for_statement(),
            T::Word(Do) => return self.do_statement(),
            T::Word(Switch) => return self.switch_statement(),
            T::Word(Try) => return self.try_statement(),
            T::Word(Load) => return self.load_statement(),
            T::Word(Import) => {
                let pair = [self.take(), self.qualified()];
                return self.node(ImportStatement, &pair);
            }
            T::Word(See | Put) | T::Sign(Question) => {
                let pair = [self.take(), self.expression(Mode::Expr)];
                return self.node(SeeStatement, &pair);
            }
            T::Word(Give | Get) => return self.give_statement(),
            T::Word(Return) => return self.value_statement(ReturnStatement),
            T::Word(Exit | Break) => return self.value_statement(ExitStatement),
            T::Word(Loop | Continue) => return self.value_statement(LoopStatement),
            T::Word(Bye) => {
                let word = self.take();
                return self.node(ByeStatement, &[word]);
            }
            T::Name if self.block_ahead(t) => return self.block_statement(),
            T::Name if let Some(word) = self.clause_ahead(t) => return self.contract_clause(word),
            // a word that divides or closes a block, where no block takes it
            T::Word(k) if clause(k) => return self.refuse_tok(W_CLAUSE, t, &[]),
            T::End => return self.error(&[]),
            _ => {}
        }
        if !starts_expression(&t) {
            return self.refuse_tok(if t.stray() { W_STRAY } else { W_STMT }, t, &[]);
        }
        let e = self.expression(Mode::Stmt);
        // `f().`: a call that stands as the statement may end with a dot, which the compiler refuses by name
        if self.kind(e) == CallExpression && self.at(Dot) && !planted("dotstmt") {
            let pair = [e, self.take()];
            return self.node(ExpressionStatement, &pair);
        }
        self.node(ExpressionStatement, &[e])
    }

    /// the statements of a block, up to a word that ends it, or a `}`: neither is taken
    fn block(&mut self, kids: &mut Vec<u32>, stops: fn(K) -> bool) {
        loop {
            let t = self.peek();
            if t.t == T::End || t.is(K::RBrace) || t.word().is_some_and(stops) {
                return;
            }
            self.statement(kids);
        }
    }

    /// The end of a block: its word, or the `}` of a block opened with a brace. A block without one is refused, and is an error node.
    fn close(&mut self, mut kids: Vec<u32>, words: fn(K) -> bool, kind: K) -> u32 {
        let t = self.peek();
        let braced = planted("brace") || kids.iter().any(|&k| self.kind(k) == K::LBrace);
        if (braced && t.is(K::RBrace)) || t.word().is_some_and(words) {
            kids.push(self.take());
            return self.node(kind, &kids);
        }
        self.refuse_line(W_BLOCK, self.nodes[kids[0] as usize].start, &[]);
        self.error(&kids)
    }

    fn brace(&mut self, kids: &mut Vec<u32>) {
        if self.at(K::LBrace) {
            kids.push(self.take());
        }
    }

    fn if_statement(&mut self) -> u32 {
        use K::*;
        let mut kids = vec![self.take()];
        let condition = self.expression(Mode::Simple);
        kids.push(self.field(condition, F::Condition));
        self.brace(&mut kids);
        let stops = |k| matches!(k, But | Elseif | Else | Other | Ok | End | Endif);
        let ends = |k| matches!(k, Ok | End | Endif);
        self.block(&mut kids, stops);
        while self.at_word(|k| matches!(k, But | Elseif)) {
            let mut clause = vec![self.take(), self.expression(Mode::Expr)];
            self.block(&mut clause, stops);
            kids.push(self.node(ElseifClause, &clause));
        }
        if self.at_word(|k| matches!(k, Else | Other)) {
            let mut clause = vec![self.take()];
            self.block(&mut clause, ends);
            kids.push(self.node(ElseClause, &clause));
        }
        self.close(kids, ends, IfStatement)
    }

    fn while_statement(&mut self) -> u32 {
        let mut kids = vec![self.take(), self.expression(Mode::Simple)];
        self.brace(&mut kids);
        let ends = |k| matches!(k, K::End | K::Endwhile);
        self.block(&mut kids, ends);
        self.close(kids, ends, K::WhileStatement)
    }

    fn for_statement(&mut self) -> u32 {
        let mut kids = vec![self.take()];
        let at = self.nodes[kids[0] as usize].start;
        let t = self.peek();
        if !t.worded() || t.nl {
            return self.refuse_line(W_FOR, at, &kids);
        }
        let name = self.advance();
        kids.push(self.named_as(name, Some(F::Variable)));
        if self.at(K::Assign) {
            kids.push(self.take());
            kids.push(self.expression(Mode::Simple));
            if !self.at(K::To) {
                return self.refuse_line(W_FOR, at, &kids);
            }
        } else if !self.at(K::In) {
            return self.refuse_line(W_FOR, at, &kids);
        }
        kids.push(self.take());
        kids.push(self.expression(Mode::Simple));
        if self.at(K::Step) {
            kids.push(self.take());
            kids.push(self.expression(Mode::Simple));
        }
        self.brace(&mut kids);
        let ends = |k| matches!(k, K::Next | K::End | K::Endfor);
        self.block(&mut kids, ends);
        self.close(kids, ends, K::ForStatement)
    }

    fn do_statement(&mut self) -> u32 {
        let mut kids = vec![self.take()];
        self.block(&mut kids, |k| matches!(k, K::Again | K::End));
        if !self.at(K::Again) {
            return self.refuse_line(W_AGAIN, self.nodes[kids[0] as usize].start, &kids);
        }
        kids.push(self.take());
        kids.push(self.expression(Mode::Simple));
        self.node(K::DoAgainStatement, &kids)
    }

    fn switch_statement(&mut self) -> u32 {
        use K::*;
        let mut kids = vec![self.take(), self.expression(Mode::Simple)];
        self.brace(&mut kids);
        let ends = |k| matches!(k, Off | End | Endswitch);
        while self.at_word(|k| matches!(k, On | Case)) {
            let word = self.take();
            let mut values = vec![self.expression(Mode::Expr)];
            while self.at(Comma) {
                values.push(self.take());
                values.push(self.expression(Mode::Expr));
            }
            let values = self.node(CaseValues, &values);
            let mut clause = vec![word, self.field(values, F::Values)];
            self.block(&mut clause, |k| matches!(k, On | Case | Other | Else | Off | End | Endswitch));
            kids.push(self.node(CaseClause, &clause));
        }
        if self.at_word(|k| matches!(k, Other | Else)) {
            let mut clause = vec![self.take()];
            self.block(&mut clause, ends);
            kids.push(self.node(OtherClause, &clause));
        }
        let t = self.peek();
        if kids.len() <= 3 && t.t != T::End && !t.word().is_some_and(ends) && !t.is(RBrace) {
            return self.refuse_line(W_SWITCH, t.s, &kids);
        }
        self.close(kids, ends, SwitchStatement)
    }

    fn try_statement(&mut self) -> u32 {
        use K::*;
        let mut kids = vec![self.take()];
        self.brace(&mut kids);
        let stops = |k| matches!(k, Catch | Finally | Done | End | Endtry);
        let ends = |k| matches!(k, Done | End | Endtry);
        self.block(&mut kids, stops);
        let mut any = false;
        if self.at(Catch) {
            any = true;
            kids.push(self.catch_clause(stops));
        }
        if self.at(Finally) {
            any = true;
            let mut clause = vec![self.take()];
            self.block(&mut clause, ends);
            kids.push(self.node(FinallyClause, &clause));
        }
        if !any {
            let why = if self.peek().t == T::End { W_BLOCK } else { W_TRY };
            return self.refuse_line(why, self.nodes[kids[0] as usize].start, &kids);
        }
        self.close(kids, ends, TryStatement)
    }

    /// `catch`, its binding -- `catch(e)`, or `catch e` alone on its line -- and its block
    fn catch_clause(&mut self, stops: fn(K) -> bool) -> u32 {
        let mut kids = vec![self.take()];
        let t = self.peek();
        let back = self.mark();
        if t.is(K::LParen) {
            let open = self.take();
            let id = self.peek();
            let bound = id.plain() && {
                self.advance();
                self.at(K::RParen)
            };
            if bound {
                kids.extend([open, self.named_as(id, Some(F::Binding)), self.take()]);
            } else {
                (self.pos, self.peeked) = (back.0, back.1);
            }
        } else if t.plain() && !t.nl && !t.semi {
            let st = self.statement_node();
            let alone = match self.kids_of(st) {
                &[id] if self.kind(st) == K::ExpressionStatement && self.kind(id) == K::Identifier => Some(id),
                _ => None,
            };
            if let Some(id) = alone.filter(|_| !self.at(K::Comma)) {
                let (s, e) = (self.nodes[id as usize].start, self.nodes[id as usize].end);
                kids.extend([self.leaf(K::LParen, false, s, s), self.field(id, F::Binding), self.leaf(K::RParen, false, e, e)]);
            } else {
                self.back(back);
            }
        }
        self.block(&mut kids, stops);
        self.node(K::CatchClause, &kids)
    }

    /// `requires`, `ensures` or `invariant` where a statement begins, and not a name that is given a value or read
    fn clause_ahead(&mut self, t: Tok) -> Option<(K, &'static str)> {
        let word = match &self.src[t.s as usize..t.e as usize] {
            b"requires" => (K::Requires, W_REQUIRES),
            b"ensures" => (K::Ensures, W_ENSURES),
            b"invariant" => (K::Invariant, W_INVARIANT),
            _ => return None,
        };
        let back = self.mark();
        self.advance();
        let next = self.peek();
        let name = !next.nl && !next.semi && next.t != T::End && (!starts_expression(&next) || (next.is(K::LBracket) && !next.ws));
        self.back(back);
        (!name).then_some(word)
    }

    /// A clause of a contract: its word and its condition, alone on a line. Where it may stand is the compiler's to say.
    fn contract_clause(&mut self, (word, why): (K, &'static str)) -> u32 {
        let w = self.advance();
        let head = self.token(w, word, false);
        let t = self.peek();
        if t.nl || t.semi || t.t == T::End {
            return self.refuse_after(why, &[head]);
        }
        let outside = std::mem::replace(&mut self.stating, !planted("clause-words"));
        let condition = self.expression(Mode::Expr);
        self.stating = outside;
        let condition = self.field(condition, F::Condition);
        let t = self.peek();
        if !(t.nl || t.semi || t.t == T::End || t.is(K::RBrace)) && !planted("clause-alone") {
            return self.refuse_tok(W_ALONE, t, &[head, condition]);
        }
        self.node(K::ContractClause, &[head, condition])
    }

    /// whether the next token is this word of a contract's condition, on the same line or a later one that goes on with it
    fn says(&self, t: &Tok, words: &[(&[u8], K)]) -> Option<K> {
        if !self.stating || t.t != T::Name || t.nl {
            return None;
        }
        let w = &self.src[t.s as usize..t.e as usize];
        words.iter().find(|x| x.0 == w).map(|x| x.1)
    }

    /// `all nMark in pvMarks where nMark >= 0`: the word, the item's name, `in`, the list or the range, `where`, and a condition that goes on to
    /// the end of the clause or of the parentheses
    fn quantifier(&mut self, t: Tok, word: K) -> u32 {
        let at = self.advance();
        let head = self.token(at, word, false);
        let name = self.peek();
        if !name.plain() || name.nl {
            return self.refuse_tok(W_EACH, t, &[head]);
        }
        self.advance();
        let name = self.named_as(name, Some(F::Variable));
        if !self.at(K::In) {
            return self.refuse_tok(W_EACH, t, &[head, name]);
        }
        let of = [self.take(), self.expression(Mode::Simple)];
        let w = self.peek();
        if self.says(&w, &[(b"where", K::Where)]).is_none() {
            return self.refuse_tok(W_EACH, t, &[head, name, of[0], of[1]]);
        }
        self.advance();
        let kids = [head, name, of[0], of[1], self.token(w, K::Where, false), self.expression(Mode::Expr)];
        let condition = self.field(kids[5], F::Condition);
        self.node(K::QuantifiedCondition, &[kids[0], kids[1], kids[2], kids[3], kids[4], condition])
    }

    /// what stands in parentheses after a name, in an index or in a list is an ordinary value, in a contract too
    fn outside_clause<V>(&mut self, read: impl FnOnce(&mut Self) -> V) -> V {
        let outside = std::mem::replace(&mut self.stating, false);
        let v = read(self);
        self.stating = outside;
        v
    }

    /// `within $g = v` or `using name = v`, on one line: a block's header
    fn block_ahead(&mut self, t: Tok) -> bool {
        if !matches!(&self.src[t.s as usize..t.e as usize], b"within" | b"using") {
            return false;
        }
        let back = self.mark();
        self.advance();
        let name = self.peek();
        let is = name.worded() && !name.nl && !name.semi && {
            self.advance();
            let sign = self.peek();
            sign.is(K::Assign) && !sign.nl
        };
        self.back(back);
        is
    }

    /// `within $g = v ... end` is `try within $g = v ... finally end`: the compiler fills the empty `finally`, which restores the global or
    /// releases the name.
    fn block_statement(&mut self) -> u32 {
        let w = self.advance();
        let word = self.named_as(w, None);
        let mut kids = vec![self.leaf(K::Try, false, w.s, w.s), self.node(K::ExpressionStatement, &[word])];
        self.statement(&mut kids);
        let ends = |k| matches!(k, K::End | K::Done);
        self.block(&mut kids, if planted("withincatch") { ends } else { |k| matches!(k, K::End | K::Done | K::Catch) });
        if self.at(K::Catch) {
            kids.push(self.catch_clause(ends));
        }
        let t = self.peek();
        if !t.word().is_some_and(ends) {
            return self.refuse_line(W_BLOCK, w.s, &kids);
        }
        let finally = self.leaf(K::Finally, false, t.s, t.s);
        kids.push(self.node(K::FinallyClause, &[finally]));
        kids.push(self.take());
        self.node(K::TryStatement, &kids)
    }

    fn load_statement(&mut self) -> u32 {
        let mut kids = vec![self.take()];
        if self.at_word(|k| matches!(k, K::Package | K::Again)) {
            kids.push(self.take());
        }
        if self.peek().t != T::Text {
            return self.refuse_line(W_LOAD, self.nodes[kids[0] as usize].start, &kids);
        }
        kids.push(self.string());
        self.node(K::LoadStatement, &kids)
    }

    fn give_statement(&mut self) -> u32 {
        let word = self.take();
        let t = self.peek();
        if !t.worded() || t.word().is_some_and(hard) {
            return self.refuse_line(W_GIVE, self.nodes[word as usize].start, &[word]);
        }
        let pair = [word, self.expression(Mode::Give)];
        self.node(K::GiveStatement, &pair)
    }

    /// `return`, `exit`, `loop`: the word alone, or with a value. A `return` may take `&` before it.
    fn value_statement(&mut self, kind: K) -> u32 {
        let mut kids = vec![self.take()];
        if kind == K::ReturnStatement && self.at(K::Amp) {
            kids.push(self.take());
        }
        let t = self.peek();
        if starts_expression(&t) && !t.word().is_some_and(closing) {
            kids.push(self.expression(Mode::Simple));
        }
        self.node(kind, &kids)
    }

    // ---- expressions

    fn expression(&mut self, mode: Mode) -> u32 {
        if mode == Mode::Give {
            let base = self.primary();
            return self.chain(base, mode);
        }
        let left = self.binary(0, mode);
        let t = self.peek();
        if assigns(&t) && (mode == Mode::Stmt || (mode == Mode::Expr && !t.is(K::Assign))) {
            let kids = [left, self.take(), self.binary(0, Mode::Right)];
            return self.node(K::AssignmentExpression, &kids);
        }
        left
    }

    /// The binary operators tighter than `min`, from the left. At a statement's top `=` is no operator: it assigns.
    fn binary(&mut self, min: u8, mode: Mode) -> u32 {
        let mut left = self.unary(mode);
        let mut links = 0;
        loop {
            let t = self.peek();
            links += 1;
            if links > MAX_CHAIN && !planted("deep") {
                return self.refuse_tok(W_DEEP, t, &[left]);
            }
            let holds = self.says(&t, &[(b"contains", K::Contains)]);
            let tight = if holds.is_some() { 6 } else { tightness(&t) };
            if tight <= min || (mode == Mode::Stmt && min == 0 && t.is(K::Assign)) {
                return left;
            }
            let sign = if let Some(k) = holds {
                self.advance();
                self.token(t, k, false)
            } else {
                self.take()
            };
            let kids = [left, sign, self.binary(tight, if mode == Mode::Stmt { Mode::Right } else { mode })];
            left = self.node(K::BinaryExpression, &kids);
        }
    }

    fn unary(&mut self, mode: Mode) -> u32 {
        self.depth += 1;
        let t = self.peek();
        let id = if self.depth > MAX_DEPTH && !planted("deep") {
            self.refuse_tok(W_DEEP, t, &[])
        } else if matches!(t.t, T::Sign(K::Minus | K::Plus | K::Tilde | K::Bang) | T::Word(K::Not)) {
            let pair = [self.take(), self.unary(if mode == Mode::Stmt { Mode::Expr } else { mode })];
            self.node(K::UnaryExpression, &pair)
        } else {
            let base = self.primary();
            let value = self.chain(base, mode);
            self.stated(value)
        };
        self.depth -= 1;
        id
    }

    /// `pvMarks empty`, `result absent`: what a contract asks of a value, written after it
    fn stated(&mut self, value: u32) -> u32 {
        if !self.stating {
            return value;
        }
        let t = self.peek();
        let asks: [(&[u8], K); 4] = [(b"empty", K::IsEmpty), (b"nonempty", K::IsNonempty), (b"absent", K::IsAbsent), (b"present", K::IsPresent)];
        let Some(k) = self.says(&t, &asks) else { return value };
        self.advance();
        let pair = [value, self.token(t, k, false)];
        self.node(K::StateCondition, &pair)
    }

    /// a node over the one word that is the next token
    fn over(&mut self, kind: K) -> u32 {
        let word = self.take();
        self.node(kind, &[word])
    }

    fn primary(&mut self) -> u32 {
        use K::*;
        let t = self.peek();
        match t.t {
            T::Number => {
                self.advance();
                return self.token(t, Number, true);
            }
            T::Text => return self.string(),
            // a keyword is no value: it is named on the line that needs one, and the value is missing when the word begins the next statement
            T::Word(k) if hard(k) && !planted("keyword") => {
                return if t.nl || t.semi { self.refuse_after(W_VALUE, &[]) } else { self.refuse_tok(W_KEYWORD, t, &[]) };
            }
            T::Word(And | Or) => return self.refuse_after(W_VALUE, &[]),
            T::Word(SelfWord | This) => return self.over(SelfWord),
            T::Word(Super) => return self.over(Super),
            T::Word(True | False) => return self.over(Boolean),
            T::Word(Null) => return self.over(Null),
            T::Word(New) => return self.outside_clause(Self::new_expression),
            T::Word(Call) => {
                let word = self.take();
                let what = if self.at(LBrace) { self.brace_block() } else { self.expression(Mode::Expr) };
                return self.node(CallKeywordExpression, &[word, what]);
            }
            T::Word(Func | Function | Def) => return self.outside_clause(Self::function_in_place),
            T::Name if self.stating && let Some(k) = self.quantified(t) => return self.quantifier(t, k),
            T::Word(_) | T::Name => {
                self.advance();
                return self.named_as(t, None);
            }
            T::Sign(LParen) => {
                let mut kids = vec![self.take()];
                if !self.at(RParen) {
                    kids.push(self.expression(Mode::Expr));
                }
                if !self.at(RParen) {
                    return self.refuse_bracket(W_SECOND, t.s, RParen, &kids);
                }
                kids.push(self.take());
                return self.node(ParenthesizedExpression, &kids);
            }
            T::Sign(LBracket) => return self.outside_clause(Self::list),
            T::Sign(Colon) => {
                let colon = self.take();
                let n = self.peek();
                if n.t != T::Number && !n.worded() {
                    return self.refuse_after(W_NAME, &[colon]);
                }
                self.advance();
                let pair = [colon, self.token(n, if n.t == T::Number { Number } else { Identifier }, true)];
                return self.node(Symbol, &pair);
            }
            _ => {}
        }
        // `==`: the value between its two signs is a node that is missing, and the compiler refuses the one statement by name
        if t.is(Assign) && self.prev.is_some_and(|b| b.is(Assign) && b.next == t.s) {
            let m = self.leaf(Identifier, true, t.s, t.s);
            self.nodes[m as usize].missing = true;
            return m;
        }
        self.refuse_after(W_VALUE, &[])
    }

    /// whether `all` or `some` begins a quantifier here: a name follows it on its line
    fn quantified(&mut self, t: Tok) -> Option<K> {
        let k = match &self.src[t.s as usize..t.e as usize] {
            b"all" => K::EachAll,
            b"some" => K::EachSome,
            _ => return None,
        };
        let back = self.mark();
        self.advance();
        let name = self.peek();
        let is = name.plain() && !name.nl && self.says(&name, &[(b"contains", K::Contains), (b"empty", K::IsEmpty), (b"nonempty", K::IsNonempty)]).is_none();
        self.back(back);
        is.then_some(k)
    }

    /// calls, members, indexes, `{ ... }` after a value, `++` and `--`
    fn chain(&mut self, base: u32, mode: Mode) -> u32 {
        use K::*;
        let mut e = base;
        let mut links = 0;
        loop {
            let t = self.peek();
            let kind = self.kind(e);
            links += 1;
            if links > MAX_CHAIN && !planted("deep") {
                return self.refuse_tok(W_DEEP, t, &[e]);
            }
            let named = matches!(kind, Identifier | MemberExpression | SubscriptExpression);
            if t.is(Dot)
                && (named || matches!(kind, CallExpression | BraceExpression | NewWithParens | ParenthesizedExpression | SelfWord | Super))
            {
                let (pos, peeked) = (self.pos, self.peeked);
                let dot = self.advance();
                let n = self.peek();
                if n.worded() || n.t == T::Text {
                    let dot = self.token(dot, Dot, false);
                    let member = if n.t == T::Text {
                        self.string()
                    } else {
                        self.advance();
                        self.named_as(n, None)
                    };
                    e = self.node(MemberExpression, &[e, dot, member]);
                    continue;
                }
                // `f().` ends a statement; after anything else a name is missing
                if kind != CallExpression {
                    return self.refuse_after(W_NAME, &[e]);
                }
                (self.pos, self.peeked) = (pos, peeked);
                return e;
            }
            if t.is(Dot) && kind == NewExpression && self.kids_of(e).last().is_some_and(|&k| self.kind(k) == RParen) {
                self.nodes[e as usize].kind = NewWithParens;
                continue;
            }
            let indexed = named || matches!(kind, CallExpression | NewExpression | SelfWord | Super);
            if mode != Mode::Give && (named || kind == CallExpression) && self.opens(LParen) {
                let mut kids = vec![e];
                if !self.outside_clause(|p| p.arguments(&mut kids)) {
                    return self.refuse_bracket(W_COMMA, t.s, RParen, &kids);
                }
                e = self.node(CallExpression, &kids);
            } else if indexed && self.opens(LBracket) {
                // this bracket is no node of the tree
                self.advance();
                self.last = Last::Chain;
                let mut kids = vec![e, self.outside_clause(|p| p.expression(Mode::Expr))];
                if !self.at(RBracket) {
                    return self.refuse_bracket(W_INDEX, t.s, RBracket, &kids);
                }
                kids.push(self.take());
                e = self.node(SubscriptExpression, &kids);
            } else if mode == Mode::Give {
                return e;
            } else if named && matches!(t.t, T::Sign(PlusPlus | MinusMinus)) {
                let pair = [e, self.take()];
                e = self.node(PostfixExpression, &pair);
            } else if t.is(LBrace) && !t.head && mode != Mode::Simple {
                let mut kids = vec![e];
                if !self.braced(&mut kids) {
                    return self.refuse_line(W_CLOSED, t.s, &kids);
                }
                e = self.node(BraceExpression, &kids);
            } else {
                return e;
            }
        }
    }

    /// `(`, the arguments, and `)`: false when it does not come
    fn arguments(&mut self, kids: &mut Vec<u32>) -> bool {
        kids.push(self.take());
        self.last = Last::Chain;
        if !self.at(K::RParen) {
            let mut list = vec![self.expression(Mode::Expr)];
            while self.at(K::Comma) {
                list.push(self.take());
                list.push(self.expression(Mode::Expr));
            }
            kids.push(self.node(K::Arguments, &list));
        }
        let closed = self.at(K::RParen);
        if closed {
            kids.push(self.take());
        }
        closed
    }

    /// `{`, the statements, and `}`: false when it does not come
    fn braced(&mut self, kids: &mut Vec<u32>) -> bool {
        kids.push(self.take());
        self.block(kids, |_| false);
        let closed = self.at(K::RBrace);
        if closed {
            kids.push(self.take());
        }
        closed
    }

    fn list(&mut self) -> u32 {
        let mut kids = vec![self.take()];
        while !self.at(K::RBracket) && self.peek().t != T::End {
            kids.push(self.list_item());
            if !self.at(K::Comma) {
                break;
            }
            kids.push(self.take());
        }
        if !self.at(K::RBracket) {
            return self.refuse_bracket(W_COMMA, self.nodes[kids[0] as usize].start, K::RBracket, &kids);
        }
        kids.push(self.take());
        self.node(K::ListLiteral, &kids)
    }

    /// `key = value` in a list is a pair when the key is a name, a symbol or a text
    fn list_item(&mut self) -> u32 {
        let t = self.peek();
        if t.plain() || t.t == T::Text || t.is(K::Colon) {
            let back = (self.mark(), self.comments.len(), self.comment_upto);
            let key = if t.plain() {
                self.advance();
                self.named_as(t, None)
            } else {
                self.primary()
            };
            if self.at(K::Assign) && matches!(self.kind(key), K::Symbol | K::Identifier | K::String) {
                let kids = [key, self.take(), self.expression(Mode::Expr)];
                return self.node(K::HashPair, &kids);
            }
            self.back(back.0);
            self.comments.truncate(back.1);
            self.comment_upto = back.2;
        }
        self.expression(Mode::Expr)
    }

    fn new_expression(&mut self) -> u32 {
        let mut kids = vec![self.take()];
        if self.at(K::From) {
            kids.push(self.take());
        }
        kids.push(self.qualified());
        let t = self.peek();
        if self.opens(K::LParen) {
            if !self.arguments(&mut kids) {
                return self.refuse_bracket(W_COMMA, t.s, K::RParen, &kids);
            }
        } else if t.is(K::LBrace) && !t.head && !self.braced(&mut kids) {
            return self.refuse_line(W_CLOSED, t.s, &kids);
        }
        self.node(K::NewExpression, &kids)
    }

    fn brace_block(&mut self) -> u32 {
        let mut kids = vec![];
        let at = self.peek().s;
        if !self.braced(&mut kids) {
            return self.refuse_line(W_CLOSED, at, &kids);
        }
        self.node(K::BraceBlock, &kids)
    }

    fn function_in_place(&mut self) -> u32 {
        let mut kids = vec![self.take()];
        let at = self.nodes[kids[0] as usize].start;
        let t = self.peek();
        // `func` alone on its line, a definition's brace after it: the definition has no name
        if t.head {
            return self.refuse_after(W_NAME, &kids);
        }
        if t.is(K::LParen) {
            kids.push(self.take());
            if !self.at(K::RParen) {
                kids.push(self.param_list());
            }
            if !self.at(K::RParen) {
                return self.refuse_bracket(W_PARAM, t.s, K::RParen, &kids);
            }
            kids.push(self.take());
        } else if t.worded() {
            kids.push(self.param_list());
        }
        let t = self.peek();
        if !t.is(K::LBrace) {
            return self.refuse_line(W_PLACE, at, &kids);
        }
        if !self.braced(&mut kids) {
            return self.refuse_line(W_CLOSED, t.s, &kids);
        }
        self.node(K::AnonymousFunction, &kids)
    }

    /// a text: its two quotes, what stands between them no node
    fn string(&mut self) -> u32 {
        let t = self.peek();
        if t.t != T::Text {
            return self.refuse_after(W_VALUE, &[]);
        }
        self.advance();
        let q = match self.src[t.s as usize] {
            b'"' => K::DQuote,
            b'\'' => K::SQuote,
            _ => K::Backtick,
        };
        let pair = [self.leaf(q, false, t.s, t.s + 1), self.leaf(q, false, t.e - 1, t.e)];
        self.node(K::String, &pair)
    }

    /// Each comment goes in the deepest node that holds tokens on both its sides, among that node's children.
    fn place_comments(&mut self, root: u32, comments: Comments) {
        let mut placed: Vec<(u32, u32)> = vec![];
        for c in std::mem::take(&mut self.comments) {
            let (s, e) = (self.nodes[c as usize].start, self.nodes[c as usize].end);
            let mut n = root;
            loop {
                let kids = self.kids_of(n);
                let after = kids.partition_point(|&k| self.nodes[k as usize].start <= s);
                let Some(&k) = after.checked_sub(1).map(|i| &kids[i]) else { break };
                let d = &self.nodes[k as usize];
                if d.kids.1 == 0 || e > d.end {
                    break;
                }
                n = k;
            }
            if comments == Comments::All || !operand_holder(self.kind(n)) {
                placed.push((n, c));
            }
        }
        // the comments are in the order of the text, and so are those of one node
        placed.in_order(|p| p.0);
        for group in placed.chunk_by(|a, b| a.0 == b.0) {
            let mut merged = Vec::with_capacity(self.kids_of(group[0].0).len() + group.len());
            let mut next = group.iter().map(|p| p.1).peekable();
            for &k in self.kids_of(group[0].0) {
                let start = self.nodes[k as usize].start;
                while let Some(c) = next.next_if(|&c| self.nodes[c as usize].end <= start) {
                    merged.push(c);
                }
                merged.push(k);
            }
            merged.extend(next);
            self.set_kids(group[0].0, &[&merged]);
        }
    }
}

impl Tok {
    /// what a parameter written without parentheses may begin with
    fn plain_or_from(&self) -> bool {
        self.plain() || self.is(K::From)
    }
}

/// a node whose children are operands, where a comment would be taken for one
fn operand_holder(k: K) -> bool {
    k.name().ends_with("_expression") || matches!(k, K::Arguments | K::ListLiteral)
}

fn starts_expression(t: &Tok) -> bool {
    match t.t {
        T::Word(k) => !k.is_keyword() || !statement_word(k),
        T::Name | T::Number | T::Text => true,
        T::Sign(k) => matches!(k, K::LParen | K::LBracket | K::Colon | K::Minus | K::Plus | K::Tilde | K::Bang),
        T::Bad | T::End => false,
    }
}

fn point_in(lines: &[u32], at: u32) -> Point {
    let row = lines.partition_point(|&l| l <= at) - 1;
    Point { row: row as u32, col: at - lines[row] }
}

// ---------------------------------------------------------------- after the parse

struct Build {
    tree: Tree,
    lines: Vec<u32>,
}

impl Build {
    fn add(&mut self, d: Data) -> u32 {
        self.tree.nodes.push(d);
        self.tree.nodes.len() as u32 - 1
    }

    fn set_kids(&mut self, id: u32, kids: &[u32]) {
        let from = self.tree.kids.len() as u32;
        self.tree.kids.extend_from_slice(kids);
        self.tree.nodes[id as usize].kids = (from, kids.len() as u32);
    }

    fn kids(&self, id: u32) -> std::ops::Range<usize> {
        let (from, n) = self.tree.nodes[id as usize].kids;
        from as usize..(from + n) as usize
    }

    /// the first operand, read from the children as they stand: what `finish` keeps of a node is of the tree before the change
    fn operand(&self, id: u32) -> Option<u32> {
        let is = |k: &&u32| self.tree.nodes[**k as usize].named && self.tree.nodes[**k as usize].kind != K::Comment;
        self.tree.kids[self.kids(id)].iter().find(is).copied()
    }

    fn replace(&mut self, of: u32, old: u32, new: u32) {
        let at = self.kids(of);
        for k in &mut self.tree.kids[at] {
            if *k == old {
                *k = new;
            }
        }
    }

    // ---- not

    /// `not` binds looser than every comparison and every sign of arithmetic: one that leads a chain of them takes the chain as its operand, in
    /// parentheses the file does not write. Each chain is seen from its top, so what is under a `not` that was mended is still to come.
    fn lift_nots(&mut self) -> bool {
        let mut changed = false;
        let mut stack = vec![self.tree.root];
        while let Some(id) = stack.pop() {
            for at in self.kids(id) {
                let k = self.tree.kids[at];
                let k = self.lift_not(id, k).inspect(|_| changed = true).unwrap_or(k);
                stack.push(k);
            }
        }
        changed
    }

    /// The `not` that leads the chain `top`, put over it: the node that now stands in the chain's place.
    fn lift_not(&mut self, holder: u32, top: u32) -> Option<u32> {
        if !self.is_chain(top) || (self.is_chain(holder) && self.operand(holder) == Some(top)) {
            return None;
        }
        // down the first operands, to the first that is no chain
        let mut spine = vec![top];
        let u = loop {
            let k = self.operand(*spine.last()?)?;
            if !self.is_chain(k) {
                break k;
            }
            spine.push(k);
        };
        let t = self.tree.node(top);
        let n = self.tree.node(u);
        if !crate::lift::is_not(n) || t.has_error() {
            return None;
        }
        // a statement's assignment is the compiler's to refuse, by name
        if t.is(K::AssignmentExpression)
            || (self.tree.node(holder).is(K::ExpressionStatement) && crate::lift::starts_line(t) && crate::lift::has_equals(t, 0))
        {
            return None;
        }
        let x = self.operand(u)?;
        let (from, to) = (self.tree.nodes[x as usize].start, self.tree.nodes[top as usize].end);
        let (sp, ep) = (point_in(&self.lines, from), point_in(&self.lines, to));
        // the chain, its leading `not` replaced by the not's operand
        self.replace(*spine.last()?, u, x);
        for &c in spine.iter().rev() {
            let first = self.tree.kids[self.kids(c).start];
            let start = self.tree.nodes[first as usize].start;
            let d = &mut self.tree.nodes[c as usize];
            (d.start, d.sp) = (start, point_in(&self.lines, start));
        }
        let open = self.add(Data::new(K::LParen, false, from, from, sp, sp));
        let close = self.add(Data::new(K::RParen, false, to, to, ep, ep));
        let paren = self.add(Data::new(K::ParenthesizedExpression, true, from, to, sp, ep));
        self.set_kids(paren, &[open, top, close]);
        self.replace(u, x, paren);
        // the field stays with what stands in the chain's place
        let field = self.tree.nodes[top as usize].field;
        if !planted("notfield") {
            self.tree.nodes[top as usize].field = None;
            self.tree.nodes[u as usize].field = field;
        }
        let d = &mut self.tree.nodes[u as usize];
        (d.end, d.ep) = (to, ep);
        self.replace(holder, top, u);
        Some(u)
    }

    fn is_chain(&self, id: u32) -> bool {
        crate::lift::is_chain(self.tree.node(id))
    }

    // ---- of
}
