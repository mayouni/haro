//! The built-ins of the clock and of dates.
use super::arith::narrow;
use super::words::BADRANGE;
use super::{Got, Machine};
use crate::builtin::Builtin as B;
use crate::c::{self, Date};
use crate::plant::planted;
use crate::standin;
use crate::value::Value;
use std::time::Instant;

const OVERFLOW: &str = "Error: Timer Overflow!";
/// the forms of `TimeList`, in its order
const FORMS: [&std::ffi::CStr; 21] = [
    c"%a", c"%A", c"%b", c"%B", c"%c", c"%d", c"%H", c"%I", c"%j", c"%m", c"%M", c"%p", c"%S", c"%U", c"%w", c"%x", c"%X", c"%y", c"%Y", c"%Z", c"%%",
];
/// the days of 400 years, after which the calendar begins again
const CYCLE: i64 = 146_097;

/// The program's clock: the machine's, or the one that a test gives this run (`standin.rs`).
pub(super) enum Clock {
    /// The C runtime's own stops after 24 days on Windows, so what is added to it is measured apart.
    Real { began: Instant, ticks: i64 },
    /// `passed`: the milliseconds since the program started
    Given { clock: Box<standin::Clock>, passed: i64 },
}

/// what a clock reads that read `ticks` when the program started, in milliseconds
fn counted(ticks: i64, since: u128) -> i64 {
    ticks.saturating_add(i64::try_from(since).unwrap_or(i64::MAX))
}

/// the zone of a date, in the forms of `TimeList`
const ZONE: usize = 19;

impl Clock {
    pub fn new() -> Clock {
        Clock::Real { began: Instant::now(), ticks: c::ticks() }
    }

    pub fn given(clock: standin::Clock) -> Clock {
        Clock::Given { clock: Box::new(clock), passed: 0 }
    }

    /// what has passed on a clock that is given, which then moves by its step
    fn read(passed: &mut i64, step: i64) -> i64 {
        let now = *passed;
        *passed = now.saturating_add(if planted("step") { 0 } else { step });
        now
    }

    fn now(&mut self) -> i64 {
        match self {
            Clock::Real { began, ticks } if cfg!(windows) => counted(*ticks, began.elapsed().as_millis()),
            Clock::Real { .. } => c::ticks(),
            Clock::Given { clock, passed } => Clock::read(passed, clock.step).saturating_mul(c::CLOCKS / 1000),
        }
    }

    /// the date and the hour where the program lives, and the name of its zone when that is not the machine's
    fn date(&mut self) -> Option<(Date, Option<String>)> {
        let Clock::Given { clock, passed } = self else { return Some((c::local(c::now())?, None)) };
        let now = clock.from.checked_add(Clock::read(passed, clock.step).div_euclid(1000))?;
        let now = now + if planted("offset") { 0 } else { clock.offset * 60 };
        let (day, second) = (now.div_euclid(86_400), now.rem_euclid(86_400));
        let (year, month, of_month) = standin::day_of(day);
        let east = clock.offset.abs();
        let zone = format!("UTC{}{:02}:{:02}", if clock.offset < 0 { '-' } else { '+' }, east / 60, east % 60);
        let d = Date {
            sec: (second % 60) as i32,
            min: (second / 60 % 60) as i32,
            hour: (second / 3600) as i32,
            day: of_month as i32,
            month: month as i32 - 1,
            year: year as i32 - 1900,
            // the first of 1970 was a Thursday
            weekday: (day + 4).rem_euclid(7) as i32,
            yearday: (day - standin::day_number(year, 1, 1)) as i32,
            ..Date::default()
        };
        (year <= 9999 || planted("lastyear")).then_some((d, Some(zone)))
    }

    /// whether the clock moves for a program that sleeps: then nothing waits
    fn sleeps(&mut self, ms: u64) -> bool {
        let Clock::Given { passed, .. } = self else { return false };
        *passed = passed.saturating_add(i64::try_from(ms).unwrap_or(i64::MAX));
        !planted("waits")
    }

    /// when a day begins on a clock that is given, in seconds since 1970; None on the machine's, which knows its own zone
    fn begins(&self, [day, month, year]: [i64; 3]) -> Option<i64> {
        let Clock::Given { clock, .. } = self else { return None };
        (!planted("zone")).then(|| standin::day_number(year, month, day) * 86_400 - clock.offset * 60)
    }
}

fn leap(year: i64) -> bool {
    year % 400 == 0 || year % 4 == 0 && year % 100 != 0
}

