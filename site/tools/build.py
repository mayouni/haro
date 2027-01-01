"""Builds Haro's site and checks it.

    python -I site/tools/build.py            the pages, from src/ and the recorded answers, then the checks
    python -I site/tools/build.py --run      first run every example on haro and record what it answers
    python -I site/tools/build.py --verify   run every example and fail when an answer differs from the record
    python -I site/tools/build.py --web <haro.wasm>   put Haro for the browser in assets/: that module, the scripts that hold
                                             it (vm/wasm), the WASI shim (vm/vendor), the forge's files, Softanza's core
                                             library, the workbench's examples and the licences of what the module
                                             contains (--engine <folder>: the one engine/build_web.py wrote, else
                                             runtime/engine-web); then --run

A page's words are in site/src/<name>.html: a few header lines, a line of three dashes, then the
page's body. A program shown on a page is a file of site/examples/, and what Haro answers is read
from site/examples/answers.json, which only --run writes. So no answer on the site is typed.

--run and --verify need a built haro (HARO names it; vm/zig-out/bin/haro.exe when unset) and the
forge (HARO_HOME; spike/ when unset). An example of the workbench runs in a page: on assets/web/haro.wasm, held from Node
by vm/wasm/page.mjs, with the answers its entry in examples/bench/index.json gives. The build alone needs Python and nothing else.

The guide an AI assistant reads is src/guide.md. The build fills it as it fills a page and writes it into agent/: HARO.md,
SKILL.md (a Claude Code skill) and haro.instructions.md (the instructions VS Code reads for .haro files).

The checks, each of which fails the build:
  guide      the guide's words pass the checks of a page's words, and it stays under GUIDE_LINES lines.
  words      a public page says what the project is and does (PRINCIPAL-AFFIRM-01): the phrases of
             LACK are refused, and so are the words of STYLE (the AYOUNI Writing Framework). ALLOW
             holds the exceptions, each with its reason, and an entry nothing uses is refused too.
  former     the language Softanza was first written in is named on the story page alone.
  links      every link and picture of a page leads to a file of the site, every #name to an id.
  shape      one h1, a title, a description, the Softanza foot and the Softanza Radar line.
  contrast   every pair the stylesheet names in a "contrast:" line, in its light and dark colours.
  rules      the Softanza type rules the stylesheet must hold.
  flow       programs stand one above the other, never side by side (Zayn's One Flow), and no line of a program shown is over
             CODE_COLUMNS characters, so none is split on a desk's screen.
  web        the scripts and the shim in assets/ are the ones of vm/, byte for byte, the workbench's examples are the
             ones examples/bench/index.json names, and no line of one is longer than the editor shows.
"""
import datetime
import gzip
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.normpath(os.path.join(HERE, ".."))
REPO = os.path.normpath(os.path.join(SITE, ".."))
SRC = os.path.join(SITE, "src")
EX = os.path.join(SITE, "examples")
ANSWERS = os.path.join(EX, "answers.json")
BENCH = os.path.join(EX, "bench", "index.json")
WEB = os.path.join(SITE, "assets", "web")
SHIM = os.path.join(SITE, "assets", "vendor", "browser_wasi_shim")
VM_WASM = os.path.join(REPO, "vm", "wasm")
VM_SHIM = os.path.join(REPO, "vm", "vendor", "browser_wasi_shim")
HOST_SCRIPTS = ("haro-web.js", "haro-worker.js", "haro-app.js")
# the columns the workbench's editor shows on a desk's screen before it folds a line (assets/haro.css, .bench-hl)
BENCH_COLUMNS = 60
# the longest line of a program on a page: a code line is never split (Zayn's corpus Z320), and the page shows about a hundred
CODE_COLUMNS = 72
# (page, a text the line holds, why it stands as it was written): its long lines hang under their own indentation
KEPT_LINES = [
    ("agents.html", "Percent(rInvoice.dAmount", "The file is shown as Claude Code wrote it."),
    ("runs.html", "", "The machine's file is the one that was booted, and the console's lines are what that machine printed."),
]
sys.path.insert(0, os.path.join(REPO, "engine"))
sys.path.insert(0, HERE)
import build_web
import lite

# The reference, the command line and the tutorials are written as plain text (tools/lite.py): src/<name>.txt and src/learn/NN-<slug>.txt.
# Every example they hold is run by --run, and the reference is written a second time for an AI assistant, agent/REFERENCE.md.
LEARN = os.path.join(SRC, "learn")
TEXTS = ("reference", "cli")

# The release the site offers. A new release changes these lines and nothing else.
RELEASE = {
    "version": "0.103",
    "tag": "v0.103-47d896e",
    "date": "30 December 2026",
    "windows": "haro-v0.103-47d896e-windows-x86_64.zip",
    "linux": "haro-v0.103-47d896e-linux-x86_64.tar.gz",
    "windows_sha": "9d3143d138d729b6a3cc7fa8d350a4cd141fec9093b7e0f18ddd36ae987b21ed",
    "linux_sha": "d17ab930eacf47877fdfb6762a4c41d490a31ed4d60b6d1252a00e656291ab02",
}
REPO_URL = "https://github.com/mayouni/haro"
SITE_URL = "https://mayouni.github.io/haro"

# The guide an AI assistant reads before it writes Haro (the Principal, 2026-12-27: "how a programmer can easily adopt it in
# it's Claude Code or VS Code etc"). Its words are src/guide.md; the build writes it into agent/ in the three forms an
# assistant takes it: HARO.md as it is, SKILL.md with the header of a Claude Code skill, haro.instructions.md with the header
# VS Code reads. An assistant keeps it in mind whole, so it stays under GUIDE_LINES lines.
GUIDE = os.path.join(SRC, "guide.md")
AGENT = os.path.join(SITE, "agent")
GUIDE_LINES = 200
GUIDE_ABOUT = ("How to write, check and run a program in the Haro language (files ending with .haro). "
               "Read it before you write or edit any .haro file.")

# The menu at the top of every page: five entries and the download button. An entry is a page, or a group of pages that opens
# under its word (the Principal, 2026-12-27: "the main menu of the site contains a lot of options! reorganize").
MENU = [("whys", "Why Haro", [("why", "The rationale", "why.html"),
                               ("compare", "Haro and other languages", "compare.html"),
                               ("runs", "Where it runs", "runs.html")]),
        ("agents", "With your AI", "agents.html"),
        ("language", "The language", [("learn", "Tutorials", "learn.html"),
                                      ("reference", "The reference", "reference.html"),
                                      ("cli", "The command line", "cli.html"),
                                      ("languages", "Declare a language", "languages.html"),
                                      ("refinement", "Refinement", "refinement.html")]),
        ("workbench", "Workbench", "workbench.html"),
        ("about", "About", [("mission", "Mission", "mission.html"), ("story", "Story", "story.html"),
                            ("book", "The book", "book.html")])]
# every page of the menu, in its order: the foot and llms.txt list them all
NAV = [page for entry in MENU for page in ([entry] if isinstance(entry[2], str) else entry[2])]

