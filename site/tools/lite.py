"""The plain text the reference, the command-line page and the tutorials are written in, and what is made of it: a page's HTML, and the
Markdown an AI assistant reads. Every example such a text holds is run on haro by --run, and its answer is recorded: none is typed.

A line begins with what it is:

  ## Title {id}        a section             ### Title {id}   a part of a section
  - words              a line of a list      > words          a note
  ```haro name         a program shown, down to ```. With a name it is run, and its answer stands under it
  ```page name form:a=1 line:Ada     the same, run in a web page as the workbench runs it, with what its visitor sends and types
  ```text              words shown as they are, down to ```
  ```file name.haro    a file, shown and put in the folder where the text's sessions run
  ```session name      commands, each after `$ `, run one after another in that folder; what each printed stands under it. `$ echo $?` is
                       the code the command before ended with, NAME=value may stand first, and `< file` gives a file as the input
  | a | b | c          a row of a plain table; the first row of a table is its head
  @ Signature | answers | what it does | example      a built-in. The example is an expression, its setup lines first, split by ` ;; `;
                       `! lines` is a program whose printed lines are the answer; an example in ( ) is shown and not run
  ! CODE | when | a program that raises it, ` ;; ` between its lines | what to write instead      a refusal
  % KIND | what it declares       a part of a declaration; its seats are read from the court's own table (spike/haro_lib.haro)
  anything else        a paragraph, up to an empty line

In words, `x` is code, **x** is strong, [x](y) is a link.
"""
import concurrent.futures
import html
import os
import re
import shlex
import shutil
import subprocess

SHOW = '''
func ShownInRow(pxV)
    switch Type(pxV)
    case "STRING"
        return '"' + pxV + '"'
    case "LIST"
        tOut = ""
        for xItem in pxV
            if not IsEmpty(tOut)
                tOut += ", "
            end
            tOut += ShownInRow(xItem)
        end
        return "[" + tOut + "]"
    end
    return String(pxV)
end
'''
SHAPES = {'string': 'a text', 'namelist': '[word, word]', 'number': 'a number', 'ident': 'a word', 'citelist': '[rule:name]',
          'seatlist': '[seat: type]', 'messagelist': '[word: "text"]', 'pairlist': '[word: word]', 'pointlist': '[point: value]',
          'path': 'a path of names', 'pathlist': '[path, path]', 'typelist': '[type, type]', 'rule': 'a pattern', 'contextlist': '[place: words]'}


# seats of the court's table that the published release does not hold yet, and the version that brings them: a page lists them from that release on
LATER = {'WORLD': {'BUDGET': (0, 108), 'FACTS': (0, 108), 'SECONDS': (0, 110)}}


def esc(text):
    return html.escape(text, quote=False)


def inline(text):
    """A line's words as HTML."""
    out, parts = '', re.split(r'(`[^`]+`)', text)
    for part in parts:
        if len(part) > 2 and part[0] == '`' and part[-1] == '`':
            out += '<code>%s</code>' % esc(part[1:-1])
            continue
        part = esc(part)
        part = re.sub(r'\*\*([^*]+)\*\*', r'<b>\1</b>', part)
        out += re.sub(r'\[([^\]]+)\]\(([^)]+)\)', r'<a href="\2">\1</a>', part)
    return out


def cells(line):
    """A row's cells: ` | ` parts them, and a | inside `code` is the code's own."""
    out, now, code = [], '', False
    i = 0
    while i < len(line):
        if line[i] == '`':
            code = not code
        if not code and line.startswith(' | ', i):
            out.append(now.strip())
            now = ''
            i += 3
            continue
        now += line[i]
        i += 1
    return out + [now.strip()]


