//! What a function promises on its header's line (D158): `uses [filesystem, clock]`, the doors that it and all it calls may open, and `total`,
//! every call of it ends. This file holds what the compiler and the machine both ask: the nine doors, which built-in opens which, and which of them
//! wait for someone outside the program. compile/promise.rs refuses what a program's text shows; run/promise.rs what only the run does.
use crate::builtin::{self, Builtin as B};

/// The nine doors of D51, each a bit, in this order
pub const DOORS: [&str; 9] = ["filesystem", "process", "network", "environment", "dynamic_load", "gpio", "threads", "clock", "inference"];
pub const FILESYSTEM: u16 = 1;
pub const PROCESS: u16 = 1 << 1;
pub const NETWORK: u16 = 1 << 2;
pub const ENVIRONMENT: u16 = 1 << 3;
pub const DYNAMIC_LOAD: u16 = 1 << 4;
pub const CLOCK: u16 = 1 << 7;
/// every door
pub const ALL: u16 = (1 << DOORS.len()) - 1;
/// beside its doors, what a function says: `uses [...]`, and `total`
pub const USES: u16 = 1 << 9;
pub const TOTAL: u16 = 1 << 10;
/// a function of Haro's own files, which says neither: what it opens is Haro's affair
pub const OWN: u16 = 1 << 12;
/// a function of a file in the proof profile (D159), and one of those whose header says no `uses`: there, that is none
pub const PROOF: u16 = 1 << 13;
pub const SILENT: u16 = 1 << 14;

/// the doors of a set, in the order of the nine
pub fn names(doors: u16) -> impl Iterator<Item = &'static str> {
    DOORS.into_iter().enumerate().filter(move |(i, _)| doors >> i & 1 == 1).map(|(_, d)| d)
}

/// a set as a header writes it: `[filesystem, clock]`
pub fn listed(doors: u16) -> String {
    format!("[{}]", names(doors).collect::<Vec<_>>().join(", "))
}

/// the first door of a set
pub fn first(doors: u16) -> &'static str {
    names(doors).next().unwrap_or("")
}

/// The door that a built-in opens, 0 for none. What a program prints, its command line's words and a day's number open none.
const fn door(b: B) -> u16 {
    match b {
        B::readf | B::writef | B::fopen | B::freopen | B::fclose | B::fflush | B::fwrite | B::fread | B::fgetc | B::fputc | B::fputs => FILESYSTEM,
        B::fgets | B::fseek | B::ftell | B::rewind | B::feof | B::ferror | B::clearerr | B::ungetc | B::fgetpos | B::fsetpos => FILESYSTEM,
        B::tempfile | B::tempname | B::fexists | B::direxists | B::dir | B::removefile | B::rename | B::makedir1 | B::chdir => FILESYSTEM,
        B::currentdir | B::getpathtype | B::admitfile | B::replacefile => FILESYSTEM,
        B::system => PROCESS,
        B::web_serve | B::web_wait | B::web_done | B::web_bye => NETWORK,
        B::sysget | B::sysset | B::sysunset | B::exefilename | B::exefolder => ENVIRONMENT,
        B::loadlib => DYNAMIC_LOAD,
        B::clock | B::date | B::time | B::timelist | B::syssleep | B::random | B::random0 => CLOCK,
        _ => 0,
    }
}

/// the same for each built-in, answered once: every call of one asks it
pub static DOOR_OF: [u16; B::ALL.len()] = {
    let (mut all, mut i) = ([0; B::ALL.len()], 0);
    while i < all.len() {
        all[B::ALL[i] as usize] = door(B::ALL[i]);
        i += 1;
    }
    all
};

/// a built-in whose first argument is a file that the program holds open: the standard input and outputs are no door
pub fn on_a_file(b: B) -> bool {
    use B::{clearerr, feof, ferror, fflush, fgetc, fgetpos, fgets, fputc, fputs, fread, fseek, fsetpos, ftell, fwrite, rewind, ungetc};
    matches!(
        b,
        fflush | fwrite | fread | fgetc | fputc | fputs | fgets | fseek | ftell | rewind | feof | ferror | clearerr | ungetc | fgetpos | fsetpos
    )
}

/// of those, the ones that wait for a line when the file is the standard input
pub fn reads(b: B) -> bool {
    matches!(b, B::fread | B::fgetc | B::fgets | B::feof)
}

/// what goes on when someone outside the program does something: a person, a caller, another program
pub fn waits(b: B) -> bool {
    matches!(b, B::giveline | B::web_wait | B::tui_key | B::system)
}

/// what runs a text or a file that is given while the program runs
pub fn runs_a_text(b: B) -> bool {
    use B::{admitapp, admitcode, admitfile, admitstart2, admitstart3, admitstart4, eval, replaceapp, replacecode, replacefile};
    matches!(b, eval | admitfile | admitcode | replacefile | replacecode | admitapp | replaceapp | admitstart2 | admitstart3 | admitstart4)
}

/// The door of a function that the machine holds itself and that is no built-in, by its name in lowercase; None for one of a loaded library
pub fn native(low: &[u8]) -> Option<u16> {
    match low {
        b"systemcmd" | b"systemrun" | b"shutdown" => Some(PROCESS),
        _ => low.starts_with(b"rpp_http_").then_some(NETWORK),
    }
}

pub fn native_waits(low: &[u8]) -> bool {
    matches!(low, b"systemcmd" | b"systemrun" | b"rpp_http_next")
}

/// A name as the file that calls it writes it. What starts a declared command is `Run`, whatever it calls itself.
pub fn written(name: &[u8], haro: bool) -> Vec<u8> {
    match &name.to_ascii_lowercase()[..] {
        b"systemrun" => b"Run".to_vec(),
        b"giveline" => b"give".to_vec(),
        low => builtin::spelled(low).filter(|_| haro).map_or(name.to_vec(), |s| s.as_bytes().to_vec()),
    }
}

/// a built-in as the file that calls it writes it
pub fn word(b: B, haro: bool) -> Vec<u8> {
    let low = match b {
        B::giveline => "giveline",
        _ => builtin::CALLED.iter().find(|r| r.1 == b).map_or("", |r| r.0),
    };
    written(low.to_ascii_lowercase().as_bytes(), haro)
}

/// Whether a promise asks anything of a call of this built-in: the machine asks the functions that are open at no other
pub static ASKED: [bool; B::ALL.len()] = {
    let (mut all, mut i) = ([false; B::ALL.len()], 0);
    while i < all.len() {
        all[B::ALL[i] as usize] = door(B::ALL[i]) != 0 || matches!(B::ALL[i], B::giveline | B::tui_key);
        i += 1;
    }
    all
};
