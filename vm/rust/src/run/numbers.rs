//! The built-ins that read a number or make one: conversions, decimals and floats, the C runtime's mathematics, random numbers, bytes.
use super::arith::{narrow, number_in, order};
use super::words::{BADRANGE, DEC_OVER, E7, INT_OVER, R1, R41, R51, type_article, vector};
use super::{Got, Machine};
use crate::builtin::Builtin as B;
use crate::c;
use crate::decimal::{self, Dec, Fail, MAX_SCALE};
use crate::number::{self, EXACT, float_text};
use crate::value::Value;
use crate::words;

/// a number written in base 16, `0x` or not, up to its first letter that is no digit; None when there is none
fn from_hex(t: &[u8]) -> Option<Value> {
    let from = t.iter().position(|c| !matches!(c, b' ' | 9..=13)).unwrap_or(t.len());
    let mut t = &t[from..];
    let minus = t.first() == Some(&b'-');
    if matches!(t.first(), Some(b'+' | b'-')) {
        t = &t[1..];
    }
    if let [b'0', b'x' | b'X', rest @ ..] = t {
        t = rest;
    }
    let digits = t.iter().map_while(|c| char::from(*c).to_digit(16));
    let mut n = Some(0_u64);
    let mut any = false;
    for d in digits {
        any = true;
        // past 64 bits what comes after is read, and the answer is the largest number
        n = n.and_then(|n| n.checked_mul(16)?.checked_add(u64::from(d)));
    }
    if !any {
        return None;
    }
    let Some(n) = n else { return Some(Value::Num(u64::MAX as f64)) };
    let n = if minus { n.wrapping_neg() } else { n };
    Some(if n <= EXACT as u64 { Value::Int(n as i64) } else { Value::Num(n as f64) })
}

fn digits(t: &[u8]) -> Value {
    vector(t.iter().filter(|c| c.is_ascii_digit()).map(|c| Value::Int(i64::from(c - b'0'))).collect())
}

/// the digits after the point
fn after_point(t: &[u8]) -> Value {
    digits(t.iter().position(|c| *c == b'.').map_or(b"", |p| &t[p + 1..]))
}

fn written(f: f64) -> Vec<u8> {
    let mut t = Vec::new();
    float_text(f.abs(), &mut t);
    t
}

fn power(mut x: i64, mut n: i64) -> Option<i64> {
    let mut r = 1_i64;
    while n > 0 {
        if n & 1 == 1 {
            r = r.checked_mul(x)?;
        }
        if n > 1 {
            x = x.checked_mul(x)?;
        }
        n >>= 1;
    }
    Some(r)
}

/// what a text of digits is read without
fn bare(t: &[u8]) -> &[u8] {
    let blank = |c: &u8| matches!(c, b' ' | b'\t' | b'\r' | b'\n');
    let from = t.iter().position(|c| !blank(c)).unwrap_or(t.len());
    let to = t.iter().rposition(|c| !blank(c)).map_or(from, |p| p + 1);
    &t[from..to]
}

const NOT_WHOLE: &str = "Error (NOT_WHOLE) : this number is not whole -- round it first: Decimal(d, 0)";

impl Machine {
    /// a number the C runtime's mathematics answered: a float in a `.haro` file, whatever its value
    fn real(&self, pc: u32, f: f64) -> Value {
        if self.strict_at(pc) { Value::Num(f) } else { narrow(f) }
    }

    /// how many places are asked for, from 0 to 18
    fn places(&mut self, v: Value) -> Got<u32> {
        match v {
            Value::Int(p) if (0..=i64::from(MAX_SCALE)).contains(&p) => Ok(p as u32),
            _ => self.bad(),
        }
    }

    fn decimal<T>(&mut self, d: Result<T, Fail>) -> Got<T> {
        match d {
            Ok(d) => Ok(d),
            Err(Fail::Zero) => self.fail(R1),
            Err(_) => self.fail(DEC_OVER),
        }
    }

