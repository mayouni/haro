const std = @import("std");

// The Haro VM and compiler: ONE binary, `haro`.
//
// Forked on 2026-11-02 from Ring++'s VM and compiler (github.com/mayouni/rnx-spike, branch `next`, 2ea38fd), at the author's word:
// Haro owns its toolchain from here and evolves it; Ring++ stays the bridge that keeps Softanza's legacy code running. NOTES.md
// says what was carried over and what was renamed.
//
//   zig build -Doptimize=ReleaseFast -j2       -> zig-out/bin/haro.exe
//
// The VM's memory model is the one Ring++'s gate always built (mimalloc, reference counting, typed registers, eager copy at
// assignment), so it is the default here and the A/B variants Ring++ priced it with are not carried. The options stay, defaulted,
// because the VM's source reads them.
//
// Three vendored C trees, each with SHA256SUMS: the tree-sitter runtime, the grammar of the surface Haro's code is written in
// today (Youssef's tree-sitter grammar, MIT, credited as it is), and mimalloc. The generated parser table is 21 MB of switch
// statements, so it is compiled -O1; UBSan trips harmlessly on it; fdopen needs a POSIX level declared for non-Windows targets, and
// on glibc that level hides le16toh/be16toh unless _DEFAULT_SOURCE is declared beside it.
const ts_c_flags = [_][]const u8{
    "-std=c11",
    "-w",
    "-fno-sanitize=undefined",
    "-D_POSIX_C_SOURCE=200809L",
    "-D_DEFAULT_SOURCE",
    "-D_DARWIN_C_SOURCE",
};

fn vmCommit(b: *std.Build) []const u8 {
    const root = b.pathFromRoot(".");
    var code: u8 = 0;
    const h = b.runAllowFail(&.{ "git", "-C", root, "log", "-1", "--format=%H", "--", "." }, &code, .Ignore) catch return "unknown";
    const hash = std.mem.trim(u8, h, " \r\n");
    if (hash.len == 0) return "unknown";
    const st = b.runAllowFail(&.{ "git", "-C", root, "status", "--porcelain", "--untracked-files=no", "--", "." }, &code, .Ignore) catch return "unknown";
    if (std.mem.trim(u8, st, " \r\n").len > 0) return b.fmt("{s}+uncommitted", .{hash});
    return hash;
}

pub fn build(b: *std.Build) void {
    const target = b.standardTargetOptions(.{});
    const optimize = b.standardOptimizeOption(.{});

    const opts = b.addOptions();
    opts.addOption(bool, "rc", b.option(bool, "rc", "reference counting and real frees") orelse true);
    opts.addOption(bool, "mi", b.option(bool, "mi", "allocate through mimalloc") orelse true);
    opts.addOption(bool, "typed", b.option(bool, "typed", "typed registers") orelse true);
    opts.addOption(bool, "deferred", b.option(bool, "deferred", "deferred counting") orelse false);
    opts.addOption(bool, "cow", b.option(bool, "cow", "eager copy at assignment") orelse true);
    // v0.51 (HARO-FACTS-01): the checker's version in `haro check --facts` -- the last commit that touched vm/, and "+uncommitted"
    // when vm/ holds changes as it is built; "unknown" without git (a build from an archive). A commit of records alone changes nothing.
    opts.addOption([]const u8, "commit", vmCommit(b));

    // P3 of doc/PARSER.md: the vendored grammar reads .ring files alone. The browser build reads .haro files alone, and is built
    // without it (`-Dgrammar=true` puts it back)
    const grammar = b.option(bool, "grammar", "read .ring files with the vendored grammar") orelse (target.result.os.tag != .wasi);
    opts.addOption(bool, "grammar", grammar);

    // v0.100 (D128): Softanza's engine inside haro.wasm -- the folder engine/build_web.py wrote. A page has no library to open while a
    // program runs, so the modules it may load are part of the module itself (native.zig, loadLib). Without it, none.
    const engine = b.option([]const u8, "engine", "the folder engine/build_web.py wrote: the engine's modules, linked into a browser build");
    if (engine != null and target.result.os.tag != .wasi) @panic("-Dengine is for the browser build: elsewhere haro opens the engine's libraries");
    opts.addOption(bool, "engine", engine != null);

    const vendor = b.pathFromRoot("vendor");
    const mod = b.createModule(.{
        .root_source_file = b.path("src/haro.zig"),
        .target = target,
        .optimize = optimize,
        .link_libc = true,
        // the release builds strip (release/build_release.py): a Linux binary carried 12 MB of debug information in itself
        .strip = b.option(bool, "strip", "leave the debug information out of the binary"),
    });
    mod.addOptions("config", opts);
    if (grammar) {
        mod.addIncludePath(.{ .cwd_relative = b.fmt("{s}/tree-sitter/include", .{vendor}) });
        mod.addIncludePath(.{ .cwd_relative = b.fmt("{s}/tree-sitter/src", .{vendor}) });
        mod.addIncludePath(.{ .cwd_relative = b.fmt("{s}/tree-sitter-ring/src", .{vendor}) });
        mod.addCSourceFile(.{
            .file = .{ .cwd_relative = b.fmt("{s}/tree-sitter/src/lib.c", .{vendor}) },
            .flags = &ts_c_flags,
        });
        mod.addCSourceFiles(.{
            .root = .{ .cwd_relative = b.fmt("{s}/tree-sitter-ring/src", .{vendor}) },
            .files = &.{ "parser.c", "scanner.c" },
            .flags = &(ts_c_flags ++ [_][]const u8{"-O1"}),
        });
    }
    mod.addIncludePath(.{ .cwd_relative = b.fmt("{s}/mimalloc/include", .{vendor}) });
    // a macOS build cross-compiled without Apple's SDK: mimalloc's random source includes CommonCrypto, which Zig's macOS headers
    // lack; compat/macos declares the one call (HARO-RELEASE-ADOPT-01 (c), 2026-11-09)
    if (target.result.os.tag == .macos) mod.addIncludePath(b.path("compat/macos"));
    mod.addCSourceFile(.{
        .file = .{ .cwd_relative = b.fmt("{s}/mimalloc/src/static.c", .{vendor}) },
        .flags = &.{ "-O2", "-DNDEBUG" },
    });
    if (engine) |dir| addEngine(b, mod, dir, target, optimize);
    // v0.100: what a page calls to learn that a program waits, and to let it go on (src/page.zig)
    if (target.result.os.tag == .wasi) mod.export_symbol_names = &.{ "haro_waiting", "haro_resume" };
    b.installArtifact(b.addExecutable(.{ .name = "haro", .root_module = mod }));
}

