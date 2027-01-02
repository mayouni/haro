//! Statements: each kind of them, the blocks they stand in, loops, `try` with its `finally`, and `within` and `using`.
use super::assign::letter;
use super::object::{args_of, is_new, new_name};
use super::reread::{is_split_tail, may_assign_inside, misread_eq, ret_value};
use super::{BlockSite, Compiler, Da, FinRegion, LnRegion, PROLOGUE, R, Regs, if_merges_next, lines_static, op_of};
use crate::builtin::Builtin;
use crate::kind::K;
use crate::lift;
use crate::op::Op;
use crate::plan::trim;
use crate::plant::planted;
use crate::promise::TOTAL;
use crate::tree::Node;
use crate::words;

const R_GLOBAL: &str = "within needs a global (D52 A2)";
const R_BARE: &str = "within or using without its block (D52)";
const R_CLAUSE: &str = "within or using with a catch of its own (D52)";
const R_CLASS: &str = "using a class that answers none of Release, Destroy, Close (D52 A3)";
const R_REBIND: &str = "using rebinds its name inside its block (D52 A3)";
const NO_PLACES: &str = "there is no setting for places in a .haro file: write Text(x, iPlaces) or Round(x, iPlaces); written";
const REUSED: &str = "this loop reuses the variable of a loop it sits inside -- on Ring they are one variable and the outer index is destroyed";
const VERBS: [&[u8]; 3] = [b"release", b"destroy", b"close"];
/// a block's closing words, which a `.ring` file may hold as names
const CLOSERS: [&str; 9] = ["ok", "next", "end", "off", "done", "else", "but", "other", "private"];

pub fn for_is_in(n: Node) -> bool { n.kids().any(|k| k.is(K::In)) }

fn ends_path(n: Node) -> bool {
    let e = if n.is(K::ExpressionStatement) && n.named_count() > 0 { n.nth(0) } else { n };
    matches!(n.kind(), K::ReturnStatement | K::ExitStatement | K::LoopStatement | K::ByeStatement)
        || e.is(K::CallExpression) && e.nth(0).text().eq_ignore_ascii_case(b"raise")
}

fn rebinds<'t>(n: Node<'t>, name: &[u8]) -> Option<Node<'t>> {
    if n.is(K::AssignmentExpression) && n.nth(0).is(K::Identifier) && n.nth(0).text().eq_ignore_ascii_case(name) { return Some(n); }
    n.named_kids().find_map(|k| rebinds(k, name))
}

impl<'t> Compiler<'t> {
    pub fn stmt(&mut self, n: Node<'t>) -> R {
        let call = n.nth(0);
        if n.is(K::ExpressionStatement) && call.is(K::CallExpression) && call.nth(0).is(K::Identifier) && call.nth(0).text().eq_ignore_ascii_case(b"decimals")
            && self.haro_node(n) && self.find_func(call.nth(0).text()).is_none() && self.spells(call.text()) { self.misspelled(call.text(), NO_PLACES); }
        if self.depth > 200 { return Err(self.nope(n)); }
        if misread_eq(n).is_some() { return self.misread_stmt(n); }
        self.ln_stmt_start(n);
        if let Some(w) = lift::block_word(n) { self.at_node(n); return Err(self.nope_kind(w, R_BARE)); }
        let next = std::mem::take(&mut self.ln_has_next) | std::mem::take(&mut self.ln_block_quirk);
        let now = self.tail_of(n);
        let tail = std::mem::replace(&mut self.tail, now);
        let from = self.here();
        self.stmt_level += 1;
        self.depth += 1;
        let r = self.stmt_body(n, next);
        if r.is_err() {
            self.ln_pend = self.ln_pend.filter(|p| p.start < from);
            self.ln_open = self.ln_open.filter(|o| o.start < from);
        }
        self.depth -= 1;
        self.stmt_level -= 1;
        self.tail = tail;
        r
    }

