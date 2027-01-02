//! What a compiled program is to the machine: its code, its constants as values, and the tables an instruction looks in -- the method of
//! each class for each name, where each attribute stands, which function each instruction belongs to.
use crate::compile::konst::{CHOICE, HEAD, Konst, choice_head};
use crate::compile::{ClassInfo, Compiler, Func, link};
use crate::decimal::Dec;
use crate::kept::{In, Pack, pack, put_runs, take_runs};
use crate::op::Instr;
use crate::order::InOrder;
use crate::plant::planted;
use crate::promise::{TOTAL, USES};
use crate::value::{Mark, NIL, Value};

pub const NO_FN: u32 = u32::MAX;
/// a method that may be given any number of arguments: the compiler does not say how many it takes
pub const UNCHECKED: u8 = 0xFF;

/// The classes of what a declaration judged: a sentence, a place, an invocation, an endpoint
pub(super) const JUDGED: [&[u8]; 4] = [b"harosentence", b"haroplace", b"haroinvocation", b"haroendpoint"];

#[derive(Clone, Debug, Default)]
pub struct Local {
    pub name: Vec<u8>,
    pub reg: u8,
    pub boxed: bool,
}

#[derive(Clone, Debug, Default)]
pub struct Function {
    pub name: Vec<u8>,
    pub entry: u32,
    pub frame: u8,
    pub mask: u64,
    /// the class it is a method of
    pub owner: Option<u16>,
    pub locals: Vec<Local>,
    /// what it says on its header's line (promise.rs)
    pub promise: u16,
}

impl Function {
    pub fn promises(&self) -> bool {
        self.promise & (USES | TOTAL) != 0
    }
}

#[derive(Clone, Copy, Debug)]
pub struct Method {
    pub entry: u32,
    pub frame: u8,
    /// the number of its mask, 0xFF for none
    pub mask: u8,
    /// how many arguments it takes, or `UNCHECKED`
    pub params: u8,
    /// a function given to an object with `AddMethod`: no parameter of it is the object
    pub shift: bool,
}

/// What a class of a `.haro` file says an attribute of its objects holds: the letter of its name and that of its items, 0 for none that is
/// checked, and what stands after its `of`.
#[derive(Clone, Debug)]
pub struct Ask {
    /// the number of the attribute's name
    pub name: u32,
    /// the name as the class writes it
    pub used: Vec<u8>,
    pub l: u8,
    pub item: u8,
    /// the letter of what `of` names, 0 for none, and the word; the constant that names a choice
    pub of: u8,
    pub word: Vec<u8>,
    pub head: i32,
}

#[derive(Clone, Debug)]
pub struct Class {
    pub name: Vec<u8>,
    /// its name in lowercase, a constant
    pub lower: Value,
    pub parent: Option<u16>,
    /// how many attributes its objects hold
    pub slots: u32,
    /// the number of each attribute's name, and its slot: those the class declares, then its parents'
    pub attributes: Vec<(u32, u32)>,
    /// what is asked of each attribute that says it, in the order of their names' numbers
    pub asks: Vec<Ask>,
    /// the function that gives a new object its attributes' first values
    pub prologue: u32,
}

/// How the top of the program came out of the compiler
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum Whole {
    #[default]
    Yes,
    /// a statement of it was refused
    Stops,
    /// what it calls was
    Calls,
}

#[derive(Default)]
pub struct Program {
    pub code: Vec<Instr>,
    pub rows: Vec<u32>,
    pub files: Vec<u16>,
    pub file_names: Vec<Vec<u8>>,
    pub consts: Vec<Value>,
    pub names: Vec<Vec<u8>>,
    pub global_names: Vec<Vec<u8>>,
    pub functions: Vec<Function>,
    /// the function of each instruction, `NO_FN` for none
    pub of: Vec<u32>,
    pub classes: Vec<Class>,
    pub dispatch: Vec<u32>,
    pub methods: Vec<Method>,
    pub getters: Vec<u32>,
    pub setters: Vec<u32>,
    pub main: u32,
    /// where the program begins; None for one that has nothing to run
    pub start: Option<u32>,
    pub whole: Whole,
    /// the place of its root among the files: a library's stand before it
    pub root: usize,
    /// its root is a `.haro` file
    pub haro: bool,
    /// whether each file is in the proof profile; nothing when none is
    pub proof: Vec<bool>,
}

