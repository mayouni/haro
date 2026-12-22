//! NAMED ARGUMENTS AND DEFAULTS (v0.89, D111 (b), doc/SYMBOLS.md S1): what a function says of its parameters, and where a call's
//! arguments go. The compiler places the arguments of a call whose function it knows; the VM those of a call it finds when the program
//! runs -- a method, `call f(...)`, an Eval. Both ask here, so both give the same answer in the same words.
//!
//! A SIGNATURE is one text constant, carried by the `sig` word that stands before the function's code: the function's name, then each
//! parameter's name as a caller writes it (`piStartingAt` is StartingAt), parted by SEP, each followed by DEF and its default when it has
//! one: i and an integer, k and a constant's index, v an empty vector, m an empty map.
//!
//! A CALL's names are one text constant too, carried by the `labels` word before the call: one part per argument, empty for one given by
//! its position.

const std = @import("std");

pub const SEP = '\x01';
pub const DEF = '\x02';
pub const MAX = 64;

pub const Sig = struct {
    name: []const u8 = "",
    n: u32 = 0,
    labels: [MAX][]const u8 = undefined,
    specs: [MAX][]const u8 = undefined,
    defaults: bool = false,
};

pub fn read(text: []const u8) Sig {
    var s = Sig{};
    var it = std.mem.splitScalar(u8, text, SEP);
    s.name = it.next() orelse "";
    while (it.next()) |part| {
        if (s.n == MAX) break;
        const d = std.mem.indexOfScalar(u8, part, DEF);
        s.labels[s.n] = if (d) |x| part[0..x] else part;
        s.specs[s.n] = if (d) |x| part[x + 1 ..] else "";
        if (d != null) s.defaults = true;
        s.n += 1;
    }
    return s;
}

/// A parameter's name as a caller writes it: without `p`, its type's letter, and a vector's letter of its elements
pub fn label(name: []const u8) []const u8 {
    var i: usize = 0;
    if (name.len > 0 and (name[0] == '$' or name[0] == '@')) i = 1;
    while (i < name.len and !std.ascii.isUpper(name[i])) i += 1;
    return if (i < name.len) name[i..] else name;
}

pub const Fault = struct { code: []const u8, words: []const u8 };

/// Where each parameter's value comes from: `slots[p]` the argument's index, or -1 for its default. `names` is the call's names, or null
/// for a call by position. The fault's words are written in `buf`.
pub fn place(s: *const Sig, argc: u32, names: ?[]const u8, slots: *[MAX]i16, buf: []u8) ?Fault {
    @memset(slots, -1);
    var it = std.mem.splitScalar(u8, names orelse "", SEP);
    var a: u32 = 0;
    while (a < argc) : (a += 1) {
        const nm: []const u8 = if (names == null) "" else (it.next() orelse "");
        var p: u32 = a;
        if (nm.len > 0) {
            var found: u32 = 0;
            for (s.labels[0..s.n], 0..) |l, k| {
                if (!std.mem.eql(u8, l, nm)) continue;
                found += 1;
                p = @intCast(k);
            }
            if (found == 0) return .{ .code = "UNKNOWN_NAMED_ARGUMENT", .words = unknown(s, nm, buf) };
            if (found > 1) return .{ .code = "ARGUMENT_AMBIGUOUS", .words = say(buf, "`{s}` has {d} parameters named {s}: give them by position", .{ s.name, found, nm }) };
        }
        if (p >= s.n) return .{ .code = "R20", .words = "Calling function with extra number of parameters" };
        if (slots[p] >= 0) return .{ .code = "ARGUMENT_TWICE", .words = say(buf, "`{s}` is given {s} twice", .{ s.name, s.labels[p] }) };
        slots[p] = @intCast(a);
    }
    for (s.specs[0..s.n], 0..) |d, p| {
        if (slots[p] < 0 and d.len == 0)
            return .{ .code = "ARGUMENT_MISSING", .words = say(buf, "`{s}` is not given {s}, which has no default", .{ s.name, s.labels[p] }) };
    }
    return null;
}

fn say(buf: []u8, comptime f: []const u8, a: anytype) []const u8 {
    return std.fmt.bufPrint(buf, f, a) catch "the call does not fit the function's parameters";
}

fn unknown(s: *const Sig, nm: []const u8, buf: []u8) []const u8 {
    var w = std.io.fixedBufferStream(buf);
    const o = w.writer();
    o.print("`{s}` has no parameter {s} -- its parameters are ", .{ s.name, nm }) catch {};
    for (s.labels[0..s.n], 0..) |l, i| {
        if (i > 0) o.writeAll(", ") catch {};
        o.writeAll(l) catch {};
    }
    return w.getWritten();
}