RADAR = ('<script src="https://mayouni.github.io/stzradar/bar/radar-bar-2.1.0.js" '
         'integrity="sha384-uM1noNYE/CZ850/UN582KeW4+niy2vfEk0BMgifpx7dqtIjC1Gzo+99zJRpR/vSZ" '
         'crossorigin="anonymous" data-audience="developer" data-projects="haro" defer></script>')

# name -> how it is run. "haro": the file, in examples/. "refine": a refinement sentence through
# the gate of the machine language's court, on a copy of examples/hello.machine.
EXAMPLES = [
    ("hello", "haro", "hello.haro"),
    ("exact", "haro", "exact.haro"),
    ("refused", "haro", "refused.haro"),
    ("asked", "haro", "asked.haro"),
    ("named", "haro", "named.haro"),
    ("absent", "haro", "absent.haro"),
    ("judge", "haro", "judge.haro"),
    ("literal", "haro", "literal.haro"),
    ("guide", "haro", "guide.haro"),
    ("forms", "haro", "forms.haro"),
    ("facts", "facts", "facts.haro"),
    ("invoices", "haro", "invoices.haro"),
    ("check", "check", "refused.haro"),
    # the first page: short programs, each a visitor reads in one look, in examples/home/
    ("home_invoices", "haro", "home/invoices.haro"), ("home_price", "haro", "home/price.haro"),
    ("home_guests", "check", "home/guests.haro"), ("home_refund", "haro", "home/refund.haro"),
    # the comparison page: each program where it stands, in examples/compare/
    ("cmp_money_py", "python", "compare/money.py"), ("cmp_money", "haro", "compare/money.haro"),
    ("cmp_types_js", "node", "compare/types.js"), ("cmp_types", "haro", "compare/types.haro"),
    ("cmp_absent_js", "node", "compare/absent.js"), ("cmp_absent", "haro", "compare/absent.haro"),
    ("cmp_slip_py", "python", "compare/slip.py"), ("cmp_slip", "haro", "compare/slip.haro"),
    ("cmp_later_py", "python", "compare/later.py"), ("cmp_later", "check", "compare/later.haro"),
    ("cmp_path_py", "python", "compare/path.py"), ("cmp_path", "page", "compare/path.haro"),
    ("cmp_command_py", "python", "compare/command.py"), ("cmp_command", "haro", "compare/command.haro"),
    ("cmp_rule_py", "python", "compare/rule.py"), ("cmp_rule", "page", "compare/rule.haro"),
    ("refine_model", "refine", "proposal_model.rfn"),
    ("refine_person", "refine", "proposal_person.rfn"),
]

LACK = [r"\bnot yet\b", r"\bnobody has\b", r"\bno one has\b", r"\bnever been\b", r"\bnever run\b",
        r"\bhas not been\b", r"\bhave not been\b", r"\bnot been (?:run|measured|shown|tested|perceived)\b",
        r"\bnot built\b", r"\bunmeasured\b", r"\buntested\b", r"\bunproven\b", r"\byet to\b", r"\blimits?:",
        r"\bdoes not exist\b", r"\bstill open\b", r"\blater step\b", r"\bnot done\b", r"\bcoming soon\b",
        r"\bto be (?:done|written|decided|defined)\b", r"\bwork in progress\b", r"\btodo\b", r"\blorem\b"]
STYLE = [r"\bsimply\b", r"\bjust\b", r"\bvery\b", r"\bsubstrate\b", r"\bmakers?\b", r"\bstate of the art\b",
         r"\bcutting[- ]edge\b", r"\brevolutionary\b", r"\bseamless(?:ly)?\b", r"\bunprecedented\b"]
FORMER = [r"\bRing\b", r"\bRing\+\+", r"\.ring\b"]
# (page, a pattern of the words refused there, the reason, twelve characters or more)
ALLOW = [
    ("story.html", r"\bRing\b|\bRing\+\+",
     "The Principal asked on 2026-12-24 that this site tell the story from Ring to Ring++ to Haro; "
     "the story page tells it, with thanks, and no other page names the language."),
]


def read(path):
    with open(path, encoding="utf-8", newline="") as f:
        return f.read().replace("\r\n", "\n")


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def haro_exe():
    return os.environ.get("HARO") or os.path.join(REPO, "vm", "zig-out", "bin", "haro.exe")


def bench():
    """The workbench's examples: each with its files' text, as the page is given them."""
    out = []
    for entry in json.loads(read(BENCH)):
        # a list names files put beside the program under their own names; an object says where each one goes
        given = entry["files"]
        pairs = given.items() if isinstance(given, dict) else [(os.path.basename(f), f) for f in given]
        files = {to: read(os.path.join(EX, *f.split("/"))) for to, f in pairs}
        out.append({"name": entry["name"], "group": entry["group"], "title": entry["title"], "about": entry["about"],
                    "main": entry["main"], "files": files,
                    "softanza": bool(entry.get("softanza")), "answers": entry.get("answers", []), "exit": entry.get("exit", 0)})
    return out


def examples_json():
    return json.dumps([{k: e[k] for k in ("name", "group", "title", "about", "main", "files", "softanza")} for e in bench()],
                      indent=1, ensure_ascii=False) + "\n"


def web_build():
    path = os.path.join(WEB, "BUILD.json")
    return json.loads(read(path)) if os.path.exists(path) else {}


def web_notices(engine):
    """The licences of what assets/web/haro.wasm contains and of what stands beside it, each reproduced in full. `engine` is the
    folder engine/build_web.py wrote, whose three C libraries the module holds."""
    zig = subprocess.run(["zig", "env"], stdout=subprocess.PIPE, timeout=60).stdout.decode("utf-8")
    lib = re.search(r'\.lib_dir = "([^"]+)"|"lib_dir": "([^"]+)"', zig)
    lib = (lib.group(1) or lib.group(2)).replace("\\\\", "\\")
    header = read(os.path.join(engine, "vendor", "utf8proc", "utf8proc.h"))
    utf8proc = "\n".join(line[3:] if line.startswith(" * ") else "" for line in header[:header.index(" */")].split("\n")[1:])
    vendor = os.path.join(REPO, "vm", "vendor")
    parts = [
        ("Haro", "the language, its compiler and its virtual machine", read(os.path.join(REPO, "LICENSE"))),
        ("Softanza", "its engine, compiled into the module, and its core library in softanza.json",
         subprocess.run(["git", "-C", build_web.STZLIB, "show", build_web.REF + ":LICENSE"], stdout=subprocess.PIPE).stdout.decode("utf-8")),
        ("mimalloc", "the memory allocator", read(os.path.join(vendor, "mimalloc", "LICENSE"))),
        ("PCRE2", "regular expressions, in Softanza's engine", read(os.path.join(engine, "vendor", "pcre2", "pcre2-10.47", "LICENCE.md"))),
        ("utf8proc", "Unicode text, in Softanza's engine", utf8proc),
        ("Snowball", "word stems, in Softanza's engine", read(os.path.join(engine, "vendor", "snowball", "COPYING"))),
        ("The Zig standard library and compiler-rt", "compiled into the module", read(os.path.join(os.path.dirname(lib), "LICENSE"))),
        ("WASI libc", "the C library of the module", "\n".join(read(os.path.join(lib, "libc", "wasi", n))
                                                            for n in ("LICENSE", "LICENSE-MIT", "LICENSE-APACHE-LLVM"))),
        ("browser_wasi_shim", "the WASI shim in assets/vendor, MIT or Apache-2.0", read(os.path.join(VM_SHIM, "LICENSE-MIT"))),
    ]
    out = ["THIRD-PARTY NOTICES", "", "Haro for the browser (haro.wasm and the files beside it) contains the following software, each "
           "under its own licence, reproduced in full.", ""]
    for name, role, text in parts:
        if not text.strip():
            sys.exit("no licence text for %s" % name)
        out += ["=" * 78, "%s -- %s" % (name, role), "=" * 78, "", text.replace("\r\n", "\n").strip() + "\n"]
    return "\n".join(out)