    #[inline(never)]
    pub(super) fn number_builtin(&mut self, pc: u32, b: B, [x, y, z, w]: [Value; 4]) -> Got<Value> {
        let _ = w;
        let f = x.float().unwrap_or(0.0);
        // SAFETY of the C runtime's mathematics, here and below: a function of numbers alone
        let one = |g: unsafe extern "C" fn(f64) -> f64| unsafe { g(f) };
        Ok(match b {
            B::fabs => narrow(f.abs()),
            B::max => narrow(f.max(y.float().unwrap_or(0.0))),
            B::min => narrow(f.min(y.float().unwrap_or(0.0))),
            B::number => match x {
                Value::Str(t) => match number_in(&t.bytes) {
                    Some(f) => narrow(f),
                    None => return self.fail(R41),
                },
                Value::Bool(_) if self.strict_at(pc) => return self.bad(),
                _ if x.float().is_some() => narrow(f),
                _ => return self.bad(),
            },
            B::float1 => match x {
                Value::Str(t) => match number_in(&t.bytes) {
                    Some(f) => Value::Num(f),
                    None => return self.fail(R41),
                },
                _ if x.is_number() => Value::Num(f),
                _ => return self.bad(),
            },
            B::decimal1 => return self.to_decimal(x, None),
            B::decimal2 => {
                let p = self.places(y)?;
                return self.to_decimal(x, Some(p));
            }
            B::integer1 => return self.to_integer(x),
            B::divide3 => {
                let (Some(a), Some(b)) = (x.exact(), y.exact()) else { return self.bad() };
                let p = self.places(z)?;
                self.decimal(decimal::div_round(a, b, p))?.into()
            }
            B::near3 => {
                if !x.is_number() || !y.is_number() || !z.is_number() {
                    return self.bad();
                }
                Value::Int(i64::from((f - y.float().unwrap_or(0.0)).abs() <= z.float().unwrap_or(0.0)))
            }
            B::decimals => {
                if !x.is_number() || !(0.0..=90.0).contains(&f) {
                    return self.fail("Error (R33) : Bad decimals number (correct range >= 0 and <= 90)");
                }
                self.decimals = f as usize;
                Value::text("")
            }
            B::hex => {
                if !x.is_number() {
                    return self.bad();
                }
                Value::text(format!("{:x}", x.whole()))
            }
            B::dec => match x.bytes() {
                None => return self.bad(),
                Some(t) => match from_hex(t) {
                    Some(v) => v,
                    None => return self.fail(E7),
                },
            },
            B::ceil | B::floor => match x.exact() {
                Some(d) if self.strict_at(pc) => Value::Int(if b == B::ceil { decimal::ceil(d) } else { decimal::floor(d) }),
                _ => narrow(if b == B::ceil { f.ceil() } else { f.floor() }),
            },
            B::sqrt => self.real(pc, f.sqrt()),
            B::sin => self.real(pc, one(c::sin)),
            B::cos => self.real(pc, one(c::cos)),
            B::tan => self.real(pc, one(c::tan)),
            B::asin => self.real(pc, one(c::asin)),
            B::acos => self.real(pc, one(c::acos)),
            B::atan => self.real(pc, one(c::atan)),
            B::sinh => self.real(pc, one(c::sinh)),
            B::cosh => self.real(pc, one(c::cosh)),
            B::tanh => self.real(pc, one(c::tanh)),
            B::log => self.real(pc, one(c::log)),
            B::log10 => self.real(pc, one(c::log10)),
            B::exp => self.real(pc, one(c::exp)),
            B::atan2 => self.real(pc, unsafe { c::atan2(f, y.float().unwrap_or(0.0)) }),
            B::pow => match (x, y) {
                (Value::Int(a), Value::Int(n @ 0..)) if self.strict_at(pc) => match power(a, n) {
                    Some(r) => Value::Int(r),
                    None => return self.fail(words!["Error (INTEGER_OVERFLOW) : Pow(", a, ", ", n, ") leaves 64 bits"]),
                },
                _ => self.real(pc, unsafe { c::pow(f, y.float().unwrap_or(0.0)) }),
            },
            B::random0 => Value::Int(random()),
            B::random => {
                let r = random();
                if !x.is_number() {
                    return self.bad();
                }
                if !(-2_147_483_648.0..=2_147_483_647.0).contains(&f) {
                    return self.fail(BADRANGE);
                }
                Value::Int(match f {
                    f if f > 0.0 => r % (f as i64 + 1),
                    f if f < 0.0 => -(r % (-f as i64 + 1)),
                    _ => 0,
                })
            }
            B::srandom => {
                if !x.is_number() {
                    return self.bad();
                }
                if !(0.0..=4_294_967_295.0).contains(&f) {
                    return self.fail(BADRANGE);
                }
                // SAFETY: it asks nothing of its caller
                unsafe { c::srand(f as u32) };
                Value::text("")
            }
            B::int2bytes | B::float2bytes | B::double2bytes => {
                if !x.is_number() {
                    return self.bad();
                }
                match b {
                    B::int2bytes if !(-2_147_483_648.0..=2_147_483_647.0).contains(&f) => return self.fail(BADRANGE),
                    B::int2bytes => Value::text((f as i32).to_le_bytes()),
                    B::float2bytes => Value::text((f as f32).to_le_bytes()),
                    _ => Value::text(f.to_le_bytes()),
                }
            }
            B::bytes2int | B::bytes2float | B::bytes2double => {
                let t = x.bytes().unwrap_or_default();
                match (b, <[u8; 4]>::try_from(t), <[u8; 8]>::try_from(t)) {
                    (B::bytes2int, Ok(t), _) => Value::Int(i64::from(i32::from_le_bytes(t))),
                    (B::bytes2float, Ok(t), _) => narrow(f64::from(f32::from_le_bytes(t))),
                    (B::bytes2double, _, Ok(t)) => narrow(f64::from_le_bytes(t)),
                    _ => return self.bad(),
                }
            }
            B::unsigned2 => return self.unsigned(&[x, y]),
            B::unsigned3 => return self.unsigned(&[x, y, z]),
            _ => return self.exact_builtin(b, [x, y, z]),
        })
    }

