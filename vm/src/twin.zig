//! `haro twin` -- HARO-PARSER-01 P1's court instrument (doc/PARSER.md section 5).
//!
//! A .haro file is parsed two ways in one process: by the pipeline every desk runs today (the loader's `languageSugar`, the
//! vendored grammar, the lift) and by Haro's own parser (parse.zig). The two trees are walked together -- each node's kind, whether
//! it is named, the field its parent gives it, its number of children, and its span read back in the coordinates of the text both
//! parsers were given (the lift's inserts mapped away, as `lift.fileByte` does) -- and the first difference is printed with its line.
//!
//! The same printer writes a tree as a fixture: `haro twin --old <file>` prints the tree the compiler reads today, `--own` the own
//! parser's; a fixture's `.tree` is the first, written before the parser, and the court asks that the second print the same bytes.

const std = @import("std");
const ts = @import("ts.zig");
const lift = @import("lift.zig");

/// A tree and how its spans map to the text both parsers read: `inserts` are what the lift put in, in that text's coordinates.
pub const Side = struct {
    root: ts.Node,
    inserts: []const lift.Insert = &.{},

    pub fn span(self: Side, n: ts.Node) [2]u32 {
        if (n.own()) |o| if (o.twin) |at| return at;
        return .{ lift.fileByte(self.inserts, n.startByte()), lift.fileByte(self.inserts, n.endByte()) };
    }
};

fn rowOf(text: []const u8, at: u32) u32 {
    var row: u32 = 1;
    for (text[0..@min(at, text.len)]) |ch| {
        if (ch == '\n') row += 1;
    }
    return row;
}

fn writeLeaf(w: *std.Io.Writer, bytes: []const u8) !void {
    var m: usize = 0;
    for (bytes) |ch| {
        if (m == 60) {
            try w.writeAll("...");
            break;
        }
        switch (ch) {
            '\n' => try w.writeAll("\\n"),
            '\r' => try w.writeAll("\\r"),
            '\t' => try w.writeAll("\\t"),
            else => try w.writeByte(ch),
        }
        m += 1;
    }
}

/// One node as a line: its field, its kind (an anonymous token in quotes), its span, and a leaf's text as the file wrote it.
fn describe(w: *std.Io.Writer, side: Side, n: ts.Node, fld: ?[]const u8, text: []const u8) !void {
    if (fld) |f| try w.print("{s}: ", .{f});
    if (n.isNamed()) try w.print("{s}", .{n.kind()}) else try w.print("\"{s}\"", .{n.kind()});
    const sp = side.span(n);
    try w.print(" {d}..{d}", .{ sp[0], sp[1] });
    if (n.childCount() == 0 and sp[1] >= sp[0] and sp[1] <= text.len) {
        try w.writeAll(" '");
        try writeLeaf(w, text[sp[0]..sp[1]]);
        try w.writeAll("'");
    }
}

/// The tree, one node a line, indented by depth: the fixture format.
pub fn print(w: *std.Io.Writer, side: Side, text: []const u8) !void {
    try printNode(w, side, side.root, null, 0, text);
}

fn printNode(w: *std.Io.Writer, side: Side, n: ts.Node, fld: ?[]const u8, depth: u32, text: []const u8) !void {
    var i: u32 = 0;
    while (i < depth) : (i += 1) try w.writeAll("  ");
    try describe(w, side, n, fld, text);
    try w.writeAll("\n");
    var k: u32 = 0;
    while (k < n.childCount()) : (k += 1) try printNode(w, side, n.child(k), n.fieldNameForChild(k), depth + 1, text);
}

pub const Diff = struct { row: u32, old: []const u8, own: []const u8, path: []const u8 };

/// The cuts of the old tree the compiler mends, counted over a run. The vendored grammar's GLR cuts a long statement at a `+`, and the
/// compiler reads the pieces back as one (compile.zig: "a bare return ... the SAME row", `isSplitTail`, `parseOne`): a bare `return`
/// and the expression statement on its row are one return of that value; a statement on one row followed there by a piece that
/// begins with a unary `+` or `-` is one statement. The own parser gives the one statement. `joined_returns` counts the first form
/// (a bare return and one expression, compared node for node); `mended_tails` the second (compared by kind and span, since the
/// cut changed the shape). A chain the grammar cut at a dot (`a.F().` then `G()` on the same row) is mended the same way.
pub var joined_returns: u32 = 0;
pub var mended_tails: u32 = 0;

