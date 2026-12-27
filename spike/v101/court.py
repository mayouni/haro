"""Haro v0.101 (HARO-HOOK-01): every case of v101/fixtures.json on haro and on its checked build, the same bytes on both. A case's
folder is runtime/v101/court/<build>/<id>/; its files are written there and `haro <args>` runs in it, given on its standard input
what the case names: `input`, a JSON object in which `<case>` stands for the case's folder; `stdin_text`, a text as it is; or
`stdin_spaces`, that many spaces. The case passes when the exit code is the fixture's, every `err_has` is in the standard error
(`err_empty`: it is empty), and the standard output is what the case names: empty; or holding every `out_has` and no `out_hasnt`; or, for `reason_has`,
the hook's answer -- one line in ASCII alone, a JSON object whose `decision` is "block" and whose `reason` holds every `reason_has`
and, for `report_is_check`, is byte for byte the standard output of `haro check` on that path. For `each_refused`, every `print` line of the case's file is run alone too, and the run must
refuse it with that code: the check says nothing the run does not.

  python spike/v101/court.py                haro and the checked build, as paths.py finds them
  python spike/v101/court.py --vm X.exe      one build only (the plants; --tag <name> gives a run its own folder, so runs stand side by side)
  python spike/v101/court.py --plant         the guard's own plant: one fixture's exit doctored, so the court must fail
"""
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SPIKE = os.path.dirname(HERE)
ROOT = os.path.dirname(SPIKE)
sys.path.insert(0, ROOT)
PLANT = '--plant' in sys.argv
VM = os.path.abspath(sys.argv[sys.argv.index('--vm') + 1]) if '--vm' in sys.argv else None
TAG = sys.argv[sys.argv.index('--tag') + 1] if '--tag' in sys.argv else 'vm'
sys.argv = [sys.argv[0]]
# a failure is printed with the text it is about, whatever the characters: a pipe's own code page stopped the court at H26
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import paths

WORK = os.path.join(ROOT, 'runtime', 'v101', 'court')


def write(d, files, encoding='utf-8'):
    for rel, text in files.items():
        p = os.path.join(d, *rel.split('/'))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, 'w', encoding=encoding, newline='\n').write(text)


def placed(value, d, slashes):
    """A fixture's path: `<case>` is the case's folder, the rest joined as this system joins a path (or with forward slashes)."""
    if not value.startswith('<case>'):
        return value
    rest = [x for x in value[len('<case>'):].split('/') if x]
    p = os.path.join(d, *rest) if rest else d
    return p.replace('\\', '/') if slashes else p


def filled(node, d, slashes):
    if isinstance(node, dict):
        return {k: filled(v, d, slashes) for k, v in node.items()}
    if isinstance(node, list):
        return [filled(v, d, slashes) for v in node]
    if isinstance(node, str):
        return placed(node, d, slashes)
    return node


def given(c, d):
    """The bytes a case gives on the standard input; none when the case names nothing."""
    if 'input' in c:
        obj = filled(c['input'], d, c.get('path_form') == 'slashes')
        return json.dumps(obj, ensure_ascii=bool(c.get('ascii'))).encode('utf-8')
    if 'stdin_text' in c:
        return c['stdin_text'].replace('<case>', d).encode('utf-8')
    if 'stdin_spaces' in c:
        return b' ' * c['stdin_spaces']
    return b''


def text(b):
    return b.decode('utf-8', 'replace').replace('\r\n', '\n')


