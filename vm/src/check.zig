//! `ringpp check` — the rules from docs/FINDINGS.md, applied to real source.
//!
//! Every rule traces to a measurement. No rule ships without a number behind
//! it, and every diagnostic names the finding it came from.

const std = @import("std");
const ts = @import("ts.zig");
const types = @import("types.zig");
const lift = @import("lift.zig");

pub const Severity = enum {
    err,
    warn,
    perf,
    note,
    /// A place where a measured Ring++ (or plain-Ring) idiom is faster than
    /// what is written. Hidden by default and shown by `check --advise`,
    /// because "could be faster" on working code is advice, not a defect --
    /// mixing the two is how a lint gets ignored.
    adv,

    pub fn label(self: Severity) []const u8 {
        return switch (self) {
            .err => "error",
            .warn => "warn",
            .perf => "perf",
            .note => "note",
            .adv => "adv",
        };
    }
};

pub const Finding = struct {
    file: []const u8,
    row: u32,
    col: u32,
    severity: Severity,
    rule: []const u8,
    message: []const u8, // owned
    detail: []const u8, // owned, may be empty
};

pub const Report = struct {
    findings: std.ArrayList(Finding) = .{},
    arena: std.heap.ArenaAllocator,

    pub fn init(gpa: std.mem.Allocator) Report {
        return .{ .arena = std.heap.ArenaAllocator.init(gpa) };
    }

    pub fn deinit(self: *Report, gpa: std.mem.Allocator) void {
        self.findings.deinit(gpa);
        self.arena.deinit();
    }

    pub fn add(
        self: *Report,
        gpa: std.mem.Allocator,
        file: []const u8,
        n: ts.Node,
        sev: Severity,
        rule: []const u8,
        comptime fmt: []const u8,
        args: anytype,
        detail: []const u8,
    ) !void {
        const a = self.arena.allocator();
        const p = n.start();
        try self.findings.append(gpa, .{
            .file = file,
            .row = p.row + 1,
            .col = p.col + 1,
            .severity = sev,
            .rule = rule,
            .message = try std.fmt.allocPrint(a, fmt, args),
            .detail = detail,
        });
    }

    pub const Counts = struct { err: usize = 0, warn: usize = 0, perf: usize = 0, note: usize = 0, adv: usize = 0 };

    pub fn counts(self: Report) Counts {
        var r: Counts = .{};
        for (self.findings.items) |f| switch (f.severity) {
            .err => r.err += 1,
            .warn => r.warn += 1,
            .perf => r.perf += 1,
            .note => r.note += 1,
            .adv => r.adv += 1,
        };
        return r;
    }
};

/// An integer literal argument, decimal or 0x-hex, negated or not. Null for
/// anything computed -- a name, an expression, a float -- because only a
/// literal lets the value be known here, and a rule that guessed at char(n)
/// would be wrong on every one of the 618 deliberate byte calls in Softanza.
fn literalByte(n: ts.Node) ?i64 {
    var node = n;
    var neg = false;
    if (std.mem.eql(u8, node.kind(), "unary_expression")) {
        const t = node.text();
        if (t.len == 0 or t[0] != '-') return null;
        if (node.namedChildCount() != 1) return null;
        neg = true;
        node = node.namedChild(0);
    }
    if (!std.mem.eql(u8, node.kind(), "number")) return null;

    const t = node.text();
    if (t.len == 0) return null;
    var v: i64 = 0;
    if (t.len > 2 and t[0] == '0' and (t[1] == 'x' or t[1] == 'X')) {
        for (t[2..]) |c| {
            const d = hexVal(c) orelse return null;
            v = v * 16 + d;
            if (v > 0x7FFFFFFF) return null;
        }
    } else {
        for (t) |c| {
            if (c < '0' or c > '9') return null; // a float, or a suffix
            v = v * 10 + (c - '0');
            if (v > 0x7FFFFFFF) return null;
        }
    }
    return if (neg) -v else v;
}

fn hexVal(c: u8) ?i64 {
    return switch (c) {
        '0'...'9' => c - '0',
        'a'...'f' => c - 'a' + 10,
        'A'...'F' => c - 'A' + 10,
        else => null,
    };
}

/// Does this string literal's CONTENT end in an odd number of backslashes?
///
/// `text` still carries its delimiters, and the delimiter is one byte in all
/// three of Ring's literal forms. An odd run is the signature of a `\"` that
/// closed the literal instead of escaping: the backslash stayed in, the quote
/// went out. An even run is a deliberate pair and means nothing here, because
/// Ring does not collapse them either.
fn endsInOddBackslash(text: []const u8) bool {
    if (text.len < 3) return false;
    const body = text[1 .. text.len - 1];
    var run: usize = 0;
    var i = body.len;
    while (i > 0 and body[i - 1] == '\\') : (i -= 1) run += 1;
    return run % 2 == 1;
}

fn eqIgnoreCase(a: []const u8, b: []const u8) bool {
    return std.ascii.eqlIgnoreCase(a, b);
}

/// The callee name of a call_expression, or "" when it is not a plain name.
fn calleeName(n: ts.Node) []const u8 {
    if (n.childCount() == 0) return "";
    const head = n.child(0);
    if (std.mem.eql(u8, head.kind(), "identifier")) return head.text();
    return "";
}

fn argAt(call: ts.Node, i: u32) ?ts.Node {
    var k: u32 = 0;
    while (k < call.childCount()) : (k += 1) {
        const ch = call.child(k);
        if (std.mem.eql(u8, ch.kind(), "arguments")) {
            if (i < ch.namedChildCount()) return ch.namedChild(i);
            return null;
        }
    }
    return null;
}

/// `:name` -> "name", `"name"` -> "name", otherwise null.
fn nameFromArg(n: ts.Node) ?[]const u8 {
    const k = n.kind();
    if (std.mem.eql(u8, k, "symbol")) {
        if (n.namedChildCount() > 0) return n.namedChild(0).text();
        const t = n.text();
        if (t.len > 1 and t[0] == ':') return t[1..];
        return null;
    }
    if (std.mem.eql(u8, k, "string")) {
        const t = n.text();
        if (t.len >= 2) return t[1 .. t.len - 1];
        return null;
    }
    return null;
}

/// True when `n` sits somewhere a loop RE-EVALUATES on every pass:
///
///   for i = 1 to <HERE>        the bound, re-read each iteration
///   while <HERE>               the condition, likewise
///   do ... again <HERE>
///
/// and false for the loop's START expression, which Ring evaluates once:
///
///   for i = <not here> to n
///
/// THAT DISTINCTION IS THE RULE'S CORRECTNESS. `for i = len(s) to 1 step -1`
/// walks a string backwards and is FINE -- measured at 1 ms where the
/// ascending `for i = 1 to len(s)` over the same 1 MB string takes 4,725 ms.
/// Firing on it was a false positive, found by reading the sites this rule
/// reported in Softanza before telling anyone to change them: three of the
/// thirty were this shape.
///
/// The grammar wraps every body expression in `expression_statement`, so the
/// first `*_statement` ancestor of a header expression is the loop itself;
/// anything in the body meets another statement kind first.
fn inLoopHeader(n: ts.Node) bool {
    var cur = n.parent();
    var depth: u32 = 0;
    while (!cur.isNull() and depth < 64) : (depth += 1) {
        const k = cur.kind();
        if (std.mem.eql(u8, k, "while_statement") or
            std.mem.eql(u8, k, "do_again_statement")) return true;
        if (std.mem.eql(u8, k, "for_statement")) {
            // Fire only past the `to` token. `for x in list` has no `to`
            // at all and never re-reads its subject, so it stays silent.
            var i: u32 = 0;
            while (i < cur.childCount()) : (i += 1) {
                const ch = cur.child(i);
                if (std.mem.eql(u8, ch.kind(), "to"))
                    return n.startByte() > ch.startByte();
            }
            return false;
        }
        if (std.mem.endsWith(u8, k, "_statement")) return false;
        if (std.mem.eql(u8, k, "source_file")) return false;
        cur = cur.parent();
    }
    return false;
}

