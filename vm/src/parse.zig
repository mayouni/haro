//! HARO'S OWN PARSER -- HARO-PARSER-01, rung P1 (doc/PARSER.md; D103, ruled 2026-12-10: "Yes, in Zig", "Yes, start P1").
//!
//! A hand-written recursive-descent parser for .haro files. It reads the file's own text and builds the tree the compiler reads
//! today: the tree the vendored grammar makes of the text AFTER the lift (lift.zig) -- the same node kinds, the same children,
//! anonymous tokens included, the same fields, and spans in the file's coordinates (a token the lift put in is zero-wide where it
//! was put; a word the lift wrote over -- `end` as `}`, `print` as `?`, `else` as `or`, `record` as `class` -- spans the bytes the
//! lift's text gave it). Its nodes are ts.zig's `Own`, so `Node`'s every reader -- compile.zig and the rest -- reads them unchanged.
//!
//! What the lift's token pass finds (lift.haroPlan: where a definition's header ends and its `end` stands, the `print`s, the
//! line-end `maybe`s, the `else`s that resolve a maybe, a map literal's `:`, a `record`) is taken from that pass, which both readers
//! now share. What the lift's later passes rewrite -- `within` and `using` onto `try ... finally`, `catch e` as `catch(e)`, a leading
//! `not` over its chain, the checks `of` asks for -- is read here directly.
//!
//! Behind the switch HARO_PARSER=own (haro.zig, loadUnit), off for every desk until `haro twin` finds the two trees the same on
//! every .haro file of this machine.

const std = @import("std");
const ts = @import("ts.zig");
const lift = @import("lift.zig");

const Own = ts.Own;

/// HARO_PARSER=own: .haro files are read by this parser (read once, by the loader)
/// The court's plants (spike/p1/plants.py): HARO_P1_PLANT names one protection of this parser to switch off, so that the court must
/// fail for the fixture it exists for. Unset, every protection holds.
var plant_name: ?[]const u8 = null;
var plant_read = false;
pub fn planted(name: []const u8) bool {
    if (!plant_read) {
        plant_read = true;
        plant_name = std.process.getEnvVarOwned(std.heap.page_allocator, "HARO_P1_PLANT") catch null;
    }
    return if (plant_name) |n| std.mem.eql(u8, n, name) else false;
}

pub fn enabled() bool {
    const v = std.process.getEnvVarOwned(std.heap.page_allocator, "HARO_PARSER") catch return false;
    defer std.heap.page_allocator.free(v);
    return std.mem.eql(u8, v, "own");
}

// ---------------------------------------------------------------- tokens

const TK = enum { word, number, string, punct, bad, eof };

const Tok = struct {
    k: TK,
    s: u32,
    e: u32,
    /// where reading resumes: past a word the lift wrote over (`end` read as `}` resumes after `end`)
    next: u32,
    /// a word's text, a punctuation's spelling, or the token the lift's text gives in its place
    t: []const u8,
    /// what stood between the token before and this one
    nl: bool = false,
    semi: bool = false,
    cr: bool = false,
    ws: bool = false,
    cmt: bool = false,
    /// the `{` the lift puts after a definition's header
    head: bool = false,
};

const Act = enum { end_brace, print_q, else_or, record_class, maybe_blank, map_comma, map_blank, skip, range_to };

const Last = enum { none, word, sub, call };

fn identByte(b: u8) bool {
    if (b == ' ' or b == '\t' or b == '\n' or b == '\r' or b == 0x0b or b == 0x0c) return false;
    return std.mem.indexOfScalar(u8, ";\"'`#+*/%.,()=<>![]{}:&|~^?-", b) == null;
}

fn isDigit(b: u8) bool {
    return b >= '0' and b <= '9';
}

fn isHex(b: u8) bool {
    return isDigit(b) or (b >= 'a' and b <= 'f') or (b >= 'A' and b <= 'F');
}

/// [0-9](_*[0-9])* from j: its end, or null
fn digits(s: []const u8, j0: usize) ?usize {
    if (j0 >= s.len or !isDigit(s[j0])) return null;
    var j = j0 + 1;
    while (true) {
        var k = j;
        while (k < s.len and s[k] == '_') k += 1;
        if (k < s.len and isDigit(s[k])) {
            j = k + 1;
            continue;
        }
        return j;
    }
}

/// The longest of grammar.js's four number forms at i, or 0.
fn numLen(s: []const u8, i: usize) usize {
    var best: usize = 0;
    // 0+[xX][0-9a-fA-F](_*[0-9a-fA-F])*
    if (s[i] == '0') {
        var j = i;
        while (j < s.len and s[j] == '0') j += 1;
        if (j < s.len and (s[j] == 'x' or s[j] == 'X') and j + 1 < s.len and isHex(s[j + 1])) {
            var k = j + 2;
            while (true) {
                var m = k;
                while (m < s.len and s[m] == '_') m += 1;
                if (m < s.len and isHex(s[m])) {
                    k = m + 1;
                    continue;
                }
                break;
            }
            best = k - i;
        }
    }
    const d = digits(s, i) orelse return best;
    var f = d;
    if (f < s.len and (s[f] == 'f' or s[f] == 'F')) f += 1;
    best = @max(best, f - i);
    var frac: ?usize = null;
    if (d < s.len and s[d] == '.') frac = digits(s, d + 1);
    if (frac) |fe| {
        var g = fe;
        if (g < s.len and (s[g] == 'f' or s[g] == 'F')) g += 1;
        best = @max(best, g - i);
    }
    const mant = frac orelse d;
    if (mant < s.len and (s[mant] == 'e' or s[mant] == 'E')) {
        var j = mant + 1;
        if (j < s.len and (s[j] == '+' or s[j] == '-')) j += 1;
        if (digits(s, j)) |xe| {
            var g = xe;
            if (g < s.len and (s[g] == 'f' or s[g] == 'F')) g += 1;
            best = @max(best, g - i);
        }
    }
    return best;
}

const puncts3 = [_][]const u8{ "<<=", ">>=", "**=", "^^=" };
const puncts2 = [_][]const u8{ "+=", "-=", "*=", "/=", "%=", "&=", "|=", "^=", "++", "--", "||", "&&", "!=", "<=", ">=", "<<", ">>", "**", "^^" };
const puncts1 = "=<>+-*/%&|^~!?:.,()[]{}";

/// The grammar's keywords: a word is one only where the parser can take it (as tree-sitter's keyword capture does), and a name
/// anywhere else.
const keywords = [_][]const u8{
    "again", "and", "break", "but", "bye", "call", "case", "catch", "changeringkeyword", "changeringoperator", "class", "continue", "def",
    "disablehashcomments", "do", "done", "else", "elseif", "enablehashcomments", "end", "endclass", "endfor", "endfunc", "endfunction",
    "endif", "endpackage", "endswitch", "endtry", "endwhile", "exit", "false", "finally", "for", "foreach", "from", "func", "function",
    "get", "give", "if", "import", "load", "loadsyntax", "loop", "new", "next", "not", "null", "off", "ok", "on", "or", "other", "package",
    "private", "put", "return", "see", "self", "super", "switch", "this", "true", "try", "while",
};

fn isKeyword(w: []const u8) bool {
    for (keywords) |k| if (std.mem.eql(u8, k, w)) return true;
    return false;
}

fn eq(a: []const u8, b: []const u8) bool {
    return std.mem.eql(u8, a, b);
}

fn oneOf(w: []const u8, set: []const []const u8) bool {
    for (set) |x| if (eq(w, x)) return true;
    return false;
}

// ---------------------------------------------------------------- the parser

const Err = error{OutOfMemory};

