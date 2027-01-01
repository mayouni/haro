//! The courts' plants: a build made with `--features plants` lets HARO_PLANT name one protection to switch off, and the court must then fail for
//! the text it exists for. In every other build this is the constant false, and the compiler leaves the test out.

#[cfg(feature = "plants")]
pub fn planted(name: &str) -> bool {
    static NAMED: std::sync::OnceLock<String> = std::sync::OnceLock::new();
    // more than one is named with a comma between: a count of what a rule refuses runs with the rule before it off too
    NAMED.get_or_init(|| std::env::var("HARO_PLANT").unwrap_or_default()).split(',').any(|n| n == name)
}

/// What the machine did for the first time in this run, one line each in the file that HARO_SEEN names: an instruction, a built-in, the code
/// of an error. The comparison reads which of them none of its programs reached.
#[cfg(feature = "plants")]
pub fn seen(kind: &'static str, place: usize, name: impl Fn() -> String) {
    use std::io::Write;
    use std::sync::{Mutex, OnceLock};
    use std::sync::atomic::{AtomicBool, Ordering::Relaxed};
    static TO: OnceLock<Option<std::ffi::OsString>> = OnceLock::new();
    // asked at every instruction, so a place already seen costs one read; `place` 0 is an error's, whose words tell
    static MET: [AtomicBool; 1024] = [const { AtomicBool::new(false) }; 1024];
    static SEEN: Mutex<std::collections::BTreeSet<(&str, usize, String)>> = Mutex::new(std::collections::BTreeSet::new());
    let Some(to) = TO.get_or_init(|| std::env::var_os("HARO_SEEN")) else { return };
    if place != 0 && MET[place].swap(true, Relaxed) {
        return;
    }
    let line = format!("{kind} {}\n", name());
    if SEEN.lock().is_ok_and(|mut s| s.insert((kind, place, line.clone())))
        && let Ok(mut f) = std::fs::OpenOptions::new().append(true).create(true).open(to)
    {
        let _ = f.write_all(line.as_bytes());
    }
}

#[cfg(not(feature = "plants"))]
#[inline(always)]
pub fn planted(_: &str) -> bool {
    false
}
