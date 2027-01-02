//! `haro fmt` on a `.ring` file: the canonical text of a program.
//!
//!     text --parser--> tree --abstract--> program --print--> canonical text
//!
//! What stands between is what the program says and not how it is laid out: every name, number, text and comment as written, every parenthesis the
//! author wrote, the order of everything -- and none of the layout, of the `;` and `,` between statements, or of the other spellings of one
//! construct. The printer gives each construct one spelling, a tab a level and a statement a line, so that `fmt` of its own answer changes
//! nothing, and the two programs compile alike.
//!
//! Where the tree and the running program part, the running program is right, as measured on `.ring` programs (spike/v18): `end` and `}` after a
//! function close nothing, a `return` that ends its line is bare, a line is read to its end where the grammar cuts it at a `+`.
//!
//! The code it prints ends its lines with LF; the text of a literal or a comment is kept byte for byte. A `.haro` file is laid out and not printed
//! anew (layout.rs).
//!
//! It refuses, by name, a file the parser reads with an error, and prints the whole file or nothing.
use crate::kind::K;
use crate::order::InOrder;
use crate::plan::trim;
use crate::plant::planted;
use crate::tree::Node;
use crate::{layout, lift};

/// The tree may be as deep as this: the work runs on a stack made for it, so this caps a file nobody wrote by hand.
const MAX_DEPTH: u32 = 60_000;
const BLANKS: &[u8] = b" \t\r\n";

type Res<T> = Result<T, String>;

/// a shape the printer has no words for: the tree is not one the grammar makes of a program
fn shape<T>() -> Res<T> {
    Err("Shape".into())
}

/// The text `haro fmt` prints for a file, or the words it is refused in.
pub fn format(src: &[u8], path: &str) -> Res<Vec<u8>> {
    if lift::is_haro(path) {
        return layout::format(src, path).map_err(|why| why + "; nothing printed");
    }
    let mut counts = lift::Counts::default();
    let tree = lift::parse(src, &mut counts).ok_or("the parser gave nothing; nothing printed")?;
    if tree.root().has_error() {
        return Err("the parser reports an error in the file; nothing printed".into());
    }
    // `within` and `using` are read as the compiler reads them, and printed back as they were written
    let l = lift::blocks(tree, &mut counts);
    // a name is printed as the file writes it: the parse lowers the keywords, and keeps every length
    let own = if l.tree.src().len() == src.len() { src } else { l.tree.src() };
    let mut read = Reader::new(own);
    let items = read.file(cut(l.tree.root(), 0)?)?;
    let mut p = Printer { out: vec![] };
    p.items(&items, 0);
    if p.out.is_empty() {
        return Ok(vec![]);
    }
    // every line has a line's end before it, and the text one after it
    p.out.push(b'\n');
    p.out.remove(0);
    Ok(p.out)
}

// ---------------------------------------------------------------- the tree, to be cut and joined

/// A node of the parse, its children its own: a statement that runs with a function is moved into it.
struct Cut {
    kind: K,
    start: u32,
    end: u32,
    kids: Vec<Cut>,
}

type Kids = std::iter::Peekable<std::vec::IntoIter<Cut>>;

fn cut(n: Node, depth: u32) -> Res<Cut> {
    if depth > MAX_DEPTH {
        return Err("TooDeep: nested deeper than 60,000 levels".into());
    }
    let kids = n.kids().map(|k| cut(k, depth + 1)).collect::<Res<Vec<_>>>()?;
    Ok(Cut { kind: n.kind(), start: n.start(), end: n.end(), kids })
}

impl Cut {
    fn is(&self, k: K) -> bool {
        self.kind == k
    }

    fn kid(&self, i: usize) -> Res<&Cut> {
        self.kids.get(i).map_or_else(shape, Ok)
    }

    /// leaves an empty place
    fn take(&mut self) -> Cut {
        std::mem::replace(self, Cut { kind: K::Comma, start: 0, end: 0, kids: vec![] })
    }

    /// the one name a statement is
    fn sole_name(&self) -> Option<&Cut> {
        match &self.kids[..] {
            [id] if self.is(K::ExpressionStatement) && id.is(K::Identifier) && id.kids.is_empty() => Some(id),
            _ => None,
        }
    }
}

fn is_definition(k: K) -> bool {
    matches!(k, K::FunctionDefinition | K::ClassDefinition | K::PackageDefinition)
}

fn is_statement(k: K) -> bool {
    use K::*;
    matches!(
        k,
        ExpressionStatement | ReturnStatement | SeeStatement | GiveStatement | IfStatement | ForStatement | WhileStatement | SwitchStatement
            | TryStatement | DoAgainStatement | ExitStatement | LoopStatement | ByeStatement | LoadStatement | ImportStatement
    )
}

/// a `return` with no value
fn all_bare(kids: &[Cut]) -> bool {
    kids.iter().all(|k| matches!(k.kind, K::Return | K::Amp))
}

/// A statement the parser cut off the line above: an expression that begins, down its first operands, with a `+` or a `-` of one operand.
fn is_split_tail(n: &Cut) -> bool {
    let [e] = &n.kids[..] else { return false };
    let mut e = e;
    while e.is(K::BinaryExpression) && !e.kids.is_empty() {
        e = &e.kids[0];
    }
    n.is(K::ExpressionStatement) && e.is(K::UnaryExpression) && e.kids.first().is_some_and(|k| matches!(k.kind, K::Plus | K::Minus))
}

// ---------------------------------------------------------------- the program

type Text = Vec<u8>;
type Dotted = Vec<Text>;

struct Param {
    ty: Option<Text>,
    name: Text,
}

enum E {
    /// a name, a number, a text, a symbol: as written
    Text(Text),
    /// `self` and `This` are two: inside a brace the first is the brace's object, the second the method's
    SelfObject,
    This,
    Super,
    Bool(bool),
    Null,
    Paren(Option<Box<E>>),
    Assign(Box<E>, K, Box<E>),
    Bin(Box<E>, K, Box<E>),
    Un(K, Box<E>),
    Post(Box<E>, K),
    Call(Box<E>, Vec<E>),
    CallWord(Box<E>),
    CallBlock(Vec<Item>),
    Member(Box<E>, Box<E>),
    Index(Box<E>, Box<E>),
    Brace(Box<E>, Vec<Item>),
    New { from: bool, name: Dotted, args: Option<Vec<E>>, items: Option<Vec<Item>> },
    Lambda(Vec<Param>, Vec<Item>),
    List(Vec<E>),
    Pair(Box<E>, Box<E>),
}

