//! `haro fmt` ON A .haro FILE (v0.90, D113, HARO-FMT-HARO-01): the layout of the file, and nothing else.
//!
//! A .haro file has one form for each construct already (v0.55), so formatting it changes the blanks a line begins and ends with, the line
//! ends after the last line, and no other byte: a tab for each open block, one for the lines inside brackets, one for a statement that goes
//! on from the line before. The lines come from the token pass that gives the compiler its blocks (lift.zig, haroPlan), so the two cannot
//! disagree about where a block ends. A line that begins inside a text or a comment is left as it is.
//!
//! WHAT IT REFUSES, printing nothing: a file whose blocks do not close, one that closes a block with a word v0.55 refuses, one the parser
//! reads with an error, a declaration. And the result is not trusted: its bytes without blanks must be the file's, and its tree the file's
//! tree, or it is refused too.
const std = @import("std");
const ts = @import("ts.zig");
const lift = @import("lift.zig");
const fmt = @import("fmt.zig");
const parse = @import("parse.zig");

const Alloc = std.mem.Allocator;

fn say(a: Alloc, comptime f: []const u8, x: anytype) void {
    fmt.why = std.fmt.allocPrint(a, f, x) catch "the file is refused";
}

pub fn format(a: Alloc, parser: ts.Parser, src: []const u8, name: []const u8) fmt.Err!?[]const u8 {
    if (declaration(src)) {
        say(a, "a declaration is no code, and is left as it is", .{});
        return null;
    }
    var found = std.ArrayListUnmanaged(lift.Line){};
    const bom: u32 = if (std.mem.startsWith(u8, src, "\xEF\xBB\xBF")) 3 else 0;
    try found.append(a, .{ .start = bom });
    lift.lines = &found;
    const plan = lift.haroPlan(a, src, name);
    lift.lines = null;
    if (plan == null) {
        if (lift.faults.get(name)) |f| say(a, "{s} `{s}`, line {d}", .{ f.why, f.word, f.row + 1 }) else say(a, "its texts, comments or blocks do not close", .{});
        return null;
    }
    if (lift.old_end) |o| {
        say(a, "a block ends with `end`; written `{s}`, line {d}", .{ o.word, o.row + 1 });
        return null;
    }
    const before = (try treeOf(a, parser, src, name)) orelse return null;
    const out = try lay(a, src, found.items, bom);
    if (!sameBytes(src, out)) {
        say(a, "the layout would change the program's text", .{});
        return null;
    }
    const after = (try treeOf(a, parser, out, name)) orelse return null;
    if (!sameTree(before, after)) {
        say(a, "the layout would change how the program is read", .{});
        return null;
    }
    return out;
}

/// The first word of the file's code is DEFINE
fn declaration(src: []const u8) bool {
    var it = std.mem.splitScalar(u8, src, '\n');
    while (it.next()) |l0| {
        const l = std.mem.trim(u8, l0, " \t\r");
        if (l.len == 0 or l[0] == '#' or std.mem.startsWith(u8, l, "--") or std.mem.startsWith(u8, l, "//")) continue;
        return std.mem.startsWith(u8, l, "DEFINE ");
    }
    return false;
}

fn treeOf(a: Alloc, parser: ts.Parser, text: []const u8, name: []const u8) fmt.Err!?*fmt.CN {
    if (parse.enabled()) {
        const t = parse.parseHaro(a, text, name);
        if (t.root().hasError()) {
            if (lift.faults.get(name)) |f| say(a, "the parser reports an error in the file: {s} `{s}`, line {d}", .{ f.why, f.word, f.row + 1 }) else say(a, "the parser reports an error in the file", .{});
            return null;
        }
        return try fmt.buildTree(a, t.root(), 0);
    }
    const l = lift.parseHaro(a, parser, text, name) orelse {
        say(a, "the parser gave nothing", .{});
        return null;
    };
    defer l.tree.deinit();
    if (l.tree.root().hasError()) {
        say(a, "the parser reports an error in the file", .{});
        return null;
    }
    return try fmt.buildTree(a, l.tree.root(), 0);
}

fn sameTree(x: *const fmt.CN, y: *const fmt.CN) bool {
    if (!std.mem.eql(u8, x.kind, y.kind) or x.kids.len != y.kids.len) return false;
    for (x.kids, y.kids) |k, l| {
        if (!sameTree(k, l)) return false;
    }
    return true;
}

