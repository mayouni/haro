//! A page served to one reader on this machine: `Web_Serve`, `Web_Wait`, `Web_Bye`, `Web_Done`.
use super::words::vector;
use super::{Got, Machine};
use crate::builtin::Builtin as B;
use crate::page::{self, Wait};
use crate::plant::planted;
use crate::value::{Outside, Value};
use std::io::{Read, Write};
use std::net::{Ipv4Addr, TcpListener, TcpStream};

/// what a request may hold, and what a form may
const ROOM: usize = 256 << 10;
const FIELDS: usize = 512;

fn respond(s: &mut TcpStream, page: &[u8]) {
    let head = "HTTP/1.1 200 OK\r\nContent-Type: text/html; charset=utf-8\r\nContent-Length: ";
    let _ = write!(s, "{head}{}\r\nConnection: close\r\n\r\n", page.len()).and_then(|()| s.write_all(page));
}

fn length(head: &[u8]) -> usize {
    let lines = head.split(|c| *c == b'\n').map(|l| l.strip_suffix(b"\r").unwrap_or(l));
    let value = lines.filter_map(|l| l.split_at_checked(15)).find(|(name, _)| name.eq_ignore_ascii_case(b"content-length:"));
    value.and_then(|(_, v)| std::str::from_utf8(v).ok()?.trim_matches(' ').parse().ok()).unwrap_or(0)
}

/// a field of a form as it was typed
fn unescaped(t: &[u8]) -> Vec<u8> {
    let digit = |c: Option<&u8>| char::from(*c?).to_digit(16).map(|d| d as u8);
    let mut out = Vec::with_capacity(t.len());
    let mut i = 0;
    while i < t.len() {
        match (t[i], digit(t.get(i + 1)), digit(t.get(i + 2))) {
            (b'+', ..) => out.push(b' '),
            (b'%', Some(h), Some(l)) => {
                out.push(h * 16 + l);
                i += 2;
            }
            (c, ..) => out.push(c),
        }
        i += 1;
    }
    out
}

/// the fields of a form, in the order the browser sent them
fn fields(form: &[u8]) -> Vec<Value> {
    let pair = |f: &[u8]| {
        let eq = f.iter().position(|c| *c == b'=').unwrap_or(f.len());
        vector(vec![Value::came(unescaped(&f[..eq]), Outside::Web), Value::came(unescaped(f.get(eq + 1..).unwrap_or_default()), Outside::Web)])
    };
    form.split(|c| *c == b'&').filter(|f| !f.is_empty()).take(FIELDS).map(pair).collect()
}

/// the fields of the form a reader sent; None for a request that holds none, which is answered with the page
fn form(s: &mut TcpStream, page: &[u8]) -> Option<Vec<Value>> {
    let mut got = vec![0; ROOM];
    let mut n = s.read(&mut got).ok().filter(|n| *n > 0)?;
    let head = got[..n].windows(4).position(|w| w == b"\r\n\r\n").filter(|_| got.starts_with(b"POST"));
    let Some(head) = head else {
        respond(s, page);
        return None;
    };
    let want = length(&got[..head]);
    while n - (head + 4) < want && n < ROOM {
        match s.read(&mut got[n..]) {
            Ok(more) if more > 0 => n += more,
            _ => break,
        }
    }
    let _ = s.write_all(b"HTTP/1.1 303 See Other\r\nLocation: /\r\nContent-Length: 0\r\nConnection: close\r\n\r\n");
    Some(fields(&got[head + 4..n]))
}

impl Machine {
    /// the same four, in a web page: the page itself shows what the program shows (page.rs)
    fn in_page(&mut self, b: B, x: Value) -> Got<Value> {
        let shown = x.bytes();
        match (b, shown) {
            (B::web_serve, _) => return Ok(Value::Int(1)),
            (B::web_done, _) => {}
            (_, None) => return self.bad(),
            (B::web_bye, Some(t)) => page::show(t),
            (_, Some(t)) => {
                if page::form_here() {
                    return Ok(vector(page::form().map_or_else(Vec::new, |f| fields(&f))));
                }
                if self.evals.is_empty() && !planted("unshown") {
                    page::show(t);
                }
                return self.wait(Wait::Page);
            }
        }
        Ok(Value::Int(0))
    }

    pub(super) fn web_builtin(&mut self, b: B, x: Value) -> Got<Value> {
        if page::held() {
            return self.in_page(b, x);
        }
        if b == B::web_serve {
            let port = x.whole().clamp(0, 65535) as u16;
            if self.served.is_none() {
                self.served = TcpListener::bind((Ipv4Addr::LOCALHOST, port)).ok();
            }
            return Ok(Value::Int(i64::from(self.served.is_some())));
        }
        if b == B::web_done {
            self.served = None;
            return Ok(Value::Int(0));
        }
        let Some(page) = x.bytes() else { return self.bad() };
        if b == B::web_bye {
            if let Some(Ok((mut s, _))) = self.served.take().map(|l| l.accept()) {
                let _ = s.read(&mut [0; 8192]);
                respond(&mut s, page);
            }
            return Ok(Value::Int(0));
        }
        let mut fields = None;
        while let (None, Some(l)) = (&fields, &self.served) {
            let Ok((mut s, _)) = l.accept() else { break };
            fields = form(&mut s, page);
        }
        Ok(vector(fields.unwrap_or_default()))
    }
}