def put_web(wasm, engine):
    """Haro for the browser, into assets/: see the head of this file."""
    os.makedirs(WEB, exist_ok=True)
    os.makedirs(SHIM, exist_ok=True)
    data = open(wasm, "rb").read()
    open(os.path.join(WEB, "haro.wasm"), "wb").write(data)
    for name in HOST_SCRIPTS:
        shutil.copy(os.path.join(VM_WASM, name), os.path.join(WEB, name))
    for name in sorted(os.listdir(VM_SHIM)):
        shutil.copy(os.path.join(VM_SHIM, name), os.path.join(SHIM, name))
    spike = os.path.join(REPO, "spike")
    write(os.path.join(WEB, "forge.json"), json.dumps({n: read(os.path.join(spike, *n.split("/"))) for n in build_web.forge_files(spike)},
                                                      ensure_ascii=False))
    library, stzlib = build_web.library(build_web.REF)
    write(os.path.join(WEB, "softanza.json"), json.dumps(library, ensure_ascii=False))
    write(os.path.join(WEB, "examples.json"), examples_json())
    write(os.path.join(WEB, "THIRD-PARTY-NOTICES.txt"), web_notices(engine))
    said = subprocess.run(["node", "--no-warnings", os.path.join(VM_WASM, "run.mjs"), wasm, EX, "version"],
                          stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, timeout=120).stdout.decode("utf-8").strip()
    m = re.match(r"haro (\S+), built from (\S+)$", said)
    if not m:
        sys.exit("the module does not say which haro it is: %r" % said)
    write(os.path.join(WEB, "BUILD.json"), json.dumps({
        "version": m.group(1), "commit": m.group(2), "bytes": len(data), "gzip": len(gzip.compress(data, 9)),
        "sha256": hashlib.sha256(data).hexdigest(), "modules": [x[0] for x in build_web.MODULES],
        "engine": "stzlib " + build_web.REF, "library": "stzlib " + stzlib, "library_files": len(library)}, indent=1) + "\n")
    print("Haro %s for the browser is in assets/web: %d bytes, %d modules of the engine" % (m.group(1), len(data), len(build_web.MODULES)))


def texts():
    """The plain texts, in the site's order: (the page's name, its head, its blocks). A tutorial's page is learn-<slug>."""
    out = []
    for name, path in [(n, os.path.join(SRC, n + ".txt")) for n in TEXTS] + [
            ("learn-" + f[3:-4], os.path.join(LEARN, f)) for f in sorted(os.listdir(LEARN)) if f.endswith(".txt")]:
        head, _, body = read(path).partition("\n---\n")
        meta = dict((k.strip(), v.strip()) for k, v in (line.split(":", 1) for line in head.split("\n") if ":" in line))
        out.append((name, meta, lite.parse(body)))
    return out


def learn_json():
    """The programs of the tutorials and of the reference, each with its files, as the workbench opens them: #<page>/<program>"""
    out = {}
    for name, meta, blocks in texts():
        held = lite.files(blocks)
        for program, text in lite.shown_programs(blocks).items():
            out[name + "/" + program] = {"title": meta["title"], "main": "main.haro", "files": dict({"main.haro": text}, **held)}
    for program, title in (("invoices", "A program"), ("price", "Exact numbers"), ("guests", "A mistake")):
        out["home/" + program] = {"title": title, "main": "main.haro", "files": {"main.haro": read(os.path.join(EX, "home", program + ".haro"))}}
    return json.dumps(out, indent=1, ensure_ascii=False) + "\n"


def in_page(source, files, answers):
    """A tutorial's program, run in a page as the workbench runs it: (its code, what it printed, the pages it showed, a fault)"""
    folder = os.path.join(REPO, "runtime", "site", "lesson")
    shutil.rmtree(folder, ignore_errors=True)
    lite.put(folder, dict(files, **{"main.haro": source}))
    job = os.path.join(REPO, "runtime", "site", "lesson.json")
    write(job, json.dumps({"args": ["main.haro"], "answers": answers, "forge": os.path.join(REPO, "runtime", "site", "forge")}))
    p = subprocess.run(["node", "--no-warnings", os.path.join(VM_WASM, "page.mjs"), os.path.join(WEB, "haro.wasm"), folder, job],
                       stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=300)
    try:
        got = json.loads(p.stdout.decode("utf-8"))["runs"][0]
    except ValueError:
        return None, p.stdout.decode("utf-8", "replace"), [], "the page's host gave no answer"
    return got["code"], got["out"], got["pages"], got.get("error")


