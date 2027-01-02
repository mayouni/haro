//! Text from outside (doc/DOORS.md, 3.7). A text that came through a door says where it came from, and the mark goes where the text goes. In a
//! `.haro` file such a text is not run as code, and is no argument of a door: a root judges it, and the door takes the place.
use super::object::Judged;
use super::words::type_article;
use super::{At, Got, Machine};
use crate::builtin::Builtin as B;
use crate::plant::planted;
use crate::value::{Outside, Value};
use crate::words;

/// `HaroNamed` makes a place without a root: it is there for Haro's own courts, which judge the sentences of roots
pub const NAMED_WHY: &str = "a file is named here and no root judged it: declare a ROOT, and sDoors.Place(root, text) is the place";

/// The arguments that direct a door: the built-in as a message names it, what the argument is, and where it stands
pub const fn doors(b: B) -> &'static [(&'static str, &'static str, u8)] {
    match b {
        B::readf => &[("Read", "path", 0)],
        B::writef => &[("Write", "path", 0)],
        B::fopen => &[("FOpen", "path", 0)],
        B::freopen => &[("FReopen", "path", 0)],
        B::fexists => &[("FExists", "path", 0)],
        B::direxists => &[("DirExists", "path", 0)],
        B::dir => &[("Dir", "path", 0)],
        B::removefile => &[("Remove", "path", 0)],
        B::rename => &[("Rename", "path", 0), ("Rename", "new path", 1)],
        B::makedir1 => &[("MakeDir", "path", 0)],
        B::chdir => &[("ChDir", "path", 0)],
        B::getpathtype => &[("GetPathType", "path", 0)],
        B::loadlib => &[("LoadLib", "library", 0)],
        B::sysget => &[("SysGet", "name", 0)],
        B::sysset => &[("SysSet", "name", 0)],
        B::sysunset => &[("SysUnset", "name", 0)],
        _ => &[],
    }
}

/// what the root of a place must allow for a built-in to take it; `mode` is what a file is opened for
fn needed(b: B, slot: u8, mode: &[u8]) -> &'static [&'static str] {
    match b {
        B::readf | B::fexists | B::direxists | B::getpathtype => &["read"],
        B::dir | B::chdir => &["list"],
        B::writef | B::makedir1 => &["write"],
        B::removefile => &["remove"],
        B::loadlib => &["load"],
        B::rename if slot == 0 => &["remove"],
        B::rename => &["write"],
        B::fopen | B::freopen => match (mode.first(), mode.contains(&b'+')) {
            (Some(b'r'), false) => &["read"],
            (Some(b'w' | b'a'), false) => &["write"],
            _ => &["read", "write"],
        },
        _ => &[],
    }
}

/// whether a built-in's answer is made of the texts it is given
pub const fn carries(b: B) -> bool {
    matches!(
        b,
        B::lower | B::upper | B::trim | B::left | B::right | B::copystr | B::substr2 | B::substr3 | B::substr4 | B::str2list | B::hex2str
            | B::string | B::reverse | B::list2str1 | B::list2str2 | B::list2str3
    )
}

/// the two questions above for each built-in, answered once: every call of one asks them
pub static IS_A_DOOR: [bool; B::ALL.len()] = each(true);
pub static CARRIES: [bool; B::ALL.len()] = each(false);

const fn each(door: bool) -> [bool; B::ALL.len()] {
    let (mut all, mut i) = ([false; B::ALL.len()], 0);
    while i < all.len() {
        let b = B::ALL[i];
        all[b as usize] = if door { !doors(b).is_empty() } else { carries(b) };
        i += 1;
    }
    all
}

// ---- what a run refuses, in the words that `haro check` says it in too

pub fn door_words(door: &str, what: &str, from: Outside) -> Vec<u8> {
    let end = if what == "name" {
        " -- the program writes the names of its variables itself"
    } else {
        ", and no root judged it -- sDoors.Place(root, text) judges it"
    };
    words![door, "'s ", what, " came from ", from.said(), end]
}

pub fn code_words(from: Outside) -> Vec<u8> {
    let end = ", and code is the program's own -- a language judges such text: lang.Judge(text)";
    words!["Eval is given text that came from ", from.said(), end]
}

pub fn name_words(from: Outside) -> Vec<u8> {
    words!["the function to call is named by text that came from ", from.said(), " -- the program names its functions itself"]
}

impl Machine {
    /// a `.haro` file is refused; a `.ring` file reads as it did
    fn refuses(&self, at: At) -> bool {
        self.strict_at(at.pc) || planted("outside-ring")
    }

    /// In the proof profile a door takes a place, and the root of that place is a folder
    pub(super) fn judged_place(&mut self, door: &str, v: Value) -> Got<()> {
        let Value::Obj(o) = v else {
            if planted("place-held") {
                return Ok(());
            }
            return self.fail(words!["Error (UNJUDGED_DOOR) : in the proof profile `", door, "` takes a place, and this is ", type_article(v)]);
        };
        let text = |at: usize| o.slots.get(at).and_then(|v| v.bytes()).unwrap_or_default();
        if self.is(v, Judged::Place) && text(1).is_empty() && !planted("root-held") {
            let root = text(0).to_vec();
            return self.fail(words!["Error (ROOT_ANYWHERE) : in the proof profile a root is a folder, and the root `", root, "` is ANYWHERE"]);
        }
        Ok(())
    }