def judge(exe, tag, fx):
    out = {}
    base = os.path.join(WORK, tag)
    shutil.rmtree(base, ignore_errors=True)
    env = dict(os.environ)
    env['HARO_NOIMAGE'] = '1'
    env.pop('HARO_PATH', None)
    for c in fx['cases']:
        d = os.path.join(base, c['id'])
        os.makedirs(d)
        write(d, c['files'])
        write(d, c.get('files_latin1', {}), 'latin-1')
        try:
            r = subprocess.run([exe] + c['args'], input=given(c, d), capture_output=True, env=env, timeout=300, cwd=d)
            said, err, rc = text(r.stdout), text(r.stderr), r.returncode
        except subprocess.TimeoutExpired:
            said, err, rc = '', 'TIMEOUT', None
        bad = []
        if rc != c['exit']:
            bad.append(f'ended with {rc}, not {c["exit"]}')
        missing = [h for h in c.get('err_has', []) if h not in err]
        if missing:
            bad.append('the standard error lacks ' + ', '.join(repr(m) for m in missing))
        if c.get('err_empty') and err:
            bad.append(f'the standard error holds {err[:160]!r}')
        reason = None
        if 'reason_has' in c:
            raw = r.stdout if rc is not None else b''
            try:
                answer = json.loads(raw.decode('ascii'))
                if not isinstance(answer, dict) or answer.get('decision') != 'block' or not isinstance(answer.get('reason'), str):
                    bad.append(f'the standard output is no hook\'s answer: {said[:160]!r}')
                else:
                    reason = answer['reason'].replace('\r\n', '\n')
                    if set(answer) != {'decision', 'reason'}:
                        bad.append(f'the answer holds {sorted(answer)}')
            except (ValueError, UnicodeDecodeError) as e:
                bad.append(f'the standard output is not one JSON object in ASCII ({type(e).__name__}): {said[:160]!r}')
            if raw.count(b'\n') != 1 or not raw.endswith(b'\n'):
                bad.append(f'the answer is not one line: {raw.count(chr(10).encode())} line ends')
            lacking = [h for h in c['reason_has'] if h not in (reason or '')]
            if lacking:
                bad.append('the reason lacks ' + ', '.join(repr(m) for m in lacking))
        elif 'out_has' in c:
            lacking = [h for h in c['out_has'] if h not in said]
            if lacking:
                bad.append('the standard output lacks ' + ', '.join(repr(m) for m in lacking))
            held = [h for h in c.get('out_hasnt', []) if h in said]
            if held:
                bad.append('the standard output holds ' + ', '.join(repr(m) for m in held))
        elif said:
            bad.append(f'the standard output holds {said[:160]!r}')
        if 'report_is_check' in c and rc is not None:
            path = placed(c['report_is_check'], d, c.get('path_form') == 'slashes')
            k = subprocess.run([exe, 'check', path], stdin=subprocess.DEVNULL, capture_output=True, env=env, timeout=300, cwd=d)
            if text(k.stdout) != reason or not reason:
                bad.append(f'the reason is not the report of haro check: {(reason or "")[:160]!r} against {text(k.stdout)[:160]!r}')
        # what the check says of a line, the run says of it: each `print` line of the file, run alone, is refused with that code
        if 'each_refused' in c:
            lines = [x for x in c['files']['one.haro'].split('\n') if x.startswith('print ')]
            for k, line in enumerate(lines):
                open(os.path.join(d, f'line{k}.haro'), 'w', encoding='utf-8', newline='\n').write(line + '\n')
                q = subprocess.run([exe, f'line{k}.haro'], stdin=subprocess.DEVNULL, capture_output=True, env=env, timeout=300, cwd=d)
                if q.returncode == 0 or f'Error ({c["each_refused"]})' not in text(q.stdout + q.stderr):
                    bad.append(f'the run does not refuse {line!r}: {text(q.stdout + q.stderr)[:120]!r}')
        # the case's folder differs between the builds; in a JSON text its separators are written twice
        shown = said + '\x1f' + err
        for form in (json.dumps(d)[1:-1], d, d.replace('\\', '/')):
            shown = shown.replace(form, '<case>')
        out[c['id']] = (not bad, '; '.join(bad) + ('' if not bad else f' -- said {(said + err)[-300:]!r}'), f'{rc}|{shown}')
    return out


def main():
    fx = json.load(open(os.path.join(HERE, 'fixtures.json'), encoding='utf-8'))
    if PLANT:
        for c in fx['cases']:
            if c['id'] == 'H02':
                c['exit'] = 2
    builds = [(TAG, VM)] if VM else list(zip(('haro', 'checked'), paths.need_bins()))
    results = [(tag, judge(exe, tag, fx)) for tag, exe in builds]
    fails = 0
    for c in fx['cases']:
        line, good = [], True
        for tag, r in results:
            ok, why, _ = r[c['id']]
            good = good and ok
            line.append(f'{tag} {"pass" if ok else "FAIL"}' + ('' if ok else f' ({why})'))
        if len(results) == 2 and results[0][1][c['id']][2] != results[1][1][c['id']][2]:
            good = False
            line.append('D41 FAIL: the two builds differ')
        fails += 0 if good else 1
        print(f"{c['id']} {'pass' if good else 'FAIL'}  {c['what']}" + ('' if good else '  -- ' + '; '.join(line)))
    n = len(fx['cases'])
    print(f'v0.101: {n - fails} of {n} pass on ' + ' and '.join(t for t, _ in builds))
    sys.exit(1 if fails else 0)


main()