const Parser = struct {
    a: std.mem.Allocator,
    src: []const u8,
    name: []const u8,
    pos: u32 = 0,
    heads: []const u32 = &.{},
    hi: usize = 0,
    acts: std.AutoHashMapUnmanaged(u32, Act) = .{},
    /// v0.89: where each blanked span ends, by its first byte of code
    skips: std.AutoHashMapUnmanaged(u32, u32) = .{},
    peeked: ?Tok = null,
    last: Last = .none,
    comments: std.ArrayListUnmanaged(*Own) = .{},
    comment_upto: u32 = 0,
    lines: []const u32 = &.{},
    bad: bool = false,

    fn point(p: *Parser, at: u32) ts.Point {
        var lo: usize = 0;
        var hi: usize = p.lines.len;
        while (hi - lo > 1) {
            const mid = (lo + hi) / 2;
            if (p.lines[mid] <= at) lo = mid else hi = mid;
        }
        return .{ .row = @intCast(lo), .col = at - p.lines[lo] };
    }

    // ---- lexing

    fn peek(p: *Parser) Tok {
        if (p.peeked) |t| return t;
        const t = p.lex(p.pos);
        p.peeked = t;
        return t;
    }

    fn lex(p: *Parser, from: u32) Tok {
        const s = p.src;
        var i: usize = from;
        var nl = false;
        var semi = false;
        var cr = false;
        var ws = false;
        var cmt = false;
        while (true) {
            while (p.hi < p.heads.len and p.heads[p.hi] < from) p.hi += 1;
            if (p.hi < p.heads.len and p.heads[p.hi] <= i) {
                const h = p.heads[p.hi];
                return .{ .k = .punct, .s = h, .e = h, .next = @intCast(i), .t = "{", .head = true, .nl = nl, .semi = semi, .cr = cr, .ws = ws, .cmt = cmt };
            }
            if (i >= s.len) return .{ .k = .eof, .s = @intCast(s.len), .e = @intCast(s.len), .next = @intCast(s.len), .t = "", .nl = nl, .semi = semi, .cr = cr, .ws = ws, .cmt = cmt };
            const ch = s[i];
            switch (ch) {
                ' ', '\t', 0x0b, 0x0c => {
                    ws = true;
                    i += 1;
                    continue;
                },
                '\r' => {
                    cr = true;
                    i += 1;
                    continue;
                },
                '\n' => {
                    nl = true;
                    i += 1;
                    continue;
                },
                ';' => {
                    semi = true;
                    i += 1;
                    continue;
                },
                else => {},
            }
            if (ch == '#' or (ch == '/' and i + 1 < s.len and s[i + 1] == '/')) {
                const e = std.mem.indexOfScalarPos(u8, s, i, '\n') orelse s.len;
                p.addComment(@intCast(i), @intCast(e));
                cmt = true;
                i = e;
                continue;
            }
            if (ch == '/' and i + 1 < s.len and s[i + 1] == '*') {
                if (std.mem.indexOfPos(u8, s, i + 2, "*/")) |close| {
                    p.addComment(@intCast(i), @intCast(close + 2));
                    cmt = true;
                    i = close + 2;
                    continue;
                }
            }
            var t: Tok = .{ .k = .bad, .s = @intCast(i), .e = @intCast(i + 1), .next = @intCast(i + 1), .t = s[i .. i + 1], .nl = nl, .semi = semi, .cr = cr, .ws = ws, .cmt = cmt };
            if (identByte(ch)) {
                var e = i;
                while (e < s.len and identByte(s[e])) e += 1;
                const nlen = if (isDigit(ch)) numLen(s, i) else 0;
                if (nlen > 0 and nlen >= e - i) {
                    t.k = .number;
                    t.e = @intCast(i + nlen);
                    t.next = t.e;
                    t.t = s[i .. i + nlen];
                    return t;
                }
                t.k = .word;
                t.e = @intCast(e);
                t.next = t.e;
                t.t = s[i..e];
                if (p.acts.get(@intCast(i))) |act| switch (act) {
                    .maybe_blank => {
                        i = e;
                        continue;
                    },
                    // v0.89: an argument's name with its `:`
                    .skip => {
                        i = p.skips.get(@intCast(i)) orelse e;
                        continue;
                    },
                    .end_brace => {
                        t.k = .punct;
                        t.e = t.s + 1;
                        t.t = "}";
                    },
                    .print_q => {
                        t.k = .punct;
                        t.e = t.s + 1;
                        t.t = "?";
                    },
                    // v0.92: a range's word, the token the grammar is given for it
                    .range_to => {
                        t.k = .punct;
                        t.t = "<<";
                    },
                    .else_or => {
                        t.e = t.s + 2;
                        t.t = "or";
                    },
                    .record_class => {
                        t.e = t.s + 5;
                        t.t = "class";
                    },
                    else => {},
                };
                return t;
            }
            if (ch == '"' or ch == '\'' or ch == '`') {
                const close = std.mem.indexOfScalarPos(u8, s, i + 1, ch) orelse {
                    t.k = .bad;
                    return t;
                };
                // a `#{` inside is text: the grammar's one-byte `#` outranks its `#{`, so no interpolation is ever read
                t.k = .string;
                t.e = @intCast(close + 1);
                t.next = t.e;
                t.t = s[i .. close + 1];
                return t;
            }
            if (ch == ':') {
                if (p.acts.get(@intCast(i))) |act| switch (act) {
                    .map_blank => {
                        i += 1;
                        continue;
                    },
                    .map_comma => {
                        t.k = .punct;
                        t.t = ",";
                        return t;
                    },
                    else => {},
                };
            }
            // v0.89: a parameter's default, ` = literal`, from the blank before its `=` or the `=` itself
            if (ch == '=') if (p.skips.get(@intCast(i))) |to| {
                i = to;
                continue;
            };
            for (puncts3) |q| if (std.mem.startsWith(u8, s[i..], q)) {
                t.k = .punct;
                t.e = @intCast(i + 3);
                t.next = t.e;
                t.t = q;
                return t;
            };
            for (puncts2) |q| if (std.mem.startsWith(u8, s[i..], q)) {
                t.k = .punct;
                t.e = @intCast(i + 2);
                t.next = t.e;
                t.t = q;
                return t;
            };
            if (std.mem.indexOfScalar(u8, puncts1, ch) != null) {
                t.k = .punct;
                return t;
            }
            return t;
        }
    }

    fn addComment(p: *Parser, s: u32, e: u32) void {
        if (s < p.comment_upto) return;
        p.comment_upto = e;
        const c = p.leaf("comment", true, s, e) catch return;
        p.comments.append(p.a, c) catch {};
    }

    fn advance(p: *Parser) Tok {
        const t = p.peek();
        p.peeked = null;
        p.pos = t.next;
        if (t.head) p.hi += 1;
        // the scanner's state moves only on a token the scanner itself emits: a demoted or for-loop `to`, `in`, `from`, `step`
        // (an ordinary word or number is the grammar's own and leaves it as it was)
        if (planted("scanlast")) {
            if (t.k == .word or t.k == .number) p.last = .word;
        } else if (t.k == .word and oneOf(t.t, &.{ "to", "in", "from", "step" })) p.last = .word;
        return t;
    }

    fn setPos(p: *Parser, at: u32) void {
        p.pos = at;
        p.peeked = null;
    }

    // ---- nodes

    fn leaf(p: *Parser, kind: []const u8, named: bool, s: u32, e: u32) Err!*Own {
        const o = try p.a.create(Own);
        o.* = .{ .kind = kind, .named = named, .start = s, .end = e, .sp = p.point(s), .ep = p.point(e), .src = p.src };
        return o;
    }

    fn tokNode(p: *Parser, t: Tok, kind: []const u8, named: bool) Err!*Own {
        const o = try p.leaf(kind, named, t.s, t.e);
        // a token the token pass rewrote answers the text the lift wrote there
        if (t.k == .punct or t.k == .word) {
            if (!std.mem.eql(u8, t.t, p.src[t.s..t.e])) o.txt = t.t;
        }
        return o;
    }

    /// consume the next token as an anonymous token of its own spelling
    fn take(p: *Parser) Err!*Own {
        const t = p.advance();
        return p.tokNode(t, t.t, false);
    }

    fn node(p: *Parser, kind: []const u8, kids: []const *Own) Err!*Own {
        const o = try p.a.create(Own);
        const s = if (kids.len > 0) kids[0].start else p.pos;
        const e = if (kids.len > 0) kids[kids.len - 1].end else p.pos;
        o.* = .{ .kind = kind, .named = true, .start = s, .end = e, .sp = p.point(s), .ep = p.point(e), .src = p.src, .kids = try p.a.dupe(*Own, kids) };
        return o;
    }

    fn field(o: *Own, f: []const u8) *Own {
        o.field = f;
        return o;
    }

    fn errorNode(p: *Parser, kids: []const *Own) Err!*Own {
        p.bad = true;
        const o = try p.node("ERROR", kids);
        o.is_error = true;
        return o;
    }

    // ---- token tests

    fn isPunct(t: Tok, x: []const u8) bool {
        return t.k == .punct and eq(t.t, x);
    }

    fn isWord(t: Tok, x: []const u8) bool {
        return t.k == .word and eq(t.t, x);
    }

    fn atPunct(p: *Parser, x: []const u8) bool {
        return isPunct(p.peek(), x);
    }

    fn atWord(p: *Parser, x: []const u8) bool {
        return isWord(p.peek(), x);
    }

    fn atWordIn(p: *Parser, set: []const []const u8) bool {
        const t = p.peek();
        return t.k == .word and oneOf(t.t, set);
    }

    /// a `(` the external scanner gives as a call's or a constructor's: on the callee's line, or on a later line while a chain is open
    fn callParen(p: *Parser) bool {
        const t = p.peek();
        if (!isPunct(t, "(") or t.semi) return false;
        if (t.nl and !(p.last == .call or p.last == .sub)) return false;
        return true;
    }

    fn subscriptOpen(p: *Parser) bool {
        const t = p.peek();
        if (!isPunct(t, "[") or t.semi) return false;
        if (t.nl and !(p.last == .call or p.last == .sub)) return false;
        return true;
    }

    // ---- the file

    fn sourceFile(p: *Parser) Err!*Own {
        var kids = std.ArrayListUnmanaged(*Own){};
        while (true) {
            const t = p.peek();
            if (t.k == .eof) break;
            try p.topLevel(&kids, .top);
        }
        const root = try p.node("source_file", kids.items);
        return root;
    }

    const Ctx = enum { top, class, body };

    /// one item of a statement list: a definition where the context takes one, a statement otherwise, with its optional comma
    fn topLevel(p: *Parser, kids: *std.ArrayListUnmanaged(*Own), ctx: Ctx) Err!void {
        const t = p.peek();
        if (t.k == .word and ctx != .body) {
            if (eq(t.t, "func") or eq(t.t, "function") or eq(t.t, "def")) {
                if (p.defAhead()) {
                    try kids.append(p.a, try p.functionDefinition());
                    return;
                }
            } else if (eq(t.t, "class")) {
                try kids.append(p.a, try p.classDefinition());
                return;
            } else if (eq(t.t, "package")) {
                try kids.append(p.a, try p.packageDefinition());
                return;
            } else if (eq(t.t, "private") and ctx == .class) {
                try kids.append(p.a, try p.privateSection());
                return;
            }
        }
        try p.statement(kids, &.{});
    }

    /// `func` followed by a name: a definition (an anonymous function is `func` followed by `(`, `{` or nothing named)
    fn defAhead(p: *Parser) bool {
        const save = p.pos;
        const sp = p.peeked;
        const shi = p.hi;
        const slast = p.last;
        defer {
            p.pos = save;
            p.peeked = sp;
            p.hi = shi;
            p.last = slast;
        }
        _ = p.advance();
        const n = p.peek();
        return n.k == .word;
    }

    fn functionDefinition(p: *Parser) Err!*Own {
        var kids = std.ArrayListUnmanaged(*Own){};
        try kids.append(p.a, try p.take());
        const nm = p.advance();
        try kids.append(p.a, field(try p.tokNode(nm, "identifier", true), "name"));
        const t = p.peek();
        if (isPunct(t, "(") and !t.nl and !t.semi) {
            // `_func_param_open`: hidden in the tree
            _ = p.advance();
            p.last = .call;
            if (!p.atPunct(")")) try kids.append(p.a, field(try p.paramList(), "parameters"));
            if (p.atPunct(")")) try kids.append(p.a, try p.take()) else return p.errorNode(kids.items);
        } else if (t.k == .word and t.ws and !t.nl and !t.semi and !t.cr and !t.cmt and !(isKeyword(t.t) and !oneOf(t.t, &.{ "to", "in", "from", "step" }))) {
            try kids.append(p.a, field(try p.paramList(), "parameters"));
            p.last = .word; // `_func_param_ident`, the scanner's
        }
        try p.funcBody(&kids);
        return p.node("function_definition", kids.items);
    }

    fn funcBody(p: *Parser, kids: *std.ArrayListUnmanaged(*Own)) Err!void {
        if (p.atPunct("{")) {
            try kids.append(p.a, try p.take());
            while (true) {
                const t = p.peek();
                if (t.k == .eof) return;
                if (isPunct(t, "}")) {
                    try kids.append(p.a, try p.take());
                    return;
                }
                try p.statement(kids, &.{});
            }
        }
        // a body without braces: statements until a definition, `end`, or what no statement starts
        while (true) {
            const t = p.peek();
            if (t.k == .eof or isPunct(t, "}")) return;
            if (t.k == .word and oneOf(t.t, &.{ "func", "function", "def", "class", "package", "private" })) return;
            if (t.k == .word and oneOf(t.t, &.{ "end", "endfunc", "endfunction" })) {
                try kids.append(p.a, try p.take());
                return;
            }
            try p.statement(kids, &.{});
        }
    }

    fn paramList(p: *Parser) Err!*Own {
        var kids = std.ArrayListUnmanaged(*Own){};
        while (true) {
            const t = p.peek();
            if (t.k != .word) break;
            const a1 = p.advance();
            const n2 = p.peek();
            if (n2.k == .word and !n2.nl) {
                const a2 = p.advance();
                const tp = try p.node("typed_parameter", &.{ field(try p.tokNode(a1, "identifier", true), "type"), field(try p.tokNode(a2, "identifier", true), "name") });
                try kids.append(p.a, tp);
            } else try kids.append(p.a, try p.tokNode(a1, "identifier", true));
            if (!p.atPunct(",")) break;
            try kids.append(p.a, try p.take());
        }
        return p.node("param_list", kids.items);
    }

    fn classDefinition(p: *Parser) Err!*Own {
        var kids = std.ArrayListUnmanaged(*Own){};
        try kids.append(p.a, try p.take());
        const nm = p.advance();
        try kids.append(p.a, field(try p.tokNode(nm, "identifier", true), "name"));
        const t = p.peek();
        if ((isWord(t, "from") and !t.nl and !t.semi and !t.cr) or isPunct(t, ":") or isPunct(t, "<")) {
            const kw = try p.take();
            const q = try p.qualifiedIdentifier();
            try kids.append(p.a, field(try p.node("class_parent", &.{ kw, q }), "parent"));
        }
        if (p.atPunct("{")) {
            try kids.append(p.a, try p.take());
            while (true) {
                const u = p.peek();
                if (u.k == .eof) break;
                if (isPunct(u, "}")) {
                    try kids.append(p.a, try p.take());
                    break;
                }
                try p.topLevel(&kids, .class);
            }
        } else {
            while (true) {
                const u = p.peek();
                if (u.k == .eof or isPunct(u, "}")) break;
                if (u.k == .word and (eq(u.t, "class") or eq(u.t, "package"))) break;
                if (u.k == .word and (eq(u.t, "endclass") or eq(u.t, "end"))) {
                    try kids.append(p.a, try p.take());
                    break;
                }
                try p.topLevel(&kids, .class);
            }
        }
        return p.node("class_definition", kids.items);
    }

    fn privateSection(p: *Parser) Err!*Own {
        var kids = std.ArrayListUnmanaged(*Own){};
        try kids.append(p.a, try p.take());
        while (true) {
            const u = p.peek();
            if (u.k == .eof or isPunct(u, "}")) break;
            if (u.k == .word and (eq(u.t, "endclass") or eq(u.t, "end") or eq(u.t, "class") or eq(u.t, "package"))) break;
            try p.topLevel(&kids, .class);
        }
        return p.node("private_section", kids.items);
    }

    fn packageDefinition(p: *Parser) Err!*Own {
        var kids = std.ArrayListUnmanaged(*Own){};
        try kids.append(p.a, try p.take());
        try kids.append(p.a, field(try p.qualifiedIdentifier(), "name"));
        if (p.atPunct("{")) {
            try kids.append(p.a, try p.take());
            while (true) {
                const u = p.peek();
                if (u.k == .eof) break;
                if (isPunct(u, "}")) {
                    try kids.append(p.a, try p.take());
                    break;
                }
                try p.topLevel(&kids, .top);
            }
        }
        return p.node("package_definition", kids.items);
    }

    fn qualifiedIdentifier(p: *Parser) Err!*Own {
        var kids = std.ArrayListUnmanaged(*Own){};
        const f = p.advance();
        try kids.append(p.a, try p.tokNode(f, "identifier", true));
        while (p.atPunct(".")) {
            const save = p.pos;
            const sp = p.peeked;
            const dot = p.advance();
            const n = p.peek();
            if (n.k != .word) {
                p.pos = save;
                p.peeked = sp;
                break;
            }
            try kids.append(p.a, try p.tokNode(dot, ".", false));
            try kids.append(p.a, try p.tokNode(p.advance(), "identifier", true));
        }
        return p.node("qualified_identifier", kids.items);
    }

    // ---- statements

    const statement_words = [_][]const u8{
        "if", "while", "for", "foreach", "do", "switch", "try", "load", "import", "see", "put", "give", "get", "return", "exit", "break",
        "loop", "continue", "bye",
    };

    /// One statement and its optional comma, appended to `kids`. `stops` are the words that end the list it stands in: a word among
    /// them is never taken here.
    fn statement(p: *Parser, kids: *std.ArrayListUnmanaged(*Own), stops: []const []const u8) Err!void {
        _ = stops;
        const st = try p.statementNode();
        try kids.append(p.a, st);
        if (p.atPunct(",")) try kids.append(p.a, try p.take());
    }

    fn statementNode(p: *Parser) Err!*Own {
        const t = p.peek();
        if (t.k == .word) {
            const w = t.t;
            if (eq(w, "if")) return p.ifStatement();
            if (eq(w, "while")) return p.whileStatement();
            if (eq(w, "for") or eq(w, "foreach")) return p.forStatement();
            if (eq(w, "do")) return p.doStatement();
            if (eq(w, "switch")) return p.switchStatement();
            if (eq(w, "try")) return p.tryStatement();
            if (eq(w, "load")) return p.loadStatement();
            if (eq(w, "import")) return p.node("import_statement", &.{ try p.take(), try p.qualifiedIdentifier() });
            if (eq(w, "see") or eq(w, "put")) return p.node("see_statement", &.{ try p.take(), try p.expression(.expr) });
            if (eq(w, "give") or eq(w, "get")) return p.giveStatement();
            if (eq(w, "return")) return p.valueStatement("return_statement", true);
            if (eq(w, "exit") or eq(w, "break")) return p.valueStatement("exit_statement", false);
            if (eq(w, "loop") or eq(w, "continue")) return p.valueStatement("loop_statement", false);
            if (eq(w, "bye")) return p.node("bye_statement", &.{try p.take()});
            if ((eq(w, "within") or eq(w, "using")) and p.blockAhead()) return p.blockStatement();
        }
        if (isPunct(t, "?")) return p.node("see_statement", &.{ try p.take(), try p.expression(.expr) });
        if (t.k == .eof) return p.errorNode(&.{});
        return p.expressionStatement();
    }

    fn expressionStatement(p: *Parser) Err!*Own {
        const t = p.peek();
        if (!p.startsExpression(t)) {
            const bad = try p.take();
            return p.errorNode(&.{bad});
        }
        const e = try p.expression(.stmt);
        // `f().`: a call that stands as the statement may end with a dot (the grammar's second form of expression_statement)
        if (eq(e.kind, "call_expression") and p.atPunct(".") and !planted("dotstmt")) return p.node("expression_statement", &.{ e, try p.take() });
        return p.node("expression_statement", &.{e});
    }

    /// the statements of a block, up to (not taking) one of `stops` or a `}`
    fn block(p: *Parser, kids: *std.ArrayListUnmanaged(*Own), stops: []const []const u8) Err!void {
        while (true) {
            const t = p.peek();
            if (t.k == .eof) return;
            if (isPunct(t, "}")) return;
            if (t.k == .word and oneOf(t.t, stops)) return;
            try p.statement(kids, stops);
        }
    }

    /// a block's closing word, or a `}` -- or nothing, when the file ends first
    fn closer(p: *Parser, kids: *std.ArrayListUnmanaged(*Own), words: []const []const u8) Err!bool {
        const t = p.peek();
        if (isPunct(t, "}") or (t.k == .word and oneOf(t.t, words))) {
            try kids.append(p.a, try p.take());
            return true;
        }
        p.bad = true;
        return false;
    }

    fn optBrace(p: *Parser, kids: *std.ArrayListUnmanaged(*Own)) Err!void {
        if (p.atPunct("{")) try kids.append(p.a, try p.take());
    }

    fn ifStatement(p: *Parser) Err!*Own {
        var kids = std.ArrayListUnmanaged(*Own){};
        try kids.append(p.a, try p.take());
        try kids.append(p.a, field(try p.expression(.simple), "condition"));
        try p.optBrace(&kids);
        const ends = [_][]const u8{ "but", "elseif", "else", "other", "ok", "end", "endif" };
        try p.block(&kids, &ends);
        while (p.atWordIn(&.{ "but", "elseif" })) {
            var ek = std.ArrayListUnmanaged(*Own){};
            try ek.append(p.a, try p.take());
            try ek.append(p.a, try p.expression(.expr));
            try p.block(&ek, &ends);
            try kids.append(p.a, try p.node("elseif_clause", ek.items));
        }
        if (p.atWordIn(&.{ "else", "other" })) {
            var ek = std.ArrayListUnmanaged(*Own){};
            try ek.append(p.a, try p.take());
            try p.block(&ek, &.{ "ok", "end", "endif" });
            try kids.append(p.a, try p.node("else_clause", ek.items));
        }
        if (!try p.closer(&kids, &.{ "ok", "end", "endif" })) return p.errorNode(kids.items);
        return p.node("if_statement", kids.items);
    }

    fn whileStatement(p: *Parser) Err!*Own {
        var kids = std.ArrayListUnmanaged(*Own){};
        try kids.append(p.a, try p.take());
        try kids.append(p.a, try p.expression(.simple));
        try p.optBrace(&kids);
        try p.block(&kids, &.{ "end", "endwhile" });
        if (!try p.closer(&kids, &.{ "end", "endwhile" })) return p.errorNode(kids.items);
        return p.node("while_statement", kids.items);
    }

    fn forStatement(p: *Parser) Err!*Own {
        var kids = std.ArrayListUnmanaged(*Own){};
        try kids.append(p.a, try p.take());
        const v = p.advance();
        try kids.append(p.a, field(try p.tokNode(v, "identifier", true), "variable"));
        if (p.atPunct("=")) {
            try kids.append(p.a, try p.take());
            try kids.append(p.a, try p.expression(.simple));
            if (p.atWord("to")) try kids.append(p.a, try p.take()) else return p.errorNode(kids.items);
            try kids.append(p.a, try p.expression(.simple));
        } else if (p.atWord("in")) {
            try kids.append(p.a, try p.take());
            try kids.append(p.a, try p.expression(.simple));
        } else return p.errorNode(kids.items);
        if (p.atWord("step")) {
            try kids.append(p.a, try p.take());
            try kids.append(p.a, try p.expression(.simple));
        }
        try p.optBrace(&kids);
        try p.block(&kids, &.{ "next", "end", "endfor" });
        if (!try p.closer(&kids, &.{ "next", "end", "endfor" })) return p.errorNode(kids.items);
        return p.node("for_statement", kids.items);
    }

    fn doStatement(p: *Parser) Err!*Own {
        var kids = std.ArrayListUnmanaged(*Own){};
        try kids.append(p.a, try p.take());
        try p.block(&kids, &.{"again"});
        if (!p.atWord("again")) return p.errorNode(kids.items);
        try kids.append(p.a, try p.take());
        try kids.append(p.a, try p.expression(.simple));
        return p.node("do_again_statement", kids.items);
    }

    fn switchStatement(p: *Parser) Err!*Own {
        var kids = std.ArrayListUnmanaged(*Own){};
        try kids.append(p.a, try p.take());
        try kids.append(p.a, try p.expression(.simple));
        try p.optBrace(&kids);
        const ends = [_][]const u8{ "on", "case", "other", "else", "off", "end", "endswitch" };
        while (p.atWordIn(&.{ "on", "case" })) {
            var ck = std.ArrayListUnmanaged(*Own){};
            try ck.append(p.a, try p.take());
            var vk = std.ArrayListUnmanaged(*Own){};
            try vk.append(p.a, try p.expression(.expr));
            while (p.atPunct(",")) {
                try vk.append(p.a, try p.take());
                try vk.append(p.a, try p.expression(.expr));
            }
            try ck.append(p.a, field(try p.node("case_values", vk.items), "values"));
            try p.block(&ck, &ends);
            try kids.append(p.a, try p.node("case_clause", ck.items));
        }
        if (p.atWordIn(&.{ "other", "else" })) {
            var ok = std.ArrayListUnmanaged(*Own){};
            try ok.append(p.a, try p.take());
            try p.block(&ok, &.{ "off", "end", "endswitch" });
            try kids.append(p.a, try p.node("other_clause", ok.items));
        }
        if (!try p.closer(&kids, &.{ "off", "end", "endswitch" })) return p.errorNode(kids.items);
        return p.node("switch_statement", kids.items);
    }

    fn tryStatement(p: *Parser) Err!*Own {
        var kids = std.ArrayListUnmanaged(*Own){};
        try kids.append(p.a, try p.take());
        try p.optBrace(&kids);
        const ends = [_][]const u8{ "catch", "finally", "done", "end", "endtry" };
        try p.block(&kids, &ends);
        var any = false;
        if (p.atWord("catch")) {
            any = true;
            try kids.append(p.a, try p.catchClause(&ends));
        }
        if (p.atWord("finally")) {
            any = true;
            var fk = std.ArrayListUnmanaged(*Own){};
            try fk.append(p.a, try p.take());
            try p.block(&fk, &.{ "done", "end", "endtry" });
            try kids.append(p.a, try p.node("finally_clause", fk.items));
        }
        if (!any) return p.errorNode(kids.items);
        if (!try p.closer(&kids, &.{ "done", "end", "endtry" })) return p.errorNode(kids.items);
        return p.node("try_statement", kids.items);
    }

    /// `catch`, its binding (`catch(e)`, or `catch e` alone on its line), and its block up to one of `ends`
    fn catchClause(p: *Parser, ends: []const []const u8) Err!*Own {
        var ck = std.ArrayListUnmanaged(*Own){};
        const kw = p.advance();
        try ck.append(p.a, try p.tokNode(kw, "catch", false));
        const t = p.peek();
        if (isPunct(t, "(")) {
            // `catch(e)`: the binding
            const save = p.pos;
            const sp = p.peeked;
            const open = try p.take();
            const id = p.peek();
            if (id.k == .word and !isKeyword(id.t)) {
                const idt = p.advance();
                if (p.atPunct(")")) {
                    try ck.append(p.a, open);
                    try ck.append(p.a, field(try p.tokNode(idt, "identifier", true), "binding"));
                    try ck.append(p.a, try p.take());
                } else {
                    p.pos = save;
                    p.peeked = sp;
                }
            } else {
                p.pos = save;
                p.peeked = sp;
            }
        } else if (t.k == .word and !t.nl and !t.semi and !isKeyword(t.t)) {
            // `catch e` (v0.37, D52 rung 2): the name on catch's own line, standing alone, is the binding -- the lift gives it
            // the parentheses of `catch(e)`; read here directly
            const save = p.pos;
            const sp = p.peeked;
            const slast = p.last;
            const shi = p.hi;
            const st = try p.statementNode();
            if (eq(st.kind, "expression_statement") and st.kids.len == 1 and eq(st.kids[0].kind, "identifier") and !p.atPunct(",")) {
                const id = st.kids[0];
                try ck.append(p.a, try p.leaf("(", false, id.start, id.start));
                try ck.append(p.a, field(id, "binding"));
                try ck.append(p.a, try p.leaf(")", false, id.end, id.end));
            } else {
                p.pos = save;
                p.peeked = sp;
                p.last = slast;
                p.hi = shi;
            }
        }
        try p.block(&ck, ends);
        return p.node("catch_clause", ck.items);
    }

    /// `within $g = v` or `using name = v` on one line (D52 rung 3): a block the lift rewrites onto `try within $g = v ... finally end`
    fn blockAhead(p: *Parser) bool {
        const save = p.pos;
        const sp = p.peeked;
        const shi = p.hi;
        const slast = p.last;
        defer {
            p.pos = save;
            p.peeked = sp;
            p.hi = shi;
            p.last = slast;
        }
        const w = p.advance();
        const n = p.peek();
        if (n.k != .word or n.nl or n.semi) return false;
        _ = p.advance();
        const e = p.peek();
        _ = w;
        return isPunct(e, "=") and !e.nl;
    }

    fn blockStatement(p: *Parser) Err!*Own {
        var kids = std.ArrayListUnmanaged(*Own){};
        const w = p.peek();
        try kids.append(p.a, try p.leaf("try", false, w.s, w.s));
        // the word, a statement of its own, then its header
        const wt = p.advance();
        try kids.append(p.a, try p.node("expression_statement", &.{try p.tokNode(wt, "identifier", true)}));
        try p.statement(&kids, &.{});
        try p.block(&kids, if (planted("withincatch")) &.{ "end", "done" } else &.{ "end", "done", "catch" });
        // a `catch` the block holds is the catch of the try the lift writes
        if (p.atWord("catch")) try kids.append(p.a, try p.catchClause(&.{ "end", "done" }));
        const t = p.peek();
        if (!(t.k == .word and (eq(t.t, "end") or eq(t.t, "done")))) return p.errorNode(kids.items);
        try kids.append(p.a, try p.node("finally_clause", &.{try p.leaf("finally", false, t.s, t.s)}));
        try kids.append(p.a, try p.take());
        return p.node("try_statement", kids.items);
    }

    fn loadStatement(p: *Parser) Err!*Own {
        var kids = std.ArrayListUnmanaged(*Own){};
        try kids.append(p.a, try p.take());
        if (p.atWordIn(&.{ "package", "again" })) try kids.append(p.a, try p.take());
        const t = p.peek();
        if (t.k != .string) return p.errorNode(kids.items);
        try kids.append(p.a, try p.stringNode());
        return p.node("load_statement", kids.items);
    }

    fn giveStatement(p: *Parser) Err!*Own {
        const kw = try p.take();
        const e = try p.expression(.give);
        return p.node("give_statement", &.{ kw, e });
    }

    /// `return`, `exit`, `loop`: the word alone, or with a value (`return` may take `&` before it)
    fn valueStatement(p: *Parser, kind: []const u8, amp: bool) Err!*Own {
        var kids = std.ArrayListUnmanaged(*Own){};
        try kids.append(p.a, try p.take());
        if (amp and p.atPunct("&")) try kids.append(p.a, try p.take());
        const t = p.peek();
        if (p.startsExpression(t) and !(t.k == .word and isClosingWord(t.t))) try kids.append(p.a, try p.expression(.simple));
        return p.node(kind, kids.items);
    }

    // ---- expressions

    const Mode = enum {
        /// `_expression`: `=` is equality; a compound assignment is an assignment
        expr,
        /// `_stmt_expression`: the statement's own `=` is an assignment
        stmt,
        /// `_simple_expression`: no assignment, no `{` after the value
        simple,
        /// `_rhs_expression`
        rhs,
        /// what `give` takes: a name, a member, a subscript
        give,
    };

    fn isClosingWord(w: []const u8) bool {
        return oneOf(w, &.{ "end", "ok", "next", "off", "done", "again", "else", "elseif", "but", "other", "catch", "finally", "case", "on", "endif", "endwhile", "endfor", "endswitch", "endtry", "endfunc", "endfunction", "endclass", "endpackage" });
    }

    fn startsExpression(p: *Parser, t: Tok) bool {
        _ = p;
        switch (t.k) {
            .word => {
                if (!isKeyword(t.t)) return true;
                return oneOf(t.t, &.{ "new", "call", "not", "self", "this", "super", "true", "false", "null", "func", "function", "def", "from" }) or
                    !oneOf(t.t, &.{ "if", "while", "for", "foreach", "do", "switch", "try", "load", "import", "see", "put", "give", "get", "return", "exit", "break", "loop", "continue", "bye", "class", "package", "private", "and", "or" });
            },
            .number, .string => return true,
            .punct => return oneOf(t.t, &.{ "(", "[", ":", "-", "+", "~", "!" }),
            else => return false,
        }
    }

    fn assignOp(t: Tok) bool {
        return t.k == .punct and oneOf(t.t, &.{ "=", "+=", "-=", "*=", "/=", "%=", "&=", "|=", "^=", "<<=", ">>=", "**=", "^^=" });
    }

    /// The precedence of a binary operator, as grammar.js's PREC names it; 0 for no binary operator.
    fn binPrec(t: Tok) u8 {
        if (t.k == .word) {
            if (eq(t.t, "or")) return 2;
            if (eq(t.t, "and")) return 3;
            return 0;
        }
        if (t.k != .punct) return 0;
        const o = t.t;
        if (eq(o, "||")) return 2;
        if (eq(o, "&&")) return 3;
        if (eq(o, "=") or eq(o, "!=")) return 5;
        if (eq(o, "<") or eq(o, ">") or eq(o, "<=") or eq(o, ">=")) return 6;
        if (eq(o, "|") or eq(o, "^")) return 7;
        if (eq(o, "&")) return 9;
        if (eq(o, "<<") or eq(o, ">>")) return 10;
        if (eq(o, "+") or eq(o, "-")) return 11;
        if (eq(o, "*") or eq(o, "/") or eq(o, "%") or eq(o, "**") or eq(o, "^^")) return 12;
        if (eq(o, ":")) return 13;
        return 0;
    }

    fn expression(p: *Parser, mode: Mode) Err!*Own {
        if (mode == .give) return p.postfixChain(try p.primary(.give), .give);
        var lhs = try p.binary(0, mode);
        if (mode == .stmt or mode == .expr) {
            const t = p.peek();
            if (assignOp(t) and (mode == .stmt or !eq(t.t, "="))) {
                const op = try p.take();
                const rhs = try p.binary(0, .rhs);
                lhs = try p.node("assignment_expression", &.{ lhs, op, rhs });
            }
        }
        return lhs;
    }

    /// binary operators of precedence above `min`, left-associative; at a statement's top `=` is no operator (it assigns)
    fn binary(p: *Parser, min: u8, mode: Mode) Err!*Own {
        var lhs = try p.unary(mode);
        while (true) {
            const t = p.peek();
            const pr = binPrec(t);
            if (pr == 0 or pr <= min) break;
            if (mode == .stmt and min == 0 and eq(t.t, "=")) break;
            const op = try p.take();
            const rhs = try p.binary(pr, if (mode == .stmt) .rhs else mode);
            lhs = try p.node("binary_expression", &.{ lhs, op, rhs });
        }
        return lhs;
    }

    fn unary(p: *Parser, mode: Mode) Err!*Own {
        const t = p.peek();
        if ((t.k == .punct and oneOf(t.t, &.{ "-", "+", "~", "!" })) or isWord(t, "not")) {
            const op = try p.take();
            const operand = try p.unary(if (mode == .stmt) .expr else mode);
            return p.node("unary_expression", &.{ op, operand });
        }
        return p.postfixChain(try p.primary(mode), mode);
    }

    fn primary(p: *Parser, mode: Mode) Err!*Own {
        const t = p.peek();
        switch (t.k) {
            .number => return p.tokNode(p.advance(), "number", true),
            .string => return p.stringNode(),
            .word => {
                const w = t.t;
                if (eq(w, "self") or eq(w, "this")) return p.node("self", &.{try p.take()});
                if (eq(w, "super")) return p.node("super", &.{try p.take()});
                if (eq(w, "true") or eq(w, "false")) return p.node("boolean", &.{try p.take()});
                if (eq(w, "null")) return p.node("null", &.{try p.take()});
                if (eq(w, "new")) return p.newExpression();
                if (eq(w, "call")) {
                    const kw = try p.take();
                    if (p.atPunct("{")) return p.node("call_keyword_expression", &.{ kw, try p.braceBlock() });
                    return p.node("call_keyword_expression", &.{ kw, try p.expression(.expr) });
                }
                if (eq(w, "func") or eq(w, "function") or eq(w, "def")) return p.anonymousFunction();
                return p.tokNode(p.advance(), "identifier", true);
            },
            .punct => {
                if (eq(t.t, "(")) {
                    var kids = std.ArrayListUnmanaged(*Own){};
                    try kids.append(p.a, try p.take());
                    if (!p.atPunct(")")) try kids.append(p.a, try p.expression(.expr));
                    if (!try p.closePunct(&kids, ")")) return p.errorNode(kids.items);
                    return p.node("parenthesized_expression", kids.items);
                }
                if (eq(t.t, "[")) return p.listLiteral();
                if (eq(t.t, ":")) {
                    const colon = try p.take();
                    const n = p.peek();
                    if (n.k == .number) return p.node("symbol", &.{ colon, try p.tokNode(p.advance(), "number", true) });
                    if (n.k == .word) return p.node("symbol", &.{ colon, try p.tokNode(p.advance(), "identifier", true) });
                    return p.errorNode(&.{colon});
                }
            },
            else => {},
        }
        _ = mode;
        const bad = try p.take();
        return p.errorNode(&.{bad});
    }

    fn closePunct(p: *Parser, kids: *std.ArrayListUnmanaged(*Own), x: []const u8) Err!bool {
        if (p.atPunct(x)) {
            try kids.append(p.a, try p.take());
            return true;
        }
        return false;
    }

    fn calleeKind(k: []const u8) bool {
        return oneOf(k, &.{ "identifier", "member_expression", "subscript_expression", "call_expression" });
    }

    fn memberBase(k: []const u8) bool {
        return oneOf(k, &.{ "identifier", "member_expression", "subscript_expression", "call_expression", "brace_expression", "new_with_parens", "parenthesized_expression", "self", "super" });
    }

    fn subscriptBase(k: []const u8) bool {
        return oneOf(k, &.{ "identifier", "member_expression", "subscript_expression", "call_expression", "new_expression", "self", "super" });
    }

    /// calls, members, subscripts, `{ ... }` after a value, `++` and `--`
    fn postfixChain(p: *Parser, base: *Own, mode: Mode) Err!*Own {
        var e = base;
        while (true) {
            const t = p.peek();
            if (isPunct(t, ".") and memberBase(e.kind)) {
                const save = p.pos;
                const sp = p.peeked;
                const dot = p.advance();
                const n = p.peek();
                if (n.k == .word) {
                    if (eq(e.kind, "new_expression")) e.kind = "new_with_parens";
                    e = try p.node("member_expression", &.{ e, try p.tokNode(dot, ".", false), try p.tokNode(p.advance(), "identifier", true) });
                    continue;
                }
                if (n.k == .string) {
                    e = try p.node("member_expression", &.{ e, try p.tokNode(dot, ".", false), try p.stringNode() });
                    continue;
                }
                p.pos = save;
                p.peeked = sp;
                break;
            }
            if (isPunct(t, ".") and eq(e.kind, "new_expression") and e.kids.len > 0 and isPunct2(e.kids[e.kids.len - 1], ")")) {
                e.kind = "new_with_parens";
                continue;
            }
            if (mode == .give) {
                if (p.subscriptOpen() and subscriptBase(e.kind)) {
                    e = try p.subscript(e);
                    continue;
                }
                break;
            }
            if (p.callParen() and calleeKind(e.kind)) {
                var kids = std.ArrayListUnmanaged(*Own){};
                try kids.append(p.a, e);
                try kids.append(p.a, try p.take());
                p.last = .call;
                if (!p.atPunct(")")) try kids.append(p.a, try p.arguments());
                if (!try p.closePunct(&kids, ")")) return p.errorNode(kids.items);
                e = try p.node("call_expression", kids.items);
                continue;
            }
            if (p.subscriptOpen() and subscriptBase(e.kind)) {
                e = try p.subscript(e);
                continue;
            }
            if ((isPunct(t, "++") or isPunct(t, "--")) and oneOf(e.kind, &.{ "identifier", "member_expression", "subscript_expression" })) {
                e = try p.node("postfix_expression", &.{ e, try p.take() });
                continue;
            }
            if (isPunct(t, "{") and !t.head and mode != .simple) {
                var kids = std.ArrayListUnmanaged(*Own){};
                try kids.append(p.a, e);
                try kids.append(p.a, try p.take());
                try p.block(&kids, &.{});
                if (!try p.closePunct(&kids, "}")) return p.errorNode(kids.items);
                e = try p.node("brace_expression", kids.items);
                continue;
            }
            break;
        }
        return e;
    }

    fn isPunct2(o: *Own, x: []const u8) bool {
        return !o.named and eq(o.kind, x);
    }

    fn subscript(p: *Parser, base: *Own) Err!*Own {
        // `_subscript_open`: hidden in the tree
        _ = p.advance();
        p.last = .sub;
        var kids = std.ArrayListUnmanaged(*Own){};
        try kids.append(p.a, base);
        try kids.append(p.a, try p.expression(.expr));
        if (!try p.closePunct(&kids, "]")) return p.errorNode(kids.items);
        return p.node("subscript_expression", kids.items);
    }

    fn arguments(p: *Parser) Err!*Own {
        var kids = std.ArrayListUnmanaged(*Own){};
        try kids.append(p.a, try p.expression(.expr));
        while (p.atPunct(",")) {
            try kids.append(p.a, try p.take());
            try kids.append(p.a, try p.expression(.expr));
        }
        return p.node("arguments", kids.items);
    }

    fn listLiteral(p: *Parser) Err!*Own {
        var kids = std.ArrayListUnmanaged(*Own){};
        try kids.append(p.a, try p.take());
        while (!p.atPunct("]")) {
            const t = p.peek();
            if (t.k == .eof) return p.errorNode(kids.items);
            try kids.append(p.a, try p.listItem());
            if (!p.atPunct(",")) break;
            try kids.append(p.a, try p.take());
        }
        if (!try p.closePunct(&kids, "]")) return p.errorNode(kids.items);
        return p.node("list_literal", kids.items);
    }

    /// `key = value` in a list is a hash pair when the key is a name, a symbol or a text
    fn listItem(p: *Parser) Err!*Own {
        const t = p.peek();
        const keyish = (t.k == .word and !isKeyword(t.t)) or t.k == .string or isPunct(t, ":");
        if (keyish) {
            const save = p.pos;
            const sp = p.peeked;
            const shi = p.hi;
            const slast = p.last;
            const ncom = p.comments.items.len;
            const supto = p.comment_upto;
            const key = if (isPunct(t, ":")) try p.primary(.expr) else if (t.k == .word) try p.tokNode(p.advance(), "identifier", true) else try p.stringNode();
            if (p.atPunct("=") and (eq(key.kind, "symbol") or eq(key.kind, "identifier") or eq(key.kind, "string"))) {
                const op = try p.take();
                const v = try p.expression(.expr);
                return p.node("hash_pair", &.{ key, op, v });
            }
            p.pos = save;
            p.peeked = sp;
            p.hi = shi;
            p.last = slast;
            p.comments.shrinkRetainingCapacity(ncom);
            p.comment_upto = supto;
        }
        return p.expression(.expr);
    }

    fn newExpression(p: *Parser) Err!*Own {
        var kids = std.ArrayListUnmanaged(*Own){};
        try kids.append(p.a, try p.take());
        if (p.atWord("from")) try kids.append(p.a, try p.take());
        try kids.append(p.a, try p.qualifiedIdentifier());
        if (p.callParen()) {
            try kids.append(p.a, try p.take());
            p.last = .call;
            if (!p.atPunct(")")) try kids.append(p.a, try p.arguments());
            if (!try p.closePunct(&kids, ")")) return p.errorNode(kids.items);
        } else if (p.atPunct("{") and !p.peek().head) {
            try kids.append(p.a, try p.take());
            try p.block(&kids, &.{});
            if (!try p.closePunct(&kids, "}")) return p.errorNode(kids.items);
        }
        return p.node("new_expression", kids.items);
    }

    fn braceBlock(p: *Parser) Err!*Own {
        var kids = std.ArrayListUnmanaged(*Own){};
        try kids.append(p.a, try p.take());
        try p.block(&kids, &.{});
        if (!try p.closePunct(&kids, "}")) return p.errorNode(kids.items);
        return p.node("brace_block", kids.items);
    }

    fn anonymousFunction(p: *Parser) Err!*Own {
        var kids = std.ArrayListUnmanaged(*Own){};
        try kids.append(p.a, try p.take());
        if (p.atPunct("(")) {
            try kids.append(p.a, try p.take());
            if (!p.atPunct(")")) try kids.append(p.a, try p.paramList());
            if (!try p.closePunct(&kids, ")")) return p.errorNode(kids.items);
        } else if (p.peek().k == .word) {
            try kids.append(p.a, try p.paramList());
        }
        if (!p.atPunct("{")) return p.errorNode(kids.items);
        try kids.append(p.a, try p.take());
        try p.block(&kids, &.{});
        if (!try p.closePunct(&kids, "}")) return p.errorNode(kids.items);
        return p.node("anonymous_function", kids.items);
    }

    /// a text: its two quotes, its content hidden as the grammar hides it
    fn stringNode(p: *Parser) Err!*Own {
        const t = p.peek();
        if (t.k != .string) {
            const bad = try p.take();
            return p.errorNode(&.{bad});
        }
        _ = p.advance();
        const q = t.t[0..1];
        return p.node("string", &.{ try p.leaf(q, false, t.s, t.s + 1), try p.leaf(q, false, t.e - 1, t.e) });
    }
};

