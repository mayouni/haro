//! `haro resident`: one program that files join while it runs, each whole or not at all, from the command line or from the program itself
//! (`AdmitFile` and its family). The compiler stands on a thread of its own with everything the program holds; the program's thread asks it
//! for one admission at a time, waits or goes on, and takes what it brings when it is ready. A page has one thread: there the program's compiles.
use super::addition::Addition;
use super::program::Program;
use super::{At, Got, Machine, NIL, seed};
use crate::builtin::Builtin as B;
use crate::compile::admit::{Job, Marks, Refused, Standing};
use crate::compile::load::{Places, same_file};
use crate::page::BROWSER;
use crate::plant::planted;
use crate::value::{Value, release};
use crate::words;
use std::sync::mpsc::{Receiver, Sender, channel};
use std::time::{Duration, Instant};

type Answer = Result<Box<Addition>, Refused>;

enum Ask {
    Compile(Job),
    /// what was compiled last is the program's, or it is not
    Keep,
    Drop,
    /// the program's last admission leaves it
    Cut(Marks),
}

/// an admission that began
struct Begun {
    name: String,
    replaces: bool,
    at: Instant,
    answer: Option<Answer>,
}

/// an admission that the program can take back
struct Record {
    name: String,
    coded: bool,
    before: Marks,
    main: u32,
    haro: bool,
}

/// who compiles: a thread of its own, or the program's
enum Compiler {
    Beside(Sender<Ask>, Receiver<Answer>),
    Here(Box<Worker>, Option<Answer>),
}

impl Compiler {
    fn ask(&mut self, ask: Ask) {
        match self {
            // a thread that has ended answers nothing, and that is told where its answer is waited for
            Compiler::Beside(asks, _) => drop(asks.send(ask)),
            Compiler::Here(worker, made) => {
                if let Some(a) = worker.does(ask) {
                    *made = Some(a);
                }
            }
        }
    }

    /// what was compiled: waited for as long as it takes, or for some time
    fn answer(&mut self, wait: Option<Duration>) -> Option<Answer> {
        match (self, wait) {
            (Compiler::Beside(_, answers), None) => answers.recv().ok(),
            (Compiler::Beside(_, answers), Some(t)) => answers.recv_timeout(t).ok(),
            (Compiler::Here(_, made), _) => made.take(),
        }
    }
}

pub(super) struct Resident {
    compiler: Compiler,
    /// the admission that compiles beside the program
    beside: Option<Begun>,
    /// how many admissions that the program asked for are open
    nested: u32,
    admitted: usize,
    refused: usize,
    released: usize,
    stopped: usize,
    records: Vec<Record>,
    /// why the last admission stays, when it does
    stays: &'static str,
    checks: bool,
    phases: bool,
    /// how many steps the top of a file is given, and that of code which a program admits itself; 0 for no limit
    steps: u64,
    steps_inside: u64,
}

const NOTHING: &str = "nothing has been admitted";
const ELSEWHERE: &str =
    "Error : admitfile(), admitcode(), replacefile(), replacecode(), releasefile() and releasecode() need a resident program (haro resident)";
const IN_EVAL: &str =
    "Error : admitfile(), admitcode(), replacefile(), replacecode(), releasefile() and releasecode() are not admitted inside eval()";
const NO_BESIDE: &str = "Error : admitstart(), admitstate() and admitfinish() need a resident program (haro resident)";
const VERBS: [(&str, B, usize); 6] = [
    ("admitfile", B::admitfile, 1),
    ("admitcode", B::admitcode, 2),
    ("replacefile", B::replacefile, 1),
    ("replacecode", B::replacecode, 2),
    ("admitapp", B::admitapp, 3),
    ("replaceapp", B::replaceapp, 2),
];

/// the compiler, with everything the program holds
struct Worker {
    program: Standing,
    checks: bool,
}

impl Worker {
    fn new(checks: bool) -> Worker {
        Worker { program: Standing::new(Places::here()), checks }
    }

