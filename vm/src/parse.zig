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
//! It reads every .haro file since v0.93 (P3), what it cannot read refused by name (P2); `HARO_PARSER=old` reads them through the
//! vendored grammar and the lift, and `haro twin` compares the two trees.

const std = @import("std");
const ts = @import("ts.zig");
const lift = @import("lift.zig");

const Own = ts.Own;

/// The courts' plants (spike/p1/plants.py, spike/p2/plants.py): HARO_P1_PLANT names one protection of this parser to switch off, so that the court must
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

/// Does this parser read .haro files? Yes since v0.93 (P3); `HARO_PARSER=old` reads them with the vendored grammar and the lift.
pub fn enabled() bool {
    if (!ts.grammar) return true;
    const S = struct {
        var on: ?bool = null;
    };
    return S.on orelse {
        const v = std.process.getEnvVarOwned(std.heap.page_allocator, "HARO_PARSER") catch "";
        S.on = !std.mem.eql(u8, v, "old");
        return S.on.?;
    };
}

/// Is a parser named for this run (HARO_PARSER)?
pub fn chosen() bool {
    const v = std.process.getEnvVarOwned(std.heap.page_allocator, "HARO_PARSER") catch return false;
    defer std.heap.page_allocator.free(v);
    return v.len > 0;
}

/// The file a program loads first, as it writes it, when that is its first statement; null for any other. A program's first
/// statement says whether a kept library stands under it, and that is asked before the program is parsed.
pub fn firstLoad(src: []const u8) ?[]const u8 {
    var i: usize = if (std.mem.startsWith(u8, src, "\xEF\xBB\xBF")) 3 else 0;
    while (i < src.len) {
        const ch = src[i];
        const two = i + 1 < src.len and ch == '/';
        if (ch == ' ' or ch == '\t' or ch == '\r' or ch == '\n') {
            i += 1;
        } else if (ch == '#' or (two and src[i + 1] == '/')) {
            i = std.mem.indexOfScalarPos(u8, src, i, '\n') orelse return null;
        } else if (two and src[i + 1] == '*') {
            i = (std.mem.indexOfPos(u8, src, i + 2, "*/") orelse return null) + 2;
        } else break;
    }
    if (!std.mem.startsWith(u8, src[i..], "load")) return null;
    i += 4;
    while (i < src.len and (src[i] == ' ' or src[i] == '\t')) i += 1;
    if (i >= src.len) return null;
    const q = src[i];
    if (q != '"' and q != '\'' and q != '`') return null;
    const e = std.mem.indexOfScalarPos(u8, src, i + 1, q) orelse return null;
    return if (e > i + 1) src[i + 1 .. e] else null;
}

// ---------------------------------------------------------------- the refusals (P2)
//
// What this parser cannot read it refuses by name, at its line: the first form that goes wrong, in Haro's words, with what was written.
// The program does not run (lift.faults: the compiler refuses its first statement, as it does for a definition without its `end`), and
// `haro check` gives the one line. Reading stops there: nothing after a form that was not read can be read for certain.

const W_VALUE = "a value is missing after this; written";
const W_CLOSED = "this bracket is never closed; written";
const W_COMMA = "a comma is missing before this; written";
const W_SECOND = "parentheses hold one value, and this is a second; written";
const W_INDEX = "an index is one value, and this is a second; written";
const W_STRAY = "this bracket closes nothing; written";
const W_BLOCK = "a block ends with `end`, and this one has none; written";
const W_AGAIN = "a `do` ends with `again` and its condition, and this one does not; written";
const W_TRY = "a `try` has a `catch` or a `finally`, and this one has neither; written";
const W_FOR = "a `for` is written `for iN = 1 to 10` or `for xItem in vItems`; written";
const W_CLAUSE = "this word belongs to a block, and none it belongs to is open here; written";
const W_KEYWORD = "this word is a keyword and no value; written";
const W_STMT = "no statement begins with this; written";
const W_LOAD = "`load` takes the name of a file, in quotes; written";
const W_GIVE = "`give` takes the name that receives the line; written";
const W_NAME = "a name is missing after this; written";
const W_PARAM = "a parameter is a name; written";
const W_PLACE = "a function written in place has its body in braces; written";
const W_SWITCH = "a `switch` holds its cases, and this stands before the first; written";
const W_TEXT = "a text is never closed; written";
const W_COMMENT = "a comment is never closed; written";
const W_DEEP = "this nests deeper than 1,000 levels; written";

