//! What a statement compiled for an `Eval` does otherwise: the program is running, so what is not in the text is asked of it, and a name that
//! nothing declares is looked for when the statement runs. And the names a program's own `Eval` is seen to give, declared before it runs.
use crate::order::InOrder;
use super::konst::Konst;
use super::load::{Places, Unit};
use super::object::args_of;
use super::{ACC_CHECK, ACC_RAW, Class, Compiler, Func, Local, R, compound, in_place, op_of};
use crate::keep::Keeper;
use crate::kind::K;
use crate::op::{Instr, Op};
use crate::plan::{Choices, Fault, Marks, Who};
use crate::tree::Node;
use crate::{lift, parse, words};

/// what an `Eval`'s text may ask of the program that runs it
pub trait Running {
    /// whether a class, or one it comes from, has an attribute of this name
    fn has_attr(&self, class: u16, name: &[u8]) -> bool;
    fn has_method(&self, class: u16, name: &[u8]) -> bool;
    fn has_func(&self, name: &[u8]) -> bool;
    fn class(&self, name: &[u8]) -> Option<u16>;
    /// the number of a name that the program looks for as it runs
    fn name(&self, name: &[u8]) -> Option<u16>;
    /// a global, and how it was declared
    fn global(&self, name: &[u8]) -> Option<(usize, &[u8])>;
    /// the function that gives a class's attributes their first values: its mask, its frame and where it begins
    fn prologue(&self, class: u16) -> Option<(u8, u8, i32)>;
}

/// where an `Eval` stands
pub struct Eval<'t> {
    pub running: &'t dyn Running,
    /// the class of the method it stands in
    pub owner: Option<u16>,
    pub haro: bool,
    pub is_main: bool,
    /// the registers of the function it stands in, and the first one free
    pub frame: u8,
    pub next_reg: u8,
    pub marks: Option<&'t Marks>,
    /// the constants of the program, and how many there are
    pub konst: &'t [Konst<'t>],
    pub konst_base: i32,
}

/// where a name is, for an assignment of an `Eval`
enum Place<'t> {
    Attr(&'t [u8]),
    Global(i32),
    /// found, or made, when the statement runs
    Unknown(&'t [u8]),
}

/// a local of the function an `Eval` stands in
pub struct Known<'t> {
    pub name: &'t [u8],
    pub reg: u8,
    pub boxed: bool,
}

/// What an `Eval`'s text became: its instructions, its own constants, and the last register it writes.
pub struct Compiled<'t> {
    pub code: Vec<Instr>,
    pub konst: Vec<Konst<'t>>,
    pub high: u8,
}

pub enum Refused {
    /// the text is not read, and its report
    Syntax(Vec<u8>),
    /// a statement of it is refused: why, and what is written there
    Statement(Vec<u8>, Vec<u8>),
}

/// The text of an `Eval` to instructions. `keep` holds what is read for it.
pub fn compile<'t>(src: &[u8], ev: Eval<'t>, locals: &[Known<'t>], mut keep: Keeper<'t>) -> Result<Compiled<'t>, Refused> {
    let mut ev = ev;
    let (tree, marks) = read(src, ev.haro).map_err(Refused::Syntax)?;
    let root = keep.tree(tree).root();
    ev.marks = marks.map(|m| keep.marks(m));
    let (frame, owner, is_main) = (ev.frame, ev.owner, ev.is_main);
    let mut c = Compiler::of(Unit { files: vec![], top: 0, places: Places::default(), missing: 0 }, keep);
    c.lenient = false;
    c.eval = Some(ev);
    let mut f = Func::new(b"@@eval", root);
    (f.called, f.owner, f.is_main) = (true, owner, is_main);
    let local = |l: &Known<'t>| Local {
        name: l.name,
        reg: l.reg,
        class: if l.boxed { Class::Ref } else { Class::Int },
        declared: true,
        cls: None,
        cls_bad: false,
        elem: Class::Unknown,
    };
    f.locals = locals.iter().map(local).collect();
    c.funcs.push(f);
    (c.high, c.temp) = (frame, frame);
    match c.eval_text(root) {
        Ok(()) => Ok(Compiled { code: c.code, konst: c.konst, high: c.high }),
        Err(_) => Err(match c.fail {
            Some(f) => Refused::Statement(f.kind.to_vec(), f.text.to_vec()),
            None => Refused::Statement(b"eval: could not compile".to_vec(), vec![]),
        }),
    }
}

