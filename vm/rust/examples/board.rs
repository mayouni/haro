//! The first program of an emulated Raspberry Pi 4 (spike/rust/u6/away.py): it reads many small tasks from one file, runs each with haro as the
//! comparisons on Windows do, and writes every answer, raw, on the board's card. It judges nothing. One start of the board answers thousands.
use std::collections::BTreeMap;
use std::fs::{self, File};
use std::io::{Read, Write};
use std::os::unix::fs::{MetadataExt, PermissionsExt};
use std::os::unix::process::ExitStatusExt;
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::sync::Mutex;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::time::{Duration, Instant, SystemTime};

unsafe extern "C" {
    fn mount(what: *const u8, at: *const u8, kind: *const u8, flags: u64, data: *const u8) -> i32;
}

/// what is read, in order: a number is four bytes, a text its length and its bytes
struct Given<'a>(&'a [u8]);

impl<'a> Given<'a> {
    fn n(&mut self) -> usize {
        let (n, rest) = self.0.split_first_chunk::<4>().expect("a number");
        self.0 = rest;
        u32::from_le_bytes(*n) as usize
    }
    fn bytes(&mut self) -> &'a [u8] {
        let n = self.n();
        let (b, rest) = self.0.split_at(n);
        self.0 = rest;
        b
    }
    fn text(&mut self) -> &'a str {
        std::str::from_utf8(self.bytes()).expect("a text")
    }
    fn many<T>(&mut self, mut one: impl FnMut(&mut Self) -> T) -> Vec<T> {
        (0..self.n()).map(|_| one(self)).collect()
    }
}

fn put(out: &mut Vec<u8>, b: &[u8]) {
    out.extend((b.len() as u32).to_le_bytes());
    out.extend(b);
}

/// the program's three doors, and how it ended: 999 when it had to be stopped
fn run(exe: &Path, args: &[&str], cwd: &Path, env: &[(&str, &str)], stdin: &[u8], limit: Duration) -> (Vec<u8>, Vec<u8>, i32) {
    let mut c = Command::new(exe);
    c.args(args).current_dir(cwd).env_clear().envs(env.iter().copied());
    let mut c = match c.stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped()).spawn() {
        Ok(c) => c,
        Err(e) => return (vec![], format!("not started: {e}").into_bytes(), 998),
    };
    let (mut i, mut o, mut e) = (c.stdin.take().unwrap(), c.stdout.take().unwrap(), c.stderr.take().unwrap());
    std::thread::scope(|s| {
        s.spawn(move || drop(i.write_all(stdin)));
        let out = s.spawn(move || {
            let mut b = vec![];
            let _ = o.read_to_end(&mut b);
            b
        });
        let err = s.spawn(move || {
            let mut b = vec![];
            let _ = e.read_to_end(&mut b);
            b
        });
        let began = Instant::now();
        let code = loop {
            match c.try_wait() {
                Ok(Some(st)) => break st.code().unwrap_or_else(|| -st.signal().unwrap_or(0)),
                _ if began.elapsed() > limit => {
                    let _ = c.kill();
                    let _ = c.wait();
                    break 999;
                }
                _ => std::thread::sleep(Duration::from_millis(3)),
            }
        };
        (out.join().unwrap(), err.join().unwrap(), code)
    })
}

type Seen = BTreeMap<String, (u64, i64, i64)>;

fn snapshot(at: &Path, under: &str, out: &mut Seen) {
    for f in fs::read_dir(at).into_iter().flatten().flatten() {
        let name = format!("{under}{}", f.file_name().to_string_lossy());
        match fs::symlink_metadata(f.path()) {
            Ok(m) if m.is_dir() => snapshot(&f.path(), &format!("{name}/"), out),
            Ok(m) => drop(out.insert(name, (m.len(), m.mtime(), m.mtime_nsec()))),
            _ => {}
        }
    }
}

fn names(at: &Path) -> Vec<String> {
    let mut v: Vec<String> = fs::read_dir(at).into_iter().flatten().flatten().map(|f| f.file_name().to_string_lossy().into_owned()).collect();
    v.sort();
    v
}

