//! A web page as haro's host (v0.100, D128; doc/SPIKE.md "v0.100").
//!
//! haro.wasm runs in a page under a WASI shim, and a page cannot be made to wait: the browser gives a script its turn, and the script
//! must give it back before a person can type or press anything. So where a program waits -- WebWait for a form, give and FGets for
//! a line -- haro says what it waits for, keeps where it stands, and ends its turn (WASI's proc_exit, which the host catches).
//! The host shows the page or takes the line, then calls `haro_resume`, and the program goes on at the instruction that waited.
//!
//! Nothing of the running program is lost by ending the turn. What the VM holds is in its tables, on the heap; what the compiler and
//! the loader hold stands in the frames `_start` left on the stack in memory, and `haro_resume` starts below them (`resume_sp`), so
//! they are read as they were. The one thing that cannot be kept is the instruction loop itself, and it needs nothing kept: it is
//! entered again at the saved place.
//!
//! A program that loads a language's declaration needs the forge run, and a module starts no program. It asks its host: it writes
//! what is to be run and where the answer goes, and ends its turn; the host runs it in a second haro on the same files and starts
//! the program again, which then finds the answer. This happens while the program is compiled, before any of it has run.
//!
//! The host says it is such a host with HARO_PAGE in the environment. Without it nothing here is reached, and haro.wasm behaves as
//! it did under a host that answers nothing (v0.83): a wait ends at once, a declaration's load is refused by name.
//!
//! What crosses is three files of the host's folder, so the module asks its host for WASI and nothing else:
//!   .haro/page.html   the page a program shows (the host takes it away once shown)
//!   .haro/form.txt    the form the visitor sent, as a browser writes one: name=value&name=value (haro takes it away once read)
//!   .haro/start.txt   a program to start: the file its output goes to, then its arguments, one a line
const std = @import("std");
const plat = @import("plat.zig");

pub const Wait = enum(u32) { none = 0, page = 1, line = 2, start = 3 };

/// what this haro waits for, read by the host through `haro_waiting`
pub var waiting: Wait = .none;
/// where the program stands: the instruction that waited, and the frame and handler depths it ran at
pub var at: struct { pc: u32 = 0, base: u32 = 0, fsp: u32 = 0, hsp: u32 = 0 } = .{};
/// the VM that waits, and how it is entered again (main.zig)
pub var who: ?*anyopaque = null;
pub var resume_fn: ?*const fn () void = null;
/// the stack as it stood where the program was started (haro.zig, runProgram): every frame above it is kept
pub var resume_sp: usize = 0;

const page_file = ".haro/page.html";
const form_file = ".haro/form.txt";
const start_file = ".haro/start.txt";

var held_known = false;
var held_is = false;

/// Is the host a page that shows what a program shows, gives a line when one is typed, and starts the programs haro asks for?
pub fn held() bool {
    if (!plat.wasi) return false;
    if (!held_known) {
        held_known = true;
        if (std.posix.getenv("HARO_PAGE")) |v| held_is = v.len > 0 and !std.mem.eql(u8, v, "0");
    }
    return held_is;
}

/// The turn ends here; the host reads `waiting`. Never returns: the program goes on through `haro_resume`.
pub fn waitFor(w: Wait, pc: u32, base: u32, fsp: u32, hsp: u32) noreturn {
    waiting = w;
    at = .{ .pc = pc, .base = base, .fsp = fsp, .hsp = hsp };
    std.os.wasi.proc_exit(0);
}

// ---------------------------------------------------------------- the page a program shows, and the form that comes back

pub const Pair = struct { k0: usize, k1: usize, v0: usize, v1: usize };
// the sizes web.zig gives a form on a desktop, so a form is read alike in both
var form_buf: [256 * 1024]u8 = undefined;
var form_len: usize = 0;
var pairs: [512]Pair = undefined;
var pair_n: usize = 0;

pub fn count() usize {
    return pair_n;
}
pub fn key(i: usize) []const u8 {
    return form_buf[pairs[i].k0..pairs[i].k1];
}
pub fn value(i: usize) []const u8 {
    return form_buf[pairs[i].v0..pairs[i].v1];
}

/// One place shows a page, whatever the port.
pub fn serve(_: u16) i64 {
    return if (held()) 1 else 0;
}
pub fn done() void {}

/// The page to show: the host takes it when this haro ends its turn, or ends.
pub fn show(html: []const u8) void {
    std.fs.cwd().makePath(".haro") catch {};
    std.fs.cwd().writeFile(.{ .sub_path = page_file, .data = html }) catch {};
}
pub fn bye(html: []const u8) void {
    if (held()) show(html);
}
pub fn formHere() bool {
    std.fs.cwd().access(form_file, .{}) catch return false;
    return true;
}

/// The form the visitor sent, read and taken away: true when there was one. Under a host that shows no page, false at once.
pub fn wait(_: []const u8) bool {
    if (!held()) return false;
    const body = std.fs.cwd().readFileAlloc(std.heap.page_allocator, form_file, 16 << 20) catch return false;
    defer std.heap.page_allocator.free(body);
    std.fs.cwd().deleteFile(form_file) catch {};
    decode(std.mem.trimRight(u8, body, "\r\n"));
    return true;
}

/// `a=1&b=hello+there&c=%41` -> pairs, in the order the browser sent them: web.zig's reading, kept word for word.
fn decode(body: []const u8) void {
    form_len = 0;
    pair_n = 0;
    var it = std.mem.splitScalar(u8, body, '&');
    while (it.next()) |field| {
        if (field.len == 0) continue;
        if (pair_n == pairs.len) return;
        const eq = std.mem.indexOfScalar(u8, field, '=') orelse field.len;
        const k0 = form_len;
        unescape(field[0..eq]);
        const k1 = form_len;
        const v0 = form_len;
        if (eq < field.len) unescape(field[eq + 1 ..]);
        const v1 = form_len;
        pairs[pair_n] = .{ .k0 = k0, .k1 = k1, .v0 = v0, .v1 = v1 };
        pair_n += 1;
    }
}

