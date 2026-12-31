"""The line a refusal names (HF-229): python -I spike/v103/line/court.py [<haro.exe> ...] [--all] [--plant]

Each program of cases.py holds a statement that is refused when it runs, and says which. The run's report must name a line of that
statement, and a report from inside a function a line of the call as well. A `.ring` file keeps the lines its own language names. Several
programs of haro must also print the same bytes. An error that a `finally` lets go on is reported as without the `finally`. With --plant one expectation is wrong, and the court must fail.
"""
import concurrent.futures as cf
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(os.path.dirname(os.path.dirname(HERE)))]
import cases as line_cases  # noqa: E402
import paths  # noqa: E402

LINE = re.compile(rb"(?m)^(?:Called from line |Line )(\d+)\b")


def run(exe, folder, name):
    env = dict(os.environ, HARO_NOCACHE="1")
    p = subprocess.run([exe, name], cwd=folder, env=env, capture_output=True, stdin=subprocess.DEVNULL, timeout=60)
    return p.returncode, (p.stdout + p.stderr).replace(b"\r\n", b"\n")


def judge(exe, folder, name, rows, what):
    code, said = run(exe, folder, name)
    lines = [int(x) for x in LINE.findall(said)]
    # a report names the refusal first, then the calls from the inside out: the marks are written in the order of the file
    want = list(rows)
    if len(want) == 2 and "a function given" not in what:
        want = [want[1], want[0]]
    if b"Haro refused this" in said or b"(E1)" in said:
        return said, "is refused for its form, which is not what it asks"
    if not lines:
        return said, "names no line: " + said[-160:].decode("utf-8", "replace").replace("\n", " | ")
    for i, (lo, hi) in enumerate(want):
        if i >= len(lines):
            return said, f"names {len(lines)} line(s) where {len(want)} are due"
        if not lo <= lines[i] <= hi:
            return said, f"names line {lines[i]}, the statement is on {lo}" + (f" to {hi}" if hi > lo else "")
    return said, ""


def through(exe, folder):
    """the programs of THROUGH whose report changes with their `finally`"""
    wrong = []
    for i, (name, text) in enumerate(line_cases.THROUGH.items()):
        said = []
        for w, t in (("with", re.sub("(?m)^~", "", text)), ("without", re.sub("(?m)^~.*$", "", text))):
            with open(os.path.join(folder, "t.haro"), "w", encoding="utf-8", newline="\n") as f:
                f.write(t)
            out = run(exe, folder, "t.haro")[1]
            said.append(out[out.rfind(b"\nLine "):] if b"\nLine " in out else out)
        if said[0] != said[1] or b"\nLine " not in said[0] or b"Haro refused this" in said[0]:
            wrong.append((name, "with it: " + repr(said[0])[:300] + "\n      without: " + repr(said[1])[:300]))
    return wrong


def main():
    exes = [os.path.abspath(a) for a in sys.argv[1:] if not a.startswith("--")] or [paths.HARO_VM, paths.TWIN]
    show = 10**9 if "--all" in sys.argv else 25
    found = [(n, t, rows, "haro") for n, t, rows in line_cases.programs()]
    found += [(f"ring / {n}", t, [(line, line)], "ring") for n, (t, line) in line_cases.RING.items()]
    if "--plant" in sys.argv:
        found[0] = found[0][:2] + ([(1, 1)], "haro")
    bad = 0
    with tempfile.TemporaryDirectory(prefix="haro-line-") as folder:
        for i, (_, text, _, kind) in enumerate(found):
            with open(os.path.join(folder, f"p{i}.{kind}"), "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
        answers = []
        for exe in exes:
            with cf.ThreadPoolExecutor(6) as pool:
                got = list(pool.map(lambda i: judge(exe, folder, f"p{i}.{found[i][3]}", found[i][2], found[i][0]), range(len(found))))
            wrong = [(found[i][0], w) for i, (_, w) in enumerate(got) if w]
            print(f"{exe}: {len(found)} programs, {len(found) - len(wrong)} name the right line, {len(wrong)} do not")
            for name, w in wrong[:show]:
                print(f"   {name}: {w}")
            bad += len(wrong)
            wrong = through(exe, folder)
            print(f"   {len(line_cases.THROUGH) - len(wrong)} of {len(line_cases.THROUGH)} programs report the same with and without a finally")
            for name, w in wrong:
                print(f"   {name}: {w}")
            bad += len(wrong)
            answers.append([s for s, _ in got])
        for exe, a in zip(exes[1:], answers[1:]):
            other = [found[i][0] for i in range(len(found)) if a[i] != answers[0][i]]
            print(f"{exe}: {len(other)} programs answer other bytes than the first program" + "".join(f"\n   {n}" for n in other[:show]))
            bad += len(other)
    print("LINE COURT: " + ("passed" if not bad else f"{bad} FAILED"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