    fn does(&mut self, ask: Ask) -> Option<Answer> {
        let s = &mut self.program;
        match ask {
            Ask::Compile(job) => {
                let before = s.marks();
                let made = s.admit(&job, |c, j| Box::new(Addition::of(c, j, before, job.code.is_some())));
                if made.is_err() && s.marks() != before {
                    defect("a refused admission changed the program");
                }
                return Some(made);
            }
            Ask::Keep => s.keep(),
            Ask::Drop => s.undo(),
            Ask::Cut(to) => s.cut(&to),
        }
        if let Some(t) = if self.checks { s.stray() } else { None } {
            defect(&format!("the program holds what an admission left behind: {t}"));
        }
        None
    }
}

/// the thread that compiles, which ends with the program
fn beside(checks: bool) -> std::io::Result<Compiler> {
    let (asks, asked) = channel();
    let (answers, answered) = channel();
    let compiles = move || {
        let mut worker = Worker::new(checks);
        for ask in asked {
            if worker.does(ask).is_some_and(|a| answers.send(a).is_err()) {
                return;
            }
        }
    };
    // a file may nest as deep as its text is long
    std::thread::Builder::new().stack_size(512 << 20).spawn(compiles)?;
    Ok(Compiler::Beside(asks, answered))
}

fn defect(what: &str) -> ! {
    eprintln!("resident: HARO_RESIDENT_CHECK -- {what}: a defect of haro");
    std::process::exit(2);
}

fn on(name: &str) -> bool {
    std::env::var_os(name).is_some()
}

/// the last part of a path, without what stands before the name of code
fn shown(file: &str) -> &str {
    let last = file.rsplit(['/', if cfg!(windows) { '\\' } else { '/' }]).next().unwrap_or(file);
    let code = last.strip_prefix("admitcode:").or_else(|| last.strip_prefix("admitapp:"));
    code.and_then(|c| c.split_once(':')).map_or(last, |c| c.1)
}

/// Run the files one after the other as one program. An error of one is reported, and the next one joins all the same.
pub fn resident(args: Vec<String>, files: &[&str]) -> i32 {
    let given = files.iter().enumerate().filter(|f| *f.1 == "--steps").map(|(i, _)| files.get(i + 1).and_then(|n| n.parse().ok()).unwrap_or(0));
    let given: Vec<u64> = given.collect();
    if given.contains(&0) {
        eprintln!("haro resident: a number of steps, 1 or more, then the files: haro resident --steps 1000000 prog.haro");
        return 2;
    }
    let checks = on("HARO_RESIDENT_CHECK");
    let compiler = match if BROWSER { Ok(Compiler::Here(Box::new(Worker::new(checks)), None)) } else { beside(checks) } {
        Ok(c) => c,
        Err(e) => {
            eprintln!("haro resident: the thread that compiles cannot start: {e}");
            return 1;
        }
    };
    seed();
    let mut m = Machine::new(Program::default(), args);
    (m.name_places, m.function_places) = (Some(Default::default()), Some(Default::default()));
    m.resident = Some(Box::new(Resident {
        compiler,
        beside: None,
        nested: 0,
        admitted: 0,
        refused: 0,
        released: 0,
        stopped: 0,
        records: vec![],
        stays: NOTHING,
        checks,
        phases: on("HARO_ADMIT_PHASES"),
        steps: 0,
        steps_inside: given.last().copied().unwrap_or(0),
    }));
    m.join_all(files);
    0
}

