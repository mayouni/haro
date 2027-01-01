//! What a test gives a program in place of a door (doc/DOORS.md, section 8; D124): `haro --standins <file> <program>`. The file is a sentence of
//! Haro's language `standins`, judged by its court before anything of the program runs. The run says what stands in on its standard error, and the
//! program is not told.
use crate::compile::load::{Places, join};
use crate::plant::planted;
use crate::{forge, page};
use std::fs;
use std::path::Path;

/// What a file of stand-ins gives a run.
#[derive(Default)]
pub struct StandIns {
    pub clock: Option<Clock>,
    pub roots: Vec<Root>,
}

impl StandIns {
    pub fn said(&self) -> String {
        self.clock.iter().map(Clock::said).chain(self.roots.iter().map(Root::said)).collect()
    }
}

/// The folder that a run is given in place of one that the program declares.
pub struct Root {
    /// the name the program declares it by
    pub name: String,
    /// the folder as it was written
    pub at: String,
}

impl Root {
    /// what the run says of it, in the words of its declaration
    fn said(&self) -> String {
        let there = if Path::new(&self.at).is_dir() || planted("there") { "" } else { ", where no folder is yet" };
        format!("stand-in: ROOT {} AT \"{}\"{there}\n", self.name, self.at)
    }
}

/// The clock that a run is given in place of the machine's.
pub struct Clock {
    pub name: String,
    /// the instant it begins at, as it was written, and in seconds since 1970 in UTC
    pub at: String,
    pub from: i64,
    /// how far east of UTC it lives, in minutes
    pub offset: i64,
    /// how far it moves after each reading, in milliseconds
    pub step: i64,
    pub seed: Option<u32>,
}

impl Clock {
    /// what the run says of it, in the words of its declaration
    pub fn said(&self) -> String {
        let seed = self.seed.map_or_else(String::new, |s| format!(", SEED {s}"));
        format!("stand-in: CLOCK {} AT \"{}\", OFFSET {}, STEP {}{seed}\n", self.name, self.at, self.offset, self.step)
    }

    /// what chance begins from: the instant, where the clock names no number
    pub fn chance(&self) -> u32 {
        self.seed.filter(|_| !planted("seed")).unwrap_or(self.from as u32)
    }
}

/// how many days after the first of 1970 a day of the calendar is
pub fn day_number(year: i64, month: i64, day: i64) -> i64 {
    // a year that begins in March: the day a leap year adds is its last
    let (y, m) = if month > 2 { (year, month - 3) } else { (year - 1, month + 9) };
    let era = y.div_euclid(400);
    let of_era = y.rem_euclid(400);
    era * 146_097 + of_era * 365 + of_era / 4 - of_era / 100 + (153 * m + 2) / 5 + day - 1 - 719_468
}

/// the year, the month and the day that stand so many days after the first of 1970
pub fn day_of(n: i64) -> (i64, i64, i64) {
    let n = n + 719_468;
    let (era, of_era) = (n.div_euclid(146_097), n.rem_euclid(146_097));
    let y = (of_era - of_era / 1_460 + of_era / 36_524 - of_era / 146_096) / 365;
    let d = of_era - (365 * y + y / 4 - y / 100);
    let m = (5 * d + 2) / 153;
    let (day, month) = (d - (153 * m + 2) / 5 + 1, if m < 10 { m + 3 } else { m - 9 });
    (y + era * 400 + i64::from(month <= 2), month, day)
}

/// what the file declares, or why it is refused
pub fn read(file: &str) -> Result<StandIns, String> {
    if page::BROWSER {
        return Err("haro --standins: a browser's haro takes no stand-ins\n".into());
    }
    judged(file).map_err(|why| format!("haro --standins: {file} is refused, and nothing ran -- {why}\n"))
}

fn judged(file: &str) -> Result<StandIns, String> {
    let text = fs::read(file).map_err(|_| "STANDINS_NOT_READ: no such file can be read")?;
    let Places { home, exe } = Places::here();
    let home = home.ok_or("this haro finds no forge (HARO_HOME names its folder)")?;
    let language = join(&[&home, "standins.haro"]);
    let declared = fs::read(&language).map_err(|_| format!("this haro finds no {language} (HARO_HOME names the forge's folder)"))?;
    let court = forge::forge(&exe, &language, &declared);
    let told = forge::told(&court, "standin_lib.haro", "HaroStandinsTold", &text, "standins")?;
    let mut all = StandIns::default();
    for line in told.lines().filter(|l| !l.is_empty()) {
        each(line, &mut all)?;
    }
    if all.clock.is_none() && all.roots.is_empty() { Err(UNREAD.into()) } else { Ok(all) }
}

const UNREAD: &str = "its court answered nothing that can be read";

/// one line of what `standin_lib.haro` tells
fn each(line: &str, all: &mut StandIns) -> Result<(), String> {
    let mut of = line.split('\t');
    let mut next = || of.next().unwrap_or_default();
    match next() {
        "root" => all.roots.push(Root { name: next().into(), at: next().into() }),
        "clock" => {
            let (name, at) = (next().to_string(), next().to_string());
            let mut number = || next().parse::<i64>().ok();
            let (offset, step, seed) = (number(), number(), number());
            let part = |from: usize, to: usize| at.get(from..to).and_then(|t| t.parse::<i64>().ok()).unwrap_or(0);
            let days = day_number(part(0, 4), part(5, 7), part(8, 10));
            let from = days * 86_400 + part(11, 13) * 3600 + part(14, 16) * 60 + part(17, 19);
            let seed = seed.and_then(|s| u32::try_from(s).ok());
            all.clock = Some(Clock { from, name, offset: offset.unwrap_or(0), step: step.unwrap_or(0), seed, at });
        }
        "refused" => {
            let why = next();
            // the court's `Error (CODE) : its words`
            let (code, said) = why.strip_prefix("Error (").and_then(|w| w.split_once(") : ")).unwrap_or(("", why));
            return Err(if code.is_empty() { said.into() } else { format!("{code}: {said}") });
        }
        _ => return Err(UNREAD.into()),
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::{day_number, day_of};

    #[test]
    fn a_day_and_its_number() {
        for (y, m, d, n) in [(1970, 1, 1, 0), (1969, 12, 31, -1), (2000, 2, 29, 11_016), (1900, 1, 1, -25_567), (9999, 12, 31, 2_932_896), (2100, 3, 1, 47_541)] {
            assert_eq!(day_number(y, m, d), n);
            assert_eq!(day_of(n), (y, m, d));
        }
        for n in (-30_000..3_000_000).step_by(37) {
            let (y, m, d) = day_of(n);
            assert_eq!(day_number(y, m, d), n);
        }
    }
}