// ---------------------------------------------------------------- after the parse

/// Ring's `not` (C-32): the lift's rewrite, made on this tree -- a `not` that leads a chain of tighter operators takes the chain
/// as its operand, in parentheses the lift puts in (zero-wide here).
fn isNot(n: *Own) bool {
    if (!eq(n.kind, "unary_expression")) return false;
    for (n.kids) |k| {
        if (k.named) continue;
        return eq(k.kind, "not") or eq(k.kind, "!");
    }
    return false;
}

fn opOf(n: *Own) []const u8 {
    for (n.kids) |k| if (!k.named) return k.kind;
    return "";
}

fn isChain(n: *Own) bool {
    const binary = eq(n.kind, "binary_expression");
    if (!binary and !eq(n.kind, "assignment_expression")) return false;
    if (namedCount(n) < 2) return false;
    const op = opOf(n);
    if (binary) return !(eq(op, "and") or eq(op, "or") or eq(op, "&&") or eq(op, "||"));
    return eq(op, "=");
}

fn namedCount(n: *Own) usize {
    var c: usize = 0;
    for (n.kids) |k| {
        if (k.named) c += 1;
    }
    return c;
}

fn firstOperand(n: *Own) ?*Own {
    for (n.kids) |k| {
        if (k.named and !eq(k.kind, "comment")) return k;
    }
    return null;
}