// ---- a program as a kept file holds it

pack!(Local, Local { name, reg, boxed });
pack!(Function, Function { name, entry, frame, mask, owner, locals, promise });
pack!(Method, Method { entry, frame, mask, params, shift });
pack!(Ask, Ask { name, used, l, item, of, word, head });
pack!(Class, Class { name, lower, parent, slots, attributes, asks, prologue });

impl<'t> Pack<'t> for Whole {
    fn put(&self, out: &mut Vec<u8>) {
        out.push(*self as u8);
    }

    fn take(from: &mut In<'t>) -> Option<Whole> {
        [Whole::Yes, Whole::Stops, Whole::Calls].get(usize::from(u8::take(from)?)).copied()
    }
}

/// a constant, which is a number, a yes or no, or a text
impl<'t> Pack<'t> for Value {
    fn put(&self, out: &mut Vec<u8>) {
        match *self {
            Value::Int(i) => (1u8, i).put(out),
            Value::Num(f) => (2u8, f).put(out),
            Value::Bool(b) => (3u8, b).put(out),
            Value::Dec { s, c } => (4u8, Dec { c, s }).put(out),
            Value::Str(t) => {
                let (how, id) = match t.mark {
                    Mark::Choice(id) => (6u8, id),
                    Mark::Head(id) => (7, id),
                    _ => (5, 0),
                };
                (how, id).put(out);
                (&t.bytes[..]).put(out);
            }
            _ => out.push(0),
        }
    }

    fn take(from: &mut In<'t>) -> Option<Value> {
        Some(match u8::take(from)? {
            0 => NIL,
            1 => Value::Int(Pack::take(from)?),
            2 => Value::Num(Pack::take(from)?),
            3 => Value::Bool(Pack::take(from)?),
            4 => Dec::take(from)?.into(),
            how @ 5..=7 => {
                let id = u32::take(from)?;
                let mark = [Mark::Plain, Mark::Choice(id), Mark::Head(id)].into_iter().nth(usize::from(how - 5))?;
                Value::pinned(<&[u8]>::take(from)?, mark)
            }
            _ => return None,
        })
    }
}

impl<'t> Pack<'t> for Program {
    fn put(&self, out: &mut Vec<u8>) {
        put_runs(&self.files, out);
        put_runs(&self.of, out);
        // a class answers a few of the names of a program
        self.dispatch.len().put(out);
        self.dispatch.iter().zip(0u32..).filter(|x| *x.0 != 0).map(|(m, at)| (at, *m)).collect::<Vec<_>>().put(out);
        self.code.put(out);
        self.rows.put(out);
        self.file_names.put(out);
        self.consts.put(out);
        self.names.put(out);
        self.global_names.put(out);
        self.functions.put(out);
        self.classes.put(out);
        self.methods.put(out);
        self.getters.put(out);
        self.setters.put(out);
        self.main.put(out);
        self.start.put(out);
        self.whole.put(out);
        self.root.put(out);
        self.haro.put(out);
        self.proof.put(out);
    }

    fn take(from: &mut In<'t>) -> Option<Program> {
        Some(Program {
            files: take_runs(from)?,
            of: take_runs(from)?,
            dispatch: {
                let mut all = vec![0; usize::take(from)?];
                for (at, m) in Vec::<(u32, u32)>::take(from)? {
                    *all.get_mut(at as usize)? = m;
                }
                all
            },
            code: Pack::take(from)?,
            rows: Pack::take(from)?,
            file_names: Pack::take(from)?,
            consts: Pack::take(from)?,
            names: Pack::take(from)?,
            global_names: Pack::take(from)?,
            functions: Pack::take(from)?,
            classes: Pack::take(from)?,
            methods: Pack::take(from)?,
            getters: Pack::take(from)?,
            setters: Pack::take(from)?,
            main: Pack::take(from)?,
            start: Pack::take(from)?,
            whole: Pack::take(from)?,
            root: Pack::take(from)?,
            haro: Pack::take(from)?,
            proof: Pack::take(from)?,
        })
    }
}