/// True for the `for x in ...` form. The keywords are anonymous tokens, so
/// this walks ALL children (child(), not namedChild()) looking for the
/// aliased "in" — the counted-loop form has "=" and "to" there instead.
fn isForIn(for_stmt: ts.Node) bool {
    var i: u32 = 0;
    while (i < for_stmt.childCount()) : (i += 1) {
        const k = for_stmt.child(i).kind();
        if (std.mem.eql(u8, k, "in")) return true;
        if (std.mem.eql(u8, k, "=") or std.mem.eql(u8, k, "to")) return false;
    }
    return false;
}

/// How many loops enclose `n` WITHIN its own function body.
///
/// The boundary matters and was verified before this was written: `exit`
/// does not cross a call even at runtime. A function whose body is a bare
/// `exit`, called from inside a caller's loop, still dies with R9 — the
/// loop context is the executing function's own, not the dynamic caller's.
/// So the climb stops at function_definition, anonymous_function and
/// class_definition, and an `exit` inside an anonymous function defined
/// INSIDE a loop is correctly depth 0: it will raise wherever it is called.
fn loopDepthHere(n: ts.Node) u32 {
    var depth: u32 = 0;
    var cur = n.parent();
    var hops: u32 = 0;
    while (!cur.isNull() and hops < 128) : (hops += 1) {
        const k = cur.kind();
        if (std.mem.eql(u8, k, "for_statement") or
            std.mem.eql(u8, k, "while_statement") or
            std.mem.eql(u8, k, "do_again_statement")) depth += 1;
        if (std.mem.eql(u8, k, "function_definition") or
            std.mem.eql(u8, k, "anonymous_function") or
            std.mem.eql(u8, k, "class_definition") or
            std.mem.eql(u8, k, "source_file")) break;
        cur = cur.parent();
    }
    return depth;
}

fn insideLoop(n: ts.Node) bool {
    var cur = n.parent();
    var depth: u32 = 0;
    while (!cur.isNull() and depth < 64) : (depth += 1) {
        const k = cur.kind();
        if (std.mem.eql(u8, k, "for_statement") or
            std.mem.eql(u8, k, "while_statement") or
            std.mem.eql(u8, k, "do_again_statement")) return true;
        if (std.mem.eql(u8, k, "source_file")) return false;
        cur = cur.parent();
    }
    return false;
}

/// Functions whose result is a binary string that routinely begins with a
/// zero byte — the source shape that kills the process (FINDINGS F-14).
fn producesBinary(name: []const u8) bool {
    const names = [_][]const u8{ "double2bytes", "int2bytes", "float2bytes", "hex2str", "char" };
    for (names) |nm| if (eqIgnoreCase(name, nm)) return true;
    return false;
}

const Names = struct {
    known: std.StringHashMap(void),
    stringish: std.StringHashMap(void),
    pointerish: std.StringHashMap(void),

    fn init(gpa: std.mem.Allocator) Names {
        return .{
            .known = std.StringHashMap(void).init(gpa),
            .stringish = std.StringHashMap(void).init(gpa),
            .pointerish = std.StringHashMap(void).init(gpa),
        };
    }

    fn deinit(self: *Names, gpa: std.mem.Allocator) void {
        freeKeys(gpa, &self.known);
        freeKeys(gpa, &self.stringish);
        freeKeys(gpa, &self.pointerish);
    }
};

fn freeKeys(gpa: std.mem.Allocator, m: *std.StringHashMap(void)) void {
    var it = m.keyIterator();
    while (it.next()) |k| gpa.free(k.*);
    m.deinit();
}

/// Calls whose result is a C pointer. A name assigned one of these is never
/// a memcpy-into-a-string mistake.
fn producesPointer(name: []const u8) bool {
    const names = [_][]const u8{ "varptr", "nullptr", "obj2ptr", "ptr2obj", "getpointer", "fopen", "tempfile" };
    for (names) |nm| if (eqIgnoreCase(name, nm)) return true;
    return false;
}

/// Calls whose result is a Ring string.
fn producesString(name: []const u8) bool {
    const names = [_][]const u8{ "space", "copy", "char", "str2hex", "hex2str", "ptr2str", "left", "right", "substr", "read", "string", "lower", "upper", "trim" };
    for (names) |nm| if (eqIgnoreCase(name, nm)) return true;
    return false;
}

