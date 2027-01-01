//! The door of a program that answers requests: one at a time, on this machine alone (`rpp_http_listen`, `rpp_http_next`, `rpp_http_reply`).
use super::words::BADPARAM;
use super::{Got, Machine};
use crate::plant::planted;
use crate::value::{Outside, Value};
use crate::words;
use std::io::{ErrorKind, Read, Write};
use std::net::{Ipv4Addr, TcpListener, TcpStream};
use std::time::Duration;

/// the most a request may hold
const MOST: usize = 64 << 20;
/// how long a request that has begun may stay silent
const SILENT: Duration = Duration::from_secs(10);

#[derive(Default)]
pub(super) struct Request {
    head: Vec<u8>,
    pub method: Vec<u8>,
    pub path: Vec<u8>,
    pub query: Vec<u8>,
    pub body: Vec<u8>,
}

#[derive(Default)]
pub(super) struct Server {
    listener: Option<TcpListener>,
    asked: Option<(TcpStream, Request)>,
}

/// whether someone calls within `ms`
fn called(l: &TcpListener, ms: i32) -> bool {
    #[cfg(windows)]
    {
        use std::os::windows::io::AsRawSocket;

        #[repr(C)]
        struct Poll {
            of: usize,
            events: i16,
            came: i16,
        }
        #[link(name = "ws2_32")]
        unsafe extern "system" {
            fn WSAPoll(p: *mut Poll, n: u32, ms: i32) -> i32;
        }
        let mut p = Poll { of: l.as_raw_socket() as usize, events: 0x0300, came: 0 };
        // SAFETY: one record, of a socket that is open
        unsafe { WSAPoll(&raw mut p, 1, ms) > 0 }
    }
    #[cfg(not(windows))]
    {
        use std::os::fd::AsRawFd;

        #[repr(C)]
        struct Poll {
            of: i32,
            events: i16,
            came: i16,
        }
        #[cfg(target_os = "macos")]
        type Count = u32;
        #[cfg(not(target_os = "macos"))]
        type Count = std::ffi::c_ulong;
        unsafe extern "C" {
            fn poll(p: *mut Poll, n: Count, ms: i32) -> i32;
        }
        let mut p = Poll { of: l.as_raw_fd(), events: 1, came: 0 };
        // SAFETY: as above
        unsafe { poll(&raw mut p, 1, ms) > 0 }
    }
}

fn blank(t: &[u8]) -> &[u8] {
    let from = t.iter().position(|c| !matches!(c, b' ' | b'\t')).unwrap_or(t.len());
    let to = t.iter().rposition(|c| !matches!(c, b' ' | b'\t')).map_or(from, |p| p + 1);
    &t[from..to]
}

fn header<'a>(head: &'a [u8], name: &[u8]) -> Option<&'a [u8]> {
    head.split(|c| *c == b'\n').skip(1).find_map(|l| {
        let l = l.strip_suffix(b"\r").unwrap_or(l);
        let colon = l.iter().position(|c| *c == b':')?;
        blank(&l[..colon]).eq_ignore_ascii_case(name).then(|| blank(&l[colon + 1..]))
    })
}

enum Bad {
    /// it said nothing, or not enough
    Gone,
    TooLarge,
}

fn read(s: &mut TcpStream) -> Result<Request, Bad> {
    let mut all = Vec::new();
    let mut part = [0; 16384];
    let mut more = |all: &mut Vec<u8>| match s.read(&mut part) {
        Ok(n) => {
            all.extend_from_slice(&part[..n]);
            Ok(n)
        }
        Err(_) => Err(Bad::Gone),
    };
    let head = loop {
        if more(&mut all)? == 0 {
            return Err(Bad::Gone);
        }
        if let Some(p) = all.windows(4).position(|w| w == b"\r\n\r\n") {
            break p;
        }
        if all.len() > MOST {
            return Err(Bad::TooLarge);
        }
    };
    let want = header(&all[..head], b"content-length").and_then(|v| std::str::from_utf8(v).ok()?.parse().ok()).unwrap_or(0);
    if want > MOST {
        return Err(Bad::TooLarge);
    }
    while all.len() - (head + 4) < want {
        if more(&mut all)? == 0 {
            break;
        }
    }
    let line = all[..head].split(|c| *c == b'\r').next().unwrap_or_default();
    let mut said = line.split(|c| *c == b' ');
    let method = said.next().unwrap_or_default().to_vec();
    let target = said.next().unwrap_or(b"/");
    let (path, query) = target.iter().position(|c| *c == b'?').map_or((target, &b""[..]), |q| (&target[..q], &target[q + 1..]));
    if method.is_empty() {
        return Err(Bad::Gone);
    }
    let body = all[head + 4..].iter().copied().take(want).collect();
    Ok(Request { method, path: path.to_vec(), query: query.to_vec(), body, head: all[..head].to_vec() })
}