/// the number of a value's type, as `istag` asks it
pub(super) fn tag(v: Value) -> i32 {
    match v {
        Value::Nil(_) => 0,
        Value::Int(_) => 1,
        Value::Num(_) => 2,
        Value::Str(_) => 3,
        Value::Vec(_) => 4,
        Value::Obj(_) => 5,
        Value::Dll(_) => 6,
        Value::Ptr(_) => 7,
        Value::Bool(_) => 8,
        Value::Dec { .. } => 9,
    }
}

pub(super) fn constant(k: &Konst) -> Value {
    match *k {
        Konst::Int(i) => Value::Int(i),
        Konst::Num(f) => Value::Num(f),
        Konst::Bool(b) => Value::Bool(b),
        Konst::Dec(d) => d.into(),
        Konst::Text(t, mark) => {
            let id = mark & !(CHOICE | HEAD);
            let mark = match (mark & CHOICE != 0, mark & HEAD != 0) {
                (false, _) => Mark::Plain,
                (true, false) => Mark::Choice(id),
                (true, true) => Mark::Head(id),
            };
            Value::pinned(t, mark)
        }
    }
}

impl Program {
    pub fn of(c: &Compiler, p: &link::Program) -> Program {
        let names: Vec<Vec<u8>> = c.names.iter().map(|n| n.to_vec()).collect();
        let consts: Vec<Value> = c.konst.iter().map(constant).collect();
        let functions: Vec<Function> = c.funcs.iter().map(Program::function).collect();
        let (dispatch, methods) = Program::methods(c);
        let classes = c.classes.iter().zip(&p.class_names).map(|(x, name)| Program::class(c, x, consts[*name as usize])).collect();
        let by = |prefix: &[u8]| {
            let place = |n: &Vec<u8>| c.name_map.get(&[prefix, &n.to_ascii_lowercase()].concat()).map_or(NO_FN, |i| u32::from(*i));
            names.iter().map(place).collect()
        };
        let main = c.main_fn.map(|m| m as usize);
        // without a statement at the top, a program starts with its function Main
        let begins: &[u8] = if c.funcs.iter().any(|f| f.is_main) { b"@@main" } else { b"main" };
        let of = |test: fn(&crate::compile::Func) -> bool| c.funcs.iter().any(|f| f.name.eq_ignore_ascii_case(begins) && test(f));
        Program {
            code: c.code.clone(),
            rows: c.rows.clone(),
            files: c.file_ids.clone(),
            file_names: c.files.iter().map(|f| f.name.as_bytes().to_vec()).collect(),
            global_names: c.globals.iter().map(|g| g.to_vec()).collect(),
            of: Program::of_instructions(c, p.body_end),
            classes,
            dispatch,
            methods,
            getters: by(b"get"),
            setters: by(b"set"),
            main: main.map_or(NO_FN, |m| m as u32),
            start: p.entry.or_else(|| main.map(|m| c.funcs[m].tramp)),
            whole: if of(|f| f.poisoned_own) {
                Whole::Stops
            } else if of(|f| f.poisoned) {
                Whole::Calls
            } else {
                Whole::Yes
            },
            root: c.base.files,
            haro: c.files.get(c.base.files).is_some_and(|f| f.haro),
            proof: if c.files.iter().any(|f| f.profile.is_some()) { c.files.iter().map(|f| f.profile.is_some()).collect() } else { vec![] },
            names,
            consts,
            functions,
        }
    }

    pub(super) fn function(f: &Func) -> Function {
        Function {
            name: f.name.to_vec(),
            entry: f.entry,
            frame: f.frame,
            mask: f.mask,
            owner: f.owner,
            locals: f.locals.iter().map(|l| Local { name: l.name.to_vec(), reg: l.reg, boxed: l.class.boxed() }).collect(),
            promise: f.promise,
        }
    }

    pub(super) fn method(g: &Func) -> Method {
        let this = g.params.first().is_some_and(|p| p.eq_ignore_ascii_case(b"this"));
        let params = u8::try_from(g.params.len() - usize::from(this)).unwrap_or(UNCHECKED);
        let mask = if g.id < link::MASKS { g.id as u8 } else { link::NO_MASK };
        Method { entry: g.entry, frame: g.frame, mask, params, shift: false }
    }

