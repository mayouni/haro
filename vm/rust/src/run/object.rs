//! Objects: their attributes by name, those a program gives them as it runs, and the classes that hold a judged thing.
use super::program::JUDGED;
use super::words::{BADPARAM, letter_holds, letter_plural, letter_word, low, type_article};
use super::{At, Got, Machine, NIL, Next, Operator, Raise};
use crate::op::{Instr, Op};
use crate::plan::held;
use crate::plant::planted;
use crate::value::{List, Mark, Obj, P, Value, keep, release};
use crate::words;

/// the modes an attribute is named with: `RAW` asks no accessor
const RAW: u8 = 1;
const FIXED: [&str; 4] = [
    "Error (SENTENCE_FIXED) : a sentence is not written into -- its text is taken, changed and judged again",
    "Error (PLACE_FIXED) : a place is not written into -- its text is judged again by its root",
    "Error (INVOCATION_FIXED) : an invocation is not written into -- its arguments are judged again by its command",
    "Error (ENDPOINT_FIXED) : an endpoint is not written into -- its address is judged again by its peer",
];

/// which of the judged things a value is
#[derive(Clone, Copy, PartialEq, Eq)]
pub(super) enum Judged {
    Sentence,
    Place,
    Invocation,
    Endpoint,
}

/// the word a header names a judged thing with
fn handle_word(j: Judged) -> &'static str {
    match j {
        Judged::Sentence => "sentence",
        Judged::Place => "place",
        Judged::Invocation => "invocation",
        Judged::Endpoint => "endpoint",
    }
}

/// what every letter lets pass: none, and the empty text
fn passes(v: Value) -> bool {
    matches!(v, Value::Nil(_)) || matches!(v, Value::Str(t) if t.bytes.is_empty())
}

const _: () = assert!(JUDGED.len() == FIXED.len());

/// the place, after its name, of an attribute that no class declares
pub(super) fn extra_at(o: P<Obj>, name: &[u8]) -> Option<usize> {
    let x = o.extra?;
    (0..x.items.len() / 2).map(|k| k * 2 + 1).find(|&k| super::map::is_named(x.items[k - 1], name))
}

/// The classes of a program that hold what was judged, and which of `JUDGED` each is. The file that the person who runs a court names is a place.
/// A program may hold one of them twice: a court that stands in a folder of its own, beside its libraries, and loads a language whose court
/// stands in Haro's.
pub(super) fn judged_classes(classes: &[super::Class]) -> Vec<(u16, usize)> {
    let which = |c: &super::Class| {
        let name = if c.name.eq_ignore_ascii_case(b"harofile") { &b"haroplace"[..] } else { c.name.as_ref() };
        JUDGED.iter().position(|n| name.eq_ignore_ascii_case(n))
    };
    let mut all: Vec<_> = classes.iter().enumerate().filter_map(|(i, c)| Some((i as u16, which(c)?))).collect();
    if planted("judged-twice") {
        let each = all.clone();
        all.retain(|c| !each.iter().any(|d| d.1 == c.1 && d.0 > c.0));
    }
    all
}

impl Machine {
    pub(super) fn judged(&self, v: Value) -> Option<Judged> {
        let Value::Obj(o) = v else { return None };
        let which = self.judged.iter().find(|c| c.0 == o.class)?.1;
        Some([Judged::Sentence, Judged::Place, Judged::Invocation, Judged::Endpoint][which])
    }

    pub(super) fn is(&self, v: Value, what: Judged) -> bool {
        self.judged(v) == Some(what)
    }

    /// an attribute of the object the running method belongs to, which no class declares
    pub(super) fn own_extra(&self, at: At, name: &[u8]) -> Option<Value> {
        let Value::Obj(o) = self.get(at, 0) else { return None };
        Some(o.extra?.items[extra_at(o, name)?])
    }

    /// the slot of an attribute in the objects of a class: the last class that declares it is asked first
    pub(super) fn slot(&self, class: u16, name: u32) -> Option<u32> {
        self.classes.get(usize::from(class))?.attributes.iter().find(|a| a.0 == name).map(|a| a.1)
    }

    pub(super) fn attribute_name(&self, class: u16, slot: u32) -> Vec<u8> {
        let n = self.classes.get(usize::from(class)).and_then(|c| c.attributes.iter().find(|a| a.1 == slot));
        n.map_or_else(|| b"?".to_vec(), |a| self.name(a.0 as i32))
    }

