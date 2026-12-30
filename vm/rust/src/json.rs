//! JSON as a program answers it: a court's verdict, and what an assistant's hook is given.

#[derive(Debug, PartialEq)]
pub enum Json {
    Null,
    Bool(bool),
    /// a number, as it is written
    Number(String),
    Text(String),
    List(Vec<Json>),
    Object(Vec<(String, Json)>),
}

impl Json {
    /// A whole text; None when it is no JSON.
    pub fn read(text: &[u8]) -> Option<Json> {
        let mut r = Reader { left: std::str::from_utf8(text).ok()? };
        let v = r.value(0)?;
        r.blanks();
        r.left.is_empty().then_some(v)
    }

    /// what an object holds under a name
    pub fn get(&self, name: &str) -> Option<&Json> {
        match self {
            Json::Object(all) => all.iter().find(|x| x.0 == name).map(|x| &x.1),
            _ => None,
        }
    }

    pub fn text(&self) -> Option<&str> {
        if let Json::Text(t) = self { Some(t) } else { None }
    }
}

/// how deep a list may stand in others
const DEEPEST: usize = 512;

struct Reader<'t> {
    left: &'t str,
}

impl Reader<'_> {
    fn blanks(&mut self) {
        self.left = self.left.trim_start_matches([' ', '\t', '\r', '\n']);
    }

    /// whether `t` is next; it is passed
    fn next(&mut self, t: &str) -> bool {
        self.blanks();
        let rest = self.left.strip_prefix(t);
        self.left = rest.unwrap_or(self.left);
        rest.is_some()
    }

    fn value(&mut self, deep: usize) -> Option<Json> {
        if deep > DEEPEST {
            return None;
        }
        for (word, v) in [("null", Json::Null), ("true", Json::Bool(true)), ("false", Json::Bool(false))] {
            if self.next(word) {
                return Some(v);
            }
        }
        if self.next("\"") {
            return self.text().map(Json::Text);
        }
        if self.next("[") {
            let mut all = vec![];
            while !self.next("]") {
                if !all.is_empty() && !self.next(",") {
                    return None;
                }
                all.push(self.value(deep + 1)?);
            }
            return Some(Json::List(all));
        }
        if self.next("{") {
            let mut all = vec![];
            while !self.next("}") {
                if !all.is_empty() && !self.next(",") || !self.next("\"") {
                    return None;
                }
                let name = self.text()?;
                if !self.next(":") || all.iter().any(|x: &(String, Json)| x.0 == name) {
                    return None;
                }
                all.push((name, self.value(deep + 1)?));
            }
            return Some(Json::Object(all));
        }
        let n = self.left.find(|c: char| !c.is_ascii_alphanumeric() && !matches!(c, '+' | '-' | '.')).unwrap_or(self.left.len());
        let (number, left) = self.left.split_at(n);
        // JSON's numbers are fewer than Rust's: a digit begins and ends each part, and no 0 stands before another digit
        let whole = number.strip_prefix('-').unwrap_or(number);
        let parts = |c: char| matches!(c, '.' | 'e' | 'E');
        let digits = whole.split(parts).enumerate().all(|(i, p)| p.trim_start_matches(if i > 0 { &['+', '-'][..] } else { &[] }).starts_with(|c: char| c.is_ascii_digit()));
        let zero = whole.len() > 1 && whole.starts_with('0') && whole.as_bytes()[1].is_ascii_digit();
        number.parse::<f64>().ok().filter(|_| digits && !zero)?;
        self.left = left;
        Some(Json::Number(number.into()))
    }

    /// what is left of a text, after its first quote
    fn text(&mut self) -> Option<String> {
        let mut out = String::new();
        loop {
            let at = self.left.find(['"', '\\']).filter(|&at| !self.left[..at].contains(|c: char| c < ' '))?;
            out.push_str(&self.left[..at]);
            let quote = self.left[at..].starts_with('"');
            self.left = &self.left[at + 1..];
            if quote {
                return Some(out);
            }
            let c = self.left.chars().next()?;
            self.left = &self.left[c.len_utf8()..];
            out.push(match c {
                '"' | '\\' | '/' => c,
                'b' => '\u{8}',
                'f' => '\u{c}',
                'n' => '\n',
                'r' => '\r',
                't' => '\t',
                'u' => {
                    let first = self.unit()?;
                    let pair = (0xD800..0xDC00).contains(&first) && self.left.starts_with("\\u");
                    if pair {
                        self.left = &self.left[2..];
                        let second = self.unit()?.checked_sub(0xDC00).filter(|s| *s < 0x400)?;
                        char::from_u32(0x10000 + ((first - 0xD800) << 10) + second)?
                    } else {
                        char::from_u32(first)?
                    }
                }
                _ => return None,
            });
        }
    }

    /// the four digits after `\u`
    fn unit(&mut self) -> Option<u32> {
        let digits = self.left.get(..4).filter(|d| d.bytes().all(|b| b.is_ascii_hexdigit()))?;
        self.left = &self.left[4..];
        u32::from_str_radix(digits, 16).ok()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn what_is_read() {
        let v = Json::read(br#" {"a": [1, -2.5e3, true, null], "b": "x\n\u00e9\ud83d\ude00\"", "c": {}} "#).unwrap();
        assert_eq!(v.get("a"), Some(&Json::List(vec![Json::Number("1".into()), Json::Number("-2.5e3".into()), Json::Bool(true), Json::Null])));
        assert_eq!(v.get("b").and_then(Json::text), Some("x\né😀\""));
        assert_eq!(v.get("c"), Some(&Json::Object(vec![])));
        for no in [&b""[..], b"{", b"[1 2]", b"[1,]", b"{\"a\" 1}", b"\"\\x\"", b"\"a\nb\"", b"1 1", b"nan", b"\"\\ud83d\"", b"{\"a\":1,}", b"{\"a\":1,\"a\":2}", b"01", b"-01", b"1.", b".5", b"1e", b"+1", b"-"] {
            assert_eq!(Json::read(no), None, "{}", String::from_utf8_lossy(no));
        }
    }
}
