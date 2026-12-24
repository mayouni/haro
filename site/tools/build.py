"""Builds Haro's site and checks it.

    python -I site/tools/build.py            the pages, from src/ and the recorded answers, then the checks
    python -I site/tools/build.py --run      first run every example on haro and record what it answers
    python -I site/tools/build.py --verify   run every example and fail when an answer differs from the record

A page's words are in site/src/<name>.html: a few header lines, a line of three dashes, then the
page's body. A program shown on a page is a file of site/examples/, and what Haro answers is read
from site/examples/answers.json, which only --run writes. So no answer on the site is typed.

--run and --verify need a built haro (HARO names it; vm/zig-out/bin/haro.exe when unset) and the
forge (HARO_HOME; spike/ when unset). The build alone needs Python and nothing else.

The checks, each of which fails the build:
  words      a public page says what the project is and does (PRINCIPAL-AFFIRM-01): the phrases of
             LACK are refused, and so are the words of STYLE (the AYOUNI Writing Framework). ALLOW
             holds the exceptions, each with its reason, and an entry nothing uses is refused too.
  former     the language Softanza was first written in is named on the story page alone.
  links      every link and picture of a page leads to a file of the site, every #name to an id.
  shape      one h1, a title, a description, the Softanza foot and the Softanza Radar line.
  contrast   every pair the stylesheet names in a "contrast:" line, in its light and dark colours.
  rules      the Softanza type rules the stylesheet must hold.
"""
import datetime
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

# The release the site offers. A new release changes these lines and nothing else.
RELEASE = {
    "version": "0.94",
    "tag": "v0.94-2034f5f",
    "date": "24 December 2026",
    "windows": "haro-v0.94-2034f5f-windows-x86_64.zip",
    "linux": "haro-v0.94-2034f5f-linux-x86_64.tar.gz",
    "windows_sha": "6cb05b66369aa354cc49a1dba951970d7f178b7afce2aa02741bb75a99547315",
    "linux_sha": "dae3bbf3076278bd078c62cffdc4c2082fc430ae667d34110042e46a12cad3d8",
}
REPO_URL = "https://github.com/mayouni/haro"

NAV = [("why", "Why", "why.html"), ("languages", "Languages", "languages.html"),
       ("refinement", "Refinement", "refinement.html"), ("mission", "Mission", "mission.html"),
       ("story", "Story", "story.html"), ("book", "Book", "book.html")]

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
    ("check", "check", "refused.haro"),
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


