//! A `.ring` file, as Ring reads it. The grammar differs from Ring in four places, and each is mended where the tree is made, so that every
//! reader of the tree reads what Ring reads:
//!
//! - a keyword may be written in any case: the words are lowered, each keeping its length, before the one parse;
//! - `within` and `using` open blocks of Haro's: each becomes `try within ... finally end`, whose empty `finally` the compiler fills;
//! - `catch e` on one line binds e: it is given the parentheses of `catch(e)`;
//! - `not` and `!` bind looser than every comparison and every sign of arithmetic, and tighter than `and` and `or`: a `not` that leads a chain
//!   of tighter operators is given parentheses round the chain.
//!
//! The last three put text into the file's and parse it again; `inserts` says where, so a place in the tree has its place in the file. A
//! rewrite that breaks a file that could be read is not made.
use crate::grammar;
use crate::kind::K;
use crate::order::InOrder;
use crate::plan::{Insert, find, find_close, name_byte};
use crate::tree::{Node, Tree};

/// The tree of a file, and what was put into the file's text to make the text it is of (`tree.src()`).
pub struct Lifted {
    pub tree: Tree,
    pub inserts: Vec<Insert>,
}

/// What a `.ring` file cost, for the census.
#[derive(Default)]
pub struct Counts {
    /// each `not` given parentheses, and the files that held one
    pub nots: u32,
    pub files: u32,
    pub catches: u32,
    pub blocks: u32,
    /// the files whose keywords were lowered
    pub lowered: u32,
    /// every `not` as `row: chain`, the chain's first 100 bytes, when it is asked for
    pub trace: Option<Vec<(u32, Vec<u8>)>>,
}

/// Whether a file is read by Haro's rules: its name ends in `.haro`.
pub fn is_haro(path: &str) -> bool {
    path.ends_with(".haro")
}

/// The text with every keyword lowered. The words are found by the characters alone: Ring's texts have no escapes, so a text runs from a quote
/// to the same quote; a quote or a `/*` that is never closed is passed over, and what follows it is code, as the grammar reads it.
pub fn lowered(src: &[u8]) -> Option<Vec<u8>> {
    let mut out: Option<Vec<u8>> = None;
    let mut i = 0;
    while i < src.len() {
        let ch = src[i];
        if matches!(ch, b'"' | b'\'' | b'`') {
            i = find(src, i + 1, ch).unwrap_or(i) + 1;
        } else if ch == b'#' || src[i..].starts_with(b"//") {
            i = find(src, i, b'\n').unwrap_or(src.len());
        } else if src[i..].starts_with(b"/*") {
            i = find_close(src, i + 2).unwrap_or(i) + 2;
        } else if name_byte(ch) {
            let s = i;
            while i < src.len() && name_byte(src[i]) {
                i += 1;
            }
            let w = &src[s..i];
            if w.iter().any(u8::is_ascii_uppercase) && K::word_any_case(w).is_some_and(K::is_keyword) {
                out.get_or_insert_with(|| src.to_vec())[s..i].make_ascii_lowercase();
            }
        } else {
            i += 1;
        }
    }
    out
}

/// A `.ring` file's tree as the grammar makes it, its keywords lowered.
pub fn parse(src: &[u8], counts: &mut Counts) -> Option<Tree> {
    let low = lowered(src);
    counts.lowered += low.is_some() as u32;
    grammar::parse(low.unwrap_or_else(|| src.to_vec()))
}

/// A `.ring` file's tree as Ring reads the file.
pub fn read(src: &[u8], counts: &mut Counts) -> Option<Lifted> {
    Some(apply(parse(src, counts)?, counts))
}