const Walker = struct {
    gpa: std.mem.Allocator,
    report: *Report,
    file: []const u8,
    known: *std.StringHashMap(void),
    stringish: *std.StringHashMap(void),
    pointerish: *std.StringHashMap(void),
    unparsed_reported: bool = false,
    in_class: bool = false,
    listeners: []const []const u8 = &.{},
    validators: []const []const u8 = &.{},

    // ---- A5's five rules (D52 rung 4, Haro v0.39), each named in stzlib's SOFTANZA_ONE_HOUR.md section 3 and respelled by D52

    /// `haro/last-error-read`, note (ruling 2: note from the day `catch e` ships, err when stzlib's sweep reads 0). Every READ of
    /// cCatchError: a member of that name, a write and a binding are not reads. Worded for where it stands, because ruling 2's sweep
    /// counts every read: in its handler it is the error to bind, outside one it is whoever raised last.
    fn lastErrorRead(self: *Walker, n: ts.Node) !void {
        if (!eqIgnoreCase(n.text(), "cCatchError")) return;
        const par = n.parent();
        if (!par.isNull()) {
            const pk = par.kind();
            if (std.mem.eql(u8, pk, "member_expression") and par.namedChildCount() > 0 and par.namedChild(0).startByte() != n.startByte()) return;
            if (std.mem.eql(u8, pk, "assignment_expression") and par.namedChildCount() > 0 and par.namedChild(0).startByte() == n.startByte()) return;
            if (std.mem.eql(u8, pk, "catch_clause")) return;
        }
        const in_handler = hasAncestor(n, "catch_clause");
        try self.report.add(self.gpa, self.file, n, .note, "haro/last-error-read", "{s}", .{if (in_handler)
            @as([]const u8, "cCatchError read in its handler -- bind the error instead (`catch e`) and read e")
        else
            "cCatchError read outside a handler -- it is the last error of whoever raised, not this code's"}, "cCatchError is one name for the whole process: every raise overwrites it, so outside its handler it holds whoever failed last, and inside it is a name the handler did not choose. Haro binds the error (`catch e`, v0.37), which also answers Message(), Code(), Span() and Cause(). Reported at note until stzlib's sweep reads 0, then at error (ruling 2 of SOFTANZA_ONE_HOUR.md; D52).");
    }

    /// `haro/text-run-as-code`, err. eval() of text that is not literal -- a string, or a `+` of strings -- unless a validator the checker
    /// was told of (--validators=) is called somewhere in the same body, which is how stzlib's own rule reads "passed" (R17).
    fn textRunAsCode(self: *Walker, n: ts.Node) !void {
        if (!eqIgnoreCase(calleeName(n), "eval")) return;
        const arg = argAt(n, 0) orelse return;
        if (literalText(arg)) return;
        if (self.validators.len > 0) {
            var body = std.ArrayListUnmanaged(ts.Node){};
            defer body.deinit(self.gpa);
            if (ownerOf(n)) |f| {
                try bodyNodes(self.gpa, f, &body);
            } else {
                // the top level: its statements, not the definitions after them
                var top = n;
                while (!top.parent().isNull()) top = top.parent();
                var i: u32 = 0;
                while (i < top.namedChildCount()) : (i += 1) {
                    const k = top.namedChild(i).kind();
                    if (!std.mem.eql(u8, k, "function_definition") and !std.mem.eql(u8, k, "class_definition")) try body.append(self.gpa, top.namedChild(i));
                }
            }
            for (body.items) |b| {
                if (callsAny(b, self.validators)) return;
            }
        }
        try self.report.add(self.gpa, self.file, n, .err, "haro/text-run-as-code", "eval() runs text that is not a literal, and nothing in this body passed it to a validator", .{}, "Text built at run time and run as code is the injection shape stzlib closed at 7 sites on 2026-10-22 (R17). Pass the text through a validator in this body -- name it to the checker with --validators=Name -- or judge it with something that does not run it. A validator in the CALLER is not seen: the body that runs the text is the one that must have checked it (D52, A5).");
    }

    /// `haro/listener-binds-all`, warn. A literal "0.0.0.0", "::" or "" given directly to a listening native the checker was told of
    /// (--listeners=): a listener whose address reaches every interface (Node-RED's shape).
    fn listenerBindsAll(self: *Walker, n: ts.Node) !void {
        if (self.listeners.len == 0) return;
        const callee = calleeName(n);
        if (callee.len == 0 or !inNames(callee, self.listeners)) return;
        var i: u32 = 0;
        while (argAt(n, i)) |a| : (i += 1) {
            if (!std.mem.eql(u8, a.kind(), "string")) continue;
            const t = a.text();
            if (t.len < 2) continue;
            const v = t[1 .. t.len - 1];
            if (std.mem.eql(u8, v, "0.0.0.0") or std.mem.eql(u8, v, "::") or v.len == 0) {
                try self.report.add(self.gpa, self.file, a, .warn, "haro/listener-binds-all", "{s}() given \"{s}\" -- a listener bound to every interface", .{ callee, v }, "A listener whose address is every interface answers whoever can reach the machine. Bind 127.0.0.1 unless the caller asked for more, and let the caller ask in a name. Only a literal given directly is seen; an address passed through a variable is not followed (D52, A5).");
            }
        }
    }

    /// `haro/global-restored-by-hand`, warn. A body that saves a `$global` in a local (`cOld = $g`) and later writes it back from that
    /// local (`$g = cOld`), with no restore in a `finally`: the shape `within` replaces (A2). Worded for whether a catch restores it too.
    fn restoredByHand(self: *Walker, f: ts.Node) !void {
        var saves = std.ArrayListUnmanaged(ts.Node){};
        defer saves.deinit(self.gpa);
        var backs = std.ArrayListUnmanaged(ts.Node){};
        defer backs.deinit(self.gpa);
        var body = std.ArrayListUnmanaged(ts.Node){};
        defer body.deinit(self.gpa);
        try bodyNodes(self.gpa, f, &body);
        for (body.items) |b| try plainAssigns(self.gpa, b, &saves, &backs);
        // the saves and the writes back are both `name = name`: one list, read twice
        try backs.appendSlice(self.gpa, saves.items);
        std.mem.sort(ts.Node, backs.items, {}, byStart);
        for (saves.items) |s| {
            const local = s.namedChild(0).text();
            const g = s.namedChild(1).text();
            if (!(local.len > 0 and local[0] != '$' and local[0] != '@' and g.len > 1 and g[0] == '$')) continue;
            var first: ?ts.Node = null;
            var in_catch = false;
            var in_finally = false;
            for (backs.items) |b| {
                if (b.startByte() <= s.startByte()) continue;
                if (!eqIgnoreCase(b.namedChild(0).text(), g) or !eqIgnoreCase(b.namedChild(1).text(), local)) continue;
                if (first == null) first = b;
                if (hasAncestor(b, "catch_clause")) in_catch = true;
                if (hasAncestor(b, "finally_clause")) in_finally = true;
            }
            const b = first orelse continue;
            if (in_finally) continue;
            const line = b.start().row + 1;
            if (in_catch) {
                try self.report.add(self.gpa, self.file, s, .warn, "haro/global-restored-by-hand", "{s} is saved in {s} here and written back by hand at line {d}, in a catch too -- `within {s} = ...` is this shape, written once", .{ g, local, line, g }, "The restore is written twice, once for a raise and once for the normal path, and a return between them skips both. `within $g = value ... done` saves, sets and restores on every exit (D52, A2).");
            } else {
                try self.report.add(self.gpa, self.file, s, .warn, "haro/global-restored-by-hand", "{s} is saved in {s} here and written back by hand at line {d}, and a raise between leaves it set -- write `within {s} = ...`", .{ g, local, line, g }, "PHP2Shell's shape: a raise or a return between the save and the restore leaves the global set for whoever runs next (8 sites in stzlib, 2 with nothing on a raise; SECURITY-AMBIENT-01). `within $g = value ... done` restores it on every exit (D52, A2).");
            }
        }
    }

    /// `haro/handle-held-across-raise`, warn. A LOCAL assigned an engine handle -- a call named StzEngine...Create or StzEngine...Hold --
    /// that no `finally` of the body releases (a call naming Release, Destroy or Close with it) and that the body does not return: a
    /// raise between leaves it held (KERN-07's residue). A handle in a `$global` or an `@attribute` is kept on purpose.
    fn handleHeld(self: *Walker, f: ts.Node) !void {
        var all = std.ArrayListUnmanaged(ts.Node){};
        defer all.deinit(self.gpa);
        var unused = std.ArrayListUnmanaged(ts.Node){};
        defer unused.deinit(self.gpa);
        var body = std.ArrayListUnmanaged(ts.Node){};
        defer body.deinit(self.gpa);
        try bodyNodes(self.gpa, f, &body);
        for (body.items) |b| try plainAssigns(self.gpa, b, &unused, &all);
        for (all.items) |s| {
            const local = s.namedChild(0).text();
            if (local.len == 0 or local[0] == '$' or local[0] == '@') continue;
            if (classDeclares(f, local)) continue;
            const rhs = s.namedChild(1);
            if (!std.mem.eql(u8, rhs.kind(), "call_expression")) continue;
            const callee = calleeName(rhs);
            if (!(callee.len > 9 and std.ascii.startsWithIgnoreCase(callee, "stzengine") and
                (std.ascii.endsWithIgnoreCase(callee, "create") or std.ascii.endsWithIgnoreCase(callee, "hold")))) continue;
            var kept = false;
            for (body.items) |b| {
                if (returns(b, local) or releasedInFinally(b, local)) kept = true;
            }
            if (kept) continue;
            try self.report.add(self.gpa, self.file, s, .warn, "haro/handle-held-across-raise", "{s} holds an engine handle from {s}() and no finally releases it -- a raise between leaves it held", .{ local, callee }, "An engine handle is a number the engine keeps a resource behind; nothing frees it when the local goes out of scope. Release it in a `finally` -- or hold it in an object with a Release() and open it with `using` (D52, A3) -- so a raise between cannot keep it (KERN-07).");
        }
    }

    /// The patch shape of examples/01: a `+` chain containing BOTH a left()
    /// and a substr() call over the same statement. Checked on the top
    /// binary_expression of the chain only (its parent is not another `+`),
    /// so one chain reports once, not once per operator.
    fn patchPatternAt(self: *Walker, n: ts.Node) bool {
        _ = self;
        const par = n.parent();
        if (!par.isNull() and std.mem.eql(u8, par.kind(), "binary_expression")) return false;
        var has_left = false;
        var has_substr = false;
        var stack_buf: [64]ts.Node = undefined;
        var top: usize = 0;
        stack_buf[top] = n;
        top += 1;
        while (top > 0) {
            top -= 1;
            const cur = stack_buf[top];
            if (std.mem.eql(u8, cur.kind(), "call_expression")) {
                const nm = calleeName(cur);
                if (eqIgnoreCase(nm, "left")) has_left = true;
                if (eqIgnoreCase(nm, "substr")) has_substr = true;
            }
            var i: u32 = 0;
            while (i < cur.childCount() and top < stack_buf.len) : (i += 1) {
                stack_buf[top] = cur.child(i);
                top += 1;
            }
        }
        return has_left and has_substr;
    }

    /// A class shadows a builtin harmfully only when it defines a method with
    /// that name AND calls the name unqualified with a different arity.
    fn checkShadowing(self: *Walker, class_node: ts.Node) !void {
        var methods = std.StringHashMap(u32).init(self.gpa);
        defer {
            var it = methods.keyIterator();
            while (it.next()) |k| self.gpa.free(k.*);
            methods.deinit();
        }
        try collectMethods(self.gpa, class_node, &methods);
        try self.findArityClash(class_node, &methods);
    }

    fn findArityClash(self: *Walker, n: ts.Node, methods: *std.StringHashMap(u32)) !void {
        if (std.mem.eql(u8, n.kind(), "call_expression")) {
            const callee = calleeName(n);
            if (callee.len > 0 and shadowsBuiltin(callee)) {
                const key = lowerBuf(callee);
                if (methods.get(key)) |nparams| {
                    const nargs = argCount(n);
                    if (nargs != nparams) {
                        try self.report.add(self.gpa, self.file, n, .warn, "haro/method-shadows-builtin", "{s}() here resolves to this class's own method '{s}' ({d} parameter(s)), not the builtin — called with {d}", .{ callee, callee, nparams, nargs }, "Inside a class, an unqualified call finds a method before the builtin. This fails with Error (R20) 'Calling function with extra number of parameters', naming neither the method nor the builtin. Rename the method, or qualify the call. See FINDINGS F-17.");
                    }
                }
            }
        }
        var i: u32 = 0;
        while (i < n.childCount()) : (i += 1) try self.findArityClash(n.child(i), methods);
    }

    /// v0.93: a definition whose name is a text, `func ""` (stzlib's stzNullObject.haro, a name the port wrote over): nothing can call it
    fn namelessFunction(self: *Walker, n: ts.Node) !void {
        if (!lift.isHaro(self.file)) return;
        const id = n.field("name");
        if (id.isNull()) return;
        const t = id.text();
        if (t.len == 0 or (t[0] != '"' and t[0] != '\'' and t[0] != '`')) return;
        try self.report.add(self.gpa, self.file, n, .note, "haro/nameless-function", "a function has a name; written `func {s}`", .{t}, "Nothing can call it: its name is a text and no word. Give it the name its callers write, or take it out. It is read and left alone today, and is refused once no file writes one.");
    }

    /// v0.92 (D111 (d)): a range written `1:4`, which Haro refuses once the estate has none
    fn oldRange(self: *Walker, n: ts.Node) !void {
        if (!lift.isHaro(self.file) or n.namedChildCount() < 2) return;
        var i: u32 = 0;
        while (i < n.childCount()) : (i += 1) {
            const ch = n.child(i);
            if (ch.isNamed()) continue;
            if (!std.mem.eql(u8, ch.kind(), ":")) return;
            try self.report.add(self.gpa, self.file, n, .note, "haro/old-range", "a range is written `{s} to {s}`; written `{s}`", .{ n.namedChild(0).text(), n.namedChild(1).text(), n.text() }, "`:` is to mean one thing in a .haro file, a label and its value. It still runs, and is refused once no file writes it (HARO-SYMBOL-RETIRE-01, S3). `to` takes whole expressions at its ends: `1 to n - 1`, where `1:n - 1` was (1:n) - 1. port/ranges.py converts a tree.");
            return;
        }
    }

    /// v0.91 (D111 (c)): a switch whose every case is a value of one choice, that names some of them and has no else
    fn choiceLeftOut(self: *Walker, n: ts.Node) !void {
        if (!lift.isHaro(self.file)) return;
        var name: []const u8 = "";
        var seen = std.ArrayListUnmanaged([]const u8){};
        const a = self.report.arena.allocator();
        var i: u32 = 0;
        while (i < n.namedChildCount()) : (i += 1) {
            const c = n.namedChild(i);
            if (std.mem.eql(u8, c.kind(), "other_clause")) return;
            if (!std.mem.eql(u8, c.kind(), "case_clause")) continue;
            const vals = c.field("values");
            if (vals.isNull()) return;
            var k: u32 = 0;
            while (k < vals.namedChildCount()) : (k += 1) {
                const v = vals.namedChild(k);
                if (!std.mem.eql(u8, v.kind(), "member_expression")) return;
                const of = v.namedChild(0).text();
                if (name.len > 0 and !std.mem.eql(u8, name, of)) return;
                name = of;
                try seen.append(a, v.namedChild(1).text());
            }
        }
        if (name.len == 0) return;
        const ch = (lift.choices.get(name) orelse return).is;
        var left = std.ArrayListUnmanaged(u8){};
        next: for (ch.values) |v| {
            for (seen.items) |x| if (std.mem.eql(u8, x, v)) continue :next;
            if (left.items.len > 0) try left.appendSlice(a, ", ");
            try left.appendSlice(a, v);
        }
        if (left.items.len == 0) return;
        try self.report.add(self.gpa, self.file, n, .warn, "haro/choice-left-out", "this switch on {s} has no case for {s}, and no else", .{ name, left.items }, "Every case is a value of one choice, so the values left out are known: one of them given here runs none of the cases, and nothing says so. Name them, or write an else.");
    }

    fn visit(self: *Walker, n: ts.Node) !void {
        const kind = n.kind();
        if (std.mem.eql(u8, kind, "switch_statement")) try self.choiceLeftOut(n);
        if (std.mem.eql(u8, kind, "binary_expression")) try self.oldRange(n);

        // A5's five rules (D52 rung 4)
        if (std.mem.eql(u8, kind, "identifier")) try self.lastErrorRead(n);
        if (std.mem.eql(u8, kind, "call_expression")) {
            try self.textRunAsCode(n);
            try self.listenerBindsAll(n);
        }
        if (std.mem.eql(u8, kind, "function_definition")) {
            try self.namelessFunction(n);
            try self.restoredByHand(n);
            try self.handleHeld(n);
        }

        // A parse failure is NEVER reported as an error about the user's code.
        // tree-sitter is a lens, not a judge (docs/DESIGN_TOOLCHAIN.md Â§5): the
        // grammar can be wrong, and when it is, saying "your file is invalid"
        // would be a false positive. Ring's own scanner is the authority.
        // We say only what is true: rules were not applied here.
        // Haro's own parser is a judge (P2): what it cannot read is refused by name, as an error of its own.
        if (n.isError() and n.own() == null and !self.unparsed_reported) {
            self.unparsed_reported = true;
            try self.report.add(self.gpa, self.file, n, .note, "haro/unparsed", "could not parse from here — no rules were applied to this file", .{}, "Either the file is not valid Ring, or the vendored grammar is behind Ring. Run `ring <file> -norun` to find out which. If Ring accepts it, that is a grammar bug for us to fix, not a problem with your code.");
        }

        // FINDINGS F-55: Ring has NO string escapes, in any of the three
        // delimiters. Measured on 1.27: "a\nb" is FOUR characters and "a\\b"
        // is four as well -- the backslash is never special. So `\"` does not
        // escape the quote; the quote closes the literal and the backslash
        // stays inside it.
        //
        // Two shapes of that are detectable with certainty, and one is not.
        //
        // (a) An IDENTIFIER carrying a backslash. `? "say \"hi\""` parses as
        //     a string `"say \`, then `hi\` as a statement of its own, then
        //     `""`. No identifier in Ring can legitimately contain a
        //     backslash, so this is never anything else. It raises R24 at run
        //     time, but only once that line is reached.
        if (std.mem.eql(u8, kind, "identifier") and
            std.mem.indexOfScalar(u8, n.text(), '\\') != null)
        {
            try self.report.add(self.gpa, self.file, n, .err, "haro/string-escape", "`{s}` is an identifier holding a backslash — a string literal above it ended early", .{n.text()}, "Ring has no escape sequences: measured on 1.27, the backslash in \"a\\nb\" is a literal backslash and the string is four characters. So \\\" does not escape the quote -- the quote CLOSES the literal, and what follows is parsed as code. Write the quote with RppStr(\"say \\q hi \\q\") from haro/str.ring, or switch the delimiter: Ring's single-quote and backtick literals both hold a double quote, and a backtick literal spans lines. See FINDINGS F-55.");
        }

        // (b) Two string literals in one expression, each ENDING in an odd
        //     run of backslashes. `c = "a\" + "b\"` is the intended
        //     `a" + "b` written with escapes; it parses as two literals,
        //     concatenates to a\b\, raises nothing, and is simply the wrong
        //     string. A single literal ending in a backslash is NOT reported
        //     -- "C:\GitHub\" is an ordinary Windows path and means exactly
        //     what it says. It is the PAIR that cannot be a coincidence.
        //
        //     What is deliberately NOT reported: "line1\nline2". It is very
        //     probably a wanted newline and is silently a literal backslash
        //     and an n -- but it is indistinguishable from the path "C:\new",
        //     and a rule that cannot tell those apart would cry wolf on every
        //     Windows path in the tree. That case is what RppStr() is for.
        if (std.mem.eql(u8, kind, "binary_expression")) {
            var lit_count: usize = 0;
            var first: ?ts.Node = null;
            var ci: u32 = 0;
            while (ci < n.namedChildCount()) : (ci += 1) {
                const ch = n.namedChild(ci);
                if (std.mem.eql(u8, ch.kind(), "string") and endsInOddBackslash(ch.text())) {
                    lit_count += 1;
                    if (first == null) first = ch;
                }
            }
            if (lit_count >= 2) {
                try self.report.add(self.gpa, self.file, first.?, .err, "haro/string-escape", "two string literals in a row, each ending in a backslash — these are escaped quotes that did not escape", .{}, "Ring has no escape sequences (FINDINGS F-55). `\"a\\\" + \"b\\\"` was meant to be one string, a\" + \"b; it parses as the two literals a\\ and b\\, concatenates to a\\b\\, and raises nothing. A SINGLE literal ending in a backslash is not reported -- \"C:\\GitHub\\\" is an ordinary path. Build the string with RppStr() from haro/str.ring, which decodes \\q, \\n, \\t and \\xNN at run time and which `ringpp expand` folds away.");
            }
        }

        // FINDINGS F-49 / charter 6.7: on Ring 1.27 a keyed READ of a hash
        // list INSERTS a missing key -- len 1 becomes 2, the read returns "",
        // and the next read of the same wrong key "succeeds". Ring++ does
        // not insert: a read never writes. The charter makes naming every
        // such site a PRECONDITION of the map type, so the change of meaning
        // is known before it happens rather than discovered after. A site
        // is any subscript with a symbol or string-literal index that is
        // not itself the target of an assignment. Deliberately broad: it
        // cannot know whether the key is present, and says so.
        if (std.mem.eql(u8, kind, "subscript_expression") and n.namedChildCount() >= 2) {
            if (nameFromArg(n.namedChild(1))) |key| {
                const par = n.parent();
                const is_target = std.mem.eql(u8, par.kind(), "assignment_expression") and
                    par.childCount() > 0 and par.child(0).startByte() == n.startByte();
                if (!is_target) {
                    try self.report.add(self.gpa, self.file, n, .note, "haro/keyed-read-inserts", "keyed read of '{s}' -- on Ring 1.27 a MISSING key is inserted by this read", .{key}, "Reading a[:key] when the key is absent grows the list (len 1 -> 2), returns \"\", and makes the next read of the same wrong key succeed. Ring++ does not insert: a read never writes (charter 6.7). This site is named so the change of meaning is known before it happens; guard with HasKey() or find() where absence is possible. See FINDINGS F-49.");
                }
            }
        }

        if (std.mem.eql(u8, kind, "call_expression")) {
            const callee = calleeName(n);

            if (eqIgnoreCase(callee, "varptr")) {
                if (argAt(n, 0)) |a0| {
                    if (nameFromArg(a0)) |nm| {
                        if (!self.known.contains(lowerBuf(nm))) {
                            try self.report.add(self.gpa, self.file, a0, .err, "haro/varptr-unknown-name", "varptr(:{s}) — no variable '{s}' is assigned anywhere in this file", .{ nm, nm }, "varptr resolves the name in the current scope, then globals. An unknown name raises Error (R6), which a surrounding try/catch will swallow silently — leaving a NULL pointer and a dead code path. See FINDINGS F-2.");
                        }
                    }
                }
                if (insideLoop(n)) {
                    try self.report.add(self.gpa, self.file, n, .perf, "haro/varptr-in-loop", "varptr() inside a loop", .{}, "varptr costs ~790 ns per call — 12x an ordinary function call — because it does a name lookup and builds a C-pointer list. Take the pointer once, outside the loop. See FINDINGS F-4.");
                }
            }

            // FINDINGS F-56: char() is byte-wise and takes its argument
            // MODULO 256, with no error of any kind. Measured on 1.27:
            // char(256) is byte 0, char(257) is 1, char(511) is 255, and
            // char(0x4E2D) -- a CJK character -- is byte 45, an ASCII
            // hyphen. char(0x1F600), an emoji, is byte 0, which F-14 then
            // turns into a process death if it ever reaches memcpy.
            //
            // Only a LITERAL is reported, because only a literal is certain.
            // char(n) for a computed n may well be in range, and a rule that
            // guessed would be wrong on the 618 calls in Softanza that pass
            // a byte on purpose.
            if (eqIgnoreCase(callee, "char")) {
                if (argAt(n, 0)) |a| {
                    if (literalByte(a)) |v| {
                        if (v < 0 or v > 255) {
                            const wrapped = @mod(v, 256);
                            try self.report.add(self.gpa, self.file, a, .err, "haro/char-truncates", "char({s}) is byte {d}, not that codepoint — char() takes its argument modulo 256", .{ a.text(), wrapped }, "char() is byte-wise on Ring 1.27 and says nothing when the value does not fit: char(256) is byte 0, char(0x4E2D) is byte 45 (an ASCII hyphen), char(0x1F600) is byte 0 -- and a NUL is what F-14 turns into a process death at memcpy. Ring has no way to write a codepoint; a Ring string is a byte string, and the literal CJK character is 3 bytes. Use RppStr(\"\\u4E2D\") from haro/str.ring, which encodes UTF-8 and which `ringpp expand` folds to the character itself. See FINDINGS F-56.");
                        }
                    }
                }
            }

            if (eqIgnoreCase(callee, "memcpy")) {
                if (argAt(n, 0)) |dst| {
                    // Only when the name is known to hold a STRING and is never
                    // assigned a pointer. A bare identifier is not enough: it may
                    // hold a varptr() result, which is the correct usage.
                    if (std.mem.eql(u8, dst.kind(), "identifier")) {
                        const nm = lowerBuf(dst.text());
                        if (self.stringish.contains(nm) and !self.pointerish.contains(nm)) {
                            try self.report.add(self.gpa, self.file, dst, .err, "haro/memcpy-string-dest", "memcpy() into '{s}' does nothing — it holds a string, not a pointer", .{dst.text()}, "A string argument is copied onto the VM stack, so memcpy writes the copy and it is discarded. No error is raised. Write through a pointer instead: memcpy(varptr(:name, \"char *\"), ...). See FINDINGS F-1.");
                        }
                    }
                }
                if (argAt(n, 1)) |src| {
                    if (std.mem.eql(u8, src.kind(), "call_expression")) {
                        const sn = calleeName(src);
                        if (producesBinary(sn)) {
                            try self.report.add(self.gpa, self.file, src, .warn, "haro/memcpy-nul-source", "memcpy() source {s}() may start with a zero byte", .{sn}, "On Ring <= 1.27 this aborts the process with no message, and try/catch cannot trap it: strcmp() in ring_vm_api_ispointer mistakes leading-zero binary data for a NULL pointer. Pass the source as a pointer instead. See FINDINGS F-14 and ring-lang/ring#1643.");
                        }
                    }
                }
            }

            if (eqIgnoreCase(callee, "ringvm_genarray") and insideLoop(n)) {
                try self.report.add(self.gpa, self.file, n, .note, "haro/genarray-in-loop", "ringvm_genarray() inside a loop", .{}, "Worth it only when random reads outnumber mutations by roughly 10-20x; below that it costs up to 16x. One append frees the array, so it is rebuilt every round. See FINDINGS F-9 and F-10.");
            }

            // FINDINGS F-41: a loop header is re-evaluated on EVERY
            // iteration, and a string argument to len() is copied whole each
            // time -- `for i = 1 to len(s)` is O(n^2) in len(s) while
            // reading as O(n). Fires on any identifier: for a string the
            // hoist is a 9-47x measured win, for a list it merely deletes a
            // needless call per iteration, so the advice is never wrong.
            if (eqIgnoreCase(callee, "len") and inLoopHeader(n)) {
                try self.report.add(self.gpa, self.file, n, .perf, "haro/len-in-loop-header", "len() in a loop header is re-evaluated every iteration", .{}, "Ring evaluates the for-bound / while-condition on every pass, and a STRING argument is copied whole into each len() call: `for i = 1 to len(s)` on a 1 MB string costs 35 us per iteration -- O(n^2) that reads as O(n). Hoist it: nLen = len(s) before the loop. Measured 9-47x on real code. See FINDINGS F-41.");
            }

            if (eqIgnoreCase(callee, "substr") and insideLoop(n)) {
                try self.report.add(self.gpa, self.file, n, .perf, "haro/substr-in-loop", "substr() inside a loop", .{}, "substr copies the WHOLE string before taking the slice: 12.5 us per call on a 500 KB string, and it grows with the string. ptr2str() through a cached pointer is ~0.09 us. See FINDINGS F-6.");
            }
        }

        // ADVICE (shown by `check --advise` only) — F-43: `for x in ...` costs
        // ~2x an indexed loop, measured on lists and strings, reads and
        // writes alike. On a small loop that is nanoseconds, which is why
        // this is .adv and not .perf: the default output stays quiet, and
        // the person tuning a hot path asks for it.
        if (std.mem.eql(u8, kind, "for_statement") and isForIn(n)) {
            try self.report.add(self.gpa, self.file, n, .adv, "haro/advise-forin", "for-in loop — an indexed for is ~2x faster", .{}, "Measured on 200,000 elements: list read 24 -> 12 ms, list write 22 -> 10 ms, string read 28 -> 15 ms. Worth changing only where the loop is hot. Note for-in's variable is a REFERENCE — `for x in aL x = 7` rewrites the list — so converting a WRITING loop needs aL[i] = ... on the left. See FINDINGS F-43.");
        }

        // ADVICE — F-1 / example 01: the rebuild-the-string patch pattern.
        // `left(s, o) + patch + substr(s, ...)` inside a loop copies the whole
        // string per patch; RppBuffer.Poke writes in place.
        if (std.mem.eql(u8, kind, "binary_expression") and insideLoop(n)) {
            if (self.patchPatternAt(n)) {
                try self.report.add(self.gpa, self.file, n, .adv, "haro/advise-patch-rebuild", "rebuilding a string to patch it — RppBuffer.Poke writes in place", .{}, "left(s,o) + patch + substr(s,...) builds a WHOLE new string per patch: one 8-byte write into a 500 KB buffer copies 500 KB. RppBuffer.Poke is O(patch): measured 12.9x on the desktop and 49x on a phone (examples/01, F-38/F-40). The output is asserted byte-identical in example 01.");
            }
        }

        // FINDINGS F-45: `exit` and `loop` outside a loop are RUNTIME errors
        // (R9/R22) that Ring's compiler does not see — verified to ship
        // silently inside an untaken branch. Purely syntactic here, so the
        // one class of rule that can honestly claim zero false positives:
        // there is no execution in which this statement does not raise.
        if (std.mem.eql(u8, kind, "exit_statement") or std.mem.eql(u8, kind, "loop_statement")) {
            const is_exit = kind[0] == 'e';
            const depth = loopDepthHere(n);
            if (depth == 0) {
                if (is_exit) {
                    try self.report.add(self.gpa, self.file, n, .err, "haro/exit-outside-loop", "exit outside any loop — Error (R9) the moment this line runs", .{}, "Ring only checks this at RUNTIME, so it ships silently inside a branch that tests never take. `exit` does not cross a call boundary either: a function containing a bare exit raises R9 even when its caller is looping. See FINDINGS F-45.");
                } else {
                    try self.report.add(self.gpa, self.file, n, .err, "haro/exit-outside-loop", "loop outside any loop — Error (R22) the moment this line runs", .{}, "Ring only checks this at RUNTIME, so it ships silently inside a branch that tests never take. `loop` does not cross a call boundary either — the loop context is the executing function's own. See FINDINGS F-45.");
                }
            } else {
                // `exit N` / `loop N` with a literal N: the nesting depth is
                // countable right here, so N outside 1..depth is R10/R23 with
                // certainty. A non-literal argument is skipped — its value is
                // the program's business.
                var ci: u32 = 0;
                while (ci < n.childCount()) : (ci += 1) {
                    const ch = n.child(ci);
                    if (std.mem.eql(u8, ch.kind(), "number")) {
                        const v = std.fmt.parseInt(i64, std.mem.trim(u8, ch.text(), " \t"), 10) catch break;
                        if (v < 1 or v > depth) {
                            try self.report.add(self.gpa, self.file, ch, .err, "haro/exit-bad-depth", "{s} {d} inside {d} loop(s) — Error ({s}) the moment this line runs", .{ if (is_exit) @as([]const u8, "exit") else "loop", v, depth, if (is_exit) @as([]const u8, "R10") else "R23" }, "The number names how many enclosing loops to leave, and there are not that many here. Ring checks the range only at RUNTIME, so this ships silently in an untaken branch. Counted lexically — `exit` cannot leave loops that live in a caller. See FINDINGS F-45.");
                        }
                        break;
                    }
                }
            }
        }

        // FINDINGS F-16: `try ... catch done` with nothing in the handler
        // leaks one VM stack slot per caught raise; ~1003 in a row is
        // Error (R4) Stack Overflow, from code with no recursion at all.
        if (std.mem.eql(u8, kind, "try_statement")) {
            if (emptyCatchAt(n)) |cn| {
                try self.report.add(self.gpa, self.file, cn, .warn, "haro/empty-catch", "empty catch — this leaks a VM stack slot per caught error", .{}, "Ring pops the raised value only when something follows to consume it. About 1003 consecutive empty-catch raises abort with Error (R4) Stack Overflow. Put any statement in the handler — even one assignment. See FINDINGS F-16.");
            }
        }

        // FINDINGS F-17: inside a class, an unqualified call resolves to a
        // METHOD before the builtin. A method named `Copy` is fine on its own;
        // it only bites when the SAME class also calls copy() unqualified with
        // a different argument count — that is the Error (R20). Fire on the
        // collision, never on the name.
        if (std.mem.eql(u8, kind, "class_definition")) try self.checkShadowing(n);

        const was_in_class = self.in_class;
        if (std.mem.eql(u8, kind, "class_definition")) self.in_class = true;
        var i: u32 = 0;
        while (i < n.childCount()) : (i += 1) try self.visit(n.child(i));
        self.in_class = was_in_class;
    }
};