/// The engine's modules, a library of their own (compiled apart from the VM: one compiler holding both needs over 6 GB, and an
/// edit of the VM then compiles the VM alone), and the three C libraries they stand on, with the flags the engine's own build gives them
/// (stzlib, libraries/stzlib/engine/build.zig: addUtf8proc, addSnowball, addPcre2).
fn addEngine(b: *std.Build, mod: *std.Build.Module, dir: []const u8, target: std.Build.ResolvedTarget, optimize: std.builtin.OptimizeMode) void {
    const eng = b.createModule(.{
        .root_source_file = .{ .cwd_relative = b.pathJoin(&.{ dir, "src", "haro_web_engine.zig" }) },
        .target = target,
        .optimize = optimize,
        .link_libc = true,
        .strip = mod.strip,
    });
    mod.linkLibrary(b.addLibrary(.{ .name = "haro_web_engine", .root_module = eng, .linkage = .static }));
    const pcre2 = b.pathJoin(&.{ dir, "vendor", "pcre2", "pcre2-10.47", "src" });
    const utf8proc = b.pathJoin(&.{ dir, "vendor", "utf8proc" });
    const snowball = b.pathJoin(&.{ dir, "vendor", "snowball" });
    for ([_][]const u8{ pcre2, utf8proc, b.pathJoin(&.{ snowball, "runtime" }), b.pathJoin(&.{ snowball, "src_c" }), b.pathJoin(&.{ dir, "vendor", "wgpu", "include" }) }) |p|
        eng.addIncludePath(.{ .cwd_relative = p });
    eng.addCSourceFile(.{ .file = .{ .cwd_relative = b.pathJoin(&.{ utf8proc, "utf8proc.c" }) }, .flags = &.{"-DUTF8PROC_STATIC"} });
    eng.addCSourceFiles(.{ .root = .{ .cwd_relative = pcre2 }, .files = &.{
        "pcre2_auto_possess.c", "pcre2_chartables.c", "pcre2_chkdint.c",      "pcre2_compile.c",        "pcre2_compile_cgroup.c", "pcre2_compile_class.c",
        "pcre2_config.c",       "pcre2_context.c",    "pcre2_convert.c",      "pcre2_dfa_match.c",      "pcre2_error.c",          "pcre2_extuni.c",
        "pcre2_find_bracket.c", "pcre2_jit_compile.c", "pcre2_maketables.c",  "pcre2_match.c",          "pcre2_match_data.c",     "pcre2_match_next.c",
        "pcre2_newline.c",      "pcre2_ord2utf.c",    "pcre2_pattern_info.c", "pcre2_script_run.c",     "pcre2_serialize.c",      "pcre2_string_utils.c",
        "pcre2_study.c",        "pcre2_substitute.c", "pcre2_substring.c",    "pcre2_tables.c",         "pcre2_ucd.c",            "pcre2_valid_utf.c",
        "pcre2_xclass.c",
    }, .flags = &.{ "-DHAVE_CONFIG_H", "-DPCRE2_CODE_UNIT_WIDTH=8", "-DSUPPORT_PCRE2_8", "-DSUPPORT_UNICODE", "-DPCRE2_STATIC" } });
    eng.addCSourceFiles(.{ .root = .{ .cwd_relative = snowball }, .files = &.{
        "runtime/api.c",                    "runtime/utilities.c",              "src_c/stem_UTF_8_arabic.c",     "src_c/stem_UTF_8_basque.c",
        "src_c/stem_UTF_8_catalan.c",       "src_c/stem_UTF_8_danish.c",        "src_c/stem_UTF_8_dutch.c",      "src_c/stem_UTF_8_english.c",
        "src_c/stem_UTF_8_finnish.c",       "src_c/stem_UTF_8_french.c",        "src_c/stem_UTF_8_german.c",     "src_c/stem_UTF_8_greek.c",
        "src_c/stem_UTF_8_hindi.c",         "src_c/stem_UTF_8_hungarian.c",     "src_c/stem_UTF_8_indonesian.c", "src_c/stem_UTF_8_irish.c",
        "src_c/stem_UTF_8_italian.c",       "src_c/stem_UTF_8_lithuanian.c",    "src_c/stem_UTF_8_nepali.c",     "src_c/stem_UTF_8_norwegian.c",
        "src_c/stem_UTF_8_portuguese.c",    "src_c/stem_UTF_8_romanian.c",      "src_c/stem_UTF_8_russian.c",    "src_c/stem_UTF_8_spanish.c",
        "src_c/stem_UTF_8_swedish.c",       "src_c/stem_UTF_8_tamil.c",         "src_c/stem_UTF_8_turkish.c",
    }, .flags = &.{} });
}