impl Machine {
    fn join_all(&mut self, files: &[&str]) {
        crate::memory::printed(&self.out);
        let top = At { pc: 0, base: 0, depth: 0 };
        let (mut replaces, mut releases) = (false, false);
        let mut files = files.iter();
        while let Some(&name) = files.next() {
            match name {
                "--steps" => {
                    if let (Some(r), Some(n)) = (self.resident.as_mut(), files.next()) {
                        r.steps = n.parse().unwrap_or(0);
                    }
                }
                "--replace" => replaces = true,
                "--release" => releases = true,
                _ => {
                    self.forget_beside();
                    if std::mem::take(&mut releases) {
                        match self.release_last(name, None) {
                            Ok(()) => {
                                let line = words!["released ", name, " -- program: ", self.sizes(), "\n"];
                                self.print(&line);
                            }
                            Err(why) => self.print(&words!["not released ", name, ": ", why, "\n"]),
                        }
                        continue;
                    }
                    self.flush();
                    let job = Job { name: name.into(), replaces: std::mem::take(&mut replaces), ..Job::default() };
                    let begun = self.begin(job);
                    // what it answers is printed
                    let _ = self.finish(begun, top);
                    self.flush();
                }
            }
        }
        self.forget_beside();
        let sizes = self.sizes();
        let Some(r) = self.resident.as_deref() else { return };
        let released = if r.released > 0 { words![", ", r.released, " released"] } else { vec![] };
        let line = words![
            "resident: ", r.admitted, " admitted, ", r.refused, " refused", released, ", ", r.stopped, " top level(s) stopped on an error; ", sizes, "\n"
        ];
        self.print(&line);
        self.flush();
    }

    fn sizes(&self) -> Vec<u8> {
        words![self.functions.len(), " function(s), ", self.rows.len(), " instruction(s), ", self.global_names.len(), " global(s)"]
    }

    /// an admission that was started and never finished is not the program's
    fn forget_beside(&mut self) {
        let Some(b) = self.resident.as_mut().and_then(|r| r.beside.take()) else { return };
        self.print(&words!["not admitted ", b.name, ": started in the background (admitstart) and never finished\n"]);
        let Some(r) = self.resident.as_mut() else { return };
        r.refused += 1;
        let compiled = b.answer.or_else(|| r.compiler.answer(None));
        if let Some(Ok(_)) = compiled {
            r.compiler.ask(Ask::Drop);
        }
    }

    fn begin(&mut self, job: Job) -> Begun {
        let begun = Begun { name: job.name.clone(), replaces: job.replaces, at: Instant::now(), answer: None };
        if let Some(r) = self.resident.as_mut() {
            r.compiler.ask(Ask::Compile(job));
        }
        begun
    }

    /// Wait until the admission is compiled, take what it brings and run its top. The error that a program raises when it was refused.
    fn finish(&mut self, begun: Begun, at: At) -> Result<(), Vec<u8>> {
        let nested = self.resident.as_ref().is_some_and(|r| r.nested > 0);
        let waited = Instant::now();
        let answer = begun.answer.or_else(|| self.resident.as_mut()?.compiler.answer(None));
        let compiled = Instant::now();
        let a = match answer {
            Some(Ok(a)) => a,
            Some(Err(why)) => return Err(self.refuse(&begun.name, &why, nested)),
            None => return Err(words!["Error : not admitted: ", begun.name, ": the thread that compiles has ended"]),
        };
        let (entry, statements, new, replaced) = (a.entry, a.statements, a.functions_new, a.functions_replaced);
        self.take_in(*a, &begun.name);
        let installed = Instant::now();
        if !nested {
            let of_them = if begun.replaces { words![", ", replaced, " of them replacing"] } else { vec![] };
            let took = begun.at.elapsed().as_millis() as usize;
            let mut line = words!["admitted ", begun.name, ": ", new, " function(s)", of_them, ", ", statements, " statement(s), ", took];
            line.extend(words![" ms -- program: ", self.sizes(), "\n"]);
            self.print(&line);
        }
        if let Some(entry) = entry {
            self.run_top(entry, at, nested);
        }
        if self.resident.as_ref().is_some_and(|r| r.phases) {
            let ms = |from: Instant, to: Instant| (to - from).as_secs_f64() * 1e3;
            let (compile, wait) = (ms(begun.at, compiled), ms(waited, compiled));
            let (install, run) = (ms(compiled, installed), installed.elapsed().as_secs_f64() * 1e3);
            eprintln!("phases: {}: compile {compile:.1} wait {wait:.1} install {install:.1} run {run:.1}", shown(&begun.name));
        }
        Ok(())
    }