fn hasEquals(n: *Own, depth: u32) bool {
    if (depth > 64) return true;
    if (eq(n.kind, "assignment_expression")) return true;
    if (!eq(n.kind, "binary_expression")) return false;
    for (n.kids) |k| {
        if (!k.named) {
            if (eq(k.kind, "=")) return true;
        } else if (hasEquals(k, depth + 1)) return true;
    }
    return false;
}

fn startsLine(src: []const u8, at: u32) bool {
    var i = at;
    while (i > 0) {
        i -= 1;
        const ch = src[i];
        if (ch == '\n') return true;
        if (ch != ' ' and ch != '\t' and ch != '\r') return false;
    }
    return true;
}

const Tree = struct { a: std.mem.Allocator, src: []const u8, lines: []const u32 };

fn pointIn(lines: []const u32, at: u32) ts.Point {
    var lo: usize = 0;
    var hi: usize = lines.len;
    while (hi - lo > 1) {
        const mid = (lo + hi) / 2;
        if (lines[mid] <= at) lo = mid else hi = mid;
    }
    return .{ .row = @intCast(lo), .col = at - lines[lo] };
}

/// The first `not` in document order that leads a chain gets the chain; true when one was rewritten (the walk then starts again
/// on the tree it changed).
fn liftNots(t: Tree, n: *Own, path: *std.ArrayListUnmanaged(*Own)) Err!bool {
    if (n.named and path.items.len > 0 and isNot(n) and !n.has_error) {
        if (try notSite(t, n, path.items)) return true;
    }
    try path.append(t.a, n);
    defer _ = path.pop();
    for (n.kids) |k| {
        if (try liftNots(t, k, path)) return true;
    }
    return false;
}