enum S {
    Package(Dotted, Vec<Item>),
    Class { name: Text, parent: Option<Dotted>, items: Vec<Item> },
    Private,
    Func(Text, Vec<Param>, Vec<Item>),
    Expr(E),
    Return { amp: bool, value: Option<E> },
    Say(E),
    See(E),
    Give(E),
    If { cond: E, then: Vec<Item>, elifs: Vec<(E, Vec<Item>)>, other: Option<Vec<Item>> },
    While(E, Vec<Item>),
    For { name: Text, first: E, last: Option<E>, step: Option<E>, items: Vec<Item> },
    DoAgain(Vec<Item>, E),
    Switch { subject: E, cases: Vec<(Vec<E>, Vec<Item>)>, other: Option<Vec<Item>> },
    Try { items: Vec<Item>, catch: Option<(Option<Text>, Vec<Item>)>, finally: Option<Vec<Item>> },
    Block(&'static str, E, Vec<Item>),
    Load(Option<K>, Text),
    Import(Dotted),
    Exit(Option<E>),
    Loop(Option<E>),
    Bye,
    Scanner(Text),
    Comment(Text),
}

/// A statement, a definition or a comment, and the comment after it on its line. A comment inside an expression has no place in a text without its
/// layout, so it is an item of its own after the statement it stood in.
struct Item {
    s: S,
    /// where the grammar has it: a class stands beside the one it was nested in, in the order of the text
    pos: u32,
    trail: Option<Text>,
}

fn item(s: S) -> Item {
    Item { s, pos: 0, trail: None }
}

impl Item {
    fn definition(&self) -> bool {
        matches!(self.s, S::Package(..) | S::Class { .. } | S::Func(..))
    }

    fn comment(&self) -> bool {
        matches!(self.s, S::Comment(_))
    }

    /// what a definition holds
    fn held(&mut self) -> &mut Vec<Item> {
        match &mut self.s {
            S::Package(_, items) | S::Class { items, .. } | S::Func(_, _, items) => items,
            _ => unreachable!("only a definition holds items"),
        }
    }
}

/// `items`, cut before the comments they end with
fn before_comments(items: &mut Vec<Item>) -> Vec<Item> {
    let n = items.iter().rposition(|i| !i.comment()).map_or(0, |i| i + 1);
    items.split_off(n)
}

// ---- what runs with what, once a list of items is whole

/// Where the statements written after a definition run: in the function, or in the last function it holds.
fn runs_in(d: &mut Item) -> &mut Vec<Item> {
    if matches!(d.s, S::Func(..)) {
        return d.held();
    }
    match d.held().iter().rposition(Item::definition) {
        Some(i) => runs_in(&mut d.held()[i]),
        None => d.held(),
    }
}

/// The items of a file, a class or a package. A bare `private` that was read as the end of a function's statements is the class's, with what
/// follows it; and the statements after a definition run in its last function, up to the next definition. The comments that head the next
/// definition, or end the file, stay where they are.
fn settle(items: Vec<Item>) -> Vec<Item> {
    let mut all = Vec::with_capacity(items.len());
    for mut it in items {
        let after = match &mut it.s {
            S::Func(_, _, own) => own.iter().position(|y| matches!(y.s, S::Private)).map(|at| own.split_off(at)),
            _ => None,
        };
        all.push(it);
        all.extend(after.into_iter().flatten());
    }
    if planted("fmtabsorb") {
        return all;
    }
    let mut out: Vec<Item> = Vec::with_capacity(all.len());
    let mut all = all.into_iter().peekable();
    while let Some(mut it) = all.next() {
        if !it.definition() {
            out.push(it);
            continue;
        }
        let mut chunk = vec![];
        while let Some(x) = all.next_if(|x| !x.definition() && !matches!(x.s, S::Private)) {
            chunk.push(x);
        }
        let comments = before_comments(&mut chunk);
        if !chunk.is_empty() {
            runs_in(&mut it).extend(chunk);
        }
        out.push(it);
        out.extend(comments);
    }
    out
}

/// A comment after the last statement of a definition belongs to what holds the definition.
fn pop_comments(items: Vec<Item>) -> Vec<Item> {
    let mut out = Vec::with_capacity(items.len());
    for mut it in items {
        let mut comments = vec![];
        if it.definition() {
            if !matches!(it.s, S::Func(..)) {
                *it.held() = pop_comments(std::mem::take(it.held()));
            }
            comments = before_comments(it.held());
        }
        out.push(it);
        out.extend(comments);
    }
    out
}

/// A comment on the line where a definition ends trails the last statement of that line, wherever the parser hung it.
fn push_trails(items: &mut [Item]) {
    fn last(it: &mut Item) -> &mut Item {
        if it.definition() && it.held().last().is_some_and(|x| !x.comment()) { last(it.held().last_mut().expect("there is one")) } else { it }
    }
    for it in items.iter_mut().filter(|it| it.definition()) {
        push_trails(it.held());
        if let Some(t) = it.trail.take() {
            let to = last(it);
            if to.trail.is_none() { to.trail = Some(t) } else { it.trail = Some(t) }
        }
    }
}

// ---------------------------------------------------------------- from the tree to the program

/// The items of a list, where each ends, and the classes the grammar nested in this class's members: siblings in the program.
#[derive(Default)]
struct List {
    items: Vec<Item>,
    ends: Vec<u32>,
    nested: Vec<Item>,
}

impl List {
    fn add(&mut self, s: S, end: u32) {
        self.push(item(s), end);
    }

    fn push(&mut self, it: Item, end: u32) {
        self.items.push(it);
        self.ends.push(end);
    }
}

/// the items a piece of text was read as, how many statements they stand for, and where those end
struct Reread {
    items: Vec<Item>,
    count: usize,
    end: u32,
}

struct Reader<'s> {
    src: &'s [u8],
    /// where each line ends
    ends: Vec<u32>,
    /// the comments met inside the statement being read
    inner: Vec<Item>,
}

impl<'s> Reader<'s> {
    fn new(src: &'s [u8]) -> Self {
        let ends = src.iter().enumerate().filter(|x| *x.1 == b'\n').map(|x| x.0 as u32).collect();
        Reader { src, ends, inner: vec![] }
    }

    fn line(&self, at: u32) -> usize {
        self.ends.partition_point(|&e| e < at)
    }

    /// the line a node that ends at `end` ends on
    fn last_line(&self, end: u32) -> usize {
        self.line(end.saturating_sub(1))
    }