fn argCount(call: ts.Node) u32 {
    var k: u32 = 0;
    while (k < call.childCount()) : (k += 1) {
        const ch = call.child(k);
        if (std.mem.eql(u8, ch.kind(), "arguments")) return ch.namedChildCount();
    }
    return 0;
}

fn paramCount(fn_node: ts.Node) u32 {
    const pl = fn_node.field("parameters");
    if (pl.isNull()) return 0;
    return pl.namedChildCount();
}

fn collectMethods(gpa: std.mem.Allocator, n: ts.Node, out: *std.StringHashMap(u32)) !void {
    if (std.mem.eql(u8, n.kind(), "function_definition")) {
        const nm = n.field("name");
        if (!nm.isNull() and shadowsBuiltin(nm.text())) {
            const key = try gpa.alloc(u8, nm.text().len);
            for (nm.text(), 0..) |ch, i| key[i] = std.ascii.toLower(ch);
            if (out.contains(key)) {
                gpa.free(key);
            } else {
                try out.put(key, paramCount(n));
            }
        }
    }
    var i: u32 = 0;
    while (i < n.childCount()) : (i += 1) try collectMethods(gpa, n.child(i), out);
}

/// The catch clause of a try_statement, when its body is empty.
fn emptyCatchAt(n: ts.Node) ?ts.Node {
    var i: u32 = 0;
    var seen_catch = false;
    var body_nodes: u32 = 0;
    var catch_node: ts.Node = undefined;
    while (i < n.childCount()) : (i += 1) {
        const ch = n.child(i);
        const t = ch.text();
        if (!seen_catch and (std.ascii.eqlIgnoreCase(t, "catch") or std.ascii.eqlIgnoreCase(t, "but"))) {
            seen_catch = true;
            catch_node = ch;
            continue;
        }
        if (seen_catch) {
            if (std.ascii.eqlIgnoreCase(t, "done") or std.ascii.eqlIgnoreCase(t, "off")) break;
            if (ch.isNamed()) body_nodes += 1;
        }
    }
    if (seen_catch and body_nodes == 0) return catch_node;
    return null;
}