    /// the function of each instruction: from where one begins to where the next one does
    fn of_instructions(c: &Compiler, end: u32) -> Vec<u32> {
        let mut of = vec![NO_FN; c.code.len()];
        let mut begins: Vec<(u32, u32)> = c.funcs.iter().zip(0..).map(|(f, id)| (f.entry, id)).filter(|f| f.0 < end).collect();
        begins.ordered();
        for (k, &(from, id)) in begins.iter().enumerate() {
            let to = begins[k + 1..].iter().map(|b| b.0).find(|b| *b > from).unwrap_or(end);
            if c.funcs[id as usize].emitted {
                of[from as usize..to as usize].fill(id);
            }
        }
        of
    }

    fn parents<'a, 't>(c: &'a Compiler<'t>, x: &'a ClassInfo<'t>) -> impl Iterator<Item = &'a ClassInfo<'t>> {
        // a class that is its own ancestor is refused by the compiler; the count ends the walk all the same
        std::iter::successors(Some(x), |x| Some(&c.classes[usize::from(x.parent?)])).take(c.classes.len() + 1)
    }

    /// the methods of every class by the number of their names: a class's own first, then those of its parents that it does not write
    fn methods(c: &Compiler) -> (Vec<u32>, Vec<Method>) {
        let mut methods = vec![];
        let mut place = vec![0; c.funcs.len()];
        for f in c.classes.iter().flat_map(|x| &x.methods) {
            if place[*f as usize] == 0 {
                methods.push(Program::method(&c.funcs[*f as usize]));
                place[*f as usize] = methods.len() as u32;
            }
        }
        let mut dispatch = vec![0; c.classes.len() * c.names.len()];
        for (x, own) in c.classes.iter().zip(dispatch.chunks_exact_mut(c.names.len().max(1))) {
            // a class that writes a method twice keeps the last one
            for f in Program::parents(c, x).flat_map(|p| p.methods.iter().rev()) {
                let slot = &mut own[usize::from(c.funcs[*f as usize].name_idx)];
                if *slot == 0 {
                    *slot = place[*f as usize];
                }
            }
        }
        (dispatch, methods)
    }

    /// the number of each attribute's name, and its slot: those the class declares, then its parents'
    pub(super) fn attributes(c: &Compiler, x: &ClassInfo) -> Vec<(u32, u32)> {
        let number = |a: &crate::compile::Attr| c.name_map.get(&a.name.to_ascii_lowercase()).map(|n| (u32::from(*n), a.slot));
        let mut attributes: Vec<(u32, u32)> = x.attrs.iter().filter_map(number).collect();
        for a in Program::parents(c, x).skip(1).flat_map(|p| &p.attrs).filter_map(number) {
            if !attributes.iter().any(|b| b.0 == a.0) {
                attributes.push(a);
            }
        }
        attributes
    }

    /// what the objects of a class are asked of each attribute: what the class says, then its parents
    pub(super) fn asks(c: &Compiler, x: &ClassInfo) -> Vec<Ask> {
        let mut asks: Vec<Ask> = vec![];
        let depth = if planted("askparents") { 1 } else { usize::MAX };
        for h in Program::parents(c, x).take(depth).flat_map(|p| &p.holds) {
            let Some(name) = c.name_map.get(&h.name.to_ascii_lowercase()).map(|n| u32::from(*n)) else { continue };
            let (of, word) = h.of.split_first().map_or((0, &b""[..]), |(of, word)| (*of, word));
            let head = if of == b'k' { choice_head(&c.konst, word).map_or(-1, |h| h as i32) } else { -1 };
            match asks.iter_mut().find(|a| a.name == name) {
                None => {
                    let (l, item) = Compiler::letters_of(h.name);
                    asks.push(Ask { name, used: h.name.to_vec(), l, item, of, word: word.to_vec(), head });
                }
                Some(a) if a.of == 0 => (a.of, a.word, a.head) = (of, word.to_vec(), head),
                _ => {}
            }
        }
        asks.retain(|a| a.l != 0 || a.of != 0);
        asks.in_order(|a| a.name);
        asks
    }

    fn class(c: &Compiler, x: &ClassInfo, lower: Value) -> Class {
        Class {
            name: x.name.to_vec(),
            lower,
            parent: x.parent,
            slots: x.attrs.len() as u32,
            attributes: Program::attributes(c, x),
            asks: Program::asks(c, x),
            prologue: x.attrs_fn.unwrap_or(NO_FN),
        }
    }
}