/// A tree of `parse` as Ring reads its text.
pub fn apply(tree: Tree, counts: &mut Counts) -> Lifted {
    let mut l = blocks(tree, counts);
    if holds(l.tree.src(), b"catch") {
        let mut edits = vec![];
        for n in l.tree.root().walk() {
            catch_name(n, &mut edits);
        }
        let n = edits.len() as u32 / 2;
        if n > 0 && l.splice(edits) {
            counts.catches += n;
        }
    }
    if !holds(l.tree.src(), b"not") && !l.tree.src().contains(&b'!') {
        return l;
    }
    // a `not not` chain gains one level of parentheses a pass, and Ring refuses that shape, so the bound only has to be finite
    let mut here = 0;
    for _ in 0..4 {
        let mut edits = vec![];
        for n in l.tree.root().walk() {
            not_chain(n, &mut edits, &mut counts.trace);
        }
        let n = edits.len() as u32 / 2;
        if n == 0 || !l.splice(edits) {
            break;
        }
        here += n;
    }
    counts.nots += here;
    counts.files += (here > 0) as u32;
    l
}

/// The blocks alone: what `haro fmt` reads, which prints them back as they were written.
pub fn blocks(tree: Tree, counts: &mut Counts) -> Lifted {
    let mut l = Lifted { tree, inserts: vec![] };
    if holds(l.tree.src(), b"within") || holds(l.tree.src(), b"using") {
        let edits = block_edits(l.tree.root());
        let n = edits.len() as u32 / 2;
        if n > 0 && l.splice(edits) {
            counts.blocks += n;
        }
    }
    l
}

/// whether the text holds a word, in any case
fn holds(src: &[u8], word: &[u8]) -> bool {
    src.windows(word.len()).any(|w| w.eq_ignore_ascii_case(word))
}

/// A text to put in at a byte; of two at one byte, the one that closes goes first.
struct Edit {
    pos: u32,
    close: bool,
    text: &'static str,
}

impl Lifted {
    /// The tree of the text with the edits put in; false, and nothing changed, when that text has an error and this one has none.
    fn splice(&mut self, mut edits: Vec<Edit>) -> bool {
        edits.in_order(|e| (e.pos, !e.close));
        let src = self.tree.src();
        let mut text = Vec::with_capacity(src.len() + edits.iter().map(|e| e.text.len()).sum::<usize>());
        let mut from = 0;
        for e in &edits {
            text.extend_from_slice(&src[from..e.pos as usize]);
            text.extend_from_slice(e.text.as_bytes());
            from = e.pos as usize;
        }
        text.extend_from_slice(&src[from..]);
        let Some(tree) = grammar::parse(text) else { return false };
        if tree.root().has_error() && !self.tree.root().has_error() {
            return false;
        }
        self.tree = tree;
        self.inserts = compose(&self.inserts, &edits);
        true
    }
}

/// The inserts of a text that `edits` were put into, in the file's own bytes: an edit at the place an earlier insert begins goes before it.
fn compose(prior: &[Insert], edits: &[Edit]) -> Vec<Insert> {
    let mut out = Vec::with_capacity(prior.len() + edits.len());
    let mut old = prior.iter().copied().peekable();
    let mut shift = 0;
    for e in edits {
        while let Some(x) = old.next_if(|x| x.pos + shift < e.pos) {
            shift += x.len;
            out.push(x);
        }
        out.push(Insert { pos: e.pos - shift, len: e.text.len() as u32 });
    }
    out.extend(old);
    out
}

// ---- the blocks

/// The word of a statement that is a bare `within` or `using`. They are Haro's words, in lowercase in every file.
pub fn block_word(n: Node) -> Option<Node> {
    if !n.is(K::ExpressionStatement) {
        return None;
    }
    sole(n).filter(|id| id.is(K::Identifier) && matches!(id.text(), b"within" | b"using"))
}

/// whether this bare word opens a block: the `name = value` of a `within` or a `using` stands after it, on its line
pub fn begins_block(n: Node) -> bool {
    block_word(n).is_some_and(|w| next_statement(n).is_some_and(|h| is_header(w, h)))
}

/// the one named child that is no comment
pub fn sole(n: Node) -> Option<Node> {
    let mut k = n.operands();
    k.next().filter(|_| k.next().is_none())
}

