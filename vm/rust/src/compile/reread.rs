//! Statements read again. The grammar of a `.ring` file cuts some statements in two at a line's end, and reads some assignments as comparisons;
//! Haro's own parser ends no statement at a sign that begins a line. The compiler takes such a statement's text, reads it as one, and compiles
//! what that gives; `reread_origin` says where each byte of the new text stands in the file.
use super::expr::logic;
use super::{Compiler, Origin, op_of, place, slot_of};
use crate::kind::K;
use crate::plan::{Choices, Who, trim};
use crate::plant::planted;
use crate::tree::Node;
use crate::{grammar, parse, words};

const HEAD: &[u8] = b"func __reread()\n";

/// A statement read again: `down` lines under the one it was cut from; `as_return` when it is the value of a `return`.
pub struct Reread<'t> {
    pub node: Node<'t>,
    pub down: u32,
    pub as_return: bool,
}

struct Snippet<'t> {
    node: Node<'t>,
    as_return: bool,
}

fn dangling_dot(n: Node) -> bool {
    n.end() > 0 && n.src().get(n.end() as usize - 1) == Some(&b'.')
}

/// the value a `return` gives: what follows it on its own line
pub fn ret_value(n: Node) -> Option<Node> {
    let row = n.kid(0)?.end_row();
    n.operands().next().filter(|v| v.row() == row)
}

/// a statement that begins with a sign: what the grammar left of the statement before it
pub fn is_split_tail(n: Node) -> bool {
    if !n.is(K::ExpressionStatement) || n.named_count() != 1 {
        return false;
    }
    let mut e = n.nth(0);
    while e.is(K::BinaryExpression) && e.named_count() > 0 {
        e = e.nth(0);
    }
    e.is(K::UnaryExpression) && matches!(op_of(e), K::Plus | K::Minus)
}

pub fn braced_def_end(n: Node) -> u32 {
    n.kids().filter(|k| k.is(K::RBrace)).last().map_or(n.end(), Node::end)
}

/// `func name { ... }`
pub fn is_braced_def(n: Node) -> bool {
    let name = n.nth(0);
    n.is(K::FunctionDefinition)
        && name.is(K::Identifier)
        && n.src()[name.end() as usize..].iter().find(|c| !matches!(c, b' ' | b'\t')) == Some(&b'{')
}

fn ends_term(c: u8) -> bool {
    c.is_ascii_alphanumeric() || b"_\"'`)]}".contains(&c)
}

fn is_blank(c: u8) -> bool {
    matches!(c, b' ' | b'\t' | b'\r')
}

/// how many bytes of a statement its first word is, when a value may follow it
fn leading_word(piece: &[u8]) -> Option<usize> {
    if piece.first() == Some(&b'?') {
        return Some(1);
    }
    let words = [&b"return"[..], b"see", b"give"];
    words.iter().map(|w| w.len()).zip(words).find(|&(n, w)| {
        piece.len() > n && piece[..n].eq_ignore_ascii_case(w) && matches!(piece[n], b' ' | b'\t')
    }).map(|x| x.0)
}

/// The comparison that is an assignment: `f(x) = v`, `a = b and c`, where a place stands at the left of the first `=`.
pub fn misread_eq(st: Node) -> Option<Node> {
    if !st.is(K::ExpressionStatement) || st.named_count() != 1 || st.has_error() || planted("misread") {
        return None;
    }
    let mut e = st.nth(0);
    while e.is(K::BinaryExpression) && e.named_count() >= 2 {
        match logic(op_of(e)) {
            K::Assign if is_place(e.nth(0)) => return Some(e),
            K::And | K::Or | K::Assign | K::NotEq => e = e.nth(0),
            _ => return None,
        }
    }
    None
}

fn is_place(n: Node) -> bool {
    let mut p = n;
    for _ in 0..64 {
        if p.is(K::Identifier) {
            return true;
        }
        if !matches!(p.kind(), K::MemberExpression | K::SubscriptExpression | K::CallExpression) || p.named_count() == 0 {
            return false;
        }
        p = p.nth(0);
    }
    false
}

pub fn misread_target(st: Node) -> Option<Node> {
    misread_eq(st).map(|e| e.nth(0))
}

fn is_assignment(p: &Snippet) -> bool {
    let e = p.node.nth(0);
    !p.as_return && p.node.is(K::ExpressionStatement) && p.node.named_count() == 1 && e.is(K::AssignmentExpression) && op_of(e) == K::Assign
}

/// an expression that Ring compares with, whatever stands at its left
pub fn compares_on_ring(n: Node) -> bool {
    let mut e = n;
    while e.is(K::BinaryExpression) && e.named_count() > 0 {
        e = e.nth(e.named_count() - 1);
    }
    matches!(e.kind(), K::String | K::Number | K::ListLiteral | K::ParenthesizedExpression)
}