def parse(text):
    """The text's blocks, in order: (kind, ...)"""
    blocks, para, lines, i = [], [], text.split('\n'), 0

    def flush():
        if para:
            blocks.append(('p', ' '.join(para)))
            para.clear()

    def group(kind, item):
        if blocks and blocks[-1][0] == kind and not para:
            blocks[-1][1].append(item)
        else:
            flush()
            blocks.append((kind, [item]))

    while i < len(lines):
        line = lines[i].rstrip()
        i += 1
        head = re.match(r'(##+) (.*?) \{([\w-]+)\}$', line)
        if head:
            flush()
            blocks.append(('h', len(head.group(1)), head.group(2), head.group(3)))
        elif line.startswith('```'):
            flush()
            words = line[3:].split()
            body = []
            while lines[i].rstrip() != '```':
                body.append(lines[i].rstrip())
                i += 1
            i += 1
            blocks.append(('code', words[0], words[1] if len(words) > 1 else None, '\n'.join(body), words[2:]))
        elif line.startswith('- '):
            group('list', line[2:])
        elif line.startswith('> '):
            flush()
            blocks.append(('note', line[2:]))
        elif line.startswith('| '):
            group('table', cells(line[2:]))
        elif line.startswith('@ '):
            group('built', cells(line[2:]))
        elif line.startswith('! '):
            group('refusal', cells(line[2:]))
        elif line.startswith('% '):
            group('kind', cells(line[2:]))
        elif line.startswith('<'):
            flush()
            while line.startswith('<figure') and '</figure>' not in line:
                line += '\n' + lines[i].rstrip()
                i += 1
            blocks.append(('raw', line))
        elif not line:
            flush()
            if blocks and blocks[-1][0] in ('list', 'table', 'built', 'refusal', 'kind'):
                blocks.append(('gap',))
        elif blocks and blocks[-1][0] == 'list' and line.startswith('  ') and not para:
            blocks[-1][1][-1] += ' ' + line.strip()
        else:
            para.append(line.strip())
    flush()
    return [b for b in blocks if b[0] != 'gap']


def programs(blocks):
    """What the text asks to run: (key, the program, the code it must raise or None)."""
    out = []
    for b in blocks:
        if b[0] == 'code' and b[1] == 'haro' and b[2]:
            out.append(('code:' + b[2], b[3], None))
        elif b[0] == 'built':
            for row in b[1]:
                for example in row[3:4]:
                    if not example or example.startswith('('):
                        continue
                    if example.startswith('! '):
                        out.append((example, '\n'.join(example[2:].split(' ;; ')), None))
                    else:
                        parts = example.split(' ;; ')
                        out.append((example, '\n'.join(parts[:-1] + ['print ShownInRow(%s)' % parts[-1]]) + '\n' + SHOW, None))
        elif b[0] == 'refusal':
            for row in b[1]:
                if row[2] and not row[2].startswith('('):
                    out.append((row[0] + ': ' + row[2], '\n'.join(row[2].split(' ;; ')), row[0]))
    return out


def files(blocks):
    """The files the text shows, which its programs find beside them."""
    return {b[2]: b[3] + '\n' for b in blocks if b[0] == 'code' and b[1] == 'file'}


def shown_programs(blocks):
    """The programs a reader may open in the workbench: {name: its text}"""
    return {b[2]: b[3] + '\n' for b in blocks if b[0] == 'code' and b[1] in ('haro', 'page') and b[2]}


def put(folder, held):
    for name, text in held.items():
        path = os.path.join(folder, *name.split('/'))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(text)


def said(data):
    """What haro printed, as a page shows it: its notes about what was not compiled are left, and its first refusal is one line."""
    text = data.decode('utf-8', 'replace').replace('\r\n', '\n')
    keep = [x for x in text.split('\n') if not x.startswith(('note:', '      ', 'path:'))]
    return '\n'.join(x.rstrip() for x in keep).strip('\n')


def session(commands, exe, env, folder, before):
    """Runs a session's commands in a folder; (what a terminal shows, the last code)."""
    out, code = [], before
    for line in commands.split('\n'):
        if not line.strip():
            continue
        out.append('$ ' + line)
        if line == 'echo $?':
            out.append(str(code))
            continue
        words, here, given = shlex.split(line), dict(env), None
        while re.match(r'[A-Z_]+=', words[0]):
            k, _, v = words.pop(0).partition('=')
            here[k] = v
        if '<' in words:
            at = words.index('<')
            given = open(os.path.join(folder, words[at + 1]), 'rb').read()
            del words[at:at + 2]
        if words[0] != 'haro':
            raise ValueError('a session runs haro alone: ' + line)
        r = subprocess.run([exe] + words[1:], cwd=folder, env=here, input=given or b'', stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60)
        code = r.returncode
        text = r.stdout.decode('utf-8', 'replace').replace('\r\n', '\n').replace('\t', '    ')
        text = '\n'.join(x.rstrip() for x in text.split('\n') if not x.startswith('  listener-binds-all:')).strip('\n')
        # which commit checked is the record's own business, and changes at each build
        text = re.sub(r'"commit": "[0-9a-f+a-z]*"', '"commit": "..."', text)
        if text:
            out.append(text)
    return '\n'.join(out), code