    #[cold]
    #[inline(never)]
    pub(super) fn no_slot(&mut self, o: P<Obj>, slot: i32) -> Next {
        // the instruction is run again on an object that has it now
        if self.grown(o) {
            return Next::Go;
        }
        self.said = words!["Haro internal: attribute slot ", slot, " of ", o.slots.len(), " on class ", u32::from(o.class)];
        Raise
    }

    #[cold]
    #[inline(never)]
    pub(super) fn unset_attribute(&mut self, o: P<Obj>, slot: i32) -> Next {
        let name = self.attribute_name(o.class, slot.cast_unsigned());
        let _: Got<()> = self.r24(&name);
        Raise
    }

    /// An attribute asked by its name: of an object whose class is not known until the program runs
    #[inline(never)]
    pub(super) fn named_attribute(&mut self, pc: u32, base: u32, i: Instr) -> Next {
        let at = At { pc, base, depth: 0 };
        let write = i.op == Op::sattrn;
        let v = self.get(at, if write { i.a } else { i.b });
        let Value::Obj(mut o) = v else { return self.raise(BADPARAM) };
        let new = if write { self.get(at, i.b) } else { NIL };
        if write
            && let Some(j) = self.judged(v)
            && matches!(o.slots.get(4), Some(Value::Bool(true)))
            && !planted("fixed")
        {
            return self.raise(FIXED[j as usize]);
        }
        let slot = self.slot(o.class, i.d.cast_unsigned());
        let extra = if slot.is_none() || o.extra.is_some() { extra_at(o, &self.names[i.d as usize]) } else { None };
        if i.c != RAW
            && (slot.is_some() || extra.is_some())
            && let Some(m) = self.accessor(v, i.d, write, i.c, base)
        {
            let kind = if write { 4 } else { 1 };
            return self.ask_operator(Operator { of: v, with: new, name: "", kind, method: Some((m, write)) });
        }
        if slot.is_some_and(|s| s as usize >= o.slots.len()) {
            self.grown(o);
        }
        let mut held;
        let place = match (slot, extra, o.extra) {
            (Some(s), ..) => o.slots.get_mut(s as usize),
            (None, Some(x), Some(l)) => {
                held = l;
                held.items.get_mut(x)
            }
            _ => return self.no_attribute(o, i.d),
        };
        let Some(place) = place else { return self.no_slot(o, slot.unwrap_or(0) as i32) };
        if write {
            keep(new);
            release(std::mem::replace(place, new));
        } else {
            let v = *place;
            self.set(at, i.a, v);
        }
        Next::Go
    }

    #[cold]
    #[inline(never)]
    fn no_attribute(&mut self, o: P<Obj>, name: i32) -> Next {
        let asked = self.name(name);
        if o.record == 0 {
            self.said = words!["Error (R12) : Error in property name, property not found: ", asked[..asked.len().min(64)].to_ascii_lowercase()];
            return Raise;
        }
        let mut said = words!["Error (NO_FIELD) : `", self.name(i32::from(o.record) - 1), "` has no field `", asked, "`"];
        let fields = self.classes[usize::from(o.class)].attributes.iter().map(|a| self.name(a.0 as i32));
        let near = fields.map(|f| (distance(&asked, &f), f)).filter(|(d, _)| *d < 3).min_by_key(|(d, _)| *d);
        if let Some((_, f)) = near {
            said.extend(words![" -- did you mean ", f]);
        }
        self.said = said;
        Raise
    }

    /// `AddAttribute`: an attribute no class declares, which holds "NULL" until it is given a value
    pub(super) fn ensure_extra(&mut self, mut o: P<Obj>, name: &[u8]) {
        if self.name_place(name).is_some_and(|n| self.slot(o.class, n).is_some()) || extra_at(o, name).is_some() {
            return;
        }
        let x = *o.extra.get_or_insert_with(|| {
            let l = List::room(4);
            keep(Value::Vec(l));
            l
        });
        let mut x = x;
        x.push(Value::text(name[..name.len().min(256)].to_ascii_lowercase()));
        x.push(Value::text("NULL"));
    }

