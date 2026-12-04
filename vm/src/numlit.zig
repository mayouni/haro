//! v0.84 (D102; HARO-HEXFLOAT-01): a number literal of a .haro file written in hex or with an exponent, as the plain digits every
//! reader of a literal already reads. A hex literal is an exact integer: `0xD800` is `55296`. An exponent literal follows D64: without
//! `f` it is exact -- an integer when written without a point and its exponent is not negative (`1e3` is `1000`), else a decimal
//! (`1.5e3` is `1500.0`, `1e-3` is `0.001`) -- and with `f` a float (`6.62607015e-34f`). A value past what its kind holds comes back as
//! digits no reader accepts, so it is refused where any other literal past its kind is. A .ring file's literal is never given here:
//! its hex reads as Ring's one number, and an exponent literal is refused there by name (compile.zig).
const std = @import("std");

/// `0x..`, after any leading zeros (the grammar's /0+[xX].../)
pub fn isHex(t: []const u8) bool {
    var i: usize = 0;
    while (i < t.len and t[i] == '0') i += 1;
    return i > 0 and i < t.len and (t[i] == 'x' or t[i] == 'X');
}

/// written with an exponent: a decimal literal holding e or E
pub fn isExponent(t: []const u8) bool {
    if (isHex(t)) return false;
    return std.mem.indexOfAny(u8, t, "eE") != null;
}

const A = std.heap.page_allocator;

/// Too many digits for any kind: what a value past its kind comes back as.
const PAST = "99999999999999999999999999999999999999999";

/// The literal as plain digits: hex and exponent literals rewritten, any other returned as it is.
pub fn plain(t: []const u8) []const u8 {
    if (isHex(t)) return hexDigits(t);
    if (isExponent(t)) return expDigits(t);
    return t;
}

fn hexDigits(t: []const u8) []const u8 {
    const x = std.mem.indexOfAny(u8, t, "xX").?;
    var v: u128 = 0;
    var any = false;
    for (t[x + 1 ..]) |c| {
        if (c == '_') continue;
        const d: u128 = switch (c) {
            '0'...'9' => c - '0',
            'a'...'f' => c - 'a' + 10,
            'A'...'F' => c - 'A' + 10,
            else => return t,
        };
        if (v > (std.math.maxInt(u128) >> 4)) return PAST;
        v = v * 16 + d;
        any = true;
    }
    if (!any) return t;
    return std.fmt.allocPrint(A, "{d}", .{v}) catch t;
}

fn expDigits(t: []const u8) []const u8 {
    var s = t;
    const is_float = s.len > 0 and (s[s.len - 1] == 'f' or s[s.len - 1] == 'F');
    if (is_float) s = s[0 .. s.len - 1];
    const e = std.mem.indexOfAny(u8, s, "eE") orelse return t;
    const mant = s[0..e];
    const exp = std.fmt.parseInt(i32, s[e + 1 ..], 10) catch return PAST;
    if (exp > 400 or exp < -400) return PAST;
    // the mantissa's digits, and how many of them stand before its point
    var digits = std.ArrayListUnmanaged(u8){};
    var before: i64 = 0;
    var seen_point = false;
    for (mant) |c| {
        if (c == '_') continue;
        if (c == '.') {
            seen_point = true;
            continue;
        }
        if (c < '0' or c > '9') return t;
        digits.append(A, c) catch return t;
        if (!seen_point) before += 1;
    }
    const point_at: i64 = before + exp; // digits that stand before the point once the exponent is applied
    var out = std.ArrayListUnmanaged(u8){};
    const n: i64 = @intCast(digits.items.len);
    if (point_at <= 0) {
        out.appendSlice(A, "0.") catch return t;
        out.appendNTimes(A, '0', @intCast(-point_at)) catch return t;
        out.appendSlice(A, digits.items) catch return t;
    } else if (point_at >= n) {
        out.appendSlice(A, digits.items) catch return t;
        out.appendNTimes(A, '0', @intCast(point_at - n)) catch return t;
        // written with a point, or as a float: a point and a zero, so it reads as a decimal or a float
        if (seen_point or is_float) out.appendSlice(A, ".0") catch return t;
    } else {
        const k: usize = @intCast(point_at);
        out.appendSlice(A, digits.items[0..k]) catch return t;
        out.append(A, '.') catch return t;
        out.appendSlice(A, digits.items[k..]) catch return t;
    }
    // an integer literal never starts with a run of zeros the readers would misread: strip them, keeping one
    var r = out.items;
    while (r.len > 1 and r[0] == '0' and r[1] != '.') r = r[1..];
    if (is_float) return std.fmt.allocPrint(A, "{s}f", .{r}) catch t;
    return r;
}

test "plain" {
    try std.testing.expectEqualStrings("55296", plain("0xD800"));
    try std.testing.expectEqualStrings("31", plain("0x1_F"));
    try std.testing.expectEqualStrings("1000", plain("1e3"));
    try std.testing.expectEqualStrings("1500.0", plain("1.5e3"));
    try std.testing.expectEqualStrings("0.001", plain("1e-3"));
    try std.testing.expectEqualStrings("2000", plain("2E3"));
    try std.testing.expectEqualStrings("0.0015", plain("1.5e-3"));
    try std.testing.expectEqualStrings("15.0", plain("1.5e1"));
    try std.testing.expectEqualStrings("1000.0f", plain("1e3f"));
    try std.testing.expectEqualStrings("0.00000000000000000000000000000000062607015f", plain("6.2607015e-34f"));
    try std.testing.expectEqualStrings("42", plain("42"));
}
