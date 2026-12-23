//! Minimal tree-sitter binding.
//!
//! COPIED VERBATIM from ringpp/src/ts.zig (this project's own checker) so the
//! spike stays self-contained. The grammar and the tree-sitter runtime are
//! still ringpp's vendored copies, referenced by path from build.zig.
//!
//! In the checker, tree-sitter is a LENS and never a judge -- it answers
//! "where is it and what shape is it", never "is this valid Ring". Here it
//! has a second job it does not have there: it is the FRONT END of a
//! compiler, so this module's output is consumed by codegen rather than by
//! diagnostics. The parser is the same; the trust placed in it is not.

const std = @import("std");

/// Does this build hold the vendored grammar? Without it (haro.wasm) every node is the own parser's, and a .ring file is refused.
pub const grammar = @import("config").grammar;

pub const c = if (grammar) @cImport({
    @cInclude("tree_sitter/api.h");
}) else struct {
    pub const TSTree = opaque {};
    pub const TSParser = opaque {};
    pub const TSNode = extern struct { context: [4]u32, id: ?*const anyopaque, tree: ?*const TSTree };
};

extern fn tree_sitter_ring() *const c.TSLanguage;

pub const Point = struct { row: u32, col: u32 };

/// HARO-PARSER-01 P1 (D103): a node of Haro's own parser (parse.zig). It rides in the same `Node` as tree-sitter's: `raw.tree` is
/// `&own_tag` and `raw.id` the node, so every reader of `Node` -- the compiler's 233 uses -- reads either tree unchanged, and two
/// nodes are the same node when their ids are (compile.zig compares `raw.id`).
pub const Own = struct {
    kind: []const u8,
    named: bool,
    start: u32,
    end: u32,
    sp: Point,
    ep: Point,
    /// the text the spans index: the file's, or a text the parser made for a node of its own
    src: []const u8,
    parent: ?*Own = null,
    /// every child, anonymous tokens included, and the named ones apart (the compiler walks both by index)
    kids: []*Own = &.{},
    nkids: []*Own = &.{},
    /// this node's index among its parent's kids, and among its named kids
    at: u32 = 0,
    nat: u32 = 0,
    /// the field its parent gives it (`name`, `condition`, ...)
    field: ?[]const u8 = null,
    is_error: bool = false,
    missing: bool = false,
    /// a token the lift's token pass rewrites (`print` read as `?`, `end` as `}`, a resolving `else` as `or`, `record` as `class`): the
    /// text the compiler reads, which the old pipeline's lifted text held at this span
    txt: ?[]const u8 = null,
    has_error: bool = false,
    /// a node of a text the parser made (the checks `of` asks for, v0.71): its span in the file, for `haro twin` -- where the lift
    /// put the text in, zero-wide, or the value a check is written round
    twin: ?[2]u32 = null,
};

pub var own_tag: u8 = 0;

fn ownOf(raw: c.TSNode) ?*Own {
    if (raw.tree != @as(?*const c.TSTree, @ptrCast(&own_tag))) return null;
    return @ptrCast(@alignCast(@constCast(raw.id)));
}

pub fn wrapOwn(o: ?*Own) Node {
    var raw = std.mem.zeroes(c.TSNode);
    if (o) |n| {
        raw.id = n;
        raw.tree = @ptrCast(&own_tag);
        return .{ .raw = raw, .src = n.src };
    }
    raw.tree = @ptrCast(&own_tag);
    return .{ .raw = raw, .src = "" };
}