const tsc = ts.c;

/// Builtins a method name would shadow inside its own class.
fn shadowsBuiltin(name: []const u8) bool {
    const names = [_][]const u8{
        "len",   "copy",   "left",   "right", "find",  "sort",  "type",  "space",
        "read",  "write",  "list",   "add",   "del",   "insert", "lower", "upper",
        "trim",  "substr", "number", "string", "reverse", "max", "min",  "sum",
    };
    for (names) |b| if (std.ascii.eqlIgnoreCase(name, b)) return true;
    return false;
}

var lower_scratch: [256]u8 = undefined;
fn lowerBuf(s: []const u8) []const u8 {
    const n = @min(s.len, lower_scratch.len);
    for (s[0..n], 0..) |ch, i| lower_scratch[i] = std.ascii.toLower(ch);
    return lower_scratch[0..n];
}

fn firstLine(s: []const u8) []const u8 {
    const n = @min(s.len, 60);
    const cut = std.mem.indexOfAny(u8, s[0..n], "\r\n") orelse n;
    return s[0..cut];
}

/// Every identifier that is assigned, declared as a parameter, or named as a
/// class attribute. Approximate on purpose: it exists to answer "does this
/// name exist at all in this file", which is what catches a typo'd varptr.
fn collectKnown(gpa: std.mem.Allocator, n: ts.Node, names: *Names) !void {
    const out = &names.known;
    const kind = n.kind();
    if (std.mem.eql(u8, kind, "assignment_expression")) {
        if (n.childCount() > 0) {
            const lhs = n.child(0);
            const is_name = std.mem.eql(u8, lhs.kind(), "identifier") or
                std.mem.eql(u8, lhs.kind(), "member_expression");
            if (std.mem.eql(u8, lhs.kind(), "identifier")) try put(gpa, out, lhs.text());
            if (is_name and n.childCount() >= 3) {
                const rhs = n.child(n.childCount() - 1);
                const target = lhs.text();
                if (std.mem.eql(u8, rhs.kind(), "string")) {
                    try put(gpa, &names.stringish, target);
                } else if (std.mem.eql(u8, rhs.kind(), "call_expression")) {
                    const cn = calleeName(rhs);
                    if (producesPointer(cn)) try put(gpa, &names.pointerish, target);
                    if (producesString(cn)) try put(gpa, &names.stringish, target);
                } else if (std.mem.eql(u8, rhs.kind(), "binary_expression")) {
                    // string concatenation is the common case for `a = b + c`
                    try put(gpa, &names.stringish, target);
                }
            }
        }
    } else if (std.mem.eql(u8, kind, "typed_parameter")) {
        const nm = n.field("name");
        if (!nm.isNull()) try put(gpa, out, nm.text());
    } else if (std.mem.eql(u8, kind, "param_list")) {
        var i: u32 = 0;
        while (i < n.namedChildCount()) : (i += 1) {
            const p = n.namedChild(i);
            if (std.mem.eql(u8, p.kind(), "identifier")) try put(gpa, out, p.text());
        }
    } else if (std.mem.eql(u8, kind, "expression_statement")) {
        // A bare identifier statement inside a class body declares an attribute.
        if (n.namedChildCount() == 1) {
            const only = n.namedChild(0);
            if (std.mem.eql(u8, only.kind(), "identifier")) try put(gpa, out, only.text());
        }
    } else if (std.mem.eql(u8, kind, "for_statement")) {
        const v = n.field("variable");
        if (!v.isNull()) try put(gpa, out, v.text());
    }
    var i: u32 = 0;
    while (i < n.childCount()) : (i += 1) try collectKnown(gpa, n.child(i), names);
}