def run_examples():
    env = dict(os.environ)
    env.setdefault("HARO_HOME", os.path.join(REPO, "spike"))
    exe = haro_exe()
    work = os.path.join(REPO, "runtime", "site", "run")
    answers = {}
    page_dir = os.path.join(REPO, "runtime", "site", "page")
    library = json.loads(read(os.path.join(WEB, "softanza.json"))) if os.path.exists(os.path.join(WEB, "softanza.json")) else {}
    forge_dir = os.path.join(REPO, "runtime", "site", "forge")
    shutil.rmtree(forge_dir, ignore_errors=True)
    os.makedirs(forge_dir)
    for n in build_web.forge_files(os.path.join(REPO, "spike")):
        os.makedirs(os.path.dirname(os.path.join(forge_dir, *n.split("/"))), exist_ok=True)
        shutil.copy(os.path.join(REPO, "spike", *n.split("/")), os.path.join(forge_dir, *n.split("/")))
    for e in bench():
        # in a page, as the workbench runs it: the answers a visitor gives are the entry's
        shutil.rmtree(page_dir, ignore_errors=True)
        os.makedirs(page_dir)
        for rel, text in list(e["files"].items()) + (list(library.items()) if e["softanza"] else []):
            path = os.path.join(page_dir, *rel.split("/"))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            write(path, text)
        job = os.path.join(REPO, "runtime", "site", "job.json")
        write(job, json.dumps({"args": [e["main"]], "answers": e["answers"], "forge": forge_dir}))
        p = subprocess.run(["node", "--no-warnings", os.path.join(VM_WASM, "page.mjs"), os.path.join(WEB, "haro.wasm"), page_dir, job],
                           stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=300)
        try:
            got = json.loads(p.stdout.decode("utf-8"))["runs"][0]
        except ValueError:
            got = {"code": None, "out": p.stdout.decode("utf-8", "replace"), "pages": [], "error": "the page's host gave no answer"}
        text = "\n".join(line.rstrip() for line in got["out"].replace("in file //", "in file ").split("\n")).strip("\n")
        entry = {"exit": got["code"], "out": text}
        if got["pages"]:
            entry["pages"] = len(got["pages"])
        if got.get("error") or got["code"] != e["exit"]:
            sys.exit("the workbench's example %s: exit %r, %s\n%s" % (e["name"], got["code"], got.get("error"), text))
        answers["bench_" + e["name"]] = entry
    for name, kind, target in EXAMPLES:
        where, _, target = os.path.join(EX, *target.split("/")[:-1]), None, target.split("/")[-1]
        if kind == "haro":
            p = subprocess.run([exe, target], cwd=where, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
        elif kind in ("python", "node"):
            p = subprocess.run([sys.executable, "-I", target] if kind == "python" else ["node", target], cwd=where, stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
        elif kind == "page":
            # a program that loads a declaration, run in a page as the workbench runs it, with the files that stand beside it
            held = {"notes/ada.txt": read(os.path.join(where, "notes", "ada.txt")), "payroll.txt": read(os.path.join(where, "payroll.txt")),
                    "refunds.haro": read(os.path.join(EX, "refunds.haro")), "refunds_cases.json": read(os.path.join(EX, "refunds_cases.json"))}
            code, out, _, fault = in_page(read(os.path.join(where, target)), held, [])
            if fault:
                sys.exit("%s: %s" % (name, fault))
            p = subprocess.CompletedProcess([], code, out.encode("utf-8"))
        elif kind == "check":
            p = subprocess.run([exe, "check", target], cwd=where, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
        elif kind == "facts":
            p = subprocess.run([exe, "check", "--facts", target], cwd=where, env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=120)
        else:
            shutil.rmtree(work, ignore_errors=True)
            os.makedirs(work)
            for f in ("hello.machine", target):
                shutil.copy(os.path.join(EX, f), work)
            court = os.path.join(REPO, "spike", "machine_court.haro")
            p = subprocess.run([exe, court, "refine", "hello.machine", target], cwd=work, env=env,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
        text = p.stdout.decode("utf-8", "replace").replace("\r\n", "\n")
        text = "\n".join(line.rstrip() for line in text.split("\n")).strip("\n")
        if name.startswith("cmp_") and kind in ("haro", "page"):
            # the refusal, without haro's note about what was compiled before it
            text = "\n".join(line for line in text.split("\n") if not line.startswith(("note:", "      "))).strip("\n")
        entry = {"exit": p.returncode, "out": text}
        if kind == "check":
            # the report's first part: the finding. The lines after it count rules this page does not show.
            entry["out"] = text.split("\n\n")[0]
        if kind == "facts":
            # each function's record, with the fields this page speaks of, in the record's own order and words. The record
            # holds more: the build that checked, each file's sum, the findings, the calls made by a name held in a value.
            shown = ("name", "line", "end_line", "impure", "calls_static")
            # one function's record over a few lines, each a part of it: still the record's JSON
            entry["out"] = "\n".join(
                "{" + ",\n ".join([", ".join('"%s": %s' % (k, json.dumps(f[k], ensure_ascii=False)) for k in shown[:3])] +
                                  ['"%s": %s' % (k, json.dumps(f[k], ensure_ascii=False)) for k in shown[3:] if k in f]) + "}"
                for f in json.loads(text)["functions"])
        if kind == "refine":
            lines = text.split("\n")
            entry["out"] = lines[0]
            if len(lines) > 1 and lines[1].startswith("{"):
                entry["record"] = json.loads(lines[1])
            inverse = os.path.join(work, "hello.machine.revert.rfn")
            if os.path.exists(inverse):
                entry["inverse"] = read(inverse).strip("\n")
                before = read(os.path.join(work, "hello.machine")).split("\n")
                after = read(os.path.join(work, "hello.machine.refined")).split("\n")
                entry["changed"] = [[i + 1, a, b] for i, (a, b) in enumerate(zip(before, after)) if a != b]
                entry["lines"] = len(before) == len(after)
        answers[name] = entry
    faults = []
    for name, _, blocks in texts():
        answers["text_" + name] = lite.run(blocks, exe, dict(env, HARO_NOIMAGE="1"), os.path.join(REPO, "runtime", "site", "text"), faults, name, in_page)
    if faults:
        sys.exit("\n".join(faults))
    return answers


def last_decision():
    """The number of the charter's latest decision, read from the charter, so no page types it."""
    numbers = re.findall(r"(?m)^- \*\*D(\d+) --", read(os.path.join(REPO, "doc", "CHARTER.md")))
    return "D%d" % max(int(n) for n in numbers)


def esc(text):
    return html.escape(text, quote=False)


HARO_WORDS = set(("func def class record choice end if elseif else for in to step while switch case try catch finally return exit loop "
                  "load print give new and or not true false none maybe of from this").split())
HARO_TOKEN = re.compile(r"""(#[^\n]*)|("[^"\n]*"|'[^'\n]*')|\b(\d+(?:\.\d+)?f?)\b|([A-Za-z_][A-Za-z0-9_]*)""")


def coloured(text):
    """A Haro text as HTML, coloured as the workbench colours it (vm/wasm/workbench.js, `coloured`): comments, texts, numbers, Haro's words,
    a declaration's words, and in a name the letter of its type."""
    out, at = "", 0
    for m in HARO_TOKEN.finditer(text):
        out += esc(text[at:m.start()])
        at = m.end()
        word = m.group(4)
        if word is None:
            out += '<span class="%s">%s</span>' % ("c" if m.group(1) else "s" if m.group(2) else "n", esc(m.group(0)))
            continue
        name = re.match(r"(p?[bidfntxkvmroehs])([A-Z][A-Za-z0-9_]*)$", word)
        if word in HARO_WORDS:
            out += '<span class="k">%s</span>' % word
        elif re.match(r"[A-Z][A-Z_]+$", word):
            out += '<span class="w">%s</span>' % word
        else:
            out += '<span class="l">%s</span>%s' % name.groups() if name else word
    return out + esc(text[at:])


def fill(body, answers, problems, page):
    def show(m):
        # a program of the first page, in colour
        path = os.path.join(EX, m.group(1))
        if not os.path.exists(path):
            problems.append("%s: no example file %s" % (page, m.group(1)))
            return ""
        return coloured(read(path).strip("\n"))

    def code(m):
        path = os.path.join(EX, m.group(1))
        if not os.path.exists(path):
            problems.append("%s: no example file %s" % (page, m.group(1)))
            return ""
        return esc(read(path).strip("\n"))

    def block(m):
        # one declaration of a file: the DEFINE of that name, whole
        path = os.path.join(EX, m.group(1))
        found = [b for b in read(path).strip("\n").split("\n\n") if re.match(r"DEFINE \w+ %s AS" % re.escape(m.group(2)), b)] if os.path.exists(path) else []
        if len(found) != 1:
            problems.append("%s: %d declarations named %s in %s" % (page, len(found), m.group(2), m.group(1)))
            return ""
        return coloured(found[0])

    def out(m):
        name, field = m.group(1), m.group(2) or "out"
        entry = answers.get(name)
        if entry is None or field not in entry:
            problems.append("%s: no recorded answer %s.%s (run with --run)" % (page, name, field))
            return ""
        value = entry[field]
        if field == "changed":
            return esc("\n".join("line %d, before:  %s\nline %d, after:   %s" % (n, a.strip(), n, b.strip())
                                 for n, a, b in value))
        return esc(str(value))

    def record(m):
        entry = answers.get(m.group(1), {}).get("record")
        if entry is None:
            problems.append("%s: no recorded refusal for %s" % (page, m.group(1)))
            return ""
        return esc("code   %s\nwhy    %s\ntodo   %s" % (entry["code"], entry["why"], entry["todo"]))

    def lines(m):
        path = os.path.join(EX, m.group(1)) if m.group(1) != "guide" else os.path.join(AGENT, "HARO.md")
        if not os.path.exists(path):
            problems.append("%s: no file to count, %s" % (page, m.group(1)))
            return ""
        return str(len(read(path).strip("\n").split("\n")))

    body = re.sub(r"\{\{code:([\w./]+)\}\}", code, body)
    body = re.sub(r"\{\{show:([\w./]+)\}\}", show, body)
    body = re.sub(r"\{\{block:([\w./]+):(\w+)\}\}", block, body)
    body = re.sub(r"\{\{lines:([\w./]+)\}\}", lines, body)
    body = re.sub(r"\{\{record:(\w+)\}\}", record, body)
    body = re.sub(r"\{\{out:(\w+)(?:\.(\w+))?\}\}", out, body)
    for key, value in RELEASE.items():
        body = body.replace("{{%s}}" % key, value)
    web = web_build()
    if "{{web_" in body or "{{modules_" in body:
        if not web:
            problems.append("%s: no Haro for the browser in assets/web (--web)" % page)
        else:
            names = [n[4:] for n in web["modules"] if n.startswith("stz_")]
            body = body.replace("{{web_version}}", web["version"]).replace("{{web_commit}}", web["commit"][:12])
            body = body.replace("{{web_mb}}", "%.1f" % (web["bytes"] / 1e6)).replace("{{web_gzip_mb}}", "%.1f" % (web["gzip"] / 1e6))
            body = body.replace("{{modules_count}}", str(len(web["modules"]))).replace("{{modules_words}}", ", ".join(names))
    body = body.replace("{{last_decision}}", last_decision())
    body = body.replace("{{repo}}", REPO_URL).replace("{{site}}", SITE_URL)
    body = body.replace("{{release_url}}", "%s/releases/tag/%s" % (REPO_URL, RELEASE["tag"]))
    body = body.replace("{{download}}", "%s/releases/download/%s" % (REPO_URL, RELEASE["tag"]))
    left = re.findall(r"\{\{[^}]*\}\}", body)
    if left:
        problems.append("%s: unfilled %s" % (page, ", ".join(sorted(set(left)))))
    return body


def guide_files(answers, problems):
    """Writes the guide into agent/ in its three forms, and checks its words as a page's are checked."""
    text = read(GUIDE)
    text = re.sub(r"\{\{code:([\w./]+)\}\}", lambda m: read(os.path.join(EX, m.group(1))).strip("\n"), text)

    def out(m):
        entry = answers.get(m.group(1))
        if entry is None:
            problems.append("guide.md: no recorded answer %s (run with --run)" % m.group(1))
            return ""
        return entry["out"]

    text = re.sub(r"\{\{out:(\w+)\}\}", out, text)
    for key, value in RELEASE.items():
        text = text.replace("{{%s}}" % key, value)
    text = text.replace("{{repo}}", REPO_URL).replace("{{site}}", SITE_URL)
    text = text.replace("{{release_url}}", "%s/releases/tag/%s" % (REPO_URL, RELEASE["tag"]))
    left = re.findall(r"\{\{[^}]*\}\}", text)
    if left:
        problems.append("guide.md: unfilled %s" % ", ".join(sorted(set(left))))
    count = len(text.strip("\n").split("\n"))
    if count > GUIDE_LINES:
        problems.append("guide.md: %d lines, over the %d an assistant keeps in mind whole" % (count, GUIDE_LINES))
    words = re.sub(r"(?s)```.*?```", " ", text)
    for label, patterns, flags in (("words", LACK + STYLE, re.I), ("former", FORMER, 0)):
        for pattern in patterns:
            for m in re.finditer(pattern, words, flags):
                problems.append("%s guide.md: '%s' in: ...%s..." % (label, m.group(0), words[max(0, m.start() - 50):m.end() + 50].strip()))
    os.makedirs(AGENT, exist_ok=True)
    write(os.path.join(AGENT, "HARO.md"), text)
    write(os.path.join(AGENT, "SKILL.md"), "---\nname: haro\ndescription: %s\n---\n\n%s" % (GUIDE_ABOUT, text))
    write(os.path.join(AGENT, "haro.instructions.md"), "---\napplyTo: '**/*.haro'\ndescription: %s\n---\n\n%s" % (GUIDE_ABOUT, text))
    return count


def text_pages(answers, problems, pages, year):
    """Writes the pages of the plain texts into `pages`, and gives what the tutorials' own page lists."""
    lib = read(os.path.join(REPO, "spike", "haro_lib.haro"))
    every = texts()
    lessons = [t for t in every if t[0].startswith("learn-")]
    examples = 0
    released = tuple(int(n) for n in RELEASE["version"].split("."))
    problems += ["lite.py, LATER: the release holds the seat %s of %s, and the reference leaves it out" % (seat, kind)
                 for kind, seats in lite.LATER.items() for seat, version in seats.items() if released >= version]
    for name, meta, blocks in every:
        got = answers.get("text_" + name, {})
        examples += len(got)
        page = name + ".html"
        body = lite.to_html(blocks, got, problems, page, lib, tried=lambda program, name=name: "workbench.html#%s/%s" % (name, program))
        if name == "reference":
            body = FINDER.replace("{sections}", "".join('<a href="#%s">%s</a>' % (b[3], lite.inline(b[2].replace("Built-in functions: ", ""))) for b in blocks
                                                       if b[0] == "h" and b[1] == 2)) + body
        if name.startswith("learn-"):
            at = [t[0] for t in lessons].index(name)
            meta = {"title": meta["title"] + ": a Haro tutorial", "description": meta["goal"] + " A short tutorial of the Haro language, with programs that run in your browser.",
                    "nav": "learn", "kicker": "Tutorial %d of %d, %s" % (at + 1, len(lessons), meta["part"][0].lower() + meta["part"][1:]), "h1": meta["title"], "lede": meta["goal"]}
            steps = []
            if at > 0:
                steps.append('<a class="btn ghost" href="%s.html">Before: %s</a>' % (lessons[at - 1][0], lessons[at - 1][1]["title"]))
            if at + 1 < len(lessons):
                steps.append('<a class="btn" href="%s.html">Next: %s</a>' % (lessons[at + 1][0], lessons[at + 1][1]["title"]))
            steps.append('<a class="btn ghost" href="learn.html">All the tutorials</a>')
            body += '\n<section class="steps"><div class="wrap"><div class="row">%s</div></div></section>' % "".join(steps)
        pages[page] = layout(meta, fill(body, answers, problems, page), year)
    # for an AI assistant: the reference and the command line in one file, with every measured answer
    parts = []
    for name, meta, blocks in every:
        if name in TEXTS:
            parts.append("# %s\n\n%s\n\n%s" % (meta["h1"], meta["lede"], lite.to_md(blocks, answers.get("text_" + name, {}), problems, name, lib)))
    text = "\n".join(parts)
    for key, value in RELEASE.items():
        text = text.replace("{{%s}}" % key, value)
    text = text.replace("{{download}}", "%s/releases/download/%s" % (REPO_URL, RELEASE["tag"]))
    write(os.path.join(AGENT, "REFERENCE.md"), re.sub(r"\]\((\w+\.html)", r"](%s/\1" % SITE_URL, text))
    listed, groups = "", []
    for name, meta, _ in lessons:
        if not groups or groups[-1][0] != meta["part"]:
            groups.append((meta["part"], []))
        groups[-1][1].append((name, meta))
    n = 0
    for part, held in groups:
        listed += '<h3>%s</h3>\n<ol class="lessons" start="%d">' % (part, n + 1)
        for name, meta in held:
            n += 1
            listed += '<li><a href="%s.html"><b>%s</b></a><span>%s</span></li>' % (name, esc(meta["title"]), esc(meta["goal"]))
        listed += "</ol>\n"
    return {"tutorials": listed, "tutorials_count": str(n), "examples_count": str(examples)}


def speed():
    """The measured times as the comparison page shows them: for each task three bars from one baseline, Haro's in the site's colour and
    the others in grey, each with its language and its time in words, so nothing is said by a colour alone."""
    path = os.path.join(EX, "speed", "times.json")
    if not os.path.exists(path):
        return {"speed": "", "machine": "", "speed_runs": ""}
    got = json.loads(read(path))
    said = lambda s: "%.0f ms" % (s * 1000) if s < 0.1 else "%.2f s" % s
    out = '<div class="races">'
    for t in got["tasks"]:
        most = max(t["seconds"].values())
        rows = "".join('<div class="run%s" title="%s %s: %.0f ms"><dt>%s</dt><dd><span class="bar" style="width:%.1f%%"></span><span class="time">%s</span></dd></div>'
                       % (" ours" if w == "Haro" else "", w, got["versions"][w], s * 1000, w, max(1.0, 78 * s / most), said(s))
                       for w, s in t["seconds"].items())
        out += '<div class="race"><h3>%s</h3><p>%s</p><dl>%s</dl></div>' % (esc(t["title"]), esc(t["about"]), rows)
    day = datetime.date.fromisoformat(got["date"])
    v = got["versions"]
    return {"speed": out + "</div>", "speed_runs": str(got["runs"]),
            "machine": "Measured on %d %s on one %s, on %s, with Haro %s, Python %s and Node.js %s." % (
                day.day, day.strftime("%B %Y"), re.sub(r"\((?:R|TM)\)", "", got["machine"]), got["system"], v["Haro"], v["Python"], v["JavaScript"])}


FINDER = """<section class="finder"><div class="wrap prose">
<p><label for="find">Find a function, a refusal or a word</label> <input id="find" type="search" autocomplete="off" spellcheck="false" placeholder="Round, NO_COERCION, sort"></p>
<p class="note" id="found" aria-live="polite"></p>
<nav class="parts" aria-label="The parts of the reference">{sections}</nav>
</div></section>
<script src="assets/reference.js" defer></script>
"""


def laid_out(page_html):
    """Each line of a program in an element of its own, so that a line too long for a narrow screen hangs under its own indentation, two
    columns further, and never comes back at the block's edge (Zayn's K27). The line keeps its spaces: copied code is the code."""
    def block(m):
        lines = m.group(2).split("\n")
        out = []
        for line in lines:
            plain = html.unescape(re.sub(r"<[^>]+>", "", line)).expandtabs(4)
            indent = len(plain) - len(plain.lstrip(" "))
            out.append('<span class="ln" style="--i:%d">%s</span>' % (indent, line))
        return m.group(1) + "\n".join(out) + "</pre>"
    return re.sub(r"(?s)(<pre>)(.*?)</pre>", block, page_html)


def layout(meta, body, year):
    return laid_out(whole_page(meta, body, year))


def whole_page(meta, body, year):
    here = meta.get("nav")
    nav = ""
    for key, label, target in MENU:
        if isinstance(target, str):
            nav += '<a href="%s"%s>%s</a>' % (target, ' aria-current="page"' if here == key else "", label)
            continue
        inside = any(here == k for k, _, _ in target)
        links = "".join('<a href="%s"%s>%s</a>' % (href, ' aria-current="page"' if here == k else "", text) for k, text, href in target)
        nav += ('<div class="nav-group"><button class="nav-top%s" type="button" aria-expanded="false" aria-controls="sub-%s">%s</button>'
                '<div class="nav-sub" id="sub-%s">%s</div></div>' % (" here" if inside else "", key, label, key, links))
    nav += '<a class="btn" href="start.html"%s>Download</a>' % (' aria-current="page"' if meta.get("nav") == "start" else "")
    if meta.get("hero") == "yes":
        head = ""
    else:
        head = ('<div class="page-head"><div class="wrap"><div><span class="kicker">%s</span><h1>%s</h1>'
                '<p class="lede">%s</p></div><div class="tile"><img src="assets/img/river.svg" alt="" '
                'width="1600" height="900"></div></div></div>\n' % (meta["kicker"], meta["h1"], meta["lede"]))
    foot_pages = "".join('<li><a href="%s">%s</a></li>' % (href, label) for _, label, href in NAV)
    return """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%(title)s</title>
<meta name="description" content="%(description)s">
<meta property="og:title" content="%(title)s">
<meta property="og:description" content="%(description)s">
<meta property="og:type" content="website">
<link rel="icon" href="assets/img/mark-small.svg" type="image/svg+xml">
<link rel="preload" href="assets/fonts/Fraunces-normal-300-900-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="assets/haro.css">
%(radar)s
<script src="assets/haro.js" defer></script>
</head>
<body>
<a class="skip" href="#main">Skip to the text</a>
<header class="top"><div class="wrap">
<a class="brand" href="index.html"><img src="assets/img/mark.svg" alt="" width="46" height="46"><b>Haro</b><span>The Softanza language</span></a>
<button class="menu-btn" type="button" aria-expanded="false" aria-controls="nav">Menu</button>
<nav class="nav" id="nav" aria-label="The pages of this site">%(nav)s</nav>
</div></header>
<div class="strip" aria-hidden="true"></div>
<main id="main">
%(head)s%(body)s
</main>
<footer class="foot"><div class="wrap">
<div class="foot-cols">
<div>
<a class="brand" href="index.html"><picture><source media="(prefers-color-scheme:dark)" srcset="assets/img/mark-white.svg"><img src="assets/img/mark-black.svg" alt="" width="46" height="46"></picture><b>Haro</b></a>
<p>The language of languages of the Softanza project, made for governed AI. A team declares the language of its domain, AI agents write in it, and a court judges every sentence.</p>
<p style="margin-top:12px">Haro takes its name from Harobanda, Softanza's operating system, which is named for the bridge across the Niger River at Niamey. The picture of this site shows a pirogue on that river.</p>
</div>
<div><h2>This site</h2><ul>%(foot_pages)s<li><a href="start.html">Start</a></li></ul></div>
<div><h2>Elsewhere</h2><ul>
<li><a href="%(repo)s">The source, on GitHub</a></li>
<li><a href="%(repo)s/releases">The releases</a></li>
<li><a href="https://mayouni.github.io/stzsite/">Softanza</a></li>
<li><a href="https://mayouni.github.io/harobanda/">Harobanda</a></li>
<li><a href="https://mayouni.github.io/ayouni/">AYOUNI Press</a></li>
<li><a href="https://mayouni.github.io/stzradar/">Softanza Radar</a></li>
</ul></div>
</div>
<p class="legal">Haro is <a href="https://mayouni.github.io/stzsite/">a Softanza project</a>. &copy; 2020&ndash;<span class="year">%(year)s</span> Mansour Ayouni. Released under the <a href="%(repo)s/blob/main/LICENSE">MIT licence</a>.</p>
</div></footer>
</body>
</html>
""" % {"title": meta["title"], "description": meta["description"], "radar": RADAR, "nav": nav, "head": head,
       "body": body.strip("\n"), "foot_pages": foot_pages, "repo": REPO_URL, "year": year}


def visible(page_html):
    """A page's words, without its programs: what a program prints is Haro's, and is shown as it is."""
    text = re.sub(r"(?s)<(script|style|pre)\b.*?</\1>", " ", page_html)
    text = re.sub(r"(?s)<[^>]+>", " ", text)
    return html.unescape(re.sub(r"\s+", " ", text))


def luminance(colour):
    r, g, b = (int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5))
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in (r, g, b)]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def check(pages, problems):
    lessons = json.loads(read(os.path.join(WEB, "learn.json")))
    used = [0] * len(ALLOW)
    ids = {name: set(re.findall(r'\bid="([^"]+)"', text)) for name, text in pages.items()}
    for name, text in sorted(pages.items()):
        words = visible(text)
        for label, patterns, flags in (("words", LACK + STYLE, re.I), ("former", FORMER, 0)):
            for pattern in patterns:
                for m in re.finditer(pattern, words, flags):
                    allowed = False
                    for i, (page, allow, reason) in enumerate(ALLOW):
                        if page == name and re.search(allow, m.group(0), flags):
                            used[i] += 1
                            allowed = True
                    if not allowed:
                        near = words[max(0, m.start() - 50):m.end() + 50].strip()
                        problems.append("%s %s: '%s' in: ...%s..." % (label, name, m.group(0), near))
        for href in re.findall(r'\b(?:href|src)="([^"]+)"', text):
            if re.match(r"(https?:|mailto:)", href):
                continue
            path, _, anchor = href.partition("#")
            target = path or name
            if not os.path.exists(os.path.join(SITE, target)):
                problems.append("links %s: %s leads to no file" % (name, href))
            elif target == "workbench.html" and "/" in anchor:
                if anchor not in lessons:
                    problems.append("links %s: %s names no program of learn.json" % (name, href))
            elif anchor and target in ids and anchor not in ids[target]:
                problems.append("links %s: %s names no id" % (name, href))
        if len(re.findall(r"<h1\b", text)) != 1:
            problems.append("shape %s: %d h1" % (name, len(re.findall(r"<h1\b", text))))
        for needle, what in ((RADAR, "the Softanza Radar line"), ("a Softanza project</a>", "the Softanza foot"),
                             ('<meta name="description" content="', "a description"),
                             ("Released under the <a", "the licence in the foot")):
            if needle not in text:
                problems.append("shape %s: lacks %s" % (name, what))
        description = re.search(r'<meta name="description" content="([^"]*)"', text)
        if description and not 60 <= len(description.group(1)) <= 200:
            problems.append("shape %s: its description is %d characters" % (name, len(description.group(1))))
    for i, (page, allow, reason) in enumerate(ALLOW):
        if not used[i]:
            problems.append("words: the exception for %s is used by nothing" % page)
        if len(reason) < 12:
            problems.append("words: the exception for %s gives no reason" % page)

    # web: what a browser loads to run Haro is what vm/ holds, and the workbench's examples are the ones named
    for name in HOST_SCRIPTS:
        if not os.path.exists(os.path.join(WEB, name)) or read(os.path.join(WEB, name)) != read(os.path.join(VM_WASM, name)):
            problems.append("web: assets/web/%s is not vm/wasm/%s (--web)" % (name, name))
    for name in sorted(os.listdir(VM_SHIM)):
        if not os.path.exists(os.path.join(SHIM, name)) or read(os.path.join(SHIM, name)) != read(os.path.join(VM_SHIM, name)):
            problems.append("web: assets/vendor/browser_wasi_shim/%s is not vm/vendor's (--web)" % name)
    for key, held in json.loads(learn_json()).items():
        for n, line in enumerate(held["files"]["main.haro"].split("\n"), 1):
            if len(line.expandtabs(4)) > BENCH_COLUMNS:
                problems.append("web: the program %s, line %d, is %d columns, over %d" % (key, n, len(line.expandtabs(4)), BENCH_COLUMNS))
    # a program of the workbench is read without moving sideways: no line of it is longer than the editor shows
    # (the Principal, 2026-12-27: "write all the code so horizontal scroll is never necessary")
    for e in bench():
        for name, text in e["files"].items():
            if not name.endswith(".haro"):
                continue
            for n, line in enumerate(text.split("\n"), 1):
                if len(line.expandtabs(4)) > BENCH_COLUMNS:
                    problems.append("web: %s of the example %s, line %d, is %d columns, over %d"
                                    % (name, e["name"], n, len(line.expandtabs(4)), BENCH_COLUMNS))
    if not os.path.exists(os.path.join(WEB, "examples.json")) or read(os.path.join(WEB, "examples.json")) != examples_json():
        problems.append("web: assets/web/examples.json is not what examples/bench/index.json names (--web)")
    for name in ("haro.wasm", "forge.json", "softanza.json", "BUILD.json", "workbench.js", "THIRD-PARTY-NOTICES.txt"):
        if not os.path.exists(os.path.join(WEB, name)):
            problems.append("web: assets/web/%s is missing (--web)" % name)

    css = read(os.path.join(SITE, "assets", "haro.css"))
    light = dict(re.findall(r"(--[\w-]+):(#[0-9a-fA-F]{6})", css.split("@media (prefers-color-scheme:dark)")[0]))
    dark = dict(light)
    dark.update(re.findall(r"(--[\w-]+):(#[0-9a-fA-F]{6})",
                           css.split("@media (prefers-color-scheme:dark)")[1].split("*,*::before")[0]))
    pairs = re.findall(r"contrast:\s*(--[\w-]+)\s*\|\s*(--[\w-]+)\s*\|\s*([\d.]+)\s*\|\s*([^\n]+)", css)
    if not pairs:
        problems.append("contrast: the stylesheet names no pair")
    for fg, bg, least, label in pairs:
        for scheme, colours in (("light", light), ("dark", dark)):
            ratio = contrast(colours[fg], colours[bg])
            if ratio < float(least):
                problems.append("contrast %s: %s on %s is %.2f, under %s (%s)" % (scheme, fg, bg, ratio, least, label.strip()))
    for needle, what in (("--read:21px", "running text of 21 px"), ("--small:18px", "a foot of 18 px"),
                         (".nav a:last-child{border-bottom:0}", "a phone menu with no line under its last entry"),
                         ("text-decoration:underline", "a link underlined in a sentence")):
        if needle not in css:
            problems.append("rules: the stylesheet lacks %s" % what)
    # flow: one program under the other, each on the whole width, and no line of one too long for it
    for rule in re.findall(r"\.pair[^{},]*\{[^}]*\}", css):
        if "grid" in rule or "flex" in rule or "float" in rule:
            problems.append("flow: the stylesheet sets programs side by side: " + rule[:90])
    for name, text in sorted(pages.items()):
        for block in re.findall(r"(?s)<figure class=\"listing\">(?:<figcaption.*?</figcaption>)?\s*<pre>(.*?)</pre>", text):
            for line in html.unescape(re.sub(r"<[^>]+>", "", block)).split("\n"):
                if len(line.expandtabs(4)) > CODE_COLUMNS and not any(name == p and held in line for p, held, _ in KEPT_LINES):
                    problems.append("flow %s: a line of %d characters, over %d: %s" % (name, len(line.expandtabs(4)), CODE_COLUMNS, line.strip()[:60]))
    for size in re.findall(r"font-size:(\d+)px", css):
        if int(size) < 13:
            problems.append("rules: a text of %s px" % size)
    return len(pairs)


def main():
    args = sys.argv[1:]
    problems = []
    if "--web" in args:
        engine = args[args.index("--engine") + 1] if "--engine" in args else os.path.join(REPO, "runtime", "engine-web")
        put_web(args[args.index("--web") + 1], engine)
    if "--run" in args or "--web" in args:
        answers = run_examples()
        write(ANSWERS, json.dumps(answers, indent=1, ensure_ascii=False) + "\n")
        print("ran %d examples on %s" % (len(answers), haro_exe()))
    elif "--verify" in args:
        answers = json.loads(read(ANSWERS))
        now = run_examples()
        for name in sorted(now):
            if now[name] != answers.get(name):
                problems.append("verify: %s answers otherwise than the record" % name)
        print("verified %d examples on %s" % (len(now), haro_exe()))
    else:
        answers = json.loads(read(ANSWERS)) if os.path.exists(ANSWERS) else {}

    year = datetime.date.today().year
    guide_lines = guide_files(answers, problems)
    pages = {}
    lists = dict(text_pages(answers, problems, pages, year), **speed())
    write(os.path.join(WEB, "learn.json"), learn_json())
    for source in sorted(os.listdir(SRC)):
        if not source.endswith(".html"):
            continue
        head, _, body = read(os.path.join(SRC, source)).partition("\n---\n")
        meta = dict((k.strip(), v.strip()) for k, v in (line.split(":", 1) for line in head.split("\n") if ":" in line))
        for key in ("title", "description") + (() if meta.get("hero") == "yes" else ("kicker", "h1", "lede")):
            if key not in meta:
                problems.append("%s: its header lacks %s" % (source, key))
                meta[key] = ""
        for key in ("h1", "lede", "kicker", "title", "description"):
            if key in meta:
                for word, value in lists.items():
                    meta[key] = meta[key].replace("{{%s}}" % word, value)
                meta[key] = fill(meta[key], answers, problems, source)
        for key, value in lists.items():
            body = body.replace("{{%s}}" % key, value)
        pages[source] = layout(meta, fill(body, answers, problems, source), year)
    for name, text in pages.items():
        write(os.path.join(SITE, name), text)
    # llms.txt: the site in plain text, for an AI agent that reads before it writes
    order = ["index.html"] + [href for _, _, href in NAV] + ["start.html"] + [name + ".html" for name, _, _ in texts() if name.startswith("learn-")]
    web = web_build()
    lines = ["# Haro", "",
             "> Haro is the language of languages of the Softanza project, made for agentic programming: a team "
             "declares the language of its domain, AI agents write in it, and a court judges every sentence. "
             "Its purpose is governed AI: AI agents do the work inside rules that people declared, and a program keeps "
             "those rules. Haro is the first programming language built on refinement-oriented programming.", "",
             "Haro %s for Windows and Linux: %s/releases/tag/%s (MIT licence)." % (RELEASE["version"], REPO_URL, RELEASE["tag"]),
             "Haro runs in a web page too, as WebAssembly: the workbench page holds Haro %s." % web.get("version", ""),
             "", "## Pages", ""]
    for name in order:
        if name in pages:
            title = html.unescape(re.search(r"<title>(.*?)</title>", pages[name]).group(1))
            about = html.unescape(re.search(r'<meta name="description" content="([^"]*)"', pages[name]).group(1))
            lines.append("- [%s](%s): %s" % (title, name, about))
    lines += ["", "## For an AI assistant that writes Haro", "",
              "- [Writing Haro](agent/HARO.md): the loop to follow, one finished program and the rules of the language, in %d lines" % guide_lines,
              "- [The whole reference](agent/REFERENCE.md): every form, built-in, declaration part and refusal, each example with its measured answer, and the command line",
              "- [Every form of the guide in one program](%s/blob/main/site/examples/forms.haro)" % REPO_URL,
              "", "## Source and documents", "",
              "- [The repository](%s): the virtual machine, the compiler, the forge and every court" % REPO_URL,
              "- [The charter](%s/blob/main/doc/CHARTER.md): the design and its decisions, D1 to %s" % (REPO_URL, last_decision()),
              "- [The principles](%s/blob/main/doc/PRINCIPLES.md): each founding rule and its reason" % REPO_URL,
              "- [The examples of this site](%s/tree/main/site/examples): each one run by the site's build" % REPO_URL, ""]
    write(os.path.join(SITE, "llms.txt"), "\n".join(lines))
    pairs = check(pages, problems)
    print("%d pages written, the guide in %d lines, %d examples, %d colour pairs measured" % (len(pages), guide_lines, len(answers), pairs))
    if problems:
        for p in problems:
            print("  FAIL", p)
        print("%d problem(s)" % len(problems))
        return 1
    print("the checks pass")
    return 0


if __name__ == "__main__":
    sys.exit(main())