def run(blocks, exe, env, work, problems, name, in_page=None):
    """Runs every example of the text, each in a folder of its own, and gives {key: answer}. in_page(source, files, answers) runs a
    program in the browser build and answers (its code, what it printed, the pages it showed, a fault)."""
    held = files(blocks)
    shutil.rmtree(work, ignore_errors=True)

    def one(job):
        k, (key, source, code) = job
        folder = os.path.join(work, str(k))
        os.makedirs(folder)
        put(folder, dict(held if key.startswith('code:') else {}, **{'main.haro': source + '\n'}))
        r = subprocess.run([exe, 'main.haro'], cwd=folder, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60)
        return key, code, r.returncode, said(r.stdout)

    answers = {}
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        for key, code, rc, text in pool.map(one, enumerate(programs(blocks))):
            if code is None and rc != 0 and not key.startswith('code:'):
                problems.append('%s: the example %r ended with %d: %s' % (name, key, rc, text[:200]))
            if code is not None:
                line = [x for x in text.split('\n') if code in x or 'Haro refused' in x]
                if rc == 0 or not line:
                    problems.append('%s: %r raises no %s: %r' % (name, key, code, text[:200]))
                text = re.sub(r'^Line \d+ ', '', line[0]) if line else text
            answers[key] = text.strip()
    for b in blocks:
        if b[0] == 'code' and b[1] == 'page' and in_page:
            given = [{k: v} for k, _, v in (w.partition(':') for w in b[4])]
            code, text, pages, fault = in_page(b[3] + '\n', held, given)
            if fault or code != 0:
                problems.append('%s: the program %s ended with %r in a page: %s %s' % (name, b[2], code, fault or '', text[:200]))
            answers['code:' + b[2]] = said(text.encode('utf-8'))
    folder = os.path.join(work, 'session')
    os.makedirs(folder, exist_ok=True)
    kept = dict(env, HARO_CACHE=os.path.join(work, 'cache'))
    kept.pop('HARO_NOIMAGE', None)
    code = 0
    for b in blocks:
        if b[0] == 'code' and b[1] == 'file':
            put(folder, {b[2]: b[3] + '\n'})
        elif b[0] == 'code' and b[1] == 'session':
            text, code = session(b[3], exe, kept, folder, code)
            for base in (work, work.replace('/', os.sep), work.replace(os.sep, '/')):
                text = text.replace(base, '...')
            answers['session:' + b[2]] = text
    shutil.rmtree(work, ignore_errors=True)
    return answers


def seats(kind, lib):
    """A kind's seats, from the court's own table: (required, optional), each [(seat, what it takes)]"""
    def part(func):
        body = lib[lib.index('func %s(tKind)' % func):]
        body = body[:body.index('\nend\n')]
        m = re.search(r'tKind = "%s"\n\s*return \[(.*)\]' % kind, body)
        return m.group(1) if m else ''
    shapes = {s: v for s, v in re.findall(r'\["(\w+)", "(\w+)"\]', part('StzuClauses')) if s not in LATER.get(kind, {})}
    needed = re.findall(r'"(\w+)"', part('StzuRequired'))
    return [(s, SHAPES[shapes[s]]) for s in needed], [(s, SHAPES[v]) for s, v in shapes.items() if s not in needed]


def one_line(text):
    return ' / '.join(x for x in text.split('\n') if x.strip())


def anchor(signature):
    return re.match(r'[\w.]+', signature).group(0)