fn put(gpa: std.mem.Allocator, out: *std.StringHashMap(void), name: []const u8) !void {
    const buf = try gpa.alloc(u8, name.len);
    for (name, 0..) |ch, i| buf[i] = std.ascii.toLower(ch);
    if (out.contains(buf)) {
        gpa.free(buf);
        return;
    }
    try out.put(buf, {});
}


// ---- helpers of A5's rules (D52 rung 4)

/// A function's statements. The grammar can end a function_definition early and leave the rest of the body as the siblings after it
/// (v39 G01: the definition held `cOld = $g` and nothing after); the compiler, as Ring does, reads them as the function's, and so does
/// types.zig. So a body is the definition and its siblings up to the next definition.
fn bodyNodes(gpa: std.mem.Allocator, f: ts.Node, out: *std.ArrayListUnmanaged(ts.Node)) !void {
    try out.append(gpa, f);
    var s = f.nextNamedSibling();
    while (!s.isNull()) : (s = s.nextNamedSibling()) {
        const k = s.kind();
        if (std.mem.eql(u8, k, "function_definition") or std.mem.eql(u8, k, "class_definition")) break;
        try out.append(gpa, s);
    }
}

/// The definition whose body holds `n` -- by the reading of bodyNodes -- or null for the top level and a class's own statements.
fn ownerOf(n: ts.Node) ?ts.Node {
    var a = n;
    while (true) {
        if (std.mem.eql(u8, a.kind(), "function_definition")) return a;
        const p = a.parent();
        if (p.isNull()) return null;
        if (std.mem.eql(u8, p.kind(), "source_file") or std.mem.eql(u8, p.kind(), "class_definition")) break;
        a = p;
    }
    var s = a.prevNamedSibling();
    while (!s.isNull()) : (s = s.prevNamedSibling()) {
        if (std.mem.eql(u8, s.kind(), "function_definition")) return s;
        if (std.mem.eql(u8, s.kind(), "class_definition")) return null;
    }
    return null;
}