const max_depth = 1000;
/// a chain of operators or of members is read in a loop, and its tree is as deep as it is long
const max_chain = 10_000;

/// the words that open, divide or close a block or a statement: none is a value
const hard_words = [_][]const u8{
    "if", "elseif", "else", "while", "for", "do", "again", "switch", "case", "try", "catch", "finally", "return", "exit", "loop", "end", "load",
};
/// the words that belong to an open block
const clause_words = [_][]const u8{ "elseif", "else", "case", "catch", "finally", "again", "end" };

/// What stands on the line from `s`, its comment and the blanks at its end left out
fn lineText(src: []const u8, s: u32) []const u8 {
    var i: usize = s;
    if (std.mem.startsWith(u8, src[i..], "/*")) i += 2;
    while (i < src.len and src[i] != '\n') {
        const ch = src[i];
        if (ch == '#' or (ch == '/' and i + 1 < src.len and (src[i + 1] == '/' or src[i + 1] == '*'))) break;
        if (ch == '"' or ch == '\'' or ch == '`') {
            const le = std.mem.indexOfScalarPos(u8, src, i, '\n') orelse src.len;
            i = if (std.mem.indexOfScalarPos(u8, src[0..le], i + 1, ch)) |c| c + 1 else le;
            continue;
        }
        i += 1;
    }
    return std.mem.trimRight(u8, src[s..i], " \t\r");
}

/// The text or the comment the file never closes: where it begins
fn unclosed(s: []const u8) ?u32 {
    var i: usize = 0;
    while (i < s.len) {
        const ch = s[i];
        if (ch == '"' or ch == '\'' or ch == '`') {
            i = (std.mem.indexOfScalarPos(u8, s, i + 1, ch) orelse return @intCast(i)) + 1;
        } else if (ch == '#' or (ch == '/' and i + 1 < s.len and s[i + 1] == '/')) {
            i = std.mem.indexOfScalarPos(u8, s, i, '\n') orelse return null;
        } else if (ch == '/' and i + 1 < s.len and s[i + 1] == '*') {
            i = (std.mem.indexOfPos(u8, s, i + 2, "*/") orelse return @intCast(i)) + 2;
        } else i += 1;
    }
    return null;
}

