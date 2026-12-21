"""Count every symbol (`:Word`) in the .haro files of every repository of this machine that tracks them, by the job it does.
Read from the text, at a stated ref per repository (origin/main where there is one, else HEAD). Run with python -I.

A symbol is `:` followed by a letter, where the `:` does not follow a letter, a digit, `_`, `]` or `)` (that is a map's key
separator, `["ada": 36]`, or a slice). Comments (`#`, `//`, `/* */` on one line) and texts ("...", '...', `...`) are blanked
first, so a symbol in prose is not counted. Each symbol is put in the FIRST job whose pattern holds at its place:

  KEY_READ    v[:name]                          a keyed read of a pair list: a map's job
  PAIR_KEY    [:id, value]                       the first item of a pair: a map's key or a record's field
  CASE        case :slow                         a branch of a closed set: a choice's job
  ASSIGNED    tMode = :slow                      given to a name at a statement's start (`=` there assigns)
  COMPARED    x = :last, :last = x, x != :To     compared with a value: a choice's job, or a named parameter's
  ARGUMENT    F(:This, ...), F(x, :With, ...)    given to a call: a named argument's job, or a choice value
  LIST_ITEM   [:multiline, :dotmatchesall]       an item of a list that is not a pair's key: a set of flags
  OTHER       everything else (assigned, returned, joined)

The job is a reading of the place, not of the intent: `F(:Upper)` may be a choice value or a named parameter, and the
count of the named-parameter test is separate: NAMED_TEST is a COMPARED symbol whose other side is a parameter's or an
item's first item (`pxIn[1] = :In`, `this.Item(1) = :torowsnumbers`), the idiom by which a function reads a named parameter."""
import collections
import os
import re
import subprocess
import sys

ROOT = 'D:/GitHub'
REPOS = ['stzlib', 'haro', 'aicha', 'hardware-study', 'harness-vision', 'iris', 'maqeen', 'marbooha', 'stzfoundry',
         'stzradar', 'takamba', 'testoor-book', 'testoor', 'zindara']

SYM = re.compile(r'(?<![A-Za-z0-9_\]\)]):([A-Za-z][A-Za-z0-9_]*)')
STR = re.compile(r'"[^"\n]*"|\'[^\'\n]*\'|`[^`\n]*`')
JOBS = ['KEY_READ', 'PAIR_KEY', 'CASE', 'ASSIGNED', 'NAMED_TEST', 'COMPARED', 'ARGUMENT', 'LIST_ITEM', 'OTHER']


def blank(line):
    line = STR.sub(lambda m: '"' + ' ' * (len(m.group(0)) - 2) + '"', line)
    line = re.sub(r'/\*.*?\*/', lambda m: ' ' * len(m.group(0)), line)
    for mark in ('#', '//'):
        i = line.find(mark)
        if i >= 0:
            line = line[:i]
    return line


def job(line, s, e):
    before, after = line[:s].rstrip(), line[e:].lstrip()
    if before.endswith('[') and after.startswith(']'):
        return 'KEY_READ'
    if before.endswith('[') and after.startswith(','):
        return 'PAIR_KEY'
    if re.search(r'(^|\s)case$', before):
        return 'CASE'
    if re.match(r'^\s*(?:if\s+|elseif\s+|while\s+|but\s+)?', before) and re.fullmatch(r'\s*[A-Za-z_@$][\w.@$]*(\[[^\]]*\])*\s*=', before):
        return 'ASSIGNED'
    if re.search(r'(=|!=|<>)$', before) or re.match(r'(=|!=|<>)', after):
        if re.search(r'(\bp\w*\s*\[\s*1\s*\]|Item\s*\(\s*1\s*\))\s*(=|!=|<>)$', before) or \
           re.match(r'(=|!=|<>)\s*(p\w*\s*\[\s*1\s*\]|[\w.]*Item\s*\(\s*1\s*\))', after):
            return 'NAMED_TEST'
        return 'COMPARED'
    if re.search(r'[A-Za-z0-9_]\s*\($', line[:s]) or (re.search(r',$', before) and paren_open(line[:s])):
        return 'ARGUMENT'
    if before.endswith(('[', ',')):
        return 'LIST_ITEM'
    return 'OTHER'


def paren_open(text):
    """the innermost open bracket before this place is a call's '(' (not a list's '[')"""
    stack = []
    for ch in text:
        if ch in '([':
            stack.append(ch)
        elif ch in ')]' and stack:
            stack.pop()
    return bool(stack) and stack[-1] == '('


def ref_of(repo):
    for r in ('origin/main', 'HEAD'):
        p = subprocess.run(['git', '-C', repo, 'rev-parse', '--short', r], capture_output=True, text=True)
        if p.returncode == 0:
            return r, p.stdout.strip()
    return None, None


def main():
    total = collections.Counter()
    words = collections.Counter()
    print(f'{"repository":16} {"ref":22} {"files":>6} ' + ' '.join(f'{j:>9}' for j in JOBS) + f' {"all":>7}')
    for name in REPOS:
        repo = f'{ROOT}/{name}'
        ref, sha = ref_of(repo)
        files = subprocess.run(['git', '-C', repo, 'ls-tree', '-r', '--name-only', ref], capture_output=True,
                               text=True, encoding='utf-8').stdout.split('\n')
        files = [f for f in files if f.endswith('.haro')]
        c = collections.Counter()
        with_sym = 0
        for f in files:
            text = subprocess.run(['git', '-C', repo, 'show', f'{ref}:{f}'], capture_output=True,
                                  encoding='utf-8', errors='replace').stdout
            hit = False
            for raw in text.split('\n'):
                line = blank(raw)
                for m in SYM.finditer(line):
                    c[job(line, m.start(), m.end())] += 1
                    words[m.group(1).lower()] += 1
                    hit = True
            with_sym += hit
        total += c
        print(f'{name:16} {ref + " " + sha:22} {with_sym:>6} ' + ' '.join(f'{c[j]:>9}' for j in JOBS) +
              f' {sum(c.values()):>7}')
    print(f'{"ALL":16} {"":22} {"":>6} ' + ' '.join(f'{total[j]:>9}' for j in JOBS) + f' {sum(total.values()):>7}')
    print('distinct words (case ignored):', len(words))
    print('most frequent:', ', '.join(f'{w} {n}' for w, n in words.most_common(25)))


if __name__ == '__main__':
    main()