    fn text(&self, n: &Cut) -> &'s [u8] {
        let e = (n.end.max(n.start) as usize).min(self.src.len());
        &self.src[(n.start as usize).min(e)..e]
    }

    fn leaf(&self, n: &Cut) -> Res<Text> {
        if n.kids.is_empty() { Ok(self.text(n).to_vec()) } else { shape() }
    }

    fn comment(&self, n: &Cut) -> Item {
        let t = self.text(n);
        // a comment of one line ends where the line does, and the carriage return is the line's
        let lines = t.starts_with(b"/") && t.get(1) != Some(&b'/');
        item(S::Comment(t.strip_suffix(b"\r").filter(|_| !lines).unwrap_or(t).to_vec()))
    }

    fn file(&mut self, root: Cut) -> Res<Vec<Item>> {
        let items = self.list(root.kids, false)?.items;
        let mut items = pop_comments(settle(items));
        push_trails(&mut items);
        Ok(items)
    }

    // ---- a list of statements, definitions and comments

    /// What runs with a definition is moved into it before anything is read: a statement after a function is the function's, up to the next
    /// definition, and a function or a statement after a class is the class's.
    fn absorb(&self, kids: Vec<Cut>) -> Vec<Cut> {
        let mut out = Vec::with_capacity(kids.len());
        let mut rest = self.fold_functions(kids).into_iter().peekable();
        while let Some(mut k) = rest.next() {
            if !is_definition(k.kind) {
                out.push(k);
                continue;
            }
            let stops = |x: K| match k.kind {
                K::FunctionDefinition => is_definition(x) || x == K::PrivateSection,
                K::ClassDefinition => matches!(x, K::ClassDefinition | K::PackageDefinition),
                _ => x == K::PackageDefinition,
            };
            let mut chunk = vec![];
            while let Some(x) = rest.next_if(|x| !stops(x.kind)) {
                chunk.push(x);
            }
            let comments = chunk.split_off(chunk.iter().rposition(|x| !x.is(K::Comment)).map_or(0, |i| i + 1));
            if let Some(last) = chunk.last() {
                k.end = k.end.max(last.end);
            }
            k.kids.extend(chunk);
            if !k.is(K::FunctionDefinition) {
                k.kids = self.absorb(k.kids);
            }
            out.push(k);
            out.extend(comments);
        }
        out
    }

    /// `return func t { ... }`, one parameter and no parentheses, at the head of a function's own statements: the grammar reads a bare `return` and,
    /// on its row, a definition named `t`. It is a function written in place, folded back into the `return`, and what the grammar hung after its
    /// closing brace stays where the `return` is.
    fn fold_functions(&self, kids: Vec<Cut>) -> Vec<Cut> {
        let mut out = Vec::with_capacity(kids.len());
        let mut kids = kids.into_iter().peekable();
        while let Some(mut cur) = kids.next() {
            let Some(close) = kids.peek().and_then(|n| self.folds(&cur, n)) else {
                out.push(cur);
                continue;
            };
            let mut next = kids.next().expect("the one just seen");
            let rest = next.kids.split_off(close + 1);
            let end = next.kids[close].end;
            let name = next.kids[1].take();
            next.kids[1] = Cut { kind: K::ParamList, start: name.start, end: name.end, kids: vec![name] };
            let written = Cut { kind: K::AnonymousFunction, start: next.start, end, kids: next.kids };
            let alone = cur.is(K::ReturnStatement);
            let ret = if alone { &mut cur } else { cur.kids.last_mut().expect("the function's last statement") };
            ret.kids.push(written);
            ret.end = ret.end.max(end);
            if alone {
                out.push(cur);
                out.extend(rest);
            } else {
                cur.kids.extend(rest);
                cur.end = cur.end.max(next.end);
                out.push(cur);
            }
        }
        out
    }

    /// whether `next` is a function written in place that a bare `return` gives, the last thing `cur` holds; and which child closes it
    fn folds(&self, cur: &Cut, next: &Cut) -> Option<usize> {
        let ret = if cur.is(K::FunctionDefinition) { cur.kids.last()? } else { cur };
        if !ret.is(K::ReturnStatement) || !all_bare(&ret.kids) || !next.is(K::FunctionDefinition) || next.kids.len() < 3 {
            return None;
        }
        let name = &next.kids[1];
        let after = self.src[name.end as usize..].iter().find(|b| !matches!(b, b' ' | b'\t'));
        if !name.is(K::Identifier) || after != Some(&b'{') || self.line(next.start) != self.last_line(ret.end) {
            return None;
        }
        next.kids.iter().rposition(|k| k.is(K::RBrace))
    }

    fn list(&mut self, kids: Vec<Cut>, class: bool) -> Res<List> {
        let mut kids = self.absorb(kids);
        let mut c = List::default();
        let mut i = 0;
        while i < kids.len() {
            let kind = kids[i].kind;
            if matches!(kind, K::ReturnStatement | K::ExpressionStatement | K::SeeStatement)
                && !self.is_word(&kids[i], &["private", "end", "endfunc"])
                && let Some(r) = self.reread(&kids[i..])?
            {
                i += r.count;
                r.items.into_iter().for_each(|it| c.push(it, r.end));
                continue;
            }
            let k = kids[i].take();
            i += 1;
            let end = k.end;
            match kind {
                // after a nested class: between it and the next, so beside them
                K::Comment if class && !c.nested.is_empty() => c.nested.push(Item { pos: k.start, ..self.comment(&k) }),
                K::Comment => self.comment_into(&mut c, &k),
                K::ClassDefinition => {
                    let classes = self.class(k)?;
                    if class { c.nested.extend(classes) } else { classes.into_iter().for_each(|it| c.push(it, end)) }
                }
                K::PrivateSection if class => {
                    c.add(S::Private, k.start + 7);
                    let sub = self.list(k.kids.into_iter().skip(1).collect(), true)?;
                    c.items.extend(sub.items);
                    c.ends.extend(sub.ends);
                    c.nested.extend(sub.nested);
                }
                K::PackageDefinition => self.package(k)?.into_iter().for_each(|it| c.push(it, end)),
                K::FunctionDefinition => c.add(self.function(k)?, end),
                _ if self.is_word(&k, &["private"]) => c.add(S::Private, end),
                // a closer the parser read as a name: after a function it closes nothing
                _ if self.is_word(&k, &["end", "endfunc"]) => {}
                _ if is_statement(kind) => self.statements(k)?.into_iter().for_each(|it| c.push(it, end)),
                K::ScannerCommand => c.add(S::Scanner(self.text(&k).to_vec()), end),
                // a sign between statements, or a word that ends a block
                _ => {}
            }
        }
        c.nested.in_order(|it| it.pos);
        Ok(c)
    }

    /// whether a statement is one of these words alone
    fn is_word(&self, k: &Cut, words: &[&str]) -> bool {
        k.sole_name().is_some_and(|id| words.iter().any(|w| self.text(id).eq_ignore_ascii_case(w.as_bytes())))
    }

    /// A comment on the line where the item before it ends trails that item; any other is an item where it stands.
    fn comment_into(&mut self, c: &mut List, k: &Cut) {
        let it = self.comment(k);
        if let (Some(before), Some(&end)) = (c.items.last_mut(), c.ends.last())
            && !before.comment()
            && before.trail.is_none()
            && self.line(k.start) == self.last_line(end)
        {
            let S::Comment(t) = it.s else { return };
            before.trail = Some(t);
            return;
        }
        c.push(it, k.end);
    }

    // ---- a statement the grammar cuts where the program does not end, or does not cut where it does

    /// A line is read to its end: `return E1 + E2` is one expression, and a line that begins with `+` or `-` after a finished term is a statement of
    /// its own. The grammar does neither reliably, so the text of the statement, and of every tail on its row that was cut off it, is read again
    /// alone, in a function, where the grammar keeps it whole. None when the tree already says what the program does.
    fn reread(&mut self, kids: &[Cut]) -> Res<Option<Reread>> {
        let st = &kids[0];
        let bare = st.is(K::ReturnStatement) && all_bare(&st.kids);
        let mut n = 1;
        // a line that ends in `.` is not finished, so the next statement goes on with the chain that was cut at the dot
        while let Some(k) = kids.get(n).filter(|k| matches!(k.kind, K::ExpressionStatement | K::SeeStatement)) {
            let end = kids[n - 1].end;
            let dot = end >= 1 && self.src.get(end as usize - 1) == Some(&b'.');
            let same_row = self.line(k.start) == self.last_line(end);
            if !dot && !(same_row && (is_split_tail(k) || (n == 1 && bare))) {
                break;
            }
            n += 1;
        }
        let (from, to) = (st.start as usize, kids[n - 1].end as usize);
        if planted("fmtreread") || from > to || to > self.src.len() {
            return Ok(None);
        }
        let mut text = self.src[from..to].to_vec();
        let mut comments = vec![];
        if n > 1 || text.contains(&b'\n') {
            let mut stack: Vec<&Cut> = kids[..n].iter().collect();
            while let Some(k) = stack.pop() {
                if k.is(K::Comment) { comments.push(k) } else { stack.extend(&k.kids) }
            }
            comments.in_order(|k| k.start);
        }
        for k in comments.iter().filter(|k| k.start as usize >= from) {
            let end = (k.end as usize - from).min(text.len());
            text[k.start as usize - from..end].iter_mut().filter(|b| !matches!(b, b'\r' | b'\n')).for_each(|b| *b = b' ');
        }
        // where a line begins with a sign after a line that finished a term
        let mut starts = vec![0];
        let mut line = 0;
        for at in (0..text.len()).filter(|&i| text[i] == b'\n') {
            let finished = trim_end(&text[line..at]).last().is_some_and(|&b| ends_term(b));
            let next = at + 1 + text[at + 1..].iter().take_while(|b| matches!(b, b' ' | b'\t' | b'\r')).count();
            if finished && matches!(text.get(next), Some(b'+' | b'-')) {
                starts.push(next);
            }
            line = at + 1;
        }
        if n == 1 && starts.len() == 1 && comments.is_empty() {
            return Ok(None);
        }
        starts.push(text.len());
        let mut items = vec![];
        for s in starts.windows(2) {
            let piece = trim(&text[s[0]..s[1]], BLANKS);
            if !piece.is_empty() {
                let Some(got) = piece_of(piece)? else { return Ok(None) };
                items.extend(got);
            }
        }
        items.extend(comments.iter().map(|k| self.comment(k)));
        Ok(Some(Reread { items, count: n, end: to as u32 }))
    }

    // ---- definitions

    fn dotted(&self, n: &Cut) -> Dotted {
        n.kids.iter().filter(|k| k.is(K::Identifier)).map(|k| self.text(k).to_vec()).collect()
    }

    /// a package, and the packages the grammar nested in it
    fn package(&mut self, mut n: Cut) -> Res<Vec<Item>> {
        let name = self.dotted(n.kid(1)?);
        let items = self.list(n.kids.split_off(2), false)?.items;
        let (nested, own): (Vec<_>, Vec<_>) = items.into_iter().partition(|it| matches!(it.s, S::Package(..)));
        Ok(std::iter::once(item(S::Package(name, settle(own)))).chain(nested).collect())
    }

    /// a class, and the classes the grammar nested in it
    fn class(&mut self, mut n: Cut) -> Res<Vec<Item>> {
        let name = self.leaf(n.kid(1)?)?;
        let mut rest = n.kids.split_off(2).into_iter().peekable();
        let parent = match rest.next_if(|k| k.is(K::ClassParent)) {
            Some(p) => Some(self.dotted(p.kids.last().map_or_else(shape, Ok)?)),
            None => None,
        };
        let c = self.list(rest.collect(), true)?;
        let own = Item { s: S::Class { name, parent, items: settle(c.items) }, pos: n.start, trail: None };
        Ok(std::iter::once(own).chain(c.nested).collect())
    }

    fn function(&mut self, mut n: Cut) -> Res<S> {
        let name = self.leaf(n.kid(1)?)?;
        let mut rest = n.kids.split_off(2).into_iter().peekable();
        let params = match rest.next_if(|k| k.is(K::ParamList)) {
            Some(p) => self.params(&p)?,
            None => vec![],
        };
        Ok(S::Func(name, params, self.body(rest)?))
    }

    fn params(&self, n: &Cut) -> Res<Vec<Param>> {
        let mut out = vec![];
        for k in &n.kids {
            match k.kind {
                K::Identifier => out.push(Param { ty: None, name: self.leaf(k)? }),
                K::TypedParameter => out.push(Param { ty: Some(self.leaf(k.kid(0)?)?), name: self.leaf(k.kid(1)?)? }),
                _ => {}
            }
        }
        Ok(out)
    }

    // ---- statements

    fn body(&mut self, kids: impl Iterator<Item = Cut>) -> Res<Vec<Item>> {
        Ok(self.list(kids.collect(), false)?.items)
    }

    /// a statement and, after it, the comments that stood inside it
    fn statements(&mut self, n: Cut) -> Res<Vec<Item>> {
        let outer = std::mem::take(&mut self.inner);
        let mut out = self.statement(n)?;
        out.extend(std::mem::replace(&mut self.inner, outer));
        Ok(out)
    }

    fn statement(&mut self, n: Cut) -> Res<Vec<Item>> {
        let (kind, start) = (n.kind, n.start);
        if kind == K::ReturnStatement {
            return self.give_back(n);
        }
        let mut kids = n.kids.into_iter().peekable();
        if kind == K::ExpressionStatement {
            return Ok(vec![item(S::Expr(self.statement_expression(&mut kids)?))]);
        }
        let word = kids.next().map(|k| k.kind);
        let value = |r: &mut Self, kids: &mut Kids| if kids.peek().is_some() { r.next(kids).map(Some) } else { Ok(None) };
        Ok(vec![item(match kind {
            // `?` ends the line, `see` and `put` do not
            K::SeeStatement if word == Some(K::Question) => S::Say(self.next(&mut kids)?),
            K::SeeStatement => S::See(self.next(&mut kids)?),
            K::GiveStatement => S::Give(self.next(&mut kids)?),
            K::ExitStatement => S::Exit(value(self, &mut kids)?),
            K::LoopStatement => S::Loop(value(self, &mut kids)?),
            K::ByeStatement => S::Bye,
            K::LoadStatement => {
                let mode = kids.next_if(|k| matches!(k.kind, K::Package | K::Again)).map(|k| k.kind);
                S::Load(mode, self.text(&kids.next().map_or_else(shape, Ok)?).to_vec())
            }
            K::ImportStatement => S::Import(self.dotted(&kids.next().map_or_else(shape, Ok)?)),
            K::IfStatement => {
                let cond = self.next(&mut kids)?;
                let (head, clauses) = sections(kids, K::ElseifClause, K::ElseClause);
                let (mut elifs, mut other) = (vec![], None);
                for (kind, mut kids) in clauses {
                    kids.next();
                    if kind == K::ElseifClause { elifs.push((self.next(&mut kids)?, self.body(kids)?)) } else { other = Some(self.body(kids)?) }
                }
                S::If { cond, then: self.body(head.into_iter())?, elifs, other }
            }
            K::WhileStatement => S::While(self.next(&mut kids)?, self.body(kids)?),
            K::ForStatement => {
                let name = self.leaf(&kids.next().map_or_else(shape, Ok)?)?;
                let counted = kids.next().map_or_else(shape, Ok)?.is(K::Assign);
                let first = self.next(&mut kids)?;
                let last = if counted {
                    kids.next(); // the `to`
                    Some(self.next(&mut kids)?)
                } else {
                    None
                };
                let step = if kids.next_if(|k| k.is(K::Step)).is_some() { Some(self.next(&mut kids)?) } else { None };
                S::For { name, first, last, step, items: self.body(kids)? }
            }
            K::DoAgainStatement => {
                let mut own: Vec<Cut> = kids.collect();
                let again = own.iter().rposition(|k| k.is(K::Again)).map_or_else(shape, Ok)?;
                let cond = self.next(&mut own.split_off(again + 1).into_iter().peekable())?;
                own.pop();
                S::DoAgain(self.body(own.into_iter())?, cond)
            }
            K::SwitchStatement => {
                let subject = self.next(&mut kids)?;
                let (_, clauses) = sections(kids, K::CaseClause, K::OtherClause);
                let (mut cases, mut other) = (vec![], None);
                for (kind, mut kids) in clauses {
                    kids.next();
                    if kind == K::CaseClause {
                        let values = kids.next().map_or_else(shape, Ok)?;
                        cases.push((self.expressions(values.kids)?, self.body(kids)?));
                    } else {
                        other = Some(self.body(kids)?);
                    }
                }
                S::Switch { subject, cases, other }
            }
            K::TryStatement => return self.attempt(kids, start),
            _ => return Err("Unsupported".into()),
        })])
    }

    /// `try`, or the block a `within` or a `using` opens: the lift reads it as a `try` whose word and header stand on its line and whose `finally` is
    /// empty, and it is printed as the block it was.
    fn attempt(&mut self, kids: Kids, start: u32) -> Res<Vec<Item>> {
        let (mut head, clauses) = sections(kids, K::CatchClause, K::FinallyClause);
        let row = self.line(start);
        if let [word, header, ..] = &head[..]
            && [word, header].iter().all(|k| k.is(K::ExpressionStatement) && self.line(k.start) == row)
        {
            let word = if self.is_word(word, &["within"]) { "within" } else { "using" };
            if self.is_word(&head[0], &[word]) {
                let mut rest = head.split_off(1).into_iter();
                let header = rest.next().map_or(vec![], |h| h.kids);
                let header = self.statement_expression(&mut header.into_iter().peekable())?;
                return Ok(vec![item(S::Block(word, header, self.body(rest)?))]);
            }
        }
        let (mut catch, mut finally) = (None, None);
        for (kind, mut kids) in clauses {
            let word = kids.next().map_or(0, |k| k.start);
            if kind == K::FinallyClause {
                finally = Some(self.body(kids)?);
                continue;
            }
            let mut name = None;
            if kids.next_if(|k| k.is(K::LParen)).is_some() {
                name = Some(self.leaf(&kids.next().map_or_else(shape, Ok)?)?);
                kids.next();
            } else if let Some(k) = kids.next_if(|k| k.sole_name().is_some() && self.line(k.start) == self.line(word)) {
                // `catch e`, its name on its own line, binds the error
                name = Some(self.leaf(&k.kids[0])?);
            }
            catch = Some((name, self.body(kids)?));
        }
        Ok(vec![item(S::Try { items: self.body(head.into_iter())?, catch, finally })])
    }

    /// A `return`. One that ends its line is bare, and what the grammar hangs on it from the next row is a statement of its own.
    fn give_back(&mut self, n: Cut) -> Res<Vec<Item>> {
        let amp = n.kids.iter().any(|k| k.is(K::Amp));
        let word_ends = n.kid(0)?.end;
        let mut rest: Kids = n.kids.into_iter().skip(1).filter(|k| !k.is(K::Amp)).collect::<Vec<_>>().into_iter().peekable();
        let mut comments = vec![];
        while let Some(k) = rest.next_if(|k| k.is(K::Comment)) {
            comments.push(k);
        }
        let Some(first) = rest.next() else {
            return if comments.is_empty() { Ok(vec![item(S::Return { amp, value: None })]) } else { shape() };
        };
        let dead = self.line(first.start) > self.last_line(word_ends) && !planted("fmtreturn");
        if dead {
            comments.extend(rest.filter(|k| k.is(K::Comment)));
        }
        let comments: Vec<_> = comments.iter().map(|k| self.comment(k)).collect();
        self.inner.extend(comments);
        if !dead {
            return Ok(vec![item(S::Return { amp, value: Some(self.expression(first)?) })]);
        }
        let mut out = vec![item(S::Return { amp, value: None })];
        match snippet(self.text(&first))? {
            Some(items) => out.extend(items),
            None => out.push(item(S::Expr(self.expression(first)?))),
        }
        Ok(out)
    }

    /// The grammar reads a statement that begins with a `+` or a `-` of one operand as that sign over the whole rest, when the rest holds one of two
    /// operands: `-a * b - c` as -((a * b) - c). The program binds the first sign tightest: it goes down to the leftmost operand.
    fn statement_expression(&mut self, kids: &mut Kids) -> Res<E> {
        Ok(match self.next(kids)? {
            E::Un(op @ (K::Plus | K::Minus), mut chain) if matches!(*chain, E::Bin(..)) && !planted("fmtunary") => {
                let mut left = &mut *chain;
                while let E::Bin(l, ..) = left {
                    left = l;
                }
                let first = std::mem::replace(left, E::Null);
                *left = E::Un(op, Box::new(first));
                *chain
            }
            e => e,
        })
    }

    // ---- expressions

    /// the expression that comes next; the comments before it are the statement's
    fn next(&mut self, kids: &mut Kids) -> Res<E> {
        while let Some(k) = kids.next_if(|k| k.is(K::Comment)) {
            let it = self.comment(&k);
            self.inner.push(it);
        }
        kids.next().map_or_else(shape, |k| self.expression(k))
    }

    fn boxed(&mut self, kids: &mut Kids) -> Res<Box<E>> {
        self.next(kids).map(Box::new)
    }

    /// each child that is an expression; the comments are the statement's, and `skip` are the signs between
    fn expressions(&mut self, kids: Vec<Cut>) -> Res<Vec<E>> {
        let mut out = vec![];
        for k in kids {
            match k.kind {
                K::Comment => {
                    let it = self.comment(&k);
                    self.inner.push(it);
                }
                K::Comma | K::LParen | K::RParen | K::LBracket | K::RBracket => {}
                _ => out.push(self.expression(k)?),
            }
        }
        Ok(out)
    }

    fn expression(&mut self, n: Cut) -> Res<E> {
        let text = self.text(&n);
        let kind = n.kind;
        let leaf = n.kids.is_empty();
        let mut kids = n.kids.into_iter().peekable();
        Ok(match kind {
            K::Identifier | K::Number if !leaf => return shape(),
            K::Identifier | K::Number | K::String | K::Symbol => E::Text(text.to_vec()),
            K::SelfWord if trim(text, BLANKS).eq_ignore_ascii_case(b"self") => E::SelfObject,
            K::SelfWord => E::This,
            K::Super => E::Super,
            K::Boolean => E::Bool(text.eq_ignore_ascii_case(b"true")),
            K::Null => E::Null,
            K::QualifiedIdentifier => {
                let names: Dotted = kids.filter(|k| k.is(K::Identifier)).map(|k| self.text(&k).to_vec()).collect();
                E::Text(names.join(&b'.'))
            }
            K::ParenthesizedExpression => E::Paren(self.expressions(kids.collect())?.pop().map(Box::new)),
            K::AssignmentExpression | K::BinaryExpression => {
                let l = self.next(&mut kids)?;
                let op = kids.next().map_or_else(shape, Ok)?.kind;
                let r = self.next(&mut kids)?;
                if kind == K::BinaryExpression { lift_not(op, l, r) } else { E::Assign(Box::new(l), op, Box::new(r)) }
            }
            K::UnaryExpression => {
                let op = kids.next().map_or_else(shape, Ok)?.kind;
                // `!` and `not` are one operator, and print one way
                E::Un(if op == K::Bang { K::Not } else { op }, self.boxed(&mut kids)?)
            }
            K::PostfixExpression => {
                let e = self.boxed(&mut kids)?;
                E::Post(e, kids.next().map_or_else(shape, Ok)?.kind)
            }
            K::CallExpression => {
                let callee = self.boxed(&mut kids)?;
                let mut args = vec![];
                for k in kids {
                    match k.kind {
                        K::Arguments => args = self.expressions(k.kids)?,
                        K::Comment => {
                            let it = self.comment(&k);
                            self.inner.push(it);
                        }
                        _ => {}
                    }
                }
                E::Call(callee, args)
            }
            K::CallKeywordExpression => {
                let k = kids.nth(1).map_or_else(shape, Ok)?;
                if k.is(K::BraceBlock) { E::CallBlock(self.body(k.kids.into_iter())?) } else { E::CallWord(Box::new(self.expression(k)?)) }
            }
            K::MemberExpression => {
                let object = self.boxed(&mut kids)?;
                kids.next(); // the dot
                E::Member(object, self.boxed(&mut kids)?)
            }
            K::SubscriptExpression => E::Index(self.boxed(&mut kids)?, self.boxed(&mut kids)?),
            K::BraceExpression => {
                let object = self.next(&mut kids)?;
                let items = self.body(kids)?;
                match object {
                    // `o = F(x) { ... }`: the brace is the value's, and the parser may hang it on the whole assignment. The two do the same, and this one
                    // also prints as a statement of its own
                    E::Assign(l, K::Assign, r) => E::Assign(l, K::Assign, Box::new(E::Brace(r, items))),
                    object => E::Brace(Box::new(object), items),
                }
            }
            K::NewExpression | K::NewWithParens => {
                let mut all: Vec<Cut> = kids.collect();
                let from = all.iter().any(|k| k.is(K::From));
                let at = all.iter().position(|k| k.is(K::QualifiedIdentifier)).map_or_else(shape, Ok)?;
                let after = all.split_off(at + 1);
                let name = self.dotted(&all[at]);
                let (mut args, mut items) = (None, None);
                match after.first().map(|k| k.kind) {
                    Some(K::LParen) => {
                        args = Some(vec![]);
                        for k in after.into_iter().filter(|k| k.is(K::Arguments)) {
                            args = Some(self.expressions(k.kids)?);
                        }
                    }
                    Some(K::LBrace) => items = Some(self.body(after.into_iter())?),
                    _ => {}
                }
                E::New { from, name, args, items }
            }
            K::AnonymousFunction => {
                let (lists, rest): (Vec<_>, Vec<_>) = kids.partition(|k| k.is(K::ParamList));
                let params = lists.last().map_or(Ok(vec![]), |p| self.params(p))?;
                E::Lambda(params, self.body(rest.into_iter())?)
            }
            K::ListLiteral => E::List(self.expressions(kids.collect())?),
            K::HashPair => {
                let key = self.boxed(&mut kids)?;
                kids.next(); // the `=`
                E::Pair(key, self.boxed(&mut kids)?)
            }
            k => return Err(format!("Unsupported: {}", k.name())),
        })
    }
}