def to_html(blocks, answers, problems, name, lib='', tried=None):
    out = []

    def answer(key):
        if key not in answers:
            problems.append('%s: no recorded answer for %r (run with --run)' % (name, key))
            return ''
        return answers[key]

    opened = False
    for b in blocks:
        kind = b[0]
        if kind == 'h':
            if b[1] == 2:
                out.append(('</div></section>\n' if opened else '') + '<section id="%s"><div class="wrap prose">\n<h2>%s</h2>' % (b[3], inline(b[2])))
                opened = True
            else:
                out.append('<h3 id="%s">%s</h3>' % (b[3], inline(b[2])))
        elif kind == 'p':
            out.append('<p>%s</p>' % inline(b[1]))
        elif kind == 'note':
            out.append('<p class="note">%s</p>' % inline(b[1]))
        elif kind == 'raw':
            out.append(b[1])
        elif kind == 'list':
            out.append('<ul>' + ''.join('<li>%s</li>' % inline(x) for x in b[1]) + '</ul>')
        elif kind == 'code':
            shown = '<figure class="listing">%s<pre>%s</pre></figure>' % (
                '<figcaption class="cap"><b>A file</b> %s</figcaption>' % esc(b[2]) if b[1] == 'file' else '', esc(b[3]))
            if b[1] == 'session':
                rows = []
                for x in answer('session:' + b[2]).split('\n'):
                    rows.append('<b>%s</b>' % esc(x) if x.startswith('$ ') else esc(x))
                shown = '<figure class="listing session"><figcaption class="cap"><b>In a terminal</b></figcaption><pre>%s</pre></figure>' % '\n'.join(rows)
            elif b[2] and b[1] in ('haro', 'page'):
                got = answer('code:' + b[2])
                link = tried(b[2]) if tried else ''
                shown = ('<figure class="listing"><pre>%s</pre><div class="answer"><div class="cap"><b>Haro answers</b>%s</div><pre>%s</pre></div>'
                         '</figure>' % (esc(b[3]), '<a class="open" href="%s">Open it in the workbench</a>' % link if link else '', esc(got)))
            out.append(shown)
        elif kind == 'table':
            head, rows = b[1][0], b[1][1:]
            out.append('<div class="table"><table><thead><tr>%s</tr></thead><tbody>%s</tbody></table></div>' % (
                ''.join('<th scope="col">%s</th>' % inline(c) for c in head),
                ''.join('<tr>%s</tr>' % ''.join('<td>%s</td>' % inline(c) for c in r) for r in rows)))
        elif kind == 'built':
            rows = []
            for r in b[1]:
                example = r[3] if len(r) > 3 else ''
                if example.startswith('('):
                    shown = '<code>%s</code>' % esc(example[1:-1])
                elif example:
                    text = example[2:] if example.startswith('! ') else example
                    shown = '<code>%s</code><span class="gives"><code>%s</code></span>' % (
                        '<br>'.join(esc(x) for x in text.split(' ;; ')), '<br>'.join(esc(x) for x in answer(example).split('\n')))
                else:
                    shown = ''
                rows.append('<tr class="find" id="%s"><td><code>%s</code></td><td>%s</td><td>%s</td><td>%s</td></tr>'
                            % (anchor(r[0]), esc(r[0]), inline(r[1]), inline(r[2]), shown))
            out.append('<div class="table"><table class="built"><thead><tr><th scope="col">Written</th><th scope="col">Answers</th><th scope="col">'
                       'What it does</th><th scope="col">Example, and its answer</th></tr></thead><tbody>%s</tbody></table></div>' % ''.join(rows))
        elif kind == 'refusal':
            rows = []
            for r in b[1]:
                key = r[0] + ': ' + r[2]
                example = ('<code>%s</code>' % esc(r[2][1:-1])) if r[2].startswith('(') else (
                    '<code>%s</code><span class="gives">%s</span>' % ('<br>'.join(esc(x) for x in r[2].split(' ;; ')), esc(one_line(answer(key))))) if r[2] else ''
                rows.append('<tr class="find" id="%s"><td><code>%s</code></td><td>%s</td><td>%s</td><td>%s</td></tr>'
                            % (r[0], esc(r[0]), inline(r[1]), example, inline(r[3])))
            out.append('<div class="table"><table class="built"><thead><tr><th scope="col">Code</th><th scope="col">When</th><th scope="col">'
                       'Example, and what Haro says</th><th scope="col">What to write</th></tr></thead><tbody>%s</tbody></table></div>' % ''.join(rows))
        elif kind == 'kind':
            rows = []
            for r in b[1]:
                need, may = seats(r[0], lib)
                show = lambda xs: '<br>'.join('<code>%s</code> %s' % (s, esc(v)) for s, v in xs)
                rows.append('<tr class="find" id="%s"><td><code>DEFINE %s</code></td><td>%s</td><td>%s</td><td>%s</td></tr>' % (r[0], r[0], inline(r[1]), show(need), show(may)))
            out.append('<div class="table"><table class="built"><thead><tr><th scope="col">Part</th><th scope="col">What it declares</th><th scope="col">'
                       'Seats it needs</th><th scope="col">Seats it may have</th></tr></thead><tbody>%s</tbody></table></div>' % ''.join(rows))
    if opened:
        out.append('</div></section>')
    return '\n'.join(out)


