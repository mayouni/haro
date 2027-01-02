//! What a program starts, and the door of a place: a command line, an invocation of a declared command, a path under a declared root.
use super::object::Judged;
use super::say::stream;
use super::words::{BADPARAM, type_article};
use super::{Got, Machine};
use crate::c;
use crate::kept;
use crate::page::BROWSER;
use crate::plant::planted;
use super::outside::written;
use crate::value::{Obj, P, Value};
use crate::words;
use std::io::Write;
use std::path::{Path, PathBuf};
use std::process::{Command, ExitStatus, Output, Stdio};

const NO_PROGRAM: &str = "Error (COMMAND_NOT_STARTED) : this haro runs where no program can be started (a browser)";

/// what an invocation holds, in its slots' order: the command's name, whether it is quiet, its text, its words, whether it is fixed, and
/// the folder it runs in
struct Asked {
    name: &'static [u8],
    quiet: bool,
    words: Vec<String>,
    folder: Option<String>,
}

pub(super) fn text_at(o: P<Obj>, slot: usize) -> &'static [u8] {
    o.slots.get(slot).and_then(|v| v.bytes()).unwrap_or_default()
}

pub(super) fn as_text(t: &[u8]) -> Option<String> {
    String::from_utf8(t.to_vec()).ok().filter(|t| !t.contains('\0'))
}

/// a text without the line end it closes with
pub(super) fn one_line(t: &[u8]) -> &[u8] {
    t.strip_suffix(b"\r\n").or_else(|| t.strip_suffix(b"\n")).unwrap_or(t)
}

fn code(s: ExitStatus) -> Value {
    // eight bits of the code, as every system keeps
    Value::Int(s.code().map_or(-1, |c| i64::from(c as u8)))
}

/// Where a command's program may stand, in the order it is looked for: the folder it runs in, then those of PATH; under its own name, and
/// under it with each ending the system starts
fn candidates(name: &str, folder: Option<&str>) -> Vec<PathBuf> {
    let program = Path::new(name);
    if !cfg!(windows) {
        return vec![program.into()];
    }
    let here = std::path::absolute(folder.unwrap_or(".")).unwrap_or_default();
    let mut dirs = vec![here.join(program.parent().unwrap_or(Path::new("")))];
    if !name.contains(['/', '\\']) {
        dirs.extend(std::env::var_os("PATH").iter().flat_map(std::env::split_paths).filter(|p| !p.as_os_str().is_empty()));
    }
    let endings = std::env::var("PATHEXT").unwrap_or_default().to_ascii_lowercase();
    let endings: Vec<&str> = endings.split(';').filter(|e| matches!(*e, ".exe" | ".com" | ".bat" | ".cmd")).collect();
    let Some(file) = program.file_name() else { return vec![] };
    dirs.iter()
        .flat_map(|d| {
            let own = d.join(file);
            let with = endings.iter().map(move |e| {
                let mut p = d.join(file).into_os_string();
                p.push(e);
                PathBuf::from(p)
            });
            std::iter::once(own).chain(with)
        })
        .filter(|p| p.is_file())
        .collect()
}

impl Machine {
    fn asked(&mut self, v: Value) -> Got<Asked> {
        let Value::Obj(o) = v else { return self.bad() };
        let words = match o.slots.get(3) {
            Some(Value::Vec(l)) if o.slots.len() >= 5 => l.items.iter().map(|v| as_text(v.bytes()?)).collect::<Option<Vec<String>>>(),
            _ => None,
        };
        let Some(words) = words.filter(|w| !w.is_empty()) else { return self.bad() };
        let folder = as_text(text_at(o, 5)).filter(|f| !f.is_empty());
        Ok(Asked { name: text_at(o, 0), quiet: matches!(o.slots[1], Value::Bool(true)), words, folder })
    }

    fn not_started<T>(&mut self, a: &Asked, end: &str) -> Got<T> {
        self.fail(words!["Error (COMMAND_NOT_STARTED) : the command `", a.name, "` runs `", &a.words[0][..], "`, ", end])
    }

    /// Start the command's program from its words, with no shell between them; `with` says what its input and its outputs are
    fn started<T>(&mut self, a: &Asked, mut with: impl FnMut(&mut Command) -> std::io::Result<T>) -> Got<T> {
        if BROWSER {
            return self.fail(NO_PROGRAM);
        }
        for program in candidates(&a.words[0], a.folder.as_deref()) {
            let mut c = Command::new(program);
            c.args(&a.words[1..]);
            if let Some(f) = &a.folder {
                c.current_dir(f);
            }
            if let Ok(t) = with(&mut c) {
                return Ok(t);
            }
        }
        self.not_started(a, "which could not be started")
    }

    fn whole(o: &Output) -> Value {
        super::words::vector(vec![code(o.status), written(&o.stdout), written(&o.stderr)])
    }

