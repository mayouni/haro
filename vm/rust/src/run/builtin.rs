//! The built-ins: what each of them asks of its arguments before it begins, and where it is written.
use super::outside::{CARRIES, IS_A_DOOR};
use super::words::{BADPARAM, R51};
use super::{At, Got, Machine, Next, Raise};
use crate::builtin::Builtin as B;
use crate::op::Instr;
use crate::plant::planted;
use crate::promise::ASKED;
use crate::value::{Outside, Value, release};
use crate::words;

/// The arguments that count, place or number something: a `.haro` file gives them an integer. The built-in as the report spells it, what
/// the argument is, and where it stands.
const fn whole_arguments(b: B) -> &'static [(&'static str, &'static str, u8)] {
    match b {
        B::left => &[("Left", "count", 1)],
        B::right => &[("Right", "count", 1)],
        B::copystr => &[("Copy", "count", 1)],
        B::substr3 => &[("SubStr", "start", 1), ("SubStr", "count", 2)],
        B::fread => &[("FRead", "count", 1)],
        B::fgets => &[("FGets", "count", 1)],
        B::fseek => &[("FSeek", "offset", 1), ("FSeek", "origin", 2)],
        B::char => &[("Char", "code", 0)],
        B::hex => &[("Hex", "number", 0)],
        B::list1 => &[("List", "size", 0)],
        B::list2d => &[("List", "rows", 0), ("List", "columns", 1)],
        B::newlist1 => &[("NewList", "size", 0)],
        B::newlist2d => &[("NewList", "rows", 0), ("NewList", "columns", 1)],
        B::find3 | B::find4 => &[("Find", "column", 2)],
        B::sort2 => &[("Sort", "column", 1)],
        B::list2str2 => &[("List2Str", "start", 1)],
        B::list2str3 => &[("List2Str", "start", 1), ("List2Str", "end", 2)],
        B::random => &[("Random", "limit", 0)],
        B::srandom => &[("SRandom", "seed", 0)],
        B::adddays => &[("AddDays", "days", 1)],
        B::int2bytes => &[("Int2Bytes", "number", 0)],
        B::syssleep => &[("SysSleep", "milliseconds", 0)],
        _ => &[],
    }
}

impl Machine {
    /// an argument that a `.haro` file must give as an integer
    #[inline]
    pub(super) fn integer(&mut self, pc: u32, depth: u32, name: &str, arg: &str, slot: u8, v: Value) -> Got<()> {
        if !matches!(v, Value::Num(_) | Value::Dec { .. }) || !self.strict_at(pc) || planted("integer") {
            return Ok(());
        }
        self.log_whole(pc, depth, name, arg, slot, v);
        let said = self.number_said(v);
        let end = " -- say what is meant: Floor(x), Ceil(x), or Integer(x) when it is whole";
        self.fail(words!["Error (INTEGER_EXPECTED) : ", name, "'s ", arg, " takes an integer, and this is ", said, end])
    }

    /// the call as one line in the file that `HARO_WHOLE_LOG` names
    #[cold]
    #[inline(never)]
    fn log_whole(&mut self, pc: u32, depth: u32, name: &str, arg: &str, slot: u8, v: Value) {
        use std::io::Write;
        let Some(path) = &self.whole_log else { return };
        if v.float().is_none_or(|f| !f.is_finite()) || !self.whole_seen.insert((pc, slot)) {
            return;
        }
        let Ok(mut f) = std::fs::OpenOptions::new().append(true).create(true).open(path) else { return };
        let fraction = v.float().is_some_and(|f| f != f.trunc());
        let said = self.number_said(v);
        let said = said.strip_prefix(b"the ").unwrap_or(&said);
        let site = self.site(pc, depth);
        let (file, row) = (self.file_name(self.file(site)), self.row(site, depth));
        let how = if fraction { "fraction" } else { "whole" };
        let _ = f.write_all(&words![how, "\t", name, "\t", arg, "\t", said, "\t", file, "\t", row, "\n"]);
    }