/// The tree of an `Eval`'s text, in a function written for it, and what Haro's own parser reads beside it; or the report of what is refused.
fn read(src: &[u8], haro: bool) -> Result<(crate::tree::Tree, Option<Marks>), Vec<u8>> {
    const HEAD: &str = "func __eval()\n";
    if haro {
        let r = parse::read(&words![HEAD, src, "\nend\n"], Who::Eval, &mut Choices::default(), Some(&[]), parse::Comments::NoOperand);
        if !r.tree.root().has_error() {
            return Ok((r.tree, Some(r.marks)));
        }
        let f = r.fault.unwrap_or(Fault { why: "its blocks, texts or words are not Haro's".into(), word: vec![], row: 1 });
        return Err(words!["\neval Line (", f.row.max(1), ") Haro refused this text (", f.why.as_bytes(), " `", f.word, "`)\n\neval errors count : 1 \n"]);
    }
    let mut counts = lift::Counts::default();
    let Some(tree) = lift::parse(&words![HEAD, src, "\n"], &mut counts) else { return Err(vec![]) };
    if tree.root().has_error() {
        return Err(Report::of(tree.root(), src));
    }
    Ok((lift::apply(tree, &mut counts).tree, None))
}

/// What a `.ring` text that is not read is told, one error a line.
struct Report {
    last: u32,
    /// where a text begins that is never closed
    open: Option<u32>,
    errors: Vec<(u32, &'static str)>,
}

const SYNTAX: &str = "Error (C27) : Syntax Error!";
const ITEMS: &str = "Error (C7) : Error in list items";
const PARENTHESES: &str = "Error (C8) : Parentheses ')' is missing";

/// what is said when the word that closes a block is missing
fn closer(k: K) -> Option<&'static str> {
    Some(match k {
        K::Ok => "Error (C3) : Unclosed control structure, 'ok' is missing",
        K::End => "Error (C4) : Unclosed control structure, 'end' is missing",
        K::Next => "Error (C5) : Unclosed control structure, next is missing",
        K::Again => "Error (C21) : Unclosed control structure, 'again' is missing",
        K::Catch => "Error (C14) : Try/Catch miss the Catch keyword!",
        K::Done => "Error (C15) : Try/Catch miss the Done keyword!",
        K::Off => "Error (C17) : Switch statement without OFF",
        K::RBrace => "Error (C18) : Missing closing brace for the block opened!",
        _ => return None,
    })
}

/// the word that closes what this one opens
fn opened(k: K) -> Option<&'static str> {
    closer(match k {
        K::If => K::Ok,
        K::While => K::End,
        K::For => K::Next,
        K::Do => K::Again,
        K::Try => K::Catch,
        K::Switch => K::Off,
        K::LBrace => K::RBrace,
        _ => return None,
    })
}

fn of_block(k: K) -> Option<&'static str> {
    closer(match k {
        K::IfStatement => K::Ok,
        K::WhileStatement => K::End,
        K::ForStatement => K::Next,
        K::DoAgainStatement => K::Again,
        K::SwitchStatement => K::Off,
        K::AnonymousFunction => K::RBrace,
        _ => return None,
    })
}