pub const Node = struct {
    raw: c.TSNode,
    src: []const u8,

    /// the own parser's node, when this is one (null for tree-sitter's, and for the null node of either)
    pub fn own(self: Node) ?*Own {
        return ownOf(self.raw);
    }

    fn isOwn(self: Node) bool {
        if (!grammar) return true;
        return self.raw.tree == @as(?*const c.TSTree, @ptrCast(&own_tag));
    }

    pub fn kind(self: Node) []const u8 {
        if (!grammar or self.isOwn()) return if (self.own()) |o| o.kind else "";
        return std.mem.span(c.ts_node_type(self.raw));
    }

    pub fn isNull(self: Node) bool {
        if (!grammar or self.isOwn()) return self.raw.id == null;
        return c.ts_node_is_null(self.raw);
    }

    pub fn isError(self: Node) bool {
        if (!grammar or self.isOwn()) return if (self.own()) |o| o.is_error or o.missing else false;
        return c.ts_node_is_error(self.raw) or c.ts_node_is_missing(self.raw);
    }

    pub fn isMissing(self: Node) bool {
        if (!grammar or self.isOwn()) return if (self.own()) |o| o.missing else false;
        return c.ts_node_is_missing(self.raw);
    }

    /// Does this node, or anything under it, contain a parse error?
    /// On the root, this answers "did the whole file parse".
    pub fn hasError(self: Node) bool {
        if (!grammar or self.isOwn()) return if (self.own()) |o| o.has_error else false;
        return c.ts_node_has_error(self.raw);
    }

    pub fn startByte(self: Node) u32 {
        if (!grammar or self.isOwn()) return if (self.own()) |o| o.start else 0;
        return c.ts_node_start_byte(self.raw);
    }

    pub fn endByte(self: Node) u32 {
        if (!grammar or self.isOwn()) return if (self.own()) |o| o.end else 0;
        return c.ts_node_end_byte(self.raw);
    }

    pub fn end(self: Node) Point {
        if (!grammar or self.isOwn()) return if (self.own()) |o| o.ep else .{ .row = 0, .col = 0 };
        const p = c.ts_node_end_point(self.raw);
        return .{ .row = p.row, .col = p.column };
    }

    pub fn start(self: Node) Point {
        if (!grammar or self.isOwn()) return if (self.own()) |o| o.sp else .{ .row = 0, .col = 0 };
        const p = c.ts_node_start_point(self.raw);
        return .{ .row = p.row, .col = p.column };
    }

    pub fn text(self: Node) []const u8 {
        if (self.own()) |o| if (o.txt) |t| return t;
        const a = self.startByte();
        const b = self.endByte();
        if (a > self.src.len or b > self.src.len or b < a) return "";
        return self.src[a..b];
    }

    /// Operators in this grammar are anonymous tokens, so codegen has to be
    /// able to tell them from named nodes. (Added for the front end; the
    /// checker never needed it.)
    pub fn isNamed(self: Node) bool {
        if (!grammar or self.isOwn()) return if (self.own()) |o| o.named else false;
        return c.ts_node_is_named(self.raw);
    }

    pub fn childCount(self: Node) u32 {
        if (!grammar or self.isOwn()) return if (self.own()) |o| @intCast(o.kids.len) else 0;
        return c.ts_node_child_count(self.raw);
    }

    pub fn child(self: Node, i: u32) Node {
        if (!grammar or self.isOwn()) {
            const o = self.own() orelse return wrapOwn(null);
            return wrapOwn(if (i < o.kids.len) o.kids[i] else null);
        }
        return .{ .raw = c.ts_node_child(self.raw, i), .src = self.src };
    }

    /// The field the node gives its child `i` (`name`, `condition`, ...), or null.
    pub fn fieldNameForChild(self: Node, i: u32) ?[]const u8 {
        if (!grammar or self.isOwn()) {
            const o = self.own() orelse return null;
            return if (i < o.kids.len) o.kids[i].field else null;
        }
        const f = c.ts_node_field_name_for_child(self.raw, i);
        return if (f == null) null else std.mem.span(f);
    }

    /// A definition that says where it ends: its last child is `end`, or the closing brace the lift writes in place of a .haro
    /// definition's `end` (lift.zig, v0.56) -- the tree the checker and the compiler read. A definition without one (a .ring file's,
    /// written without braces) holds what follows it.
    pub fn closedByEnd(self: Node) bool {
        const n = self.childCount();
        if (n == 0) return false;
        const k = self.child(n - 1).kind();
        return std.mem.eql(u8, k, "end") or std.mem.eql(u8, k, "}");
    }

    pub fn namedChildCount(self: Node) u32 {
        if (!grammar or self.isOwn()) return if (self.own()) |o| @intCast(o.nkids.len) else 0;
        return c.ts_node_named_child_count(self.raw);
    }

    pub fn namedChild(self: Node, i: u32) Node {
        if (!grammar or self.isOwn()) {
            const o = self.own() orelse return wrapOwn(null);
            return wrapOwn(if (i < o.nkids.len) o.nkids[i] else null);
        }
        return .{ .raw = c.ts_node_named_child(self.raw, i), .src = self.src };
    }

    pub fn field(self: Node, name: []const u8) Node {
        if (!grammar or self.isOwn()) {
            const o = self.own() orelse return wrapOwn(null);
            for (o.kids) |k| {
                if (k.field) |f| if (std.mem.eql(u8, f, name)) return wrapOwn(k);
            }
            return wrapOwn(null);
        }
        return .{
            .raw = c.ts_node_child_by_field_name(self.raw, name.ptr, @intCast(name.len)),
            .src = self.src,
        };
    }

    pub fn parent(self: Node) Node {
        if (!grammar or self.isOwn()) return wrapOwn(if (self.own()) |o| o.parent else null);
        return .{ .raw = c.ts_node_parent(self.raw), .src = self.src };
    }

    /// O(1). Finding the same node by scanning the parent's named children is
    /// O(siblings), which turns a per-function lookup into O(n^2): on a 3 MB
    /// single-file library that cost 467 seconds against 1.5.
    pub fn prevNamedSibling(self: Node) Node {
        if (!grammar or self.isOwn()) {
            const o = self.own() orelse return wrapOwn(null);
            const p = o.parent orelse return wrapOwn(null);
            if (!o.named or o.nat == 0) return wrapOwn(if (o.named) null else prevNamedOf(p, o.at));
            return wrapOwn(p.nkids[o.nat - 1]);
        }
        return .{ .raw = c.ts_node_prev_named_sibling(self.raw), .src = self.src };
    }

    /// The previous sibling, anonymous tokens included (a lone `.`). O(1), as prevNamedSibling.
    pub fn prevSibling(self: Node) Node {
        if (!grammar or self.isOwn()) {
            const o = self.own() orelse return wrapOwn(null);
            const p = o.parent orelse return wrapOwn(null);
            return wrapOwn(if (o.at == 0) null else p.kids[o.at - 1]);
        }
        return .{ .raw = c.ts_node_prev_sibling(self.raw), .src = self.src };
    }

    pub fn nextNamedSibling(self: Node) Node {
        if (!grammar or self.isOwn()) {
            const o = self.own() orelse return wrapOwn(null);
            const p = o.parent orelse return wrapOwn(null);
            if (!o.named) {
                var i = o.at + 1;
                while (i < p.kids.len) : (i += 1) if (p.kids[i].named) return wrapOwn(p.kids[i]);
                return wrapOwn(null);
            }
            return wrapOwn(if (o.nat + 1 < p.nkids.len) p.nkids[o.nat + 1] else null);
        }
        return .{ .raw = c.ts_node_next_named_sibling(self.raw), .src = self.src };
    }
};

