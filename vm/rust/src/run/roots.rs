//! The folders that a test gives a run in place of roots that its program declares (doc/DOORS.md, section 8; D124), and what the run reached
//! outside them. The judge of places asks here where a root stands, in `spike/judge_lib.haro`; a program that asks is refused, and a run says at
//! its end what it reached where nothing stood in.
use super::command::text_at;
use super::object::Judged;
use super::{At, Machine};
use crate::compile::spell::basename;
use crate::plant::planted;
use crate::standin::Root;
use crate::value::Value;
use std::collections::HashSet;
use std::io::Write;

/// why a program does not ask
pub const ASKED_WHY: &str = "what stands in for a root is asked by the judge of places alone";

/// how many lines a run says of what it reached outside
const MOST: usize = 20;

pub struct Roots {
    /// each folder that stands in, and whether a place beneath it was ever asked for
    given: Vec<(Root, bool)>,
    /// the lines of the program that reached outside: the file, the line, the door and which of its arguments
    seen: HashSet<(u16, u32, &'static str, u8)>,
    said: Vec<String>,
}

impl Roots {
    pub fn new(given: Vec<Root>) -> Roots {
        Roots { given: given.into_iter().map(|r| (r, false)).collect(), seen: HashSet::new(), said: vec![] }
    }

    fn named(&mut self, root: &[u8]) -> Option<&mut (Root, bool)> {
        self.given.iter_mut().find(|g| g.0.name.as_bytes() == root)
    }
}

impl Machine {
    /// `HaroStandsIn(root)`: the folder that stands in for a root, or the empty text
    pub(super) fn stands_in(&mut self, root: Value) -> Value {
        let given = self.roots.as_mut().filter(|_| !planted("stands-in")).and_then(|r| r.named(root.bytes()?));
        Value::text(given.map_or_else(String::new, |g| {
            g.1 = !planted("asked");
            g.0.at.clone()
        }))
    }

    /// A door takes a path, or a place. What no stand-in holds is kept, once for each line of the program.
    #[cold]
    #[inline(never)]
    pub(super) fn reaches(&mut self, at: At, door: &'static str, slot: u8, what: Value) {
        let place = self.is(what, Judged::Place);
        let root = if let (Value::Obj(o), true) = (what, place) { text_at(o, 0) } else { b"" };
        let (file, row) = self.line_of_program(at);
        let Some(r) = self.roots.as_mut() else { return };
        if place && r.named(root).is_some() && !planted("reached-in") {
            return;
        }
        if !r.seen.insert((file, row, door, slot)) && !planted("reached-once") {
            return;
        }
        let by = match what.bytes() {
            _ if place => format!("ROOT {} by {door}", String::from_utf8_lossy(root)),
            Some(path) => {
                let path: String = String::from_utf8_lossy(path).chars().map(|c| if c.is_control() && !planted("reached-plain") { '?' } else { c }).collect();
                format!("{door} \"{path}\"")
            }
            None => return,
        };
        let file = self.file_name(file);
        let line = format!("stand-in: reached outside: {by}, line {row} of {}\n", String::from_utf8_lossy(&file));
        if let Some(r) = self.roots.as_mut() {
            r.said.push(line);
        }
    }

    /// the file and the line of the program that an instruction serves: what Haro's own judge does is done for the line that asked it
    pub(super) fn line_of_program(&self, at: At) -> (u16, u32) {
        let (mut pc, mut depth) = (self.site(at.pc, at.depth), at.depth);
        while depth > 0 && !planted("reached-line") && basename(&String::from_utf8_lossy(&self.file_name(self.file(pc)))).eq_ignore_ascii_case("judge_lib.haro") {
            depth -= 1;
            pc = self.site(self.frames[depth as usize].back.saturating_sub(1), depth);
        }
        (self.file(pc), self.row(pc, depth))
    }

    /// what a run with folders that stand in says when it ends
    pub fn says_what_it_reached(&mut self) {
        let Some(r) = self.roots.take() else { return };
        let most = if planted("reached-most") { usize::MAX } else { MOST };
        let mut all: String = r.said.iter().take(most).map(String::as_str).collect();
        if r.said.len() > most {
            all += &format!("stand-in: reached outside: {} more lines of the program\n", r.said.len() - most);
        }
        for (root, _) in r.given.iter().filter(|g| !g.1 && !planted("unasked")) {
            all += &format!("stand-in: ROOT {} was never asked for\n", root.name);
        }
        let _ = std::io::stderr().write_all(all.as_bytes());
    }

    /// the run ends here, with this number
    pub(super) fn ends(&mut self, code: i32) -> ! {
        if !planted("reached-end") {
            self.says_what_it_reached();
        }
        std::process::exit(code)
    }
}
