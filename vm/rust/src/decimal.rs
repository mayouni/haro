//! Haro's decimal (v0.52, D55 T4): an exact base-10 number, a 64-bit coefficient and a scale -- the digits after its point, 0 to 18.
//! `12.50` is 1250 at scale 2. The Rust of vm/src/decimal.zig.
//!
//!   + -          exact at the larger scale            * exact, the scales added
//!   /            the exact quotient in the fewest digits, or `Inexact` when it has no end (1 / 3)
//!   div_round    the quotient rounded half to even, to the places asked (Haro's `Divide`)
//!   past 64 bits of coefficient or 18 digits of scale: `Overflow`
use crate::number;

pub const MAX_SCALE: u32 = 18;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Dec {
    pub c: i64,
    pub s: u32,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Fail {
    Overflow,
    Inexact,
    Zero,
}
use Fail::{Inexact, Overflow, Zero};

const POW10: [i128; 39] = {
    let mut p = [1i128; 39];
    let mut i = 1;
    while i < 39 {
        p[i] = p[i - 1] * 10;
        i += 1;
    }
    p
};
/// the powers a scale can name, in 64 bits
const POW10_64: [i64; 19] = {
    let mut p = [1i64; 19];
    let mut i = 1;
    while i < 19 {
        p[i] = p[i - 1] * 10;
        i += 1;
    }
    p
};

#[inline]
fn fit(v: i128) -> Result<i64, Fail> {
    i64::try_from(v).map_err(|_| Overflow)
}

/// a coefficient of 64 bits from its size and its sign; the size is never past `i64::MAX`, so `-2^63` is not reached, as in Zig
fn signed(q: u128, neg: bool) -> Result<i64, Fail> {
    let c = i64::try_from(q).map_err(|_| Overflow)?;
    Ok(if neg { -c } else { c })
}

/// `x` brought to scale `s` (s >= x.s)
#[inline]
fn up(x: Dec, s: u32) -> i128 {
    i128::from(x.c) * POW10[(s - x.s) as usize]
}

#[inline]
pub fn add(a: Dec, b: Dec) -> Result<Dec, Fail> {
    if a.s == b.s {
        return Ok(Dec { c: a.c.checked_add(b.c).ok_or(Overflow)?, s: a.s });
    }
    let s = a.s.max(b.s);
    Ok(Dec { c: fit(up(a, s) + up(b, s))?, s })
}

#[inline]
pub fn sub(a: Dec, b: Dec) -> Result<Dec, Fail> {
    if a.s == b.s {
        return Ok(Dec { c: a.c.checked_sub(b.c).ok_or(Overflow)?, s: a.s });
    }
    let s = a.s.max(b.s);
    Ok(Dec { c: fit(up(a, s) - up(b, s))?, s })
}

pub fn mul(a: Dec, b: Dec) -> Result<Dec, Fail> {
    let s = a.s + b.s;
    if s > MAX_SCALE {
        return Err(Overflow);
    }
    Ok(Dec { c: a.c.checked_mul(b.c).ok_or(Overflow)?, s })
}

/// the remainder with the dividend's sign, at the larger scale (C's fmod, exact)
pub fn rem(a: Dec, b: Dec) -> Result<Dec, Fail> {
    if b.c == 0 {
        return Err(Zero);
    }
    let s = a.s.max(b.s);
    Ok(Dec { c: fit(up(a, s) % up(b, s))?, s })
}

/// by value: 0.10 and 0.1 are equal
#[inline]
pub fn cmp(a: Dec, b: Dec) -> std::cmp::Ordering {
    if a.s == b.s {
        return a.c.cmp(&b.c);
    }
    let s = a.s.max(b.s);
    up(a, s).cmp(&up(b, s))
}

fn gcd(mut a: u128, mut b: u128) -> u128 {
    while b != 0 {
        (a, b) = (b, a % b);
    }
    a
}

/// The exact quotient, in the fewest digits after its point: it exists when the reduced divisor is 2^p 5^q, and its scale is then
/// max(p, q) less the scales' difference; trailing zeros after the point are dropped.
pub fn div(a: Dec, b: Dec) -> Result<Dec, Fail> {
    if b.c == 0 {
        return Err(Zero);
    }
    if a.c == 0 {
        return Ok(Dec { c: 0, s: 0 });
    }
    let mut n = u128::from(a.c.unsigned_abs());
    let mut d = u128::from(b.c.unsigned_abs());
    let g = gcd(n, d);
    n /= g;
    d /= g;
    let (mut p, mut q) = (0u32, 0u32);
    while d.is_multiple_of(2) {
        d /= 2;
        p += 1;
    }
    while d.is_multiple_of(5) {
        d /= 5;
        q += 1;
    }
    if d != 1 {
        return Err(Inexact);
    }
    let m = p.max(q);
    // n / (2^p 5^q) = n 2^(m-p) 5^(m-q) / 10^m
    let mut coeff = n;
    for _ in 0..m - p {
        coeff = coeff.checked_mul(2).ok_or(Overflow)?;
    }
    for _ in 0..m - q {
        coeff = coeff.checked_mul(5).ok_or(Overflow)?;
    }
    // the value is coeff * 10^-(m) * 10^(b.s - a.s)
    let mut scale = i64::from(m) + i64::from(a.s) - i64::from(b.s);
    if scale < 0 {
        coeff = coeff.checked_mul(pow10(scale.unsigned_abs())).ok_or(Overflow)?;
        scale = 0;
    }
    while scale > 0 && coeff.is_multiple_of(10) {
        coeff /= 10;
        scale -= 1;
    }
    let s = u32::try_from(scale).ok().filter(|s| *s <= MAX_SCALE).ok_or(Inexact)?;
    Ok(Dec { c: signed(coeff, (a.c < 0) != (b.c < 0))?, s })
}

/// ten to the power `n`, n at most 38
fn pow10(n: u64) -> u128 {
    POW10[n as usize].unsigned_abs()
}

/// n / d rounded half to even
fn round_half_even(n: u128, d: u128) -> u128 {
    let q = n / d;
    let twice = n % d * 2;
    if twice > d || (twice == d && q % 2 == 1) { q + 1 } else { q }
}

/// a / b rounded half to even to `places` digits after the point (Haro's `Divide(a, b, iPlaces)`)
pub fn div_round(a: Dec, b: Dec, places: u32) -> Result<Dec, Fail> {
    if b.c == 0 {
        return Err(Zero);
    }
    if places > MAX_SCALE {
        return Err(Overflow);
    }
    // value * 10^places = a.c * 10^(places + b.s - a.s) / b.c
    let e = i64::from(places) + i64::from(b.s) - i64::from(a.s);
    let mut n = u128::from(a.c.unsigned_abs());
    let mut d = u128::from(b.c.unsigned_abs());
    if e >= 0 {
        n = n.checked_mul(pow10(e.unsigned_abs())).ok_or(Overflow)?;
    } else {
        d = d.checked_mul(pow10(e.unsigned_abs())).ok_or(Overflow)?;
    }
    Ok(Dec { c: signed(round_half_even(n, d), (a.c < 0) != (b.c < 0))?, s: places })
}

/// `x` rounded half to even to `places` (or widened with zeros when it has fewer)
pub fn round(x: Dec, places: u32) -> Result<Dec, Fail> {
    if places > MAX_SCALE {
        return Err(Overflow);
    }
    if places >= x.s {
        return Ok(Dec { c: fit(up(x, places))?, s: places });
    }
    div_round(x, Dec { c: 1, s: 0 }, places)
}

/// The float nearest `x`, a value half way between two going to the even one (v0.103, HARO-FLOATDECIMAL-01). Up to 2^53 units both
/// numbers of the division are floats already and it rounds once. Past them the quotient is taken in integers, 57 bits of it or more,
/// its last bit set when anything is left over, and that integer becomes a float once.
pub fn to_f64(x: Dec) -> f64 {
    let mag = x.c.unsigned_abs();
    let p = POW10_64[x.s as usize];
    if mag <= 1 << 53 {
        return x.c as f64 / p as f64;
    }
    let n = u128::from(mag) << 64;
    let p = u128::from(p.unsigned_abs());
    let q = n / p | u128::from(!n.is_multiple_of(p));
    let f = q as f64 * (1.0 / 18446744073709551616.0);
    if x.c < 0 { -f } else { f }
}

/// The integer below `x` (v0.103): Haro's `Floor` of a decimal
pub fn floor(x: Dec) -> i64 {
    x.c.div_euclid(POW10_64[x.s as usize])
}

/// The integer above `x`: Haro's `Ceil`
pub fn ceil(x: Dec) -> i64 {
    let p = POW10_64[x.s as usize];
    x.c.div_euclid(p) + i64::from(x.c.rem_euclid(p) != 0)
}

/// its integer when it is whole
pub fn whole(x: Dec) -> Option<i64> {
    let p = POW10_64[x.s as usize];
    (x.c % p == 0).then(|| x.c / p)
}

/// The value's digits, added to `out`: `-1.50`, `0.005`, `12`
pub fn write(x: Dec, out: &mut Vec<u8>) {
    let mut b = [0u8; 20];
    let ds = number::digits(x.c.unsigned_abs(), &mut b);
    let s = x.s as usize;
    if x.c < 0 {
        out.push(b'-');
    }
    if s == 0 {
        out.extend_from_slice(ds);
    } else if ds.len() <= s {
        out.extend_from_slice(b"0.");
        out.resize(out.len() + s - ds.len(), b'0');
        out.extend_from_slice(ds);
    } else {
        let (whole, part) = ds.split_at(ds.len() - s);
        out.extend_from_slice(whole);
        out.push(b'.');
        out.extend_from_slice(part);
    }
}

pub fn text(x: Dec) -> String {
    let mut out = Vec::with_capacity(24);
    write(x, &mut out);
    number::ascii(out)
}

/// A literal or a text: `[-]digits[.digits]`, its scale the digits written after the point. None when it is no decimal; `Overflow`
/// when it holds more than the coefficient or the scale can.
pub fn parse(t: &[u8]) -> Result<Option<Dec>, Fail> {
    let (neg, t) = match t {
        [b'-', r @ ..] => (true, r),
        [b'+', r @ ..] => (false, r),
        _ => (false, t),
    };
    let (mut c, mut scale, mut point, mut digits) = (0i64, 0u32, false, 0usize);
    for &ch in t {
        match ch {
            b'.' if point => return Ok(None),
            b'.' => point = true,
            b'0'..=b'9' => {
                c = c.checked_mul(10).and_then(|v| v.checked_add(i64::from(ch - b'0'))).ok_or(Overflow)?;
                digits += 1;
                scale = scale.saturating_add(u32::from(point));
            }
            _ => return Ok(None),
        }
    }
    if digits == 0 {
        return Ok(None);
    }
    if scale > MAX_SCALE {
        return Err(Overflow);
    }
    Ok(Some(Dec { c: if neg { -c } else { c }, s: scale }))
}

/// A float to `places`, read off the digits it is written with at that precision
pub fn from_f64(f: f64, places: u32) -> Result<Dec, Fail> {
    if places > MAX_SCALE || !f.is_finite() {
        return Err(Overflow);
    }
    let mut b = Vec::with_capacity(32);
    number::render(f, Some(places as usize), &mut b);
    parse(&b)?.ok_or(Overflow)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn d(c: i64, s: u32) -> Dec {
        Dec { c, s }
    }

    #[test]
    fn decimal() {
        assert_eq!("0.3", text(add(d(1, 1), d(2, 1)).unwrap()));
        assert_eq!("3.5", text(div(d(7, 0), d(2, 0)).unwrap()));
        assert_eq!("0.125", text(div(d(1, 0), d(8, 0)).unwrap()));
        assert_eq!("3", text(div(d(15, 1), d(5, 1)).unwrap()));
        assert_eq!(Err(Inexact), div(d(1, 0), d(3, 0)));
        assert_eq!("0.12", text(div_round(d(1, 0), d(8, 0), 2).unwrap()));
        assert_eq!("-0.33", text(div_round(d(-1, 0), d(3, 0), 2).unwrap()));
        assert_eq!("-1.50", text(d(-150, 2)));
        assert_eq!("0.005", text(d(5, 3)));
        assert_eq!(123456789.12345679, to_f64(d(12345678912345679, 8)));
        assert_eq!(0, floor(d(999999999999999999, 18)));
        assert_eq!(-1, ceil(d(-1000000000000000001, 18)));
    }
}