impl Report {
    fn of(root: Node, src: &[u8]) -> Vec<u8> {
        let end = src.iter().rposition(|c| !matches!(c, b'\n' | b'\r')).map_or(0, |p| p + 1);
        let last = 1 + src[..end].iter().filter(|c| **c == b'\n').count() as u32;
        let mut r = Report { last, open: None, errors: vec![] };
        r.look(root, None);
        if let Some(l) = r.open {
            return words!["Error (S1) In file: eval \nIn Line (", l, ") Literal not closed \nCalled from other source code file"];
        }
        if r.errors.is_empty() {
            r.errors.push((1, SYNTAX));
        }
        r.errors.in_order(|e| e.0);
        r.errors.dedup_by_key(|e| e.0);
        let mut out = vec![];
        for (line, said) in &r.errors {
            out.extend(words!["\neval Line (", *line, ") ", *said, "\n"]);
        }
        out.extend(words!["\neval errors count : ", r.errors.len(), " \n"]);
        out
    }

    /// `block`: what is said of the block a node stands in
    fn look(&mut self, n: Node, block: Option<&'static str>) {
        let line = n.row().clamp(1, self.last.max(1));
        let k = n.kind();
        if n.missing() {
            let e = match k {
                K::SQuote | K::DQuote | K::Backtick => {
                    self.open.get_or_insert(line);
                    return;
                }
                K::RParen => (line, PARENTHESES),
                K::RBracket => (line, ITEMS),
                K::Catch | K::Done => (self.last, closer(k).unwrap_or(SYNTAX)),
                _ => closer(k).map_or((line, SYNTAX), |said| (self.last, block.unwrap_or(said))),
            };
            self.errors.push(e);
            return;
        }
        if n.is_error() {
            let of = |k: Node| match k.kind() {
                K::LBracket => Some((line, ITEMS)),
                K::LParen => Some((line, PARENTHESES)),
                k => opened(k).map(|said| (self.last, said)),
            };
            let e = n.kids().find_map(of).unwrap_or((line, SYNTAX));
            self.errors.push(e);
            return;
        }
        if k == K::String && n.has_error() {
            self.open.get_or_insert(line);
            return;
        }
        for c in n.kids() {
            self.look(c, of_block(k).or(block));
        }
    }
}

impl<'t> Compiler<'t> {
    /// the statements of an `Eval`'s text, then the empty text, its answer when no `return` gave another
    fn eval_text(&mut self, root: Node<'t>) -> R {
        // the row that a bare `return` ended on
        let mut bare = None;
        for top in root.named_kids().filter(|k| !k.is(K::Comment)) {
            if top.is(K::FunctionDefinition) {
                for s in top.named_kids().filter(|s| !matches!(s.kind(), K::Identifier | K::ParamList | K::Comment)) {
                    self.eval_stmt(s, &mut bare)?;
                }
            } else {
                self.eval_stmt(top, &mut bare)?;
            }
        }
        if bare.is_some() {
            self.eval_ends()?;
        }
        self.eval_ends()
    }

    fn eval_ends(&mut self) -> R {
        self.temp = self.floor.max(self.bottom());
        let t = self.tmp()?;
        let k = self.konst_text(b"");
        self.emit(Op::loadk, t, 0, 0, k);
        self.emit(Op::halt, t, 0, 0, 0);
        Ok(())
    }

    fn eval_stmt(&mut self, s: Node<'t>, bare: &mut Option<u32>) -> R {
        if matches!(s.kind(), K::FunctionDefinition | K::ClassDefinition) {
            return Err(self.eval_refused("eval: a function or class defined inside eval", s.kind().name().as_bytes()));
        }
        if let Some(row) = bare.take() {
            // `return` and what stands after it on its line are read as two statements
            if s.is(K::ExpressionStatement) && s.named_count() == 1 && s.row() == row {
                return self.stmt_spelled(s, s.nth(0), true);
            }
            self.eval_ends()?;
        }
        if s.is(K::ReturnStatement) && s.named_count() == 0 {
            *bare = Some(s.end_row());
            return Ok(());
        }
        self.stmt_spelled(s, s, false)
    }

