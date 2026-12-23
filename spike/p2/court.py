"""HARO-PARSER-01, rung P2 (doc/PARSER.md): what Haro's own parser cannot read it refuses by name, at its line, before anything runs.

  R cases   the run ends with 1, prints nothing of the program, and says the refusal: its line, its words, what was written; `haro check`
            ends with 1 and gives that one error at that line and no other finding; neither names another language
  K cases   the program runs and prints what the fixture says, or (out: null) what it prints with the old pipeline
  D41       the two builds print the same bytes

  python spike/p2/court.py [--vm X.exe] [--only R11,K02]
"""
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
ARGS = sys.argv[1:]
VM = os.path.abspath(ARGS[ARGS.index('--vm') + 1]) if '--vm' in ARGS else None
ONLY = ARGS[ARGS.index('--only') + 1].split(',') if '--only' in ARGS else None
sys.argv = [sys.argv[0]]
import paths

WORK = os.path.join(ROOT, 'runtime', 'p2', 'court')


def call(exe, args, parser):
    env = dict(os.environ, HARO_NOIMAGE='1', HARO_PARSER=parser)
    env.setdefault('HARO_HOME', os.path.dirname(HERE))
    try:
        r = subprocess.run([exe] + args, capture_output=True, cwd=WORK, env=env, timeout=15, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return -1, 'no answer in 15 s'
    return r.returncode, (r.stdout + b'\n--stderr--\n' + r.stderr).decode('utf-8', 'replace').replace('\r\n', '\n')


def refusal(exe, c):
    name = c['id'] + '.haro'
    code, out = call(exe, [name], 'own')
    bad = []
    word = c['word']
    if code != 1:
        bad.append('the run ended with %s' % code)
    if re.search(r'^BEFORE$', out, re.M):
        bad.append('the program ran before it was refused')
    if c['word'] is None:
        if '(' + c['why'] not in out:
            bad.append('the run does not say it: %r' % out[-300:])
    elif '(%s `%s`, line %d of %s)' % (c['why'], word, c['line'], name) not in out:
        bad.append('the run does not say it: %r' % out[:300])
    code, chk = call(exe, ['check', name], 'own')
    flat = re.sub(r'\s+', ' ', chk)
    found = re.findall(r'^  (\d+):(\d+)\s+(error|warn|perf|note)\s+(\S+)', chk, re.M)
    if code != 1:
        bad.append('check ended with %s' % code)
    if [(f[0], f[2], f[3]) for f in found] != [(str(c['line']), 'error', 'haro/refused-form')]:
        bad.append('check found %r' % found)
    if c['why'] not in flat:
        bad.append('check does not say it: %r' % flat[:300])
    if re.search(r'\bRing\b', out + chk):
        bad.append('it names another language')
    return bad, out + chk


def keep(exe, c):
    name = c['id'] + '.haro'
    code, out = call(exe, [name], 'own')
    if c['out'] is not None and 'Haro refused this statement' in c['out']:   # an Eval's text refused (v0.94) is an error the program may catch
        return ([] if code == 1 and out.startswith(c['out']) else ['got %r' % ((code, out),)]), out
    if c['out'] is not None:
        want = (0, c['out'] + '\n--stderr--\n')
    else:
        want = call(exe, [name], 'old')
    bad = [] if (code, out) == want else ['got %r, want %r' % ((code, out), want)]
    if 'check' in c:
        _, chk = call(exe, ['check', name], 'own')
        if c['check'] not in chk:
            bad.append('check does not name it %s: %r' % (c['check'], chk[:300]))
        out += chk
    return bad, out


def main():
    d = json.load(open(os.path.join(HERE, 'fixtures.json'), encoding='utf-8'))
    os.makedirs(WORK, exist_ok=True)
    cases = [(refusal, c) for c in d['refusals']] + [(keep, c) for c in d['keeps']]
    if ONLY:
        cases = [x for x in cases if x[1]['id'] in ONLY]
    for _, c in cases:
        text = c.get('text')
        if 'deep' in c:
            text = 'print "BEFORE"\nprint ' + '(' * c['deep'] + '1' + ')' * c['deep'] + '\n'
        if 'chain' in c:
            text = 'print "BEFORE"\nprint ' + ' + '.join(['1'] * c['chain']) + '\n'
        with open(os.path.join(WORK, c['id'] + '.haro'), 'w', encoding='utf-8', newline='\n') as f:
            f.write(text)
    exes = [('fast', VM)] if VM else [('fast', paths.HARO_VM), ('safe', paths.TWIN)]
    failed, seen = False, {}
    for tag, exe in exes:
        with ThreadPoolExecutor(3) as ex:
            res = list(ex.map(lambda x: x[0](exe, x[1]), cases))
        ok = 0
        for (_, c), (bad, raw) in zip(cases, res):
            seen.setdefault(c['id'], []).append(raw)
            ok += not bad
            for b in bad:
                print('  FAIL %s %s: %s' % (tag, c['id'], b))
        print('%s: %d of %d cases' % (tag, ok, len(cases)))
        failed |= ok != len(cases)
    if len(exes) == 2:
        differ = [i for i, r in seen.items() if r[0] != r[1]]
        print('D41: %s' % ('the same bytes' if not differ else 'DIFFERENT bytes: ' + ', '.join(differ)))
        failed |= bool(differ)
    if ONLY:
        print('SKIPPED every case not named by --only')
    print('FAIL' if failed else 'PASS')
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
