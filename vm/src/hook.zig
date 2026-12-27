//! `haro check --hook` (v0.101, HARO-HOOK-01, D129): what an AI assistant's hook gives on the standard input, read.
//!
//! An assistant such as Claude Code runs a hook's command after a tool has run, and gives it one JSON object on the standard
//! input: the event, the tool's name, and under `tool_input` what the tool was given. A tool that writes or edits a file is given
//! the file's path as `tool_input.file_path`, and that is the one thing read here. The hook's answer is written here too. The rest
//! of the command is in haro.zig: which file is left alone, and when a report is an answer.
const std = @import("std");

/// The most a hook's input may hold. A Write's input carries the whole text it wrote.
pub const cap: usize = 64 << 20;

pub const not_json = "haro check --hook: the standard input is not the JSON object a hook is given";
pub const over = "haro check --hook: the standard input is over 64 MiB";
pub const not_text = "haro check --hook: tool_input.file_path is not a text";
pub const extra = "haro check --hook takes no other argument, and reads the hook's input from the standard input";

pub const Asked = union(enum) {
    /// the event names no file: there is nothing to check
    none,
    /// the path at `tool_input.file_path`, as the input wrote it
    path: []const u8,
    /// the input is not what a hook gives: the line to say
    refused: []const u8,
};

/// The standard input, whole; error.Over past `cap`.
pub fn read(alloc: std.mem.Allocator) ![]const u8 {
    const f = std.fs.File.stdin();
    var held = std.ArrayListUnmanaged(u8){};
    var buf: [64 * 1024]u8 = undefined;
    while (true) {
        const n = f.read(&buf) catch |e| switch (e) {
            // a standard input that was never opened, or a pipe whose other end is gone, holds nothing
            error.BrokenPipe, error.NotOpenForReading => 0,
            else => return e,
        };
        if (n == 0) break;
        if (held.items.len + n > cap) return error.Over;
        try held.appendSlice(alloc, buf[0..n]);
    }
    return held.items;
}

/// What a hook's input asks to have checked.
pub fn asked(alloc: std.mem.Allocator, input: []const u8) Asked {
    const parsed = std.json.parseFromSlice(std.json.Value, alloc, input, .{}) catch return .{ .refused = not_json };
    const event = switch (parsed.value) {
        .object => |o| o,
        else => return .{ .refused = not_json },
    };
    const given = switch (event.get("tool_input") orelse return .none) {
        .object => |o| o,
        else => return .none,
    };
    return switch (given.get("file_path") orelse return .none) {
        .string => |s| .{ .path = s },
        else => .{ .refused = not_text },
    };
}

/// The hook's answer, one line of JSON: the assistant is told `report`. It is on the standard output, with 0, and not on the
/// standard error with 2: the shell that runs a hook may fold any ending but 0 into 1 (PowerShell's -Command does), and the
/// assistant then keeps the words from its model. ASCII alone, for the same shell reads and writes a program's output in a code page
/// of its own. A byte of the report that is no UTF-8 -- it quotes the program's text -- is written as U+FFFD.
pub fn answer(w: *std.Io.Writer, report: []const u8) !void {
    try w.writeAll("{\"decision\":\"block\",\"reason\":\"");
    var i: usize = 0;
    while (i < report.len) {
        const read_one: ?u21 = blk: {
            const n = std.unicode.utf8ByteSequenceLength(report[i]) catch break :blk null;
            if (i + n > report.len) break :blk null;
            const got = std.unicode.utf8Decode(report[i..][0..n]) catch break :blk null;
            i += n;
            break :blk got;
        };
        if (read_one == null) i += 1;
        const cp = read_one orelse 0xFFFD;
        switch (cp) {
            '"' => try w.writeAll("\\\""),
            '\\' => try w.writeAll("\\\\"),
            '\n' => try w.writeAll("\\n"),
            '\r' => try w.writeAll("\\r"),
            '\t' => try w.writeAll("\\t"),
            else => if (cp >= 0x20 and cp < 0x7F) {
                try w.writeByte(@intCast(cp));
            } else if (cp > 0xFFFF) {
                const v = cp - 0x10000;
                try w.print("\\u{x:0>4}\\u{x:0>4}", .{ 0xD800 + (v >> 10), 0xDC00 + (v & 0x3FF) });
            } else {
                try w.print("\\u{x:0>4}", .{cp});
            },
        }
    }
    try w.writeAll("\"}\n");
}