    /// what was compiled is the program's from here on
    fn take_in(&mut self, a: Addition, name: &str) {
        let record = Record { name: name.into(), coded: a.coded, before: a.before, main: self.main, haro: self.haro };
        let stays = a.stays;
        self.install(a);
        let Some(r) = self.resident.as_mut() else { return };
        r.admitted += 1;
        match stays {
            None => r.records.push(record),
            Some(why) => {
                r.records.clear();
                r.stays = why;
            }
        }
        r.compiler.ask(Ask::Keep);
        self.checked();
    }

    fn checked(&self) {
        if self.resident.as_ref().is_some_and(|r| r.checks)
            && let Some(what) = self.unsound()
        {
            defect(what);
        }
    }

    /// The top of what joined, as a loaded file's runs: above the window of the call that asked for it
    fn run_top(&mut self, entry: u32, at: At, nested: bool) {
        let size = at.depth.checked_sub(1).map_or(0, |d| u32::from(self.frames[d as usize].size));
        let window = at.base + size;
        let floor = std::mem::replace(&mut self.floor, self.tries.len());
        let steps = self.resident.as_ref().map_or(0, |r| if nested { r.steps_inside } else { r.steps });
        // what it makes is its own count, and no part of the count of the code that asked for it
        let (limit, ticks) = (self.limit, std::mem::take(&mut self.ticks));
        self.allow(steps);
        self.run(At { pc: entry, base: window, depth: at.depth });
        self.allow(limit);
        (self.ticks, self.spent) = (ticks, false);
        self.floor = floor;
        if !self.escaped {
            release(std::mem::replace(&mut self.regs[window as usize], NIL));
            return;
        }
        // what the calls that the error left held is not given back: one of them may be a borrow
        self.regs[window as usize..].fill(NIL);
        if let Some(r) = self.resident.as_mut() {
            r.stopped += 1;
        }
        // the call that asked for it raises the error
        if !nested {
            self.escaped = false;
            self.said.clear();
            self.print(b"\n         its top level stopped on that error; the program carries on\n");
        }
    }

    /// Whether an error that nothing caught here belongs to a call further out: an `Eval`, or an admission that the program asked for
    pub(super) fn raised_further(&self) -> Option<bool> {
        self.resident.as_ref().map(|r| r.nested > 0 || !self.evals.is_empty())
    }

    /// A refusal: the program is as it was. The driver prints why, with the statements that did not compile; a program raises the words.
    fn refuse(&mut self, name: &str, why: &Refused, nested: bool) -> Vec<u8> {
        if let Some(r) = self.resident.as_mut() {
            r.refused += 1;
        }
        if !nested {
            let mut out = words!["refused  ", name, ": ", why.why, "\n         -- program unchanged: ", self.sizes(), "\n"];
            for b in &why.bad {
                let file = if b.file.is_empty() { shown(name) } else { shown(&b.file) };
                out.extend(words!["         ", file, ":", b.row, "  in ", b.func, "  ", b.kind, "  `", b.text, "`\n"]);
            }
            if why.count > 8 {
                out.extend(words!["         ... and ", why.count - 8, " more\n"]);
            }
            self.print(&out);
        }
        let mut said = words!["Error : not admitted: ", name, ": ", why.why];
        if let Some(b) = why.bad.first() {
            let file = if b.file.is_empty() { shown(name) } else { shown(&b.file) };
            said.extend(words![" -- ", file, ":", b.row, " in ", b.func, ": ", b.kind, " `", b.text, "`"]);
        }
        said
    }