fn notSite(t: Tree, u: *Own, path: []const *Own) Err!bool {
    var top = path.len - 1;
    if (!isChain(path[top])) return false;
    const first = firstOperand(path[top]) orelse return false;
    if (first != u) return false;
    while (top > 0) {
        const g = path[top - 1];
        if (!isChain(g)) break;
        const f = firstOperand(g) orelse break;
        if (f != path[top]) break;
        top -= 1;
    }
    const chain = path[top];
    if (chain.has_error) return false;
    if (top > 0 and eq(path[top - 1].kind, "expression_statement") and startsLine(t.src, chain.start) and hasEquals(chain, 0)) return false;
    if (eq(chain.kind, "assignment_expression")) return false; // the statement's assignment: left to the twin to name
    const x = firstOperand(u) orelse return false;
    // the chain, its leftmost `not` replaced by the not's operand
    var i = path.len - 1;
    var child: *Own = x;
    var orig: *Own = u;
    while (true) {
        const c = path[i];
        const kids = try t.a.dupe(*Own, c.kids);
        for (kids) |*k| {
            if (k.* == orig) k.* = child;
        }
        const nc = try t.a.create(Own);
        nc.* = c.*;
        nc.kids = kids;
        nc.start = kids[0].start;
        nc.sp = pointIn(t.lines, nc.start);
        if (i == top and !planted("notfield")) nc.field = null; // inside the parenthesis now: the field stays with what stands in the chain's place
        orig = c;
        child = nc;
        if (i == top) break;
        i -= 1;
    }
    // `not` ( chain )
    const open = try t.a.create(Own);
    open.* = .{ .kind = "(", .named = false, .start = x.start, .end = x.start, .sp = pointIn(t.lines, x.start), .ep = pointIn(t.lines, x.start), .src = t.src };
    const close = try t.a.create(Own);
    close.* = .{ .kind = ")", .named = false, .start = chain.end, .end = chain.end, .sp = pointIn(t.lines, chain.end), .ep = pointIn(t.lines, chain.end), .src = t.src };
    const paren = try t.a.create(Own);
    paren.* = .{ .kind = "parenthesized_expression", .named = true, .start = x.start, .end = chain.end, .sp = open.sp, .ep = close.ep, .src = t.src, .kids = try t.a.dupe(*Own, &.{ open, child, close }) };
    // the unary, now over the parenthesis, stands where the chain stood
    const nu = try t.a.create(Own);
    nu.* = u.*;
    const ukids = try t.a.dupe(*Own, u.kids);
    for (ukids) |*k| {
        if (k.* == x) k.* = paren;
    }
    nu.kids = ukids;
    nu.end = chain.end;
    nu.ep = close.ep;
    if (!planted("notfield")) nu.field = chain.field;
    const holder = if (top > 0) path[top - 1] else return false;
    for (holder.kids) |*k| {
        if (k.* == chain) k.* = nu;
    }
    return true;
}

