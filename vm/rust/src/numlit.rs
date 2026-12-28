//! v0.84 (D102; HARO-HEXFLOAT-01): a number literal of a `.haro` file written in hex or with an exponent, as the plain digits every
//! reader of a literal already reads. A hex literal is an exact integer: `0xD800` is `55296`. An exponent literal follows D64: without
//! `f` it is exact -- an integer when written without a point and its exponent is not negative (`1e3` is `1000`), else a decimal
//! (`1.5e3` is `1500.0`, `1e-3` is `0.001`) -- and with `f` a float (`6.62607015e-34f`). A value past what its kind holds comes back as
//! digits no reader accepts, so it is refused where any other literal past its kind is. The Rust of vm/src/numlit.zig.
use std::borrow::Cow;

/// `0x..`, after any leading zeros
pub fn is_hex(t: &str) -> bool {
    let r = t.trim_start_matches('0');
    r.len() < t.len() && r.starts_with(['x', 'X'])
}

/// written with an exponent: a decimal literal holding e or E
pub fn is_exponent(t: &str) -> bool {
    !is_hex(t) && t.contains(['e', 'E'])
}

/// Too many digits for any kind: what a value past its kind comes back as.
const PAST: &str = "99999999999999999999999999999999999999999";

/// The literal as plain digits: hex and exponent literals rewritten, any other returned as it is.
pub fn plain(t: &str) -> Cow<'_, str> {
    let new = if is_hex(t) {
        hex_digits(t)
    } else if is_exponent(t) {
        exp_digits(t)
    } else {
        None
    };
    new.map_or(Cow::Borrowed(t), Cow::Owned)
}

fn hex_digits(t: &str) -> Option<String> {
    let (_, digits) = t.split_once(['x', 'X'])?;
    let mut v = 0u128;
    let mut any = false;
    for c in digits.chars().filter(|c| *c != '_') {
        let d = c.to_digit(16)?;
        if v > u128::MAX >> 4 {
            return Some(PAST.into());
        }
        v = v * 16 + u128::from(d);
        any = true;
    }
    any.then(|| v.to_string())
}

fn exp_digits(t: &str) -> Option<String> {
    let (s, float) = match t.strip_suffix(['f', 'F']) {
        Some(s) => (s, true),
        None => (t, false),
    };
    let (mant, exp) = s.split_once(['e', 'E'])?;
    let Some(exp) = zig_int(exp).filter(|e| (-400..=400).contains(e)) else { return Some(PAST.into()) };
    // the mantissa's digits, and how many of them stand before its point
    let mut digits = String::new();
    let mut before = 0i64;
    let mut point = false;
    for c in mant.chars() {
        match c {
            '_' => {}
            '.' => point = true,
            '0'..='9' => {
                digits.push(c);
                before += i64::from(!point);
            }
            _ => return None,
        }
    }
    // the digits that stand before the point once the exponent is applied
    let at = before + exp;
    let mut out = String::new();
    if at <= 0 {
        out.push_str("0.");
        out.extend(std::iter::repeat_n('0', at.unsigned_abs() as usize));
        out.push_str(&digits);
    } else if at as usize >= digits.len() {
        out.push_str(&digits);
        out.extend(std::iter::repeat_n('0', at as usize - digits.len()));
        // written with a point, or as a float: a point and a zero, so it reads as a decimal or a float
        if point || float {
            out.push_str(".0");
        }
    } else {
        let (whole, part) = digits.split_at(at as usize);
        out.push_str(whole);
        out.push('.');
        out.push_str(part);
    }
    // an integer literal never starts with a run of zeros the readers would misread: strip them, keeping one
    let b = out.as_bytes();
    let mut from = 0;
    while b.len() - from > 1 && b[from] == b'0' && b[from + 1] != b'.' {
        from += 1;
    }
    let mut out = out.split_off(from);
    if float {
        out.push('f');
    }
    Some(out)
}

/// a whole number as Zig's std.fmt.parseInt reads it in base ten: a sign, digits, and `_` between digits
pub fn zig_int(t: &str) -> Option<i64> {
    let b = t.as_bytes();
    let body = b.strip_prefix(b"-").or(b.strip_prefix(b"+")).unwrap_or(b);
    if body.first() == Some(&b'_') || body.last() == Some(&b'_') {
        return None;
    }
    if !t.contains('_') {
        return t.parse().ok();
    }
    t.replace('_', "").parse().ok()
}

#[cfg(test)]
mod tests {
    #[test]
    fn plain() {
        for (t, want) in [
            ("0xD800", "55296"),
            ("0x1_F", "31"),
            ("1e3", "1000"),
            ("1.5e3", "1500.0"),
            ("1e-3", "0.001"),
            ("2E3", "2000"),
            ("1.5e-3", "0.0015"),
            ("1.5e1", "15.0"),
            ("1e3f", "1000.0f"),
            ("6.2607015e-34f", "0.00000000000000000000000000000000062607015f"),
            ("42", "42"),
        ] {
            assert_eq!(want, super::plain(t));
        }
    }
}