    /// `System`: a command line written at the call, or an invocation
    pub(super) fn system(&mut self, x: Value) -> Got<Value> {
        if self.is(x, Judged::Invocation) {
            let a = self.asked(x)?;
            self.flush();
            let quiet = |c: &mut Command| {
                if a.quiet {
                    c.stdout(Stdio::null()).stderr(Stdio::null());
                }
                c.status()
            };
            return self.started(&a, quiet).map(code);
        }
        if BROWSER {
            return self.fail(NO_PROGRAM);
        }
        let Some(t) = x.bytes() else { return self.bad() };
        self.flush();
        let Some(t) = c::text(t, usize::MAX) else { return Ok(Value::Int(-1)) };
        // SAFETY: the text ends with 0
        Ok(Value::Int(i64::from(unsafe { c::system(t.as_ptr()) })))
    }

    /// `SystemCmd`: what the program prints
    pub(super) fn system_cmd(&mut self, x: Value) -> Got<Value> {
        if self.is(x, Judged::Invocation) {
            let a = self.asked(x)?;
            self.flush();
            let o = self.started(&a, Command::output)?;
            if !a.quiet {
                let _ = stream(true).write_all(&o.stderr);
            }
            return Ok(written(&o.stdout));
        }
        let Some(t) = x.bytes() else { return self.bad() };
        self.flush();
        if BROWSER {
            return self.fail(NO_PROGRAM);
        }
        let Some(command) = std::ffi::CStr::from_bytes_until_nul(&[t, b"\0"].concat()).ok().map(ToOwned::to_owned) else {
            return Ok(Value::text(""));
        };
        let f = c::open_command(&command);
        if f.is_null() {
            return Ok(Value::text(""));
        }
        let mut out = Vec::new();
        let mut part = [0_u8; 4096];
        loop {
            // SAFETY: an open file, and as much room as it is told of
            let n = unsafe { c::fread(part.as_mut_ptr().cast(), 1, part.len(), f) };
            if n == 0 {
                break;
            }
            out.extend_from_slice(&part[..n]);
        }
        c::close_command(f);
        Ok(written(&out))
    }

    /// `hCall.Run()`: the exit code, the output and the errors
    pub(super) fn run_invocation(&mut self, x: Value) -> Got<Value> {
        let a = self.asked(x)?;
        self.flush();
        self.started(&a, Command::output).map(|o| Machine::whole(&o))
    }

    /// `hCall.RunReading(hPlace)`: the same, the file at a place being the program's standard input
    pub(super) fn run_reading(&mut self, x: Value, input: Value) -> Got<Value> {
        let a = self.asked(x)?;
        if !self.is(input, Judged::Place) {
            let said = "Error (RUN_INPUT) : a run reads its standard input from a place -- <doors>.Place(root, text); given ";
            return self.fail(words![said, type_article(input)]);
        }
        // the line that asked it stands in the program: Haro's own judge starts the command for it
        let file = self.line_of_program(self.calls).0;
        if self.proof.get(usize::from(file)) == Some(&true) {
            self.judged_place("RunReading", input)?;
        }
        let path = self.place_door(input, "read")?;
        if self.roots.is_some() {
            self.reaches(self.calls, "RunReading", 0, input);
        }
        let path = path.bytes().unwrap_or_default();
        let Some(bytes) = as_text(path).and_then(|p| std::fs::read(p).ok()) else {
            let end = "` as its standard input, which could not be read";
            return self.fail(words!["Error (INPUT_NOT_READ) : the command `", a.name, "` reads `", path, end]);
        };
        self.flush();
        let piped = |c: &mut Command| c.stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped()).spawn();
        let mut child = self.started(&a, piped)?;
        let to = child.stdin.take();
        // a program may write before it has read all of its input
        let feeder = std::thread::spawn(move || to.map(|mut t| t.write_all(&bytes)));
        let o = child.wait_with_output();
        let _ = feeder.join();
        match o {
            Ok(o) => Ok(Machine::whole(&o)),
            Err(_) => self.not_started(&a, "whose output could not be read"),
        }
    }

    /// the path of a place, for a door that needs one of the things its root allows
    pub(super) fn place_door(&mut self, place: Value, need: &str) -> Got<Value> {
        let Value::Obj(o) = place else { return self.bad() };
        let (Some(path), true) = (o.slots.get(2).and_then(|v| v.bytes()), o.slots.len() >= 5) else { return self.fail(BADPARAM) };
        let (root, at) = (text_at(o, 0), text_at(o, 1));
        let allows = matches!(o.slots[3], Value::Vec(l) if l.items.iter().any(|v| v.bytes() == Some(need.as_bytes())));
        if !allows && !planted("allowed") {
            return self.fail(words!["Error (PLACE_NOT_ALLOWED) : the root `", root, "` does not allow ", need]);
        }
        // a link may lead out of the root: what is asked is where the path, or the folder of it that is there, really stands
        let real = |t: &Path| if BROWSER { kept::real(t.to_str()?).map(PathBuf::from) } else { t.canonicalize().ok() };
        if let Some(root_at) = as_text(at).filter(|a| !a.is_empty()).and_then(|a| real(Path::new(&a)))
            && let Some(path_text) = as_text(path)
            && let Some(stands) = Path::new(&path_text).ancestors().filter(|p| !p.as_os_str().is_empty()).find_map(real)
            && !stands.starts_with(&root_at)
            && !planted("escapes")
        {
            return self.fail(words!["Error (PLACE_ESCAPES) : `", path, "` leads out of the root `", root, "`"]);
        }
        Ok(o.slots[2])
    }
}
