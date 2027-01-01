"""HARO-OFHOLDS-01, counted: what v0.105 refuses in every repository of this machine that v0.104 let pass.

  python -I spike/v105/estate.py check <haro 0.104> <haro 0.105> [repository ...]   the errors that `haro check` of the second names and the first does
                                                                                    not, in each tracked .haro file: what a file shows alone
  python -I spike/v105/estate.py run <the planted haro 0.105> [words]               Softanza's own .haro tests, run with the refusal off and its count on
  python -I spike/v105/estate.py say                                                what both found, without asking again

It is v104/estate.py with another question. Files are read where they stand, and nothing is written in any repository.
"""
import importlib.util
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('estate104', os.path.join(os.path.dirname(HERE), 'v104', 'estate.py'))
before = importlib.util.module_from_spec(spec)
spec.loader.exec_module(before)
before.WORK = WORK = os.path.join(before.ROOT, 'runtime', 'v105', 'estate')
before.FIND = re.compile(r'^\s+(\d+):(\d+)\s+error\s+(haro/[\w-]+\n\s+.*)', re.M)


def check(old, new, names):
    ask = before.one

    def both(exe, cwd, name):
        now = ask(exe, cwd, name)
        was = ask(old, cwd, name) if now else []
        return None if now is None or was is None else [x for x in now if x not in was]
    before.one = both
    before.check(new, names)


def run(exe, words):
    really = before.subprocess.Popen

    def popen(args, env=None, **k):
        if env and env.get('HARO_PLANT') == 'unjudged':
            env = {**env, 'HARO_PLANT': 'unjudged,askcount'}
        return really(args, env=env, **k)
    before.subprocess.Popen = popen
    before.run(exe, words)


def say():
    for f in sorted(os.listdir(WORK)):
        if f.startswith('check-'):
            d = json.load(open(os.path.join(WORK, f), encoding='utf-8'))
            print('%-16s %-10s %5d files  %4d lines in %3d files%s' % (f[6:-5], d['commit'][:9], d['files'], sum(map(len, d['found'].values())), len(d['found']),
                  '  not answered: %d' % len(d['late']) if d['late'] else ''))
            for name, found in d['found'].items():
                for line, said in found:
                    print('    %s:%d  %s' % (name, line, ' '.join(said.split())[:200]))
    if os.path.exists(os.path.join(WORK, 'run.json')):
        d = json.load(open(os.path.join(WORK, 'run.json'), encoding='utf-8'))
        rows = [x.split('\t') for x in d['lines'] if x.startswith('attribute\t')]
        print('\nrun: %d .haro tests of stzlib %s, %s' % (d['tests'], d['commit'], d['ends']))
        print('%d places in %d files' % (len(rows), len({r[4] for r in rows})))
        for r in sorted(rows, key=lambda r: (r[4], int(r[5]))):
            print('    %s:%s  %s' % (r[4].replace('\\', '/').split('/libraries/')[-1], r[5], r[1][:200]))


if __name__ == '__main__':
    os.makedirs(WORK, exist_ok=True)
    what = sys.argv[1] if len(sys.argv) > 1 else 'say'
    if what == 'check':
        check(os.path.abspath(sys.argv[2]), os.path.abspath(sys.argv[3]), sys.argv[4:])
    elif what == 'run':
        run(os.path.abspath(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else '')
    else:
        say()