pub fn may_assign_inside(n: Node) -> bool {
    n.is(K::AssignmentExpression)
        || n.kids().any(|k| {
            if k.named() { may_assign_inside(k) } else { matches!(k.kind(), K::Assign | K::And | K::Or | K::AmpAmp | K::PipePipe | K::Not | K::Bang) }
        })
}

/// whether a comment stands inside an expression
fn holds_comment(n: Node, depth: u32) -> bool {
    if depth > 200 {
        return false;
    }
    let inside = matches!(n.kind(), K::Arguments | K::ListLiteral) || n.kind().name().ends_with("_expression");
    n.named_kids().any(|k| if k.is(K::Comment) { inside } else { holds_comment(k, depth + 1) })
}

fn blank(b: &mut [u8]) {
    for c in b {
        if !matches!(c, b'\n' | b'\r') {
            *c = b' ';
        }
    }
}

/// the comments under a node, made blanks in a copy of the text that begins at `base`
fn blank_comments(n: Node, base: u32, buf: &mut [u8], depth: u32) {
    if depth > 200 {
        return;
    }
    for k in n.named_kids() {
        if !k.is(K::Comment) {
            blank_comments(k, base, buf, depth + 1);
        } else if k.start() >= base && k.end() as usize <= base as usize + buf.len() {
            blank(&mut buf[(k.start() - base) as usize..(k.end() - base) as usize]);
        }
    }
}

/// a statement's text with its comments made blanks, when one stands inside an expression
fn uncommented(st: Node, text: &[u8]) -> Option<Vec<u8>> {
    if !text.iter().any(|c| matches!(c, b'#' | b'/')) || !holds_comment(st, 0) {
        return None;
    }
    let mut copy = text.to_vec();
    blank_comments(st, st.start(), &mut copy, 0);
    Some(copy)
}

/// a `.haro` text with its comments made blanks, the texts it quotes untouched
fn blanked(text: &[u8]) -> Vec<u8> {
    let mut out = text.to_vec();
    let find = |from: usize, what: &[u8]| text.get(from..).and_then(|t| t.windows(what.len()).position(|w| w == what)).map(|i| from + i);
    let mut i = 0;
    while i < text.len() {
        let end = match (text[i], text.get(i + 1)) {
            (q @ (b'"' | b'\'' | b'`'), _) => {
                let Some(close) = find(i + 1, &[q]) else { return out };
                i = close + 1;
                continue;
            }
            (b'#', _) | (b'/', Some(b'/')) => find(i, b"\n").unwrap_or(text.len()),
            (b'/', Some(b'*')) => find(i + 2, b"*/").map_or(text.len(), |e| e + 2),
            _ => {
                i += 1;
                continue;
            }
        };
        blank(&mut out[i..end]);
        i = end;
    }
    out
}

/// where the statements of a text begin: a line that begins with a sign, after one whose end could end a statement, begins another
fn cuts(text: &[u8]) -> Vec<usize> {
    let mut out = vec![0];
    let mut line = 0;
    for i in (0..text.len()).filter(|&i| text[i] == b'\n') {
        let ended = text[line..i].iter().rev().find(|&&c| !is_blank(c)).is_some_and(|&c| ends_term(c));
        let next = i + 1 + text[i + 1..].iter().take_while(|&&c| is_blank(c)).count();
        if ended && matches!(text.get(next), Some(b'+' | b'-')) {
            out.push(next);
        }
        line = i + 1;
    }
    out
}

impl<'t> Compiler<'t> {
    /// whether Haro's own parser made a node, and not the grammar
    pub fn own(&self, n: Node<'t>) -> bool {
        if let Some(ev) = &self.eval {
            return ev.marks.is_some();
        }
        let src = self.origin(n.src(), n.start()).map_or(n.src(), |o| o.0);
        self.file_of(src).is_some_and(|f| self.files[f as usize].marks.is_some())
    }