    /// the arguments a built-in reads as numbers, and the values its mathematics has no answer for
    fn numbers_fit(&self, b: B, a: usize) -> Result<(), &'static str> {
        let v = &self.regs[a..];
        let number = |k: usize| if v[k].is_number() { Ok(v[k].float().unwrap_or(0.0)) } else { Err(BADPARAM) };
        let outside = match b {
            B::char | B::fabs | B::web_serve => number(0).map(|_| false)?,
            B::max | B::min => number(0).and(number(1)).map(|_| false)?,
            B::left | B::right | B::copystr => number(1).map(|_| false)?,
            B::sqrt => number(0)? < 0.0,
            B::log | B::log10 => number(0)? <= 0.0,
            B::asin | B::acos => number(0)?.abs() > 1.0,
            B::ceil | B::floor | B::sin | B::cos | B::tan | B::atan | B::sinh | B::cosh | B::tanh | B::exp => number(0).map(|_| false)?,
            B::atan2 => number(0).and(number(1)).map(|_| false)?,
            B::pow => {
                let (x, y) = (number(0)?, number(1)?);
                x < 0.0 && y != y.trunc() || x == 0.0 && y < 0.0
            }
            _ => false,
        };
        if outside { Err(R51) } else { Ok(()) }
    }

    /// a call of a built-in: its arguments are in its window, and its answer goes into `a`
    #[inline(never)]
    pub(super) fn builtin(&mut self, pc: u32, base: u32, depth: u32, i: Instr) -> Next {
        let at = At { pc, base, depth };
        let Some(&b) = B::ALL.get(i.d as usize) else { return self.raise(BADPARAM) };
        #[cfg(feature = "plants")]
        crate::plant::seen("built-in", 512 + b as usize, || format!("{b:?}"));
        let (a, argc) = (base as usize + usize::from(i.b), i.c);
        // what a text from outside is given to answers such a text
        let from = if CARRIES[b as usize] { self.answers_from(b, a, argc) } else { Outside::No };
        match self.does(at, b, a, argc, i.a) {
            Ok(Some(v)) => {
                self.set(at, i.a, if from == Outside::No { v } else { v.marked(from) });
                Next::Go
            }
            Ok(None) => Next::Go,
            Err(_) => {
                self.repeats(a, argc);
                Raise
            }
        }
    }

    /// a refusal may repeat what the built-in was given
    #[cold]
    #[inline(never)]
    fn repeats(&mut self, a: usize, argc: u8) {
        self.said_from = self.regs[a..a + usize::from(argc)].iter().fold(Outside::No, |o, v| o.or(v.outside_within()));
    }

    /// None when the answer is where it goes already
    #[inline(always)]
    fn does(&mut self, at: At, b: B, a: usize, argc: u8, to: u8) -> Got<Option<Value>> {
        for (name, arg, slot) in whole_arguments(b) {
            self.integer(at.pc, at.depth, name, arg, *slot, self.regs[a + usize::from(*slot)])?;
        }
        if self.promises && ASKED[b as usize] {
            self.promised(at, b, a, argc)?;
        }
        if IS_A_DOOR[b as usize] {
            self.at_a_door(at, b, a, argc)?;
        }
        if let Err(said) = self.numbers_fit(b, a) {
            // a text is asked for before the number beside it
            if !(matches!(b, B::left | B::right | B::copystr) && self.regs[a].bytes().is_none()) {
                return self.fail(said);
            }
        }
        let [x, y, z, w] = std::array::from_fn(|k| self.regs[a + k]);
        Ok(Some(match b {
            B::char | B::lower | B::upper | B::trim | B::left | B::right | B::copystr | B::strcmp | B::substr2 | B::substr3 | B::substr4
            | B::str2list | B::ascii | B::isalpha | B::islower | B::isupper | B::isalnum | B::isdigit | B::isspace | B::isgraph | B::ispunct
            | B::iscntrl | B::isprint | B::isxdigit | B::hex2str | B::windowsnl => return self.text_builtin(b, [x, y, z, w]).map(Some),
            B::fabs | B::max | B::min | B::number | B::float1 | B::decimal1 | B::decimal2 | B::integer1 | B::divide3 | B::near3 | B::text1
            | B::text2 | B::round1 | B::round2 | B::integerpart1 | B::decimalpart1 | B::decimals1h | B::digits1 | B::abs1 | B::sign1 | B::clamp3
            | B::fromhex1 | B::decimals | B::hex | B::dec | B::ceil | B::floor | B::sqrt | B::sin | B::cos | B::tan | B::asin | B::acos
            | B::atan | B::atan2 | B::sinh | B::cosh | B::tanh | B::log | B::log10 | B::exp | B::pow | B::random | B::random0 | B::srandom
            | B::int2bytes | B::float2bytes | B::double2bytes | B::bytes2int | B::bytes2float | B::bytes2double | B::unsigned2
            | B::unsigned3 => return self.number_builtin(at.pc, b, [x, y, z, w]).map(Some),
            B::find2 | B::find3 | B::find4 | B::sort1 | B::sort2 | B::reverse | B::list1 | B::list2d | B::newlist1 | B::newlist2d
            | B::list2str1 | B::list2str2 | B::list2str3 | B::mapof1 | B::keys1 | B::values1 | B::haskey2 => {
                return self.list_builtin(at.pc, b, [x, y, z, w]).map(Some);
            }
            B::islist => Value::Int(i64::from(matches!(x, Value::Vec(l) if !l.closure))),
            B::isstring => {
                let text = matches!(x, Value::Str(_)) && !(x.is_choice() && self.strict_at(at.pc));
                Value::Int(i64::from(text || matches!(x, Value::Vec(l) if l.closure)))
            }
            B::isnumber => Value::Int(i64::from(x.is_number() || matches!(x, Value::Bool(_)) && !self.strict_at(at.pc))),
            B::isobject => Value::Int(i64::from(matches!(x, Value::Obj(_)))),
            B::ispointer => Value::Int(i64::from(matches!(x, Value::Dll(_) | Value::Ptr(_)))),
            B::isempty1 => Value::Int(i64::from(x.bytes() == Some(b""))),
            B::isnull => {
                Value::Int(i64::from(matches!(x, Value::Nil(_)) || x.bytes().is_some_and(|t| t.is_empty() || t.eq_ignore_ascii_case(b"null"))))
            }
            B::string => return self.string(at.pc, x).map(Some),
            B::typeof_ => Value::text(self.type_name(at.pc, x)),
            B::assert => return self.assert(x).map(Some),
            B::nothing | B::isandroid | B::ismsdos => Value::Int(0),
            B::iswindows => Value::Int(i64::from(cfg!(windows))),
            B::iswindows64 => Value::Int(i64::from(cfg!(all(windows, target_pointer_width = "64")))),
            B::islinux => Value::Int(i64::from(cfg!(target_os = "linux"))),
            B::ismacosx => Value::Int(i64::from(cfg!(target_os = "macos"))),
            B::isfreebsd => Value::Int(i64::from(cfg!(target_os = "freebsd"))),
            B::isunix => Value::Int(i64::from(!cfg!(windows))),
            B::version => Value::text("1.27"),
            B::unjudged1 => x.marked(Outside::Func),
            B::standsin1 => self.stands_in(x),
            B::cmdguard1 => {
                if x.bytes().is_none() || planted("command") {
                    return Ok(None);
                }
                let said = "Error (COMMAND_LINE_BUILT) : a command line is written at the call, or is an invocation of a declared COMMAND; \
                            this text was made elsewhere";
                return self.fail(said);
            }
            B::attributes | B::ismethod | B::isattribute | B::getattribute | B::setattribute | B::methods | B::isfunction | B::functions
            | B::classes | B::ringvm_classeslist | B::cfunctions | B::globals | B::prevfilename | B::packages | B::addattribute | B::addmethod
            | B::refv | B::reference | B::object2pointer | B::obj2ptr | B::pointer2object | B::ptr2obj | B::pointercompare | B::ptrcmp
            | B::refcount | B::catchlast => return self.reflect(at, b, [x, y, z]).map(Some),
            B::eval => {
                // the answer comes with a count of its own, since the registers it stood in are empty again
                let v = self.eval_builtin(at, x)?;
                self.set(at, to, v);
                release(v);
                return Ok(None);
            }
            B::clock | B::clockspersecond | B::date | B::time | B::timelist | B::adddays | B::diffdays | B::syssleep => {
                return self.time_builtin(b, x, y).map(Some);
            }
            B::fopen | B::fclose | B::fflush | B::fwrite | B::fread | B::fgetc | B::fputc | B::fputs | B::fgets | B::fseek | B::ftell
            | B::rewind | B::feof | B::ferror | B::clearerr | B::ungetc | B::tempfile | B::freopen | B::perror | B::fgetpos | B::fsetpos
            | B::stdinv | B::stdoutv | B::stderrv => return self.file_builtin(b, [x, y, z]).map(Some),
            B::fexists | B::readf | B::writef | B::direxists | B::removefile | B::rename | B::makedir1 | B::dir | B::currentdir | B::chdir
            | B::exefolder | B::exefilename | B::getpathtype | B::tempname | B::filename | B::sysargv | B::sysget | B::sysset
            | B::sysunset => return self.folder_builtin(b, x, y).map(Some),
            B::system => return self.system(x).map(Some),
            B::loadlib => return self.load_library(x).map(Some),
            B::bye => {
                self.flush();
                self.ends(0);
            }
            B::giveline => Value::came(self.give_line()?, Outside::Input),
            B::tui_init | B::tui_done | B::tui_size | B::tui_key => self.console_builtin(b),
            B::web_serve | B::web_wait | B::web_done | B::web_bye => return self.web_builtin(b, x).map(Some),
            B::admitstate0 => return self.admit_state(None).map(Some),
            B::admitstate1 => return self.admit_state(Some(x)).map(Some),
            B::admitstart2 | B::admitstart3 | B::admitstart4 | B::admitfinish | B::admitfile | B::admitcode | B::replacefile | B::replacecode
            | B::releasefile | B::releasecode | B::admitapp | B::replaceapp => return self.admit(at, b, [x, y, z, w]).map(Some),
        }))
    }

    fn string(&mut self, pc: u32, x: Value) -> Got<Value> {
        let strict = self.strict_at(pc);
        Ok(match x {
            Value::Str(s) if x.is_choice() => Value::text(&s.bytes[..]),
            Value::Str(_) => x,
            Value::Bool(t) => Value::text(match (strict, t) {
                (true, true) => "true",
                (true, false) => "false",
                (false, true) => "1",
                (false, false) => "0",
            }),
            _ if x.is_number() => Value::text(self.number_text(strict, x)),
            _ => return self.bad(),
        })
    }

    /// a number as `String` writes it
    pub(super) fn number_text(&self, strict: bool, x: Value) -> Vec<u8> {
        match x {
            Value::Num(f) if strict => {
                let mut t = Vec::new();
                crate::number::float_text(f, &mut t);
                t
            }
            Value::Dec { .. } if !strict => self.num_text(Value::Num(x.float().unwrap_or(0.0))),
            x => self.num_text(x),
        }
    }

    fn type_name(&self, pc: u32, x: Value) -> &'static str {
        let strict = self.strict_at(pc);
        match x {
            Value::Dec { .. } if strict => "DECIMAL",
            Value::Bool(_) if strict => "BOOLEAN",
            Value::Int(_) | Value::Num(_) | Value::Dec { .. } | Value::Bool(_) => "NUMBER",
            Value::Str(_) if strict && x.is_choice() => "CHOICE",
            Value::Vec(l) if !l.closure => "LIST",
            Value::Str(_) | Value::Nil(_) | Value::Vec(_) => "STRING",
            Value::Obj(_) => "OBJECT",
            Value::Dll(_) => "DLL",
            Value::Ptr(p) => self.pointer_kind(p),
        }
    }

    fn assert(&mut self, x: Value) -> Got<Value> {
        let holds = match x {
            Value::Int(i) => i != 0,
            Value::Num(f) => f != 0.0,
            Value::Str(t) => !t.bytes.is_empty(),
            Value::Vec(l) => !l.items.is_empty(),
            Value::Ptr(p) => self.pointer(p) != 0,
            Value::Dll(_) => true,
            _ => return self.bad(),
        };
        if holds { Ok(Value::text("")) } else { self.fail("Error (R48) : Assertion Failed!") }
    }
}