    fn to_decimal(&mut self, x: Value, places: Option<u32>) -> Got<Value> {
        let d = match (x, places) {
            (Value::Num(_), None) => {
                return self.fail("Error (DECIMAL_INEXACT) : a float has no exact decimal -- say how many places: Decimal(f, iPlaces)");
            }
            (Value::Num(f), Some(p)) => self.decimal(decimal::from_f64(f, p))?,
            (Value::Str(t), _) => match self.decimal(decimal::parse(bare(&t.bytes)))? {
                Some(d) => d,
                None => return self.fail(R41),
            },
            _ => match x.exact() {
                Some(d) => d,
                None => return self.bad(),
            },
        };
        let d = if let Some(p) = places { self.decimal(decimal::round(d, p))? } else { d };
        Ok(d.into())
    }

    fn to_integer(&mut self, x: Value) -> Got<Value> {
        let whole = match x {
            Value::Int(i) => Some(i),
            Value::Dec { s, c } => decimal::whole(Dec { c, s }),
            Value::Num(f) => (f == f.trunc() && f.abs() <= 9.0e18).then_some(f as i64),
            Value::Str(t) => match crate::compile::konst::int(bare(&t.bytes)) {
                None => return self.fail(R41),
                i => i,
            },
            _ => return self.bad(),
        };
        whole.map(Value::Int).map_or_else(|| self.fail(NOT_WHOLE), Ok)
    }