/// A clause's kind and its children. A comment after a clause's last statement stands beside the clause in the tree, and belongs to it.
type Clause = (K, Kids);

/// a statement's children before its first clause, and its clauses
fn sections(kids: Kids, one: K, other: K) -> (Vec<Cut>, Vec<Clause>) {
    let mut head = vec![];
    let mut clauses: Vec<(K, Vec<Cut>)> = vec![];
    for k in kids {
        if k.is(one) || k.is(other) {
            clauses.push((k.kind, k.kids));
        } else {
            clauses.last_mut().map_or(&mut head, |c| &mut c.1).push(k);
        }
    }
    (head, clauses.into_iter().map(|(k, kids)| (k, kids.into_iter().peekable())).collect())
}

fn trim_end(t: &[u8]) -> &[u8] {
    &t[..t.iter().rposition(|b| !matches!(b, b' ' | b'\t' | b'\r')).map_or(0, |i| i + 1)]
}

/// whether a term may end with this byte: a letter or a digit, those of Latin-1 with them, a quote, a bracket that closes
fn ends_term(b: u8) -> bool {
    b.is_ascii_alphanumeric()
        || b"_\"'`)]}".contains(&b)
        || matches!(b, 0xaa | 0xb2 | 0xb3 | 0xb5 | 0xb9 | 0xba | 0xbc..=0xbe | 0xc0..=0xd6 | 0xd8..=0xf6 | 0xf8..=0xff)
}