def run_examples():
    env = dict(os.environ)
    env.setdefault("HARO_HOME", os.path.join(REPO, "spike"))
    exe = haro_exe()
    work = os.path.join(REPO, "runtime", "site", "run")
    answers = {}
    for name, kind, target in EXAMPLES:
        if kind == "haro":
            p = subprocess.run([exe, target], cwd=EX, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
        elif kind == "check":
            p = subprocess.run([exe, "check", target], cwd=EX, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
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
        entry = {"exit": p.returncode, "out": text}
        if kind == "check":
            # the report's first part: the finding. The lines after it count rules this page does not show.
            entry["out"] = text.split("\n\n")[0]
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
    return answers


def last_decision():
    """The number of the charter's latest decision, read from the charter, so no page types it."""
    numbers = re.findall(r"(?m)^- \*\*D(\d+) --", read(os.path.join(REPO, "doc", "CHARTER.md")))
    return "D%d" % max(int(n) for n in numbers)


def esc(text):
    return html.escape(text, quote=False)


def fill(body, answers, problems, page):
    def code(m):
        path = os.path.join(EX, m.group(1))
        if not os.path.exists(path):
            problems.append("%s: no example file %s" % (page, m.group(1)))
            return ""
        return esc(read(path).strip("\n"))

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

    body = re.sub(r"\{\{code:([\w.]+)\}\}", code, body)
    body = re.sub(r"\{\{record:(\w+)\}\}", record, body)
    body = re.sub(r"\{\{out:(\w+)(?:\.(\w+))?\}\}", out, body)
    for key, value in RELEASE.items():
        body = body.replace("{{%s}}" % key, value)
    body = body.replace("{{last_decision}}", last_decision())
    body = body.replace("{{repo}}", REPO_URL)
    body = body.replace("{{release_url}}", "%s/releases/tag/%s" % (REPO_URL, RELEASE["tag"]))
    body = body.replace("{{download}}", "%s/releases/download/%s" % (REPO_URL, RELEASE["tag"]))
    left = re.findall(r"\{\{[^}]*\}\}", body)
    if left:
        problems.append("%s: unfilled %s" % (page, ", ".join(sorted(set(left)))))
    return body


def layout(meta, body, year):
    nav = "".join('<a href="%s"%s>%s</a>' % (href, ' aria-current="page"' if meta.get("nav") == key else "", label)
                  for key, label, href in NAV)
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
<link rel="icon" href="assets/img/mark.svg" type="image/svg+xml">
<link rel="preload" href="assets/fonts/Fraunces-normal-300-900-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="assets/haro.css">
%(radar)s
<script src="assets/haro.js" defer></script>
</head>
<body>
<a class="skip" href="#main">Skip to the text</a>
<header class="top"><div class="wrap">
<a class="brand" href="index.html"><img src="assets/img/mark.svg" alt="" width="38" height="38"><b>Haro</b><span>A Softanza language</span></a>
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
<a class="brand" href="index.html"><img src="assets/img/mark.svg" alt="" width="38" height="38"><b>Haro</b></a>
<p>The language of languages of the Softanza project. A team declares the language of its domain, AI agents write in it, and a court judges every sentence.</p>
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
    for size in re.findall(r"font-size:(\d+)px", css):
        if int(size) < 13:
            problems.append("rules: a text of %s px" % size)
    return len(pairs)


def main():
    args = sys.argv[1:]
    problems = []
    if "--run" in args:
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
    pages = {}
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
                meta[key] = fill(meta[key], answers, problems, source)
        pages[source] = layout(meta, fill(body, answers, problems, source), year)
    for name, text in pages.items():
        write(os.path.join(SITE, name), text)
    # llms.txt: the site in plain text, for an AI agent that reads before it writes
    order = ["index.html"] + [href for _, _, href in NAV] + ["start.html"]
    lines = ["# Haro", "",
             "> Haro is the language of languages of the Softanza project, made for agentic programming: a team "
             "declares the language of its domain, AI agents write in it, and a court judges every sentence. "
             "Haro is the first programming language built on refinement-oriented programming.", "",
             "Haro %s for Windows and Linux: %s/releases/tag/%s (MIT licence)." % (RELEASE["version"], REPO_URL, RELEASE["tag"]),
             "", "## Pages", ""]
    for name in order:
        if name in pages:
            title = html.unescape(re.search(r"<title>(.*?)</title>", pages[name]).group(1))
            about = html.unescape(re.search(r'<meta name="description" content="([^"]*)"', pages[name]).group(1))
            lines.append("- [%s](%s): %s" % (title, name, about))
    lines += ["", "## Source and documents", "",
              "- [The repository](%s): the virtual machine, the compiler, the forge and every court" % REPO_URL,
              "- [The charter](%s/blob/main/doc/CHARTER.md): the design and its decisions, D1 to %s" % (REPO_URL, last_decision()),
              "- [The principles](%s/blob/main/doc/PRINCIPLES.md): each founding rule and its reason" % REPO_URL,
              "- [The examples of this site](%s/tree/main/site/examples): each one run by the site's build" % REPO_URL, ""]
    write(os.path.join(SITE, "llms.txt"), "\n".join(lines))
    pairs = check(pages, problems)
    print("%d pages written, %d examples, %d colour pairs measured" % (len(pages), len(answers), pairs))
    if problems:
        for p in problems:
            print("  FAIL", p)
        print("%d problem(s)" % len(problems))
        return 1
    print("the checks pass")
    return 0


if __name__ == "__main__":
    sys.exit(main())