fn prevNamedOf(p: *Own, at: u32) ?*Own {
    var i = at;
    while (i > 0) {
        i -= 1;
        if (p.kids[i].named) return p.kids[i];
    }
    return null;
}

/// A parse: tree-sitter's (`raw`), or Haro's own parser's (`own`, its nodes in the arena that made them).
pub const Tree = struct {
    raw: ?*c.TSTree,
    src: []const u8,
    own: ?*Own = null,

    pub fn root(self: Tree) Node {
        if (!grammar) return wrapOwn(self.own);
        if (self.own) |o| return wrapOwn(o);
        return .{ .raw = c.ts_tree_root_node(self.raw.?), .src = self.src };
    }

    pub fn deinit(self: Tree) void {
        if (!grammar) return;
        if (self.raw) |r| c.ts_tree_delete(r);
    }
};

/// The vendored grammar's parser. A build without the grammar has one that reads nothing.
pub const Parser = if (grammar) GrammarParser else struct {
    pub fn init() @This() {
        return .{};
    }
    pub fn deinit(_: @This()) void {}
    pub fn parse(_: @This(), _: []const u8) ?Tree {
        return null;
    }
};

const GrammarParser = struct {
    raw: *c.TSParser,

    pub fn init() GrammarParser {
        const p = c.ts_parser_new().?;
        _ = c.ts_parser_set_language(p, tree_sitter_ring());
        return .{ .raw = p };
    }

    pub fn deinit(self: GrammarParser) void {
        c.ts_parser_delete(self.raw);
    }

    pub fn parse(self: GrammarParser, src: []const u8) ?Tree {
        const t = c.ts_parser_parse_string(self.raw, null, src.ptr, @intCast(src.len));
        if (t == null) return null;
        return Tree{ .raw = t.?, .src = src };
    }
};

test "parses Ring and finds a typed parameter" {
    const p = Parser.init();
    defer p.deinit();
    const src = "int func Sum(int x, int y)\n    return x + y\n";
    const tree = p.parse(src).?;
    defer tree.deinit();

    var found = false;
    var stack = std.ArrayList(Node){};
    defer stack.deinit(std.testing.allocator);
    try stack.append(std.testing.allocator, tree.root());
    while (stack.pop()) |n| {
        if (std.mem.eql(u8, n.kind(), "typed_parameter")) {
            found = true;
            try std.testing.expectEqualStrings("int", n.field("type").text());
        }
        var i: u32 = 0;
        while (i < n.childCount()) : (i += 1) try stack.append(std.testing.allocator, n.child(i));
    }
    try std.testing.expect(found);
}