/// the keyword a statement leads with when what it takes is one expression: the statements the grammar cuts at a `+`
fn leading_keyword(piece: &[u8]) -> Option<usize> {
    if piece.first() == Some(&b'?') {
        return Some(1);
    }
    let leads = |w: &&str| piece.len() > w.len() && piece[..w.len()].eq_ignore_ascii_case(w.as_bytes()) && matches!(piece[w.len()], b' ' | b'\t');
    ["return", "see", "give"].iter().find(|w| leads(w)).map(|w| w.len())
}

/// the text of one statement, alone
fn piece_of(piece: &[u8]) -> Res<Option<Vec<Item>>> {
    if let Some(got) = snippet(piece)? {
        return Ok(Some(got));
    }
    if let Some(kw) = leading_keyword(piece) {
        let rest = trim(&piece[kw..], BLANKS);
        if rest.is_empty() {
            return Ok(None);
        }
        let Some(mut got) = snippet(&[&piece[..kw], b" (", rest, b")"].concat())? else { return Ok(None) };
        let [Item { s: S::Return { value: Some(e), .. } | S::Say(e) | S::See(e) | S::Give(e), .. }] = &mut got[..] else {
            return Ok(Some(got).filter(|g| matches!(&g[..], [Item { s: S::Return { .. }, .. }])));
        };
        if let E::Paren(inner) = e {
            let Some(inner) = inner.take() else { return Ok(None) };
            *e = *inner;
        }
        return Ok(Some(got));
    }
    let got = snippet(&[b"(", piece, b")"].concat())?;
    Ok(got.and_then(|mut got| match (got.pop(), got.is_empty()) {
        (Some(Item { s: S::Expr(E::Paren(Some(e))), .. }), true) if matches!(*e, E::Call(..)) => Some(vec![item(S::Expr(*e))]),
        _ => None,
    }))
}