    /// The program's last admission leaves it, unless something of it is still in use. `at`: the call that asks, when the program does
    fn release_last(&mut self, name: &str, at: Option<At>) -> Result<(), Vec<u8>> {
        let Some(r) = self.resident.as_deref() else { return Err(vec![]) };
        if r.admitted == 0 {
            return Err(NOTHING.into());
        }
        let Some(last) = r.records.last() else {
            return Err(words!["the program's last admission cannot be released: ", r.stays]);
        };
        let same = if last.coded { last.name == name } else { same_file(&last.name) == same_file(name) };
        if !same {
            return Err(words!["the program's last admission is ", last.name, ", and only the last can be released"]);
        }
        let (from, to) = (last.before.code, self.rows.len());
        if let Some(at) = at {
            let mut running = std::iter::once(at.pc).chain(self.frames[..at.depth as usize].iter().map(|f| f.back));
            if running.any(|pc| (from..to).contains(&(pc as usize))) && !planted("running") {
                return Err(words!["a frame of its code is running"]);
            }
        }
        if let Some(m) = self.added_from(from).filter(|_| !planted("attached")) {
            return Err(words!["addmethod attached one of its functions to a class, as the method ", m]);
        }
        let Some(r) = self.resident.as_mut() else { return Err(vec![]) };
        let Some(last) = r.records.pop() else { return Err(vec![]) };
        r.released += 1;
        r.compiler.ask(Ask::Cut(last.before));
        self.cut(&last.before, last.main, last.haro);
        self.checked();
        Ok(())
    }

    // ---- what a program asks

    /// `AdmitFile`, `AdmitCode`, `ReplaceFile`, `ReplaceCode`, `ReleaseFile`, `ReleaseCode`, `AdmitApp`, `ReplaceApp`, `AdmitStart` and
    /// `AdmitFinish`
    pub(super) fn admit(&mut self, at: At, b: B, given: [Value; 4]) -> Got<Value> {
        let [mut x, mut y, mut z, w] = given;
        let beside = matches!(b, B::admitstart2 | B::admitstart3 | B::admitstart4 | B::admitfinish);
        let mut b = b;
        if beside {
            if self.resident.is_none() {
                return self.fail(NO_BESIDE);
            }
            if !self.evals.is_empty() {
                return self.fail("Error : admitstart() and admitfinish() are not called inside eval()");
            }
            if b == B::admitfinish {
                let Some(begun) = self.resident.as_mut().and_then(|r| r.beside.take()) else {
                    return self.fail("Error : admitfinish(): no admission was started (admitstart)");
                };
                return self.nested(|m| m.finish(begun, at));
            }
            let Some(verb) = x.bytes() else { return self.bad() };
            let count = [B::admitstart2, B::admitstart3, B::admitstart4].iter().position(|s| *s == b).map_or(0, |p| p + 1);
            let Some(&(name, named, takes)) = VERBS.iter().find(|v| verb.eq_ignore_ascii_case(v.0.as_bytes())) else {
                let verbs = "admitfile, admitcode, replacefile, replacecode, admitapp or replaceapp";
                return self.fail(words!["Error : admitstart(): its first argument names the verb -- ", verbs]);
            };
            if takes != count {
                return self.fail(words!["Error : admitstart(): ", name, " takes ", takes, " argument(s) after its name, given ", count]);
            }
            (b, x, y, z) = (named, y, z, w);
        }
        let coded = matches!(b, B::admitcode | B::replacecode | B::admitapp | B::replaceapp);
        let (Some(name), Some(code)) = (x.bytes(), if coded { y.bytes() } else { Some(&b""[..]) }) else { return self.bad() };
        let exports = match z {
            Value::Vec(l) if b == B::admitapp => l.items.iter().map(|v| v.bytes().map(<[u8]>::to_vec)).collect(),
            _ if b == B::admitapp => return self.bad(),
            _ => Some(vec![]),
        };
        if self.resident.is_none() {
            return self.fail(ELSEWHERE);
        }
        if !self.evals.is_empty() {
            return self.fail(IN_EVAL);
        }
        let name = String::from_utf8_lossy(name).into_owned();
        let releases = matches!(b, B::releasefile | B::releasecode);
        if let Some(open) = self.resident.as_ref().and_then(|r| r.beside.as_ref()) {
            let verb = if beside { "not started" } else if releases { "not released" } else { "not admitted" };
            let end = " is compiling in the background -- admitfinish() first";
            let said = words!["Error : ", verb, ": ", name, ": ", open.name, end];
            return self.fail(said);
        }
        if releases {
            return self.nested(|m| m.release_last(&name, Some(at)).map_err(|why| words!["Error : not released: ", name, ": ", why]));
        }
        let app = matches!(b, B::admitapp | B::replaceapp);
        if app {
            let letters = name.bytes().all(|c| c.is_ascii_alphanumeric() || c == b'_');
            if name.len() > 64 || !letters || !name.as_bytes().first().is_some_and(u8::is_ascii_alphabetic) {
                return self.fail(words!["Error : not admitted: ", name, ": an app's name is an identifier (letters, digits, _)"]);
            }
        }
        let Some(exports) = exports else {
            return self.fail(words!["Error : not admitted: ", name, ": an export is a name (a string)"]);
        };
        if beside && BROWSER {
            return self.fail(words!["Error : not started: ", name, ": ThreadNotStarted"]);
        }
        let replaces = matches!(b, B::replacefile | B::replacecode | B::replaceapp);
        let begun = self.begin(Job { name, code: coded.then(|| code.to_vec()), replaces, app, exports });
        if beside {
            if let Some(r) = self.resident.as_mut() {
                r.beside = Some(begun);
            }
            crate::memory::beside(true);
            return Ok(Value::Int(1));
        }
        self.nested(|m| m.finish(begun, at))
    }