/// one task: its folder is made, its steps are taken, and what it wrote is read
fn task(g: &mut Given, blobs: &[&[u8]], haro: &Path) -> Vec<u8> {
    let d = PathBuf::from("/at").join(g.text());
    let limit = Duration::from_millis(g.n() as u64);
    let files = g.many(|g| (g.text(), blobs[g.n()]));
    let env = g.many(|g| (g.text(), g.text()));
    let _ = fs::create_dir_all(&d);
    let write = |to: PathBuf, b: &[u8]| {
        let _ = fs::create_dir_all(to.parent().unwrap());
        fs::write(&to, b).unwrap_or_else(|e| println!("{}: {e}", to.display()));
    };
    for (name, b) in files {
        write(d.join(name), b);
    }
    let mut before = Seen::new();
    snapshot(&d, "", &mut before);
    let images = d.join(".kept/images");
    let (mut exe, mut out, mut stopped) = (haro.to_path_buf(), vec![], false);
    let mut said = 0u32;
    for _ in 0..g.n() {
        match g.text() {
            "run" => {
                let args = g.many(|g| g.text());
                let cwd = d.join(g.text());
                let more = g.many(|g| (g.text(), g.text()));
                let stdin = g.bytes();
                if stopped {
                    continue;
                }
                let _ = fs::create_dir_all(&cwd);
                let all: Vec<_> = env.iter().chain(&more).copied().collect();
                let (o, e, code) = run(&exe, &args, &cwd, &all, stdin, limit);
                put(&mut out, &o);
                put(&mut out, &e);
                out.extend(code.to_le_bytes());
                stopped = code == 999;
                said += 1;
            }
            "write" => write(d.join(g.text()), g.bytes()),
            "gone" => drop(fs::remove_file(d.join(g.text()))),
            "damage" => {
                let (ending, how, at, text) = (g.text(), g.text(), g.n(), g.bytes());
                for n in names(&images).iter().filter(|n| n.ends_with(ending)) {
                    let mut b = fs::read(images.join(n)).unwrap_or_default();
                    match how {
                        "half" => b.truncate(b.len() / 2),
                        "empty" => b.clear(),
                        "text" => {
                            let i = b.windows(text.len()).position(|w| w == text).expect("the text to damage");
                            b[i] ^= 1;
                        }
                        _ => b[at] ^= 1,
                    }
                    write(images.join(n), &b);
                }
            }
            "put" => {
                let (name, size, hours) = (g.text(), g.n(), g.n());
                write(images.join(name), &vec![0; size]);
                let when = SystemTime::now() - Duration::from_secs(3600 * hours as u64);
                let _ = File::options().write(true).open(images.join(name)).and_then(|f| f.set_modified(when));
            }
            "another" => {
                let own = d.join(".kept/haro.exe");
                let mut b = fs::read(if own.exists() { &own } else { &exe }).unwrap_or_default();
                b.push(b'.');
                write(own.clone(), &b);
                let _ = fs::set_permissions(&own, fs::Permissions::from_mode(0o755));
                exe = own;
            }
            what @ ("courts" | "count") => {
                let at = if what == "count" { images.clone() } else { d.join(".kept/forged") };
                if !stopped {
                    put(&mut out, names(&at).join("\n").as_bytes());
                    put(&mut out, what.as_bytes());
                    out.extend(0i32.to_le_bytes());
                    said += 1;
                }
            }
            other => panic!("no step is named {other}"),
        }
    }
    let mut after = Seen::new();
    snapshot(&d, "", &mut after);
    let mut all = said.to_le_bytes().to_vec();
    all.append(&mut out);
    for (n, was) in &before {
        if !after.contains_key(n) {
            put(&mut all, n.as_bytes());
            all.push(0);
            put(&mut all, b"");
        } else if after[n] == *was {
            after.remove(n);
        }
    }
    for (n, (size, ..)) in after {
        let (how, b) = if size < 1 << 20 { (1, fs::read(d.join(&n)).unwrap_or_default()) } else { (2, size.to_string().into_bytes()) };
        put(&mut all, n.as_bytes());
        all.push(how);
        put(&mut all, &b);
    }
    let _ = fs::remove_dir_all(&d);
    all
}

fn main() {
    for (kind, at) in [(c"proc", c"/proc"), (c"devtmpfs", c"/dev"), (c"sysfs", c"/sys")] {
        unsafe { mount(kind.as_ptr().cast(), at.as_ptr().cast(), kind.as_ptr().cast(), 0, std::ptr::null()) };
    }
    let given = fs::read("/tasks").expect("the tasks");
    let mut g = Given(&given);
    let blobs = g.many(|g| g.bytes());
    let tasks = g.many(|g| g.bytes());
    let began = Instant::now();
    let (next, said) = (AtomicUsize::new(0), Mutex::new(vec![vec![]; tasks.len()]));
    std::thread::scope(|s| {
        for _ in 0..4 {
            s.spawn(|| {
                loop {
                    let i = next.fetch_add(1, Ordering::Relaxed);
                    let Some(t) = tasks.get(i) else { break };
                    let at = Instant::now();
                    let a = task(&mut Given(t), &blobs, Path::new("/haro"));
                    if at.elapsed().as_secs() >= 10 {
                        println!("BOARD: {} s, {}", at.elapsed().as_secs(), Given(t).text());
                    }
                    said.lock().unwrap()[i] = a;
                }
            });
        }
    });
    let mut out = vec![];
    for a in said.into_inner().unwrap() {
        put(&mut out, &a);
    }
    let card = (0..200).find_map(|_| {
        std::thread::sleep(Duration::from_millis(50));
        File::options().write(true).open("/dev/mmcblk0").or_else(|_| File::options().write(true).open("/dev/mmcblk1")).ok()
    });
    let mut card = card.expect("the card");
    let mut whole = (out.len() as u64).to_le_bytes().to_vec();
    whole.append(&mut out);
    whole.resize(whole.len().next_multiple_of(4096), 0);
    card.write_all(&whole).and_then(|()| card.sync_all()).expect("the card is written");
    println!("BOARD: every task is answered, {} s", began.elapsed().as_secs());
}