fn snippet(piece: &[u8]) -> Res<Option<Vec<Item>>> {
    let text = [b"func __reread()\n", piece, b"\n"].concat();
    let Some(tree) = lift::parse(&text, &mut lift::Counts::default()).filter(|t| !t.root().has_error()) else { return Ok(None) };
    let mut found = vec![];
    for top in cut(tree.root(), 0)?.kids {
        if top.is(K::FunctionDefinition) {
            found.extend(top.kids.into_iter().skip(2).filter(|k| is_statement(k.kind)));
        } else if is_statement(top.kind) {
            found.push(top);
        }
    }
    // the bytes of the piece itself: the parse lowers the keywords, and keeps every length
    let mut sub = Reader::new(&text);
    let want = text.len() as u32 - 1;
    let whole = found.first().is_some_and(|s| s.end == want);
    let cut_off = matches!(&found[..], [r, s] if r.is(K::ReturnStatement) && all_bare(&r.kids) && s.is(K::ExpressionStatement) && s.end == want);
    if !whole && !cut_off {
        return Ok(None);
    }
    let mut found = found.into_iter();
    let first = found.next().map_or_else(shape, Ok)?;
    let first_line = sub.last_line(first.end);
    let mut out = sub.statements(first)?;
    if whole {
        return Ok(Some(out));
    }
    let stray = found.next().map_or_else(shape, Ok)?;
    let same_row = sub.line(stray.start) == first_line;
    let mut stray = sub.statements(stray)?.into_iter();
    if same_row {
        let (Some(Item { s: S::Return { value, .. }, .. }), Some(Item { s: S::Expr(e), .. })) = (out.first_mut(), stray.next()) else { return shape() };
        *value = Some(match e {
            // what a return gives is a value: its `=` compares
            E::Assign(l, K::Assign, r) => lift_not(K::Assign, *l, *r),
            e => e,
        });
    }
    out.extend(stray);
    Ok(Some(out))
}