    /// A name a method writes with no declaration: a global when one was given a value, else an attribute of the object from now on
    #[inline(never)]
    pub(super) fn global_or_attribute(&mut self, base: u32, i: Instr) -> Value {
        if i.c == 0 && self.given[i.d as usize] {
            return self.globals[i.d as usize];
        }
        let name = if i.c == 0 { self.global_name(i.d) } else { self.name(i.d) };
        if let Value::Obj(o) = self.regs[base as usize] {
            self.ensure_extra(o, &name);
        }
        Value::text("NULL")
    }

    /// `ClassName(o)`, and `ParentClassName(o)`
    pub(super) fn class_name(&mut self, v: Value, i: Instr) -> Got<Value> {
        let Value::Obj(o) = v else {
            let said = self.const_text(i.d);
            return self.fail(said);
        };
        let c = &self.classes[usize::from(o.class)];
        if i.c != 1 {
            return Ok(c.lower);
        }
        Ok(c.parent.map_or_else(|| Value::text(""), |p| self.classes[usize::from(p)].lower))
    }

    // ---- the letter of a name

    /// what a name's letter says of a value, where a file of `.haro` code gives the name one
    #[inline(never)]
    pub(super) fn letter_check(&mut self, at: At, i: Instr) -> Got<()> {
        let mut v = self.get(at, i.a);
        if i.c == 1 && self.ring_caller(at.depth) && !planted("crossing") {
            // what `.ring` code gives a parameter becomes what its letter says, where nothing is lost
            match (v, i.b) {
                (Value::Num(f), l) if l != b'f' => {
                    if let Some(d) = super::arith::shortest(f) {
                        v = d.into();
                        self.put(at, i.a, v);
                    }
                }
                (Value::Vec(l), b'm') if !l.map => {
                    v = self.map_of(l)?;
                    self.set(at, i.a, v);
                }
                (Value::Int(n @ 0..=1), b'b') => {
                    self.put(at, i.a, Value::Bool(n == 1));
                    return Ok(());
                }
                _ => {}
            }
        }
        let name = self.const_text(i.d);
        self.letter_of_value(v, i.b, i.c, name)
    }

    /// Whether a value is what a name's letter says, and its items what the letter after a `v` says; else the refusal. None and the empty text
    /// pass.
    fn letter_of_value(&mut self, v: Value, l: u8, item: u8, name: &[u8]) -> Got<()> {
        if item > 1
            && let Value::Vec(l) = v
            && !l.closure
        {
            let bad = l.items.iter().position(|x| !letter_holds(item, *x) && !passes(*x));
            if let Some(k) = bad {
                let what = words!["` is lettered v", item as char, ", a vector of ", letter_plural(item), ", and its item ", k + 1, " is "];
                return self.fail(words!["Error (TYPE_LETTER) : `", name, what, type_article(l.items[k])]);
            }
        }
        let judged = match l {
            b'h' => matches!(self.judged(v), Some(Judged::Place | Judged::Invocation | Judged::Endpoint)) || letter_holds(b'h', v),
            b's' => self.is(v, Judged::Sentence),
            l => letter_holds(l, v),
        };
        if judged || passes(v) || planted("letter") {
            return Ok(());
        }
        if item > 1 {
            let what = words!["` is lettered v", item as char, ", a vector of ", letter_plural(item), ", and is given "];
            return self.fail(words!["Error (TYPE_LETTER) : `", name, what, type_article(v)]);
        }
        self.fail(words!["Error (TYPE_LETTER) : `", name, "` is lettered ", l as char, ", ", letter_word(l), ", and is given ", type_article(v)])
    }