fn reason(status: u16) -> &'static str {
    match status {
        200 => "OK",
        201 => "Created",
        202 => "Accepted",
        204 => "No Content",
        400 => "Bad Request",
        404 => "Not Found",
        405 => "Method Not Allowed",
        409 => "Conflict",
        413 => "Payload Too Large",
        422 => "Unprocessable Content",
        500 => "Internal Server Error",
        503 => "Service Unavailable",
        _ => "Status",
    }
}

fn empty(s: &mut TcpStream, status: u16) {
    let _ = write!(s, "HTTP/1.1 {status} {}\r\nContent-Length: 0\r\nConnection: close\r\n\r\n", reason(status));
}

impl Machine {
    /// a call that is no call: the report names the function
    fn failed(&mut self, name: &str) -> Got<Value> {
        self.fail(words!["Error: native call failed: ", name])
    }

    pub(super) fn http_listen(&mut self, v: &[Value]) -> Got<Value> {
        let port = if let [x] = v { x.float() } else { None };
        let Some(port) = port.filter(|p| (1.0..=65535.0).contains(p)) else { return self.failed("rpp_http_listen") };
        if self.server.listener.is_none() {
            self.server.listener = TcpListener::bind((Ipv4Addr::LOCALHOST, port as u16)).ok();
        }
        Ok(Value::Int(i64::from(self.server.listener.is_some())))
    }

    /// 1 when a request came, 0 when nobody listens, -1 when nobody called in time
    pub(super) fn http_next(&mut self, v: &[Value]) -> Got<Value> {
        let wait = match v {
            [] => None,
            [x] if x.float().is_some() => x.float().map(|w| w.clamp(0.0, 86_400_000.0) as i32),
            _ => return self.failed("rpp_http_next"),
        };
        if let Some((mut s, _)) = self.server.asked.take() {
            // a request that was not answered
            empty(&mut s, 500);
        }
        let Some(l) = &self.server.listener else { return Ok(Value::Int(0)) };
        loop {
            if wait.is_some_and(|ms| !called(l, ms)) {
                return Ok(Value::Int(-1));
            }
            let mut s = match l.accept() {
                Ok((s, _)) => s,
                Err(e) if matches!(e.kind(), ErrorKind::ConnectionAborted | ErrorKind::ConnectionReset | ErrorKind::WouldBlock) => continue,
                Err(_) => return Ok(Value::Int(0)),
            };
            let _ = s.set_read_timeout(Some(SILENT));
            match read(&mut s) {
                Ok(r) => {
                    self.server.asked = Some((s, r));
                    return Ok(Value::Int(1));
                }
                Err(Bad::TooLarge) => empty(&mut s, 413),
                Err(Bad::Gone) => {}
            }
        }
    }

    /// a part of the request that waits for its answer
    pub(super) fn http_part(&self, part: fn(&Request) -> &Vec<u8>) -> Value {
        Value::came(self.server.asked.as_ref().map_or(&b""[..], |(_, r)| part(r)), Outside::Web)
    }

    pub(super) fn http_header(&mut self, v: &[Value]) -> Got<Value> {
        let [Value::Str(name)] = v else { return self.failed("rpp_http_header") };
        let found = self.server.asked.as_ref().and_then(|(_, r)| header(&r.head, &name.bytes));
        Ok(Value::came(found.unwrap_or_default(), Outside::Web))
    }

    pub(super) fn http_reply(&mut self, v: &[Value]) -> Got<Value> {
        let (status, kind, text) = match v {
            [status, Value::Str(kind), Value::Str(text)] if status.float().is_some() => (status.float().unwrap_or(0.0), &kind.bytes, &text.bytes),
            _ => return self.failed("rpp_http_reply"),
        };
        if self.server.asked.is_none() {
            return Ok(Value::Int(0));
        }
        let why = if kind.len() > 200 {
            Some("is longer than 200 bytes")
        } else if kind.iter().any(|c| matches!(c, b'\r' | b'\n')) && !planted("header") {
            Some("holds a line break (CR or LF), which would end the header and begin another")
        } else {
            None
        };
        if let Some(why) = why {
            let end = " -- give the type alone, such as \"text/plain; charset=utf-8\"; the reply is not sent";
            return self.fail(words!["Error (HEADER_VALUE) : a reply's type ", why, end]);
        }
        let Some((mut s, _)) = self.server.asked.take() else { return self.fail(BADPARAM) };
        let status = if (100.0..=999.0).contains(&status) { status as u16 } else { 500 };
        let first = words!["HTTP/1.1 ", u32::from(status), " ", reason(status), "\r\nContent-Type: ", kind, "\r\nContent-Length: ", text.len()];
        let sent = s.write_all(&words![first, "\r\nConnection: close\r\n\r\n", text]);
        Ok(Value::Int(i64::from(sent.is_ok())))
    }
}
