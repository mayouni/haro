//! How a number is written and read. The digits are those of Zig's `std.fmt`, which every Haro program has printed until now: a float's
//! shortest digits that read back as it, in plain decimal, and a float at a number of places, rounded from those shortest digits (half
//! up) -- `render` -- or from its exact value (half to even) -- `places`.
use std::io::Write;

/// The digits of `v`, in `b`
pub fn digits(mut v: u64, b: &mut [u8; 20]) -> &[u8] {
    let mut at = b.len();
    loop {
        at -= 1;
        b[at] = b'0' + (v % 10) as u8;
        v /= 10;
        if v == 0 {
            return &b[at..];
        }
    }
}

/// An integer, added to `out`
pub fn write_int(v: i64, out: &mut Vec<u8>) {
    if v < 0 {
        out.push(b'-');
    }
    out.extend_from_slice(digits(v.unsigned_abs(), &mut [0; 20]));
}

/// Text this file wrote: digits, a sign and a point
pub fn ascii(b: Vec<u8>) -> String {
    String::from_utf8(b).expect("a number is written in ASCII")
}

/// A finite float that is not zero as `m * 10^e`, m the fewest digits that read back as it
fn shortest(f: f64) -> (u64, i32) {
    let mut b = [0u8; 32];
    let mut left = &mut b[..];
    write!(left, "{:e}", f.abs()).expect("a float's digits fit in 32 bytes");
    let unused = left.len();
    let t = &b[..32 - unused];
    let (mut m, mut e, mut point, mut at) = (0u64, 0i32, false, 0);
    while t[at] != b'e' {
        if t[at] == b'.' {
            point = true;
        } else {
            m = m * 10 + u64::from(t[at] - b'0');
            e -= i32::from(point);
        }
        at += 1;
    }
    let (neg, t) = if t[at + 1] == b'-' { (true, &t[at + 2..]) } else { (false, &t[at + 1..]) };
    let x = t.iter().fold(0i32, |x, c| x * 10 + i32::from(c - b'0'));
    e += if neg { -x } else { x };
    (even(f, m, e), e)
}

/// Of two shortest digits that stand equally far from the float, Zig writes the even one and Rust the upper one: 2^-25 is
/// 2.9802322387695312e-8, never ...313. `m` when it is even or the float is nearer to it.
fn even(f: f64, m: u64, e: i32) -> u64 {
    if m.is_multiple_of(2) {
        return m;
    }
    // f = o * 2^x, o odd
    let bits = f.abs().to_bits();
    let (frac, field) = (bits & ((1 << 52) - 1), (bits >> 52) as i32);
    let (o, x) = if field == 0 { (frac, -1074) } else { (frac | 1 << 52, field - 1075) };
    let (o, x) = (u128::from(o >> o.trailing_zeros()), x + o.trailing_zeros() as i32);
    // f stands half way between m and its neighbour n when 2f = (m + n) * 10^e, and m + n is odd
    if e != x + 1 {
        return m;
    }
    let Some(five) = 5u128.checked_pow(e.unsigned_abs()) else { return m };
    let half = |odd: u64| {
        let (a, b) = if e < 0 { (Some(u128::from(odd)), o.checked_mul(five)) } else { (u128::from(odd).checked_mul(five), Some(o)) };
        a.is_some() && a == b
    };
    for (n, sum) in [(m - 1, 2 * m - 1), (m + 1, 2 * m + 1)] {
        // and n reads back as the float too: just below a power of two the floats stand closer
        if half(sum) && format!("{n}e{e}").parse() == Ok(f.abs()) {
            return n;
        }
    }
    m
}