fn hasAncestor(n: ts.Node, kind: []const u8) bool {
    var a = n.parent();
    while (!a.isNull()) : (a = a.parent()) {
        if (std.mem.eql(u8, a.kind(), kind)) return true;
        if (std.mem.eql(u8, a.kind(), "function_definition")) return false;
    }
    return false;
}

/// Does the class `f` is a method of declare `name` -- an assignment among its statements before its first method? A method's bare write to
/// such a name is the object's attribute (v39 H05). The grammar can end a class_definition after its first statement and leave the rest of
/// the class -- attributes and methods -- as top-level siblings (stzlib's stzCancelToken.ring, v39 H06); the compiler reads them as the
/// class's, and so does this: the class is the nearest class_definition before the method, and its statements run on past it.
fn classDeclares(f: ts.Node, name: []const u8) bool {
    var cls = f.parent();
    if (cls.isNull()) return false;
    if (!std.mem.eql(u8, cls.kind(), "class_definition")) {
        cls = f.prevNamedSibling();
        while (!cls.isNull() and !std.mem.eql(u8, cls.kind(), "class_definition")) cls = cls.prevNamedSibling();
        if (cls.isNull()) return false;
    }
    var i: u32 = 0;
    while (i < cls.namedChildCount()) : (i += 1) {
        const ch = cls.namedChild(i);
        if (std.mem.eql(u8, ch.kind(), "function_definition")) return false;
        if (declares(ch, name)) return true;
    }
    var s = cls.nextNamedSibling();
    while (!s.isNull()) : (s = s.nextNamedSibling()) {
        if (std.mem.eql(u8, s.kind(), "function_definition") or std.mem.eql(u8, s.kind(), "class_definition")) return false;
        if (declares(s, name)) return true;
    }
    return false;
}

fn declares(st: ts.Node, name: []const u8) bool {
    if (!std.mem.eql(u8, st.kind(), "expression_statement") or st.namedChildCount() == 0) return false;
    const a = st.namedChild(0);
    return std.mem.eql(u8, a.kind(), "assignment_expression") and a.namedChildCount() > 0 and
        std.mem.eql(u8, a.namedChild(0).kind(), "identifier") and eqIgnoreCase(a.namedChild(0).text(), name);
}

fn byStart(_: void, a: ts.Node, b: ts.Node) bool {
    return a.startByte() < b.startByte();
}

fn inNames(name: []const u8, names: []const []const u8) bool {
    for (names) |x| {
        if (std.ascii.eqlIgnoreCase(x, name)) return true;
    }
    return false;
}