/// The first difference of the two trees in document order, or null when they are the same tree.
pub fn compare(alloc: std.mem.Allocator, old: Side, own: Side, text: []const u8) !?Diff {
    var path = std.ArrayListUnmanaged(u8){};
    return walk(alloc, old, own, old.root, own.root, null, null, text, &path, 0);
}

/// The leftmost leaf of an expression statement is a unary `+` or `-`: a piece the grammar cut from the statement before it.
fn isSplitTail(n: ts.Node) bool {
    if (!std.mem.eql(u8, n.kind(), "expression_statement") or n.namedChildCount() != 1) return false;
    var e = n.namedChild(0);
    while (std.mem.eql(u8, e.kind(), "binary_expression") and e.namedChildCount() > 0) e = e.namedChild(0);
    if (!std.mem.eql(u8, e.kind(), "unary_expression") or e.childCount() == 0) return false;
    const op = e.child(0).kind();
    return std.mem.eql(u8, op, "+") or std.mem.eql(u8, op, "-");
}

/// `f().`: an expression statement the grammar ended at a chain's dot, the chain's next link being the statement after it
fn endsInDot(n: ts.Node) bool {
    return std.mem.eql(u8, n.kind(), "expression_statement") and n.childCount() == 2 and std.mem.eql(u8, n.child(1).kind(), ".");
}

fn isBareReturn(n: ts.Node) bool {
    return std.mem.eql(u8, n.kind(), "return_statement") and n.namedChildCount() == 0;
}

/// How many of the old tree's children after child k the compiler mends into it: 0 when none.
fn mendRun(a: ts.Node, k: u32, text: []const u8, old: Side) u32 {
    if (@import("parse.zig").planted("mend")) return 0;
    const r = a.child(k);
    var m = k;
    if (isBareReturn(r)) {
        if (k + 1 >= a.childCount()) return 0;
        const e = a.child(k + 1);
        if (!std.mem.eql(u8, e.kind(), "expression_statement") or e.namedChildCount() != 1) return 0;
        if (rowOf(text, old.span(r)[1]) != rowOf(text, old.span(e)[0])) return 0;
        m = k + 1;
    } else if (!(std.mem.eql(u8, r.kind(), "return_statement") or std.mem.eql(u8, r.kind(), "see_statement") or
        std.mem.eql(u8, r.kind(), "give_statement") or std.mem.eql(u8, r.kind(), "expression_statement"))) return 0;
    while (m + 1 < a.childCount() and rowOf(text, old.span(a.child(m))[1]) == rowOf(text, old.span(a.child(m + 1))[0]) and
        (isSplitTail(a.child(m + 1)) or (endsInDot(a.child(m)) and std.mem.eql(u8, a.child(m + 1).kind(), "expression_statement")))) m += 1;
    return m - k;
}

/// The old tree's children as the compiler reads them: a mended run counts once.
fn joinedCount(a: ts.Node, text: []const u8, old: Side) u32 {
    var n: u32 = 0;
    var k: u32 = 0;
    while (k < a.childCount()) : (k += 1) {
        k += mendRun(a, k, text, old);
        n += 1;
    }
    return n;
}

fn differ(alloc: std.mem.Allocator, old: Side, own: Side, a: ts.Node, b: ts.Node, fa: ?[]const u8, fb: ?[]const u8, ac: u32, text: []const u8, path: []const u8) !Diff {
    const sa = old.span(a);
    const sb = own.span(b);
    var wa = std.Io.Writer.Allocating.init(alloc);
    try describe(&wa.writer, old, a, fa, text);
    try wa.writer.print(" [{d} children]", .{ac});
    var wb = std.Io.Writer.Allocating.init(alloc);
    try describe(&wb.writer, own, b, fb, text);
    try wb.writer.print(" [{d} children]", .{b.childCount()});
    return .{ .row = rowOf(text, @min(sa[0], sb[0])), .old = wa.written(), .own = wb.written(), .path = try alloc.dupe(u8, path) };
}