    /// what the program asked for is done inside its own call: nothing is printed of it, and its error is raised by the call
    fn nested(&mut self, does: impl FnOnce(&mut Machine) -> Result<(), Vec<u8>>) -> Got<Value> {
        let nest = |m: &mut Machine, by: u32| {
            if let Some(r) = m.resident.as_mut() {
                r.nested = r.nested.wrapping_add(by);
            }
        };
        nest(self, 1);
        let done = does(self);
        nest(self, u32::MAX);
        crate::memory::beside(false);
        match done {
            Err(why) => self.fail(why),
            // the words of the error stand in `said`
            Ok(()) if std::mem::take(&mut self.escaped) => Err(super::Raised),
            Ok(()) => Ok(Value::Int(1)),
        }
    }

    /// `AdmitState()`, which may wait some milliseconds for the admission that compiles beside the program: "", "compiling" or "compiled"
    pub(super) fn admit_state(&mut self, wait: Option<Value>) -> Got<Value> {
        let ms = match wait {
            None => 0,
            Some(Value::Int(n)) => n.max(0) as u64,
            Some(Value::Num(f)) => if (0.0..1e12).contains(&f) { f as u64 } else { 0 },
            Some(_) => return self.bad(),
        };
        let Some(r) = self.resident.as_mut() else { return self.fail(NO_BESIDE) };
        Ok(Value::text(match r.compiled_within(Some(Duration::from_millis(ms))) {
            None => "",
            Some(false) => "compiling",
            Some(true) => "compiled",
        }))
    }

    /// The files of an admission are looked for in the folder the program stood in when it was asked for
    pub(super) fn before_it_moves(&mut self) {
        if let Some(r) = self.resident.as_mut() {
            r.compiled_within(None);
        }
    }
}

impl Resident {
    /// whether the admission beside the program is compiled, after a wait; None when there is none
    fn compiled_within(&mut self, wait: Option<Duration>) -> Option<bool> {
        let b = self.beside.as_mut()?;
        if b.answer.is_none() {
            b.answer = self.compiler.answer(wait);
        }
        Some(b.answer.is_some())
    }
}