/// `{d}` of Zig for a float, and `{d:.N}` with `precision`: std.fmt.float.render in decimal mode, digit for digit
pub fn render(f: f64, precision: Option<usize>, out: &mut Vec<u8>) {
    if f.is_nan() || f.is_infinite() {
        if f.is_sign_negative() {
            out.push(b'-');
        }
        out.extend_from_slice(if f.is_nan() { b"nan" } else { b"inf" });
        return;
    }
    let (mut m, mut e) = if f == 0.0 { (0, 0) } else { shortest(f) };
    let mut b = [0u8; 20];
    if let Some(p) = precision {
        (m, e) = rounded(m, e, p);
    }
    let ds = digits(m, &mut b);
    if f.is_sign_negative() {
        out.push(b'-');
    }
    // the digits that stand before the point
    let before = e + ds.len() as i32;
    let start = out.len();
    if before <= 0 {
        // 0.000001234
        out.extend_from_slice(b"0.");
        out.resize(out.len() + before.unsigned_abs() as usize, b'0');
        out.extend_from_slice(ds);
    } else if before as usize >= ds.len() {
        // 123456000
        out.extend_from_slice(ds);
        out.resize(out.len() + before as usize - ds.len(), b'0');
        if precision.is_some_and(|p| p != 0) {
            out.push(b'.');
        }
    } else {
        // 12345.6789
        let (whole, part) = ds.split_at(before as usize);
        out.extend_from_slice(whole);
        out.push(b'.');
        out.extend_from_slice(part);
    }
    if let Some(p) = precision {
        // the places asked: zeros added, or the digit past them dropped
        let whole = before.max(1) as usize;
        out.resize(start + if p == 0 { whole } else { whole + 1 + p }, b'0');
    }
}

/// Zig's rounding of the shortest digits to `p` places: half up, on the first digit past them. When that digit is below five the digits
/// keep it, and `render` drops it.
fn rounded(mut m: u64, mut e: i32, p: usize) -> (u64, i32) {
    let n = digits(m, &mut [0; 20]).len();
    let keep = if e > 0 {
        n - 1 + p + e as usize
    } else {
        (p + n).saturating_sub(e.unsigned_abs() as usize)
    };
    if keep < n {
        for _ in keep + 1..n {
            m /= 10;
            e += 1;
        }
        if m % 10 >= 5 {
            m = m / 10 + 1;
            e += 1;
        }
    }
    (m, e)
}

/// A float written with `p` places, rounded half to even from its exact value: `Text(f, p)`, `Round(f, p)`, and what a `.ring` file
/// prints (vm/src/main.zig, fmtPlaces). A whole float past 2^53 is its exact digits, then the zeros. The buffer is the caller's in Zig,
/// and `cap` is its size there: past it the answer was `0`.
pub fn places(f: f64, p: usize, cap: usize, out: &mut Vec<u8>) {
    let start = out.len();
    let zero = |out: &mut Vec<u8>| {
        out.truncate(start);
        out.push(b'0');
    };
    if !f.is_finite() {
        return render(f, Some(p), out);
    }
    let bits = f.abs().to_bits();
    let field = (bits >> 52) as i32;
    let frac = bits & ((1 << 52) - 1);
    // f = m * 2^e exactly
    let (m, e) = if field == 0 { (frac, -1074) } else { (frac | 1 << 52, field - 1075) };
    if e >= 0 {
        if f < 0.0 {
            out.push(b'-');
        }
        whole_digits(m, e, out);
        if out.len() - start + 1 + p >= 128 {
            out.truncate(start);
            return render(f, Some(p), out);
        }
        if p == 0 {
            return;
        }
        if out.len() - start + 1 + p > cap {
            return zero(out);
        }
        out.push(b'.');
        out.resize(out.len() + p, b'0');
        return;
    }
    if e < -120 {
        // too small for 128 bits
        return render(f, Some(p), out);
    }
    let one = 1u128 << -e;
    let mask = one - 1;
    let m = u128::from(m);
    let mut ip = m >> -e;
    let mut rest = m & mask;
    let mut part = [0u8; 96];
    for d in &mut part[..p] {
        rest *= 10;
        *d = (rest >> -e) as u8;
        rest &= mask;
    }
    // the rest decides: more than half up, less down, half to the even digit
    let last = if p == 0 { ip % 2 == 1 } else { part[p - 1] % 2 == 1 };
    if rest * 2 > one || (rest * 2 == one && last) {
        let mut carry = true;
        for d in part[..p].iter_mut().rev() {
            if *d == 9 {
                *d = 0;
            } else {
                *d += 1;
                carry = false;
                break;
            }
        }
        ip += u128::from(carry);
    }
    if f < 0.0 {
        out.push(b'-');
    }
    out.extend_from_slice(digits(ip as u64, &mut [0; 20]));
    if p == 0 {
        return;
    }
    if out.len() - start + 1 + p > cap {
        return zero(out);
    }
    out.push(b'.');
    out.extend(part[..p].iter().map(|d| b'0' + d));
}

