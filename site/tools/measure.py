"""Times the programs of examples/speed/ in Haro, Python and JavaScript and writes examples/speed/times.json, which the comparison page
shows. A person runs it, on a quiet machine: it is no part of the build, which only reads what it wrote.

    python -I site/tools/measure.py <haro> [--runs=5] [--minutes=8] [--full]

Each program is timed whole, from the command to the end. The three languages run one after another in a round, and just before and just
after the round a fixed loop says at what pace the machine runs. A round counts when the two agree within a tenth, so the three languages ran at
one pace, and when that pace is no slower than one and a half times the best met in the whole run. With --full it counts only within a
tenth of the best: a laptop's processor slows down while other work runs, and the times then are longer for the three. Rounds go on until
every task has `runs` that count, or the time is up and nothing is written. The least time of each language over the rounds that count is
kept. The three programs' answers must agree, or nothing is written.
"""
import datetime
import json
import os
import platform
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SPEED = os.path.normpath(os.path.join(HERE, "..", "examples", "speed"))
TASKS = [("start", "Start, print one line, end", "The time before a program does its first useful thing."),
         ("matrix", "A product of two tables, 400 by 400", "In Haro, by Softanza's engine."),
         ("stats", "Mean, median and spread of a million numbers", "In Haro, by Softanza's engine."),
         ("count", "A million words counted", "A map of 5,003 keys, read and written a million times."),
         ("loop", "20 million turns of a loop", "Adding the multiples of 3 and of 5."),
         ("sieve", "The primes up to 3 million", "A row of 3 million booleans, written and read by place."),
         ("calls", "7 million function calls", "Fibonacci of 32, written with a function that calls itself."),
         ("orbit", "3 million steps of an orbit", "Arithmetic on floats, with a square root at each step.")]


def cpu():
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-Command", "(Get-CimInstance Win32_Processor).Name"], capture_output=True, text=True).stdout.strip()
        return out or platform.processor()
    except OSError:
        return platform.processor()


def pace():
    best = 9e9
    for _ in range(4):
        t0 = time.perf_counter()
        x = 0
        for i in range(400000):
            x += i & 7
        best = min(best, time.perf_counter() - t0)
    return best


def main():
    haro = os.path.abspath(sys.argv[1])
    given = lambda name, usual: int(next((a.split("=")[1] for a in sys.argv if a.startswith("--%s=" % name)), usual))
    runs, minutes = given("runs", 5), given("minutes", 8)
    env = dict(os.environ)
    for name in ("STZ_MATRIX", "STZ_STATS"):
        if not os.path.exists(env.get(name, "")):
            sys.exit(name + " names the engine's library file, and is not set to one")
    ways = [("Haro", [haro], ".haro"), ("Python", [sys.executable, "-I"], ".py"), ("JavaScript", ["node"], ".js")]
    for _, cmd, ext in ways:  # the first start of each is the disk's
        subprocess.run(cmd + ["start" + ext], cwd=SPEED, capture_output=True, env=env)
    top = min(pace() for _ in range(10))
    rounds = {name: [] for name, _, _ in TASKS}
    slow = 1.1 if "--full" in sys.argv else 1.5
    good = lambda name: [r for r in rounds[name] if r[0] <= top * slow and r[1] <= 1.1]
    end = time.time() + minutes * 60
    while any(len(good(n)) < runs for n in rounds):
        if time.time() > end:
            print("rounds that count: " + ", ".join("%s %d of %d" % (n, len(good(n)), len(rounds[n])) for n in rounds))
            sys.exit("the machine ran at full pace too seldom: nothing is written")
        for name in rounds:
            if len(good(name)) >= runs:
                continue
            before = pace()
            if before > top * slow:
                top = min(top, before)
                time.sleep(0.3)
                continue
            took, answers = {}, {}
            for way, cmd, ext in ways:
                t0 = time.perf_counter()
                r = subprocess.run(cmd + [name + ext], cwd=SPEED, stdin=subprocess.DEVNULL, capture_output=True, env=env)
                took[way] = time.perf_counter() - t0
                if r.returncode != 0:
                    sys.exit("%s%s ended with %d: %s" % (name, ext, r.returncode, (r.stdout + r.stderr)[-300:]))
                answers[way] = r.stdout.decode().split()
            if len({tuple(a) for a in answers.values()}) != 1:
                sys.exit("%s: the answers differ: %r" % (name, answers))
            after = pace()
            top = min(top, before, after)
            rounds[name].append((max(before, after), max(before, after) / min(before, after), took))
    tasks = []
    for name, title, about in TASKS:
        kept = good(name)
        best = {w: min(t[w] for _, _, t in kept) for w, _, _ in ways}
        tasks.append({"name": name, "title": title, "about": about, "rounds": len(kept), "seconds": {w: round(best[w], 4) for w in best}})
        print("%-7s %s   %d rounds of %d count" % (name, "  ".join("%s %.3f" % (w, best[w]) for w in best), len(kept), len(rounds[name])), flush=True)
    said = subprocess.run([haro, "version"], capture_output=True, text=True).stdout.split()
    json.dump({"date": datetime.date.today().isoformat(), "machine": cpu(), "system": platform.system() + " " + platform.release(), "runs": runs,
               "versions": {"Haro": said[1].rstrip(","), "Python": platform.python_version(),
                            "JavaScript": subprocess.run(["node", "--version"], capture_output=True, text=True).stdout.strip().lstrip("v")},
               "commit": said[-1], "tasks": tasks}, open(os.path.join(SPEED, "times.json"), "w", encoding="utf-8", newline="\n"), indent=1)
    print("written")


main()
