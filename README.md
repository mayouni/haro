# Haro

Haro is a language of languages: a world is declared in it, every sentence is judged by a court generated from that declaration,
and every refusal is named — so what people and AI agents may write and do stays within the bounds a declaration sets.

It is the foundational language of the Softanza project, and runs on its own VM, `haro`. Its site is https://mayouni.github.io/haro/.
Haro runs in a web page too, compiled to WebAssembly: the site's workbench runs it in your browser, with Softanza's engine.

## Download and use

Release builds for Windows and Linux are on this repository's releases page: https://github.com/mayouni/haro/releases. Each
archive holds the `haro` binary, its LICENSE (MIT) and THIRD-PARTY-NOTICES.txt, with a SHA-256 sum for every archive.

    haro prog.haro                    runs a program
    haro check prog.haro              checks it without running it
    haro check --facts prog.haro      prints what the checker establishes, per function, as JSON
    haro version                      says which haro this is, and the commit it was built from

## Building it

    python paths.py                                                     what this checkout runs on
    cd vm && zig build -Doptimize=ReleaseFast -j2                       the Haro VM            vm/zig-out/bin/haro.exe
    cd vm && zig build -Doptimize=ReleaseSafe -j2 -p zig-out-safe       its checked build      vm/zig-out-safe/bin/haro.exe
    cd vm && zig build -Dtarget=wasm32-wasi -Doptimize=ReleaseSmall     Haro for a browser     haro.wasm; vm/wasm/haro-web.js holds it in a page
    python spike/haro_forge.py                                          the guard: every rung's court on both builds (108 stages)
    python spike/guard_lanes.py                                         the same stages, side by side in four lanes
    python spike/haro_forge.py --stage=N                                one stage
    python spike/haro_forge.py --plant                                  must FAIL: a check that cannot fail is no check
    python release/build_release.py windows | linux | macos             a release archive

Every court runs on the VM and on its checked build, and the two must print the same bytes. Every rung's fixtures are written
before its code, and every protection is switched off in turn to show the court fails without it.

## Where to read

    CLAUDE.md        the brief, and what is where
    doc/             the design documents:
      CHARTER.md       the charter: the alphabet, the decisions (D1-D131), the amendments
      PRINCIPLES.md    the founding principles;  GRAMMAR-SKETCH.md  the first grammar
      TYPES.md         Haro's types, rung by rung;  NUMBERS.md  its numbers;  SG1.md  the system grain
      PROOF.md         proof in Haro: the court is the kernel, three verdicts, the order of its rungs
      DOORS.md         what a door takes: a place, an endpoint or an invocation, judged against a program's declared roots, peers and commands
      SPIKE.md         every rung, one section each, and what comes next
      FINDINGS.md      HF-1 to HF-209, each one measured
      CODEGRAPH.md     the code-graph memo;  BLOCKS.md  one format and pattern rules
    vm/NOTES.md      the VM and its compiler
    spike/           the meta-court, the forge, the courts, each rung's fixtures and grammar
    study/           the measurements behind the memos
    release/         the release builds, their licence and their acceptance
    site/            the public site: its pages, its picture, and the build that runs every example and checks every page

Haro is a Softanza project: https://mayouni.github.io/stzsite/
