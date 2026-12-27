//! What the platform gives, in one place for the targets that lack it (AICHA-LIVE-WASM-01). On wasm32-wasi -- haro in a
//! browser, under a WASI shim -- there is no thread, no process, no socket, no dynamic library and no path of the running
//! program; each use of one asks here, so every other target compiles exactly what it compiled before. `wasi` is known when
//! compiling: a branch on it is pruned, and the code a target cannot hold is never analysed for it.
const std = @import("std");
const builtin = @import("builtin");

pub const wasi = builtin.os.tag == .wasi;

/// A file's real path; on WASI (no realpath) the path resolved by its words, which is what the preopened folder holds.
pub fn realpathAlloc(alloc: std.mem.Allocator, p: []const u8) ![]u8 {
    return if (wasi) std.fs.path.resolve(alloc, &.{p}) else std.fs.cwd().realpathAlloc(alloc, p);
}

/// The path of the running haro; on WASI there is none (a module has no file of its own).
pub fn selfExePathAlloc(alloc: std.mem.Allocator) ![]u8 {
    return if (wasi) error.Unsupported else std.fs.selfExePathAlloc(alloc);
}

pub fn selfExePath(buf: []u8) ![]const u8 {
    return if (wasi) error.Unsupported else std.fs.selfExePath(buf);
}

/// The folder of the running haro; on WASI there is none.
pub fn selfExeDirPathAlloc(alloc: std.mem.Allocator) ![]u8 {
    return if (wasi) error.Unsupported else std.fs.selfExeDirPathAlloc(alloc);
}

pub fn selfExeDirPath(buf: []u8) ![]const u8 {
    return if (wasi) error.Unsupported else std.fs.selfExeDirPath(buf);
}

/// The stack pointer of a WebAssembly module, read and set: a page's program that waited goes on below the frames `_start` left
/// (page.zig). Elsewhere nothing reads it.
pub inline fn stackPointer() usize {
    if (wasi) {
        return asm volatile (
            \\ global.get __stack_pointer
            \\ local.set %[sp]
            : [sp] "=r" (-> usize),
        );
    } else return 0;
}

pub inline fn setStackPointer(p: usize) void {
    if (wasi) {
        asm volatile (
            \\ local.get %[ptr]
            \\ global.set __stack_pointer
            :
            : [ptr] "r" (p),
        );
    }
}

/// The web server's natives (main.zig's web_* opcodes) where there are no sockets: nothing is served, and a wait ends at once.
pub const web_none = struct {
    pub const Pair = struct { k0: usize, k1: usize, v0: usize, v1: usize };
    pub fn count() usize {
        return 0;
    }
    pub fn key(_: usize) []const u8 {
        return "";
    }
    pub fn value(_: usize) []const u8 {
        return "";
    }
    pub fn serve(_: u16) i64 {
        return 0;
    }
    pub fn done() void {}
    pub fn wait(_: []const u8) bool {
        return false;
    }
    pub fn bye(_: []const u8) void {}
};

/// The rpp_http_* natives where there are no sockets: none is registered, so a program that calls one is told the name is unknown.
pub const httpd_none = struct {
    pub fn registerAll(_: std.mem.Allocator) void {}
};

/// The C functions WASI's C library does not have and the VM still reaches on WASI (a temporary file, a terminal's settings):
/// each answers as C does when it fails (-1, or no file), so the native that called it reports its own failure. Defined only on
/// WASI, where nothing else defines them. System, SystemCmd and an invocation are refused before C is called (main.zig, syscmd.zig).
const absent = struct {
    fn tmpfile() callconv(.c) ?*anyopaque {
        return null;
    }
    fn tcgetattr(_: c_int, _: ?*anyopaque) callconv(.c) c_int {
        return -1;
    }
    fn tcsetattr(_: c_int, _: c_int, _: ?*const anyopaque) callconv(.c) c_int {
        return -1;
    }
};

comptime {
    if (wasi) {
        @export(&absent.tmpfile, .{ .name = "tmpfile" });
        @export(&absent.tcgetattr, .{ .name = "tcgetattr" });
        @export(&absent.tcsetattr, .{ .name = "tcsetattr" });
    }
}