/// Whether `n` is the header of the block whose word is `marker`: `name = value` on the marker's line.
pub fn is_header(marker: Node, n: Node) -> bool {
    n.is(K::ExpressionStatement)
        && n.row() == marker.row()
        && sole(n).is_some_and(|a| {
            a.is(K::AssignmentExpression)
                && a.named_count() >= 2
                && a.named_kid(0).is_some_and(|k| k.is(K::Identifier))
                && a.kids().any(|k| k.is(K::Assign))
        })
}

/// The statement after `n` in the order of the text: the grammar can end a function's body right after a bare word, and the header then stands
/// one level up.
fn next_statement(n: Node) -> Option<Node> {
    let mut cur = n;
    loop {
        let mut next = cur.next_named();
        while let Some(s) = next {
            if !s.is(K::Comment) {
                return Some(s);
            }
            next = s.next_named();
        }
        cur = cur.parent()?;
    }
}

/// `done` or `end` where the grammar finds no block for it: a statement that is a bare name
fn bare_done(n: Node) -> bool {
    n.is(K::ExpressionStatement) && sole(n).is_some_and(|id| id.is(K::Identifier) && matches!(id.text(), b"done" | b"end"))
}

fn opens_block(k: K) -> bool {
    matches!(k, K::IfStatement | K::WhileStatement | K::ForStatement | K::SwitchStatement | K::TryStatement | K::DoAgainStatement)
}

/// The end word of a definition or of a span that was not read: it closes the innermost block that is open.
fn definition_end(parent: K, k: K) -> bool {
    matches!(parent, K::FunctionDefinition | K::ClassDefinition | K::PackageDefinition | K::Error)
        && matches!(k, K::End | K::Endfunc | K::Endfunction | K::Endclass | K::Endpackage)
}

/// The tree cannot say which `end` closes which block, and the tokens can. In the order of the text every block statement's first token and
/// every `within` or `using` with a header opens; every block statement's last token, every `done`, and every end word a definition took
/// closes, innermost first. A word with no header on its line, or with no end, is left as it was, and the compiler refuses it by name.
fn block_edits(root: Node) -> Vec<Edit> {
    // the word's place, or None for a block the grammar knows
    let mut open: Vec<Option<u32>> = vec![];
    let mut edits = vec![];
    let mut close = |at: u32, open: &mut Vec<Option<u32>>| {
        if let Some(Some(word)) = open.pop() {
            edits.push(Edit { pos: word, close: false, text: "try " });
            edits.push(Edit { pos: at, close: true, text: "finally " });
        }
    };
    let mut stack: Vec<Node> = root.kids().rev().collect();
    while let Some(n) = stack.pop() {
        if n.named() {
            if block_word(n).is_some() && next_statement(n).is_some_and(|h| is_header(n, h)) {
                open.push(Some(n.start()));
            } else if bare_done(n) {
                close(n.start(), &mut open);
            } else {
                stack.extend(n.kids().rev());
            }
            continue;
        }
        let p = n.parent().expect("a token stands under a node");
        let block = opens_block(p.kind());
        if n.data().at == 0 && block {
            open.push(None);
        } else if n.is(K::Done) || (block && n.data().at + 1 == p.count()) || definition_end(p.kind(), n.kind()) {
            close(n.start(), &mut open);
        }
    }
    edits
}

// ---- catch e

/// `catch e`, e on catch's own line and alone: the grammar reads the name as a statement of the handler. A name on the next line is that
/// statement, and is left alone.
fn catch_name(n: Node, edits: &mut Vec<Edit>) {
    if !n.is(K::CatchClause) {
        return;
    }
    let (Some(word), Some(st)) = (n.kid(0), n.operands().next()) else { return };
    if !st.is(K::ExpressionStatement) || st.row() != word.row() {
        return;
    }
    if let Some(id) = sole(st).filter(|id| id.is(K::Identifier) && id.start() == st.start()) {
        edits.push(Edit { pos: id.start(), close: false, text: "(" });
        edits.push(Edit { pos: id.end(), close: true, text: ")" });
    }
}

// ---- not