/// The refusal kept for the compiler, which reads it by the file's name; a word that is no part of a line is given whole
fn keepFault(name: []const u8, f: lift.Fault) void {
    lift.faults.put(std.heap.page_allocator, name, f) catch {};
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
    /// P2: the first form that could not be read. Once it is set the file ends: `peek` answers the end of the file
    fault: ?lift.Fault = null,
    /// the last token taken: a value or a name missing is missing after it
    prev: ?Tok = null,
    depth: u32 = 0,

    /// Refuse the file: `why`, and what was written from byte `s`
    fn refuse(p: *Parser, why: []const u8, s: u32, word: []const u8, kids: []const *Own) Err!*Own {
        if (p.fault == null and !planted("refuse")) {
            p.fault = .{ .why = why, .word = word, .row = p.point(s).row };
            p.peeked = null;
        }
        return p.errorNode(kids);
    }

    fn refuseTok(p: *Parser, why: []const u8, t: Tok, kids: []const *Own) Err!*Own {
        return p.refuse(why, t.s, p.src[t.s..@max(t.next, t.s)], kids);
    }

    /// ... with the rest of the line from `s`: a block's header, an open bracket and what follows it
    fn refuseLine(p: *Parser, why: []const u8, s: u32, kids: []const *Own) Err!*Own {
        return p.refuse(why, s, lineText(p.src, s), kids);
    }

    /// something is missing after the last token taken
    fn refuseAfter(p: *Parser, why: []const u8, kids: []const *Own) Err!*Own {
        const t = p.prev orelse p.peek();
        return p.refuseTok(why, t, kids);
    }

    /// The bracket opened at `s` stops at a token that neither closes nor goes on: when its closer still comes, the token itself is
    /// refused (`why`); when none comes, the bracket is
    fn refuseBracket(p: *Parser, why: []const u8, s: u32, close: []const u8, kids: []const *Own) Err!*Own {
        const t = p.peek();
        if (p.closesLater(close)) return p.refuseTok(why, t, kids);
        return p.refuseLine(W_CLOSED, s, kids);
    }

    /// whether `close` comes before a line that begins a statement, brackets between them matched
    fn closesLater(p: *Parser, close: []const u8) bool {
        if (p.fault != null) return false;
        const save = p.pos;
        const sp = p.peeked;
        const shi = p.hi;
        const slast = p.last;
        const sprev = p.prev;
        defer {
            p.pos = save;
            p.peeked = sp;
            p.hi = shi;
            p.last = slast;
            p.prev = sprev;
        }
        var open: u32 = 0;
        while (true) {
            const t = p.peek();
            if (t.k == .eof or t.k == .bad or t.head) return false;
            if (t.nl and ((t.k == .word and oneOf(t.t, &hard_words)) or isPunct(t, "?"))) return false;
            if (open == 0 and isPunct(t, close)) return true;
            if (t.k == .punct and oneOf(t.t, &.{ "(", "[", "{" })) open += 1;
            if (t.k == .punct and oneOf(t.t, &.{ ")", "]", "}" })) {
                if (open == 0) return false;
                open -= 1;
            }
            _ = p.advance();
        }
    }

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
        if (p.fault != null) return .{ .k = .eof, .s = @intCast(p.src.len), .e = @intCast(p.src.len), .next = @intCast(p.src.len), .t = "" };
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
        if (t.head) p.hi += 1 else if (t.k != .eof) p.prev = t;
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
            // a range's `to` keeps its own word: that is what tells it from a shift (compile.zig, opText)
            const range = t.t.len == 2 and t.t[0] == '<' and t.t[1] == '<' and !planted("rangeword");
            if (!range and !std.mem.eql(u8, t.t, p.src[t.s..t.e])) o.txt = t.t;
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
        if (n.k == .word) return true;
        // `func ""`, a definition named by a text, ended by its `end`: nothing can call it. stzlib's library holds one (stzNullObject.haro),
        // so it is read, and `haro check` names it (haro/nameless-function) until no file writes one
        return n.k == .string and p.hi < p.heads.len and p.heads[p.hi] == n.e and !planted("nameless");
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
            if (p.atPunct(")")) try kids.append(p.a, try p.take()) else return p.refuseTok(W_PARAM, p.peek(), kids.items);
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
            if (t.k != .word) {
                _ = try p.refuseTok(W_PARAM, t, &.{});
                break;
            }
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
        if (p.peek().k != .word or p.peek().nl) return p.refuseAfter(W_NAME, kids.items);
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
        if (p.peek().k != .word) return p.refuseAfter(W_NAME, &.{});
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
        p.depth += 1;
        defer p.depth -= 1;
        if (p.depth > max_depth and !planted("deep")) return p.refuseTok(W_DEEP, t, &.{});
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
        // a word that divides or closes a block, where no block takes it
        if (t.k == .word and oneOf(t.t, &clause_words)) return p.refuseTok(W_CLAUSE, t, &.{});
        if (t.k == .eof) return p.errorNode(&.{});
        return p.expressionStatement();
    }

    fn expressionStatement(p: *Parser) Err!*Own {
        const t = p.peek();
        if (!p.startsExpression(t)) {
            const stray = t.k == .punct and oneOf(t.t, &.{ ")", "]", "}" });
            return p.refuseTok(if (stray) W_STRAY else W_STMT, t, &.{});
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

    /// a block's closing word, or the `}` of a block opened with a brace -- or nothing, when the file ends first
    fn closer(p: *Parser, kids: *std.ArrayListUnmanaged(*Own), words: []const []const u8) Err!bool {
        const t = p.peek();
        const braced = for (kids.items) |k| {
            if (!k.named and eq(k.kind, "{")) break true;
        } else planted("brace");
        if ((braced and isPunct(t, "}")) or (t.k == .word and oneOf(t.t, words))) {
            try kids.append(p.a, try p.take());
            return true;
        }
        _ = try p.refuseLine(W_BLOCK, kids.items[0].start, &.{});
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
        const at = kids.items[0].start;
        if (p.peek().k != .word or p.peek().nl) return p.refuseLine(W_FOR, at, kids.items);
        const v = p.advance();
        try kids.append(p.a, field(try p.tokNode(v, "identifier", true), "variable"));
        if (p.atPunct("=")) {
            try kids.append(p.a, try p.take());
            try kids.append(p.a, try p.expression(.simple));
            if (p.atWord("to")) try kids.append(p.a, try p.take()) else return p.refuseLine(W_FOR, at, kids.items);
            try kids.append(p.a, try p.expression(.simple));
        } else if (p.atWord("in")) {
            try kids.append(p.a, try p.take());
            try kids.append(p.a, try p.expression(.simple));
        } else return p.refuseLine(W_FOR, at, kids.items);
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
        try p.block(&kids, &.{ "again", "end" });
        if (!p.atWord("again")) return p.refuseLine(W_AGAIN, kids.items[0].start, kids.items);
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
        const nx = p.peek();
        if (kids.items.len <= 3 and nx.k != .eof and !(nx.k == .word and oneOf(nx.t, &.{ "off", "end", "endswitch" })) and !isPunct(nx, "}"))
            return p.refuseLine(W_SWITCH, nx.s, kids.items);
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
        if (!any) {
            const why = if (p.peek().k == .eof) W_BLOCK else W_TRY;
            return p.refuseLine(why, kids.items[0].start, kids.items);
        }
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
        if (!(t.k == .word and (eq(t.t, "end") or eq(t.t, "done")))) return p.refuseLine(W_BLOCK, w.s, kids.items);
        try kids.append(p.a, try p.node("finally_clause", &.{try p.leaf("finally", false, t.s, t.s)}));
        try kids.append(p.a, try p.take());
        return p.node("try_statement", kids.items);
    }

    fn loadStatement(p: *Parser) Err!*Own {
        var kids = std.ArrayListUnmanaged(*Own){};
        try kids.append(p.a, try p.take());
        if (p.atWordIn(&.{ "package", "again" })) try kids.append(p.a, try p.take());
        const t = p.peek();
        if (t.k != .string) return p.refuseLine(W_LOAD, kids.items[0].start, kids.items);
        try kids.append(p.a, try p.stringNode());
        return p.node("load_statement", kids.items);
    }

    fn giveStatement(p: *Parser) Err!*Own {
        const kw = try p.take();
        const n = p.peek();
        if (n.k != .word or oneOf(n.t, &hard_words)) return p.refuseLine(W_GIVE, kw.start, &.{kw});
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
        if (mode == .give) return p.postfixChain(try p.primary(), .give);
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
        var links: u32 = 0;
        while (true) {
            const t = p.peek();
            links += 1;
            if (links > max_chain and !planted("deep")) return p.refuseTok(W_DEEP, t, &.{lhs});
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
        p.depth += 1;
        defer p.depth -= 1;
        if (p.depth > max_depth and !planted("deep")) return p.refuseTok(W_DEEP, t, &.{});
        if ((t.k == .punct and oneOf(t.t, &.{ "-", "+", "~", "!" })) or isWord(t, "not")) {
            const op = try p.take();
            const operand = try p.unary(if (mode == .stmt) .expr else mode);
            return p.node("unary_expression", &.{ op, operand });
        }
        return p.postfixChain(try p.primary(), mode);
    }

    fn primary(p: *Parser) Err!*Own {
        const t = p.peek();
        switch (t.k) {
            .number => return p.tokNode(p.advance(), "number", true),
            .string => return p.stringNode(),
            .word => {
                const w = t.t;
                // a keyword is no value: named on the line that needs one, and the value missing when the word begins the next statement
                if (oneOf(w, &hard_words) and !planted("keyword")) {
                    if (t.nl or t.semi) return p.refuseAfter(W_VALUE, &.{});
                    return p.refuseTok(W_KEYWORD, t, &.{});
                }
                if (eq(w, "and") or eq(w, "or")) return p.refuseAfter(W_VALUE, &.{});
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
                    if (!try p.closePunct(&kids, ")")) return p.refuseBracket(W_SECOND, t.s, ")", kids.items);
                    return p.node("parenthesized_expression", kids.items);
                }
                if (eq(t.t, "[")) return p.listLiteral();
                if (eq(t.t, ":")) {
                    const colon = try p.take();
                    const n = p.peek();
                    if (n.k == .number) return p.node("symbol", &.{ colon, try p.tokNode(p.advance(), "number", true) });
                    if (n.k == .word) return p.node("symbol", &.{ colon, try p.tokNode(p.advance(), "identifier", true) });
                    return p.refuseAfter(W_NAME, &.{colon});
                }
            },
            else => {},
        }
        // `==` (HARO-SYSTEMCMD-01 (b)): the value between its two signs is a node that is missing, and the compiler refuses the one
        // statement in the words v0.46 gave it
        if (isPunct(t, "=")) if (p.prev) |b| if (isPunct(b, "=") and b.next == t.s) {
            const m = try p.leaf("identifier", true, t.s, t.s);
            m.missing = true;
            return m;
        };
        return p.refuseAfter(W_VALUE, &.{});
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
        var links: u32 = 0;
        while (true) {
            const t = p.peek();
            links += 1;
            if (links > max_chain and !planted("deep")) return p.refuseTok(W_DEEP, t, &.{e});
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
                // `f().` ends a statement (the compiler refuses its period, v0.55); after anything else a name is missing
                if (!eq(e.kind, "call_expression")) return p.refuseAfter(W_NAME, &.{e});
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
                if (!try p.closePunct(&kids, ")")) return p.refuseBracket(W_COMMA, t.s, ")", kids.items);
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
                if (!try p.closePunct(&kids, "}")) return p.refuseLine(W_CLOSED, t.s, kids.items);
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
        const open = p.advance();
        p.last = .sub;
        var kids = std.ArrayListUnmanaged(*Own){};
        try kids.append(p.a, base);
        try kids.append(p.a, try p.expression(.expr));
        if (!try p.closePunct(&kids, "]")) return p.refuseBracket(W_INDEX, open.s, "]", kids.items);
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
            if (p.peek().k == .eof) break;
            try kids.append(p.a, try p.listItem());
            if (!p.atPunct(",")) break;
            try kids.append(p.a, try p.take());
        }
        if (!try p.closePunct(&kids, "]")) return p.refuseBracket(W_COMMA, kids.items[0].start, "]", kids.items);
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
            const key = if (isPunct(t, ":")) try p.primary() else if (t.k == .word) try p.tokNode(p.advance(), "identifier", true) else try p.stringNode();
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
            const at = p.peek().s;
            try kids.append(p.a, try p.take());
            p.last = .call;
            if (!p.atPunct(")")) try kids.append(p.a, try p.arguments());
            if (!try p.closePunct(&kids, ")")) return p.refuseBracket(W_COMMA, at, ")", kids.items);
        } else if (p.atPunct("{") and !p.peek().head) {
            const at = p.peek().s;
            try kids.append(p.a, try p.take());
            try p.block(&kids, &.{});
            if (!try p.closePunct(&kids, "}")) return p.refuseLine(W_CLOSED, at, kids.items);
        }
        return p.node("new_expression", kids.items);
    }

    fn braceBlock(p: *Parser) Err!*Own {
        var kids = std.ArrayListUnmanaged(*Own){};
        try kids.append(p.a, try p.take());
        try p.block(&kids, &.{});
        if (!try p.closePunct(&kids, "}")) return p.refuseLine(W_CLOSED, kids.items[0].start, kids.items);
        return p.node("brace_block", kids.items);
    }

    fn anonymousFunction(p: *Parser) Err!*Own {
        var kids = std.ArrayListUnmanaged(*Own){};
        try kids.append(p.a, try p.take());
        const at = kids.items[0].start;
        // `func` alone on its line, a definition's head after it: the definition has no name
        if (p.peek().head) return p.refuseAfter(W_NAME, kids.items);
        if (p.atPunct("(")) {
            const open = p.peek().s;
            try kids.append(p.a, try p.take());
            if (!p.atPunct(")")) try kids.append(p.a, try p.paramList());
            if (!try p.closePunct(&kids, ")")) return p.refuseBracket(W_PARAM, open, ")", kids.items);
        } else if (p.peek().k == .word) {
            try kids.append(p.a, try p.paramList());
        }
        if (!p.atPunct("{")) return p.refuseLine(W_PLACE, at, kids.items);
        const brace = p.peek().s;
        try kids.append(p.a, try p.take());
        try p.block(&kids, &.{});
        if (!try p.closePunct(&kids, "}")) return p.refuseLine(W_CLOSED, brace, kids.items);
        return p.node("anonymous_function", kids.items);
    }

    /// a text: its two quotes, its content hidden as the grammar hides it
    fn stringNode(p: *Parser) Err!*Own {
        const t = p.peek();
        if (t.k != .string) return p.refuseAfter(W_VALUE, &.{});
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
fn isOperand(kind: []const u8) bool {
    return std.mem.endsWith(u8, kind, "_expression") or std.mem.eql(u8, kind, "arguments") or std.mem.eql(u8, kind, "list_literal");
}

fn placeComments(a: std.mem.Allocator, root: *Own, comments: []const *Own, all: bool) Err!void {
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
        if (!all and isOperand(n.kind)) continue;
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
fn snippet(a: std.mem.Allocator, text: []const u8, at: struct { end: u32, ep: ts.Point }) Err!*Own {
    const t = try parseInner(a, text, "of-check", true);
    const root = t.own.?;
    const st = root.kids[0];
    setTwin(st, .{ at.end, at.end }, at.ep);
    return st;
}

/// The nodes under `n` stand at `at` in the file, on its row: a value counts as a `return`'s only on the row of the word
fn setTwin(n: *Own, at: [2]u32, pt: ts.Point) void {
    n.twin = at;
    if (!planted("ofrow")) {
        n.sp = pt;
        n.ep = pt;
    }
    for (n.kids) |k| setTwin(k, at, pt);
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
                const st = try snippet(a, text, .{ .end = k.end, .ep = k.ep });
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
        const st = try snippet(a, text, .{ .end = first.start, .ep = first.sp });
        const call = st.kids[0];
        // the arguments: `x`, a comma and a text before the value's end; the rest after it
        const args = call.kids[2];
        args.kids[0] = first;
        for (args.kids[1..]) |k| setTwin(k, .{ first.end, first.end }, first.ep);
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
    return parseAs(alloc, text, name, true);
}

/// The tree the compiler reads: a comment inside an expression is left out of it, since a comment is no operand.
pub fn parseProgram(alloc: std.mem.Allocator, text: []const u8, name: []const u8) ts.Tree {
    return parseAs(alloc, text, name, planted("comment-operand"));
}

/// The text with every comment outside a text given as spaces, its line ends kept; the same slice when it holds none.
pub fn blanked(alloc: std.mem.Allocator, text: []const u8) []const u8 {
    var out: ?[]u8 = null;
    var i: usize = 0;
    while (i < text.len) {
        const ch = text[i];
        const next: u8 = if (i + 1 < text.len) text[i + 1] else 0;
        if (ch == '"' or ch == '\'' or ch == '`') {
            i = (std.mem.indexOfScalarPos(u8, text, i + 1, ch) orelse return out orelse text) + 1;
            continue;
        }
        const e = if (ch == '#' or (ch == '/' and next == '/'))
            std.mem.indexOfScalarPos(u8, text, i, '\n') orelse text.len
        else if (ch == '/' and next == '*')
            if (std.mem.indexOfPos(u8, text, i + 2, "*/")) |c| c + 2 else text.len
        else {
            i += 1;
            continue;
        };
        if (out == null) out = alloc.dupe(u8, text) catch return text;
        for (out.?[i..e]) |*b| {
            if (b.* != '\n' and b.* != '\r') b.* = ' ';
        }
        i = e;
    }
    return out orelse text;
}

fn parseAs(alloc: std.mem.Allocator, text: []const u8, name: []const u8, comments: bool) ts.Tree {
    return parseInner(alloc, text, name, comments) catch {
        const root = alloc.create(Own) catch @panic("out of memory");
        root.* = .{ .kind = "ERROR", .named = true, .start = 0, .end = @intCast(text.len), .sp = .{ .row = 0, .col = 0 }, .ep = .{ .row = 0, .col = 0 }, .src = text, .is_error = true, .has_error = true };
        return .{ .raw = null, .src = text, .own = root };
    };
}

fn parseInner(alloc: std.mem.Allocator, text: []const u8, name: []const u8, comments: bool) Err!ts.Tree {
    var p = Parser{ .a = alloc, .src = text, .name = name };
    p.lines = try lineStarts(alloc, text);
    // a text or a comment the file never closes: every token after it is a guess, the token pass's too
    if (if (planted("unclosed")) null else unclosed(text)) |at| {
        const f = lift.Fault{ .why = if (text[at] == '/') W_COMMENT else W_TEXT, .word = lineText(text, at), .row = p.point(at).row };
        keepFault(name, f);
        const root = try p.node("source_file", &.{try p.errorNode(&.{})});
        _ = try finish(alloc, root);
        return .{ .raw = null, .src = text, .own = root };
    }
    // a UTF-8 byte order mark before the first token is no token (the grammar's lexer passes over it)
    if (std.mem.startsWith(u8, text, "\xEF\xBB\xBF") and !planted("bom")) p.pos = 3;
    const plan = if (planted("plan")) null else lift.haroPlan(alloc, text, name);
    // the token pass refused the file: its blocks do not close, so where a definition ends is a guess
    // (an Eval's text keeps no fault in the table: a plan that was not given says it)
    if (plan == null and !std.mem.eql(u8, name, "of-check") and (lift.faults.contains(name) or std.mem.eql(u8, name, "eval"))) {
        const root = try p.node("source_file", &.{try p.errorNode(&.{})});
        _ = try finish(alloc, root);
        return .{ .raw = null, .src = text, .own = root };
    }
    if (plan) |pl| {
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
    // the token pass's own refusal, which it kept, goes before this one. The statement that was not read is one error with nothing in it:
    // no reader of the tree may take half a statement for one
    if (p.fault) |f| {
        if (!lift.faults.contains(name)) keepFault(name, f);
        if (root.kids.len > 0) root.kids = root.kids[0 .. root.kids.len - 1];
        const at = if (root.kids.len > 0) root.kids[root.kids.len - 1].end else p.lines[f.row];
        const e = try p.errorNode(&.{});
        e.start = at;
        e.end = at;
        e.sp = p.point(at);
        e.ep = e.sp;
        root.kids = try std.mem.concat(alloc, *Own, &.{ root.kids, &.{e} });
        p.comments.clearRetainingCapacity();
    }
    // the comments past the last statement
    _ = p.peek();
    if (!planted("comments")) try placeComments(alloc, root, p.comments.items, comments);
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