fn unescape(src: []const u8) void {
    var i: usize = 0;
    while (i < src.len and form_len < form_buf.len) : (i += 1) {
        const c = src[i];
        if (c == '+') {
            form_buf[form_len] = ' ';
            form_len += 1;
        } else if (c == '%' and i + 2 < src.len) {
            const hi = hex(src[i + 1]);
            const lo = hex(src[i + 2]);
            if (hi != 255 and lo != 255) {
                form_buf[form_len] = hi * 16 + lo;
                form_len += 1;
                i += 2;
            } else {
                form_buf[form_len] = c;
                form_len += 1;
            }
        } else {
            form_buf[form_len] = c;
            form_len += 1;
        }
    }
}

fn hex(c: u8) u8 {
    if (c >= '0' and c <= '9') return c - '0';
    if (c >= 'a' and c <= 'f') return c - 'a' + 10;
    if (c >= 'A' and c <= 'F') return c - 'A' + 10;
    return 255;
}

// ---------------------------------------------------------------- what is typed

// What the host gave and no read has taken yet. Every read of the standard input draws from here in a page -- give, FGets, FRead,
// FGetc -- so a short read leaves the rest of its line for the next one.
var in: std.ArrayListUnmanaged(u8) = .{};
var in_at: usize = 0;
var ended = false;

pub const Got = union(enum) {
    /// the bytes read: they stand until the next read
    text: []const u8,
    /// nothing is there and the input has not ended: the program waits
    wait,
    /// the input has ended and nothing is left
    end,
};

const Fill = enum { got, wait, end };

fn fill() Fill {
    if (ended) return .end;
    var buf: [4096]u8 = undefined;
    const n = std.fs.File.stdin().read(&buf) catch |e| {
        if (e == error.WouldBlock) return .wait;
        ended = true;
        return .end;
    };
    if (n == 0) {
        ended = true;
        return .end;
    }
    if (in_at > 0 and in_at == in.items.len) {
        in.clearRetainingCapacity();
        in_at = 0;
    }
    in.appendSlice(std.heap.page_allocator, buf[0..n]) catch @panic("oom");
    return .got;
}

fn noCr(t: []const u8) []const u8 {
    return if (t.len > 0 and t[t.len - 1] == '\r') t[0 .. t.len - 1] else t;
}

/// `give`: one line, its end left out.
pub fn line() Got {
    while (true) {
        const rest = in.items[in_at..];
        if (std.mem.indexOfScalar(u8, rest, '\n')) |i| {
            in_at += i + 1;
            return .{ .text = noCr(rest[0..i]) };
        }
        switch (fill()) {
            .got => {},
            .wait => return .wait,
            .end => {
                if (rest.len == 0) return .end;
                in_at = in.items.len;
                return .{ .text = noCr(rest) };
            },
        }
    }
}

/// FGets: at most `max` bytes, through the end of a line. FRead (`whole`): `max` bytes, or what is left when the input ends.
pub fn take(max: usize, whole: bool) Got {
    while (true) {
        const rest = in.items[in_at..];
        var n: usize = 0;
        if (!whole) {
            if (std.mem.indexOfScalar(u8, rest[0..@min(rest.len, max)], '\n')) |i| n = i + 1;
        }
        if (n == 0 and rest.len >= max) n = max;
        if (n > 0) {
            in_at += n;
            return .{ .text = rest[0..n] };
        }
        switch (fill()) {
            .got => {},
            .wait => return .wait,
            .end => {
                if (rest.len == 0) return .end;
                in_at = in.items.len;
                return .{ .text = rest };
            },
        }
    }
}

/// FEOF(stdin): the input has ended and every byte of it was read.
pub fn atEnd() bool {
    return ended and in_at == in.items.len;
}

// ---------------------------------------------------------------- a program the host starts

/// Ask the host to run haro with `argv`, its output written to `answer`, and to start this program again. Never returns.
pub fn start(argv: []const []const u8, answer: []const u8) noreturn {
    var text = std.ArrayListUnmanaged(u8){};
    const a = std.heap.page_allocator;
    text.appendSlice(a, answer) catch @panic("oom");
    for (argv) |arg| {
        text.append(a, '\n') catch @panic("oom");
        text.appendSlice(a, arg) catch @panic("oom");
    }
    std.fs.cwd().makePath(".haro") catch {};
    std.fs.cwd().writeFile(.{ .sub_path = start_file, .data = text.items }) catch {};
    waiting = .start;
    std.os.wasi.proc_exit(0);
}

// ---------------------------------------------------------------- what the host calls

fn haro_waiting() callconv(.c) u32 {
    return @intFromEnum(waiting);
}

/// The program goes on. The stack is set to where the program was started: the frames above hold what the loader and the compiler
/// keep, and a turn that ended left the stack wherever it stood, so without this each wait would take its depth from the stack
/// for good. This function holds nothing in memory of its own (v100/plants.py switches the line off: three thousand waits fail).
fn haro_resume() callconv(.c) void {
    plat.setStackPointer(resume_sp);
    @call(.never_inline, resumeBody, .{});
}

fn resumeBody() void {
    waiting = .none;
    if (resume_fn) |f| f();
}

comptime {
    if (plat.wasi) {
        @export(&haro_waiting, .{ .name = "haro_waiting" });
        @export(&haro_resume, .{ .name = "haro_resume" });
    }
}