/// A string, or a `+` of literal texts.
fn literalText(n: ts.Node) bool {
    const k = n.kind();
    if (std.mem.eql(u8, k, "string")) return true;
    if (!std.mem.eql(u8, k, "binary_expression")) return false;
    var plus = false;
    var i: u32 = 0;
    while (i < n.childCount()) : (i += 1) {
        const ch = n.child(i);
        if (!ch.isNamed()) {
            if (std.mem.eql(u8, ch.kind(), "+")) plus = true else return false;
        } else if (!std.mem.eql(u8, ch.kind(), "comment") and !literalText(ch)) return false;
    }
    return plus;
}


fn callsAny(n: ts.Node, names: []const []const u8) bool {
    if (std.mem.eql(u8, n.kind(), "call_expression")) {
        const c = calleeName(n);
        if (c.len > 0 and inNames(c, names)) return true;
    }
    var i: u32 = 0;
    while (i < n.namedChildCount()) : (i += 1) {
        if (callsAny(n.namedChild(i), names)) return true;
    }
    return false;
}

/// Every `name = name` assignment under `n` (into `idents`) and every `name = <call>` (into `calls`), in document order.
fn plainAssigns(gpa: std.mem.Allocator, n: ts.Node, idents: *std.ArrayListUnmanaged(ts.Node), calls: *std.ArrayListUnmanaged(ts.Node)) !void {
    if (std.mem.eql(u8, n.kind(), "assignment_expression") and n.namedChildCount() >= 2 and
        std.mem.eql(u8, n.namedChild(0).kind(), "identifier"))
    {
        var plain = false;
        var i: u32 = 0;
        while (i < n.childCount()) : (i += 1) {
            if (std.mem.eql(u8, n.child(i).kind(), "=")) plain = true;
        }
        if (plain) {
            const rk = n.namedChild(1).kind();
            if (std.mem.eql(u8, rk, "identifier")) try idents.append(gpa, n);
            if (std.mem.eql(u8, rk, "call_expression")) try calls.append(gpa, n);
        }
    }
    var i: u32 = 0;
    while (i < n.namedChildCount()) : (i += 1) try plainAssigns(gpa, n.namedChild(i), idents, calls);
}

fn returns(n: ts.Node, name: []const u8) bool {
    if (std.mem.eql(u8, n.kind(), "return_statement") and n.namedChildCount() > 0 and
        std.mem.eql(u8, n.namedChild(0).kind(), "identifier") and eqIgnoreCase(n.namedChild(0).text(), name)) return true;
    var i: u32 = 0;
    while (i < n.namedChildCount()) : (i += 1) {
        if (returns(n.namedChild(i), name)) return true;
    }
    return false;
}

/// A call naming Release, Destroy or Close, given `name`, inside a `finally`.
fn releasedInFinally(n: ts.Node, name: []const u8) bool {
    if (std.mem.eql(u8, n.kind(), "call_expression") and hasAncestor(n, "finally_clause")) {
        const c = calleeName(n);
        if (std.ascii.indexOfIgnoreCase(c, "release") != null or std.ascii.indexOfIgnoreCase(c, "destroy") != null or
            std.ascii.indexOfIgnoreCase(c, "close") != null)
        {
            var i: u32 = 0;
            while (argAt(n, i)) |a| : (i += 1) {
                if (std.mem.eql(u8, a.kind(), "identifier") and eqIgnoreCase(a.text(), name)) return true;
            }
        }
    }
    var i: u32 = 0;
    while (i < n.namedChildCount()) : (i += 1) {
        if (releasedInFinally(n.namedChild(i), name)) return true;
    }
    return false;
}

/// What the checker is told (D52, A5): the natives that listen, and the functions that validate text before it runs.
pub const Opts = struct {
    listeners: []const []const u8 = &.{},
    validators: []const []const u8 = &.{},
};

pub fn checkSource(
    gpa: std.mem.Allocator,
    parser: ts.Parser,
    file: []const u8,
    src: []const u8,
    report: *Report,
) !void {
    return checkSourceCtx(gpa, parser, file, src, report, .{});
}

pub fn checkSourceCtx(
    gpa: std.mem.Allocator,
    parser: ts.Parser,
    file: []const u8,
    src: []const u8,
    report: *Report,
    tctx: types.Ctx,
) !void {
    const tree = parser.parse(src) orelse return;
    defer tree.deinit();
    try checkRoot(gpa, tree.root(), file, src, report, tctx, .{});
}

/// The rules over the tree the LOADER made -- the lifted one, what the compiler reads (v0.39): `catch e` binds e, a `within` block is a
/// try, and no rule reads them as the bare names the grammar sees. Each finding's column is the FILE's: the lift keeps every row, and
/// `inserts` says what it put in on each.
pub fn checkLifted(
    gpa: std.mem.Allocator,
    root: ts.Node,
    file: []const u8,
    report: *Report,
    tctx: types.Ctx,
    opts: Opts,
    inserts: []const lift.Insert,
) !void {
    const first = report.findings.items.len;
    try checkRoot(gpa, root, file, root.src, report, tctx, opts);
    if (inserts.len == 0) return;
    for (report.findings.items[first..]) |*f| {
        var ls: u32 = 0;
        var row: u32 = 1;
        while (row < f.row and ls < root.src.len) : (ls += 1) {
            if (root.src[ls] == '\n') row += 1;
        }
        const at = lift.fileByte(inserts, ls + f.col - 1);
        f.col = at - lift.fileByte(inserts, ls) + 1;
    }
}

fn checkRoot(
    gpa: std.mem.Allocator,
    root: ts.Node,
    file: []const u8,
    src: []const u8,
    report: *Report,
    tctx: types.Ctx,
    opts: Opts,
) !void {
    var names = Names.init(gpa);
    defer names.deinit(gpa);

    // Names Ring always provides.
    for ([_][]const u8{ "self", "this", "true", "false", "null", "nl" }) |b| try put(gpa, &names.known, b);
    try collectKnown(gpa, root, &names);

    var w = Walker{
        .gpa = gpa,
        .report = report,
        .file = file,
        .known = &names.known,
        .stringish = &names.stringish,
        .pointerish = &names.pointerish,
        .listeners = opts.listeners,
        .validators = opts.validators,
    };
    try w.visit(root);

    // Level 1 type checking (DESIGN_TOOLCHAIN section 3). Kept in its own
    // module because it reasons about signatures across the whole file,
    // while the rules above are local to a node.
    try types.check(gpa, root, file, src, report, tctx);
}

test "flags a varptr on a name that does not exist" {
    const gpa = std.testing.allocator;
    const p = ts.Parser.init();
    defer p.deinit();
    var rep = Report.init(gpa);
    defer rep.deinit(gpa);

    const src =
        \\func InitLowLevel
        \\     _cBufferData_ = "abc"
        \\     pLow = varptr(:cBufferData, :char)
        \\
    ;
    try checkSource(gpa, p, "t.ring", src, &rep);

    var hit = false;
    for (rep.findings.items) |f| {
        if (std.mem.eql(u8, f.rule, "haro/varptr-unknown-name")) hit = true;
    }
    try std.testing.expect(hit);
}

test "does not flag a varptr on a name that exists" {
    const gpa = std.testing.allocator;
    const p = ts.Parser.init();
    defer p.deinit();
    var rep = Report.init(gpa);
    defer rep.deinit(gpa);

    const src =
        \\func Ok
        \\     cBuf = space(64)
        \\     p = varptr(:cBuf, "char *")
        \\
    ;
    try checkSource(gpa, p, "t.ring", src, &rep);
    for (rep.findings.items) |f| {
        try std.testing.expect(!std.mem.eql(u8, f.rule, "haro/varptr-unknown-name"));
    }
}

test "flags memcpy into a string variable" {
    const gpa = std.testing.allocator;
    const p = ts.Parser.init();
    defer p.deinit();
    var rep = Report.init(gpa);
    defer rep.deinit(gpa);

    const src =
        \\cDest = space(16)
        \\memcpy(cDest, "ABCDEFGH", 8)
        \\
    ;
    try checkSource(gpa, p, "t.ring", src, &rep);
    var hit = false;
    for (rep.findings.items) |f| {
        if (std.mem.eql(u8, f.rule, "haro/memcpy-string-dest")) hit = true;
    }
    try std.testing.expect(hit);
}