/// The digits of m * 2^e, exactly
fn whole_digits(m: u64, e: i32, out: &mut Vec<u8>) {
    let mut limbs = vec![(m % 1_000_000_000) as u32, (m / 1_000_000_000 % 1_000_000_000) as u32];
    for _ in 0..e {
        let mut carry = 0;
        for l in &mut limbs {
            let v = u64::from(*l) * 2 + carry;
            *l = (v % 1_000_000_000) as u32;
            carry = v / 1_000_000_000;
        }
        if carry != 0 {
            limbs.push(carry as u32);
        }
    }
    while limbs.len() > 1 && limbs.last() == Some(&0) {
        limbs.pop();
    }
    let mut first = true;
    for l in limbs.iter().rev() {
        if first {
            out.extend_from_slice(digits(u64::from(*l), &mut [0; 20]));
        } else {
            let _ = write!(out, "{l:09}");
        }
        first = false;
    }
}

/// The largest whole number up to which every float that is whole is written as an integer: 2^53 - 1
pub const EXACT: i64 = 9_007_199_254_740_991;

/// A float of `.haro` code as text (v0.66, D78): its shortest digits
pub fn float_text(f: f64, out: &mut Vec<u8>) {
    match whole(f) {
        Some(i) => write_int(i, out),
        None => render(f, None, out),
    }
}

/// a whole float between -(2^53 - 1) and 2^53 - 1, as its integer
fn whole(f: f64) -> Option<i64> {
    // the conversion loses nothing: the value is whole and in the range
    (f == f.floor() && f.abs() <= EXACT as f64).then(|| f as i64)
}

/// A float to the nearest integer, a tie to the even one; None past 64 bits or not finite
pub fn round_even(f: f64) -> Option<i64> {
    whole_i64(f.round_ties_even())
}

/// a float that is whole, as an integer of 64 bits; None past 9.2e18, the bound the Zig program keeps
pub fn whole_i64(f: f64) -> Option<i64> {
    (f.is_finite() && f.abs() < 9.2e18).then(|| f as i64)
}

/// The float `t` writes: Zig's std.fmt.parseFloat, which reads what Rust's own parse does and two things more -- `_` between two digits,
/// and a hex float
pub fn parse_float(t: &[u8]) -> Option<f64> {
    let (neg, s) = match t {
        [b'-', r @ ..] => (true, r),
        [b'+', r @ ..] => (false, r),
        _ => (false, t),
    };
    let f = if let [b'0', b'x' | b'X', r @ ..] = s { hex_float(r)? } else { plain_float(s)? };
    Some(if neg { -f } else { f })
}

/// the underscores of `s` each stand between two digits
fn underscores(s: &[u8], hex: bool) -> bool {
    let digit = |i: usize| s.get(i).is_some_and(|c| if hex { c.is_ascii_hexdigit() } else { c.is_ascii_digit() });
    s.iter().enumerate().all(|(i, c)| *c != b'_' || (i > 0 && digit(i - 1) && digit(i + 1)))
}

fn plain_float(s: &[u8]) -> Option<f64> {
    if s.eq_ignore_ascii_case(b"inf") || s.eq_ignore_ascii_case(b"infinity") {
        return Some(f64::INFINITY);
    }
    if s.eq_ignore_ascii_case(b"nan") {
        return Some(f64::NAN);
    }
    if !s.first().is_some_and(|c| c.is_ascii_digit() || *c == b'.') || !underscores(s, false) {
        return None;
    }
    let t: Vec<u8> = s.iter().copied().filter(|c| *c != b'_').collect();
    std::str::from_utf8(&t).ok()?.parse().ok()
}