/// Comments are extras: each goes in the deepest node that holds tokens on both its sides, among that node's children, as
/// tree-sitter places them.
fn placeComments(a: std.mem.Allocator, root: *Own, comments: []const *Own) Err!void {
    if (comments.len == 0) return;
    var by = std.AutoArrayHashMapUnmanaged(*Own, std.ArrayListUnmanaged(*Own)){};
    for (comments) |c| {
        var n = root;
        while (true) {
            var dive: ?*Own = null;
            for (n.kids) |k| {
                if (k.kids.len > 0 and k.start <= c.start and c.end <= k.end) {
                    dive = k;
                    break;
                }
                if (k.start >= c.end) break;
            }
            if (dive) |d| n = d else break;
        }
        const g = try by.getOrPut(a, n);
        if (!g.found_existing) g.value_ptr.* = .{};
        try g.value_ptr.append(a, c);
    }
    var it = by.iterator();
    while (it.next()) |en| {
        const at = en.key_ptr.*;
        const add = en.value_ptr.items;
        var merged = std.ArrayListUnmanaged(*Own){};
        var ai: usize = 0;
        for (at.kids) |k| {
            while (ai < add.len and add[ai].end <= k.start) : (ai += 1) try merged.append(a, add[ai]);
            try merged.append(a, k);
        }
        while (ai < add.len) : (ai += 1) try merged.append(a, add[ai]);
        at.kids = merged.items;
    }
}