def to_md(blocks, answers, problems, name, lib=''):
    """The same text for an AI assistant: Markdown, each row on one line with its measured answer."""
    out = []

    def answer(key):
        return answers.get(key, '')

    code = lambda x: ('`` %s ``' % x) if '`' in x else '`%s`' % x
    cell = lambda x: x.replace('|', '\\|')
    for b in blocks:
        kind = b[0]
        if kind == 'h':
            out += ['', '#' * b[1] + ' ' + b[2], '']
        elif kind in ('p', 'note'):
            out += [b[1], '']
        elif kind == 'list':
            out += ['- ' + x for x in b[1]] + ['']
        elif kind == 'code':
            out += (['`%s`:' % b[2], ''] if b[1] == 'file' else []) + ['```' + {'file': 'haro', 'session': 'text', 'page': 'haro'}.get(b[1], b[1]),
                    answer('session:' + b[2]) if b[1] == 'session' else b[3], '```', '']
            if b[2] and b[1] in ('haro', 'page'):
                out += ['prints:', '', '```', answer('code:' + b[2]), '```', '']
        elif kind == 'table':
            out += ['| ' + ' | '.join(cell(c) for c in b[1][0]) + ' |', '|' + '---|' * len(b[1][0])]
            out += ['| ' + ' | '.join(cell(c) for c in r) + ' |' for r in b[1][1:]] + ['']
        elif kind == 'built':
            for r in b[1]:
                example = r[3] if len(r) > 3 else ''
                text = example[1:-1] if example.startswith('(') else example[2:] if example.startswith('! ') else example
                line = '- %s -> %s: %s' % (code(r[0]), r[1], r[2])
                if text:
                    line += '. ' + code('; '.join(text.split(' ;; '))) + ('' if example.startswith('(') else ' gives ' + code(one_line(answer(example)) or ' '))
                out.append(line)
            out.append('')
        elif kind == 'refusal':
            for r in b[1]:
                text = r[2][1:-1] if r[2].startswith('(') else r[2]
                out.append('- %s: %s. %sWrite: %s' % (code(r[0]), r[1], ('For example ' + code('; '.join(text.split(' ;; '))) + '. ') if text else '', r[3]))
            out.append('')
        elif kind == 'kind':
            for r in b[1]:
                need, may = seats(r[0], lib)
                show = lambda xs: ', '.join('%s (%s)' % x for x in xs) or 'none'
                out.append('- `DEFINE %s`: %s. Needs: %s. May have: %s' % (r[0], r[1], show(need), show(may)))
            out.append('')
    return re.sub(r'\n{3,}', '\n\n', '\n'.join(out)).strip() + '\n'


def words(blocks):
    """The words a reader reads, without the programs and the answers: for the site's word checks."""
    out = []
    for b in blocks:
        if b[0] == 'h':
            out.append(b[2])
        elif b[0] in ('p', 'note'):
            out.append(b[1])
        elif b[0] == 'list':
            out += b[1]
        elif b[0] == 'built':
            out += [r[2] for r in b[1]]
        elif b[0] == 'refusal':
            out += [r[1] + ' ' + r[3] for r in b[1]]
        elif b[0] == 'kind':
            out += [r[1] for r in b[1]]
        elif b[0] == 'table':
            out += [' '.join(r) for r in b[1]]
    return re.sub(r'`[^`]*`', ' ', ' '.join(out))