    /// What `of` says of a value, and the refusal when it is not so: `of` the letter of what is held, its word, and the constant that names a
    /// choice; `name` what holds it, or the definition that answers it. None passes, and the empty text where its letter lets it.
    pub(super) fn of_refuses(&self, v: Value, (kind, word, head): (u8, &[u8], i32), name: &[u8], answer: bool) -> Option<Vec<u8>> {
        if matches!(v, Value::Nil(_)) || kind != b'k' && passes(v) {
            return None;
        }
        let gives = if answer { ", and answers " } else { ", and is given " };
        // what a name is given is of its letter when this is asked; an answer has none
        let (code, is, what) = match (kind, self.judged(v)) {
            (b's', Some(Judged::Sentence)) => {
                let of = if let Value::Obj(o) = v { o.slots.first().and_then(|l| l.bytes()) } else { None };
                if of == Some(word) {
                    return None;
                }
                let is = if answer { "answers a sentence of " } else { "is a sentence of " };
                ("SENTENCE_OF_ANOTHER", words![is, word], words!["a sentence of ", of.unwrap_or(b"?")])
            }
            (b's', _) if answer => {
                let what = if matches!(v, Value::Str(_)) { "a text" } else { "no sentence" };
                ("SENTENCE_EXPECTED", words!["answers a sentence of ", word], what.into())
            }
            (b'h', Some(j @ (Judged::Place | Judged::Endpoint | Judged::Invocation))) => {
                let of = handle_word(j);
                if of.as_bytes() == word {
                    return None;
                }
                ("HANDLE_OF_ANOTHER", words![if answer { "answers " } else { "holds " }, held(kind, word)], held(kind, of.as_bytes()).into())
            }
            (b'h', _) if letter_holds(b'h', v) => {
                ("HANDLE_OF_ANOTHER", words![if answer { "answers " } else { "holds " }, held(kind, word)], "a handle".into())
            }
            (b'h', _) if answer => ("HANDLE_EXPECTED", words!["answers ", held(kind, word)], type_article(v).into()),
            (b'k', _) => {
                let its = self.consts.get(head as usize);
                if let (Value::Str(t), Some(Value::Str(h))) = (v, its)
                    && matches!((&t.mark, &h.mark), (Mark::Choice(a), Mark::Head(b)) if a == b)
                {
                    return None;
                }
                let word = its.and_then(|h| h.bytes()).unwrap_or(word);
                let is = if answer { words!["answers a value of ", word] } else { words!["is of ", word] };
                if v.is_choice() {
                    ("CHOICE_OF_ANOTHER", is, words!["a value of ", self.choice_name(v)])
                } else {
                    ("CHOICE_EXPECTED", is, type_article(v).into())
                }
            }
            _ => return None,
        };
        (!planted("of")).then(|| words!["Error (", code, ") : `", name, "` ", is, gives, what])
    }

    /// Before a value becomes an attribute of an object, in a `.haro` file: what the object's class says the attribute holds.
    pub(super) fn attribute_asked(&mut self, to: Value, v: Value, name: u32) -> Got<()> {
        let Value::Obj(o) = to else { return Ok(()) };
        let asks = &self.classes[usize::from(o.class)].asks;
        let Ok(k) = asks.binary_search_by_key(&name, |a| a.name) else { return Ok(()) };
        let a = &asks[k];
        if a.of == 0 && a.item == 0 && letter_holds(a.l, v) && !matches!(a.l, b's') {
            return Ok(());
        }
        if a.l != 0 && !planted("askletter") {
            let (l, item, used) = (a.l, a.item, a.used.clone());
            self.letter_of_value(v, l, item, &used)?;
        }
        let a = &self.classes[usize::from(o.class)].asks[k];
        if a.of != 0
            && let Some(why) = self.of_refuses(v, (a.of, &a.word, a.head), &a.used, false)
        {
            return self.fail(why);
        }
        Ok(())
    }

    /// a function a library holds that no `.haro` or `.ring` file defines. Asked before each call: what was found is kept, since the engine's
    /// libraries hold more than three thousand
    pub(super) fn native_named(&mut self, place: i32) -> Got<()> {
        if self.found(place).is_some() {
            return Ok(());
        }
        let name = self.name(place);
        if let Some(f) = self.native(&name) {
            self.keep_found(place, f);
            return Ok(());
        }
        let name = low(&name);
        self.r3(&name)
    }
}

/// how many letters part two names, 3 for any more, whatever their case
fn distance(a: &[u8], b: &[u8]) -> usize {
    if a.len() > 64 || b.len() > 64 {
        return 3;
    }
    let mut row: Vec<usize> = (0..=b.len()).collect();
    for (i, x) in a.iter().enumerate() {
        let mut corner = std::mem::replace(&mut row[0], i + 1);
        for (j, y) in b.iter().enumerate() {
            let other = corner + usize::from(!x.eq_ignore_ascii_case(y));
            corner = row[j + 1];
            row[j + 1] = other.min(corner + 1).min(row[j] + 1);
        }
    }
    row[b.len()].min(3)
}