/// parents, places among siblings, the named children, and whether an error is under each node
fn finish(a: std.mem.Allocator, n: *Own) Err!bool {
    var nk = std.ArrayListUnmanaged(*Own){};
    var err = n.is_error or n.missing;
    for (n.kids, 0..) |k, i| {
        k.parent = n;
        k.at = @intCast(i);
        if (k.named) {
            k.nat = @intCast(nk.items.len);
            try nk.append(a, k);
        }
        if (try finish(a, k)) err = true;
    }
    n.nkids = nk.items;
    n.has_error = err;
    return err;
}

/// A statement or an expression written in its own text, parsed by this parser, each of its nodes placed at `at` in the file for
/// the twin (the lift puts the text in there).
fn snippet(a: std.mem.Allocator, text: []const u8, at: u32) Err!*Own {
    const t = try parseInner(a, text, "of-check");
    const root = t.own.?;
    const st = root.kids[0];
    setTwin(st, .{ at, at });
    return st;
}

fn setTwin(n: *Own, at: [2]u32) void {
    n.twin = at;
    for (n.kids) |k| setTwin(k, at);
}

/// v0.71 (lift.zig, findOf): a parameter `of` a language is checked where the body begins -- `HaroOfGiven(name, "lang", "name")`,
/// after the brace the lift gives the header -- and an answer `of` a language around what each `return` gives, `HaroOfAnswer(value,
/// "lang", "fname")`. Answers whether the tree changed.
fn ofChecks(a: std.mem.Allocator, root: *Own, ofs: []const lift.OfMark) Err!bool {
    var changed = false;
    try ofWalk(a, root, ofs, &changed);
    return changed;
}

