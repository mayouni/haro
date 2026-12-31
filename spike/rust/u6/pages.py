"""Haro in a browser, for away.py: every task run by web.mjs in Node, on the haro.wasm that is asked. A browser starts no program and has one folder, so a
program that runs in another folder than its own, or under a copy of haro, is not asked."""
import base64
import json
import os
import re
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
LANES = 6


def b64(b):
    return base64.b64encode(b).decode()


def fits(unit, p):
    if unit == 'u3':
        return p.cwd == '' and not isinstance(p.stdin, tuple)
    return all(s[0] != 'another' and not (s[0] == 'run' and s[2]) for s in p.steps)


class Pages:
    def __init__(self, at, ms, sequence):
        self.at, self.ms, self.sequence, self.started = at, ms, sequence, 0
        os.makedirs(at, exist_ok=True)

    def step(self, s):
        if s[0] == 'run':
            return ['run', s[1], s[3], b64(s[4])]
        if s[0] == 'write':
            return ['write', s[1].replace('\\', '/'), b64(s[2])]
        if s[0] == 'damage':
            return ['damage', s[1], 'text', b64(s[2])] if isinstance(s[2], bytes) else ['damage', s[1], s[2], 0] if isinstance(s[2], str) else ['damage', s[1], 'at', s[2]]
        return list(s)

    def ask(self, exe, ps):
        blobs, index, items = [], {}, []
        for unit, p in ps:
            files = {}
            for name, f in p.files.items():
                f = self.ms[unit].bytes_of(f)
                if f not in index:
                    index[f] = len(blobs)
                    blobs.append(b64(f))
                files[name] = index[f]
            env = {'HARO_UTC_OFFSET': '60'}
            if unit == 'u3':
                env.update(HARO_NOIMAGE='1', HARO_CACHE='.haro-cache')
                steps = [['run', p.args, p.env, b64(p.stdin)]]
            else:
                env['HARO_CACHE'] = '.kept/images'
                steps = [self.step(s) for s in p.steps]
            items.append({'files': files, 'env': env, 'steps': steps, 'limit': int(p.limit * 1500)})
        self.started += 1
        given, back = (os.path.join(self.at, '%s-%d.json' % (n, self.started)) for n in ('tasks', 'answers'))
        with open(given, 'w', encoding='utf-8') as f:
            json.dump({'blobs': blobs, 'items': items}, f)
        subprocess.run(['node', '--stack-size=60000', os.path.join(HERE, 'web.mjs'), exe, given, back, str(LANES)], check=True)
        with open(back, encoding='utf-8') as f:
            said = json.load(f)
        os.remove(given)
        os.remove(back)
        return [self.answer(unit, a) for (unit, _), a in zip(ps, said)]

    def answer(self, unit, a):
        said = [(base64.b64decode(o), base64.b64decode(e), c) for o, e, c in a['said']]
        files = {n: base64.b64decode(b) if isinstance(b, str) else b for n, b in a['files'].items()}
        if unit == 'u3':
            return said[0] + (files,)
        m = self.ms[unit]
        return self.sequence(m, said, files, 'no file of its own')