/// Two operands, with a `not` on their left read as the program reads it: over everything as tight as `=` or tighter, and under `and` and `or`. The
/// grammar binds it to its first operand alone. A `not` in parentheses stays an operand.
fn lift_not(op: K, l: E, r: E) -> E {
    match l {
        E::Un(K::Not, e) if tightness(op) > NOT && !planted("fmtnot") => E::Un(K::Not, Box::new(lift_not(op, *e, r))),
        l => E::Bin(Box::new(l), op, Box::new(r)),
    }
}

// ---------------------------------------------------------------- the printer

/// between `and` and `=`: what it takes stands in parentheses only when it is looser than a comparison
const NOT: u8 = 4;
const UNARY: u8 = 14;
const POSTFIX: u8 = 15;

fn tightness(op: K) -> u8 {
    use K::*;
    match op {
        Or | PipePipe => 2,
        And | AmpAmp => 3,
        Assign | NotEq => 5,
        Lt | Gt | Le | Ge => 6,
        Pipe | Caret => 7,
        Amp => 9,
        Shl | Shr => 10,
        Star | Slash | Percent | Pow | Pow2 => 12,
        Colon => 13,
        _ => 11,
    }
}

impl E {
    fn tightness(&self) -> u8 {
        match self {
            E::Bin(_, op, _) => tightness(*op),
            E::Assign(..) => 1,
            E::Un(K::Not, _) => NOT,
            E::Un(..) => UNARY,
            E::Post(..) | E::Call(..) | E::Member(..) | E::Index(..) | E::Brace(..) | E::CallWord(_) | E::CallBlock(_) => POSTFIX,
            _ => 99,
        }
    }
}

/// Every line is written as a line's end and then its text, so the last line written is still open: a comment that trails is put where it ends.
struct Printer {
    out: Vec<u8>,
}

impl Printer {
    fn w(&mut self, s: impl AsRef<[u8]>) {
        self.out.extend(s.as_ref());
    }

    fn line(&mut self, d: usize, s: &str) {
        self.out.push(b'\n');
        self.out.resize(self.out.len() + d, b'\t');
        self.w(s);
    }

    fn between<T>(&mut self, xs: &[T], sep: &str, mut one: impl FnMut(&mut Self, &T)) {
        for (i, x) in xs.iter().enumerate() {
            if i > 0 {
                self.w(sep);
            }
            one(self, x);
        }
    }

    fn values(&mut self, open: &str, xs: &[E], close: &str, d: usize) {
        self.w(open);
        self.between(xs, ", ", |p, x| p.e(x, d));
        self.w(close);
    }

    fn dotted(&mut self, names: &Dotted) {
        self.between(names, ".", |p, x| p.w(x));
    }

    fn params(&mut self, ps: &[Param]) {
        self.w("(");
        self.between(ps, ", ", |p, x| {
            if let Some(t) = &x.ty {
                p.w(t);
                p.w(" ");
            }
            p.w(&x.name);
        });
        self.w(")");
    }

    /// An operand, in parentheses when without them the text would read as another program. Operators of two operands join from the left.
    fn operand(&mut self, n: &E, holder: u8, right: bool, d: usize) {
        let p = n.tightness();
        let wrap = (p < holder || (p == holder && right && matches!(n, E::Bin(..)))) && !planted("fmtparens");
        if wrap {
            self.w("(");
        }
        self.e(n, d);
        if wrap {
            self.w(")");
        }
    }

