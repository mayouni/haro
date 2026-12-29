//! The built-ins that read a text or make one.
use super::list::find_bytes;
use super::words::{BADRANGE, BADVALUE, vector};
use super::{Got, Machine};
use crate::builtin::Builtin as B;
use crate::value::{Value, truncated};

/// `t` with every `from` in it written as `to`, from its beginning on; `fold` when a letter is found in either case
fn replaced(t: &[u8], from: &[u8], to: &[u8], fold: bool) -> Vec<u8> {
    let mut out = Vec::with_capacity(t.len());
    let mut rest = t;
    if fold {
        while !rest.is_empty() {
            if rest.get(..from.len()).is_some_and(|x| x.eq_ignore_ascii_case(from)) {
                out.extend_from_slice(to);
                rest = &rest[from.len()..];
            } else {
                out.push(rest[0]);
                rest = &rest[1..];
            }
        }
        return out;
    }
    while let Some(i) = find_bytes(rest, from) {
        out.extend_from_slice(&rest[..i]);
        out.extend_from_slice(to);
        rest = &rest[i + from.len()..];
    }
    out.extend_from_slice(rest);
    out
}

fn is(b: B, c: u8) -> bool {
    match b {
        B::isalpha => c.is_ascii_alphabetic(),
        B::islower => c.is_ascii_lowercase(),
        B::isupper => c.is_ascii_uppercase(),
        B::isalnum => c.is_ascii_alphanumeric(),
        B::isspace => matches!(c, b' ' | 9..=13),
        B::isgraph => c.is_ascii_graphic(),
        B::ispunct => c.is_ascii_punctuation(),
        B::iscntrl => c.is_ascii_control(),
        B::isprint => matches!(c, b' '..=b'~'),
        B::isxdigit => c.is_ascii_hexdigit(),
        _ => c.is_ascii_digit(),
    }
}

fn digit(c: u8) -> Option<u8> {
    char::from(c).to_digit(16).map(|d| d as u8)
}

impl Machine {
    pub(super) fn text_builtin(&mut self, b: B, [x, y, z, w]: [Value; 4]) -> Got<Value> {
        // what a number beside the text asks: how many of its bytes, from none to all
        let some = |len: usize| usize::try_from(y.whole()).unwrap_or(0).min(len);
        match b {
            B::char => return Ok(self.letter(truncated(x.float().unwrap_or(0.0)) as u8)),
            B::windowsnl => return Ok(Value::text("\r\n")),
            _ => {}
        }
        let Some(t) = x.bytes() else { return self.bad() };
        Ok(match b {
            B::lower => Value::text(t.to_ascii_lowercase()),
            B::upper => Value::text(t.to_ascii_uppercase()),
            B::trim => {
                let from = t.iter().position(|c| *c != b' ').unwrap_or(t.len());
                let to = t.iter().rposition(|c| *c != b' ').map_or(from, |p| p + 1);
                Value::text(&t[from..to])
            }
            B::left => Value::text(&t[..some(t.len())]),
            B::right => Value::text(&t[t.len() - some(t.len())..]),
            B::copystr => return self.repeated(t, usize::try_from(y.whole()).unwrap_or(0)),
            B::strcmp => {
                let Some(u) = y.bytes() else { return self.bad() };
                Value::Int(t.cmp(u) as i64)
            }
            B::substr2 => match y.whole() {
                i if i >= 1 && i <= t.len() as i64 && y.is_number() => Value::text(&t[i as usize - 1..]),
                _ => Value::text(""),
            },
            B::substr3 => return self.part(t, y, z, false),
            B::substr4 => {
                if !w.is_number() {
                    return self.bad();
                }
                let how = w.float().unwrap_or(0.0);
                if how == 0.0 {
                    return self.part(t, y, z, false);
                }
                if y.bytes().is_none() || z.bytes().is_none() {
                    return self.bad();
                }
                if how != 1.0 {
                    return Ok(Value::text(""));
                }
                return self.part(t, y, z, true);
            }
            B::str2list => {
                let mut lines: Vec<&[u8]> = t.split(|c| *c == b'\n').collect();
                let last = lines.pop().unwrap_or_default();
                let mut lines: Vec<Value> = lines.into_iter().map(|l| Value::text(l.strip_suffix(b"\r").unwrap_or(l))).collect();
                if !last.is_empty() {
                    lines.push(Value::text(last));
                }
                vector(lines)
            }
            B::ascii => Value::Int(t.first().map_or(0, |c| i64::from(*c))),
            B::hex2str => {
                if t.len() % 2 != 0 {
                    return self.fail("Bad parameters value, error in length!");
                }
                let bytes = t.chunks_exact(2).map(|p| Some(digit(p[0])? << 4 | if p[1] == b' ' { 0 } else { digit(p[1])? }));
                match bytes.collect::<Option<Vec<u8>>>() {
                    Some(b) => Value::text(b),
                    None => return self.fail(BADVALUE),
                }
            }
            _ => Value::Int(i64::from(!t.is_empty() && t.iter().all(|c| is(b, *c)))),
        })
    }

    fn repeated(&mut self, t: &[u8], n: usize) -> Got<Value> {
        let len = t.len().checked_mul(n).filter(|n| *n <= u32::MAX as usize);
        let mut out = Vec::new();
        if len.is_none_or(|n| out.try_reserve_exact(n).is_err()) {
            return self.fail(BADRANGE);
        }
        if !t.is_empty() {
            (0..n).for_each(|_| out.extend_from_slice(t));
        }
        Ok(Value::text(out))
    }

    /// `SubStr(t, from, count)` cuts, `SubStr(t, "a", "b")` replaces
    fn part(&mut self, t: &[u8], y: Value, z: Value, fold: bool) -> Got<Value> {
        if let (Some(from), Some(to)) = (y.bytes(), z.bytes()) {
            return if from.is_empty() { self.fail(BADVALUE) } else { Ok(Value::text(replaced(t, from, to, fold))) };
        }
        if !y.is_number() || !z.is_number() {
            return self.bad();
        }
        let (from, count) = (y.whole(), z.whole());
        if from < 1 || from > t.len() as i64 || count <= 0 {
            return Ok(Value::text(""));
        }
        let rest = &t[from as usize - 1..];
        Ok(Value::text(&rest[..usize::try_from(count).unwrap_or(rest.len()).min(rest.len())]))
    }
}