    fn stmt_body(&mut self, n: Node<'t>, next: bool) -> R {
        let own = self.cur().node.src();
        let file = match self.reread {
            Some(src) => { self.row = self.file_row(n.src(), n.start()).unwrap_or(self.reread_at.1); self.file_of(src) }
            None => { self.row = n.row() + 1; self.file_of(n.src()) }
        };
        self.file = file.or_else(|| self.file_of(own)).unwrap_or(0);
        self.temp = self.floor.max(self.bottom());
        match n.kind() {
            K::LoadStatement => {
                if self.cur().is_main && !self.nested_stmts.is_empty() && !n.parent().is_some_and(|p| p.is(K::SourceFile)) && let Some(all) = self.nested_of(n) {
                    for &s in all.iter() { self.stmt(s)?; }
                }
                return Ok(());
            }
            K::Comment | K::PrivateSection => return Ok(()),
            _ => {}
        }
        let probe = if n.is(K::ExpressionStatement) && n.named_count() == 1 { n.nth(0) } else { n };
        if matches!(probe.kind(), K::String | K::Number | K::Symbol) { return Ok(()); }
        if probe.is(K::Identifier) {
            let t = probe.text();
            if CLOSERS.iter().any(|w| t.eq_ignore_ascii_case(w.as_bytes())) || self.was_loop_var(t) { return Ok(()); }
            if self.cur().name == PROLOGUE && let Some(slot) = if t.starts_with(b"@") { self.attr_slot(t) } else { self.declared_attr(t) } {
                return self.scoped(|c| {
                    let r = c.tmp()?;
                    let k = c.konst_text(b"NULL");
                    c.emit(Op::loadk, r, 0, 0, k);
                    c.emit(Op::sattr, 0, r, 0, slot as i32);
                    Ok(())
                });
            }
            if n.is(K::ExpressionStatement) { return self.scoped(|c| { let t = c.tmp()?; c.expr(probe, t) }); }
        }
        match n.kind() {
            K::ExpressionStatement => self.expr_stmt(n),
            K::CallKeywordExpression => { let t = self.tmp()?; self.call_keyword(n, t) }
            K::TryStatement => self.try_stmt(n),
            K::SwitchStatement => self.switch_stmt(n),
            K::ByeStatement => self.scoped(|c| { let t = c.tmp()?; c.emit(Op::bcall, t, t, 0, Builtin::bye as i32); Ok(()) }),
            K::SeeStatement => {
                if n.named_count() == 0 { return Ok(()); }
                let t = self.tmp()?;
                self.expr(n.nth(0), t)?;
                self.emit(Op::say, t, 0, n.kid(0).is_some_and(|k| k.text() != b"?") as u8, 0);
                Ok(())
            }
            K::LoopStatement | K::ExitStatement => {
                let exit = n.is(K::ExitStatement);
                let deep = if exit { self.breaks.len() } else { self.continues.len() };
                let lv = self.loop_level(n, deep)?;
                self.leave_loops(lv)?;
                let j = self.emit(Op::jmp, 0, 0, 0, 0);
                let all = if exit { &mut self.breaks } else { &mut self.continues };
                all[deep - lv].push(j);
                Ok(())
            }
            K::PostfixExpression => self.scoped(|c| c.step_stmt(n)),
            K::ContractClause => self.clause_stmt(n),
            K::ReturnStatement => self.return_stmt(n),
            K::IfStatement => self.if_stmt(n, next),
            K::WhileStatement => self.while_stmt(n),
            K::DoAgainStatement => self.do_again_stmt(n),
            K::ForStatement if for_is_in(n) => self.for_in_stmt(n),
            K::ForStatement => self.for_stmt(n),
            K::GiveStatement => {
                let to = n.nth(0);
                if n.named_count() == 0 { return Err(self.nope(n)); }
                if !to.is(K::Identifier) { return Err(self.nope(to)); }
                let name = to.text();
                self.scoped(|c| {
                    let t = c.tmp()?;
                    c.emit(Op::bcall, t, t, 0, Builtin::giveline as i32);
                    if name.len() > 1 && name[0] == b'$' || c.top_global(name) {
                        let g = c.global_slot(name)?;
                        c.emit(Op::gset, t, 0, 0, g);
                    } else if c.cur().is_main {
                        return Err(c.nope_kind(to, "top-level assignment needs $ (Rule A)"));
                    } else {
                        let l = c.define(name)?;
                        let r = c.cur().locals[l].reg;
                        c.emit(Op::r#move, r, t, 1, 0);
                    }
                    Ok(())
                })
            }
            _ => Err(self.nope(n)),
        }
    }

    fn expr_stmt(&mut self, n: Node<'t>) -> R {
        let mut e = n.nth(0);
        while e.is(K::ParenthesizedExpression) && e.named_count() == 1 && e.nth(0).is(K::CallExpression) { e = e.nth(0); }
        match e.kind() {
            K::AssignmentExpression => return self.assign(e),
            K::PostfixExpression => return self.stmt(e),
            K::BraceExpression => { let t = self.tmp()?; return self.brace_expr(e, t); }
            K::CallExpression => { let t = self.tmp()?; return self.call(e, t); }
            K::CallKeywordExpression => { let t = self.tmp()?; return self.call_keyword(e, t); }
            _ if is_split_tail(n) => { let t = self.tmp()?; return self.expr(e, t); }
            K::BinaryExpression if op_of(e) == K::Plus => {
                let (mut head, mut items) = (e, vec![]);
                while head.is(K::BinaryExpression) && op_of(head) == K::Plus {
                    if items.len() == 16 { return Err(self.nope(head)); }
                    items.push(head.nth(1));
                    head = head.nth(0);
                }
                if matches!(head.kind(), K::Identifier | K::SubscriptExpression) {
                    for &item in items.iter().rev() {
                        if !self.scoped(|c| c.push(head, item))? { break; }
                    }
                    return Ok(());
                }
                return self.scoped(|c| { let t = c.tmp()?; c.expr(e, t) });
            }
            K::BinaryExpression | K::NewExpression | K::NewWithParens | K::ListLiteral | K::String | K::Number | K::ParenthesizedExpression
            | K::SubscriptExpression | K::MemberExpression => {}
            K::UnaryExpression if matches!(op_of(e), K::Not | K::Bang) || !may_assign_inside(e) => {}
            _ => return Err(self.nope(e)),
        }
        // the statement that ends gives the registers back: what a refused one held stays held, and its message stands above it
        let t = self.tmp()?;
        self.expr(e, t)
    }

    fn push_into(&mut self, list: u8, item: Node<'t>) -> R {
        let v = self.tmp()?;
        self.expr(item, v)?;
        self.append_copy(item, v);
        self.emit(Op::vpush, list, v, 1, 0);
        Ok(())
    }
    /// `list + item` as a statement: the item is put at the list's end; false when the list never had a value
    fn push(&mut self, head: Node<'t>, item: Node<'t>) -> R<bool> {
        if head.is(K::SubscriptExpression) {
            let (at, idx) = self.indexes(head)?;
            if !at.is(K::Identifier) { return Err(self.nope(at)); }
            let name = at.text();
            let mut borrowed = vec![];
            let mut list = if self.eval.is_some() && self.lookup(name).is_none() && (name.len() > 1 && name[0] == b'@' || self.eval_has_attr(name)) {
                let r = self.tmp()?;
                self.expr(at, r)?;
                r
            } else {
                let Some((r, lent)) = self.place_root(at)? else { return Ok(false) };
                if lent { borrowed.push(r); }
                r
            };
            for &i in idx.iter().rev() {
                let ir = self.tmp()?;
                self.expr(i, ir)?;
                let t = self.tmp()?;
                self.emit(Op::vgetw, t, list, ir, 0);
                list = t;
                borrowed.push(t);
            }
            self.push_into(list, item)?;
            self.give_back(&borrowed);
            return Ok(true);
        }
        let name = head.text();
        let dollar = name.len() > 1 && name[0] == b'$';
        if self.eval.is_some() && self.lookup(name).is_none() && !dollar {
            let r = self.tmp()?;
            self.expr(head, r)?;
            self.push_into(r, item)?;
            return Ok(true);
        }
        let slot = if name.len() > 1 && name[0] == b'@' {
            self.attr_slot(name).ok_or_else(|| self.nope(head))?
        } else if dollar || self.top_global(name) {
            let Some(g) = self.known_global(name) else { return self.no_value_yet(name) };
            let r = self.tmp()?;
            self.emit(Op::ggetw, r, 0, 1, g);
            self.push_into(r, item)?;
            self.give_back(&[r]);
            return Ok(true);
        } else if let Some(l) = self.lookup(name) {
            let r = self.cur().locals[l].reg;
            self.push_into(r, item)?;
            return Ok(true);
        } else if let Some(slot) = self.declared_attr(name) {
            slot
        } else if name.is_empty() || matches!(name[0], b'@' | b'$') {
            return Err(self.nope(head));
        } else if self.known_global(name).is_none() {
            return self.no_value_yet(name);
        } else {
            let main = self.cur().is_main;
            return Err(self.nope_kind(head, if main { "top-level bare name needs $ (Rule A)" } else { "bare name is not a local (Rule A)" }));
        };
        let r = self.tmp()?;
        self.emit(Op::gattrw, r, 0, 0, slot as i32);
        self.push_into(r, item)?;
        self.give_back(&[r]);
        Ok(true)
    }
    fn no_value_yet(&mut self, name: &'t [u8]) -> R<bool> {
        let k = self.name_index(name)?;
        self.emit(Op::r24, 0, 0, 0, i32::from(k));
        Ok(false)
    }

    /// `x++`, `x--`
    fn step_stmt(&mut self, n: Node<'t>) -> R {
        let one = match op_of(n) { K::PlusPlus => 1, K::MinusMinus => -1, _ => return Err(self.nope(n)) };
        let to = n.nth(0);
        let name = to.text();
        if to.is(K::SubscriptExpression) {
            let (at, idx) = self.indexes(to)?;
            if !at.is(K::Identifier) { return Err(self.nope(at)); }
            let Some((mut list, lent)) = self.place_root(at)? else { return Ok(()) };
            let mut borrowed = if lent { vec![list] } else { vec![] };
            for &i in idx[1..].iter().rev() {
                let ir = self.index_reg(i)?;
                let t = self.tmp()?;
                self.emit(Op::vgetw, t, list, ir, 0);
                list = t;
                borrowed.push(t);
            }
            let i = self.index_reg(idx[0])?;
            let cell = self.tmp()?;
            self.emit(Op::vget, cell, list, i, 1);
            self.emit(Op::addi, cell, cell, 1, one);
            self.emit(Op::vset, list, i, cell, 0);
            self.give_back(&borrowed);
            return Ok(());
        }
        if !to.is(K::Identifier) { return Err(self.nope(to)); }
        self.unretire(name);
        if name.len() > 1 && name[0] == b'$' || self.top_global(name) {
            let g = self.known_global(name).ok_or_else(|| self.nope_kind(to, "$global never assigned"))?;
            let t = self.tmp()?;
            self.emit(Op::gget, t, 0, 0, g);
            self.emit(Op::addi, t, t, 1, one);
            self.emit(Op::gset, t, 0, 0, g);
        } else if let Some(l) = self.lookup(name) {
            let r = self.cur().locals[l].reg;
            self.count_written(r, name);
            self.emit(Op::addi, r, r, 1, one);
            self.da_write(r);
        } else if let Some(slot) = self.attr_slot(name) {
            let t = self.tmp()?;
            self.emit(Op::gattr, t, 0, 0, slot as i32);
            self.emit(Op::addi, t, t, 1, one);
            self.emit(Op::sattr, 0, t, 0, slot as i32);
        } else {
            return Err(self.nope_name(to));
        }
        Ok(())
    }

    fn return_stmt(&mut self, n: Node<'t>) -> R {
        let v = ret_value(n);
        if self.eval.is_none() && let Some(v) = v {
            // the register of the answer is not given back: what follows a return is never reached, and Zig's haro numbers it so
            let t = self.tmp()?;
            self.expr(v, t)?;
            let (of, name) = (self.cur().answers, self.cur().name);
            if !of.is_empty() && !planted("answers") { self.of_check(t, of, name, true); }
            self.answers_outside(t);
            self.leave_all(t)?;
            self.ask_ensures(t, n.row() + 1, self.file_of(n.src()))?;
            let ring = u8::from(!self.haro_node(n));
            self.emit(Op::ret, t, ring, 0, 0);
            return Ok(());
        }
        self.scoped(|c| {
            let t = c.tmp()?;
            match v {
                Some(v) => c.expr(v, t)?,
                None => { let k = c.konst_text(b"\"\""); c.emit(Op::loadk, t, 0, 0, k); }
            }
            if c.eval.is_none() {
                c.leave_all(t)?;
                c.ask_ensures(t, n.row() + 1, c.file_of(n.src()))?;
                c.emit(Op::ret, t, 0, 0, 0);
            } else {
                if !c.fin_regions.is_empty() { c.leave_all(t)?; }
                c.emit(Op::halt, t, 0, 0, 0);
            }
            Ok(())
        })
    }

    /// what a definition whose header ends with `unjudged` answers came from outside
    pub fn answers_outside(&mut self, t: u8) {
        let n = self.cur().node;
        if n.is(K::FunctionDefinition) && self.haro_node(n) && self.unjudged_row(n) {
            self.emit(Op::bcall, t, t, 1, Builtin::unjudged1 as i32);
        }
    }

    // ---- blocks
    /// the statements of a block, from its named child `from` to the first clause after them
    pub fn body(&mut self, n: Node<'t>, from: u32) -> R { self.body_to(n, from, n.named_count()) }
    fn body_to(&mut self, n: Node<'t>, from: u32, to: u32) -> R {
        let mut all: Vec<_> = (from..to).map(|i| n.nth(i)).take_while(|c| !matches!(c.kind(), K::ElseifClause | K::ElseClause))
            .filter(|c| !matches!(c.kind(), K::Comment | K::PrivateSection)).collect();
        self.after_keeps(n, &mut all);
        self.stmt_seq(&all)
    }
    fn stmt_seq(&mut self, list: &[Node<'t>]) -> R {
        let quirk = std::mem::take(&mut self.ln_block_quirk);
        let seq = list.first().and_then(|&s| self.seq_open(s));
        let mut from = 0;
        let r = self.stmts(list, quirk, seq, &mut from);
        if seq.is_some() { self.seq_elem(seq, list, from, list.len() - 1); }
        r
    }
    fn stmts(&mut self, list: &[Node<'t>], quirk: bool, seq: Option<usize>, from: &mut usize) -> R {
        let mut i = 0;
        while i < list.len() {
            let st = list[i];
            if seq.is_some() && i > 0 { self.seq_elem(seq, list, *from, i - 1); *from = i; }
            self.share_clear(st)?;
            (self.ln_has_next, self.ln_block_quirk) = (i + 1 < list.len(), quirk);
            if let Some((pieces, taken)) = self.reread_span(list, i) {
                for p in pieces {
                    (self.ln_has_next, self.ln_block_quirk) = (true, quirk);
                    (self.reread, self.reread_at) = (Some(st.src()), (st.start(), st.row() + 1 + p.down));
                    self.file = self.file_of(st.src()).unwrap_or(self.file);
                    let r = if p.as_return { self.ln_stmt_start(p.node); self.return_expr(p.node) } else { self.stmt(p.node) };
                    self.reread = None;
                    r?;
                    if p.as_return { self.da_end(); }
                }
                i += taken;
                continue;
            }
            self.stmt(st)?;
            if ends_path(st) { self.da_end(); }
            i += 1;
        }
        self.ln_seq_end();
        Ok(())
    }

    // ---- call f(...), where f holds a function
    pub fn call_keyword(&mut self, n: Node<'t>, dst: u8) -> R {
        let mut e = n.nth(0);
        if e.is(K::CallKeywordExpression) { e = e.nth(0); }
        if matches!(e.kind(), K::BinaryExpression | K::AssignmentExpression) && e.named_count() >= 2 && e.nth(0).is(K::CallExpression) {
            let op = op_of(e);
            let cmp = [K::Assign, K::NotEq, K::Lt, K::Le, K::Gt, K::Ge].iter().position(|&k| k == op);
            let sum = match op { K::Plus => Some(Op::add), K::Minus => Some(Op::sub), K::Star => Some(Op::mul), K::Slash => Some(Op::div), K::Percent => Some(Op::r#mod), _ => None };
            if cmp.is_none() && sum.is_none() { return Err(self.nope_kind(n, "call needs a function call")); }
            return self.scoped(|c| {
                c.call_keyword_on(e.nth(0), dst)?;
                let t = c.tmp()?;
                c.expr(e.nth(1), t)?;
                match (cmp, sum) { (Some(i), _) => c.emit(Op::cmpv, dst, dst, t, i as i32), (_, o) => c.emit(o.unwrap_or(Op::add), dst, dst, t, 0) };
                Ok(())
            });
        }
        self.call_keyword_on(e, dst)
    }
    fn call_keyword_on(&mut self, e: Node<'t>, dst: u8) -> R {
        if !e.is(K::CallExpression) { return Err(self.nope_kind(e, "call needs a function call")); }
        let args = args_of(e);
        self.scoped(|c| {
            let win = c.tmp()?;
            c.expr(e.nth(0), win)?;
            let argc = c.args_into(args)?;
            c.reg(win + argc + 8);
            c.cur_mut().late_calls += 1;
            let labels = c.label_konst(args)?.map_or(0, |k| k + 1);
            c.emit(Op::calli, win, argc, 0, labels);
            c.emit(Op::r#move, dst, win, 1, 0);
            Ok(())
        })
    }

    // ---- within, using, try
    /// what a `try` made of a `within` or a `using` block owes; None for a plain one
    fn block_site(&mut self, n: Node<'t>) -> R<Option<BlockSite<'t>>> {
        let m = n.nth(0);
        let Some(w) = (if n.named_count() == 0 { None } else { lift::block_word(m) }) else { return Ok(None) };
        if m.row() != n.row() { return Ok(None); }
        let Some(a) = lift::sole(n.nth(1)).filter(|_| lift::is_header(m, n.nth(1))) else { return Err(self.nope_kind(w, R_BARE)) };
        let name = a.nth(0);
        if let Some(c) = n.named_kids().skip(2).find(|c| c.is(K::CatchClause)) { return Err(self.nope_kind(c.kid(0).unwrap_or(c), R_CLAUSE)); }
        if !n.named_kids().skip(2).any(|c| c.is(K::FinallyClause)) { return Err(self.nope_kind(w, R_BARE)); }
        if !w.text().eq_ignore_ascii_case(b"using") {
            if !(name.text().len() > 1 && name.text()[0] == b'$') { return Err(self.nope_kind(name, R_GLOBAL)); }
            return Ok(Some(BlockSite { using: false, name, save: 0, slot: 0 }));
        }
        let made = a.nth(1);
        if made.is(K::NewExpression) && is_new(made) && let Some(cid) = self.find_class(new_name(made).text()) && !VERBS.iter().any(|v| self.method_of(cid, v).is_some()) {
            return Err(self.nope_kind(new_name(made), R_CLASS));
        }
        if let Some(at) = n.named_kids().skip(2).find_map(|k| rebinds(k, name.text())) { return Err(self.nope_kind(at, R_REBIND)); }
        Ok(Some(BlockSite { using: true, name, save: 0, slot: 0 }))
    }
    pub fn fin_body(&mut self, f: Node<'t>, site: Option<BlockSite<'t>>) -> R {
        match site {
            Some(b) if b.using => self.using_verb(b, true)?,
            Some(b) => { self.emit(Op::gset, b.save, 0, 0, b.slot); }
            None => {}
        }
        self.body(f, 0)
    }
    /// The first of an object's Release, Destroy and Close: asked for at the block's head, called at its exit.
    fn using_verb(&mut self, b: BlockSite<'t>, at_exit: bool) -> R {
        self.scoped(|c| {
            let v = c.tmp()?;
            c.expr(b.name, v)?;
            let (t, a0, a1, win) = (c.tmp()?, c.tmp()?, c.tmp()?, c.tmp()?);
            c.reg(win + 8);
            c.emit(Op::r#move, a0, v, 1, 0);
            c.emit(Op::bcall, t, a0, 1, Builtin::isobject as i32);
            let not_obj = c.emit(Op::jfalsy, t, 0, 0, 0);
            let (mut done, mut next) = (vec![], None);
            for verb in VERBS {
                let k = match c.name_index(verb) { Ok(k) => k, Err(_) if c.eval.is_some() => continue, Err(e) => return Err(e) };
                if let Some(j) = next { c.land(j); }
                c.emit(Op::r#move, a0, v, 1, 0);
                let text = c.konst_text(verb);
                c.emit(Op::loadk, a1, 0, 0, text);
                c.emit(Op::bcall, t, a0, 2, Builtin::ismethod as i32);
                next = Some(c.emit(Op::jfalsy, t, 0, 0, 0));
                if at_exit {
                    c.emit(Op::r#move, win, v, 1, 0);
                    c.emit(Op::callm, win, 0, 0, i32::from(k));
                }
                done.push(c.emit(Op::jmp, 0, 0, 0, 0));
            }
            if let Some(j) = next { c.land(j); }
            c.land(not_obj);
            let k = c.konst_made(words!["using: ", b.name.text(), " answers none of Release, Destroy, Close"]);
            c.emit(Op::loadk, t, 0, 0, k);
            c.emit(Op::trap, t, 0, 0, 0);
            for j in done { c.land(j); }
            Ok(())
        })
    }
    fn try_stmt(&mut self, n: Node<'t>) -> R {
        let site = self.block_site(n)?;
        self.try_depth += 1;
        let r = self.try_body(n, site, self.try_depth - 1);
        self.try_depth -= 1;
        r
    }
    fn own_local(&mut self, name: &str, depth: u32) -> R<u8> {
        let name = self.keep.text(words![name, "$", depth]);
        let l = self.define(name)?;
        Ok(self.cur().locals[l].reg)
    }
    /// What `f` compiles, inside a try; with `fin`, a jump out of it runs that `finally` first. Answers the registers that borrowed in it.
    fn guarded(&mut self, fin: Option<(Node<'t>, Option<BlockSite<'t>>)>, f: impl FnOnce(&mut Self) -> R) -> R<Regs> {
        if let Some((node, site)) = fin { self.fin_regions.push(FinRegion { node, try_level: self.try_open, catch_len: self.catch_regs.len() as u32, site }); }
        self.try_open += 1;
        self.try_borrows.push(Regs::default());
        let r = f(self);
        self.try_open -= 1;
        let lent = self.try_borrows.pop().unwrap_or_default();
        if fin.is_some() { self.fin_regions.pop(); }
        r.map(|()| lent)
    }
    fn try_body(&mut self, n: Node<'t>, mut site: Option<BlockSite<'t>>, depth: u32) -> R {
        let err = self.own_local("cCatchError", depth)?;
        let clause = |k: K| n.named_kids().rev().find(|c| c.is(k));
        let (catch, fin) = (clause(K::CatchClause), clause(K::FinallyClause));
        let to = n.named_kids().position(|c| matches!(c.kind(), K::CatchClause | K::FinallyClause)).unwrap_or(n.named_count() as usize);
        if let Some(b) = &mut site {
            if !b.using {
                b.slot = self.global_slot(b.name.text())?;
                b.save = self.own_local("cWithin", depth)?;
                self.expr(b.name, b.save)?;
                self.da_write(b.save);
            }
            self.stmt(n.nth(1))?;
            if b.using { self.using_verb(*b, false)?; }
        }
        // b = 1: the error goes on when a `finally` ends, and is then reported where it was raised
        let arm = self.emit(Op::ptry, err, (fin.is_some() && catch.is_none()).into(), 0, 0);
        let da_in = self.da;
        let list: Vec<_> = n.named_kids().take(to).skip(if site.is_some() { 2 } else { 0 }).collect();
        let lent = self.guarded(fin.map(|f| (f, site)), |c| c.stmt_seq(&list))?;
        self.emit(Op::pend, 0, 0, 0, 0);
        if let Some(f) = fin { self.fin_body(f, site)?; }
        let da_norm = self.da;
        let over = self.emit(Op::jmp, 0, 0, 0, 0);
        self.land(arm);
        self.forget_borrows(lent);
        self.da = da_in;
        self.da_write(err);
        match (catch, fin) {
            (Some(k), _) => {
                let mut from = 0;
                if k.nth(0).is(K::Identifier) {
                    let l = self.define(k.nth(0).text())?;
                    let r = self.cur().locals[l].reg;
                    self.count_written(r, k.nth(0).text());
                    self.emit(Op::r#move, r, err, 1, 0);
                    self.da_write(r);
                    from = 1;
                }
                if let Some(f) = fin {
                    let held = self.own_local("cCatchHeld", depth)?;
                    let arm2 = self.emit(Op::ptry, held, 1, 0, 0);
                    let da_h = self.da;
                    let lent = self.guarded(Some((f, site)), |c| { c.catch_regs.push(err); let r = c.body(k, from); c.catch_regs.pop(); r })?;
                    self.emit(Op::pend, 0, 0, 0, 0);
                    self.fin_body(f, site)?;
                    let da_c = self.da;
                    let over2 = self.emit(Op::jmp, 0, 0, 0, 0);
                    self.land(arm2);
                    self.forget_borrows(lent);
                    self.da = da_h;
                    self.da_write(held);
                    self.held_finally(f, held, depth, site)?;
                    self.land(over2);
                    self.da = da_norm.meet(da_c);
                } else {
                    self.catch_regs.push(err);
                    self.body(k, from)?; // Zig leaves catch_regs longer when this fails
                    self.catch_regs.pop();
                    self.da = da_norm.meet(self.da);
                }
            }
            (None, Some(f)) => { self.held_finally(f, err, depth, site)?; self.da = da_norm; }
            (None, None) => self.da = da_norm,
        }
        self.land(over);
        Ok(())
    }
    /// a `finally` run while an error is held, which is raised again after it; an error it raises itself carries the held one as its cause
    fn held_finally(&mut self, f: Node<'t>, held: u8, depth: u32, site: Option<BlockSite<'t>>) -> R {
        let next = self.own_local("cCatchNext", depth)?;
        let arm = self.emit(Op::ptry, next, 1, 0, 0);
        let da = self.da;
        let lent = self.guarded(None, |c| c.fin_body(f, site))?;
        self.emit(Op::pend, 0, 0, 0, 0);
        self.emit(Op::trap, held, 1, 1, 0); // c = 1: an error held, not one raised here
        self.land(arm);
        self.forget_borrows(lent);
        self.da = da;
        self.da_write(next);
        self.emit(Op::trap, next, 1, 1, i32::from(held) + 1);
        Ok(())
    }

    // ---- choices
    fn switch_stmt(&mut self, n: Node<'t>) -> R {
        let floor = self.floor;
        let da_in = self.da;
        let (mut out, mut other): (Option<Da>, bool) = (None, false);
        let r = self.scoped(|c| {
            let subj = c.tmp()?;
            c.expr(n.nth(0), subj)?;
            c.floor = c.floor.max(subj + 1);
            c.switch_cases(n, subj, da_in, &mut out, &mut other)
        });
        self.floor = floor;
        let d = out.unwrap_or(da_in);
        self.da = if other { d } else { d.meet(da_in) }; // Zig takes da_in after the subject is computed, and sets this only from there on
        r
    }
    fn switch_cases(&mut self, n: Node<'t>, subj: u8, da_in: Da, out: &mut Option<Da>, other: &mut bool) -> R {
        let mut ends = vec![];
        for cl in n.named_kids().skip(1) {
            match cl.kind() {
                K::Comment => continue,
                K::OtherClause => {
                    self.da = da_in;
                    self.body(cl, 0)?;
                    *out = Some(out.map_or(self.da, |o| o.meet(self.da)));
                    *other = true;
                    continue;
                }
                K::CaseClause if cl.nth(0).is(K::CaseValues) && cl.nth(0).named_count() > 0 => {}
                _ => return Err(self.nope(cl)),
            }
            self.da = da_in;
            let vals = cl.nth(0);
            let (mut hits, mut skip) = (vec![], 0);
            for (i, v) in vals.named_kids().enumerate() {
                self.temp = self.floor;
                let r = self.tmp()?;
                self.expr(v, r)?;
                if i as u32 + 1 == vals.named_count() { skip = self.emit(Op::jne, subj, r, 0, 0); } else { hits.push(self.emit(Op::jeq, subj, r, 0, 0)); }
            }
            self.temp = self.floor;
            for h in hits { self.land(h); }
            self.da = da_in;
            self.body(cl, 1)?;
            *out = Some(out.map_or(self.da, |o| o.meet(self.da)));
            ends.push(self.emit(Op::jmp, 0, 0, 0, 0));
            self.land(skip);
        }
        for e in ends { self.land(e); }
        Ok(())
    }
    fn if_stmt(&mut self, n: Node<'t>, next: bool) -> R {
        let start = self.here();
        // in a `.haro` file the statement after an `if` answers on its own line
        let quirk = next && !lines_static() && if_merges_next(n) && (planted("ownbranch") || !self.haro_node(n));
        let after = |i: u32| (i + 1..n.named_count()).map(|k| n.nth(k)).find(|c| matches!(c.kind(), K::ElseifClause | K::ElseClause));
        let (mut ends, mut no, mut has_else) = (vec![], vec![], false);
        self.cond(n.nth(0), &mut no)?;
        let da_in = self.da;
        self.ln_block_quirk = quirk;
        self.body(n, 1)?;
        let mut out = self.da;
        ends.push(self.branch_end(n, 1, after(0), quirk));
        for p in no { self.land(p); }
        for i in 1..n.named_count() {
            let ch = n.nth(i);
            if !matches!(ch.kind(), K::ElseifClause | K::ElseClause) { continue; }
            self.da = da_in;
            let mut no = vec![];
            let elseif = ch.is(K::ElseifClause);
            if elseif { self.cond(ch.nth(0), &mut no)?; }
            self.ln_block_quirk = quirk;
            self.body(ch, elseif as u32)?;
            out = out.meet(self.da);
            if elseif {
                ends.push(self.branch_end(ch, 1, after(i), quirk));
            } else {
                has_else = true;
                if quirk { ends.push(self.emit(Op::jmpl, 0, 0, 0, 0)); self.emit(Op::lnhi, 0, 0, 0, 0); }
            }
            for p in no { self.land(p); }
        }
        self.da = if has_else { out } else { out.meet(da_in) };
        for p in ends { self.land(p); }
        if quirk { self.ln_pend = Some(LnRegion { start, end: self.here(), level: self.stmt_level.saturating_sub(1), srow: 0 }); }
        Ok(())
    }

    // ---- loops
    fn loop_level(&mut self, n: Node<'t>, deep: usize) -> R<usize> {
        let mut lv = 1;
        if n.named_count() > 0 {
            let v = n.nth(0);
            let t = std::str::from_utf8(trim(v.text(), b" \t\r\n")).ok().and_then(|t| t.parse::<usize>().ok());
            lv = t.filter(|_| v.is(K::Number)).ok_or_else(|| self.nope(n))?.max(1);
        }
        if lv > deep { return Err(self.nope_kind(n, "exit or loop names more loops than enclose it")); }
        Ok(lv)
    }
    fn enter_loop(&mut self) {
        self.breaks.push(vec![]);
        self.loop_try.push(self.try_open);
        self.loop_fin.push(self.fin_regions.len() as u32);
        self.continues.push(vec![]);
    }
    fn continue_at(&mut self, at: u32) { for p in self.continues.pop().unwrap_or_default() { self.code[p as usize].d = at as i32; } }
    fn leave_loop(&mut self) {
        self.loop_try.pop();
        self.loop_fin.pop();
        for p in self.breaks.pop().unwrap_or_default() { self.land(p); }
    }
    fn while_stmt(&mut self, n: Node<'t>) -> R {
        self.turns("while");
        self.enter_loop();
        let keeps = self.keeps(n);
        let top = self.here();
        self.ask_keeps(&keeps, None)?;
        let mut no = vec![];
        self.cond(n.nth(0), &mut no)?;
        let da_in = self.da;
        self.body(n, 1)?;
        self.da = da_in;
        self.continue_at(top);
        self.emit(Op::jmp, 0, 0, 0, top as i32);
        for p in no { self.land(p); }
        self.leave_loop();
        Ok(())
    }
    fn do_again_stmt(&mut self, n: Node<'t>) -> R {
        let Some(last) = n.named_count().checked_sub(1) else { return Err(self.nope(n)) };
        self.turns("do");
        self.enter_loop();
        let keeps = self.keeps(n);
        let top = self.here();
        self.ask_keeps(&keeps, None)?;
        let da_in = self.da;
        self.body_to(n, 0, last)?;
        self.da = da_in;
        let mut no = vec![];
        self.cond(n.nth(last), &mut no)?;
        self.emit(Op::jmp, 0, 0, 0, top as i32);
        for p in no { self.land(p); }
        self.ask_keeps(&keeps, None)?;
        self.continue_at(top);
        self.leave_loop();
        Ok(())
    }
    fn for_stmt(&mut self, n: Node<'t>) -> R {
        let (floor, loops, counts) = (self.floor, self.active_loops.len(), self.counters.len());
        self.turns("for");
        let r = self.for_body(n);
        self.counters.truncate(counts);
        self.floor = floor;
        self.active_loops.truncate(loops);
        r?;
        let name = n.nth(0).text();
        if !self.hidden_counter(name) { self.retire(name); }
        Ok(())
    }
    /// a loop's variable that is a global or an attribute: the count is kept in a register of its own
    fn hidden_counter(&mut self, name: &'t [u8]) -> bool {
        name.len() > 1 && matches!(name[0], b'$' | b'@')
            || !matches!(name.first(), None | Some(b'$' | b'@')) && self.cur().name == PROLOGUE && self.lookup(name).is_none() && self.declared_attr(name).is_some()
    }
    fn for_body(&mut self, n: Node<'t>) -> R {
        let (v, name) = (n.nth(0), n.nth(0).text());
        let step = n.kids().any(|k| k.is(K::Step));
        if self.spell.on && self.eval.is_none() { self.letter_shape(name, true); }
        let hidden = self.hidden_counter(name);
        // where the count is written each turn, when it is not a local
        let mut store = None;
        let ctr = if hidden {
            store = Some(if name[0] == b'$' {
                (Op::gset, self.global_slot(name)?)
            } else {
                let slot = if name[0] == b'@' { self.attr_slot(name) } else { self.declared_attr(name) };
                (Op::sattr, slot.ok_or_else(|| self.nope_kind(v, "@attribute outside a class"))? as i32)
            });
            self.temp = self.floor.max(self.locals_top());
            self.tmp()?
        } else {
            if self.loop_var_in_use(name) { return Err(self.nope_kind(v, REUSED)); }
            self.unretire(name);
            let l = self.define(name)?;
            let r = self.cur().locals[l].reg;
            self.temp = self.temp.max(r + 1);
            r
        };
        let limit = self.tmp()?;
        let by = if step { self.tmp()? } else { 0 };
        self.floor = self.floor.max(limit.max(by) + 1);
        self.expr(n.nth(1), ctr)?;
        if !hidden { self.da_write(ctr); }
        self.expr(n.nth(2), limit)?;
        if step { self.expr(n.nth(3), by)?; }
        self.counted(ctr, limit, by, step);
        self.emit(Op::forprep, ctr, limit, by, step as i32);
        if !hidden {
            self.active_loops.push(name);
            self.counters.push(ctr);
        }
        self.enter_loop();
        let first = self.emit(Op::jmp, 0, 0, 0, 0);
        let top = self.here();
        let put = |c: &mut Self| match store {
            Some((Op::gset, at)) => { c.emit(Op::gset, ctr, 0, 0, at); }
            Some((o, at)) => { c.emit(o, 0, ctr, 0, at); }
            None => {}
        };
        put(self);
        let keeps = self.keeps(n);
        self.ask_keeps(&keeps, None)?;
        let da_in = self.da;
        self.body(n, if step { 4 } else { 3 })?;
        self.da = da_in;
        self.continue_at(self.here());
        self.land(first);
        self.emit(if step { Op::forloops } else { Op::forloop }, ctr, limit, by, top as i32);
        put(self);
        self.ask_keeps(&keeps, Some(name))?;
        self.leave_loop();
        Ok(())
    }
    /// whether the function being compiled promises to end
    fn ends(&self) -> bool { self.eval.is_none() && self.cur().promise & TOTAL != 0 && !planted("held-loops") }
    /// In a function that promises to end a count is exact: it is asked before the first turn.
    pub fn counted(&mut self, ctr: u8, limit: u8, by: u8, step: bool) {
        if self.ends() { self.emit(Op::held, ctr, limit, by, i32::from(step)); }
    }
    fn for_in_stmt(&mut self, n: Node<'t>) -> R {
        let (floor, loops) = (self.floor, self.active_loops.len());
        self.turns("for");
        let r = self.for_in_body(n);
        self.floor = floor;
        self.active_loops.truncate(loops);
        r?;
        self.retire(n.nth(0).text());
        Ok(())
    }
    fn for_in_body(&mut self, n: Node<'t>) -> R {
        let (v, name, src) = (n.nth(0), n.nth(0).text(), n.nth(1));
        let step = n.kids().any(|k| k.is(K::Step));
        let line = (self.row, self.file);
        if matches!(name.first(), Some(b'$' | b'@')) { return Err(self.nope_kind(v, "for-in over a $global or @attribute variable")); }
        if self.loop_var_in_use(name) { return Err(self.nope_kind(v, REUSED)); }
        self.unretire(name);
        let l = self.define(name)?;
        let x = self.cur().locals[l].reg;
        self.temp = self.temp.max(x + 1);
        let (list, idx, limit, mut by) = if step {
            let (by, idx, limit) = (self.tmp()?, self.tmp()?, self.tmp()?);
            self.expr(n.nth(2), by)?;
            self.emit(Op::loadi, idx, 0, 0, 1);
            self.emit(Op::loadi, limit, 0, 0, 0);
            self.emit(Op::forprep, idx, limit, by, 1);
            let holder = self.tmp()?;
            let list = self.borrow_operand(src, holder)?;
            self.floor = self.floor.max(holder.max(limit) + 1);
            (list, idx, limit, by)
        } else {
            let holder = self.tmp()?;
            let list = self.borrow_operand(src, holder)?;
            let (idx, limit) = (self.tmp()?, self.tmp()?);
            self.floor = self.floor.max(limit + 1);
            self.emit(Op::loadi, idx, 0, 0, 0);
            (list, idx, limit, 0)
        };
        if !step { by = 0; }
        // how long the list is when the loop begins: in a function that ends it turns no more than that
        let long = if self.ends() {
            let long = self.tmp()?;
            self.floor = self.floor.max(long + 1);
            self.emit(Op::dlen, long, list, 0, 2);
            if step { self.counted(idx, long, by, true); }
            Some(long)
        } else {
            None
        };
        self.active_loops.push(name);
        self.enter_loop();
        let first = self.emit(Op::jmp, 0, 0, 0, 0);
        let top = self.here();
        self.emit(Op::iget, x, list, idx, 0);
        if self.spell.on && self.eval.is_none() && self.letter_shape(name, true) && let Some(p) = letter(name) && Self::is_checked(p.l) {
            self.emit_letter_check(x, p.l, name);
        }
        let da_in = self.da;
        self.da_write(x);
        let keeps = self.keeps(n);
        self.ask_keeps(&keeps, None)?;
        self.body(n, if step { 3 } else { 2 })?;
        self.da = da_in;
        self.continue_at(self.here());
        self.emit(Op::vsetq, list, idx, x, 0);
        self.land(first);
        (self.row, self.file) = line;
        self.emit(Op::dlen, limit, list, 0, 2);
        if let Some(long) = long { self.emit(Op::held, limit, long, 0, 2); }
        self.emit(if step { Op::forloops } else { Op::forloop }, idx, limit, by, top as i32);
        self.ask_keeps(&keeps, Some(name))?;
        self.leave_loop();
        Ok(())
    }
}