    fn e(&mut self, n: &E, d: usize) {
        match n {
            E::Text(t) => self.w(t),
            E::SelfObject => self.w("self"),
            E::This => self.w("This"),
            E::Super => self.w("super"),
            E::Null => self.w("NULL"),
            E::Bool(b) => self.w(if *b { "true" } else { "false" }),
            E::Paren(e) => {
                self.w("(");
                if let Some(e) = e {
                    self.e(e, d);
                }
                self.w(")");
            }
            E::Assign(l, op, r) => {
                self.e(l, d);
                self.w([" ", op.name(), " "].concat());
                self.e(r, d);
            }
            E::Bin(l, op, r) => {
                let p = tightness(*op);
                self.operand(l, p, false, d);
                self.w(if *op == K::Colon { ":".into() } else { [" ", op.name(), " "].concat() });
                self.operand(r, p, true, d);
            }
            E::Un(K::Not, e) => {
                self.w("not ");
                self.operand(e, NOT + 1, false, d);
            }
            E::Un(op, e) => {
                self.w(op.name());
                let at = self.out.len();
                self.operand(e, UNARY, false, d);
                // `- -x` is two signs, and `--x` is one
                if matches!(op, K::Plus | K::Minus) && self.out.get(at) == op.name().as_bytes().first() {
                    self.out.insert(at, b' ');
                }
            }
            E::Post(e, op) => {
                self.operand(e, POSTFIX, false, d);
                self.w(op.name());
            }
            E::Call(callee, args) => {
                self.operand(callee, POSTFIX, false, d);
                self.values("(", args, ")", d);
            }
            E::CallWord(e) => {
                self.w("call ");
                self.e(e, d);
            }
            E::CallBlock(items) => {
                self.w("call ");
                self.block(items, d);
            }
            E::Member(object, member) => {
                self.operand(object, POSTFIX, false, d);
                self.w(".");
                self.e(member, d);
            }
            E::Index(object, index) => {
                self.operand(object, POSTFIX, false, d);
                self.w("[");
                self.e(index, d);
                self.w("]");
            }
            E::Brace(object, items) => {
                self.operand(object, POSTFIX, false, d);
                self.w(" ");
                self.block(items, d);
            }
            E::New { from, name, args, items } => {
                self.w(if *from { "new from " } else { "new " });
                self.dotted(name);
                if let Some(args) = args {
                    self.values("(", args, ")", d);
                } else if let Some(items) = items {
                    self.w(" ");
                    self.block(items, d);
                }
            }
            E::Lambda(params, items) => {
                self.w("func");
                self.params(params);
                self.w(" ");
                self.block(items, d);
            }
            E::List(items) => self.values("[", items, "]", d),
            E::Pair(key, value) => {
                self.e(key, d);
                self.w(" = ");
                self.e(value, d);
            }
        }
    }

    /// `{ ... }`, its statements one level in
    fn block(&mut self, items: &[Item], d: usize) {
        self.w("{");
        self.items(items, d + 1);
        self.line(d, "}");
    }

    /// Items, each on its line. A definition is set apart by an empty line, its comments with it; nothing closes one, and nothing is written there.
    fn items(&mut self, items: &[Item], d: usize) {
        let mut apart = vec![false; items.len() + 1];
        for (i, _) in items.iter().enumerate().filter(|x| x.1.definition()) {
            let head = items[..i].iter().rposition(|x| !x.comment()).map_or(0, |x| x + 1);
            apart[head] |= head > 0;
            apart[i + 1] = true;
        }
        for (it, apart) in items.iter().zip(apart) {
            if apart {
                self.w("\n");
            }
            self.statement(&it.s, d);
            if let Some(t) = &it.trail {
                self.w("  ");
                self.w(t);
            }
        }
    }

    /// a line, and the items one level in under it
    fn under(&mut self, d: usize, word: &str, items: &[Item]) {
        self.line(d, word);
        self.items(items, d + 1);
    }

    /// a word and the value after it
    fn led(&mut self, d: usize, word: &str, e: &E) {
        self.line(d, word);
        self.w(" ");
        self.e(e, d);
    }

    fn statement(&mut self, s: &S, d: usize) {
        match s {
            S::Comment(t) | S::Scanner(t) => {
                self.line(d, "");
                self.w(t);
            }
            S::Expr(e) => {
                self.line(d, "");
                self.e(e, d);
            }
            S::Return { amp, value } => match value {
                Some(e) => self.led(d, if *amp { "return &" } else { "return" }, e),
                None => self.line(d, "return"),
            },
            S::Say(e) => self.led(d, "?", e),
            S::See(e) => self.led(d, "see", e),
            S::Give(e) => self.led(d, "give", e),
            S::Exit(Some(e)) => self.led(d, "exit", e),
            S::Loop(Some(e)) => self.led(d, "loop", e),
            S::Exit(None) => self.line(d, "exit"),
            S::Loop(None) => self.line(d, "loop"),
            S::Bye => self.line(d, "bye"),
            S::Private => self.line(d, "private"),
            S::Load(mode, path) => {
                self.line(d, "load ");
                if let Some(m) = mode {
                    self.w(m.name());
                    self.w(" ");
                }
                self.w(path);
            }
            S::Import(name) => {
                self.line(d, "import ");
                self.dotted(name);
            }
            S::If { cond, then, elifs, other } => {
                self.led(d, "if", cond);
                self.items(then, d + 1);
                for (cond, items) in elifs {
                    self.led(d, "but", cond);
                    self.items(items, d + 1);
                }
                if let Some(items) = other {
                    self.under(d, "else", items);
                }
                self.line(d, "ok");
            }
            S::While(cond, items) => {
                self.led(d, "while", cond);
                self.items(items, d + 1);
                self.line(d, "end");
            }
            S::For { name, first, last, step, items } => {
                self.line(d, "for ");
                self.w(name);
                self.w(if last.is_some() { " = " } else { " in " });
                self.e(first, d);
                for (word, e) in [(" to ", last), (" step ", step)] {
                    if let Some(e) = e {
                        self.w(word);
                        self.e(e, d);
                    }
                }
                self.items(items, d + 1);
                self.line(d, "next");
            }
            S::DoAgain(items, cond) => {
                self.under(d, "do", items);
                self.led(d, "again", cond);
            }
            S::Switch { subject, cases, other } => {
                self.led(d, "switch", subject);
                for (values, items) in cases {
                    self.line(d + 1, "on ");
                    self.values("", values, "", d);
                    self.items(items, d + 2);
                }
                if let Some(items) = other {
                    self.under(d + 1, "other", items);
                }
                self.line(d, "off");
            }
            S::Block(word, header, items) => {
                self.led(d, word, header);
                self.items(items, d + 1);
                self.line(d, "done");
            }
            S::Try { items, catch, finally } => {
                self.under(d, "try", items);
                if let Some((name, items)) = catch {
                    self.line(d, "catch");
                    if let Some(name) = name {
                        self.w("(");
                        self.w(name);
                        self.w(")");
                    }
                    self.items(items, d + 1);
                }
                if let Some(items) = finally {
                    self.under(d, "finally", items);
                }
                self.line(d, "done");
            }
            S::Func(name, params, items) => {
                self.line(d, "func ");
                self.w(name);
                self.params(params);
                self.items(items, d + 1);
            }
            S::Class { name, parent, items } => {
                self.line(d, "class ");
                self.w(name);
                if let Some(parent) = parent {
                    self.w(" from ");
                    self.dotted(parent);
                }
                self.items(items, d + 1);
            }
            S::Package(name, items) => {
                self.line(d, "package ");
                self.dotted(name);
                self.items(items, d + 1);
            }
        }
    }
}