    /// The arguments of a door: none of them came from outside, in a `.haro` file, and a place is the path its root allows
    #[inline(never)]
    pub(super) fn at_a_door(&mut self, at: At, b: B, a: usize, argc: u8) -> Got<()> {
        let mut paths = [None; 2];
        let proof = self.proof_at(at.pc);
        for (name, arg, slot) in doors(b) {
            let (k, slot) = (a + usize::from(*slot), *slot);
            if slot >= argc {
                break;
            }
            let v = self.regs[k];
            if v.outside() != Outside::No && self.refuses(at) {
                self.log_outside(at, "door", name, arg, slot, v.outside());
                if planted("unjudged") || planted("unjudged-door") {
                    continue;
                }
                return self.fail(words!["Error (UNJUDGED_DOOR) : ", door_words(name, arg, v.outside())]);
            }
            if proof && *arg != "name" {
                self.judged_place(name, v)?;
            }
            if self.is(v, Judged::Place) {
                let mode = if argc > 1 { self.regs[a + 1].bytes().unwrap_or_default() } else { b"" };
                let mut path = v;
                for need in if planted("outside-needs") { &["read"] } else { needed(b, slot, mode) } {
                    path = self.place_door(v, need)?;
                }
                paths[usize::from(slot)] = Some(path);
            }
        }
        // the door opens: nothing it was given is refused
        for (name, arg, slot) in doors(b).iter().filter(|d| d.2 < argc) {
            let k = a + usize::from(*slot);
            if self.roots.is_some() && (*arg != "name" || planted("reached-name")) {
                self.reaches(at, name, *slot, self.regs[k]);
            }
            if let Some(path) = paths[usize::from(*slot)] {
                self.set_at(k as u32, path);
            }
        }
        Ok(())
    }

    /// where what a built-in answers came from, by the texts it was given
    #[inline(always)]
    pub(super) fn answers_from(&self, b: B, a: usize, argc: u8) -> Outside {
        if planted("builtin") {
            return Outside::No;
        }
        let mut from = Outside::No;
        for v in &self.regs[a..a + usize::from(argc)] {
            from = match v {
                Value::Str(t) => from.or(t.outside),
                // the items of a list that is turned round keep their own
                Value::Vec(_) if b != B::reverse => from.or(v.outside_within()),
                _ => from,
            };
        }
        from
    }

    /// `Eval` is about to run a text
    pub(super) fn run_as_code(&mut self, at: At, from: Outside) -> Got<()> {
        if from == Outside::No || !self.refuses(at) {
            return Ok(());
        }
        self.log_outside(at, "run", "Eval", "text", 0, from);
        if planted("unjudged") || planted("unjudged-run") {
            return Ok(());
        }
        self.fail(words!["Error (UNJUDGED_RUN) : ", code_words(from)])
    }

    /// `call t(...)`: a text names the function
    pub(super) fn names_a_function(&mut self, at: At, from: Outside) -> Got<()> {
        if from == Outside::No || !self.refuses(at) {
            return Ok(());
        }
        self.log_outside(at, "run", "call", "name", 0, from);
        if planted("unjudged") || planted("unjudged-call") {
            return Ok(());
        }
        self.fail(words!["Error (UNJUDGED_RUN) : ", name_words(from)])
    }

    /// the call as one line in the file that `HARO_OUTSIDE_LOG` names, once for each place of the program
    #[cold]
    #[inline(never)]
    pub(super) fn log_outside(&mut self, at: At, kind: &str, name: &str, arg: &str, slot: u8, from: Outside) {
        use std::io::Write;
        let Some(path) = &self.outside_log else { return };
        if !self.outside_seen.insert((at.pc, slot)) {
            return;
        }
        let Ok(mut f) = std::fs::OpenOptions::new().append(true).create(true).open(path) else { return };
        let site = self.site(at.pc, at.depth);
        let (file, row) = (self.file_name(self.file(site)), self.row(site, at.depth));
        let _ = f.write_all(&words![kind, "\t", name, "\t", arg, "\t", from.said(), "\t", file, "\t", row, "\n"]);
    }
}

/// What an attribute written from outside its class is refused, counted and let pass (HARO-OFHOLDS-01): a line for each place of the program. Only the
/// build of the plants asks, and only under the plant `askcount`.
#[cfg(feature = "plants")]
impl Machine {
    pub(super) fn or_count(&mut self, at: At, asked: Got<()>) -> Got<()> {
        if asked.is_ok() || !planted("askcount") {
            return asked;
        }
        let said = String::from_utf8_lossy(&std::mem::take(&mut self.said)).into_owned();
        self.log_outside(at, "attribute", &said, "", 0, Outside::No);
        Ok(())
    }
}

/// What a header's `unjudged` before a parameter would change, counted (HARO-UNJUDGED-02): a line for each parameter of a `.haro` function that a
/// text from outside reached, with the function's own file and line. Only the build of the plants asks.
#[cfg(feature = "plants")]
impl Machine {
    pub(super) fn log_arguments(&mut self, at: At, base: u32, entry: u32) {
        if self.outside_log.is_none() || !self.strict_at(entry) {
            return;
        }
        let Some(f) = self.functions.iter().find(|f| f.entry == entry) else { return };
        let given: Vec<_> = (f.locals.iter())
            .filter(|l| l.name.first() == Some(&b'p'))
            .map(|l| (l.reg, l.name.clone(), self.regs[base as usize + usize::from(l.reg)].outside_within()))
            .filter(|(.., from)| *from != Outside::No)
            .collect();
        let name = String::from_utf8_lossy(&f.name).into_owned();
        for (reg, arg, from) in given {
            self.log_outside(At { pc: entry, ..at }, "argument", &name, &String::from_utf8_lossy(&arg), reg, from);
        }
    }
}

/// what a program that was run wrote
pub(super) fn written(t: &[u8]) -> Value {
    Value::came(super::command::one_line(t), Outside::Child)
}