fn blank(b: u8) bool {
    return b == ' ' or b == '\t' or b == '\r' or b == '\n';
}

fn sameBytes(x: []const u8, y: []const u8) bool {
    var i: usize = 0;
    var j: usize = 0;
    while (true) {
        while (i < x.len and blank(x[i])) i += 1;
        while (j < y.len and blank(y[j])) j += 1;
        if (i == x.len or j == y.len) return i == x.len and j == y.len;
        if (x[i] != y[j]) return false;
        i += 1;
        j += 1;
    }
}

fn wordAt(t: []const u8) []const u8 {
    var e: usize = 0;
    while (e < t.len and (std.ascii.isAlphanumeric(t[e]) or t[e] == '_')) e += 1;
    return t[0..e];
}

fn oneOf(w: []const u8, list: []const []const u8) bool {
    for (list) |x| if (std.mem.eql(u8, w, x)) return true;
    return false;
}

/// How far in a line of code stands
fn level(src: []const u8, l: lift.Line, body: []const u8) usize {
    // the brackets still open once those the line begins by closing are closed; each line that opened some counts once
    var open = l.rows.len;
    var k: usize = 0;
    while (k < body.len and open > 0) : (k += 1) {
        if (body[k] == ')' or body[k] == ']' or body[k] == '}') open -= 1 else if (!blank(body[k])) break;
    }
    var inside: usize = 0;
    for (l.rows[0..open], 0..) |r, i| {
        if (i == 0 or l.rows[i - 1] != r) inside += 1;
    }
    const w = wordAt(body);
    var depth: usize = l.depth;
    if (depth > 0 and oneOf(w, &.{ "end", "again", "else", "elseif", "case", "catch", "finally" })) depth -= 1;
    return depth + inside + @intFromBool(l.rows.len == 0 and goesOn(src, l, body, w));
}

/// Whether the line goes on with the statement of the line of code before it
fn goesOn(src: []const u8, l: lift.Line, body: []const u8, w: []const u8) bool {
    if (!l.code) return false;
    if (body[0] == '.' and body.len > 1 and !std.ascii.isDigit(body[1])) return true;
    if (oneOf(w, &.{ "and", "or" })) return true;
    const b = src[l.last];
    if (std.ascii.isAlphanumeric(b)) {
        var s: usize = l.last;
        while (s > 0 and (std.ascii.isAlphanumeric(src[s - 1]) or src[s - 1] == '_')) s -= 1;
        return oneOf(src[s .. l.last + 1], &.{ "and", "or", "not" });
    }
    if ((b == '+' or b == '-') and l.last > 0 and src[l.last - 1] == b) return false; // `iN++` ends there
    return std.mem.indexOfScalar(u8, "+-*/%=<>&|^,.", b) != null;
}

fn lay(a: Alloc, src: []const u8, found: []const lift.Line, bom: u32) fmt.Err![]const u8 {
    var out = std.ArrayListUnmanaged(u8){};
    try out.appendSlice(a, src[0..bom]);
    var keep: usize = out.items.len; // the text up to its last line that holds something
    var eol: []const u8 = "\n";
    for (found, 0..) |l, i| {
        const last = i + 1 == found.len;
        const stop = if (last) src.len else found[i + 1].start - 1;
        const next_raw = !last and found[i + 1].raw;
        const whole = src[l.start..stop];
        const crlf = !last and whole.len > 0 and whole[whole.len - 1] == '\r';
        if (i == 0 and crlf) eol = "\r\n";
        // the line's end is the program's own when the next line begins inside the same text or comment
        const text = if (next_raw) whole else std.mem.trimRight(u8, whole, " \t\r");
        const body = if (l.raw) text else std.mem.trimLeft(u8, text, " \t");
        if (body.len > 0) {
            if (!l.raw) try out.appendNTimes(a, '\t', level(src, l, body));
            try out.appendSlice(a, body);
        }
        if (body.len > 0 or l.raw or next_raw) keep = out.items.len;
        if (!last) try out.appendSlice(a, if (crlf and !next_raw) "\r\n" else "\n");
    }
    out.shrinkRetainingCapacity(keep);
    if (keep > bom) try out.appendSlice(a, eol);
    return out.items;
}