fn ofWalk(a: std.mem.Allocator, n: *Own, ofs: []const lift.OfMark, changed: *bool) Err!void {
    if (eq(n.kind, "function_definition")) {
        var fname: []const u8 = "?";
        for (n.kids) |k| {
            if (k.field) |f| if (eq(f, "name")) {
                fname = k.src[k.start..k.end];
            };
        }
        for (ofs) |m| {
            if (m.row != n.sp.row) continue;
            if (m.name.len == 0) {
                try ofReturns(a, n, true, m.lang, fname, changed);
                continue;
            }
            for (n.kids, 0..) |k, i| {
                if (k.named or !eq(k.kind, "{")) continue;
                const text = try std.fmt.allocPrint(a, "HaroOfGiven({s}, \"{s}\", \"{s}\")", .{ m.name, m.lang, m.name });
                const st = try snippet(a, text, k.end);
                var kids = std.ArrayListUnmanaged(*Own){};
                try kids.appendSlice(a, n.kids[0 .. i + 1]);
                try kids.append(a, st);
                try kids.appendSlice(a, n.kids[i + 1 ..]);
                n.kids = kids.items;
                changed.* = true;
                break;
            }
        }
    }
    for (n.kids) |k| {
        if (k.named) try ofWalk(a, k, ofs, changed);
    }
}

fn ofReturns(a: std.mem.Allocator, n: *Own, top: bool, lang: []const u8, fname: []const u8, changed: *bool) Err!void {
    if (!top and eq(n.kind, "function_definition")) return;
    if (eq(n.kind, "return_statement") and n.nkids.len > 0) {
        // the value, in `HaroOfAnswer(<value>, "lang", "fname")`: the call written in its own text, the value put in its place
        const first = n.nkids[0];
        const last = n.nkids[n.nkids.len - 1];
        if (first != last) return;
        const text = try std.fmt.allocPrint(a, "HaroOfAnswer(x, \"{s}\", \"{s}\")", .{ lang, fname });
        const st = try snippet(a, text, first.start);
        const call = st.kids[0];
        // the arguments: `x`, a comma and a text before the value's end; the rest after it
        const args = call.kids[2];
        args.kids[0] = first;
        for (args.kids[1..]) |k| setTwin(k, .{ first.end, first.end });
        call.kids[3].twin = .{ first.end, first.end };
        args.twin = .{ first.start, first.end };
        call.twin = .{ first.start, first.end };
        for (n.kids) |*k| {
            if (k.* == first) k.* = call;
        }
        changed.* = true;
        return;
    }
    for (n.kids) |k| {
        if (k.named) try ofReturns(a, k, false, lang, fname, changed);
    }
}

fn lineStarts(a: std.mem.Allocator, src: []const u8) Err![]const u32 {
    var l = std.ArrayListUnmanaged(u32){};
    try l.append(a, 0);
    for (src, 0..) |ch, i| {
        if (ch == '\n') try l.append(a, @intCast(i + 1));
    }
    return l.items;
}

/// Parse a .haro file's text (after the loader's `languageSugar`). `name` is the file's path, under which the token pass keeps
/// its marks and its fault for the compiler.
pub fn parseHaro(alloc: std.mem.Allocator, text: []const u8, name: []const u8) ts.Tree {
    return parseInner(alloc, text, name) catch {
        const root = alloc.create(Own) catch @panic("out of memory");
        root.* = .{ .kind = "ERROR", .named = true, .start = 0, .end = @intCast(text.len), .sp = .{ .row = 0, .col = 0 }, .ep = .{ .row = 0, .col = 0 }, .src = text, .is_error = true, .has_error = true };
        return .{ .raw = null, .src = text, .own = root };
    };
}

fn parseInner(alloc: std.mem.Allocator, text: []const u8, name: []const u8) Err!ts.Tree {
    var p = Parser{ .a = alloc, .src = text, .name = name };
    p.lines = try lineStarts(alloc, text);
    // a UTF-8 byte order mark before the first token is no token (the grammar's lexer passes over it)
    if (std.mem.startsWith(u8, text, "\xEF\xBB\xBF") and !planted("bom")) p.pos = 3;
    if (if (planted("plan")) null else lift.haroPlan(alloc, text, name)) |pl| {
        p.heads = pl.heads;
        for (pl.ends) |x| try p.acts.put(alloc, x, .end_brace);
        for (pl.prints) |x| try p.acts.put(alloc, x, .print_q);
        for (pl.elses) |x| try p.acts.put(alloc, x, .else_or);
        for (pl.records) |x| try p.acts.put(alloc, x, .record_class);
        for (pl.maybes) |x| try p.acts.put(alloc, x, .maybe_blank);
        for (pl.map_commas) |x| try p.acts.put(alloc, x, .map_comma);
        for (pl.map_blanks) |x| try p.acts.put(alloc, x, .map_blank);
        for (pl.tos) |x| try p.acts.put(alloc, x, .range_to);
        for (pl.blanks) |x| {
            // the span's first byte of code: a name, or the default's `=`
            var at = x[0];
            while (at < x[1] and (text[at] == ' ' or text[at] == '\t')) at += 1;
            try p.skips.put(alloc, at, x[1]);
            if (text[at] != '=') try p.acts.put(alloc, at, .skip);
        }
    }
    const root = try p.sourceFile();
    // the comments past the last statement
    _ = p.peek();
    if (!planted("comments")) try placeComments(alloc, root, p.comments.items);
    if (root.kids.len > 0) {
        root.start = root.kids[0].start;
        root.sp = p.point(root.start);
    }
    root.end = @intCast(text.len);
    root.ep = p.point(root.end);
    _ = try finish(alloc, root);
    // v0.71: the checks `of` asks for (lift.zig, findOf)
    if (lift.of_marks.get(name)) |ofs| {
        if (try ofChecks(alloc, root, ofs)) _ = try finish(alloc, root);
    }
    // Ring's `not`, as the lift reads it: one level a pass, as the lift's passes
    if (!planted("notlift") and (std.ascii.indexOfIgnoreCase(text, "not") != null or std.mem.indexOfScalar(u8, text, '!') != null)) {
        const t = Tree{ .a = alloc, .src = text, .lines = p.lines };
        var sites: u32 = 0;
        while (sites < 4096) : (sites += 1) {
            var path = std.ArrayListUnmanaged(*Own){};
            if (!try liftNots(t, root, &path)) break;
            _ = try finish(alloc, root);
        }
    }
    return .{ .raw = null, .src = text, .own = root };
}