    /// A text read alone, as the one statement of a function: `at` is where its first byte stands in `src`.
    fn snippet(&mut self, piece: &[u8], src: &'t [u8], at: i64) -> Option<Snippet<'t>> {
        let text = words![HEAD, piece, if self.reread_own { &b"\nend\n"[..] } else { b"\n" }];
        let tree = if self.reread_own {
            parse::read(&text, Who::File(""), &mut Choices::default(), None, parse::Comments::NoOperand).tree
        } else {
            grammar::parse(text)?
        };
        if self.reread_own && tree.root().has_error() {
            return None;
        }
        let root = self.keep.tree(tree).root();
        self.reread_origin.insert(slot_of(root.src()), Origin { src, shift: at - HEAD.len() as i64 });
        let end = (HEAD.len() + piece.len()) as u32;
        let mut found = vec![];
        for top in root.operands() {
            if top.is(K::FunctionDefinition) {
                found.extend(top.operands().filter(|k| !matches!(k.kind(), K::Identifier | K::ParamList)));
            } else {
                found.push(top);
            }
        }
        let first = *found.first()?;
        if first.end() == end {
            return Some(Snippet { node: first, as_return: false });
        }
        let value = *found.get(1)?;
        let bare = first.is(K::ReturnStatement) && first.named_count() == 0;
        (bare && value.is(K::ExpressionStatement) && value.named_count() == 1 && value.end() == end).then(|| Snippet { node: value.nth(0), as_return: true })
    }

    /// a piece of a statement as a statement: as it stands, or in parentheses where that is what the grammar needs
    fn piece(&mut self, piece: &[u8], src: &'t [u8], at: u32) -> Option<Snippet<'t>> {
        let at = i64::from(at);
        if let Some(p) = self.snippet(piece, src, at) {
            return Some(p);
        }
        let Some(word) = leading_word(piece) else {
            let p = self.snippet(&words!["(", piece, ")"], src, at - 1)?;
            let e = p.node.nth(0);
            let call = p.node.is(K::ExpressionStatement) && p.node.named_count() == 1 && e.is(K::ParenthesizedExpression) && e.named_count() == 1;
            return (call && e.nth(0).is(K::CallExpression)).then_some(p);
        };
        let rest = trim(&piece[word..], b" \t\r\n");
        if rest.is_empty() {
            return None;
        }
        let rest_at = at + (slot_of(rest) - slot_of(piece)) as i64;
        self.snippet(&words![&piece[..word], " (", rest, ")"], src, rest_at - (word as i64 + 2))
    }

    /// The statements that `list[i]` and what the grammar cut from it are, and how many of the list they stand for; None to compile it as it is.
    pub fn reread_span(&mut self, list: &[Node<'t>], i: usize) -> Option<(Vec<Reread<'t>>, usize)> {
        let st = list[i];
        if !matches!(st.kind(), K::ReturnStatement | K::ExpressionStatement | K::SeeStatement) || planted("reread") {
            return None;
        }
        let bare = st.is(K::ReturnStatement) && st.named_count() == 0;
        let own = self.own(st);
        self.reread_own = own;
        let mut to = i + 1;
        while !own && to < list.len() {
            let (last, next) = (list[to - 1], list[to]);
            let goes_on = next.row() == last.end_row() && (is_split_tail(next) || to == i + 1 && bare && next.is(K::ExpressionStatement));
            if !goes_on && !dangling_dot(last) {
                break;
            }
            to += 1;
        }
        let src = st.src();
        let taken = if bare { self.ret_ext.get(&place(st)).copied() } else { None };
        let (a, b) = (st.start() as usize, list[to - 1].end().max(taken.unwrap_or(0)) as usize);
        let written = src.get(a..b).filter(|t| !t.is_empty())?;
        let mut clean = false;
        let text = if own {
            if !written.contains(&b'\n') {
                return None;
            }
            blanked(written)
        } else {
            let copy = uncommented(st, written);
            clean = copy.is_some();
            copy.unwrap_or_else(|| written.to_vec())
        };
        let starts = cuts(&text);
        if to == i + 1 && starts.len() == 1 && !clean && taken.is_none() {
            return None;
        }
        let mut out = vec![];
        for (k, &from) in starts.iter().enumerate() {
            let piece = trim(&text[from..starts.get(k + 1).copied().unwrap_or(text.len())], b" \t\r\n");
            if piece.is_empty() {
                continue;
            }
            let at = (a + slot_of(piece) - slot_of(&text)) as u32;
            let p = self.piece(piece, src, at)?;
            let down = text[..from].iter().filter(|&&c| c == b'\n').count() as u32;
            out.push(Reread { node: p.node, down, as_return: p.as_return });
        }
        if out.is_empty() { None } else { Some((out, to - i)) }
    }

    /// The assignment that a statement read as a comparison is.
    pub fn reread_assign(&mut self, st: Node<'t>) -> Option<Node<'t>> {
        let eq = misread_eq(st)?;
        self.reread_own = self.own(st);
        let (src, a) = (st.src(), st.start());
        let written = src.get(a as usize..st.end() as usize).filter(|t| !t.is_empty())?;
        let mut text = written.to_vec();
        if let Some(copy) = uncommented(st, written) {
            text = copy;
            text.truncate(text.len() - text.iter().rev().take_while(|&&c| is_blank(c) || c == b'\n').count());
        }
        if let Some(p) = self.snippet(&text, src, i64::from(a)).filter(is_assignment) {
            return Some(p.node);
        }
        if eq.end() == st.nth(0).end() {
            return None;
        }
        // `a = b and c`: the value in parentheses, the one after the sign taken from the blank before it
        let at = (eq.kids().find(|k| k.is(K::Assign))?.end() - a) as usize;
        let rest = text.get(at..)?;
        let blank = matches!(rest.first(), Some(b' ' | b'\t'));
        let whole = words![&text[..at], "(", &rest[blank as usize..], ")"];
        self.snippet(&whole, src, i64::from(a) - !blank as i64).filter(is_assignment).map(|p| p.node)
    }
}