/// `MMM.NNNpEEE` in hex digits, after its `0x`: the first sixteen significant digits, and whether any was left out
fn hex_float(s: &[u8]) -> Option<f64> {
    if !underscores(s, true) {
        return None;
    }
    let (mut m, mut e, mut point, mut any, mut more, mut at) = (0u64, 0i64, false, false, false, 0);
    while let Some(&c) = s.get(at) {
        match c {
            b'_' => {}
            b'.' if !point => point = true,
            _ => {
                let Some(d) = char::from(c).to_digit(16) else { break };
                any = true;
                if m >> 60 == 0 {
                    m = m << 4 | u64::from(d);
                    e -= if point { 4 } else { 0 };
                } else {
                    more = true;
                    e += if point { 0 } else { 4 };
                }
            }
        }
        at += 1;
    }
    if !any {
        return None;
    }
    if let [b'p' | b'P', r @ ..] = &s[at..] {
        let (neg, r) = match r {
            [b'-', r @ ..] => (true, r),
            [b'+', r @ ..] => (false, r),
            _ => (false, r),
        };
        if r.is_empty() || !r.iter().all(u8::is_ascii_digit) {
            return None;
        }
        let x = r.iter().fold(0i64, |x, c| if x < 0x1000_0000 { x * 10 + i64::from(c - b'0') } else { x });
        e += if neg { -x } else { x };
    } else if at != s.len() {
        return None;
    }
    Some(scaled(m, e, more))
}

/// m * 2^e to the nearest float, a tie to the even one; `more` when m lost digits that were not all zero
fn scaled(mut m: u64, mut e: i64, more: bool) -> f64 {
    if m == 0 {
        return 0.0;
    }
    // 55 bits: the float's 53, one for the half, one for anything below it
    let shift = 9 - i64::from(m.leading_zeros());
    let sticky = |m: u64, n: u32| if n > 63 { u64::from(m != 0) } else { m >> n | u64::from(m & ((1 << n) - 1) != 0) };
    if shift > 0 {
        m = sticky(m, shift as u32);
    } else {
        m <<= -shift;
    }
    e += shift;
    m |= u64::from(more);
    // the smallest float is 2^-1074, two bits below it kept
    if e < -1076 {
        m = sticky(m, u32::try_from(-1076 - e).unwrap_or(u32::MAX));
        e = -1076;
    }
    let up = m & 3 == 3 || m & 7 == 6;
    m = (m >> 2) + u64::from(up);
    e += 2;
    // m is at most 2^53 and the power is made in two halves, so each product is exact until the last
    if e > 1100 {
        return f64::INFINITY;
    }
    let half = e / 2;
    m as f64 * 2f64.powi(half as i32) * 2f64.powi((e - half) as i32)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn d(f: f64, precision: Option<usize>) -> String {
        let mut b = Vec::new();
        render(f, precision, &mut b);
        ascii(b)
    }

    #[test]
    fn shortest_digits() {
        for (f, want) in [
            (0.1, "0.1"),
            (1e21, "1000000000000000000000"),
            (2f64.powi(-25), "0.000000029802322387695312"),
            (-0.0, "-0"),
            (f64::INFINITY, "inf"),
        ] {
            assert_eq!(want, d(f, None));
        }
        assert_eq!("0.13", d(0.125, Some(2)));
        assert_eq!("1.00", d(0.999, Some(2)));
        assert_eq!("2.50", d(2.5, Some(2)));
    }

    #[test]
    fn exact_places() {
        let p = |f, n| {
            let mut b = Vec::new();
            places(f, n, 400, &mut b);
            ascii(b)
        };
        assert_eq!("0.12", p(0.125, 2));
        assert_eq!("9223372036854775808.0", p(2f64.powi(63), 1));
    }

    #[test]
    fn read_back() {
        for (t, want) in [("0x1p-3", 0.125), ("0x1.8", 1.5), ("1_000", 1000.0), ("5.", 5.0), (".5", 0.5), ("0x1.fffffffffffff8p1023", f64::INFINITY)] {
            assert_eq!(Some(want), parse_float(t.as_bytes()), "{t}");
        }
        for t in ["", "1__0", "_1", "0x", "0x1p", "1e", "."] {
            assert_eq!(None, parse_float(t.as_bytes()), "{t}");
        }
    }
}