/// `not x` and `!x`
pub fn is_not(n: Node) -> bool {
    n.is(K::UnaryExpression) && n.kids().find(|k| !k.named()).is_some_and(|k| matches!(k.kind(), K::Not | K::Bang))
}

fn sign(n: Node) -> Option<K> {
    n.kids().find(|k| !k.named()).map(|k| k.kind())
}

fn logic(k: K) -> bool {
    matches!(k, K::And | K::Or | K::AmpAmp | K::PipePipe)
}

/// A node whose operator binds tighter than `not`: every binary operator but `and` and `or`, and the `=` the grammar calls an assignment where a
/// value is wanted.
pub fn is_chain(n: Node) -> bool {
    n.named_count() >= 2
        && match n.kind() {
            K::BinaryExpression => sign(n).is_some_and(|k| !logic(k)),
            K::AssignmentExpression => sign(n) == Some(K::Assign),
            _ => false,
        }
}

/// Past the last operand of a chain: a comment after it may be a child of the expression, and stays outside the parentheses.
fn chain_last(mut n: Node) -> u32 {
    while matches!(n.kind(), K::BinaryExpression | K::AssignmentExpression | K::UnaryExpression) {
        match n.operands().next_back() {
            Some(k) => n = k,
            None => break,
        }
    }
    n.end()
}

/// Where the chain `t` ends. The grammar reads a statement `x = y or z` as the assignment of `y or z`; Ring reads `(x = y) or z`. So when the
/// chain is such an assignment it ends before the first `and` or `or` of its right side.
fn chain_end(t: Node) -> u32 {
    let right = if t.is(K::AssignmentExpression) { t.operands().next_back() } else { None };
    let Some(mut n) = right else { return chain_last(t) };
    while n.is(K::BinaryExpression) && sign(n).is_some_and(logic) {
        match n.operands().next() {
            Some(k) => n = k,
            None => return chain_last(t),
        }
    }
    chain_last(n)
}

/// whether a chain holds an `=` that Ring's parser may read as an assignment
pub fn has_equals(n: Node, depth: u32) -> bool {
    depth > 64
        || n.is(K::AssignmentExpression)
        || (n.is(K::BinaryExpression) && n.kids().any(|k| if k.named() { has_equals(k, depth + 1) } else { k.is(K::Assign) }))
}

/// whether only blanks stand before `n` on its line
pub fn starts_line(n: Node) -> bool {
    n.src()[..n.start() as usize].iter().rev().find(|b| !matches!(b, b' ' | b'\t' | b'\r')).is_none_or(|&b| b == b'\n')
}

/// A `not` that leads a chain: the parentheses go round its operand and the chain.
fn not_chain(u: Node, edits: &mut Vec<Edit>, trace: &mut Option<Vec<(u32, Vec<u8>)>>) {
    if !is_not(u) || u.has_error() {
        return;
    }
    // the chain begins where this `not` is its parent's first operand, and goes up as long as each node is the first operand of a chain
    let leads = |of: Node, n: Node| is_chain(of) && of.operands().next() == Some(n);
    let Some(mut t) = u.parent().filter(|&p| leads(p, u)) else { return };
    while let Some(p) = t.parent().filter(|&p| leads(p, t)) {
        t = p;
    }
    if t.has_error() {
        return;
    }
    // A statement that begins its line is the one place where Ring reads a name followed by `=` as an assignment, whatever stands before it. The
    // compiler refuses that statement by name, so it is left as it is.
    if t.parent().is_some_and(|p| p.is(K::ExpressionStatement)) && starts_line(t) && has_equals(t, 0) {
        return;
    }
    let Some(x) = u.operands().next() else { return };
    let close = chain_end(t);
    if close <= x.start() {
        return;
    }
    if let Some(trace) = trace {
        let text = &t.src()[t.start() as usize..close as usize];
        trace.push((t.row() + 1, text[..text.len().min(100)].to_vec()));
    }
    edits.push(Edit { pos: x.start(), close: false, text: "(" });
    edits.push(Edit { pos: close, close: true, text: ")" });
}