    fn asked(&self, f: impl FnOnce(&dyn Running, u16) -> bool) -> bool {
        self.eval.as_ref().is_some_and(|ev| ev.owner.is_some_and(|c| f(ev.running, c)))
    }

    pub fn eval_has_attr(&self, name: &[u8]) -> bool {
        self.asked(|r, c| r.has_attr(c, name))
    }

    /// a call that an `Eval`'s text makes of a method of its object, or of a function of the program; false when it is neither
    pub fn eval_call(&mut self, n: Node<'t>, callee: &'t [u8], args: Option<Node<'t>>, dst: u8) -> R<bool> {
        if self.asked(|r, c| r.has_method(c, callee)) {
            self.own_call(n, callee, args, None, dst)?;
            return Ok(true);
        }
        if self.eval.as_ref().is_some_and(|ev| ev.running.has_func(callee)) {
            self.eval_named_call(n, callee, args, dst)?;
            return Ok(true);
        }
        Ok(false)
    }

    /// a function called by its name, looked for when the statement runs
    pub fn eval_named_call(&mut self, n: Node<'t>, callee: &'t [u8], args: Option<Node<'t>>, dst: u8) -> R {
        self.scoped(|c| {
            let win = c.tmp()?;
            let k = c.konst_text(callee);
            c.emit(Op::loadk, win, 0, 0, k);
            let argc = c.args_into(args)?;
            c.reg(win + argc + 8);
            c.at_start(n);
            let labels = c.label_konst(args)?.map_or(0, |k| k + 1);
            c.emit(Op::calli, win, argc, 0, labels);
            c.emit(Op::r#move, dst, win, 1, 0);
            Ok(())
        })
    }

    /// a name nothing declares, read: an error when it runs, or, in an `Eval`, a name the program may hold by then
    pub fn unknown_read(&mut self, dst: u8, name: &'t [u8], method: bool) -> R {
        if self.eval.is_some() {
            let k = self.konst_text(name);
            self.emit(Op::dvget, dst, 0, method as u8, k);
            return Ok(());
        }
        let how = method as u8 | (self.cur().calls_eval as u8) << 1;
        let k = self.name_index(name)?;
        self.emit(Op::r24, dst, 0, how, i32::from(k));
        Ok(())
    }

    /// an assignment of an `Eval`'s text to a name that is not its own; false when it is one of those any program makes
    pub fn eval_assign(&mut self, n: Node<'t>, lhs: Node<'t>, rhs: Node<'t>, op: K) -> R<bool> {
        let through_this = lhs.is(K::MemberExpression);
        let to = if through_this && self.is_this(lhs.nth(0)) {
            Place::Attr(lhs.nth(1).text())
        } else if lhs.is(K::Identifier) {
            let name = lhs.text();
            if super::expr::marked(name, b'@') {
                if self.eval.as_ref().is_some_and(|ev| ev.owner.is_none()) {
                    return Err(self.nope_kind(lhs, "eval: @attribute outside a class"));
                }
                Place::Attr(name)
            } else if name.starts_with(b"$") || self.lookup(name).is_some() {
                return Ok(false);
            } else if self.eval_has_attr(name) {
                Place::Attr(name)
            } else {
                self.known_global(name).map_or(Place::Unknown(name), Place::Global)
            }
        } else {
            return Ok(false);
        };
        let a = self.asked.take().filter(|_| matches!(to, Place::Attr(_)));
        self.scoped(|c| {
            let t = c.tmp()?;
            let at = match to {
                Place::Attr(name) => i32::from(c.name_index(name)?),
                Place::Global(g) => g,
                Place::Unknown(name) => c.konst_text(name),
            };
            if op == K::Assign {
                c.value_into(rhs, t)?;
            } else {
                let old = c.tmp()?;
                match to {
                    Place::Attr(_) => c.emit(Op::gattrn, old, 0, if through_this { ACC_CHECK } else { ACC_RAW }, at),
                    Place::Global(_) => c.emit(Op::gget, old, 0, 0, at),
                    Place::Unknown(_) => c.emit(Op::dvget, old, 0, 0, at),
                };
                c.expr(rhs, t)?;
                let Some(o) = compound(op) else { return Err(c.nope(n)) };
                c.emit(o, t, old, t, in_place(o, 1));
            }
            c.ask(a, 0, t)?;
            match to {
                Place::Attr(_) => c.emit(Op::sattrn, 0, t, ACC_RAW, at),
                Place::Global(_) => c.emit(Op::gset, t, 0, 0, at),
                Place::Unknown(_) => {
                    let main = c.eval.as_ref().is_some_and(|ev| ev.is_main);
                    c.emit(Op::dvset, t, 0, main as u8, at)
                }
            };
            Ok(true)
        })
    }

    pub fn new_obj_eval(&mut self, n: Node<'t>, dst: u8) -> R {
        let named = super::object::new_name(n);
        let raw = named.text();
        if raw.len() > 256 {
            return Err(self.nope(named));
        }
        let Some(cid) = self.eval.as_ref().and_then(|ev| ev.running.class(raw)) else { return self.absent_class(named) };
        self.scoped(|c| {
            let obj = c.tmp()?;
            c.emit(Op::newobj, obj, 0, 0, i32::from(cid));
            let mut args = None;
            let mut called = n.is(K::NewWithParens) || n.text().contains(&b'(');
            for ch in n.named_kids() {
                match ch.kind() {
                    K::Arguments => args = Some(ch),
                    K::CallExpression => {
                        called = true;
                        args = args_of(ch).or(args);
                    }
                    K::QualifiedIdentifier | K::Identifier => {}
                    _ => return Err(c.nope_kind(ch, "eval: `new K { ... }` inside eval")),
                }
            }
            if let Some((mask, frame, entry)) = c.eval.as_ref().and_then(|ev| ev.running.prologue(cid)) {
                c.scoped(|c| {
                    let win = c.tmp()?;
                    c.emit(Op::r#move, win, obj, 1, 0);
                    c.reg(win + 8);
                    c.at_start(n);
                    c.emit(Op::call, win, frame, mask, entry);
                    Ok(())
                })?;
            }
            if args.is_some() || called {
                let win = c.tmp()?;
                c.emit(Op::r#move, win, obj, 1, 0);
                let argc = c.args_into(args)?;
                c.reg(win + argc + 8);
                let labels = c.label_word(args)?;
                let k = c.name_index(b"init")?;
                c.emit(Op::callmq, win, argc, labels, i32::from(k));
            }
            c.emit(Op::r#move, dst, obj, 1, 0);
            Ok(())
        })
    }

    // ---- the names a program's `Eval` gives a value, seen in the text it is given

    /// `Eval("x = " + ...)` gives `x` a value: it is declared before the call, so that what follows may read it.
    pub fn predeclare_eval(&mut self, arg: Node<'t>) -> R {
        let mut n = arg;
        while sum(n) {
            n = n.nth(0);
        }
        match n.kind() {
            K::Identifier => self.each_stmt(|c, st| c.from_assigns(st, n.text(), 0)),
            K::SubscriptExpression => {
                let root = root_of(n);
                if !root.is(K::Identifier) {
                    return Ok(());
                }
                self.each_stmt(|c, st| c.from_items(st, root.text(), 0))
            }
            K::String => self.predeclare(n.text()),
            _ => Ok(()),
        }
    }

    fn each_stmt(&mut self, mut f: impl FnMut(&mut Self, Node<'t>) -> R) -> R {
        for i in 0..self.cur().stmts.len() {
            let st = self.cur().stmts[i];
            f(self, st)?;
        }
        Ok(())
    }

    fn predeclare(&mut self, written: &'t [u8]) -> R {
        let t = match written {
            [b'"' | b'\'' | b'`', inner @ .., _] => inner,
            t => t,
        };
        let blank = |c: &u8| matches!(c, b' ' | b'\t');
        let t = &t[t.iter().take_while(|c| blank(c)).count()..];
        let (name, rest) = t.split_at(t.iter().take_while(|c| c.is_ascii_alphanumeric() || matches!(c, b'_' | b'@' | b'$')).count());
        let rest = &rest[rest.iter().take_while(|c| blank(c)).count()..];
        let first = name.first().copied().unwrap_or(b'@');
        if !(first.is_ascii_alphabetic() || matches!(first, b'_' | b'$')) || rest.first() != Some(&b'=') || rest.get(1) == Some(&b'=') {
            return Ok(());
        }
        if first == b'$' || self.cur().is_main {
            self.global_slot(name)?;
            return Ok(());
        }
        if self.lookup(name).is_some() || self.declared_attr(name).is_some() {
            return Ok(());
        }
        let l = self.define(name)?;
        let l = &mut self.cur_mut().locals[l];
        l.class = Class::Ref;
        l.declared = true;
        Ok(())
    }

    fn from_assigns(&mut self, n: Node<'t>, target: &'t [u8], depth: u32) -> R {
        if depth > 64 {
            return Ok(());
        }
        if n.is(K::AssignmentExpression) && n.named_count() >= 2 && op_of(n) == K::Assign && names(n.nth(0), target) && !n.nth(1).is(K::Identifier) {
            self.predeclare_eval(n.nth(1))?;
        }
        n.named_kids().try_for_each(|k| self.from_assigns(k, target, depth + 1))
    }

    /// the texts put into a list whose items are given to an `Eval`
    fn from_items(&mut self, n: Node<'t>, target: &'t [u8], depth: u32) -> R {
        if depth > 64 {
            return Ok(());
        }
        if sum(n) {
            let (mut head, mut items) = (n, vec![]);
            while sum(head) && items.len() < 16 {
                items.push(head.nth(1));
                head = head.nth(0);
            }
            if names(head, target) {
                items.into_iter().try_for_each(|v| self.item(v, target))?;
            }
        } else if n.is(K::CallExpression) && n.named_count() >= 2 {
            if names(n.nth(0), b"add") || names(n.nth(0), b"insert") {
                for args in n.named_kids().skip(1).filter(|a| a.is(K::Arguments) && a.named_count() >= 2) {
                    if names(args.nth(0), target) {
                        self.item(args.nth(args.named_count() - 1), target)?;
                    }
                }
            }
        } else if n.is(K::AssignmentExpression) && n.named_count() >= 2 && op_of(n) == K::Assign {
            let (lhs, rhs) = (n.nth(0), n.nth(1));
            if lhs.is(K::SubscriptExpression) {
                if names(root_of(lhs), target) {
                    self.item(rhs, target)?;
                }
            } else if names(lhs, target) && rhs.is(K::ListLiteral) {
                rhs.named_kids().try_for_each(|v| self.item(v, target))?;
            }
        }
        n.named_kids().try_for_each(|k| self.from_items(k, target, depth + 1))
    }

    fn item(&mut self, v: Node<'t>, target: &[u8]) -> R {
        if names(v, target) || v.is(K::SubscriptExpression) { Ok(()) } else { self.predeclare_eval(v) }
    }
}

fn names(n: Node, name: &[u8]) -> bool {
    n.is(K::Identifier) && n.text().eq_ignore_ascii_case(name)
}

fn sum(n: Node) -> bool {
    n.is(K::BinaryExpression) && n.named_count() >= 2 && op_of(n) == K::Plus
}

/// what the first subscript is taken of
fn root_of(n: Node) -> Node {
    let mut n = n;
    while n.is(K::SubscriptExpression) && n.named_count() > 0 {
        n = n.nth(0);
    }
    n
}