/// A joined return's value: the compiler reads the expression statement's `x = y` as a value, so as the equality the own parser gives.
fn walkValue(alloc: std.mem.Allocator, old: Side, own: Side, a: ts.Node, b: ts.Node, fb: ?[]const u8, text: []const u8, path: *std.ArrayListUnmanaged(u8), depth: u32) anyerror!?Diff {
    if (std.mem.eql(u8, a.kind(), "assignment_expression") and std.mem.eql(u8, b.kind(), "binary_expression") and a.childCount() == 3 and
        b.childCount() == 3 and std.mem.eql(u8, a.child(1).kind(), "=") and fb == null)
    {
        const sa = old.span(a);
        const sb = own.span(b);
        if (sa[0] == sb[0] and sa[1] == sb[1]) {
            var k: u32 = 0;
            while (k < 3) : (k += 1) {
                if (try walk(alloc, old, own, a.child(k), b.child(k), a.fieldNameForChild(k), b.fieldNameForChild(k), text, path, depth + 1)) |d| return d;
            }
            return null;
        }
    }
    return walk(alloc, old, own, a, b, null, fb, text, path, depth);
}

fn walk(alloc: std.mem.Allocator, old: Side, own: Side, a: ts.Node, b: ts.Node, fa: ?[]const u8, fb: ?[]const u8, text: []const u8, path: *std.ArrayListUnmanaged(u8), depth: u32) anyerror!?Diff {
    const sa = old.span(a);
    const sb = own.span(b);
    const same_field = if (fa == null or fb == null) fa == null and fb == null else std.mem.eql(u8, fa.?, fb.?);
    const ac = joinedCount(a, text, old);
    const same = std.mem.eql(u8, a.kind(), b.kind()) and a.isNamed() == b.isNamed() and same_field and sa[0] == sb[0] and sa[1] == sb[1] and
        ac == b.childCount();
    const plen = path.items.len;
    defer path.shrinkRetainingCapacity(plen);
    if (depth > 0) try path.appendSlice(alloc, " > ");
    try path.appendSlice(alloc, a.kind());
    if (!same) return try differ(alloc, old, own, a, b, fa, fb, ac, text, path.items);
    var k: u32 = 0;
    var j: u32 = 0;
    while (k < a.childCount()) : ({
        k += 1;
        j += 1;
    }) {
        const run = mendRun(a, k, text, old);
        if (run > 0) {
            const r = a.child(k);
            const last = a.child(k + run);
            const ob = b.child(j);
            const rs = old.span(r);
            const ls = old.span(last);
            const os = own.span(ob);
            const kind_ok = if (isBareReturn(r)) std.mem.eql(u8, ob.kind(), "return_statement") else std.mem.eql(u8, ob.kind(), r.kind());
            const ok = kind_ok and os[0] == rs[0] and os[1] == ls[1] and b.fieldNameForChild(j) == null and a.fieldNameForChild(k) == null;
            if (!ok) return try differ(alloc, old, own, r, ob, a.fieldNameForChild(k), b.fieldNameForChild(j), r.childCount(), text, path.items);
            if (isBareReturn(r) and run == 1) {
                // a return and its value, node for node
                if (ob.childCount() != 2) return try differ(alloc, old, own, r, ob, null, null, r.childCount(), text, path.items);
                if (try walk(alloc, old, own, r.child(0), ob.child(0), null, ob.fieldNameForChild(0), text, path, depth + 1)) |d| return d;
                if (try walkValue(alloc, old, own, a.child(k + 1).namedChild(0), ob.child(1), ob.fieldNameForChild(1), text, path, depth + 1)) |d| return d;
                joined_returns += 1;
            } else mended_tails += 1;
            k += run;
            continue;
        }
        if (try walk(alloc, old, own, a.child(k), b.child(j), a.fieldNameForChild(k), b.fieldNameForChild(j), text, path, depth + 1)) |d| return d;
    }
    return null;
}