fn days(month: i64, year: i64) -> i64 {
    match month {
        2 => 28 + i64::from(leap(year)),
        4 | 6 | 9 | 11 => 30,
        _ => 31,
    }
}

/// the day, the month and the year that a text writes as `24/12/2026`
fn date(t: &[u8]) -> Option<[i64; 3]> {
    let [a, b, s1, c, d, s2, e, f, g, h] = *t else { return None };
    let digits = [a, b, c, d, e, f, g, h];
    let mark = |s: u8| matches!(s, b'/' | b'-' | b'.' | b' ');
    if !digits.iter().all(u8::is_ascii_digit) || !mark(s1) || !mark(s2) {
        return None;
    }
    let of = |from: usize, to: usize| digits[from..to].iter().fold(0, |n, d| n * 10 + i64::from(d - b'0'));
    let (day, month, year) = (of(0, 2), of(2, 4), of(4, 8));
    (day >= 1 && (1..=12).contains(&month) && year >= 1 && day <= days(month, year)).then_some([day, month, year])
}

impl Machine {
    pub(super) fn time_builtin(&mut self, b: B, x: Value, y: Value) -> Got<Value> {
        Ok(match b {
            B::clock => Value::Int(self.clock.now()),
            B::clockspersecond => Value::Int(c::CLOCKS),
            B::syssleep => {
                if !x.is_number() {
                    return self.bad();
                }
                let ms = u64::try_from(x.whole()).unwrap_or(0);
                if !self.clock.sleeps(ms) {
                    std::thread::sleep(std::time::Duration::from_millis(ms));
                }
                Value::text("")
            }
            B::date | B::time | B::timelist => {
                let Some((now, zone)) = self.clock.date() else { return self.fail(OVERFLOW) };
                match b {
                    B::date => Value::text(now.text(c"%d/%m/%Y")),
                    B::time => Value::text(now.text(c"%H:%M:%S")),
                    _ => super::words::vector(FORMS.iter().enumerate().map(|(i, f)| match &zone {
                        Some(z) if i == ZONE => Value::text(z.as_str()),
                        _ => Value::text(now.text(f)),
                    }).collect()),
                }
            }
            B::adddays => {
                let (Some(t), Some(n), true) = (x.bytes(), y.float(), y.is_number()) else { return self.bad() };
                let Some([mut day, mut month, mut year]) = date(t) else { return self.bad() };
                if !(-2_147_483_617.0..=2_147_483_616.0).contains(&n) {
                    return self.fail(BADRANGE);
                }
                day += n as i64;
                year += day.div_euclid(CYCLE) * 400;
                day = day.rem_euclid(CYCLE);
                while day < 1 {
                    (month, year) = if month == 1 { (12, year - 1) } else { (month - 1, year) };
                    day += days(month, year);
                }
                while day > days(month, year) {
                    day -= days(month, year);
                    (month, year) = if month == 12 { (1, year + 1) } else { (month + 1, year) };
                }
                Value::text(format!("{day:02}/{month:02}/{:04}", year.max(0)))
            }
            _ => {
                let (Some(a), Some(b)) = (x.bytes(), y.bytes()) else { return self.bad() };
                let (a, b) = (self.seconds(a)?, self.seconds(b)?);
                narrow(((a - b) as f64 / 86400.0).ceil())
            }
        })
    }

    /// when a date begins, here
    fn seconds(&mut self, t: &[u8]) -> Got<i64> {
        let Some([day, month, year]) = date(t) else { return self.bad() };
        if let Some(s) = self.clock.begins([day, month, year]) {
            // the years that the clock of every build counts
            return if (s < 0 || year > 2997) && !planted("daterange") { self.fail(BADRANGE) } else { Ok(s) };
        }
        let mut d = Date { day: day as i32, month: month as i32 - 1, year: year as i32 - 1900, summer: -1, ..Date::default() };
        match c::seconds(&mut d) {
            -1 => self.fail(BADRANGE),
            _ if d.year > 1097 => self.fail(BADRANGE),
            s => Ok(s),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::counted;

    #[test]
    fn a_program_of_many_days() {
        assert_eq!(counted(16, 2_160_000_000), 2_160_000_016);
        assert_eq!(counted(2_147_483_647, 1), 2_147_483_648);
        assert_eq!(counted(0, 946_080_000_000), 946_080_000_000);
        assert_eq!(counted(1, u128::MAX), i64::MAX);
    }
}