    /// those of D78, which never round unasked
    fn exact_builtin(&mut self, b: B, [x, y, z]: [Value; 3]) -> Got<Value> {
        if b == B::text1 {
            if let Some(name) = x.bytes().filter(|_| x.is_choice()) {
                return Ok(Value::text(name));
            }
            let end = " -- String(x) makes a text, Text(x, iPlaces) a number with its places";
            let said = "Error (TYPE_MISMATCH) : Text of one value is the name of a choice's value, and is given ";
            return self.fail(words![said, type_article(x), end]);
        }
        if b == B::fromhex1 {
            return match x.bytes().and_then(from_hex) {
                None => self.bad(),
                Some(Value::Int(i)) => Ok(Value::Int(i)),
                Some(_) => self.fail(INT_OVER),
            };
        }
        if !x.is_number() {
            return self.bad();
        }
        let whole = |m: &mut Machine, i: Option<i64>| i.map(Value::Int).map_or_else(|| m.fail(INT_OVER), Ok);
        Ok(match (b, x) {
            (B::text2 | B::round2, _) => {
                let p = self.places(y)?;
                if b == B::round2 && matches!(x, Value::Int(_)) {
                    return Ok(x);
                }
                let d = match x {
                    Value::Num(f) => {
                        let mut t = Vec::new();
                        if f.is_finite() {
                            number::places(f, p as usize, 400, &mut t);
                        }
                        match decimal::parse(&t) {
                            Ok(Some(d)) => d,
                            _ => return self.fail(DEC_OVER),
                        }
                    }
                    _ => self.decimal(decimal::round(x.exact().unwrap_or(Dec { c: 0, s: 0 }), p))?,
                };
                match (b, x) {
                    (B::text2, _) => Value::text(decimal::text(d)),
                    (_, Value::Num(_)) => Value::Num(decimal::to_f64(d)),
                    _ => d.into(),
                }
            }
            (B::round1 | B::integerpart1, Value::Int(_)) => x,
            (B::round1, Value::Dec { s, c }) => Value::Int(self.decimal(decimal::round(Dec { c, s }, 0))?.c),
            (B::round1, _) => return whole(self, number::round_even(x.float().unwrap_or(0.0))),
            (B::integerpart1, Value::Dec { s, c }) => Value::Int(c / 10_i64.pow(s)),
            (B::integerpart1, _) => return whole(self, number::whole_i64(x.float().unwrap_or(0.0).trunc())),
            (B::decimalpart1, Value::Dec { s, c }) => Value::Dec { s, c: c % 10_i64.pow(s) },
            (B::decimalpart1, Value::Num(f)) => Value::Num(f - f.trunc()),
            (B::decimalpart1, _) => Value::Int(0),
            (B::decimals1h, Value::Dec { s, c }) => after_point(decimal::text(Dec { c, s }).as_bytes()),
            (B::decimals1h, Value::Num(f)) => after_point(&written(f)),
            (B::decimals1h, _) => digits(b""),
            (B::digits1, Value::Num(f)) => digits(&written(f)),
            (B::digits1, _) => digits(&self.num_text(x)),
            (B::abs1, Value::Int(i)) => return whole(self, i.checked_abs()),
            (B::abs1, Value::Dec { s, c }) => match c.checked_abs() {
                Some(c) => Value::Dec { s, c },
                None => return self.fail(DEC_OVER),
            },
            (B::abs1, _) => Value::Num(x.float().unwrap_or(0.0).abs()),
            (B::sign1, Value::Int(c) | Value::Dec { c, .. }) => Value::Int(c.signum()),
            (B::sign1, _) => {
                let f = x.float().unwrap_or(0.0);
                Value::Int(i64::from(f > 0.0) - i64::from(f < 0.0))
            }
            (B::clamp3, _) => {
                if !y.is_number() || !z.is_number() {
                    return self.bad();
                }
                let floats = [x, y, z].iter().filter(|v| matches!(v, Value::Num(_))).count();
                if !matches!(floats, 0 | 3) {
                    return self.fail("Error (NUMBER_MIX) : Clamp -- a float and another number do not mix; convert one: Float(x)");
                }
                if order(y, z).is_gt() {
                    return self.bad();
                }
                if order(x, y).is_lt() {
                    y
                } else if order(x, z).is_gt() {
                    z
                } else {
                    x
                }
            }
            _ => return self.bad(),
        })
    }

    /// `Unsigned(a, b, op)`: numbers of 64 bits with no sign. The operator is given first or last.
    fn unsigned(&mut self, given: &[Value]) -> Got<Value> {
        let mut n = vec![];
        let mut op = vec![];
        for v in given {
            match v {
                Value::Str(t) => op.push(t.bytes.clone()),
                v if v.is_number() => {
                    let f = v.float().unwrap_or(0.0);
                    if !(0.0..=18_446_744_073_709_551_615.0).contains(&f) {
                        return self.fail(BADRANGE);
                    }
                    n.push(f.min(18_446_744_073_709_549_568.0) as u64);
                }
                _ => return self.bad(),
            }
        }
        let outer = given[0].bytes().is_some() || given[given.len() - 1].bytes().is_some();
        let ([op], true) = (&op[..], outer) else { return self.bad() };
        let r = match (&op[..], &n[..]) {
            (b"~", [a, ..]) => !a,
            (b">>" | b"<<", [_, 64..=u64::MAX]) => return self.fail(R51),
            (b"/", [_, 0]) => return self.fail(R1),
            (op, [a, b]) => match op {
                b">>" => a >> b,
                b"<<" => a << b,
                b"+" => a.wrapping_add(*b),
                b"-" => a.wrapping_sub(*b),
                b"*" => a.wrapping_mul(*b),
                b"/" => a / b,
                b"^" => a ^ b,
                b"&" => a & b,
                b"|" => a | b,
                b"<" => u64::from(a < b),
                b">" => u64::from(a > b),
                b"<=" => u64::from(a <= b),
                b">=" => u64::from(a >= b),
                b"=" => u64::from(a == b),
                b"!=" => u64::from(a != b),
                _ => return self.bad(),
            },
            _ => return self.bad(),
        };
        Ok(narrow(r as f64))
    }
}

fn random() -> i64 {
    // SAFETY: it asks nothing of its caller
    i64::from(unsafe { c::rand() })
}
