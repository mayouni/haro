//! The built-ins of the clock and of dates.
use super::arith::narrow;
use super::words::BADRANGE;
use super::{Got, Machine};
use crate::builtin::Builtin as B;
use crate::c::{self, Date};
use crate::value::Value;
use std::time::Instant;

const OVERFLOW: &str = "Error: Timer Overflow!";
/// the forms of `TimeList`, in its order
const FORMS: [&std::ffi::CStr; 21] = [
    c"%a", c"%A", c"%b", c"%B", c"%c", c"%d", c"%H", c"%I", c"%j", c"%m", c"%M", c"%p", c"%S", c"%U", c"%w", c"%x", c"%X", c"%y", c"%Y", c"%Z", c"%%",
];
/// the days of 400 years, after which the calendar begins again
const CYCLE: i64 = 146_097;

/// The program's clock. The C runtime's own stops after 24 days on Windows, so what is added to it is measured apart.
pub(super) struct Clock {
    began: Instant,
    ticks: i64,
    /// how old a court says the program is
    age: i64,
}

impl Clock {
    pub fn new() -> Clock {
        let age = c::variable_number(c"HARO_CLOCK_AGE").filter(|ms| *ms > 0).and_then(|ms| ms.checked_mul(c::CLOCKS / 1000));
        Clock { began: Instant::now(), ticks: c::ticks(), age: age.unwrap_or(0) }
    }

    fn now(&self) -> i64 {
        let t = if cfg!(windows) { self.ticks.saturating_add(i64::try_from(self.began.elapsed().as_millis()).unwrap_or(i64::MAX)) } else { c::ticks() };
        t.saturating_add(self.age)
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
                std::thread::sleep(std::time::Duration::from_millis(u64::try_from(x.whole()).unwrap_or(0)));
                Value::text("")
            }
            B::date | B::time | B::timelist => {
                let Some(now) = c::local(c::now()) else { return self.fail(OVERFLOW) };
                match b {
                    B::date => Value::text(now.text(c"%d/%m/%Y")),
                    B::time => Value::text(now.text(c"%H:%M:%S")),
                    _ => super::words::vector(FORMS.iter().map(|f| Value::text(now.text(f))).collect()),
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
        let mut d = Date { day: day as i32, month: month as i32 - 1, year: year as i32 - 1900, summer: -1, ..Date::default() };
        match c::seconds(&mut d) {
            -1 => self.fail(BADRANGE),
            _ if d.year > 1097 => self.fail(BADRANGE),
            s => Ok(s),
        }
    }
}
